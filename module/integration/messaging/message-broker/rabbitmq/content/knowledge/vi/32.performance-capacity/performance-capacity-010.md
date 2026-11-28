# Phân bố queue, leader và tải giữa các node trong RabbitMQ

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Hiệu năng và dung lượng** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trong hệ thống nhắn tin bất đồng bộ dùng exchange, queue, binding, routing, Java Client hoặc Spring AMQP, khả năng xử lý không chỉ phụ thuộc số RabbitMQ nodes. Còn phải tính đường đi messages, vị trí queue leaders, replicas, loại queue, publisher confirms, consumer acknowledgements, prefetch, retry, dead-letter, network, CPU, RAM và disk.

Giả sử có một RabbitMQ cluster ba node:

- `rabbit@node-a`, `rabbit@node-b`, `rabbit@node-c`, mỗi node có CPU/RAM/disk/network tương đương.
- Service Orders publish 15.000 events/giây vào exchange `shop.events`.
- Có 300 queues, trong đó 240 quorum queues và 60 classic queues.
- Producer/consumer kết nối qua một load balancer trải tương đối đều trên A, B và C.
- Một job triển khai trước đó khai báo phần lớn queues khi kết nối tới node A.
- Dashboard thấy số connections của ba node bằng nhau, nhưng node A thường xuyên CPU cao, disk writes cao và publisher confirm latency tăng.

**Câu hỏi:** Tại sao số connections cân bằng mà node A vẫn quá tải? Có cần tăng số node, rebalance leaders, thay replica membership hay chia nhỏ một hot queue?

Đây là bốn thao tác **khác nhau**, tác động vào các giới hạn khác nhau. Nếu nhận định sai, bạn có thể tăng chi phí cluster nhưng không cải thiện throughput, thậm chí tạo thêm replication traffic.

### Sau bài học, bạn sẽ

1. Phân biệt **client entry node**, **queue/stream leader**, **follower/replica**, **metadata cluster** và **consumer node**.
2. Hiểu phân bố classic queue, quorum queue và stream: điều gì được nhân bản, điều gì là một bản dữ liệu duy nhất.
3. Chọn `queue_leader_locator=client-local` hoặc `balanced` phù hợp; hiểu giới hạn của chiến lược này.
4. Phân biệt **rebalance leader** với **thay đổi replica membership** và **thêm cluster node**.
5. Quan sát thực tế bằng `rabbitmqctl`, `rabbitmq-queues`, `rabbitmq-streams`, Prometheus và management UI.
6. Dựng capacity model có message size, throughput, replication factor, retention/backlog, consumer service time và peak headroom.
7. Thiết kế benchmark khách quan thay vì suy đoán từ số queue hay CPU trung bình.
8. Nhận diện **hot queue**, skewed leaders, skewed followers, network hop, đĩa chậm, retry storm và consumer bottleneck.
9. Lập runbook cân bằng tải an toàn, không vô tình phá quorum/queue availability.
10. Dùng Java/Spring AMQP để tạo topology đúng, dùng publisher confirms/acks và kiểm thử hiệu năng.

> **Phạm vi phiên bản:** Nội dung chủ yếu dành cho RabbitMQ 4.3+ và đề cập tính năng **AZ-aware quorum queue member placement** từ RabbitMQ 4.4. Với các releases cũ, đặc biệt RabbitMQ 3.x và classic queue mirroring, cần đọc tài liệu đúng release; không mang hướng dẫn mirror/`ha-mode` cũ vào RabbitMQ 4.x.

## 2. Năm lớp phân bố: đừng gộp làm một

```mermaid
flowchart TB
    P1["Order Publisher #1"] -->|"AMQP connection"| A["Node A - client entry"]
    P2["Order Publisher #2"] -->|"AMQP connection"| B["Node B - client entry"]
    C["Node C - client entry"] --> CA["Consumer"]
    A -->|"route operations"| QB["Queue Q leader tại B"]
    B --> QB
    QB -->|"replicate Raft log"| QA["Queue Q follower tại A"]
    QB -->|"replicate Raft log"| QC["Queue Q follower tại C"]
    QC -->|"deliver/ack theo topology"| CA
    M["Khepri metadata của cluster"] -.-> A
    M -.-> B
    M -.-> C
```

Sơ đồ là mô hình khái niệm. Các tiến trình thực tế phức tạp hơn và một node có thể đồng thời là nơi khách hàng kết nối, leader của queue X và follower của queue Y. Với quorum queue, một số đường delivery có thể được phục vụ từ replica phù hợp; mọi state changes quan trọng vẫn phải tuân theo leader/quorum semantics.

### 2.1. Các từ hay bị nhầm

| Khái niệm | Chính xác là gì? | Nếu cân bằng thì giải quyết |
| --- | --- | --- |
| **Client connection distribution** | TCP/AMQP connections và channels nối vào từng node | Chi phí socket, TLS, auth, channel/consumer process và traffic entry |
| **Queue leader distribution** | Node đang đóng vai trò leader của từng queue hoặc stream | Chi phí ghi, ordering, Raft coordination và một phần routing/delivery |
| **Replica/member placement** | Những nodes chứa bản sao dữ liệu của một quorum queue/stream | Disk/storage footprint, replication traffic, fault tolerance |
| **Consumer placement** | Consumers và listener workers đang kết nối node nào; queue replica nào phục vụ delivery | Dispatch latency, inter-node network, CPU/network ở consumer entrypoint |
| **Metadata distribution** | Definitions/vhosts/users/policies và cluster membership | Cluster management/availability, **không phải** toàn bộ queue payloads |
| **Load distribution** | CPU, Erlang schedulers, disk IOPS, fsync latency, RAM, network, queues, confirm/ack rate | Thực tế node nào đang nghẽn, không thể suy từ count alone |

**Cân bằng số lượng không bảo đảm cân bằng lượng công việc.** Một hot queue 20.000 messages/giây có thể nặng hơn 500 cold queues không có traffic. Một node giữ nhiều followers vẫn ghi dữ liệu xuống disk dù không giữ nhiều leaders.

### 2.2. Cluster RabbitMQ không tự chia tất cả queue data

- **Classic queue 4.x:** leader là bản queue data duy nhất; cluster peers biết queue definition nhưng không giữ message payload copy.
- **Quorum queue:** Raft group có leader và follower members. Mỗi queue có membership và majority riêng; thông thường nhóm mặc định tối đa ba members khi đủ nodes.
- **Stream:** append-only log, leader/writer và followers; mỗi stream hoặc partition của super stream có replica set riêng.
- **Khepri 4.3+:** cluster metadata Raft, độc lập với Raft group của các quorum queues.

Thêm node thứ tư **không tự làm mọi quorum queues có thêm member**. Mặc định membership được quản lý rõ ràng; tính năng **Continuous Membership Reconciliation (CMR)** có thể thử bổ sung khi được bật/cấu hình, nhưng không nên suy rằng mọi cluster đều bật tính năng này.

## 3. Vì sao leader location ảnh hưởng throughput?

### 3.1. Classic queue: một node giữ message data

```text
Node A                         Node B
Publisher A --- AMQP --->      classic.queue leader + disk
  |                 inter-node route
  +---------------------------------->

Node C
Consumer C  <--- inter-node delivery --- Node B
```

Ngay cả khi producer kết nối A và consumer kết nối C, queue classic nằm trên B vẫn phải xử lý trên B. Nếu B có disk I/O chậm hoặc queue quá nóng, chuyển thêm client connections sang A/C **không nhất thiết cải thiện** throughput của queue ấy.

Classic queue durable và persistent messages giúp khôi phục khi node giữ queue restart với data còn nguyên, **không replicate message sang A/C**. Tham số `queue_leader_locator` điều khiển initial leader placement, nhưng không có follower dữ liệu để tự takeover nếu B mất disk.

### 3.2. Quorum queue: leader ghi, followers cùng tốn tài nguyên

```mermaid
sequenceDiagram
    participant P as Publisher tại Node A
    participant L as Queue Q leader tại Node B
    participant F1 as Queue Q follower tại A
    participant F2 as Queue Q follower tại C
    P->>L: Publish operation
    L->>F1: Replicate Raft log
    L->>F2: Replicate Raft log
    F1-->>L: Replication progress
    F2-->>L: Replication progress
    L-->>P: Publisher confirm khi cam kết theo queue semantics
```

Quorum leader xử lý state changes theo Raft và phối hợp replication. Followers cũng cần CPU, network, disk để ghi và catch up. Do vậy **chỉ rebalance leader** có thể giảm CPU đỉnh ở node nóng nhưng **không làm giảm tổng lượng dữ liệu phải nhân bản** hoặc tự chuyển followers sang node khác.

Nếu cluster có ba nodes, một quorum queue ba members **đã có data ở cả ba nodes**. Dù leader chuyển từ A sang B, cả ba vẫn chịu replication disk footprint cho queue đó.

### 3.3. Stream: leaders, follower reads và data locality

Stream leader nhận writes và replicate tới các follower replicas. Với RabbitMQ Stream Protocol:

- Publisher nên kết nối trực tiếp tới node chứa stream leader để giảm inter-node hop.
- Consumer có thể đọc từ **leader hoặc follower replica**, nên phân phối readers sang replicas giúp giảm tải leader.
- Stream client libraries hỗ trợ metadata/topology discovery, có thể tự kết nối node phù hợp.
- Load balancer trả ngẫu nhiên một broker node có thể phá locality; nếu node không giữ member của stream, **stream consumer có thể không hoạt động** qua node ấy.
- Super stream gồm nhiều partitions; **mỗi partition** có leader/replica group riêng, tăng mức song song so với một stream đơn.

Không nhầm stream protocol với AMQP 0-9-1 classic/quorum queue connections: AMQP operations có thể được broker route từ entry node đến queue leader/replica phù hợp.

### 3.4. Một hot queue không thể “được chia CPU đều” chỉ vì nhiều nodes

Ví dụ:

```text
Cluster: node A, B, C, D, E
  - 1 quorum queue: payments.hot (3 members ở A/B/C)
  - 100 consumers chia vào 5 nodes
  - 1 exchange chính gửi 25.000 messages/giây vào payments.hot

Node A là queue leader; B/C là followers.
D/E chỉ là client entrypoints, không giữ member của payments.hot.
```

Thêm node F hoặc thêm nhiều connections ở D/E có thể mở rộng socket/caller capacity nhưng **không tự nhân bản hoặc chia một queue leader thành nhiều leader đồng thời**.

Nếu một queue đơn trở thành write bottleneck, các lựa chọn có kiểm soát gồm:

1. Tối ưu message size/publish batching, confirms, consumer latency và storage/network.
2. Kiểm tra liệu **queue là bottleneck** hay consumer/DB mới là bottleneck.
3. Chia workload thành **nhiều queues/partitions** theo hash business key (`orderId`, `tenantId`) nếu chấp nhận ordering theo key thay vì global ordering.
4. Với append-only event log và replay, cân nhắc super streams/partitioned streams.
5. Cân bằng leaders/replicas của các **partitions mới** qua nodes.

**Không đổi một quorum queue thành classic queue chỉ để cải thiện throughput** nếu dữ liệu cần HA; đây là thay đổi durability/fault tolerance, không phải tối ưu vô hại.

## 4. `queue_leader_locator`: chọn leader khi tạo queue

### 4.1. Hai chiến lược chính

RabbitMQ có setting `queue_leader_locator`, policy key `queue-leader-locator` và optional queue argument `x-queue-leader-locator`.

| Giá trị | Cách chọn ban đầu | Phù hợp khi | Cần biết |
| --- | --- | --- | --- |
| `client-local` | Ưu tiên node mà client khai báo queue đang kết nối | Queue ngắn hạn, declare connections tự cân bằng | Nếu job provisioning chỉ nối A, leaders dễ dồn về A |
| `balanced` | Chọn node đang có ít queue leaders; với rất nhiều queues có thể chọn ngẫu nhiên | Provision tập queue lớn, admin connections không cân bằng | Cân theo **số leader**, không phải CPU/byte workload; thêm network hops |

Theo RabbitMQ clustering guide, ở mức dưới khoảng **1.000 queues trong cluster** (ngưỡng mặc định), `balanced` cố chọn node ít queues/leaders tương ứng; ở mức lớn hơn, có thể **chọn ngẫu nhiên** để tránh chi phí đếm chính xác. Đây là cơ chế heuristic, **không phải trình tối ưu CPU hoặc disk IOPS theo thời gian thực**.

`client-local` thường là **default**. Nếu ứng dụng có load balancer phân phối các kết nối đang declare queues đồng đều, default có thể đã cho kết quả tốt. Nếu Terraform/IaC chỉ kết nối một broker node, đặt `balanced` giúp tránh một số phân bố lệch lúc khởi tạo.

### 4.2. Cấu hình cluster-wide trong `rabbitmq.conf`

```ini
# Áp dụng cho lựa chọn leader của các queues được khai báo mới.
queue_leader_locator = balanced
```

Cấu hình node-local cần được rollout nhất quán theo quản lý cấu hình của cluster. Nó **không chuyển toàn bộ leaders hiện hữu ngay khi thay file**, và không sửa members của quorum queues hiện có.

### 4.3. Cấu hình bằng policy

```bash
# Lab: áp dụng cho queues có tên bắt đầu bằng shop.orders.
# Đây là thao tác thay đổi policy, chỉ chạy với approval phù hợp.
rabbitmqctl set_policy -p /shop \
  orders-leader-placement '^shop\.orders\.' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues

# Xác minh policy:
rabbitmqctl list_policies -p /shop
```

Chính sách phù hợp khi muốn lựa chọn các queues theo vhost/name mà không đóng cứng mọi application-specific queue arguments. Một policy **không bảo đảm chuyển leader ngay lập tức** của queue đã tồn tại; cần kiểm tra behavior theo queue type/version, cân nhắc rebalance riêng.

### 4.4. Chỉ định bằng Java Client lúc khai báo

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);
args.put("x-queue-leader-locator", "balanced");

channel.queueDeclare(
    "shop.orders.priority",
    true,  // durable
    false, // exclusive
    false, // autoDelete
    args
);
```

Đây là đoạn code minh họa với `channel` đã mở. Tùy chọn `x-queue-leader-locator` là argument optional; tài liệu RabbitMQ ưu tiên policy/config vì application thường **không nên cố định quyết định vận hành trong code**. Queue type là thuộc tính khai báo, không được thay tại chỗ bằng redeclare.

### 4.5. Spring AMQP khai báo quorum và leader locator

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QueuePlacementConfiguration {

    @Bean
    Queue ordersCriticalQueue() {
        return QueueBuilder
            .durable("shop.orders.critical")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            // Thích hợp cho lab; production nên ưu tiên policy vận hành.
            .withArgument("x-queue-leader-locator", "balanced")
            .build();
    }
}
```

Bean `Queue` mô tả topology, còn `RabbitAdmin` có thể declare queue khi ứng dụng start. Nếu cấu hình runtime là consumer read-only, hãy provision trước queue bằng IaC; đừng cấp `configure=.*` cho runtime user chỉ vì Spring tự declare topology.

### 4.6. Raft leader election không bắt buộc tuân thủ 100% gợi ý ban đầu

Với quorum queues và streams, `queue_leader_locator` là **gợi ý vị trí ban đầu**; quá trình Raft leader election có yếu tố phi tất định. Queue member được đặt trên node gợi ý theo khả năng, nhưng leader cuối cùng có thể khác, nhất là sau restart/failover.

**Đừng viết test: "leader phải là node B mọi lần"**. Test nên kiểm tra phân bố trung bình, majority members, workload metrics và SLA.

### 4.7. Những điều không nên dùng nữa

Các setting `queue_master_locator`, `queue-master-locator` và `x-queue-master-locator` là cơ chế cũ, hỗ trợ tương thích với classic queues nhưng đã **deprecated**. Trong RabbitMQ 4.x không dùng `ha-mode`/`ha-sync-mode` để mirror classic queues; classic queue mirroring đã bị loại bỏ.

## 5. Member placement: ai lưu dữ liệu và chịu lỗi node?

### 5.1. Quorum queue group size không bằng cluster size

Giả sử cluster năm nodes A/B/C/D/E:

```text
Quorum queue Q1 -> A B C (leader A, followers B/C)
Quorum queue Q2 -> B D E (leader E, followers B/D)
Quorum queue Q3 -> A C D (leader D, followers A/C)

Mỗi queue có 3 members, majority=2.
Node E có Q2 member nhưng không có Q1/Q3 message copies.
```

**Một cluster năm nodes không có nghĩa mọi queue có năm replicas.** Với ba members, queue thường chịu được hỏng **một** member. Group size năm có thể chịu hai member failures nhưng tốn thêm disk/network/consensus overhead.

| Queue replica group size | Majority | Có thể mất tối đa | Ghi chú |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Không có HA dù queue type là quorum |
| 2 | 2 | 0 | Không tăng fault tolerance so với 1 |
| 3 | 2 | 1 | Lựa chọn thực tế phổ biến |
| 4 | 3 | 1 | Overhead tăng nhưng chịu lỗi không hơn 3 |
| 5 | 3 | 2 | Dùng khi SLA/failure domains yêu cầu |

Công thức: `majority(N) = floor(N/2) + 1`. Đếm **queue members**, không phải tổng nodes đang chạy.

### 5.2. Thêm node không tự bổ sung members

`rabbitmqctl join_cluster` làm node tham gia metadata cluster. Nó **không tự đem bản sao của mọi quorum queue và stream** vào node mới. Quorum membership có thể được điều chỉnh bằng `rabbitmq-queues`; streams có CLI riêng.

```bash
# Read-only:
rabbitmq-queues quorum_status --vhost /shop shop.orders.critical

# WRITE OPERATIONS — chỉ trong lab hoặc change window:
rabbitmq-queues add_member -p /shop \
  shop.orders.critical rabbit@node-d

rabbitmq-queues delete_member -p /shop \
  shop.orders.critical rabbit@node-a

# Thêm members cho nhiều quorum queues dựa trên selector:
rabbitmq-queues grow rabbit@node-d all \
  --vhost-pattern '^/shop$' \
  --queue-pattern '^shop\.orders\.'
```

Cần có **majority hiện tại** để thay đổi membership. Sau `add_member`, replica mới phải đồng bộ log trước khi coi là healthy. Đừng gỡ member cũ ngay khi replica mới còn lag, hoặc thay đổi nhóm từ 3 thành 4 chỉ vì thấy node nhàn rỗi mà không đánh giá overhead và quorum.

Lệnh `grow` ở trên chỉ là ví dụ cú pháp; việc chỉnh vhost regex cần theo exact vhost names và CLI version. Không áp dụng indiscriminately mọi queue trong production.

### 5.3. Continuous Membership Reconciliation (CMR)

RabbitMQ có tùy chọn **Continuous Membership Reconciliation** cho quorum queues, giúp leaders định kỳ so membership hiện có với target group size và cố bổ sung members lên nodes phù hợp nếu đang thiếu.

**Không hiểu CMR là auto load balancer toàn cluster:**

- Nó bổ sung member khi **số lượng replicas dưới target**, không tự di chuyển tất cả members mỗi khi CPU lệch.
- Không tự giảm membership theo mọi kịch bản decommission.
- Cần cấu hình/đánh giá phiên bản và giám sát status để biết nó có chạy hay không.
- Không áp dụng mặc định cho mọi stream theo cùng cách; stream replica management có tooling riêng.

### 5.4. AZ-aware placement từ RabbitMQ 4.4

Trước RabbitMQ 4.4, default replica placement có thể phân bố members mà **không hiểu AZ**. Ví dụ cluster năm nodes (AZ1 có hai, AZ2 có hai, AZ3 có một) chọn ba members nhưng vô tình hai member cùng AZ1: mất AZ1 sẽ làm queue chỉ còn 1/3.

RabbitMQ 4.4 hỗ trợ **AZ-aware quorum queue member placement** bằng node tags:

```ini
# Trên mỗi node đặt giá trị az tương ứng hạ tầng:
node_tags.az = az1

# Áp dụng cùng tên tag trên các nodes:
quorum_queue.member_placement_tag = az
```

Trên node ở AZ2 thay `az1` thành `az2`, và node AZ3 thành `az3`. Khi tính năng được hỗ trợ/cấu hình, members có thể trải qua các giá trị tag nhằm tăng khả năng chịu lỗi AZ. RabbitMQ cũng có policy key `member-placement-tag` hoặc queue argument `x-member-placement-tag`.

**Quan trọng:**

- AZ-aware placement ảnh hưởng **lựa chọn members khi khai báo**; không mặc định tự di chuyển queue replicas cũ.
- Nếu node tags sai hoặc node nằm cùng physical failure domain, không có fault tolerance mong muốn.
- Có thể xem thông tin AZ qua `rabbitmq-queues quorum_status` trên release hỗ trợ.
- Không làm quen với 4.4 setting rồi áp dụng cho 4.3 mà không kiểm tra release.
- Một queue có ba members trên ba nodes khác nhau **chưa đủ** chống mất AZ nếu ba nodes ở cùng AZ.

### 5.5. Stream replica management riêng

```bash
# Read-only:
rabbitmq-streams stream_status -p /shop shop.audit.stream

# WRITE OPERATIONS — theo runbook/version:
rabbitmq-streams add_replica -p /shop \
  shop.audit.stream rabbit@node-d

rabbitmq-streams delete_replica -p /shop \
  shop.audit.stream rabbit@node-a
```

Stream có `x-initial-cluster-size` khi khai báo, dữ liệu append-only/retention và I/O profile khác quorum work queue. Đừng chạy `rabbitmq-queues add_member` trên stream và kỳ vọng đúng; dùng `rabbitmq-streams` CLI.

## 6. Rebalance leaders: thay vai trò, không phải nhân dữ liệu mới

### 6.1. Vì sao leaders bị lệch?

- Một provisioning job khai báo 200 queues qua node A và dùng `client-local`.
- Node B/C từng offline lúc tạo queues.
- Sau sự cố Raft elections, nhiều leaders tạm chuyển về cùng một node.
- Sau rolling upgrade, cluster đã hoạt động bình thường nhưng leaders chưa phân bố lại.
- Scale-out node D/E không tự chuyển existing queue leaders sang đó.
- Queue/stream members chỉ nằm trên tập nodes hẹp, nên không có leader candidates ở các nodes còn lại.

### 6.2. `rabbitmq-queues rebalance`

```bash
# WRITE OPERATIONS: chỉ chạy trong lab/changewindow,
# cân bằng leaders của quorum queues:
rabbitmq-queues rebalance quorum

# Giới hạn theo vhost/queue name để giảm blast radius:
rabbitmq-queues rebalance quorum \
  --vhost-pattern '^/shop$' \
  --queue-pattern '^shop\.orders\.'

# Theo CLI có hỗ trợ, các queue type có thể chọn:
rabbitmq-queues rebalance all
rabbitmq-queues rebalance stream
rabbitmq-queues rebalance classic
```

**Lệnh rebalance leader không tự thêm member cho quorum queues/streams.** Nếu queue Q chỉ có replicas ở A/B/C, rebalance của Q không thể đặt leader trên D nếu D không có member của Q.

`rebalance classic` có semantics/mức gián đoạn khác `rebalance quorum`: vì classic queue không có follower replicated, thay vị trí leader/queue có thể động đến dữ liệu và availability; phải đọc docs đúng release và đánh giá impact trước khi dùng. Không giả định mọi loại queue có Raft leader handoff giống nhau.

### 6.3. Before/after không chỉ đếm leaders

| Chỉ số | Trước | Sau | Nhận xét |
| --- | ---: | ---: | --- |
| Quorum queue leader count trên A | 160 | 85 | Phân bố đều hơn về số lượng |
| Trên B | 40 | 78 | B nhận thêm leader |
| Trên C | 40 | 77 | C nhận thêm leader |
| A CPU p95 | 90% | 75% | Có thể cải thiện, phải đo bằng tải thực |
| A disk write throughput | 180 MB/s | 160 MB/s | Followers vẫn ghi, không giảm đồng đều |
| Confirm p95 | 300 ms | 120 ms | Chỉ là kết quả giả định của benchmark |
| Business throughput | 8.000/s | 9.200/s | Đo end-to-end, tránh suy từ counts |

Các số trên **hoàn toàn minh họa**. Trong thực tế CPU có thể **không giảm** nếu A vẫn giữ follower members của mọi hot queues, hoặc một queue nặng vẫn là leader trên A sau rebalance.

### 6.4. Trình tự an toàn trước khi rebalance

1. Xác định node nóng ở CPU/disk/network hay chỉ nhiều connections.
2. Xác nhận cluster/quorum queues/streams healthy; không rebalance lúc mất majority hoặc disk alarm chưa xử lý.
3. Thu baseline leader count **và** hot queue throughput/bytes, confirm latency, Ready/Unacked, client errors.
4. Phân tích replica membership: target nodes có đủ members để leader chuyển đi không?
5. Giới hạn theo vhost/queue pattern thay vì chạy `rebalance all` đầu tiên.
6. Tránh cùng lúc rolling node restart, CMR/grow/shrink và tăng consumer concurrency.
7. Chạy trong window có rollback/runbook, canary subset nếu được.
8. Quan sát election, producer confirms, consumer reconnect/redelivery, queue latency.
9. Đợi ổn định; đo before/after theo cùng traffic profile.
10. Nếu vẫn còn hot spot, dùng partitioning hoặc thêm capacity/storage thay vì rebalance đi rebalance lại.

**Không chạy lệnh chỉ vì “mỗi node phải có đúng số leaders như nhau”.** Đích là SLO, headroom và fault tolerance thực tế.

## 7. Phân bố client connections khác phân bố leader

### 7.1. AMQP 0-9-1 client có thể kết nối node bất kỳ

RabbitMQ cho phép AMQP clients kết nối một node trong cluster và truy cập queues có leader ở node khác. Broker route operation qua inter-node network. Điều đó giúp sử dụng load balancer cho nhiều client connections nhưng có **chi phí network hop và Erlang routing**.

Ví dụ:

```text
Publisher -> LB -> Node C
                |
                +--> Node A: queue Q leader
                               |
                               +--> Node B/C: Q followers
```

Có thể tối ưu giảm hops khi biết topology/queue leader, nhưng không dùng fixed node affinity gây single-point-of-failure nếu SLA yêu cầu HA. Khi Q leader đổi do election, hardcoded locality trước đó có thể trở thành routing từ xa.

### 7.2. Load balancer không tự phân bố queue leaders

Một LB round-robin chia **client connections**, không tự gọi `rabbitmq-queues rebalance`, không di chuyển queue processes và không thay đổi replica sets. Nếu job IaC chỉ dùng một fixed hostname qua bypass LB để declare, queue leaders vẫn có thể lệch.

Để giảm skew:

- Dùng `queue_leader_locator=balanced` cho nhóm queues phù hợp.
- Dùng multiple endpoint list hoặc load balancing cho client connections.
- Cân nhắc pin một số latency-sensitive clients gần queue leader **chỉ khi có phương án failover**.
- Đảm bảo node names/DNS/TLS certificates hỗ trợ reconnect sang những nodes khác.
- Benchmark network/CPU inter-node khi tăng số cross-node deliveries.

### 7.3. Spring Boot nhiều addresses không phải sharding

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a.internal:5671,rabbit-b.internal:5671,rabbit-c.internal:5671
    virtual-host: /shop
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 8
        prefetch: 32
```

`addresses` cho Spring Boot nhiều AMQP endpoints khi tạo/reconnect connection. **Nó không tạo ba queue shards**, không chuyển queue leaders và không tự chia một stream thành partitions. Spring listener concurrency tăng số consumers/in-flight processing, nhưng nếu queue leader/disk/DB đã nghẽn thì tăng concurrency không bảo đảm tăng throughput.

Trong production, tiếp tục dùng least-privilege service credentials, AMQPS verification, publisher confirms và consumer ack/idempotency. Đừng scale consumer để chữa lỗi thiếu publisher routing/confirm.

### 7.4. Exclusive và temporary queues

Các queue `exclusive` (thường auto-delete/server-named) gắn với declaring client connection và được đặt **client-local** bất kể `queue_leader_locator`. Chúng có semantics vòng đời khác long-lived durable/quorum queues; không cố cân bằng riêng exclusive queue leaders bằng cách đổi policy mà kỳ vọng behavior thay đổi.

Queues tạm quá nhiều có thể gây metadata churn và CPU load cho cluster, nhất là khi client reconnect liên tục và tạo queue mới. Dùng RPC direct reply-to hoặc mô hình phù hợp khi cần reply patterns thay vì tạo vô hạn temporary queues.

## 8. Đo tải thực tế trước khi quyết định di chuyển queue

### 8.1. Những gì cần lấy từ RabbitMQ CLI

Các ví dụ dưới **chỉ đọc**, trừ khi đã ghi rõ thao tác thay đổi ở phần khác. Chạy trong môi trường có quyền quản trị phù hợp:

```bash
# Kiểm tra cluster membership và nodes online.
rabbitmq-diagnostics cluster_status

# Queue count/type/backlog/consumer state theo vhost.
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged consumers state

# Liệt kê những queue có leader ở node được chọn:
rabbitmqctl -n rabbit@node-a list_queues -p /shop --local \
  name type messages_ready messages_unacknowledged consumers

# Kiểm tra node có thể bảo trì mà không mất quorum hay không.
rabbitmq-diagnostics -n rabbit@node-a \
  check_if_node_is_quorum_critical

# Chi tiết Raft members/leader và health của một quorum queue:
rabbitmq-queues quorum_status -p /shop shop.orders.critical

# Stream leader/replicas/catch-up:
rabbitmq-streams stream_status -p /shop shop.audit.stream

# Kết nối từ client vào node đang khảo sát:
rabbitmqctl -n rabbit@node-a list_connections \
  name peer_host user state
```

**Lưu ý:**

- `list_queues --local` lọc theo **queue leader location**, không liệt kê tất cả follower replicas trên node. Đếm followers phải dùng queue/stream status hoặc management metrics phù hợp.
- `messages_ready` không gồm `messages_unacknowledged`; cả hai cùng liên quan backlog.
- `quorum_status`/`stream_status` mới chứng minh membership/leader của từng đối tượng cụ thể.
- `check_if_node_is_quorum_critical` giúp đánh giá bảo trì, **không chứng minh** một classic queue trên node đó có replica để thay thế.
- Chạy CLI trên đúng node hoặc dùng `-n`; output có thể phụ thuộc permission/cluster health và version.
- Tạo bảng counts bằng cách tổng hợp các kết quả read-only ở mọi node, không dựa vào một CLI liệt kê local trên node A để suy cho B/C.

### 8.2. Dashboard quản trị có ích nhưng chưa đủ

RabbitMQ Management UI/HTTP API cho biết queues, leader/node, policy, consumers và nhiều metrics. Tuy nhiên:

- Đếm số queues/leader theo node chỉ cho biết **độ lệch về số lượng**.
- Nếu phần lớn traffic chạy qua 2–3 queues, một nhóm leader nhỏ vẫn có thể tạo phần lớn CPU/disk/network.
- Đồ thị **CPU trung bình theo VM** có thể che một Erlang scheduler/process đang nghẽn.
- Queue depth giảm có thể do consumer nack/requeue hay TTL/retention, chưa chắc business xử lý thành công.
- Một quorum queue có leader trên B nhưng followers trên A/C vẫn tạo disk writes và network.

Để xác định hot queue, cần đo theo **rates (msg/s, bytes/s), message size, consumer ack latency, disk read/write và resource alarms** — không chỉ số message hiện có.

### 8.3. Prometheus: broker metrics theo node và theo queue

RabbitMQ plugin `rabbitmq_prometheus` thường cung cấp endpoint `/metrics` trên cổng `15692`. Với nhiều queues, ưu tiên `/metrics/detailed` chỉ lấy families cần thiết:

```bash
# Read-only, cổng phải được bảo vệ bằng network policy/firewall:
curl --fail --silent --show-error \
  'http://rabbit-a.internal:15692/metrics'

# Lấy queue metrics có giới hạn theo vhost và family:
curl --fail --silent --show-error \
  'http://rabbit-a.internal:15692/metrics/detailed?vhost=/shop&family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics'
```

Trong một số môi trường cần URL-encode vhost trong query string. Endpoint `/metrics/detailed` hỗ trợ tham số `family` và `vhost`, một filter `queue` dạng regex. Tránh bật thu thập tất cả per-object metrics cho hàng chục nghìn queues khiến exporter/Prometheus cũng thành bottleneck.

Metrics thường gặp theo tài liệu RabbitMQ Prometheus:

| Metric/family | Cần xem | Ý nghĩa |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Theo queue và node | Ready backlog |
| `rabbitmq_detailed_queue_messages_unacked` | Theo queue và node | Deliveries chưa ack |
| `rabbitmq_detailed_queue_messages` | Theo queue và node | Total queue depth |
| `rabbitmq_detailed_queue_process_reductions_total` | Theo queue leader/process | Erlang reductions, một chỉ báo hoạt động CPU logic |
| `queue_delivery_metrics` | Theo queue | Delivery/ack/redelivery counters |
| `node_metrics`, `node_persister_metrics` | Theo node | Memory/process limits, file descriptors, I/O |
| System metrics từ node exporter | Theo node | CPU, disks, filesystem bytes, network throughput |
| `rabbitmq_detailed_queue_consumers` hoặc queue_consumer_count family | Theo queue | Consumer registrations |

**Đọc tên series và labels thật** từ exporter: metric names khác giữa `/metrics` (prefix `rabbitmq_`) và `/metrics/detailed` (prefix `rabbitmq_detailed_`). Đừng tính tổng cùng một queue nhiều lần khi scrape nhiều nodes/replicas nếu metric đó phản ánh cùng số liệu chung; hiểu metric ownership và deduplication rule trước khi tổng hợp.

### 8.4. Phân bố có thể đẹp trên giấy nhưng lệch resource

Giả sử ba nodes đều có 80 quorum queue leaders:

| Chỉ số minh họa | Node A | Node B | Node C |
| --- | ---: | ---: | ---: |
| Leader count | 80 | 80 | 80 |
| Hot leaders có workload cao | 10 | 1 | 0 |
| CPU p95 | 92% | 48% | 45% |
| Disk write (MB/s) | 190 | 110 | 105 |
| Erlang scheduler run queue | 12 | 2 | 2 |
| Publisher confirm p95 (ms) | 280 | 50 | 52 |

**Kết luận không phải** “leaders cân bằng nên CPU A bất thường ở OS”. Kiểm tra 10 hot queues đang đặt leader ở A, followers và data locality, message size, persistent writes, GC, compaction, I/O queue, cluster internode traffic. Rebalance một số **hot leaders** có thể hữu ích, nhưng nếu hot traffic tập trung trong **một queue**, phải giải bài toán partitioning.

### 8.5. Phân biệt follower disk pressure với leader pressure

Một node giữ nhiều quorum followers có thể:

- Có disk write throughput rất cao dù không làm leader nhiều queues.
- Bị thiếu free disk do backlog/retention và raft log/segment footprint.
- Bị replication catch-up khi node vừa rejoin, tạm tăng network receive/disk write.
- Có publisher confirms chậm do quorum commit liên quan followers bị chậm.
- Gặp memory/disk alarms, block publishers dù số client connections ít.

Nếu A chịu disk pressure do có nhiều followers, **rebalance leaders sang B/C không tự giảm số followers trên A**. Cần capacity/retention review, kiểm tra membership placement hoặc upgrade storage; mọi thay đổi replica phải giữ quorum.

## 9. Capacity model: tính theo bytes và đỉnh tải

### 9.1. Các biến tối thiểu

Định nghĩa:

- `λ`: messages/giây được publish vào workload.
- `S`: kích thước payload trung bình (bytes); nên có cả p95/p99 size.
- `F`: số bản queue/stream replicas (1 classic, 3 quorum mặc định phổ biến).
- `R`: retention/backlog dự kiến tính bằng giây.
- `P`: số partitions/queues dùng để chia một workload nếu có.
- `μ`: throughput xử lý thực tế của một consumer (messages/giây).
- `C`: số consumer instances/threads được xử lý đồng thời.
- `H`: mức headroom dự kiến (ví dụ 30%, phải validate).
- `A`: số queue đích nhận cùng một message từ exchange (fanout amplification).

**Mọi công thức dưới đây là ước lượng sớm**, không thay benchmark. RabbitMQ lưu metadata, indices, Raft logs, segments, timestamps, x-death và overhead; write amplification/compaction khác giữa classic/quorum/stream.

### 9.2. Ước lượng ingress và replication bandwidth

Đối với **một đích queue**:

\[
B_{\mathrm{ingress}} \approx \lambda S
\]

Với replicated queue có `F` members, tổng payload bytes được **ghi trên tất cả replicas** có cận dưới mang tính lý tưởng:

\[
B_{\mathrm{replicated\ storage}} \gtrsim F\lambda S
\]

Và traffic leader gửi tới `F-1` followers có cận dưới ước lượng:

\[
B_{\mathrm{leader\ outbound}} \gtrsim (F-1)\lambda S
\]

Đây **không phải công thức network exact**: Raft, TCP, TLS, AMQP, compaction, retries, writes và compression/batching có overhead hoặc thay đổi profile thực.

**Ví dụ:** 10.000 messages/giây × 2 kB/message (2.000 bytes, hệ decimal):

- Payload ingress khoảng **20 MB/s**.
- Quorum queue có 3 replicas ⇒ tổng payload được ghi khoảng **60 MB/s** trên các replicas, *chưa tính* overhead.
- Leader phải truyền payload tương ứng ít nhất khoảng **40 MB/s** tới hai followers, *chưa tính* protocol overhead.
- Nếu event cùng lúc route tới **hai** quorum queues giống nhau, số copies và I/O tăng tương ứng — không xem exchange fanout là miễn phí.

### 9.3. Ước lượng dung lượng backlog

Nếu không có consumer xử lý trong một giờ và producer vẫn gửi ở tốc độ trên:

\[
D_{\mathrm{logical}} \approx \lambda S R
\]

Với `λ=10.000/s`, `S=2.000 bytes`, `R=3.600s`:

- Backlog payload logical ~ **72 GB** cho một queue.
- Nếu có ba replicas, payload aggregate ~ **216 GB** trên toàn replica group.
- Chưa tính log segments, per-message overhead, indexes, reclaim delays, disk safety margin, WAL/compaction, DLQ và data của các queues khác.
- **Không** chia 216 GB cho năm cluster nodes nếu queue chỉ có members A/B/C; D/E không giữ data queue này.

Nếu mỗi node có 100 GB free disk, backlog 72 GB/replica **chưa chắc an toàn** vì overhead và disk watermark. Cần safety budget theo per-node disk space, không chỉ tổng dung lượng cluster.

### 9.4. Ước lượng consumer capacity

Ở giả thiết đơn giản khi các consumers làm việc độc lập với thời gian xử lý trung bình `T` giây/message:

\[
\mu \approx \frac{1}{T},\quad
\mathrm{service\ capacity} \approx C\mu
\]

Ví dụ T=50ms ⇒ một consumer xử lý lý tưởng khoảng 20 msg/s. Với C=100 consumers ⇒ 2.000 msg/s lý tưởng; nếu ingress 2.500 msg/s, backlog tăng ít nhất khoảng 500 msg/s trước khi xét I/O, database locks và batching.

Nếu yêu cầu headroom 30%, chỉ vận hành dưới khoảng 70% capacity đo được:

\[
C_{\mathrm{planned}} \gtrsim \frac{\lambda T}{0.7}
\]

Với λ=2.500/s và T=0,05s, cần ít nhất `ceil(178,6)=179` consumer concurrency slots theo *mô hình lý tưởng*. Trong thực tế, CPU, DB pool, connection limits và queue throughput có thể chặn sớm hơn. **Không tăng consumer concurrency trực tiếp lên 179 mà không benchmark**.

### 9.5. Little's Law giúp giải thích Unacked

Trong một hệ thống gần ổn định:

\[
L = \lambda W
\]

Trong đó `L` là số message trung bình đang ở một giai đoạn, `λ` là throughput của giai đoạn đó, `W` là thời gian trung bình trong giai đoạn.

Ví dụ throughput 1.000 message/s, thời gian một message nằm ở consumer in-flight khoảng 0,2 giây ⇒ kỳ vọng trung bình khoảng **200 deliveries in-flight**. Nếu Unacked thực tế 10.000 kéo dài, cần kiểm tra prefetch quá lớn, DB chậm, consumer stuck, manual ack sai hoặc network/recovery.

Little's Law áp dụng cho hệ thống ổn định với cùng ranh giới đo. Không dùng trực tiếp cho hệ thống mất cân bằng trong outage rồi tin kết quả là capacity giới hạn chắc chắn.

### 9.6. Dự trù headroom khi mất một node

Với cluster ba nodes, nếu một node có thể hỏng, **hai nodes còn lại phải đủ tài nguyên để tiếp tục workload quan trọng**:

- Các quorum groups phải còn majority.
- Leaders của queues trên node chết có thể failover sang survivors; CPU/disk/network dồn lại.
- Client connections sẽ reconnect, gây thêm TLS/connection/channel load.
- Followers rejoin sau đó có thể catch up, tăng I/O tạm thời.
- Một classic queue có leader trên node chết có thể unavailable dù cluster còn 2/3.

Một cluster chạy bình thường **90% CPU trên cả ba nodes** khó bảo đảm vẫn đạt SLO khi một node mất. Headroom cần tính theo **N-1 capacity**, không chỉ traffic bình thường.

## 10. Partitioning và sharding khi một hot queue đã tới trần

### 10.1. Một queue leader là ranh giới xử lý

Một queue/stream partition có một leader điều phối writes. Thêm nhiều nodes không khiến một logical queue tự có nhiều leaders nhận writes độc lập. Nếu đạt trần của hot leader hoặc disk/consensus, cần **tăng số logical partitions/queues**, khi mô hình nghiệp vụ cho phép.

```mermaid
flowchart LR
    P["Publisher"] --> HASH["Partition key = stable hash(orderId) mod P"]
    HASH --> Q0["orders.p0 -> leader A"]
    HASH --> Q1["orders.p1 -> leader B"]
    HASH --> Q2["orders.p2 -> leader C"]
    Q0 --> C0["Consumers group p0"]
    Q1 --> C1["Consumers group p1"]
    Q2 --> C2["Consumers group p2"]
```

Với classic/quorum queues, application/exchange/bindings hoặc routing code chia message vào `orders.p0`...`orders.pN`. Với RabbitMQ Streams, dùng **super stream** để chia thành nhiều stream partitions theo key.

### 10.2. Trade-off ordering và duplicate

| Chọn | Được lợi | Cần trả giá |
| --- | --- | --- |
| Một queue | Ordering theo queue rõ hơn, đơn giản | Một leader write path, có thể hot |
| N queues theo `orderId` hash | Nhiều leaders phân tán, scale workers | Ordering chỉ theo key/partition, khó rebalancing keys |
| N queues ngẫu nhiên | Spread tải đều khi keys đồng nhất | Không giữ ordering cùng business entity |
| Super stream | Nhiều stream partitions, retention/replay theo key | Cần stream client protocol và quản lý partition offsets |
| N queue với cùng message fanout | Có thêm bản cho nhiều service | **Không** giảm tổng tải, thực tế tăng số writes |
| Một queue với nhiều consumers | Song song nghiệp vụ | Không tạo nhiều queue leaders, prefetch/DB có thể nghẽn |

**Khi tăng số partitions từ P lên P'**, phép `hash(key) mod P` có thể chuyển keys giữa partitions và phá ordering nếu chuyển đổi không có cutover plan. Dùng consistent hashing hoặc versioned routing/migration strategy theo business constraints.

### 10.3. Tính số partitions từ benchmark, không từ số CPU

Giả sử đo trong điều kiện gần production: một quorum queue hot đạt **1.000 messages/s** ổn định với target p95 và replication factor 3. Muốn đạt tổng 10.000 msg/s và giữ headroom 30%:

\[
P_{\mathrm{planned}}\geq
\left\lceil \frac{10.000}{1.000\times 0,7}\right\rceil
=15
\]

Đây là **ước lượng partitions ban đầu**, không phải cam kết 15 queues sẽ đạt 10.000/s. Các partitions có thể cùng chung disk/network, cùng follower nodes, cùng DB bottleneck hoặc traffic skew. Phải benchmark toàn cluster, kiểm tra p95 và N-1 behavior.

### 10.4. Một hot key vẫn có thể hot sau sharding

Nếu 60% events đều dùng `tenantId=VIP`, hash theo `tenantId` vẫn đưa 60% vào **một partition**. Cần:

- Kiểm tra phân phối keys và top-K hot keys (giữ privacy, không log raw tenant IDs).
- Chọn partition key phù hợp, có thể `orderId` thay `tenantId` nếu ordering business cho phép.
- Dùng dedicated queue/stream cho một nhóm rất nóng với owner riêng.
- Cân nhắc giới hạn tải/rate limit và fairness, không để một tenant chiếm toàn bộ worker pool.
- Không làm sai phân vùng dữ liệu giữa tenants hoặc làm lộ payload qua routing key.

## 11. Thiết kế benchmark có khả năng so sánh

### 11.1. Ba câu hỏi khác nhau

1. **Producer ceiling:** Broker xác nhận tối đa bao nhiêu publishes/s khi destination queues có persistence/replication tương ứng?
2. **Consumer ceiling:** Listeners thực hiện và ack tối đa bao nhiêu messages/s trong khi DB/HTTP dependencies đáp ứng SLO?
3. **End-to-end sustainable throughput:** Với input và output đồng thời, backlog không tăng lâu dài, p95/p99 và error rates đạt mục tiêu bao nhiêu?

Nếu chỉ đo producer mà không có consumers, benchmark nhanh sẽ tăng backlog/disk usage. Nếu chỉ đo consumer khi queue đã có sẵn backlog, không phản ánh toàn bộ replication/publisher confirm overhead. Cần cả ba góc nhìn.

### 11.2. Giữ điều kiện tương đương

| Biến | Giữ cố định khi A/B test | Vì sao |
| --- | --- | --- |
| RabbitMQ/Erlang version | Chính xác release | Raft/queue semantics thay đổi giữa releases |
| Queue type | Classic vs quorum vs stream tách riêng | Durability và replica cost khác |
| Replication factor | 1/3/5 theo kế hoạch | Thay đổi disk/network, fault tolerance |
| Message size distribution | Average và p95/p99, không chỉ số bytes cố định | Payload lớn tác động throughput |
| Durable/persistent + confirms | Giữ giống production | Không benchmark fire-and-forget rồi suy cho confirmed |
| Listener ack/prefetch | Theo production và biến một lần | In-flight/latency/backpressure |
| Consumer workload | DB/HTTP thực tế hoặc stub có profile gần thực tế | Có thể DB mới là bottleneck |
| Client entry distribution | LB vs direct hosts, same TLS config | Network hop/locality |
| Number of queues/partitions | Có nhóm kiểm thử P=1/3/9/15 | Tìm lợi ích/diminishing returns |
| Leader/member locations | Ghi lại chính xác trước test | Tránh so hai placements khác |
| Resource limits | CPU, memory, disk, NIC, network latency | Xác định chỗ nghẽn |
| Duration/warm-up | Đủ lâu để ổn định, compaction/retention | Tránh burst/OS cache artifacts |

### 11.3. Mẫu kịch bản benchmark

| Kịch bản | Queue distribution | Điều đo |
| --- | --- | --- |
| B01 | 1 quorum queue, 3 members | Baseline một leader |
| B02 | 30 quorum queues, balanced leaders | Aggregate throughput/headroom |
| B03 | 30 quorum queues, tất cả leaders gần node A | Tác động leader skew |
| B04 | B02 + mỗi producer nối leader node | Network locality vs failover strategy |
| B05 | B02 + LB round-robin | Cross-node hops/network |
| B06 | B02 + message size tăng ×4 | I/O/network sensitivity |
| B07 | B02 + group size 5 | Replication overhead và N-1/N-2 benefit |
| B08 | B02 + node A offline | Failover/N-1 capacity |
| B09 | B02 + follower catch-up | Network/disk repair load |
| B10 | B02 + DB latency tăng | Consumer bottleneck và Unacked |
| B11 | B02 + retry storm | Retry/DLX/requeue amplification |
| B12 | 1 stream vs super stream P=6 | Stream partition scaling/data locality |
| B13 | B02 + placement thay đổi nhưng leader counts bằng nhau | Hotness skew |
| B14 | B02 + CMR/grow/add_member đang diễn ra | Membership reconfiguration overhead |

**Chỉ chạy fault injection trong cluster test**. Không thử mất disk hoặc partition mạng trong production để tìm “con số đẹp”.

### 11.4. Các chỉ số cần ghi thành test artifacts

```text
Run ID: B02-2026-11-28
RabbitMQ version: 4.x (ghi đúng patch)
Cluster: 3 nodes / hardware / zones
Queue type: quorum; members=3
Queues: 30; leaders A=10 B=10 C=10
Publishers: 12; consumers: 60
Payload: mean=2kB, p95=5kB
Publisher confirms: enabled (track nack/return/UNKNOWN)
Consumer acks: after DB commit
Input rate: ... msg/s
Acked business rate: ... unique events/s
Confirm p50/p95/p99: ...
End-to-end event age p95/p99: ...
Disk write MB/s per node: ...
CPU p95 per node: ...
Network bytes/s and inter-node traffic: ...
Ready/Unacked/DLQ, retry, redelivery: ...
Peak disk and RAM: ...
SLO pass/fail: ...
```

Không dùng mẫu số đo ở đây như kết quả đã chạy. Các giá trị `...` phải được điền từ benchmark thật.

### 11.5. Chứng minh bottleneck trước khi tối ưu

- Nếu CPU leader node cao nhưng followers/disk/net còn headroom: thử rebalance một nhóm hot leaders hoặc partitioning.
- Nếu followers bị disk latency: di chuyển/thêm leader không tự chữa storage; nâng IOPS hoặc review backlog/retention và replica placement.
- Nếu end-to-end latency cao nhưng RabbitMQ queue processing khỏe: DB/network consumers có thể là bottleneck.
- Nếu connection count quá lớn nhưng queues ít: phân bố entry connections và cấu hình channels/heartbeat/TLS.
- Nếu publisher confirm latency tăng nhưng queue count cân: xem quorum members, fsync/storage latency, replication catch-up và network.
- Nếu queue depth tăng với retry/redelivery cao: xử lý lỗi nghiệp vụ và retry/DLX trước khi scale nodes.

## 12. Runbook: phân bố lại leaders và members an toàn

### 12.1. Decision tree trước khi chạy lệnh

```mermaid
flowchart TD
    START["Một node CPU/disk/network cao"] --> P{"Điều gì bất cân bằng?"}
    P -- "Connections/channels" --> C["Điều chỉnh LB/client endpoints và connection pools"]
    P -- "Leader count / hot leaders" --> L{"Target nodes đang có queue members?"}
    L -- Có --> RB["Canary rebalance leader subset"]
    L -- Không --> MEM["Đánh giá grow/add_member/placement và quorum"]
    P -- "Follower disk/replica skew" --> MEM
    P -- "Một hot queue duy nhất" --> PART["Thiết kế partitioning/super stream và ordering"]
    P -- "Consumer DB/HTTP nghẽn" --> APP["Tối ưu dependency/prefetch/concurrency"]
    P -- "Disk/network hết headroom" --> RES["Tăng storage/network capacity, review retention"]
    RB --> V["Đo SLA + quorum + confirms + redelivery"]
    MEM --> V
    PART --> V
    APP --> V
    RES --> V
    C --> V
```

Tránh dùng mỗi thao tác `rebalance all` làm câu trả lời chung cho mọi triệu chứng.

### 12.2. Gate 0 — Preflight

1. Ghi lại cluster/node versions, expected nodes, vhosts, queue types và leaders.
2. Kiểm tra `rabbitmq-diagnostics cluster_status`, network health, disk/memory alarms.
3. Với từng quorum queue/stream trong scope, kiểm tra **majority online** và followers đã catch up đủ.
4. Kiểm tra `rabbitmq-diagnostics check_if_node_is_quorum_critical` trước các thao tác có thể dừng node.
5. Lấy baseline CPU, IOPS, network bytes/s, queue leader counts, member counts, confirms p95, Ready/Unacked và application SLO.
6. Xác nhận **không có một maintenance/upgrading/rebalance khác** đồng thời.
7. Xác định canary vhost/queue pattern và kế hoạch dừng thay đổi nếu xuất hiện nack/timeout/quorum loss.
8. Bảo đảm producers có confirms, mandatory returns khi cần; consumers có ack/idempotency; không chạy benchmark có thể làm đầy disk production.
9. Ghi rõ ai được quyền thay membership/policy và có thông báo thay đổi.
10. Không thay queue type `classic↔quorum↔stream` trực tiếp như cách cân tải; việc migration type là một dự án riêng.

### 12.3. Gate 1 — Cân leader của một subset

```bash
# MẪU CHANGE, chỉ dùng khi đã đủ điều kiện:
rabbitmq-queues rebalance quorum \
  --vhost-pattern '^/shop$' \
  --queue-pattern '^shop\.orders\.'

# Sau thay đổi: read-only status theo queue.
rabbitmq-queues quorum_status -p /shop shop.orders.critical
rabbitmq-diagnostics cluster_status
```

Theo dõi:

- Leader ở node nào trước/sau, số hot leaders theo node.
- Temporary elections/unavailability, consumer redeliveries và publisher confirm timeouts.
- Không có unexpected nack/return, queue Ready/Unacked không tăng bất thường.
- CPU/disk/network p95 có thay đổi với **cùng workload profile** không.
- SLO được giữ và node chưa có disk/memory alarm.

Nếu leader skew được cải thiện mà CPU không giảm, xem follower pressure hoặc single hot queue.

### 12.4. Gate 2 — Thay replica members khi thật sự cần

Một runbook decommission node A trong cluster có queue Q gồm A/B/C và node D mới:

1. Đảm bảo Q có `3/3` healthy trước khi thay đổi.
2. **Thêm** D bằng `rabbitmq-queues add_member` theo hướng dẫn đúng release.
3. Chờ D đồng bộ log/replica status phù hợp; tránh gỡ A ngay khi D còn sync.
4. Khi group size 4, majority=3; giữ đủ members online trong bước thay đổi.
5. **Gỡ** A bằng `rabbitmq-queues delete_member` theo kế hoạch.
6. Xác minh Q trở về nhóm B/C/D với majority `2/3`, leader healthy, confirms hoạt động.
7. Lặp lại cho các queues cần chuyển, không lặp mù quáng mọi queue trong cluster.
8. Chỉ decommission node A khi không còn state/replica/stream quan trọng chưa xử lý.

**Trình tự cụ thể có thể cần thay đổi theo API, release, tính khả dụng và failure state.** Membership changes là state changes của quorum group nên **phải còn majority**; nếu queue đã thiếu quorum, không kỳ vọng `add_member` đơn giản có thể chữa mà không cần phục hồi các members cũ.

### 12.5. Gate 3 — Quan sát sau thay đổi

| Gate | Nếu fail thì làm gì |
| --- | --- |
| Leader mới có thể phục vụ | Dừng thay đổi, xem queue status/election/logs |
| Majority members còn online | Phục hồi replica/network trước khi thao tác tiếp |
| Publisher confirm latency không vượt error budget | Throttle traffic/change, xem Raft/disk/network |
| Consumer redelivery/DB side effects có kiểm soát | Kiểm tra ack/retry/idempotency |
| Storage free > watermark/headroom | Dừng replica growth, mở rộng disk/review retention |
| CPU/run queue/network p95 cải thiện hoặc ổn định | Nếu không, xem hot queue/follower bottleneck |
| Application event SLA không giảm | Rollback kế hoạch bằng runbook, không “rebalance tiếp thử vận may” |

Lúc cần rollback leader rebalance, không nhất thiết có nút khôi phục vị trí leader ban đầu chính xác: Raft election có yếu tố ngẫu nhiên. Mục tiêu rollback là **khôi phục SLO và quorums**, không ép leader về một node định trước bằng thao tác rủi ro.

## 13. Phối hợp Spring AMQP: concurrency, prefetch và routing

### 13.1. Container concurrency không thay queue membership

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderListenerTuning {

    @Bean
    SimpleRabbitListenerContainerFactory orderListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
            new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setConcurrentConsumers(4);
        f.setMaxConcurrentConsumers(8);
        f.setPrefetchCount(32);
        return f;
    }
}
```

`concurrentConsumers` tăng số consumer subscriptions/worker threads của Simple container; `prefetchCount` giới hạn deliveries chưa ack theo consumer/channel semantics của RabbitMQ. Nó **không tạo thêm queue replicas** và không biến một queue leader thành nhiều leaders.

**Chọn prefetch cẩn trọng:**

- Prefetch quá thấp có thể khiến consumer throughput bị giới hạn bởi round-trip latency.
- Prefetch quá cao làm nhiều messages ở trạng thái Unacked, tốn RAM và gây redelivery lớn khi consumer chết.
- RabbitMQ quorum queues có cơ chế cap prefetch để bảo vệ queue log; không cố chỉnh vô hạn.
- Với Spring `AcknowledgeMode.AUTO`, container ack sau listener invocation thành công theo config; không nhầm với broker `autoAck=true`.
- DB connection pool, CPU và downstream HTTP concurrency thường là bottleneck thực sự; scale consumers phải tôn trọng các limits này.

### 13.2. Một listener xử lý nhiều shard queues

Ví dụ với ba shards đã provision:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShardedOrderConsumer {

    private final OrderProcessor processor;

    public ShardedOrderConsumer(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        id = "orders-shards",
        queues = {"shop.orders.p0", "shop.orders.p1", "shop.orders.p2"},
        containerFactory = "orderListenerFactory"
    )
    public void handle(String eventJson) {
        processor.commitIdempotently(eventJson);
    }
}
```

`OrderProcessor` là dependency nghiệp vụ do dự án cung cấp. Ví dụ chỉ minh họa subscribe nhiều queues; nó **không bảo đảm một thread/queue** hay ordering across queues. Nếu cần ordering tuyệt đối theo một key, thiết kế routing và concurrency/consumer behavior phù hợp.

Một listener xử lý đồng thời từ nhiều queues có thể tạo fairness issue; cân nhắc tách listener/container per workload, gán concurrency và isolation riêng cho hot/cold shards.

### 13.3. Publisher phải route shard nhất quán

Ví dụ pseudo-routing để minh họa, **không nên dùng trực tiếp với thay đổi số shard mà không có migration plan**:

```java
int partition = Math.floorMod(orderId.hashCode(), shardCount);
String routingKey = "orders.p" + partition;

rabbitTemplate.convertAndSend(
    "shop.orders.shards",
    routingKey,
    eventJson
);
```

Yêu cầu:

- Exchange `shop.orders.shards` có bindings đúng tới các queues.
- Mỗi event ID được giữ nguyên qua retries, có publisher confirms/returns.
- Hai events của cùng `orderId` phải dùng cùng partition key nếu cần ordering per order.
- Tăng `shardCount` thay đổi hash mapping; triển khai cutover/versioned routing có kiểm soát.
- Không copy `orderId` vào Prometheus label hoặc log PII nếu không được phép.

### 13.4. Retry và DLQ ảnh hưởng capacity

Một poison message bị requeue nóng 100 lần có thể tạo 100 listener invocations cho một business event duy nhất. Retry/delay/DLX còn có thể tăng số queues/replicas và disk occupancy. Khi benchmark:

- Đo **unique event IDs committed/s**, không chỉ deliveries/s.
- Theo dõi retry, redelivery và DLQ ingress/age.
- Dự trù disk của DLQ và delay queue, cả replica footprint nếu chúng là quorum.
- Đừng tăng concurrency để đốt CPU trong vòng lặp retry không backoff.
- Sau failover/rebalance, ack thất lạc có thể dẫn tới redelivery; idempotency là bắt buộc với side effects quan trọng.

## 14. Bài thực hành có thể tái lập

### 14.1. Chuẩn bị

Dùng **cluster test hoàn toàn tách production**:

- Ba nodes A/B/C có persistent disks, các cổng liên node hoạt động.
- Vhost `/shop`, test user với quyền provisioning và runtime accounts tách riêng.
- 30 quorum queues `lab.orders.p00`...`lab.orders.p29`, group size ba nếu có đủ nodes.
- Exchange `lab.orders.shards` với bindings tới các shard queues.
- Publisher Java/Spring có confirms/returns, consumer ack sau database commit (hoặc một fake business service có timing/IDs được kiểm soát).
- Prometheus hoặc metric export cho CPU, disk, network, queue process reductions, Ready/Unacked, publisher confirms và business throughput.
- Event IDs duy nhất; không dùng payload PII. Test không xóa queue đang có dữ liệu thật.

### 14.2. Lab A — `client-local` tạo leader skew

1. Ghi baseline `cluster_status` và per-node resource usage.
2. Trong test, dùng một provisioning connection cố định vào node A.
3. Đặt `queue_leader_locator=client-local` trong môi trường lab.
4. Khai báo 30 queues mới; không redeclare queues có tên cũ/type khác.
5. Đọc per-node `list_queues --local` và `quorum_status`.
6. Publish/consume với cùng input rate và đo CPU/confirm latency theo node.
7. Chụp bằng chứng skew, không chỉ nhìn số client connections.
8. Ghi giải thích: queue declaration affinity dẫn đến initial leader concentration, dù followers ở các nodes khác.

**Đạt:** Phân biệt leader skew và connection distribution.

### 14.3. Lab B — Chọn `balanced` khi khai báo mới

1. Dùng **bộ queue names mới** cho test B.
2. Cấu hình `queue_leader_locator=balanced` qua config/policy đúng scope.
3. Khai báo bằng connection chỉ tới node A như lab A.
4. Đọc per-node leader counts và so sánh với lab A.
5. Kiểm tra thực tế leader election có thể không tuyệt đối khớp heuristic.
6. Đo CPU/disk/network/latency và phân tích xem chênh lệch meaningful không.

**Đạt:** Hiểu rằng `balanced` giúp placement ban đầu, không phải runtime CPU optimizer.

### 14.4. Lab C — Rebalance leaders của existing quorum queues

1. Chọn một nhóm queues test đã healthy `3/3`.
2. Ghi leader counts và detailed queue traffic.
3. Chạy `rabbitmq-queues rebalance quorum --queue-pattern ...` giới hạn scope.
4. Kiểm tra leader distribution thay đổi nhưng `quorum_status` vẫn hiển thị **cùng member sets**.
5. Đo publisher confirms, redeliveries, listener continuity.
6. Đối soát mọi event IDs đã confirmed và side effects.

**Đạt:** Rebalance leaders không tạo/bổ sung queue member.

### 14.5. Lab D — Thêm node nhưng queue replicas chưa tự chuyển

1. Thêm node D vào cluster test theo runbook của môi trường.
2. Đọc `cluster_status` thấy D là member metadata.
3. Đọc `quorum_status` của vài queues cũ, xác nhận D **không tự thành member** nếu không có CMR/reconciliation configured.
4. Thử `add_member` hoặc `grow` trên một queue lab với majority healthy.
5. Theo dõi replica catch-up và disk/network tăng.
6. Đọc `quorum_status` để xác minh D đã có member đúng queue.
7. Cân nhắc xóa bớt member theo quy trình nếu mục tiêu giữ 3 replicas, không để thành 4 vô thời hạn không có lý do.

**Đạt:** Phân biệt cluster membership và queue replication membership.

### 14.6. Lab E — Hot queue và sharding

1. Chạy load vào một queue, ghi sustainable throughput và p95 confirm.
2. Chia cùng tổng input thành 3/9 shards bằng partition key ổn định.
3. Phân bố queues/leaders theo nodes và giữ replica factor như baseline.
4. Đo per-node CPU/disk/net, total business completed/s, p95 event age.
5. Giả lập một hot key chiếm 60% traffic; quan sát partition skew dù shard count tăng.
6. Thử workload isolation hoặc partition key khác trong test và ghi trade-off ordering.

**Đạt:** Biết khi nào leader rebalance không đủ và cần chia workload.

### 14.7. Lab F — N-1 node failover và follower catch-up

1. Kiểm tra metadata/queue quorums healthy.
2. Lưu event IDs đã được confirmed và DB commitments.
3. Dừng một node giữ leader của vài quorum queues trong lab; còn đa số members.
4. Quan sát leader election, publisher confirm latency và client reconnect.
5. Kiểm tra remaining nodes có đủ CPU/disk/network headroom không.
6. Khởi động node cũ, quan sát follower catch-up và network/disk load tăng.
7. Đối soát event IDs, duplicates bị skip và không double-apply.
8. Không tiếp tục dừng node thứ hai khi followers chưa catch-up.

**Đạt:** Capacity planning phải tính cả failover và recovery overhead.

### 14.8. Lab G — Stream data locality

1. Tạo một stream/super stream test với replica sets đúng.
2. Đọc `rabbitmq-streams stream_status`/stream metadata.
3. Dùng Stream Protocol client kết nối leader node để publish; đo throughput/latency.
4. Dùng một client qua entrypoint không hosting stream leader; quan sát extra hop/behavior.
5. Cho stream readers ưu tiên follower replica khi thư viện và hạ tầng hỗ trợ.
6. Nếu có LB, kiểm tra advertised hosts, topology discovery và client address resolver.
7. Ghi rõ **stream consumers nên kết nối node có stream member**; không nhầm với AMQP 0-9-1 queue behavior.

**Đạt:** Biết stream topology locality ảnh hưởng performance và availability.

## 15. Ma trận kiểm thử phân bố và hiệu năng

| ID | Tình huống | Kỳ vọng / dữ liệu cần chứng minh |
| --- | --- | --- |
| P01 | 3 nodes, 300 connections/node nhưng leaders tập trung A | Connections cân không có nghĩa CPU/disk cân |
| P02 | 30 queues khai báo từ A với `client-local` | Leader skew có thể xuất hiện |
| P03 | 30 queues mới với `balanced` | Placement ban đầu phân bố hợp lý hơn khi đúng heuristic |
| P04 | Tổng queues vượt threshold khoảng 1000 | `balanced` có thể chọn random thay vì đếm chính xác |
| P05 | `x-queue-leader-locator` trái config global | Kiểm tra precedence và leader result theo release |
| P06 | `rebalance quorum` trên nhóm healthy | Leader locations đổi, replica members không tăng |
| P07 | Node D join cluster 3 nodes | Queue cũ không tự có replica trên D nếu CMR không bật |
| P08 | `add_member` khi queue 3/3 healthy | Member mới catch-up, disk/network tăng |
| P09 | `add_member` khi queue thiếu majority | Membership change không thể cam kết bình thường |
| P10 | Replica group 3→4 | Tốn thêm resources nhưng fault tolerance vẫn chịu một loss |
| P11 | Replica group 3→5 | Chịu hai member losses, overhead lớn hơn |
| P12 | AZ1 giữ 2/3 members và AZ1 mất | Queue có thể mất majority |
| P13 | RabbitMQ 4.4 AZ-aware placement có tag đúng | Members được trải theo AZ; xác minh status |
| P14 | Quorum followers ở A nhiều, leaders ở B/C | A vẫn có disk writes cao |
| P15 | Một hot queue chiếm 80% traffic | Leader count cân không giải hot spot |
| P16 | Sharding thành N queues với ordering per key | Throughput tăng nếu bottleneck thực sự ở queue và có headroom |
| P17 | Thêm shards nhưng DB pool đã bão hòa | Business completed/s không tăng tương ứng |
| P18 | LB round-robin client connections | Entry connections cân, queue leader location không tự đổi |
| P19 | Stream reader chọn node không có stream member | Có thể không consume được theo Stream Protocol |
| P20 | Stream publisher chọn leader node | Tránh extra hop; phải đo khi có failover |
| P21 | Đổi prefetch từ 16→1024 | Unacked tăng; throughput không chắc tăng |
| P22 | DB commit xong, ack thất lạc khi failover | Redelivery, idempotent side effect |
| P23 | Producer mất confirm khi rebalance/election | Outcome UNKNOWN; outbox retry |
| P24 | Replica catch-up sau restart | Temporary disk/network pressure |
| P25 | Một node offline, cluster 3 nodes | Metadata/quorum còn majority nhưng N-1 capacity cần đủ |
| P26 | Classic queue leader node mất | Queue có thể unavailable dù cluster còn peers |
| P27 | DLQ/TTL backlog lớn | Disk footprint/retention cần tính cho từng queue |
| P28 | Fanout một event đến ba quorum queues | Message write amplification tăng, không giảm tải |
| P29 | Metrics per-object quá lớn | Prometheus exporter có thể quá tải, dùng detailed filters |
| P30 | CPU thấp nhưng confirm latency cao | Xem disk fsync, network/quorum, flow control |
| P31 | CPU cao nhưng Ready ít | Có thể do retries, connections, metadata churn hoặc followers |
| P32 | `rebalance classic` như quorum queue | Kiểm tra downtime/semantics riêng, không assume safe migration |
| P33 | Partition count tăng P→P' | Hash routing có thể đổi, kiểm tra ordering/cutover |
| P34 | Operator/CMR đồng thời thủ công `grow` | Tránh race/over-replication và monitor desired group size |
| P35 | Benchmark không có confirms | Không so kết quả với production confirmed publishes |

Cần test trong cluster độc lập; không fault-inject production chỉ để lấy số performance tối đa.

## 16. Troubleshooting: từ triệu chứng đến hành động

| Triệu chứng | Gốc khả dĩ | Kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Node A CPU cao, connections thấp | Nhiều hot leaders hoặc followers | Local leaders, queue reductions, disk I/O | Rebalance subset, sharding hoặc storage |
| Connections cân, confirm p95 lệch | Leader skew, network hops, slow replica | Queue leaders/members, internode network | Cân leaders, sửa network/storage |
| Leader count cân nhưng A disk full | Follower/backlog skew | Per-node member footprint, Ready/retention | Membership/storage/retention |
| Thêm node D mà D ít tải | Không có replica/leader/clients chuyển qua | `quorum_status`, connections | Cân connections, manage members/leaders |
| Rebalance không hiệu quả | Hot queue single leader hoặc members chỉ ở A/B | Top-K queue throughput, members | Shard/partition, đánh giá placement |
| Quorum queue mất leader sau rebalance | Thiếu majority, node/network unhealthy | `quorum_status`, logs | Khôi phục members, dừng thay đổi |
| Publisher timeout/nack khi rebalance | Election, alarms, disk, network | Confirms, queue and node metrics | Canary, throttle, pause change |
| Consumer count cao nhưng throughput thấp | DB/HTTP/CPU, prefetch, ack latency | Listener timers, DB pool, Unacked | Tối ưu bottleneck thật |
| Ready tăng, Unacked=0 | Không consumers hoặc routing/ACL | `list_consumers`, listener logs | Khôi phục consumers/auth |
| Ready=0, Unacked rất lớn | In-flight/DB slow, prefetch | DB wait, consumer stats | Giảm in-flight/khắc phục DB |
| Redelivery tăng mạnh | Hot requeue loop/poison event | x-death, logs, retry rates | Retry backoff, DLQ/idempotency |
| Một stream client không kết nối được | Stream member locality / LB metadata | `stream_status`, advertised hosts | Stream client resolver/topology |
| Rejoin node chậm, disk/network bão hòa | Follower catch-up/full sync | Replica lag, network/IOPS | Headroom, staged recovery |
| Queue count tăng theo số reconnects | Auto-generated temporary queue churn | Queue creation rate, client RPC pattern | Reuse/direct reply-to/limits |
| AZ failure làm queue mất quorum | Replica placement cùng AZ | Tags + quorum status | AZ-aware 4.4, migration plan |
| Prometheus panel trống | Sai scrape family/label/exporter | `/metrics/detailed` sample | Sửa query, không suy queue rỗng |
| Classic leader unavailable dù cluster healthy | Classic queue single copy | `list_queues --offline`, node disk | Phục hồi node/dữ liệu; chọn HA cho dữ liệu quan trọng |
| Node memory alarm khi Ready thấp | Unacked, large payload, metadata/connections | Memory categories, prefetch | Tuning/limits, capacity |

## 17. Checklist trước production

- [ ] Có inventory queue types (classic/quorum/stream) và SLAs theo vhost/owner.
- [ ] Phân biệt client entry nodes, queue leaders, replica members và metadata.
- [ ] Không tính capacity chỉ bằng tổng số nodes hoặc tổng queue counts.
- [ ] `queue_leader_locator` được chọn có chủ đích theo mô hình queue declaration.
- [ ] Không dùng `queue_master_locator`/`ha-mode` legacy làm HA cho classic 4.x.
- [ ] Replica group size 3/5 phù hợp SLA; kiểm tra majority/failure domains.
- [ ] Với RabbitMQ 4.4 AZ-aware placement, node tags/chính sách được cấu hình và kiểm tra thực tế.
- [ ] Trước khi thêm node, có kế hoạch đưa queue members/leaders hoặc client connections tới node mới.
- [ ] Không kỳ vọng rebalance leader tự thêm/sao chép follower data.
- [ ] Mọi thao tác `add_member/grow/shrink` có quorum gate, catch-up verification và rollback plan.
- [ ] Theo dõi CPU/Erlang schedulers, disk IOPS/latency, network và storage per node.
- [ ] Theo dõi Ready/Unacked, consumer rate, redeliveries, DLQ và message size distribution.
- [ ] Đo publisher confirms p95/p99, nack/return/UNKNOWN và outbox pending.
- [ ] Đo business unique events committed/s, không đồng nhất delivery attempts với throughput hữu ích.
- [ ] Capacity model tính fanout, replication factor, retention/backlog, DLQ và network overhead.
- [ ] Benchmark theo cùng message size, queue type, ack/confirm settings và workload.
- [ ] Có N-1 failover test, follower catch-up test và headroom khi node offline.
- [ ] Nếu một hot queue là bottleneck, có phương án partitioning, routing keys, ordering/cutover.
- [ ] Spring listener concurrency/prefetch được chọn từ benchmark và DB capacity.
- [ ] Stream clients topology-aware, biết xử lý LB và follower reads.
- [ ] Metrics endpoints không phơi Internet và không bị high-cardinality labels.
- [ ] Có change approval/runbook cho rebalance và member updates.
- [ ] Đã kiểm chứng outcomes bằng app SLO, không chỉ leader counts trước/sau.

## 18. Câu hỏi tự kiểm tra

1. **Phân bố connections và queue leaders giống nhau không?** — Không; load balancer chỉ chia điểm vào của clients.
2. **Một queue classic ở RabbitMQ 4.x có mấy copies của message data?** — Một copy ở leader/node chứa queue.
3. **Quorum queue members có thể nằm trên nhiều nodes không?** — Có; mỗi queue có leader + followers, membership riêng.
4. **Một cluster năm nodes có nghĩa quorum queue mặc định năm members?** — Không; thường mặc định tối đa ba khi đủ nodes.
5. **`client-local` chọn leader ban đầu ở đâu?** — Ưu tiên node mà declaring client kết nối.
6. **`balanced` đảm bảo CPU bằng nhau không?** — Không; cân theo heuristics về số queues/leaders, không cân workload bytes/CPU.
7. **Khi số queues rất lớn, `balanced` có thể làm gì?** — Chọn ngẫu nhiên thay vì đếm chính xác để giảm overhead.
8. **Queue locator có thể ép Raft leader ở đúng node mãi không?** — Không, election là một phần dynamic/không hoàn toàn xác định.
9. **Lệnh cân bằng quorum leaders?** — `rabbitmq-queues rebalance quorum`.
10. **Rebalance quorum có thay replica set không?** — Không.
11. **Thêm node vào cluster có tự chuyển mọi queues cũ sang đó không?** — Không, cần member management/reconciliation.
12. **`rabbitmq-queues add_member` có cần quorum hiện tại?** — Có, membership change cần consensus.
13. **Group size 3 và 4 chịu được bao nhiêu member failure?** — Cả hai chịu được một.
14. **CMR tự cân bằng CPU realtime không?** — Không; giúp grow membership về target khi được bật.
15. **RabbitMQ 4.4 bổ sung placement nào?** — AZ-aware quorum member placement bằng node tags/policy.
16. **Có ba replicas trong một AZ thì chịu được mất AZ đó không?** — Không.
17. **Thêm 100 consumer threads vào một queue có tạo 100 queue leaders không?** — Không.
18. **Một hot queue 90% traffic có thể vẫn nghẽn sau rebalance leader counts?** — Có.
19. **Một queue leader có được write song song bởi ba leaders không?** — Không, một queue/partition có một leader tại một thời điểm.
20. **Khi nào cân nhắc sharding?** — Khi bottleneck nằm ở một queue leader/partition và business chấp nhận partition ordering.
21. **Thay P trong hash(key) mod P có ảnh hưởng ordering không?** — Có thể đổi routing của keys, cần cutover plan.
22. **Stream consumer nên nối node nào?** — Node giữ replica của stream, theo topology discovery.
23. **Stream producer nên nối node nào để giảm hops?** — Leader của stream.
24. **Leader A chuyển sang B có tự giảm disk writes của follower A không?** — Không nhất thiết, A vẫn có replica.
25. **Tại sao Ready=0 chưa chắc queue hết việc?** — Unacked có thể cao.
26. **Một message fanout đến nhiều quorum queues có tiết kiệm storage không?** — Không, mỗi queue có replication footprint.
27. **Cần đo gì ngoài msg/s?** — Message size, p95 confirm, business success, CPU/disk/network, backlog, redelivery.
28. **Tại sao benchmark không publisher confirms có thể sai production?** — Bỏ qua chi phí và data safety contract.
29. **N-1 planning nghĩa là gì?** — Nodes còn lại phải đủ quorum và capacity khi một node mất.
30. **Một node CPU thấp nhưng publisher confirm p95 cao nên kiểm tra đâu?** — Disk latency, replication/network/quorum, flow control.
31. **Có nên run `rebalance all` khi cluster đang mất quorum?** — Không.
32. **Khi nào node mới có nhiều followers nhưng ít leaders?** — Membership placement/grow có thể bổ sung data mà leader chưa được chuyển.
33. **`rabbitmqctl list_queues --local` đo gì?** — Các queues có leader trên node đang khảo sát.
34. **Queue process reductions có thay CPU percent chính xác không?** — Không, chỉ là chỉ báo hoạt động Erlang; cần host CPU/IO correlation.
35. **Đích tối ưu cuối cùng là leader count đều hay business SLO?** — Business SLO, headroom và khả năng chịu lỗi.

## 19. Tóm tắt

**Phân bố queue, leader và tải trong RabbitMQ là ba bài toán liên quan nhưng không trùng nhau.**

- **Queue definition** được chia sẻ trong cluster metadata, còn message data đặt theo queue type.
- **Classic queue** là single-copy leader trong RabbitMQ 4.x; **quorum queue/stream** có leader và replica members riêng, với CPU/disk/network replication overhead.
- **Client connections** có thể cân bằng nhờ LB/multiple endpoints, nhưng queue leaders không tự chuyển theo mỗi connection.
- **`queue_leader_locator=balanced`** hữu ích khi provisioning queues mới; nó không bảo đảm cân CPU theo workload hay reassign leaders cũ.
- **`rabbitmq-queues rebalance quorum`** chuyển leader roles giữa members hiện hữu; **`add_member/grow/shrink`** mới liên quan replica membership.
- **RabbitMQ 4.4** hỗ trợ AZ-aware quorum member placement khi được cấu hình, giúp giảm rủi ro members cùng failure domain.
- Một **hot queue đơn** không tự được sharding khi thêm node; cần partitions/queues hoặc super streams khi semantics nghiệp vụ cho phép.

Muốn tối ưu có căn cứ, đo **số lượng và độ nóng của từng queue**, CPU/Erlang scheduler, storage/network latency, replication catch-up, publisher confirms, consumer ack, backlog/Unacked, retry/DLQ và business throughput. Lập **capacity model có headroom N-1**, kiểm thử canary, rồi mới áp dụng thay đổi leader/member/partitioning.

## Tài liệu tham khảo

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): client routing, queue/stream leaders, `queue_leader_locator`, default `client-local` và `balanced`.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, leader location, exclusive queue placement và replicated data.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft leader/members, default initial group size, leader rebalance, CMR, AZ-aware placement.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream replication, super stream partitioning và retention/storage.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): stream leader/locality, follower readers, topology discovery và load balancers.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `rebalance`, `grow`, `shrink`, `add_member` và `quorum_status`.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues --local`, queue types, messages và connections.
- [RabbitMQ — rabbitmq-streams CLI](https://www.rabbitmq.com/docs/man/rabbitmq-streams.8): stream status, replica membership và super stream operations.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): CPU, RAM, disk, network, sizing và N-1 deployment considerations.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): broker node/queue metrics, `/metrics/detailed` và monitoring cost.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS, in-flight deliveries và performance.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publisher confirms, prefetch, ack semantics và safety.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): maintenance/drain, quorum health và leader rebalancing.
- [RabbitMQ 4.4 Release — AZ-Aware Placement](https://blog.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): node tags và quorum member placement qua availability zones.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `QueueBuilder`, listener container concurrency và prefetch.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ connection endpoints, listener and publisher configuration.




