# Phân bố bản sao theo node và miền sự cố trong RabbitMQ quorum queue

## 1. Tại sao ba bản sao vẫn có thể không chịu được một sự cố AZ?

Giả sử một RabbitMQ cluster có **5 node** nằm trên ba Availability Zones (AZ). Order Service khai báo một quorum queue `orders.critical` với ba members. Từng member lưu một bản sao trạng thái Raft của **cùng queue**. Nhiều đội nghe “ba bản sao, chịu được một node hỏng” rồi suy ra “mất một AZ cũng chịu được”.

Suy luận này **không luôn đúng**. Nếu hai members ở AZ-A, member cuối ở AZ-B, sự cố AZ-A khiến quorum queue chỉ còn **một member trên ba**, không thể có đa số và sẽ **ngừng phục vụ các thao tác cần quorum**. Cluster RabbitMQ có thể vẫn còn nhiều node sống, nhưng **queue cụ thể không có majority**.

~~~mermaid
flowchart TB
    subgraph A["AZ-A bị lỗi"]
      N1["node-1<br/>orders.critical member 1"]
      N2["node-2<br/>orders.critical member 2"]
    end
    subgraph B["AZ-B"]
      N3["node-3<br/>orders.critical member 3"]
    end
    subgraph C["AZ-C"]
      N4["node-4<br/>không host queue này"]
      N5["node-5<br/>không host queue này"]
    end
    N1 --- N2
    N2 --- N3
    N3 -.-> N4
    N3 -.-> N5
~~~

Ở đây **cluster có 3 node còn sống sau khi AZ-A lỗi**, nhưng riêng `orders.critical` chỉ còn **1/3 members**. HA phải được đánh giá **trên mỗi quorum queue**, không phải chỉ nhìn tổng số nodes cluster.

Bài thuộc chương **Quorum queue** trong module xây dựng messaging bất đồng bộ RabbitMQ: exchange/queue/binding/routing, Java hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-lettering, quorum queue, bảo mật, flow control và vận hành cluster.

> **Nguyên tắc:** Replica count quyết định số node faults có thể chịu; **replica placement theo failure domain** quyết định có thể chịu *loại sự cố nào*. Leader balancing là chuyện khác, không tự thay đổi tập nodes lưu dữ liệu.

## 2. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **RabbitMQ cluster nodes**, **quorum queue members**, **leader**, **followers** và **failure domains**.
2. Tính Raft majority cho group size 1/3/5/7 và biết khi nào queue mất quorum.
3. Thiết kế các members rải trên **node, VM host, rack, AZ** để chống lỗi có tương quan.
4. Giải thích tại sao cluster 5/7 nodes không đồng nghĩa mỗi queue có 5/7 replicas.
5. Biết cách RabbitMQ chọn members **mặc định trước phiên bản 4.4**.
6. Cấu hình **availability-zone-aware member placement từ RabbitMQ 4.4** bằng node tags và policy/config.
7. Phân biệt `queue-leader-locator` với `member-placement-tag` và `rabbitmq-queues rebalance quorum`.
8. Kiểm tra membership/leader qua `rabbitmq-queues quorum_status` và các lệnh diagnostics.
9. Thay đổi membership an toàn bằng `add_member`, `delete_member`, `grow`, `shrink` và kế hoạch migration.
10. Hiểu giới hạn của **Continuous Membership Reconciliation (CMR)** và lý do node join không tự tạo replica mới.
11. Xây dựng Java Client và Spring AMQP quorum declaration phù hợp.
12. Chọn số replicas dựa trên availability target, cross-AZ latency, I/O và vận hành.
13. Kiểm thử sự cố node/AZ, publisher confirms và consumer recoveries trong lab có giới hạn.
14. Lập monitoring, runbook và checklist tránh mất majority khi bảo trì.

## 3. Ba lớp cấu trúc không được đánh đồng

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Cluster** | `rabbit@node-a`…`rabbit@node-e` | Nhóm broker nodes cùng RabbitMQ cluster |
| **Quorum queue** | `orders.critical` | Một queue logic |
| **Member/replica** | Một Raft member ở node-a | Bản sao trạng thái Raft của queue logic |
| **Leader** | Member của queue trên node-b | Điều phối/ghi rồi replicate tới followers |
| **Follower** | Members của queue trên node-a,node-c | Tiếp nhận Raft log và có thể ứng cử leader |
| **Failure domain** | AZ-A, rack-2, physical host-7 | Nhóm resources có thể cùng lỗi |
| **Client connection** | Java app kết nối node-e | Điểm vào cluster, không bắt buộc là node đang giữ replica |
| **Vhost** | `/orders` | Phạm vi namespace/permissions, không phải physical fault domain |

### 3.1. Một queue không phải một bản sao trên mọi node

Cluster có 7 nodes, quorum queue dùng `x-quorum-initial-group-size=3`. Mặc định **chỉ ba node** lưu members của queue đó; bốn node còn lại không giữ dữ liệu của queue. Một node không có member vẫn có thể nhận client connection và chuyển operation đến leader qua cluster routing.

### 3.2. Một node chứa members của rất nhiều queues

Một node RabbitMQ thường host hàng trăm hoặc hàng nghìn members thuộc **những quorum queues khác nhau**. “Mỗi queue một member trên một node” có nghĩa **một queue cụ thể** không đặt hai members trên cùng RabbitMQ node; **không** có nghĩa một node chỉ được host một queue.

### 3.3. Leader là một member, không phải bản sao thứ tư

Với three-member queue:

~~~text
orders.critical:
  member @ node-a = leader
  member @ node-b = follower
  member @ node-c = follower

Replication factor = 3, không phải 1 leader + 3 replicas.
~~~

Các lần thay leader không tự thêm hoặc chuyển membership của queue.

## 4. Raft majority: điều kiện để tiếp tục vận hành

RabbitMQ quorum queues dùng Raft consensus. Đặt `N` là số **members được cấu hình cho queue**. Majority là:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

Số members đồng thời có thể unavailable trong failure model đơn giản mà vẫn giữ majority:

\[
F_{\max} = N - Q = \left\lfloor \frac{N-1}{2} \right\rfloor
\]

| Members N | Majority Q | Tối đa members có thể mất mà vẫn hoạt động | Đánh giá |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Lab/single-node, **không HA** |
| 2 | 2 | 0 | Không giúp chịu một node lỗi |
| 3 | 2 | 1 | Mặc định và lựa chọn HA phổ biến |
| 4 | 3 | 1 | Không hơn 3 về số node faults |
| 5 | 3 | 2 | Chịu được hai node faults |
| 6 | 4 | 2 | Không hơn 5 về node faults |
| 7 | 4 | 3 | Cần cân nhắc overhead lớn |

### 4.1. Majority của từng queue, không phải majority của cluster

Một cluster 5 nodes có queue A members ở {1,2,3}, queue B ở {3,4,5}. Nếu node 1 và 2 lỗi:

- Queue A: chỉ còn member 3 → **1/3, unavailable**.
- Queue B: members 3,4,5 đều sống → **3/3, available**.
- Cluster tổng thể: còn 3/5 nodes → **không được kết luận hai queues cùng trạng thái**.

Các tính năng metadata/distributed khác có quorum riêng, nhưng membership của **quorum queue cụ thể** quyết định khả năng thực hiện thao tác queue đó.

### 4.2. Khi mất majority

RabbitMQ ưu tiên data safety/consistency hơn việc nhận ghi không có consensus. Nếu mất quorum, publisher confirmations hoặc consumer/queue operations cần majority có thể stall/fail/unavailable. **Không** cưỡng ép client publish/ACK để “đi vòng qua Raft”, không suy rằng queue trống chỉ vì UI không trả Ready count.

Cần phục hồi majority cũ theo runbook hoặc quy trình khôi phục đặc biệt có đánh giá dữ liệu. **Không xóa/redeclare queue đang mất quorum** như một bước xử lý thông thường.

## 5. Miền sự cố: nhiều node không đồng nghĩa độc lập

Một **failure domain** là nhóm tài nguyên có khả năng ngừng hoạt động cùng lúc vì cùng nguyên nhân.

~~~mermaid
flowchart TB
    REG["Cloud Region / DC"]
    REG --> ZA["AZ-A"]
    REG --> ZB["AZ-B"]
    REG --> ZC["AZ-C"]
    ZA --> RA["Rack / switch A"]
    ZB --> RB["Rack / switch B"]
    ZC --> RC["Rack / switch C"]
    RA --> H1["Physical host A1"]
    RA --> H2["Physical host A2"]
    RB --> H3["Physical host B1"]
    RC --> H4["Physical host C1"]
    H1 --> P1["RabbitMQ node/pod 1"]
    H2 --> P2["RabbitMQ node/pod 2"]
    H3 --> P3["RabbitMQ node/pod 3"]
    H4 --> P4["RabbitMQ node/pod 4"]
~~~

| Failure domain | Ví dụ | Một sự cố làm mất |
| --- | --- | --- |
| RabbitMQ process/node | Erlang VM crash | Một broker node |
| VM/physical host | Host kernel/power/disk | Mọi RabbitMQ processes trên host |
| Rack/ToR switch | Switch hoặc rack power failure | Nhiều hosts/nodes |
| Availability Zone | Power/network/site outage | Tất cả nodes trong AZ |
| Region | Cloud region outage | Nhiều AZ trong cùng region |
| Shared dependency | DNS, credentials, KMS, storage control plane | Có thể ảnh hưởng nhiều AZ dù replicas được rải |

**Ba RabbitMQ pods trên cùng một Kubernetes worker node** là ba process nhưng cùng host failure domain. **Ba pods ở ba workers nhưng cùng một AZ** vẫn có chung AZ failure domain. PVC trên cùng shared storage backend cũng có thể tạo rủi ro tập trung, dù pods nằm trên nodes khác nhau.

### 5.1. Định nghĩa availability target trước khi thiết kế

- Muốn chịu **một RabbitMQ node crash**? Ba members trên ba RabbitMQ nodes độc lập là nền tảng.
- Muốn chịu **một physical host chết**? Đảm bảo mỗi member nằm trên host khác nhau.
- Muốn chịu **một AZ mất hoàn toàn**? Cần phân bổ sao cho sau khi mất **bất kỳ AZ nào** vẫn còn majority.
- Muốn chịu **mất cả region**? Có thể cần multi-cluster DR, Federation/Shovel, outbox/replay và RPO/RTO riêng; không mặc định kéo một RabbitMQ cluster qua mạng WAN có độ trễ/packet loss lớn.

## 6. Trường hợp tốt: ba members trên ba AZ

~~~mermaid
flowchart LR
    subgraph A["AZ-A"]
      A1["node-A<br/>member / leader"]
    end
    subgraph B["AZ-B"]
      B1["node-B<br/>member / follower"]
    end
    subgraph C["AZ-C"]
      C1["node-C<br/>member / follower"]
    end
    A1 <-->|"Raft replication"| B1
    A1 <-->|"Raft replication"| C1
~~~

Một AZ bất kỳ ngừng hoạt động khiến queue còn **hai members trên ba**, đủ majority. Nếu AZ-A (leader) chết, hai remaining followers có thể bầu leader mới. Nếu một follower AZ-B chết, leader AZ-A và follower AZ-C vẫn đủ majority.

### 6.1. Những điều kiện cần đi kèm

- Network connectivity và latency giữa AZs ổn định.
- Các replicas đã catch up và đều healthy trước khi thực hiện maintenance.
- Publisher sử dụng publisher confirms và retry UNKNOWN với stable event ID.
- Consumer manual ACK sau business commit + idempotency.
- Không làm thêm node maintenance trong lúc quorum đã degraded 2/3.
- Có resource headroom ở hai AZ còn lại để chịu workload khi một AZ lỗi.

### 6.2. Mất một AZ không có nghĩa không có gián đoạn ngắn

Leader failover, TCP reconnection, consumer registration và queue operations có thể chậm hoặc timeout trong khoảng bầu lại leader. HA nghĩa **có thể khôi phục phục vụ với majority**, không đồng nghĩa zero-millisecond interruption hoặc exactly-once delivery.

## 7. Trường hợp xấu: ba members dồn vào một AZ

Giả sử cluster 7 nodes, members của một queue đều được chọn trên ba nodes ở AZ-A. Quorum 3/3 khỏe khi từng node chạy, nhưng **AZ-A outage làm mất tất cả members**. Các nodes ở AZ-B/AZ-C không có bản sao để khôi phục queue.

| Layout của ba members | Mất AZ-A | Queue sau sự cố |
| --- | --- | --- |
| A:1, B:1, C:1 | Còn 2/3 | Có majority |
| A:2, B:1, C:0 | Còn 1/3 | Không majority |
| A:3, B:0, C:0 | Còn 0/3 | Không majority |
| A:1, B:2, C:0 | Còn 1/3 | Không majority |
| A:0, B:1, C:2 | Còn 3/3 | Có majority khi mất A, nhưng **không** khi mất C |

Do đó lời khuyên **“deploy broker cluster qua ba AZ” chưa đủ**. Phải kiểm tra **member distribution của từng queue**.

## 8. Five-member group: vì sao phân bố 2–2–1 có thể hợp lý?

Một queue có năm members cần `Q=3`. Trên ba AZ, phân bố:

~~~text
AZ-A: 2 members
AZ-B: 2 members
AZ-C: 1 member

Mất AZ-A: còn 3/5 -> available
Mất AZ-B: còn 3/5 -> available
Mất AZ-C: còn 4/5 -> available
~~~

Phân bố 2–2–1 chống được sự cố **bất kỳ một AZ**, miễn các members được host trên các RabbitMQ nodes riêng trong AZ. Nó **không** chống được loss của cả AZ-A **và** một node bổ sung ở hai AZ còn lại nếu resulting online < 3.

### 8.1. Một bố trí năm members nhưng không chịu AZ loss

~~~text
AZ-A: 3
AZ-B: 1
AZ-C: 1
~~~

Mất AZ-A ⇒ còn 2/5, queue mất majority. Replica count=5 cho phép mất **hai members**, nhưng AZ-A chứa **ba members correlated**.

### 8.2. Bài toán placement tổng quát

Cho số members `N`, majority `Q` và `n_z` là số members trong AZ `z`. Muốn chịu mất **bất kỳ một AZ**:

\[
N - \max_z(n_z) \ge Q
\]

Hay tương đương:

\[
\max_z(n_z) \le N - Q
\]

- Với N=3, Q=2 ⇒ mỗi AZ tối đa **1 member**; cần ≥3 AZ.
- Với N=5, Q=3 ⇒ mỗi AZ tối đa **2 members**; layout 2/2/1 đạt.
- Với N=7, Q=4 ⇒ mỗi AZ tối đa **3 members**; layout 3/2/2 đạt.

Đây là phép kiểm tra **theo members thực tế của từng queue**, không phải chỉ tổng node count trong cloud account.

## 9. Hai AZ không phải phương án đảm bảo chịu mất AZ bất kỳ

Một queue 3 members ở hai AZ chắc chắn có phân bố 2/1 hoặc 3/0. Mất AZ chứa majority khiến queue chỉ còn tối đa một member. Tương tự 5 members qua hai AZ thường 3/2 hoặc 4/1, vẫn có một AZ nắm majority.

~~~text
Two AZ:
  AZ-A: 2 quorum members
  AZ-B: 1 quorum member

If AZ-A fails => 1/3, unavailable.
If AZ-B fails => 2/3, available.
~~~

**Mỗi AZ có node RabbitMQ không có nghĩa loss của AZ nào cũng an toàn**. Với AZ-level tolerance của *bất kỳ* một site, ít nhất **ba failure domains độc lập** là thiết kế thực dụng cho nhóm Raft 3 hoặc 5 members.

## 10. Chọn số thành viên 3 hay 5?

| Tiêu chí | Ba members | Năm members |
| --- | --- | --- |
| Majority | 2 | 3 |
| Node faults chịu được | 1 | 2 |
| AZ loss với placement đúng | 3 AZ x 1 | 3 AZ theo 2/2/1 |
| Disk footprint mỗi queue | ~3 bản sao log/state | ~5 bản sao log/state |
| Network replication | 2 followers | 4 followers |
| Latency/quorum commits | Phụ thuộc RTT tới member thứ 2 | Phụ thuộc RTT/IO tới member thứ 3 |
| CPU/memory per queue | Thấp hơn | Cao hơn |
| Tình huống phù hợp | Đa số queues cần HA | Events rất quan trọng, cần chịu 2 node faults |
| Đánh đổi | Ít tolerance khi đang maintenance | Thêm resource và vận hành |

RabbitMQ docs khuyến nghị **một số lẻ nhỏ**; mặc định group size 3, tăng lên 5 khi failure model yêu cầu và infrastructure/latency chịu được. Tránh tự chọn 7 chỉ vì “càng nhiều replica càng an toàn”: số members tăng khiến logs, network fanout và consensus overhead tăng.

### 10.1. Vì sao bốn members không tốt hơn ba về availability?

N=4 cần Q=3, chỉ chịu được **1 member loss** như N=3 cần Q=2. Vậy bốn members tăng replication overhead mà không tăng số node faults chịu được. Tương tự sáu so với năm về node-failure count.

### 10.2. Replication factor không phải số bản sao database backup

Raft replicas giúp HA và data safety trước **node failure**, nhưng không chống mọi lỗi logic: poison messages, nhầm `queueDelete`, xóa topology, expire policy sai, mất credentials hoặc publish unroutable. Backup/outbox/DR và change controls vẫn cần thiết.

## 11. Số members khi khai báo: `x-quorum-initial-group-size`

Một quorum queue mới mặc định có **group size 3**, nếu cluster có đủ nodes phù hợp. Để chỉ định khi khai báo AMQP 0-9-1:

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);

channel.queueDeclare(
    "orders.critical",
    true,   // durable
    false,  // không exclusive
    false,  // không auto-delete
    args
);
~~~

Đây là **đoạn lệnh**, chưa phải Java class hoàn chỉnh. Quorum queues cần durable và không hỗ trợ exclusive như queue tạm của một client.

### 11.1. Group size là cho queue, không phải cả cluster

Với cluster 5 nodes:

~~~text
Cluster members:     rabbit@a, rabbit@b, rabbit@c, rabbit@d, rabbit@e
Queue group size:    3
Queue members:       ví dụ rabbit@a, rabbit@c, rabbit@e
Other cluster nodes: rabbit@b, rabbit@d (không host queue này)
~~~

Chọn `group-size=5` nghĩa mỗi queue mới có thể có 5 members trong cluster có đủ điều kiện. Không nên làm vậy chỉ vì cluster có 5 nodes; phải tính footprint của **số lượng queues × number of members**.

### 11.2. Không khai báo khi cluster đang hình thành dở

RabbitMQ docs nhắc rằng khi cluster chưa có đủ nodes online, queue declaration có thể không đạt topology/replication như mục tiêu. Với group size 3, nên **chờ cả ba node sẵn sàng** và kiểm tra `quorum_status` trước khi gửi traffic quan trọng. Nếu môi trường khởi tạo bất đồng bộ, không suy queue có 3 members chỉ vì code đã ghi `x-quorum-initial-group-size=3`.

### 11.3. Không đổi group size bằng redeclare

Khi queue đã tồn tại, không coi `queueDeclare` lần hai với group size mới là thao tác thêm member. RabbitMQ có property equivalence checks và các optional x-arguments gắn vào declaration. **Membership của queue đang tồn tại** được quản lý bằng `rabbitmq-queues add_member`/`delete_member` hoặc CMR (khi bật), không phải thay số trong code và restart app.

## 12. Placement mặc định trước RabbitMQ 4.4: không nhận biết AZ

Trên RabbitMQ 4.3 trở về trước, khi cluster có **nhiều nodes hơn group size**, broker chọn tập members từ những nodes phù hợp, nhưng **không có thông tin failure domain/AZ** trong thuật toán mặc định.

Quy tắc đáng nhớ:

- Tập members được chọn vào thời điểm khai báo; khi group size nhỏ hơn cluster size, các nodes được chọn theo cơ chế của broker, không theo labels cloud của người vận hành.
- Theo behavior mặc định, node **nơi client khai báo queue đang kết nối** luôn thuộc tập members được chọn.
- Các nodes còn lại được chọn từ cluster, ưu tiên nodes online.
- Kết quả có thể dồn hai hoặc ba members vào cùng AZ mặc dù cluster trải nhiều AZ.

~~~mermaid
flowchart TB
    APP["Migration job / RabbitAdmin<br/>luôn kết nối rabbit@node-a"]
    APP --> N1["node-a (AZ-A)<br/>member của mọi queue vừa khai báo"]
    N1 --> Q1["orders.1"]
    N1 --> Q2["orders.2"]
    N1 --> Q3["orders.3"]
    N1 --> Q4["orders.4"]
    N1 --> Q5["..."]
~~~

### 12.1. Vì sao migration qua một connection có thể tạo hotspot?

Nếu một tool import 500 quorum queues có group size 3 vào cluster 7 nodes, dùng **một connection duy nhất đến node-a**, node-a có thể thành member của **mọi queue**, dù leaders được cân bằng trên các nodes khác. Node-a sẽ chịu nhiều disk/log replication và queue membership overhead.

**Cách giảm rủi ro cho versions cũ:** phân tán connection khai báo qua nhiều RabbitMQ nodes, kiểm tra placement sau deploy và dùng membership management để sửa trường hợp skew. Không nhầm `queue-leader-locator=balanced` với phân bố members.

### 12.2. Queue đã tạo không tự “nhảy” sang node ít tải

Khi một node mới join cluster, quorum queue cũ không tự động tăng số member hoặc tự migrate sang node mới chỉ vì cluster lớn hơn. Cần operator explicit action hoặc **Continuous Membership Reconciliation** đã được kích hoạt và cấu hình mục tiêu thích hợp.

## 13. RabbitMQ 4.4+: Availability Zone-aware Member Placement

Từ **RabbitMQ 4.4**, broker hỗ trợ dùng **node tags** để đặt các members của quorum queues cân bằng theo failure domains. Tính năng này giải quyết điểm yếu của default placement cũ: những members của cùng queue có thể dồn về một AZ.

### 13.1. Định nghĩa zone tag trên mỗi RabbitMQ node

Trong `rabbitmq.conf` của từng node:

~~~ini
# rabbit@node-a (thuộc AZ-A)
node_tags.az = az-a

# Trên rabbit@node-b, dùng:
# node_tags.az = az-b

# Trên rabbit@node-c, dùng:
# node_tags.az = az-c
~~~

Đây là **đoạn minh họa theo từng node**: không đặt ba giá trị `node_tags.az` trong cùng cấu hình; mỗi node cần đúng giá trị của failure domain vật lý nơi nó chạy. Khi thay node tags/config, áp dụng bằng quy trình rollout/rolling restart phù hợp và kiểm tra tags được broker nhận.

### 13.2. Kích hoạt placement tag qua cấu hình cluster

~~~ini
# rabbitmq.conf (RabbitMQ 4.4+)
quorum_queue.member_placement_tag = az
~~~

Giá trị `az` là **tên key** của node tag, không phải giá trị `az-a` của một node.

### 13.3. Kích hoạt theo queue policy

~~~bash
rabbitmqctl set_policy lab-qq-az \
  '^lab[.]qq[.]' \
  '{"member-placement-tag":"az"}' \
  --apply-to queues \
  --priority 10
~~~

Ví dụ này chỉ dành cho vhost/broker lab và regex queue prefix `lab.qq.`. Trong cluster nhiều vhosts, bổ sung `-p <vhost>` ở đúng vị trí CLI hỗ trợ, không áp dụng rộng trên production trước khi audit.

### 13.4. Tùy chọn tại queue declaration

Ở RabbitMQ 4.4+ có thể sử dụng optional argument:

~~~java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-queue-type", "quorum");
arguments.put("x-quorum-initial-group-size", 3);
arguments.put("x-member-placement-tag", "az");
channel.queueDeclare(
    "lab.qq.orders.az-aware",
    true, false, false, arguments);
~~~

**Không dùng `x-member-placement-tag` trên phiên bản broker cũ** rồi giả định tag sẽ hoạt động; cần kiểm tra RabbitMQ 4.4+ và cấu hình node tags thực tế.

### 13.5. Ưu tiên cấu hình trong RabbitMQ 4.4

Nếu nhiều nơi khai báo tag key:

~~~text
operator policy
    > user policy
    > x-member-placement-tag queue argument
    > quorum_queue.member_placement_tag rabbitmq.conf
~~~

Đây là **precedence riêng của member-placement-tag**, không suy rộng thành precedence của mọi RabbitMQ policy property.

### 13.6. Kết quả với 7 nodes / ba AZ

~~~text
AZ-A: node-a1, node-a2, node-a3
AZ-B: node-b1, node-b2
AZ-C: node-c1, node-c2

Queue x-quorum-initial-group-size=3
Desired:
  1 member in AZ-A
  1 member in AZ-B
  1 member in AZ-C
~~~

RabbitMQ 4.4 chọn members phân tán theo các giá trị tag (nếu cấu hình/điều kiện thỏa). Trong từng AZ, broker tiếp tục có chiến lược cân bằng giữa các nodes, thay vì dồn mọi member vào một node.

### 13.7. Các caveats bắt buộc

- Node **thiếu tag** được xem là một nhóm riêng, không phải tự gán vào AZ mong muốn.
- Nếu không node nào có configured tag, broker **log warning và fallback về default placement**.
- Khi AZ-aware placement có hiệu lực, node client đang kết nối **không nhất thiết** là một member.
- `queue-leader-locator` vẫn quyết định chọn leader trong nhóm selected members.
- Nếu không đủ AZ khác nhau cho group size, đừng kỳ vọng mọi member có AZ riêng; audit layout thực tế.
- Node tags là **metadata do operator cung cấp**. Tag sai vẫn khiến scheduler chọn sai physical domain.
- Bật tag/policy mới không nên được coi là đã tự di chuyển mọi members của **queues đang tồn tại**. Kiểm tra rồi điều chỉnh membership như một migration.

## 14. So sánh placement trước và sau 4.4

| Khía cạnh | RabbitMQ 4.3 hoặc cũ hơn | RabbitMQ 4.4+ khi bật AZ-aware |
| --- | --- | --- |
| Biết AZ/rack của node | Không có built-in member-placement-tag như 4.4 | Có qua `node_tags.<key>` |
| Placement ban đầu | Node khai báo + nodes được chọn | Phân tán theo các tag values |
| Client declaration node luôn có member? | Theo default placement, có | **Không bắt buộc** |
| Leader locator | `client-local`/`balanced` | Vẫn áp dụng **sau khi chọn members** |
| Có thể auto sửa tất cả queues cũ? | Không | **Không nên giả định** |
| Cần kiểm tra quorum_status? | Có | **Vẫn có** |
| Tolerate single AZ loss tự động? | Không bảo đảm | Có thể thiết kế đúng nếu tags, N và topology phù hợp |

RabbitMQ 4.4 là version mới so với nhiều cụm 4.3 hoặc 4.2 đang vận hành. Khi đọc hướng dẫn triển khai, hãy ghi rõ **version yêu cầu** thay vì nói chung chung “RabbitMQ luôn tự spread replicas theo AZ”.

## 15. Vị trí leader ≠ vị trí members

Mỗi quorum queue có **một leader** trong tập các members. Queue operations thông qua leader rồi replicate tới followers.

### 15.1. `queue-leader-locator`

Một số cách cấu hình:

~~~bash
rabbitmqctl set_policy lab-qq-leaders \
  '^lab[.]qq[.]' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues \
  --priority 20
~~~

~~~ini
# rabbitmq.conf
queue_leader_locator = balanced
~~~

~~~java
args.put("x-queue-leader-locator", "balanced");
~~~

Các giá trị phổ biến:

- `client-local`: chọn node của client tạo queue làm leader **nếu phù hợp với selected members**; là default leader-locator.
- `balanced`: cố cân bằng số **quorum queue leaders** trên nodes. Theo tài liệu RabbitMQ, khi tổng queues dưới khoảng **1000**, chọn node ít leaders; trên ngưỡng, lựa chọn có thể là random để giảm chi phí tính toán.

### 15.2. Cân bằng leaders giải quyết vấn đề gì?

Một node host quá nhiều leaders có thể chịu nhiều publish/consume routing, Raft coordination và disk/network work hơn các nodes khác. `balanced` hoặc rebalance giảm skew đó **trong tập members đã có**.

### 15.3. Không giải quyết vấn đề gì?

- Không chuyển member từ AZ-A sang AZ-C.
- Không làm một queue 3 members trở thành 5 members.
- Không đảm bảo mỗi queue có members ở đủ ba AZ.
- Không thay topology/affinity của Kubernetes.
- Không đảm bảo publisher confirm latency sẽ giảm nếu network AZ vẫn chậm.

### 15.4. Một ví dụ dễ kiểm tra

~~~text
Queue orders.critical:
  members: node-a (AZ-A), node-b (AZ-A), node-c (AZ-B)
  leader : node-a

After rabbitmq-queues rebalance quorum:
  members: node-a (AZ-A), node-b (AZ-A), node-c (AZ-B)
  leader : có thể chuyển sang node-c

Mất AZ-A vẫn còn 1/3 -> NO QUORUM.
~~~

Đổi leader **không** thay đổi phép tính majority khi AZ-A lỗi.

## 16. `rabbitmq-queues rebalance quorum` khác member migration

~~~bash
# Cân bằng leaders của các quorum queues:
rabbitmq-queues rebalance quorum

# Chỉ chọn một nhóm queues, ví dụ:
rabbitmq-queues rebalance quorum --queue-pattern "orders.*"
~~~

Tác dụng: điều chỉnh **leader distribution** trên những members hiện có. Nó **không thay nodes đang chứa members**.

Muốn di chuyển một member khỏi node cũ sang node mới phải dùng **membership management**:

~~~text
add new member -> verify synced/quorum
remove old member -> verify desired layout
~~~

Không dùng lệnh rebalance rồi báo cáo rằng “đã chuyển replicas sang ba AZ”. Muốn kiểm tra, dùng `rabbitmq-queues quorum_status` trên từng queue.

### 16.1. Khi nào rebalance leaders?

- Sau cluster restart/rolling upgrade, nếu leaders dồn về vài nodes.
- Khi một số nodes quá tải CPU/network dù disk replication members cân bằng.
- Sau membership migration, nếu leader placement đang lệch.
- Trước/sau maintenance khi cần giảm hotspot, trong maintenance window có theo dõi.

Rebalance có thể tạo leader transitions ảnh hưởng latency; không chạy liên tục mỗi vài giây khi không có metric chứng minh cần.

## 17. Quản lý members: `add_member`, `delete_member`, `grow`, `shrink`

RabbitMQ cung cấp các lệnh để sửa group membership khi queue **đang có quorum**.

~~~bash
# Thêm member cho một queue vào node mong muốn:
rabbitmq-queues add_member \
  --vhost "/orders" "orders.critical" "rabbit@node-c"

# Bỏ member khỏi node cũ sau khi đã kiểm tra:
rabbitmq-queues delete_member \
  --vhost "/orders" "orders.critical" "rabbit@node-a"

# Grow nhiều queues lên node mới:
rabbitmq-queues grow "rabbit@node-new" all \
  --vhost-pattern "/orders" --queue-pattern "orders.*"

# Loại members thuộc node chuẩn bị decommission:
rabbitmq-queues shrink "rabbit@node-old"
~~~

**Đây là ví dụ CLI theo RabbitMQ docs**. Tùy version, syntax hỗ trợ `-p` hay `--vhost` và filter switches; xem `rabbitmq-queues <command> --help` và kiểm tra dry-run/impact nếu công cụ hiện trường cung cấp. Không copy các lệnh vào production mà chưa audit actual node names và queue ownership.

### 17.1. Quy trình thay một member trên queue 3 members

Giả sử:

~~~text
Before:
  node-a (AZ-A), node-b (AZ-B), node-c (AZ-B)
Desired:
  node-a (AZ-A), node-b (AZ-B), node-d (AZ-C)
~~~

Một quy trình **chỉ khi mọi current members healthy và majority sẵn**:

1. Tạo/khởi động `node-d` ở AZ-C với storage/identity và cluster membership ổn định.
2. Xác minh source queue đang có majority và pending publisher confirms không bị kẹt.
3. `add_member ... rabbit@node-d`, theo dõi log replication và member online/sync status.
4. Chờ member mới bắt kịp leader và xác minh queue healthy, không vội delete ngay khi command trả về.
5. `delete_member ... rabbit@node-c`.
6. Đọc lại `quorum_status`: còn node-a,node-b,node-d đúng ba AZ.
7. Chạy canary publisher confirm + consumer manual ACK (nếu phù hợp).
8. Giám sát p95/p99 latency, disk/network, leader elections và source backlog.

### 17.2. Quorum khi thay đổi membership

Thay đổi membership được xem là state changes của queue và **cần quorum**. Trong lúc tạm tăng từ 3 lên 4 members, majority của group 4 là **3**, nên không nên giả định đang có thể chịu hai node faults. Lên kế hoạch khi members khỏe và maintenance không chồng chéo.

### 17.3. Tránh `forget_cluster_node` khi chưa xác minh

Khi gỡ một node cluster vĩnh viễn, RabbitMQ có thể cố dọn quorum queue membership liên quan. Nhưng nếu node đang giữ một member quan trọng, thao tác decommission vội có thể làm mất majority. **Safer pattern:** thêm node mới, grow/relocate queue members, kiểm tra majority rồi mới loại node cũ.

## 18. Continuous Membership Reconciliation (CMR)

CMR là cơ chế RabbitMQ có thể **tự kiểm tra và cố tăng membership** lên một target size khi được bật. Đây là **bổ sung** cho explicit member management, không thay thế nhiệm vụ operator xác nhận failure domain layout.

### 18.1. Cấu hình ví dụ

~~~ini
# rabbitmq.conf - ví dụ điều hành đã đánh giá
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3
~~~

Theo tài liệu RabbitMQ 4.4, `enabled` mặc định **false**. Khi bật, queue leader định kỳ so group size hiện tại với target; nếu thiếu members và có nodes phù hợp, RabbitMQ cố grow thêm.

### 18.2. Những trường hợp CMR không xử lý tự động như nhiều người nghĩ

- Một **member/node bị crash tạm thời** không kích hoạt auto membership replacement ngay. Node được kỳ vọng quay lại.
- Rolling upgrade không phải lý do mặc định để thêm members thay thế.
- Node chết vĩnh viễn có thể cần **explicit removal**, trừ khi operator opt-in cấu hình auto-remove và đã đánh giá tác động.
- CMR chủ yếu giúp group đạt target size, không bảo đảm queue cũ được tái bố trí theo AZ policy mới mà không migration.
- Target size=3 không biến cluster 5 nodes thành five-member queues.

### 18.3. Các tín hiệu trigger

RabbitMQ docs mô tả reconciliation theo interval (mặc định khoảng **60 phút**) và các sự kiện như **node mới gia nhập cluster**, node removal hoặc policy change. Không hiểu “continuous” là mọi giây đều tìm node khác khi một member mất kết nối.

### 18.4. CMR và AZ-aware placement

Ở RabbitMQ 4.4+, có thể kết hợp `member-placement-tag` và CMR, nhưng vẫn phải đo **effective members** và failover thật. Dù CMR cố grow đến size mục tiêu, nó không phải lời hứa luôn thay một member đang lỗi bằng node ở AZ khác trong thời gian cố định.

## 19. Leader election và follower catch-up khi node lỗi

~~~mermaid
sequenceDiagram
    participant A as Leader node-A AZ-A
    participant B as Follower node-B AZ-B
    participant C as Follower node-C AZ-C
    participant P as Publisher
    P->>A: Publish M1
    A->>B: Replicate Raft log
    A->>C: Replicate Raft log
    B-->>A: Follower persisted
    A-->>P: Publisher confirm when majority safe
    Note over A: node-A fails
    B-->>C: Raft election
    Note over B,C: Majority 2/3 still reachable
    C-->>P: New leader accepts operations after recovery
    Note over A: node-A returns later
    C->>A: Incremental log catch-up
~~~

Khi leader mất, một follower được bầu làm leader **nếu còn quorum và có điều kiện bầu hợp lệ**. Follower quay lại sẽ catch up Raft log; **không cần coi việc restart follower là một lần recreate queue**.

### 19.1. Publisher confirm và safety

RabbitMQ quorum queues xác nhận publisher khi publication đạt yêu cầu replication/commit theo quorum. Với những publications chưa được xác nhận, client có thể không biết broker đã lưu hay chưa; producer phải retry **cùng business event ID** và consumer phải idempotent. **Không** đồng nhất “publisher confirm ACK” với việc mọi followers đã ghi dữ liệu.

### 19.2. Failover có thể tạo duplicate deliveries

Consumer đã COMMIT nghiệp vụ nhưng ACK RabbitMQ bị thất lạc khi node/connection lỗi có thể nhận lại cùng logical event. Dùng inbox/unique key và ACK sau DB commit; không dùng cờ `redelivered` làm business dedupe.

### 19.3. Nếu chỉ còn một trong ba members

Không có majority: không có leader có quyền commit các operations như bình thường. Ưu tiên **phục hồi các members/dữ liệu cũ**; các lệnh ép xóa/khôi phục bất thường có thể ảnh hưởng data safety và yêu cầu quy trình disaster recovery riêng.

## 20. Network latency: cross-AZ HA có chi phí

Một quorum queue phải replicate Raft log tới majority. Network **p99 RTT**, jitter/packet loss, disk fsync và leader placement đều ảnh hưởng publisher confirm latency.

Theo tài liệu RabbitMQ clustering mới, tham chiếu sơ bộ:

| RTT giữa broker nodes | Cách đánh giá |
| --- | --- |
| Thấp hơn 1 ms | LAN-like, khuyến nghị |
| 1–10 ms | Thường là AZs trong cùng region, có thể phù hợp |
| 10–100 ms | Có thể hoạt động khi được thiết kế/monitor kỹ; latency sẽ tăng |
| Trên 100 ms hoặc có packet loss đáng kể | Thường không khuyến nghị kéo một cluster; cân nhắc Federation/Shovel |

Đây là hướng dẫn **định tính theo docs**, không phải SLO bảo đảm cho mọi workload. Đo RTT p99/pmax và tính ổn định nhiều ngày, không chỉ ping trung bình vài phút.

### 20.1. Tại sao distance ảnh hưởng confirm?

Với ba members, leader cần replication đến **ít nhất một follower** để đạt 2/3 majority. Nếu follower còn lại ở AZ khác có RTT cao và disk I/O chậm, confirm latency tăng. Cách tối ưu bằng cách dồn members vào cùng AZ có thể giảm RTT nhưng phá **AZ failure tolerance**.

### 20.2. Region-level disaster recovery là bài toán khác

Multi-AZ trong cùng region thường phù hợp cho HA. Multi-region WAN cluster có thể gặp RTT/partition quá cao, phải đánh giá riêng. Federation/Shovel giữa các RabbitMQ clusters, transactional outbox, backups và business reconciliation phục vụ DR với RPO/RTO khác, không cung cấp cùng semantics như một quorum queue Raft group.

## 21. Capacity planning: replication có chi phí cho mọi queue

Giả sử mỗi quorum queue giữ trung bình 2 GiB log/state cần lưu và cluster có 1.000 queues, mỗi queue 3 members. Phép tính sơ bộ:

\[
storageLogicalReplicated \approx 1000 \times 2\ GiB \times 3
  = 6000\ GiB
\]

Đây là **ước lượng logic rất thô**, không bao gồm RabbitMQ Raft WAL/segments, log compaction, indexes, snapshot, filesystem overhead, backup, queue backlog spikes hoặc replication rebalancing. Kích thước disk thực tế cần đo bằng load tests/metrics.

### 21.1. Không chỉ tổng disk mà còn phân bố disk trên mỗi node

Nếu tất cả queues có một member tại node-a, node-a có thể nhanh đầy disk trong khi những nodes khác còn nhiều dung lượng. Vì vậy capacity planning phải đo:

- Tổng member count **trên mỗi node**.
- Tổng leader count **trên mỗi node**.
- Data bytes/backlog **trên mỗi node**.
- Raft replication/network traffic giữa AZs.
- WAL/disk IOPS và filesystem latency.
- CPU/memory và number of quorum queue members.
- Network egress cost giữa AZs nếu cloud provider tính phí.
- Spare capacity sau khi một AZ mất (không được chỉ đủ khi cả ba AZ healthy).

### 21.2. Bảng sức tải theo sự cố

| Trạng thái | Phân bố 3 members/AZ | Cần kiểm tra |
| --- | --- | --- |
| Bình thường | A:1, B:1, C:1 | RTT, throughput, leader hotspots |
| Mất AZ-A | B:1, C:1 | Majority 2/3, khả năng chịu toàn workload |
| Mất thêm AZ-B | C:1 | **Không quorum**, không mở maintenance khác |
| AZ-A phục hồi | A catch-up | Replication lag/disk và ổn định leader |
| Mở rộng AZ-D | Queue vẫn có A,B,C members | Muốn thêm/move member cần membership operation |

### 21.3. Tại sao không cứ tăng lên 7 members?

Bảy members có thể chịu 3 member faults, nhưng mỗi publication tạo nhiều replication traffic hơn, dùng nhiều node/disk và tăng rủi ro network/liveness anomalies. RabbitMQ khuyến nghị group size nhỏ, thường 3 hoặc 5; 7 cần justification dựa trên failure model và số queues, không chỉ “càng nhiều càng tốt”.

## 22. Kubernetes: dàn RabbitMQ pods theo failure domain thật

Đối với RabbitMQ Cluster Operator, **node placement của pods** do Kubernetes scheduler và storage constraints quyết định. RabbitMQ chỉ biết members đang chạy trên node nào; cloud AZ labels **không tự biến thành RabbitMQ node tags trước 4.4**.

### 22.1. Anti-affinity theo physical host

Một phần minh họa của **PodTemplateSpec** (không phải toàn bộ manifest để áp thẳng):

~~~yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app.kubernetes.io/name: rabbitmq
          topologyKey: kubernetes.io/hostname
~~~

Mục đích: tránh các RabbitMQ pods được chọn nằm trên cùng Kubernetes worker host. `matchLabels` chỉ là ví dụ; phải đối chiếu **labels thực tế do operator tạo** trước khi áp dụng. Quá khắt khe có thể khiến pods `Pending` nếu không đủ nodes.

### 22.2. Topology spreading qua availability zones

Một cấu hình ý tưởng khác trong PodTemplateSpec:

~~~yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app.kubernetes.io/name: rabbitmq
~~~

Điều kiện: nodes được label zone chính xác, scheduler có đủ capacity, StorageClass/PVC topology hỗ trợ AZ tương ứng, và labels match pods thực tế. Cấu hình trên chỉ minh họa **cơ chế Kubernetes**, chưa phải CRD RabbitmqCluster hoàn chỉnh.

### 22.3. Hai lớp spread khác nhau

1. **Kubernetes pod spread:** các RabbitMQ broker pods chạy ở đâu?
2. **RabbitMQ member spread:** mỗi quorum queue chứa members trên **những broker nodes nào**?

Nếu broker pods được dàn A/B/C nhưng queue vẫn có members A/A/B, failover AZ-A vẫn hỏng. Ở RabbitMQ 4.4+ có thể dùng `node_tags.az` + `member-placement-tag=az`; ở versions cũ hoặc queues đã tồn tại phải audit/migrate membership.

### 22.4. Storage/PVC còn quan trọng hơn labels trên giấy

- PersistentVolume phải có volume topology đúng AZ/node hosting.
- Khi một pod restart, PVC/data của **cùng RabbitMQ node identity** cần được mount đúng để Raft member cũ có thể catch up.
- Không xem việc Kubernetes recreate pod bằng storage rỗng thành khôi phục follower cũ tương đương.
- Zone outage có thể khiến PVC không attach vào AZ khác; quorum phục hồi bằng **các members còn sống** chứ không “teleport” volume.
- PodDisruptionBudget và operator preStop hook giúp ngăn voluntary disruptions làm mất majority; vẫn cần manual quorum-critical preflight khi bảo trì.

## 23. Runbook lệnh đọc hiện trạng trước khi đổi placement

### 23.1. Xác định version, cluster members và health

~~~bash
rabbitmq-diagnostics version
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics -q alarms

# Danh sách quorum queues/loại queue trong vhost:
rabbitmqctl list_queues -p "/orders" \
  name type messages_ready messages_unacknowledged consumers
~~~

### 23.2. Kiểm tra members/leader của queue cụ thể

~~~bash
rabbitmq-queues quorum_status \
  --vhost "/orders" "orders.critical"
~~~

Đọc output để biết:

- Queue leader hiện tại.
- Members được cấu hình.
- Members online/offline và replication/sync health theo CLI version.
- Node names của từng member.
- Với RabbitMQ **4.4** và placement tag effective, cột **AZ** trong member table.

Nếu CLI output thay đổi, xem `rabbitmq-queues quorum_status --help`. Đừng định nghĩa parser production chỉ dựa vào screenshot hay một bố cục text duy nhất.

### 23.3. Kiểm tra trước khi stop một node

~~~bash
# Chạy trên node dự định bảo trì, hoặc dùng -n targetNode:
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Kiểm tra initial replica sync đã xong trước khi drain:
rabbitmq-diagnostics \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync
~~~

Theo RabbitMQ Upgrade/Grow-then-Shrink docs, `check_if_node_is_quorum_critical` trả non-zero khi việc ngừng target node sẽ làm queue/stream/internal components mất online quorum. Chỉ dựa vào “3/5 nodes healthy” là không đủ, vì một queue có thể chỉ span 3 nodes và đã mất một.

### 23.4. Kết hợp inventory vật lý

CLI RabbitMQ biết node names; operator cần map:

~~~text
Rabbit node            Cluster node       Physical host      AZ
rabbit@orders-rmq-0    orders-rmq-0       worker-a1          az-a
rabbit@orders-rmq-1    orders-rmq-1       worker-b1          az-b
rabbit@orders-rmq-2    orders-rmq-2       worker-c1          az-c
rabbit@orders-rmq-3    orders-rmq-3       worker-a2          az-a
rabbit@orders-rmq-4    orders-rmq-4       worker-b2          az-b
~~~

Ở Kubernetes có thể đối chiếu `kubectl get pods -o wide` và node label `topology.kubernetes.io/zone`; với VM/bare metal, lấy CMDB/inventory tương đương. Đây là **bảng minh họa**, không phải node names của một cụm thật.

## 24. Quy tắc audit placement cho tất cả queues

Một queue được coi **đạt yêu cầu AZ-tolerant** khi:

1. Tập members được lấy từ **broker hiện tại**, không từ file cấu hình đã cũ.
2. Tên nodes được map sang AZ thực.
3. Số members đang configured là `N`, majority `Q`.
4. Với mọi AZ, số member trong AZ đó `n_z` thỏa `N - n_z >= Q`.
5. Tất cả members cần thiết đang online/sync và không có sự cố kép trước maintenance.
6. Queue có đủ disk/IO headroom khi mất một AZ.
7. Có publisher/consumer recovery và outbox/inbox theo yêu cầu nghiệp vụ.

### 24.1. Pseudocode audit

~~~text
for each quorum queue q:
    members = rabbitmq_quorum_status(q).configuredMembers
    n = size(members)
    majority = floor(n / 2) + 1
    countByAz = group_count(members, nodeToAz)

    for (az, count) in countByAz:
        survivors = n - count
        if survivors < majority:
            ALERT "AZ_AT_RISK", q.name, az, survivors, majority

    if any member lacks physical AZ mapping:
        ALERT "UNKNOWN_FAILURE_DOMAIN", q.name

    if onlineMembers < majority:
        ALERT "NO_ONLINE_QUORUM", q.name

    if leaderConcentrationHigh or replicationLagHigh:
        ALERT "CAPACITY_OR_RECOVERY_RISK", q.name
~~~

Đây là một **algorithm minh họa**, không phải chương trình chạy trực tiếp. Audit có thể được triển khai trong monitoring/IaC validation từ Management API và node inventory. Việc một queue chưa hỏng hôm nay **không chứng minh** layout của nó chịu được AZ loss ngày mai.

### 24.2. Cẩn trọng với tag sai

Nếu node-A thực sự chạy ở AZ-A nhưng gắn `node_tags.az=az-b`, broker 4.4 có thể tính toán phân bố cân bằng **theo metadata sai**. Audit độc lập từ cloud/Kubernetes topology vẫn cần thiết.

## 25. Java Client: lab khai báo và thử gửi/nhận trên quorum queue

Đây là chương trình Java 11+ dùng `com.rabbitmq:amqp-client`. Nó khai báo một queue tên riêng cho mỗi lần chạy, `group size=3`, publish persistent và chờ publisher confirms, rồi consume với manual ACK.

**Yêu cầu:** RabbitMQ cluster lab có **ba nodes sẵn sàng**, user/vhost có quyền declare, publish, consume. Nếu chạy trên broker chỉ có một node, code không tạo HA ba node và bài test placement **không hợp lệ**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public final class QuorumReplicaPlacementLab {

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        String host = System.getenv().getOrDefault(
            "RABBITMQ_HOST", "localhost");
        String vhost = System.getenv().getOrDefault(
            "RABBITMQ_VHOST", "/");

        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(host);
        factory.setPort(5672);
        factory.setVirtualHost(vhost);
        factory.setUsername(user);
        factory.setPassword(password);

        String suffix = UUID.randomUUID().toString()
            .replace("-", "");
        String queue = "lab.qq.placement." + suffix;

        try (Connection connection =
                 factory.newConnection("qq-placement-lab");
             Channel channel = connection.createChannel()) {

            Map<String, Object> options = new HashMap<>();
            options.put("x-queue-type", "quorum");
            options.put("x-quorum-initial-group-size", 3);

            // Không gắn x-member-placement-tag trong demo
            // để chạy cả phiên bản cũ. Nếu broker 4.4+,
            // zone placement nên được provision bởi operator.
            channel.queueDeclare(
                queue, true, false, false, options);

            channel.confirmSelect();

            String eventId = "evt-" + suffix;
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .deliveryMode(2)
                    .contentType("text/plain")
                    .build();

            channel.basicPublish(
                "", // default exchange: routing key là queue name
                queue,
                true, // mandatory
                props,
                eventId.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(10_000L);

            GetResponse received =
                channel.basicGet(queue, false);

            if (received == null) {
                throw new IllegalStateException(
                    "Queue empty after confirmed publish: " + queue);
            }

            String actual = new String(
                received.getBody(), StandardCharsets.UTF_8);

            if (!eventId.equals(actual)) {
                throw new IllegalStateException(
                    "Unexpected message body: " + actual);
            }

            channel.basicAck(
                received.getEnvelope().getDeliveryTag(),
                false);

            System.out.println(
                "PASS logical delivery; queue=" + queue);
            System.out.println(
                "Inspect members with:");
            System.out.println(
                "rabbitmq-queues quorum_status --vhost "
                + vhost + " " + queue);

            // Không auto-delete queue:
            // operator kiểm tra membership/AZ bằng CLI
            // rồi mới chủ động cleanup resource lab này.
        }
    }
}
~~~

### 25.1. Lab này chứng minh và không chứng minh gì?

Chứng minh được:

- Java Client khai báo quorum queue durable với group size mong muốn.
- Publisher confirm thành công khi broker chấp nhận publication.
- Consumer có thể manual ACK delivery.
- Queue giữ lại cho operator kiểm tra member distribution.

**Không tự chứng minh**:

- Members thực sự nằm ở ba AZ — phải dùng quorum_status + physical node mapping.
- Không hề mất data khi AZ lỗi — cần fault test trên cluster lab.
- Broker hoàn toàn không thể duplicate message — publisher confirm lost và consumer ACK lost vẫn có duplicate windows.
- Queue tự tăng số replicas nếu thêm nodes.

### 25.2. Vì sao không auto cleanup?

Nếu ứng dụng `queueDelete` ngay sau `basicAck` thì khó kiểm tra layout/failover. Lab giữ lại **một queue UUID** do nó tự tạo; người học tự xác minh membership rồi dùng CLI/UI xóa **chính queue đó** khi đã xong. Không xóa queues production hoặc xóa theo wildcard.

## 26. Spring AMQP: topology khai báo quorum queue

Spring Boot với `spring-boot-starter-amqp`, Java 17+:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumOrdersTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(
            "lab.spring.orders.events", true, false);
    }

    @Bean
    Queue ordersQuorumQueue() {
        return QueueBuilder
            .durable("lab.spring.orders.critical")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            // Optional on RabbitMQ 4.4+ only:
            // .withArgument("x-member-placement-tag", "az")
            .build();
    }

    @Bean
    Binding ordersBinding(
            Queue ordersQuorumQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder
            .bind(ordersQuorumQueue)
            .to(ordersExchange)
            .with("order.created");
    }
}
~~~

### 26.1. Tại sao không cấu hình “replica hosts” trong Spring listener?

RabbitMQ chọn members dựa trên broker topology, version và placement configuration; Spring `QueueBuilder` chỉ khai báo **type/group size/optional arguments**. Không có một trường `@RabbitListener(replicaNodeNames = ...)` để ứng dụng chọn trực tiếp các physical nodes theo ý muốn.

`RabbitAdmin` có thể redeclare topology sau reconnect nhưng **không** thực hiện phép di chuyển members của queue cũ sang AZ khác bằng cách sửa Java. Membership/placement phải được quản trị ở broker.

### 26.2. Spring listener ACK sau commit

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrderCriticalConsumer {

    private final OrderHandler handler;

    public OrderCriticalConsumer(OrderHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(
        queues = "lab.spring.orders.critical",
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void onMessage(Message msg, Channel ch)
            throws IOException {

        long tag = msg.getMessageProperties().getDeliveryTag();
        String eventId = msg.getMessageProperties().getMessageId();

        // Handler triển khai inbox/event ID + DB COMMIT.
        // Nếu lỗi, để exception/retry policy riêng xử lý.
        handler.applyIdempotently(eventId, msg.getBody());

        ch.basicAck(tag, false);
    }

    public interface OrderHandler {
        void applyIdempotently(String eventId, byte[] body);
    }
}
~~~

Đây là **integration sketch**, không phải error handler hoàn chỉnh. Với `MANUAL`, nếu handler throw exception, container/ứng dụng phải có chiến lược settle delivery rõ ràng; tránh unacked tồn tại vô hạn và tránh `basicNack(requeue=true)` tạo hot loop. Quorum replica placement **không thay thế** retry budget, dead-letter và inbox.

## 27. Java/Spring connection node khác queue leader

Một client có thể kết nối node không chứa member của quorum queue, vì RabbitMQ cluster route operations đến appropriate leader.

~~~mermaid
flowchart LR
    APP["Spring Billing app"] --> ENTRY["rabbit@node-e<br/>connection endpoint"]
    ENTRY --> L["rabbit@node-b<br/>queue leader"]
    L --> F1["rabbit@node-a<br/>follower"]
    L --> F2["rabbit@node-c<br/>follower"]
~~~

### 27.1. Điểm cần tránh

- Đừng hardcode client chỉ dùng node đang là leader tại thời điểm deploy; leader có thể đổi.
- Cấu hình client endpoint discovery/list các RabbitMQ nodes hoặc load balancer có health checks.
- Nếu connection node chết, Java Client/Spring recovery cần reconnect tới node khỏe; client có thể publish lại outcome UNKNOWN.
- Không dùng connection endpoint để suy queue member placement ở RabbitMQ 4.4+ AZ-aware.
- Với pre-4.4, node khai báo qua connection ảnh hưởng member set **lúc queue được tạo**, khác với connection của consumers về sau.
- Quan sát latency ở cả **client→connected node**, **connected node→leader** và **leader→followers**.

## 28. Tăng/giảm replicas là thay đổi dữ liệu có kiểm soát

Một membership change không phải thay biến cấu hình vô hại:

- Thêm member cần truyền/catch-up Raft log, gây network và disk load.
- Xóa member làm giảm data redundancy và thay majority requirement.
- Nếu phải chạy 3→4→3, giai đoạn 4 members vẫn cần majority 3.
- Nếu từ 3→5, thực hiện dần, kiểm tra sync/health sau mỗi lần add.
- Không add/delete khi queue đang thiếu majority.
- Không thao tác hàng loạt trong lúc cluster có resource alarms nghiêm trọng.
- Sau cùng kiểm tra **members đúng AZ**, **online status**, **leader location** và **publisher confirm latency**.

### 28.1. Đổi số members có tạo business duplicates?

Bản thân migration không yêu cầu replay event bằng app, nhưng failover/connection loss có thể dẫn đến **publisher confirms UNKNOWN** hoặc **consumer ACK lost**. Sẵn sàng outbox/inbox/idempotency và publisher retry với stable event ID; không dựa vào Raft để bảo đảm exactly-once business effects.

## 29. Quy trình bảo trì node không phá quorum

Trước khi drain/stop một RabbitMQ node:

1. Xác định node name và queues/streams mà nó là leader/member.
2. Kiểm tra cluster và queue-specific health, không có lost quorum đang tồn tại.
3. Chạy `rabbitmq-diagnostics check_if_node_is_quorum_critical` trên **target node**.
4. Xác minh không có initial replica sync đang chạy, hoặc chờ đồng bộ hoàn tất.
5. Nếu node là member quan trọng, phục hồi member khác hoặc hoàn thành migration trước.
6. Chỉ stop **một node một lần** nếu cluster/queue được thiết kế chịu một node loss.
7. Đợi node về healthy và follower catch-up hoàn tất trước maintenance node tiếp theo.
8. Quan sát publisher confirms, consumer redelivery, dead-letter, disk/memory và leader election.
9. Nếu cần decommission, add replacement và remove old members theo runbook.
10. Rebalance leaders nếu cần sau khi topology members ổn định, không coi rebalance là migration.

### 29.1. Lệnh hữu ích cho rolling upgrades

~~~bash
rabbitmq-diagnostics check_if_node_is_quorum_critical

rabbitmq-diagnostics \
  check_if_new_quorum_queue_replicas_have_finished_initial_sync

# Tham khảo RabbitMQ upgrade guide cho pre-stop orchestration:
rabbitmq-upgrade await_online_quorum_plus_one
~~~

Lệnh cuối có thể được operator/automation sử dụng khi bảo trì; không phải thay thế mọi preflight khác. Nó không bảo đảm AZ-level tolerance nếu membership placement vốn đã sai.

## 30. Lab A — Ba nodes, ba members, thử mất một node

**Mục tiêu:** Kiểm chứng majority 2/3 và leader failover trong một RabbitMQ cluster **disposable**.

### 30.1. Chuẩn bị

- Ba RabbitMQ nodes đã join **cùng cluster**, không phải ba container độc lập.
- `rabbitmq-diagnostics cluster_status` báo đủ ba nodes.
- User/vhost riêng và permissions phù hợp.
- Queue lab `x-quorum-initial-group-size=3` với cả ba members online.
- Java lab ở mục 25 đã publish/ACK thành công.
- Mỗi node có data directory riêng, đủ disk và monitoring.

**Ba containers trên cùng laptop không phải ba availability zones.** Lab như vậy chỉ minh họa **broker-node failure**, không chứng minh AZ-level fault tolerance.

### 30.2. Các bước

1. Khai báo queue, chạy `rabbitmq-queues quorum_status` và ghi leader/followers.
2. Publish một ít messages có `messageId` duy nhất, đợi publisher confirms.
3. Stop **một** broker node thuộc group bằng orchestration của lab.
4. Nếu dừng leader, chờ leader election và client recovery.
5. Kiểm tra queue còn 2/3 members online và consumer/publisher eventually hoạt động trở lại.
6. Restart node cũ, đợi follower catch-up rồi xác nhận 3/3 healthy.
7. So sánh publish/consume latency trước, trong, sau failover.
8. **Không stop node thứ hai** trong lúc queue còn 2/3.
9. Chỉ dọn queue UUID thuộc lab sau khi kiểm tra hoàn tất.

### 30.3. Phiếu đánh giá

| Quan sát | Trước lỗi | Khi mất một node | Sau recovery |
| --- | --- | --- | --- |
| Configured members | 3 | 3 | 3 |
| Online members | 3 | 2 | 3 |
| Majority | 2 | 2 | 2 |
| Leader | … | Có thể đổi | … |
| Publisher confirm | Hoạt động | Có thể gián đoạn ngắn | Hoạt động |
| Consumer delivery | Hoạt động | Có thể redeliver | Hoạt động |
| Follower sync | Healthy | Một member offline | Healthy |

**PASS:** queue còn majority, client phục hồi và dữ liệu được đối soát. Không kỳ vọng zero-millisecond failover hoặc exactly-once delivery.

## 31. Lab B — Cluster năm nodes nhưng queue chỉ ba members

**Mục tiêu:** Phân biệt cluster size và group size.

~~~text
Cluster: rabbit@a1, rabbit@a2, rabbit@b1, rabbit@b2, rabbit@c1
AZ-A: a1,a2
AZ-B: b1,b2
AZ-C: c1

Queue N=3; một placement có thể xảy ra trước 4.4:
  members = a1,a2,b1
  AZ-A loss => còn 1/3, NO QUORUM
~~~

1. Tạo disposable cluster năm nodes, hoặc dùng cluster lab được sở hữu riêng.
2. Với RabbitMQ 4.3 hoặc cũ hơn, khai báo vài queues group size 3.
3. Lấy `quorum_status` của từng queue.
4. Map member node names sang AZ labels thực tế.
5. Tính `N - max(n_z) >= Q` cho từng queue.
6. Nếu có queue A/A/B, ghi nhận queue đó không chịu được AZ-A loss.
7. Đề xuất membership A/B/C; dùng `add_member` tới C, đợi sync, `delete_member` ở A thừa.
8. Đọc lại `quorum_status`, kiểm tra confirms.
9. Không dừng nguyên AZ nếu không có recovery plan và sự cho phép của cluster lab owner.

**Kết luận:** Cluster năm nodes không tự làm mỗi queue thành five-member queue; `balanced` leader locator không sửa layout members.

## 32. Lab C — RabbitMQ 4.4 AZ-aware placement

**Chỉ áp dụng cho RabbitMQ 4.4+**, yêu cầu node tags đã được broker nhận.

~~~ini
# Ví dụ trên node-A
node_tags.az = az-a

# Trên node-B: node_tags.az = az-b
# Trên node-C: node_tags.az = az-c
~~~

Kích hoạt với:

~~~ini
quorum_queue.member_placement_tag = az
~~~

Các bước:

1. Xác nhận broker version 4.4+.
2. Mỗi RabbitMQ node có tag `az` khớp failure domain vật lý.
3. Áp dụng cấu hình qua quy trình rolling/maintenance phù hợp.
4. Tạo một quorum queue **mới** group size 3.
5. Đọc `rabbitmq-queues quorum_status` và cột AZ.
6. Kiểm tra mỗi AZ được chọn có một member trong topology đủ ba AZ.
7. So sánh leader locator `client-local` với `balanced`: leader location có thể đổi nhưng membership distribution phải được kiểm tra riêng.
8. Đọc queue cũ trước khi bật placement tag và đừng tự kết luận nó đã migrate.
9. Kiểm tra fallback/warnings khi tag thiếu trong một lab riêng.
10. Chỉ sửa/xóa resources lab sau khi đã ghi kết quả.

**Caveat:** Gắn tags AZ khác nhau cho ba containers trên cùng laptop chỉ test **placement algorithm theo tags**, không test mất AZ vật lý.

## 33. Lab D — Five-member group qua ba AZ

~~~text
AZ-A: node-a1, node-a2
AZ-B: node-b1, node-b2
AZ-C: node-c1

Group N=5, majority Q=3
Desired distribution: 2/2/1
~~~

| Lỗi giả lập | Survivors | Quorum? |
| --- | ---: | --- |
| node-a1 chết | 4/5 | Có |
| AZ-A (a1,a2) mất | 3/5 | Có |
| AZ-B (b1,b2) mất | 3/5 | Có |
| AZ-C (c1) mất | 4/5 | Có |
| AZ-A và node-b1 mất | 2/5 | **Không** |
| AZ-A + AZ-B mất | 1/5 | **Không** |

Nếu lab không có plan phục hồi dữ liệu/quorum sau lỗi nhiều nodes, chỉ **tính toán và mô phỏng** mà không thực sự stop ba hoặc bốn nodes. Kết quả quan trọng là kiểm tra layout 2/2/1, không cố phá cluster.

## 34. Lab E — Thay member theo add–sync–remove

**Mục tiêu:** chuyển queue ba members từ layout A/A/B sang A/B/C mà không làm mất majority do maintenance.

~~~text
Before: rabbit@a1 (AZ-A), rabbit@a2 (AZ-A), rabbit@b1 (AZ-B)
Target: rabbit@a1 (AZ-A), rabbit@b1 (AZ-B), rabbit@c1 (AZ-C)
~~~

1. Xác nhận cluster lab healthy và queue có đủ online quorum.
2. Kiểm tra `rabbitmq-diagnostics check_if_node_is_quorum_critical` trên target maintenance node.
3. Kiểm tra disk/IO và network headroom ở AZ-C.
4. Thêm member `rabbit@c1` vào **queue lab** bằng `rabbitmq-queues add_member`.
5. Chờ follower initial sync hoàn thành, dùng `quorum_status` và diagnostics.
6. Kiểm tra source queue còn phục vụ publisher confirms.
7. Gỡ member thừa `rabbit@a2` bằng `rabbitmq-queues delete_member`.
8. Đọc lại status: group size quay về 3, members rải A/B/C.
9. Đo leader location, failover/confirm latency và disk catch-up.
10. Cleanup đúng resources lab sau khi đã đối soát.

### 34.1. Không xóa member cũ chỉ vì lệnh add đã trả thành công

Trong giai đoạn từ ba lên bốn members, majority tạm thời là **3**. Nếu member mới chưa sync ổn định hoặc source đã degraded, việc xóa member cũ có thể khiến queue không đủ followers khỏe. Mọi bước cần gate health/sync và preflight một node mỗi lần.

## 35. Monitoring: theo dõi cả membership và failure domains

Chỉ số `cluster_running_nodes=5` không đủ. Một queue có thể mất majority khi cluster vẫn còn nhiều broker nodes sống.

| Metric/tín hiệu gợi ý | Ý nghĩa | Khi nào cảnh báo? |
| --- | --- | --- |
| `quorum_members_configured` | Group size N | Khác target |
| `quorum_members_online` | Healthy online members | Nhỏ hơn majority |
| `quorum_members_by_az` | Members của queue trên từng AZ | Một AZ loss làm N-survivors thấp hơn Q |
| `quorum_leaders_by_node` | Phân bố leaders | Một node quá tải |
| `quorum_members_by_node` | Storage/replication concentration | Hotspot/member skew |
| `quorum_replica_sync_pending` | Follower đang catch-up | Unsafe maintenance |
| `quorum_leader_elections_total` | Churn của leader | Network/CPU instability |
| `rabbitmq_running_nodes` | Cluster health | Node offline |
| `publisher_confirm_latency_seconds` | End-to-end acceptance | p95/p99 tăng |
| `publisher_confirm_unknown_total` | Timeout / connection loss | Duplicate publication risk |
| `consumer_redeliveries_total` | Deliveries bị giao lại | Check inbox/ACK behavior |
| `queue_messages_ready/unacked` | Work backlog | Consumers chậm/mất |
| `broker_disk_free_bytes` | Capacity node | Replica catch-up risk |
| `broker_memory_used_bytes` | Broker pressure | Resource alarms |
| `cross_az_rtt_p99_ms` | Network giữa zones | Consensus latency tăng |
| `queue_unavailable_seconds` | Availability SLO | Majority loss |

**Các tên metric là ví dụ cho observability design**, không khẳng định RabbitMQ exporter cung cấp sẵn mọi tên. Một số cần kết hợp RabbitMQ Management/Prometheus, `quorum_status`, Kubernetes/cloud AZ mapping và metrics của ứng dụng.

### 35.1. Proactive AZ-failure risk audit

~~~text
For each quorum queue:
    N = configured member count
    Q = floor(N / 2) + 1
    for each availability zone z:
        survivors = N - membersInZone(z)
        if survivors < Q:
            ALERT "QUEUE_NOT_TOLERANT_OF_AZ", q, z

    if any member has UNKNOWN physical AZ:
        ALERT "UNKNOWN_FAILURE_DOMAIN", q

    if onlineCount < Q:
        ALERT "QUEUE_NO_ONLINE_MAJORITY", q
~~~

Alert đầu tiên là **nguy cơ cấu trúc ngay khi mọi nodes đều healthy**. Alert thứ hai là **sự cố đang diễn ra**. Hai loại phải có dashboards và response owners khác nhau.

### 35.2. Structured logs

~~~text
queue=orders.critical
vhost=/orders
groupSize=3
majority=2
leader=rabbit@orders-0
members=rabbit@orders-0,rabbit@orders-1,rabbit@orders-2
zones=az-a,az-b,az-c
onlineMembers=3
azFailureTolerance=PASS
quorumCriticalPreflight=PASS
~~~

Không log value PASS theo assumption. Dữ liệu phải lấy từ quorum status, node-to-AZ inventory và kết quả preflight thực. Tránh credentials, Erlang cookie, PII và message bodies nhạy cảm.

### 35.3. Các cảnh báo nên có

- Quorum queue không đủ online majority.
- Queue đang healthy nhưng **không chịu được bất kỳ một AZ outage** theo mapping hiện tại.
- Replica sync lag/initial sync pending kéo dài.
- Bảo trì dự kiến sẽ làm mất majority theo quorum-critical check.
- Leader/member concentration quá cao trên một broker node.
- Publisher confirm p99 hoặc unknown outcomes tăng trong migration.
- Disk/cross-AZ RTT p99 vượt ngân sách, leader election churn.
- Quorum queue chưa đạt target member count hoặc tag AZ bị thiếu/sai.

## 36. Runbook sự cố AZ outage hoặc queue không có quorum

### Bước 1 — Xác định phạm vi

Ghi RabbitMQ version, vhost, queues affected, node failures và AZ mapping. Một cluster có thể còn hoạt động trong khi chỉ **một nhóm queues** không có quorum.

### Bước 2 — Tính majority từng queue

Đọc configured member list, online members và current leader từ `quorum_status`, tính Q. Không chỉ nhìn tổng số RabbitMQ nodes còn sống.

### Bước 3 — Tách client outage khỏi queue outage

Nếu client không kết nối được node cũ nhưng queue vẫn có majority, kiểm tra DNS/load balancer, connection recovery và endpoint list trước khi thay membership. Client có thể kết nối broker node không host queue member.

### Bước 4 — Nếu còn majority

- Đợi/giám sát Raft leader election nếu leader vừa mất.
- Cho publishers reconnect; retry confirms UNKNOWN với stable event ID.
- Consumer dùng inbox/idempotency để xử lý redeliveries.
- **Không stop node thứ hai** khi queue 3 members đang ở 2/3.
- Phục hồi old follower, đợi incremental catch-up.
- Nếu node thật sự hỏng vĩnh viễn, lên kế hoạch add replacement và explicit member removal.

### Bước 5 — Nếu không còn majority

- Dừng maintenance và rollout khác.
- Ưu tiên phục hồi old members, volumes và network connectivity.
- Không cố publish bypass quorum hoặc xóa/redeclare queue.
- Kích hoạt incident response theo RTO/RPO; nếu dữ liệu không phục hồi, làm theo DR runbook có approvals, backups/outbox reconciliation.
- Không dùng mọi lệnh force/reset không có quy trình đánh giá data safety.

### Bước 6 — Điều tra placement sai

Sau khi queue phục vụ lại, tính lại AZ risk. Nếu layout A/A/B nhưng cần A/B/C, chỉ migration **khi cluster healthy**, theo add–sync–remove.

### Bước 7 — Khôi phục có giới hạn

Follower catch-up có thể tạo disk/network burst. Throttle publisher nếu broker bị resource alarms, quan sát confirms/unacked, quorum replication và publisher unknown retry rates.

### Bước 8 — Business reconciliation

Publisher confirms chưa rõ có thể tạo duplicate publications; consumer ACK lost có thể tạo redeliveries. Đối soát event IDs, inbox/outbox, DLQ và trạng thái nghiệp vụ. Raft HA không tự tạo exactly-once business processing.

### Bước 9 — Postmortem

Ghi member/AZ layout trước incident, thứ tự failovers, vì sao quorum mất, tag/policy/version, các alerts đã hoạt động, RTO/RPO thực tế, migration và tests cần bổ sung.

## 37. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Cluster 5 nodes còn 3, một queue unavailable | Queue đó chỉ có 1/3 members online | Kiểm tra `quorum_status`, mapping node |
| Queue có 3 members nhưng mất một AZ là chết | 2+ members cùng AZ | Re-layout A/B/C |
| Bật `balanced` mà AZ skew vẫn còn | Chỉ cân bằng leader | Member management / 4.4 zone tags |
| Chạy `rebalance quorum` mà replicas không đổi node | Lệnh chỉ thay leader | `add_member/delete_member` |
| Node mới join nhưng không có queue members | Member không tự tăng | Explicit grow/CMR nếu bật |
| CMR bật nhưng node crash không được replace ngay | Node failure không trigger reconciliation theo mặc định | Recovery/member removal policy |
| Queue khai báo trên một node load balancer bị skew | Pre-4.4 member set gồm declaring client node | Phân tán declare connections/migrate |
| Version 4.3 không hiểu `member-placement-tag` | AZ-aware placement chỉ từ 4.4 | Upgrade có kế hoạch hoặc quản lý membership thủ công |
| Node tags bị thiếu, placement rơi về mặc định | Không effective AZ mapping | Fix `node_tags.az`/policy, audit |
| Tags nhìn cân bằng nhưng actual AZ không | Metadata sai | So với infra/Kubernetes labels |
| Queue `PRECONDITION_FAILED` khi redeclare | Queue type/arguments khác | Không đổi queue qua redeclare |
| Raft leader thay liên tục | Network p99 jitter, node pressure | Cross-AZ RTT, CPU/disk, partitions |
| Publisher confirms chậm sau AZ spread | Consensus RTT/IO tăng | Sizing, I/O, network, không dồn replicas chỉ để giảm latency |
| Một follower không catch-up | Disk full/unavailable, network lỗi | Member status, disk logs, recovery plan |
| Không thể add/delete member | Queue thiếu majority hoặc target lỗi | Restore quorum, preflight |
| Unexpected leader hotspot | Leader locator client-local, restarts | Balanced policy/rebalance sau audit |
| K8s pods cùng node/AZ | Thiếu spread/anti-affinity | Pod scheduling/topology/PVC |
| Stop một node làm queue mất quorum | Queue đã degraded/queue member count thấp | Quorum-critical preflight |
| Replicas tăng disk sử dụng quá nhanh | Group size lớn, backlog, log/compaction | Capacity planning, monitor |
| Một AZ hỏng, client vẫn timeout dù queue 2/3 | Connection endpoint chết hoặc reconnect lag | Client recovery/LB, leader election |
| Quorum 3 members chạy trong cùng VM | Khác containers nhưng chung host failure | Khác physical hosts/AZ |
| Sau restore có duplicate message | Publisher unknown/consumer ACK lost | Stable event ID, inbox/idempotency |

### 37.1. Chẩn đoán một queue cụ thể

1. Đọc broker version/cluster node list.
2. Đọc quorum status: leader, configured members, online members.
3. Map mỗi member tới physical AZ và host.
4. Tính majority và condition sau mỗi AZ loss.
5. Kiểm tra có tag/policy 4.4 effective không.
6. Xem leader/member hotspots, disk/RTT/replication.
7. Kiểm tra queue group size, CMR config và history migration.
8. Nếu cần chỉnh, chọn safe add–sync–remove trong maintenance window.
9. Ghi kiểm chứng publisher confirm/consumer idempotency sau thay đổi.

## 38. Anti-patterns trong phân bố quorum queue members

| Sai lầm | Hậu quả | Cách thay |
| --- | --- | --- |
| “Cluster năm nodes có nghĩa mọi queue năm members.” | Queue có group size riêng, thường mặc định 3 | Kiểm tra `quorum_status` mỗi queue |
| “Ba replicas chắc chắn chịu mất một AZ.” | Hai members có thể cùng AZ | Dàn N=3 theo 1/1/1 |
| “Hai AZ đủ chịu mất AZ bất kỳ.” | Một AZ nắm majority | Dùng ba fault domains độc lập |
| “Rebalance leader cũng rebalance replicas.” | Membership không đổi | Membership add–sync–remove |
| “Chạy `queue-leader-locator=balanced` sẽ sửa AZ skew.” | Chỉ đổi leader selection | 4.4 member-placement-tag/member migration |
| “Node mới join thì tự host replicas của mọi queue.” | Existing queue membership không tự lớn hơn | Grow/CMR có kiểm soát |
| “CMR lập tức replace mọi node crash.” | Node failure tạm thời không phải trigger thông thường | Restore/explicit removal policy |
| “`node_tags.az` được hỗ trợ từ 4.3.” | AZ-aware placement thêm từ 4.4 | Version gate |
| “Tag AZ nhìn hợp lý là đúng.” | Metadata có thể sai actual AZ | So sánh cloud/K8s inventory |
| “Bật policy mới làm queues cũ tự migrate.” | Layout cũ có thể vẫn tồn tại | Audit quorum_status, migrate |
| “Tăng N từ 3 lên 4 giúp chịu hai node failures.” | Majority 3/4 vẫn chịu một fault | Dùng N=5 nếu cần hai |
| “Ba pods trên cùng host là độc lập.” | Host failure loại cả ba | Pod anti-affinity |
| “Pods spread là queue members cũng spread.” | Queue có subset members khác | Audit per queue |
| “PVC sẽ tự mount sang AZ khác khi site mất.” | Storage có topology constraints | Capacity/recovery theo surviving members |
| “Tăng lên 7 replicas luôn tốt.” | Raft I/O/RTT/footprint tăng | Failure model + benchmark |
| “Confirm ACK nghĩa tất cả followers đã persist.” | Raft cần majority chứ không phải all members | Hiểu quorum commit |
| “Raft replication thay database backup.” | Logical deletes/retention errors vẫn nguy hiểm | Outbox/backups/DR |
| “Mất majority cứ xóa rồi tạo queue lại.” | Có thể mất data vĩnh viễn | Restore old members trước |
| “Queue 2/3 online vẫn có thể tắt thêm một node.” | Chỉ còn đúng majority | Quorum-critical check |
| “Làm maintenance nhiều nodes cùng lúc.” | Dễ mất quorum | One-at-a-time, sync gates |
| “Cross-region WAN như LAN.” | Consensus RTT và partition risks | Đo p99, cân nhắc Federation/Shovel |
| “Node count cluster healthy là mọi queue healthy.” | Membership từng queue khác nhau | Per-queue majority status |
| “Publisher confirms đủ để xử lý business exactly-once.” | Có UNKNOWN/ACK loss | Outbox/inbox/idempotency |

## 39. Câu hỏi ôn tập

1. Phân biệt cluster node với quorum queue member.
2. Leader có phải bản sao cộng thêm ngoài group size không?
3. Một queue mặc định có mấy members nếu cluster đủ nodes?
4. Vì sao cluster 7 nodes không làm một queue mặc định có 7 members?
5. Công thức majority của Raft group N members là gì?
6. N=3 còn hai members online có phục vụ tiếp được không?
7. N=5 chịu tối đa bao nhiêu member failures?
8. Tại sao N=4 không hơn N=3 về số lỗi node có thể chịu?
9. Failure domain là gì? Cho ví dụ host, rack, AZ.
10. Ba Kubernetes pods trên một physical host có HA trước host failure không?
11. Một queue 3 members phân bố 2/1/0 có chịu AZ chứa hai members chết không?
12. Queue 3 members phân bố 1/1/1 có chịu một AZ bất kỳ chết không?
13. Queue 5 members bố trí 2/2/1 có majority bao nhiêu?
14. Vì sao 5 members bố trí 3/1/1 chưa chịu được mất AZ có ba members?
15. Chứng minh điều kiện `N - max(n_z) >= floor(N/2)+1`.
16. Hai AZ có bảo đảm chịu mất một AZ bất kỳ với Raft majority không?
17. `x-quorum-initial-group-size` có tác dụng gì?
18. Vì sao không nên khai báo queue trước khi cluster hình thành đủ nodes?
19. Default placement trước RabbitMQ 4.4 liên quan declaring connection node thế nào?
20. RabbitMQ 4.4 bổ sung AZ-aware placement bằng cơ chế gì?
21. `node_tags.az = az-b` khác `quorum_queue.member_placement_tag = az` ở chỗ nào?
22. `member-placement-tag` policy được ưu tiên so với queue argument ra sao?
23. Khi tags thiếu hoàn toàn, broker 4.4 có behavior nào?
24. AZ-aware member placement có bắt buộc declaring client node là member không?
25. `queue-leader-locator=balanced` thay đổi điều gì?
26. `rabbitmq-queues rebalance quorum` có di chuyển members không?
27. Vì sao CMR không phải instant replacement cho failed node?
28. Node mới join cluster có tự host members của existing queues không?
29. Tại sao cần `check_if_node_is_quorum_critical` trước khi stop broker?
30. Trong migration N=3 → N=4 → N=3, majority ở bước giữa là bao nhiêu?
31. Tại sao phải đợi follower initial sync trước khi remove old member?
32. Nếu leader chết nhưng còn 2/3 members, điều gì có thể xảy ra?
33. Publisher confirm ACK có nghĩa tất cả followers đã có dữ liệu chưa?
34. Vì sao node/AZ failover có thể dẫn đến duplicate delivery?
35. RabbitMQ client kết nối node không có member có thể dùng queue không?
36. Kubernetes pod spread và RabbitMQ member spread khác nhau thế nào?
37. Network RTT ảnh hưởng latency publisher confirms ra sao?
38. CMR và leader rebalancing có thể thay thế topology audit không?
39. Nếu mất majority, vì sao không nên xóa queue ngay?
40. Khi nào nên thiết kế multi-cluster DR thay vì kéo một cluster qua WAN?

## 40. Checklist trước production

### 40.1. Mục tiêu HA và phân bố thực tế

- [ ] Có SLA/RTO/RPO và failure tolerance target rõ (node/host/rack/AZ/region).
- [ ] Biết cluster size và quorum group size là hai giá trị riêng.
- [ ] Đã chọn N=3 hoặc N=5 theo yêu cầu và capacity, không chọn 4/6 theo cảm tính.
- [ ] Kiểm tra `Q=floor(N/2)+1` cho mọi queue quan trọng.
- [ ] Kiểm tra `N - max(n_z) >= Q` nếu muốn chịu mất một AZ bất kỳ.
- [ ] Với N=3 đã có ba failure domains độc lập (1/1/1).
- [ ] Với N=5 trên ba AZ đã cân nhắc layout 2/2/1.
- [ ] Có node-to-host-to-AZ inventory đáng tin.
- [ ] Không đánh đồng ba broker pods trong cùng host/AZ với HA theo AZ.

### 40.2. RabbitMQ placement và membership

- [ ] Ghi rõ broker version trong IaC/runbook.
- [ ] Chỉ dùng `member-placement-tag` trên RabbitMQ 4.4+.
- [ ] Có node tags chính xác trên từng RabbitMQ node.
- [ ] Kiểm tra effective policy/argument/config và precedence.
- [ ] Nếu tag thiếu/sai, có warning/alert.
- [ ] Đã kiểm tra `quorum_status` của toàn bộ queues quan trọng, kể cả existing queues.
- [ ] Không giả định `balanced` leader locator thay đổi member placement.
- [ ] Không coi leader rebalance là replica migration.
- [ ] Group size mới được khai báo khi cluster hình thành/healthy.
- [ ] Không redeclare queue như cách tăng group size.
- [ ] Membership migration dùng add–sync–remove và yêu cầu online quorum.
- [ ] Nếu dùng CMR, đã xác định target size, interval, auto-remove policy và giới hạn.
- [ ] Khi node chết vĩnh viễn, có runbook recovery/removal an toàn.

### 40.3. Hạ tầng và tài nguyên

- [ ] VMs/pods/physical hosts phân tán đúng failure domains.
- [ ] Kubernetes topology spread/anti-affinity labels match pods thực.
- [ ] PV/PVC/StorageClass hỗ trợ topology/recovery.
- [ ] Có disk/IOPS và network headroom khi một AZ mất.
- [ ] Có capacity cho follower catch-up/rebalancing và replicated backlog.
- [ ] Cross-AZ RTT p95/p99, packet loss đã được đo.
- [ ] Không stretch cluster qua network không ổn định nếu chưa có benchmark/DR design.
- [ ] Có bảo mật inter-node/client traffic, secrets và vhost permissions.
- [ ] Có backups/outbox/reconciliation độc lập với Raft replication.

### 40.4. Message và business correctness

- [ ] Publishers bật publisher confirms và xử lý ACK/NACK/UNKNOWN.
- [ ] Retry UNKNOWN giữ stable event ID và backoff.
- [ ] Consumers manual ACK sau business COMMIT.
- [ ] Có inbox/idempotency chống duplicate.
- [ ] Có transactional outbox khi producer vừa COMMIT DB vừa publish.
- [ ] Có DLQ/parking/retry budget/owner đối với failed events.
- [ ] Không xem publisher confirm là business completion.

### 40.5. Bảo trì và kiểm thử

- [ ] Trước bảo trì chạy quorum-critical health check đúng target node.
- [ ] Đợi initial replica sync hoàn tất trước khi gỡ member cũ.
- [ ] Bảo trì từng node, không làm mất majority đang degraded.
- [ ] Đã kiểm tra members, leaders, queue availability, disk và RTT monitoring.
- [ ] Có alert proactive về queues không chịu được AZ failure.
- [ ] Đã chạy lab single node failure/recovery với N=3.
- [ ] Đã thử cluster 5 nodes/queue N=3 và audit member placement.
- [ ] Với RabbitMQ 4.4+, đã kiểm thử zone-aware tags và cột AZ.
- [ ] Đã tính kịch bản N=5 bố trí 2/2/1 và giới hạn của nó.
- [ ] Đã thử member add–sync–remove trên resources lab.
- [ ] Có runbook lost quorum, client reconnect và business reconciliation.
- [ ] Không chạy destructive multi-node/AZ fault injection trên production hay cluster dùng chung.

## 41. Kết luận: placement mới quyết định queue chịu được sự cố nào

~~~mermaid
flowchart TD
    GOAL["Mục tiêu chịu mất một AZ"] --> SIZE{"Số members?"}
    SIZE -->|"N=3"| THREE["Một member trong mỗi AZ<br/>1 / 1 / 1"]
    SIZE -->|"N=5"| FIVE["Ba AZ theo phân bố<br/>2 / 2 / 1"]
    THREE --> V{"RabbitMQ version?"}
    FIVE --> V
    V -->|"4.4+"| TAG["Node tags + member-placement-tag"]
    V -->|"Trước 4.4"| MAN["Kiểm tra và chỉnh membership thủ công"]
    TAG --> AUDIT["quorum_status + map physical AZ"]
    MAN --> AUDIT
    AUDIT --> CHECK{"Mất bất kỳ AZ<br/>vẫn có majority?"}
    CHECK -->|"Đúng"| PASS["Đủ điều kiện topology HA<br/>tiếp tục benchmark/fault tests"]
    CHECK -->|"Sai"| FIX["Sửa placement/failure domains"]
~~~

Những kết luận quan trọng nhất:

1. **Quorum thuộc từng queue**, không chỉ cluster. Queue N=3 cần hai online members; N=5 cần ba.
2. **Replica placement theo failure domains** quyết định queue có sống sau AZ/rack failure không; ba members cùng AZ không phải AZ-level HA.
3. **Cluster size khác queue group size**. Cluster năm nodes không bảo đảm mỗi queue span đủ ba AZ.
4. **Leader location khác member placement**. `queue-leader-locator=balanced` và `rabbitmq-queues rebalance quorum` không tự sửa AZ-skew.
5. **RabbitMQ 4.4+** hỗ trợ zone-aware member placement bằng node tags và `member-placement-tag`; vẫn cần audit tags và existing queues.
6. **Membership operations cần quorum**, nên làm add–sync–remove khi cluster healthy. CMR không thay operator recovery cho mọi node failure.
7. **Cross-AZ Raft replication có latency và resource cost**; chọn N=3/5 theo failure model và benchmarking.
8. **Publisher confirms, consumer ACK, outbox/inbox** tiếp tục cần thiết; Raft HA không tự bảo đảm exactly-once business processing.
9. **Quan sát per-queue/per-AZ và quorum-critical preflight** là điều kiện vận hành quan trọng.

Một thiết kế đúng không chỉ nói “queue có ba bản sao”, mà có thể chứng minh: **mất bất kỳ miền sự cố đã lựa chọn, từng queue nghiệp vụ quan trọng vẫn còn majority, dữ liệu bền và có đường phục hồi an toàn**.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Quorum Queues: Group Size, Membership, Leader and AZ Placement](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — 4.4 Release Highlights (2026-10-20): AZ-aware Member Placement](https://blog.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release)
- [RabbitMQ — Version 4.3 Quorum Queues](https://www.rabbitmq.com/docs/4.3/quorum-queues)
- [RabbitMQ — Version 4.2 Quorum Queues](https://www.rabbitmq.com/docs/4.2/quorum-queues)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Cluster Formation](https://www.rabbitmq.com/docs/cluster-formation)
- [RabbitMQ — Production Deployment Checklist](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Grow-then-Shrink Upgrade](https://www.rabbitmq.com/docs/grow-then-shrink-upgrade)
- [RabbitMQ — Upgrading and Quorum-Critical Checks](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [Spring AMQP — Broker Configuration and QueueBuilder](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ — Distributed RabbitMQ: Cluster, Federation and Shovel](https://www.rabbitmq.com/docs/distributed)





