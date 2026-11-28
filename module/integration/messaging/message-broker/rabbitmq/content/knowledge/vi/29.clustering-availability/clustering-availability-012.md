# Phân biệt nhiều node trong một cụm với nhiều cụm độc lập

Khi một hệ thống nhắn tin phát triển, đội vận hành thường đưa ra hai phương án: **tạo một RabbitMQ cluster có nhiều node** hoặc **triển khai nhiều RabbitMQ cluster độc lập**. Cả hai có thể chứa nhiều máy chủ, có load balancer và chịu được một số sự cố, nhưng **không tương đương**. Trong một cluster, các node tạo thành **một broker logic**, chia sẻ metadata và có thể phục vụ cùng một queue; còn hai cluster độc lập có namespace, metadata, queue state và vòng đời riêng. Việc các exchange/queue tình cờ có tên giống nhau **không** khiến chúng chia sẻ dữ liệu.

Ví dụ dịch vụ Order ở Hà Nội và dịch vụ Analytics tại Singapore: nếu đưa tất cả RabbitMQ nodes vào **một cluster trải qua WAN**, độ trễ/đứt kết nối giữa vùng có thể làm metadata consensus hoặc quorum queue không tiến triển. Nếu đặt **hai cluster riêng**, mỗi vùng có thể tiếp tục hoạt động cục bộ, nhưng phải thiết kế **Federation, Shovel hoặc relay ở tầng ứng dụng** để dữ liệu đi từ vùng này sang vùng kia; các liên kết đó thường bất đồng bộ và không tạo giao dịch atomic giữa hai cluster.

Bài thuộc chương **Cụm và tính sẵn sàng** trong module RabbitMQ, gắn với exchange/queue/binding/routing, Java Client và Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, giới hạn tải, bảo mật và vận hành. Mục tiêu không chỉ là nhớ hai định nghĩa mà là **chọn đúng phạm vi lỗi, định tuyến client và bảo đảm dữ liệu** cho từng kiến trúc.

> **Quy tắc cốt lõi:** Nhiều node **trong một cluster** giúp scale kết nối và tạo cơ sở cho queue replication, nhưng **không tự nhân bản mọi message**. Nhiều **cluster độc lập** giúp tách failure domain và kết nối qua WAN, nhưng **không tự động sao chép queue hoặc chuyển vùng khi lỗi**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **RabbitMQ node**, **RabbitMQ cluster**, **queue replica** và **cluster độc lập**.
2. Chỉ ra dữ liệu nào được chia sẻ trong một cluster và dữ liệu nào chỉ tồn tại/được replicate theo **queue type**.
3. Phân biệt **HA nội cụm** với **disaster recovery/multi-region** và không nhầm load balancing với data replication.
4. Giải thích quorum queue leader/followers, majority, node failure, redelivery và ảnh hưởng tới publisher confirms.
5. Hiểu vì sao phiên bản RabbitMQ 4.3+ dùng Khepri/Raft cho cluster metadata và **không còn** các chiến lược partition của Mnesia như `pause_minority`/`autoheal`.
6. Cấu hình client Java/Spring AMQP kết nối nhiều node **cùng một cluster**, không giả định chúng đồng bộ với cluster khác.
7. So sánh Federation exchange/queue, Shovel và application relay trong việc nối hai cluster độc lập.
8. Thiết kế active-passive hoặc active-active multi-region với routing, idempotency, RPO/RTO, failover và kiểm thử sự cố.
9. Dùng RabbitMQ CLI để chứng minh hai node cùng cluster hay hai node thuộc các cluster khác nhau.

## 2. Thuật ngữ: node, cluster, queue và replica

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| **Node** | Một tiến trình RabbitMQ chạy trên một máy/VM/pod, có định danh Erlang node | `rabbit@mq-a` |
| **Cluster** | Một nhóm node cùng cluster membership, chia sẻ metadata của **một broker logic** | `rabbit@mq-a`, `rabbit@mq-b`, `rabbit@mq-c` |
| **Virtual host** | Namespace logic cho exchanges, queues, bindings, users/permissions trong cluster | Vhost `/orders` |
| **Queue** | Tài nguyên logic nhận message từ exchange qua bindings | `orders.created.q` |
| **Queue leader** | Replica phối hợp hoạt động của một quorum queue/stream | Leader của `orders.created.q` nằm ở `mq-b` |
| **Queue followers** | Các replica cùng một queue trên node khác, tham gia replication | Followers tại `mq-a`, `mq-c` |
| **Cluster độc lập** | Một cluster membership/metadata store khác, có thể sử dụng tên exchange/queue giống | Cluster `region-1` và `region-2` |
| **Federation / Shovel** | Cơ chế message movement/copy **giữa các broker/cluster** | Chuyển event từ `region-1` đến `region-2` |

**Không đồng nhất node và queue replica.** Ba node trong một cluster không nhất thiết có ba bản dữ liệu của mọi queue. Ngược lại, một quorum queue có ba member trên ba node khác nhau không phải là "ba queue độc lập": đó là **ba replica của cùng một queue logic**.

### Sơ đồ A — Ba node thuộc một cluster

```mermaid
flowchart TB
    APP["Java / Spring AMQP clients"] --> LB["AMQP endpoint / load balancer"]
    subgraph C["RabbitMQ Cluster A: một broker logic"]
        N1["Node rabbit@mq-a"]
        N2["Node rabbit@mq-b"]
        N3["Node rabbit@mq-c"]
        N1 <-->|"Cluster membership + metadata"| N2
        N2 <-->|"Inter-node traffic"| N3
        N1 <-->|"Inter-node traffic"| N3
        Q["Một quorum queue: orders.created.q"]
        Q --> R1["Replica follower ở mq-a"]
        Q --> R2["Replica leader ở mq-b"]
        Q --> R3["Replica follower ở mq-c"]
    end
    LB --> N1
    LB --> N2
    LB --> N3
```

Các node trong cluster có thể cùng thấy vhost/exchange/binding/queue definitions. Khi client nối đến `mq-a` nhưng leader nằm ở `mq-b`, RabbitMQ có thể **chuyển tiếp nội cụm** để xử lý operation cho queue đó. Client không phải tự gửi bản sao message tới cả ba replica.

### Sơ đồ B — Hai cluster độc lập

```mermaid
flowchart LR
    PA["Publisher vùng A"] --> CA["Cluster A: mq-a1, mq-a2, mq-a3"]
    PB["Publisher vùng B"] --> CB["Cluster B: mq-b1, mq-b2, mq-b3"]
    CA --> QA["Queue A: orders.events.q"]
    CB --> QB["Queue B: orders.events.q"]
    CA -.->|"Federation / Shovel / Application relay: cần cấu hình"| CB
    CA -.->|"Mạng gián đoạn không phải một cluster partition"| W["WAN link"]
    W -.-> CB
```

Hai queue có cùng tên `orders.events.q` ở A và B **không chứa chung message**, không cùng consumer ACK state, không có cùng queue leader. Mỗi cluster có users, permissions, runtime parameters và policy riêng dù có thể được provision bằng cùng cấu hình IaC.

## 3. Bảng so sánh nhanh: một cluster nhiều node và nhiều cluster độc lập

| Tiêu chí | Nhiều node **trong cùng cluster** | Nhiều **cluster độc lập** |
|---|---|---|
| Đơn vị logic | **Một broker logic** | Mỗi cluster là một broker logic |
| Cluster membership | Node biết peers, giao tiếp Erlang distribution/Raft | Không có membership chung |
| Namespace exchanges/queues | Chia sẻ definitions trong cluster | Namespace riêng ở từng cluster |
| Vhosts, users, permissions | Metadata phân phối nội cụm | Mỗi cluster quản lý riêng, có thể đồng bộ bằng IaC |
| Queue data | Chỉ replicate nếu queue type/replica được cấu hình | Không tự replicate qua các cluster |
| Client kết nối một node | Có thể truy cập non-exclusive queue toàn cluster | Chỉ truy cập queue của cluster đó |
| Queue leader/followers | Có thể có trong một replicated queue | Leader không được bầu xuyên cluster |
| Độ trễ mạng khuyến nghị | LAN-like, ổn định, RTT thấp | Có thể vượt WAN/khu vực địa lý |
| Network partition | Ảnh hưởng metadata/queue consensus; cần majority cho Raft | Hai cluster có thể tiếp tục hoạt động riêng; liên kết đồng bộ message tạm ngừng |
| Failover | Client reconnect node còn sống, queue leader có thể được bầu lại | Client/app đổi cluster **có chủ đích**, dữ liệu cần replication/DR riêng |
| Federation/Shovel | Không bắt buộc để node thấy cùng metadata | Cần nếu muốn chuyển/copy message xuyên cluster |
| Version nâng cấp | Cluster members phải dùng phiên bản tương thích | Clusters có thể nâng cấp độc lập trong giới hạn liên kết |
| Vận hành | Một cụm quản lý chung nhưng failure domain liên quan | Tách failure domain, tốn công provisioning/monitoring/sync |
| Use case | HA trong một vùng/AZs liên kết tốt, tăng kết nối | Multi-region, data residency, migrations, DR, cô lập workload |

**Không chọn kiến trúc chỉ vì số máy.** Sáu VM có thể là **một cluster 6 node** hoặc **hai cluster 3 node**; hai phương án có consistency, namespace, quorum, kết nối client và kịch bản disaster recovery hoàn toàn khác nhau.

## 4. Trong một cluster, cái gì được chia sẻ?

RabbitMQ cluster phân phối **metadata** như:

- Vhost, users/permissions, exchanges và bindings.
- Queue/stream definitions, policy và runtime parameters.
- Membership và trạng thái quản trị cần cho broker hoạt động như một đơn vị logic.

Trong **RabbitMQ 4.3+**, cluster metadata store là **Khepri** (Raft-based); Mnesia đã được loại bỏ. Điều này quan trọng khi đánh giá majority, metadata updates và network partitions. Với RabbitMQ 4.2 trở về trước, một số chi tiết về metadata store/partition strategy **khác**, nên phải đối chiếu tài liệu **đúng phiên bản**.

**Message payload/data và trạng thái delivery không tự sao chép chỉ vì metadata được chia sẻ.**

| Loại queue | Tình trạng dữ liệu nội cluster | Node hosting bị hỏng thì sao? |
|---|---|---|
| **Classic queue** | Thông thường một node giữ queue data; **không phải quorum replication** | Nếu node giữ data hỏng, queue có thể không hoạt động dù node khác còn sống; phải khôi phục node/data theo phương án dự phòng |
| **Quorum queue** | Leader + follower replicas trên nhiều node trong **cùng cluster**, Raft consensus | Có thể elect leader mới nếu còn **majority các member** |
| **RabbitMQ stream / super stream** | Stream replicas và leader/partition, theo semantics của stream | Khả năng phục hồi phụ thuộc member/replica majority và topology |
| **Exclusive/auto-delete queue** | Tied với connection/lifecycle, không phải replicated data an toàn qua failover | Có thể bị xóa khi connection/node sở hữu mất |

### Ví dụ dễ nhầm

Một cluster gồm `mq-a`, `mq-b`, `mq-c`. Producer nối `mq-a` và declare **classic queue** `email.q`. Client nối `mq-c` vẫn có thể publish/consume `email.q`, **nhưng không có nghĩa ba node đều chứa một bản data của `email.q`**. Metadata giúp node biết queue tồn tại và định tuyến nội cụm; data locality/replication phải kiểm tra **queue type**.

Ngược lại, nếu declare `email.q` với `x-queue-type=quorum` và nhóm ba member trải trên ba node, khi một member hỏng, hai member còn lại vẫn tạo majority. Trước khi bắt đầu triển khai, cần xác nhận **thực tế queue member placement** — số cluster nodes không đủ để suy ra số queue replicas.

## 5. Một cluster không có "master node" chung theo nghĩa đơn giản

Các RabbitMQ cluster nodes về cơ bản là **equal peers**; không có một "master RabbitMQ server" cố định mà mọi client buộc phải nối qua. Nhưng **mỗi quorum queue hoặc stream** lại có **leader riêng** trong group replicas của tài nguyên đó. Khepri metadata consensus cũng có vai trò leadership của Raft group, độc lập với leader của từng quorum queue.

```text
Cluster A: 3 nodes

orders.q       leader ở mq-a; followers ở mq-b/mq-c
payments.q     leader ở mq-b; followers ở mq-a/mq-c
audit.stream   leader ở mq-c; replicas ở các node tương ứng

Không có "cluster master" dùng chung cho mọi queue.
```

Phân tán queue leaders trên nhiều node giúp tránh dồn tải. Tuy nhiên, **load balancer phân phối TCP connections** không tự cân bằng queue leaders, không chuyển data replicas và không bảo đảm producer luôn gắn với node chứa leader.

### Cluster-wide visibility khác data locality

Client có thể kết nối vào bất kỳ node đủ quyền để truy cập **non-exclusive queues** của cluster, kể cả khi leader/queue data ở node khác. Kết nối không cùng node leader có thể thêm **inter-node hop**, ảnh hưởng latency/throughput. Với RabbitMQ Streams, client có những hướng dẫn kết nối trực tiếp leader/replica riêng; không áp máy móc hành vi AMQP 0-9-1 lên Stream Protocol.

## 6. Quorum queue: majority quyết định availability

Quorum queues dùng Raft consensus để nhân bản queue state giữa các members. Với group `N` member, đa số cần có ít nhất:

\[
\text{majority} = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

| Số queue members `N` | Majority cần | Số member mất tối đa trong tình huống đơn giản mà vẫn có majority |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

**Đây là số queue members, không nhất thiết là tổng số cluster nodes.** Một cluster 7 node có thể chứa quorum queue chỉ có 3 members. Nếu hai trong ba member đó không thể liên lạc, queue sẽ mất majority **dù cả bốn node còn lại của cluster vẫn online**.

Với RabbitMQ, quorum queue thường khởi tạo mặc định **tối đa ba member** trên các node phù hợp; trong cluster 5 node, một queue có thể chỉ có member trên ba node. Khi thêm node mới, **không mặc nhiên mọi quorum queue được tự mở rộng** sang node ấy; quản lý membership theo hướng dẫn quorum queue/CMR của đúng phiên bản.

### Điều xảy ra khi leader chết

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as mq-a (former leader)
    participant B as mq-b (follower)
    participant C as mq-c (follower)
    P->>A: Publish M1
    A--xP: Node disconnect trước khi confirm đến client
    Note over P: Kết quả của M1 có thể UNKNOWN
    B->>C: Raft election / đa số đồng ý leader mới
    Note over B,C: Tạm gián đoạn khi chưa có leader
    P->>B: Reconnect hoặc tiếp tục qua node còn sống
    B->>C: Replicate state theo quorum
    B-->>P: Publisher confirm của publish M2
```

Trong lúc leader election, queue có thể ngừng nhận/deliver message ngắn hạn. Khi majority được khôi phục, một leader mới có thể tiếp tục. **Message đã giao nhưng chưa ACK có thể được redeliver**; publish mà client chưa nhận confirm có thể đã thành công hoặc chưa, do đó cần outbox/producer retry và consumer idempotency.

**Không có "exactly-once xử lý nghiệp vụ" chỉ nhờ quorum queue.** Raft replication và publisher confirms giúp giữ queue state khi có majority, nhưng không loại bỏ duplicate do consumer crash sau DB commit trước ACK.

### Majority không tồn tại: lỗi đúng không phải mất dữ liệu tức thì

Khi không còn majority, quorum queue không thể tiến các thay đổi cần Raft consensus. Publisher/consumer có thể timeout/NACK/gián đoạn. Phản ứng đúng là **khôi phục majority từ member data hợp lệ**, không xóa/reset queue hoặc "bầu" một cluster độc lập làm bản sao. Forced recovery có thể tạo nguy cơ mất dữ liệu cần được người vận hành hiểu và chấp nhận.

## 7. Network partitions: lưu ý khác biệt phiên bản 4.3+

**RabbitMQ 4.3+** thay đổi quan trọng: metadata store Khepri là Raft-based và **loại bỏ Mnesia cùng các partition handling strategies** như `pause_minority`, `autoheal` và `pause_if_all_down`. Do đó **không sao chép** một cấu hình `cluster_partition_handling = pause_minority` từ hướng dẫn RabbitMQ 3.x/4.2 để áp vào 4.3+ mà không kiểm tra.

Với Raft (Khepri metadata, quorum queues, stream coordinators), phần **có đa số** có thể elect leader và tiếp tục các cập nhật liên quan; phần **thiểu số** không thể đưa ra quyết định cần majority. Tính sẵn sàng khi partition xảy ra còn phụ thuộc vị trí members/leaders của **từng queue/stream**, không chỉ có bao nhiêu cluster nodes còn online.

| Sự cố | Một cluster 3 node với quorum queue 3 members | Hai cluster 3 node độc lập |
|---|---|---|
| `mq-a` chết | 2/3 còn majority, có thể elect leader mới | Chỉ ảnh hưởng cluster có node chết |
| Link tách 2 node / 1 node | Phần 2 có majority cho queue; phần 1 không thể ghi queue đó | Nếu link chỉ nằm **giữa hai cluster**, mỗi cluster vẫn chạy nội bộ |
| Mất hai node chứa members | 1/3 không có majority | Cluster bị ảnh hưởng có thể ngừng queue; cluster kia không tự mất majority |
| WAN giữa hai vùng bị đứt | Nếu **một cluster trải WAN**, Raft/data/metadata có thể chịu gián đoạn | Hai cluster vẫn độc lập; Federation/Shovel links ngừng và backlog có thể tăng |

Trong các phiên bản 4.2 trở về trước, tài liệu còn mô tả `pause_minority`/`autoheal` và rủi ro split-brain liên quan Mnesia; đó là **ngữ cảnh version-specific**, không phải hướng dẫn mặc định cho 4.3+.

### CAP không phải nút bật/tắt

RabbitMQ docs mô tả clustering thiên về consistency/partition tolerance, còn Federation/Shovel nhấn mạnh kết nối lỏng và availability khi WAN gián đoạn. Tuy nhiên **không có kiến trúc nào đảm bảo vừa ghi đồng bộ liên vùng vừa luôn tiếp tục khi mạng bị chia cắt**. Nếu hai vùng tiếp tục ghi độc lập lúc mất WAN, cần business reconciliation khi liên kết trở lại.

## 8. Tại sao không nên kéo một cluster qua WAN?

Một cluster RabbitMQ giả định kết nối giữa các node đủ ổn định và **độ trễ giống mạng LAN**. Metadata synchronization, queue leader elections, consensus/replication và Erlang distribution sử dụng mạng giữa nodes. Đường truyền WAN có RTT cao, jitter, packet loss, mạng bị cô lập và vùng sự cố rộng hơn.

| Phương án | Khi vùng A ↔ vùng B mất mạng | Rủi ro chính |
|---|---|---|
| Một cluster kéo dài qua 2 vùng | Metadata/queue Raft group có thể mất majority hoặc tăng độ trễ, tùy phân bố members | Application có thể không publish/consume được dù node local còn sống |
| Một cluster trong vùng A + một cluster trong vùng B | Mỗi cluster giữ majority nội vùng, hoạt động độc lập | Messages cần truyền qua liên kết A↔B bị trì hoãn; DR phải tính độ trễ đồng bộ |
| Cluster 3 node trải 3 AZ trong **cùng vùng** có mạng LAN-like | Có thể chịu mất 1 AZ với queue 3 members trên 3 AZ | AZ placement, quorum và hạ tầng mạng vẫn cần kiểm thử |

**Kết luận:** với cross-region/WAN, ưu tiên **các cluster độc lập kết hợp Federation, Shovel hoặc ứng dụng relay**, thay vì kéo nhiều node vào một cluster duy nhất, trừ khi thiết kế đã chứng minh được độ trễ/độ tin cậy mạng theo yêu cầu RabbitMQ. Multi-AZ cùng khu vực với mạng ổn định có thể phù hợp **một cluster**.

### Mạng cluster không phải endpoint AMQP cho ứng dụng

Node-to-node communication cần Erlang distribution, node name resolution, shared **Erlang cookie**, port liên quan và TLS/firewall nếu cấu hình. Client AMQP 0-9-1 thường nối cổng 5672 hoặc 5671 và xác thực bằng user/vhost; **không cần biết Erlang cookie**.

Erlang cookie là secret dùng cho các nodes/CLI tin nhau; **chỉ các node dự định ở cùng cluster mới cần cookie chung**. Không chia sẻ cookie xuyên các cluster độc lập hoặc đưa nó cho service account publisher/consumer. RabbitMQ documentation mô tả các cổng nội cụm phổ biến như `4369` (EPMD) và `25672` (Erlang distribution) khi dùng cấu hình mặc định; đừng public các cổng này ra Internet.

## 9. Client kết nối nhiều node cùng cluster

Trong một cluster, Java Client có thể dùng **danh sách địa chỉ node** hoặc **load balancer**. Danh sách địa chỉ là các **endpoint thay thế để mở AMQP connection**, không phải lệnh gửi một message tới nhiều queue replicas.

```mermaid
flowchart LR
    P["Order Publisher"] -->|"connect / reconnect"| L["mq-a:5672, mq-b:5672, mq-c:5672"]
    L --> N["Một node trong Cluster A"]
    N --> EX["exchange orders.events"]
    EX --> Q["quorum queue orders.created.q"]
    Q --> R["replication nội cluster"]
```

**Không đặt địa chỉ cluster B vào cùng danh sách** như thể chúng là peers của A:

```text
Đúng: cluster A connection factory
  mq-a:5672, mq-b:5672, mq-c:5672

Sai khi muốn cùng dữ liệu RabbitMQ:
  mq-a:5672 của cluster A + mq-b1:5672 của cluster B

Vì nếu initial connect chọn cluster B, producer có thể gửi vào
exchange trùng tên nhưng thuộc broker logic KHÁC.
```

### Java AMQP 0-9-1 client: danh sách endpoints

Ví dụ tự chứa dùng **RabbitMQ Java Client**:

```java
package example.cluster;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;

public final class ClusterPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/");
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // Tất cả địa chỉ PHẢI thuộc cùng cluster logic.
        List<Address> sameCluster = List.of(
                new Address("mq-a", 5672),
                new Address("mq-b", 5672),
                new Address("mq-c", 5672));

        try (Connection conn = factory.newConnection(sameCluster);
             Channel channel = conn.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "orders.created.q", true, false, false,
                    Map.of("x-queue-type", "quorum"));
            channel.queueBind(
                    "orders.created.q",
                    "orders.events",
                    "orders.created.v1");

            channel.confirmSelect();
            String eventId = UUID.randomUUID().toString();
            byte[] body = ("order=O-1001,eventId=" + eventId)
                    .getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .deliveryMode(2) // Persistent.
                            .messageId(eventId)
                            .contentType("text/plain")
                            .build();

            channel.basicPublish(
                    "orders.events", "orders.created.v1",
                    true, properties, body); // mandatory=true.

            // Demo kiểm tra broker confirm; chưa quan sát basic.return.
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed eventId=" + eventId);
        }
    }
}
```

**Điều kiện của ví dụ:** Java Client có dependency phù hợp, broker đã cấu hình DNS/network/ACL và cluster **đã được hình thành**. Các lệnh declare cần quyền `configure/write/read` phù hợp; trong production nên **provision topology riêng** rồi dùng runtime account quyền tối thiểu.

**Giới hạn độ tin cậy:** `waitForConfirmsOrDie` xác nhận publish được broker xử lý nhưng, với `mandatory=true`, cần đăng ký **ReturnListener**/theo dõi `basic.return` để biết message có route tới queue hay không. Timeout/mất connection trước confirm là trạng thái **UNKNOWN**, không chứng minh message bị mất. Nếu gửi quan trọng, dùng **transactional outbox + publisher confirms + returns + consumer idempotency** thay vì chỉ in log.

### Auto recovery không đảm bảo gửi lại message

Trong Java Client:

- Tự động recovery có thể reconnect và phục hồi channels/consumers/topology trong những điều kiện hỗ trợ.
- **Initial connection thất bại** thường phải được ứng dụng retry riêng; automatic recovery không tự khởi chạy khi chưa từng mở được connection.
- Một publish diễn ra trong lúc connection hỏng **không tự được buffer/replay** bởi Java Client.
- Consumer có thể nhận **redelivery** sau node fail/reconnect. Delivery tags thuộc channel; không dùng chúng làm idempotency keys.
- Cần dùng connection factory/endpoint list khác cho cluster B **nếu ứng dụng có chủ đích làm DR sang B**.

**Một warning thực tế:** client nối được tới node còn sống không đủ chứng minh quorum queue vẫn có majority. Node AMQP listener vẫn có thể sẵn sàng cho TCP trong khi **queue cụ thể** không elect được leader.

## 10. Spring Boot/Spring AMQP: một connection factory cho một cluster

Với **Spring Boot 3.5**, sử dụng `spring-boot-starter-amqp` cho RabbitMQ AMQP 0-9-1. Ví dụ cấu hình nhiều địa chỉ trong **Cluster A**:

```yaml
spring:
  rabbitmq:
    addresses: "amqp://mq-a:5672,amqp://mq-b:5672,amqp://mq-c:5672"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: "/"
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Tham số `addresses` chỉ mô tả **những node AMQP thay thế trong cùng cluster**. Khi sử dụng `addresses`, `host` và `port` riêng bị bỏ qua theo Spring Boot. Với production, nên dùng `amqps://`, kiểm tra CA/hostname, quản lý secrets và phân quyền vhost. Nếu cơ sở hạ tầng cung cấp một **load balancer có health checks và TLS phù hợp**, ứng dụng có thể kết nối một endpoint LB thay cho danh sách nodes.

**Không dùng một `RabbitTemplate` với endpoint list trộn Cluster A và Cluster B** rồi mong hai cluster tự đồng bộ message/queue state. Nếu có disaster recovery:

- Tách cấu hình và connection factory **primary/secondary**.
- Có trạng thái route traffic cấp ứng dụng; failover phải được **điều phối**, không chỉ random chọn server.
- Provision exchange, queue, bindings, credentials và policies ở mỗi cluster **trước khi failover**.
- Kiểm tra backlog/outbox và khả năng replay event; client chỉ đổi endpoint không mang theo message.

Spring `@RabbitListener` gọi container ACK sau khi handler thành công khi `acknowledge-mode=auto`; đây là cơ chế xử lý **một delivery** trong cluster đang kết nối, không phải ACK ở cluster thứ hai.

## 11. Hai cluster độc lập: không có đồng bộ "miễn phí"

Giả sử có:

```text
Cluster A (region-a):
  vhost /
  exchange orders.events (topic)
  queue orders.created.q (quorum)
  message IDs: evt-1, evt-2, evt-3

Cluster B (region-b):
  vhost /
  exchange orders.events (topic)
  queue orders.created.q (quorum)
  message IDs: (empty)
```

RabbitMQ không tự phát hiện tên exchange/queue giống nhau để chuyển `evt-1..evt-3` từ A sang B. **Publisher confirm ACK ở A không phải publisher confirm của B**, và **consumer ACK ở A không ACK bất kỳ message nào ở B**. Quorum leader của `orders.created.q` ở A không có chung Raft log với quorum leader của `orders.created.q` ở B.

Muốn lưu lượng đến B, cần cơ chế **tường minh**:

1. **Federated exchanges** để đưa luồng sự kiện từ exchange của cluster A sang exchange cluster B.
2. **Federated queues** cho trường hợp work queue cần di chuyển message đến nơi có consumer theo semantics của Federation.
3. **Shovel** để consume từ một queue ở A rồi republish tới exchange/queue đích ở B.
4. **Application-level relay/dual-write** (thường kết hợp outbox) khi cần quy tắc business, mapping schema, routing, bảo mật hoặc định tuyến theo tenant.

Các liên kết cross-cluster thường bất đồng bộ, có khả năng bị lag hoặc dừng khi WAN lỗi. **Không công cụ nào tự biến hai broker độc lập thành một atomic shared queue** với ACK và transaction chung.

## 12. Federation exchange: copy luồng sự kiện xuyên cluster

Federation có khái niệm **upstream** (nguồn) và **downstream** (nhận). Exchange federation đưa message flow từ upstream exchange tới downstream exchange theo routing/binding và khả năng liên kết.

```mermaid
flowchart LR
    A["Publisher region A"] --> EA["Exchange orders.events ở Cluster A"]
    EA --> QA["Local analytics A queue"]
    EA -.->|"Federation link: async"| EB["Exchange orders.events ở Cluster B"]
    EB --> QB["Notification B queue"]
    EB --> QC["Analytics B queue"]
```

**Điểm cần nhớ:**

- Federation là kết nối AMQP giữa **hai broker/cluster độc lập**, không phải Erlang cluster membership; có thể nối qua WAN/TLS.
- Nó thường **lựa chọn forwarding dựa trên downstream bindings**, không phải luôn copy mọi message vô điều kiện. Những message không có subscription cần thiết có thể không được forward.
- Mỗi cluster tự sở hữu vhost, users, permissions, exchange policies và queue lifecycle.
- Nếu link ngắt, phải giám sát link state/lag và kiểm chứng backlog/khả năng phục hồi; **không** tự giả định event cũ luôn được giữ vô hạn và replay.
- Hai chiều A→B và B→A không phải active-active an toàn chỉ bằng bật hai links; phải kiểm tra loop prevention, routing, dedup và business data ownership.

### Quy trình cấu hình khái niệm

1. Bật plugin `rabbitmq_federation` ở downstream cluster, và Management integration nếu cần giao diện.
2. Tạo dedicated user ở upstream vhost với quyền đọc/consume cần cho liên kết; sử dụng TLS và certificate validation.
3. Khai báo upstream parameter ở downstream, gồm AMQP URI tới upstream (được bảo vệ secret), tên exchange và retry settings.
4. Tạo **user policy** cho downstream exchange với key `federation-upstream` hoặc cấu hình upstream set phù hợp.
5. Tạo downstream queue/binding dự kiến nhận event.
6. Kiểm tra liên kết hoạt động và event thực sự đến B, kể cả sau ngắt mạng/khôi phục.

Ví dụ definition policy minh họa (đặt ở downstream, không chứa password):

```json
{
  "name": "federate-orders-events",
  "pattern": "^orders[.]events$",
  "apply-to": "exchanges",
  "definition": {
    "federation-upstream": "region-a"
  }
}
```

**Lưu ý:** policy **không tự tạo upstream parameter** tên `region-a` hoặc trao quyền kết nối; hai thành phần này phải được provision riêng. Tránh đặt credentials thật trong CLI/shell history hay example config đã commit.

## 13. Federation queue không giống Federation exchange

Exchange federation thường dùng để **copy luồng event** đến consumer groups ở cluster khác. **Queue federation** có semantics work queue khác: nó có thể chuyển message từ upstream queue đến downstream queue khi có nhu cầu từ consumers phía downstream, theo điều kiện của local consumers.

| Đặc điểm | Federated exchange | Federated queue |
|---|---|---|
| Đối tượng liên kết | Exchange ở upstream/downstream | Queue ở upstream/downstream |
| Hành vi chủ yếu | Forward/copy message flow phù hợp với bindings | **Di chuyển message** giữa queue khi bên upstream không có local consumer phù hợp |
| Số bản message | Có thể có ở mỗi downstream queue riêng | Không hiểu là mỗi cluster giữ toàn bộ bản copy của một logical message |
| Trường hợp sử dụng | Pub/sub cross-region, analytics, event fanout | Work distribution giữa những nơi có consumers |
| Thận trọng | Downstream bindings, loops, event duplicates | Consumer locality, delay, trường hợp `basic.get` không kéo message từ remote |

Federated queues không tự sao chép mọi message thành **hai bản độc lập để làm DR backup**. Nếu yêu cầu là B **luôn** có bản sao toàn bộ event để replay, cần lựa chọn kiến trúc stream/event log/replication tương ứng và xác minh RPO, không nhầm với queue federation.

## 14. Shovel: consume từ nguồn và republish sang đích

**RabbitMQ Shovel** kết nối tới queue nguồn rồi **consume** message, publish lại vào broker/exchange đích. Vì nó hoạt động ở tầng thấp hơn Federation, Shovel phù hợp khi muốn kiểm soát rõ nguồn queue, đích exchange và đường vận chuyển:

```mermaid
flowchart LR
    PA["Producer"] --> EA["Exchange A"]
    EA --> SQ["Queue transfer.outbox.q (Cluster A)"]
    SQ --> SH["Shovel worker"]
    SH -->|"Publish lại, nhận confirm theo ack mode"| EB["Exchange B (Cluster B)"]
    EB --> DQ["Queue B"]
    EB --> AU["Audit queue B"]
```

Một luồng Shovel thông thường:

1. Consume message từ **queue nguồn** của A.
2. Republish message tới **exchange đích** ở B.
3. ACK queue nguồn theo **ack mode** được cấu hình (ví dụ sau publish confirm).
4. Retry/reconnect khi link B gián đoạn, theo policy/semantics của Shovel.

Nếu ACK nguồn xảy ra trước khi B xác nhận publish, có nguy cơ mất dữ liệu. Nếu B xác nhận rồi Shovel crash trước khi ACK nguồn, có thể **forward trùng** sau recovery. Vì vậy chọn ack mode phù hợp và thiết kế consumer ở B **idempotent**.

**Shovel không phải "quorum replica" của RabbitMQ cluster.** Message đã được republish thành **bản gửi mới ở cluster B**, với xác nhận/vòng đời riêng. Nó không chuyển theo một shared Raft log/transaction giữa hai cluster.

## 15. Federation hay Shovel hay application relay?

| Tiêu chí | Federation | Shovel | Application relay/outbox |
|---|---|---|---|
| Mục tiêu | Liên kết exchange/queue theo semantics RabbitMQ | Consume một queue, republish tới đích rõ ràng | Business-aware routing/transform/reconciliation |
| Việc lập trình | Tương đối ít, dùng plugin/policy | Ít, dùng plugin và parameter | Cần viết/duy trì ứng dụng |
| Điều kiện forwarding | Federation exchange theo bindings; queue federation theo consumers | Có message ở source queue thì có thể move | Do logic app quyết định |
| Transform payload/schema | Hạn chế | Hạn chế | Linh hoạt, có validation/schema mapping |
| Delivery semantics | Bất đồng bộ; cần test lag/duplicate | Tùy ack mode; rủi ro duplicate | Phụ thuộc outbox/idempotency |
| Phạm vi quyền | Dedicated AMQP federation links | AMQP read source/write destination | App credentials cho từng cluster |
| Rủi ro | Cấu hình topology và loops | Sai ack mode, nghẽn source queue | Dual-write, outbox lag, logic phức tạp |

**Không có công cụ tốt nhất trong mọi trường hợp.** Nếu bài toán chỉ là **pub/sub sự kiện** ở hai vùng, exchange federation thường tự nhiên hơn. Nếu cần **dịch chuyển backlog một queue** hoặc migration cutover có đích rõ, Shovel có thể hợp lý. Nếu cần **business transactional outbox, schema chuyển đổi hoặc tenant routing**, relay ở tầng ứng dụng cho nhiều quyền kiểm soát hơn.

## 16. Active-passive và active-active giữa hai cluster

### Active-passive (DR)

Cluster A xử lý production, cluster B được provision sẵn để tiếp nhận khi A gặp thảm họa. Trước failover:

- B cần sẵn vhost, exchange, queue, bindings, users/permissions, policy và TLS certificates.
- Cần replication/event forwarding hoặc replay source dữ liệu phù hợp nếu muốn **B có dữ liệu nghiệp vụ trước khi A hỏng**.
- Ứng dụng cần một **cơ chế chuyển endpoint traffic** (service discovery, DNS, LB, feature flag hoặc orchestrator) có kiểm soát.
- Cần đánh giá backlog outbox ở A, event đã broker ACK nhưng chưa chuyển B, và consumer business side effects đã hoàn tất.
- Failback từ B về A là **một quy trình khác**, không được bật lại producer A rồi giả định tự đồng bộ trạng thái.

### Active-active (hai vùng nhận ghi)

Hai cluster xử lý workload cục bộ đồng thời; mỗi vùng có thể tiếp tục làm việc khi WAN lỗi. Đổi lại:

- Cùng một order/payment ở hai vùng có thể được cập nhật đồng thời nếu không có **single-writer ownership**.
- Bidirectional federation/relay có thể tạo **duplicate, loop, ordering race** hoặc event cũ áp lên state mới.
- Mỗi vùng có thể thấy dữ liệu **eventually consistent**, không có transaction ACID xuyên vùng.
- Phải chọn ranh giới sở hữu: region/tenant/aggregate partition, fencing tokens, event ID, version/conflict resolution, DLQ/reconciliation.

**Ví dụ an toàn hơn:** tenant A chỉ có một writer ở Cluster A, tenant B chỉ có writer ở Cluster B; sự kiện có thể được forward sang vùng kia phục vụ analytics. Khi cần chuyển tenant sang vùng mới, dùng runbook migration có khóa/fencing và reconcile, không cho hai vùng tự do xử lý cùng một payment.

### Không so sánh availability bằng số node tổng cộng

Hai cluster ba node không tạo một "quorum sáu node" chung. Mỗi cluster có metadata consensus riêng, và **mỗi quorum queue trong từng cluster** có leader/member riêng. Link A↔B đi down không khiến một queue ở A tự elect leader từ một node B.

## 17. RPO, RTO và giới hạn của failover

- **RPO (Recovery Point Objective):** số dữ liệu được phép mất hoặc khoảng thời gian dữ liệu chưa được đồng bộ khi thảm họa xảy ra.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để hệ thống phục vụ lại sau thảm họa.

Ví dụ:

```text
09:00:00  Publisher A gửi event evt-101, broker A confirm ACK
09:00:01  Federation/Shovel chưa kịp chuyển evt-101 sang B
09:00:02  Cluster A mất hoàn toàn, không thể khôi phục từ A
09:01:00  Application chuyển endpoint sang B

Kết luận:
  B có thể KHÔNG có evt-101.
  60 giây để chuyển endpoint KHÔNG đồng nghĩa RPO=0.
  Cần outbox/event store/replay/backup hoặc cơ chế khác
  để đáp ứng RPO nghiệp vụ đã cam kết.
```

**Publisher confirm của A chỉ nói về A**, không phải một bảo đảm end-to-end rằng B đã có bản sao. Muốn RPO=0 trên hai vùng dưới mọi sự cố thì cần thảo luận lại yêu cầu consistency/latency/availability; asynchronous replication thông thường không thể tự cam kết zero data loss.

Khi failover ứng dụng, chú ý **in-flight messages**:

1. Message A đã xử lý nghiệp vụ nhưng consumer ACK chưa tới → sau recovery/replay có thể redelivery.
2. Publisher gửi A rồi timeout → trạng thái **UNKNOWN**, có thể gửi lại tới B.
3. Shovel đã forward B nhưng chưa ACK source A → có thể forward lần nữa.
4. Hai consumer chạy ở A và B cùng tác động một side effect bên ngoài → cần idempotency key/business lock liên vùng.
5. Nếu metadata topology B chưa được provision, app vừa failover có thể nhận `NOT_FOUND`, `NO_ROUTE` hoặc `ACCESS_REFUSED`.

**RTO nhỏ** có thể đạt bằng automation routing và B được provision sẵn, nhưng **RPO nhỏ** đòi hỏi replication/replay/durable source phù hợp; chúng là hai mục tiêu độc lập phải kiểm tra bằng disaster-recovery drills.

## 18. Thực hành bằng Docker Compose: một cluster ba node và một broker độc lập

Mục tiêu lab là **quan sát trực tiếp** rằng:

1. Các node `mq-a`, `mq-b`, `mq-c` sau `join_cluster` thuộc **cùng một cluster**.
2. Node `mq-independent` là **một RabbitMQ độc lập** (có thể coi là cluster một node cho demo), dù sử dụng cùng loại image.
3. Queue và metadata tạo ở cluster A được nhìn thấy từ các node A, **nhưng không xuất hiện tự động** ở broker độc lập.
4. Khi một node A hỏng, quorum queue đủ ba members có thể tiếp tục khi còn majority; độc lập với kết quả của broker thứ hai.

Để giảm tải máy lab, dùng một cluster ba node và một broker một node. Đây **không** phải mẫu DR production có HA cho cả hai cluster. Với production, cân nhắc mỗi cluster ba hoặc năm node, replica placement theo AZ, backup và automation.

### 18.1. File Compose cho lab

Tạo một thư mục lab **riêng** (ngoài production repository), lưu nội dung sau thành `compose.yaml`. Mẫu image `rabbitmq:4.3-management` hướng tới RabbitMQ 4.3; hãy xác nhận tag phù hợp với môi trường/container registry trước khi chạy. Cần Docker đủ RAM cho bốn broker.

```yaml
services:
  mq-a:
    image: rabbitmq:4.3-management
    hostname: mq-a
    environment: &cluster_a_env
      RABBITMQ_ERLANG_COOKIE: "ClusterACookieForLocalLabOnly12345"
      RABBITMQ_DEFAULT_USER: "lab_user"
      RABBITMQ_DEFAULT_PASS: "lab_password_only"
    ports:
      - "127.0.0.1:5673:5672"
      - "127.0.0.1:15673:15672"
    volumes:
      - mq_a_data:/var/lib/rabbitmq

  mq-b:
    image: rabbitmq:4.3-management
    hostname: mq-b
    environment: *cluster_a_env
    ports:
      - "127.0.0.1:5674:5672"
    volumes:
      - mq_b_data:/var/lib/rabbitmq

  mq-c:
    image: rabbitmq:4.3-management
    hostname: mq-c
    environment: *cluster_a_env
    ports:
      - "127.0.0.1:5675:5672"
    volumes:
      - mq_c_data:/var/lib/rabbitmq

  mq-independent:
    image: rabbitmq:4.3-management
    hostname: mq-independent
    environment:
      RABBITMQ_ERLANG_COOKIE: "IndependentCookieLocalLabOnly56789"
      RABBITMQ_DEFAULT_USER: "lab_user"
      RABBITMQ_DEFAULT_PASS: "lab_password_only"
    ports:
      - "127.0.0.1:5676:5672"
      - "127.0.0.1:15676:15672"
    volumes:
      - mq_independent_data:/var/lib/rabbitmq

volumes:
  mq_a_data:
  mq_b_data:
  mq_c_data:
  mq_independent_data:
```

**Lưu ý bảo mật:** cookie và password chỉ là chuỗi minh họa cho broker cục bộ không có dữ liệu thật. Không dùng secrets cố định này ở môi trường chia sẻ, và không public ports Erlang distribution ra Internet. Các node cùng cluster cần cookie chung để xác thực inter-node; **cookie chung chưa đủ tạo membership**, còn phải join/peer discovery. Broker độc lập dùng cookie khác để phản ánh phạm vi tin cậy riêng.

Các **named volumes** giữ dữ liệu node sau khi `docker compose down`, nên việc chạy lại lab có thể vẫn thấy metadata/queue state từ lần trước. Muốn làm lại từ đầu, chỉ khi chắc chắn đây là **lab disposable**, đã dừng hoàn toàn và không có dữ liệu cần giữ, dùng `docker compose down -v` để xóa volumes của **project lab đó**; lệnh này làm mất toàn bộ RabbitMQ data trong volumes liên quan, tuyệt đối không dùng trên production.

### 18.2. Khởi động và join cluster A

```bash
docker compose up -d

# Quan sát mỗi node ban đầu là một broker riêng.
docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose exec mq-independent rabbitmq-diagnostics cluster_status

# RabbitMQ 4.1+ join_cluster thực hiện chuẩn bị nội bộ;
# không cần stop_app/reset thủ công trước khi join.
# CHỈ làm trên node b/c chưa có dữ liệu thật.
docker compose exec mq-b rabbitmqctl join_cluster rabbit@mq-a
docker compose exec mq-c rabbitmqctl join_cluster rabbit@mq-a

# Sau khi join, phải thấy ba running nodes của Cluster A.
docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose exec mq-b rabbitmq-diagnostics cluster_status
docker compose exec mq-c rabbitmq-diagnostics cluster_status

# Broker độc lập chỉ thấy node của chính nó.
docker compose exec mq-independent rabbitmq-diagnostics cluster_status
```

**Không chạy `join_cluster` trên node có dữ liệu production.** Lệnh này có thể reset/trở thành thành viên của cluster đích, thay metadata/queue data của node join. Phiên bản RabbitMQ 4.1+ không yêu cầu gọi `stop_app`/`reset` trước, nhưng **điều đó không làm thao tác join trở nên vô hại**. Với môi trường Kubernetes/production, nên dùng peer discovery/operator và runbook riêng.

Kết quả mong đợi của cluster A:

```text
Cluster A:
  rabbit@mq-a
  rabbit@mq-b
  rabbit@mq-c

Independent broker:
  rabbit@mq-independent
```

Nếu join thất bại, kiểm tra Docker network DNS, hostname/Erlang node name, cookie, Erlang distribution ports, version compatibility, permissions và logs. Không tiếp tục tạo queue rồi gọi thử `reset` ngẫu nhiên để chữa lỗi.

### 18.3. Tạo queue và xác minh namespace

1. Truy cập Management UI cluster A tại `http://127.0.0.1:15673`, đăng nhập `lab_user / lab_password_only`.
2. Tạo exchange `orders.events` loại topic, durable.
3. Tạo queue `orders.created.q` loại **quorum**, durable; bind từ exchange với routing key `orders.created.v1`.
4. Publish message qua Management UI hoặc Java Client, có thuộc tính persistence/ID phù hợp.
5. Đọc queue details trên A, rồi dùng CLI từ **mq-a, mq-b, mq-c** để thấy queue definition cùng tên.
6. Truy cập broker độc lập ở `http://127.0.0.1:15676`. Queue `orders.created.q` **không xuất hiện**, trừ khi bạn đã chủ động tạo nó trong broker độc lập.

```bash
docker compose exec mq-a rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker compose exec mq-b rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

docker compose exec mq-c rabbitmq-queues quorum_status -p / \
  orders.created.q

docker compose exec mq-independent rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers
```

**Cần đọc `quorum_status` để biết leader và followers thật.** Đừng đoán leader ở node nhận connection khi queue đã tồn tại hoặc sau rebalancing/failover.

### 18.4. Tạo cùng tên queue ở broker độc lập thì sao?

Bạn có thể tự tạo exchange `orders.events` và queue `orders.created.q` tại broker độc lập. Hệ thống sẽ có:

```text
Cluster A:
  orders.created.q (đã có eventId evt-101)

Broker independent:
  orders.created.q (trống)

Tên giống nhau ≠ cùng queue.
```

Gửi event `evt-102` vào broker độc lập **không tự xuất hiện ở cluster A**. Chỉ khi cấu hình Federation/Shovel/relay hoặc producer gửi có chủ đích tới cả hai thì dữ liệu mới có đường liên quan giữa chúng. Không dùng "hai UI thấy queue cùng tên" làm bằng chứng HA replication.

## 19. Thử failover trên cluster A và tính độc lập của broker B

### Test A — Một member của quorum queue hỏng

Sau khi kiểm tra quorum queue có ba members trải trên ba node:

```bash
# Chọn một node A để dừng trong LAB. Đọc quorum_status trước.
docker compose stop mq-b

docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose exec mq-a rabbitmq-queues quorum_status -p / \
  orders.created.q

# Khôi phục member.
docker compose start mq-b
docker compose exec mq-a rabbitmq-diagnostics cluster_status
```

Với quorum queue có **2/3 members còn hoạt động** và mạng liên lạc bình thường, queue vẫn có thể phục vụ sau khi leader election/recovery cần thiết. Nếu client đang kết nối tới `mq-b` thì connection của nó bị mất, phải reconnect qua node khác; nếu client đang ở node A còn sống thì có thể không cần reconnect dù leader queue di chuyển. **Đừng đánh đồng queue availability với connection continuity.**

### Test B — Broker độc lập dừng

```bash
docker compose stop mq-independent
docker compose exec mq-a rabbitmq-diagnostics cluster_status
docker compose start mq-independent
```

Cluster A vẫn có membership và quorum queue data riêng; dừng broker độc lập không làm A mất một member. Nếu có Federation/Shovel link sang broker độc lập, link này sẽ lỗi/retry trong thời gian broker B dừng, nhưng **không biến hai cluster thành cùng một Raft group**.

### Test C — Mất majority của queue

Chỉ trong lab được cách ly và sau khi chắc chắn không có dữ liệu cần giữ:

1. Đọc `quorum_status` xác định ba members.
2. Dừng **hai node chứa members** để queue còn 1/3, không có majority.
3. Quan sát publish/consume tới queue bị gián đoạn hoặc timeout; kiểm tra logs và queue status.
4. Khởi động lại hai nodes, xác minh majority và leader phục hồi.
5. Gửi lại message với event ID ổn định nếu publish trước chưa có confirm, rồi kiểm tra dedup.

**Không thực hiện test mất majority, `reset` hay `forget_cluster_node` trên production.** Những thao tác này ảnh hưởng nghiêm trọng đến dữ liệu và quyền truy cập; test chỉ được phép chạy trên cluster disposable.

### Test D — Cross-cluster link bị cắt

Khi đã tạo một **Federation hoặc Shovel link** phù hợp với cấu hình test:

1. Publish message vào cluster A và xác minh B nhận được khi link hoạt động.
2. Ngắt kết nối WAN/proxy giữa A và B nhưng **giữ inter-node network nội bộ cluster A**.
3. Xác nhận các local queues trong A vẫn hoạt động khi A có majority.
4. Quan sát link state/lag/queue backlog; B chỉ xử lý dữ liệu đã có hoặc dữ liệu sản xuất cục bộ.
5. Khôi phục link và kiểm tra số message, event IDs, duplicate handling, replay và DLQ.

Điều kiện test phải được xác định theo kiểu link: exchange federation có thể forward theo bindings; Shovel có thể move từ queue nguồn; **không có một con số copy giống nhau cho cả hai**.

## 20. Producer confirms, consumer ACK và bảo đảm sau failover

Một cluster nhiều node hoặc nhiều cluster độc lập **không thay đổi ý nghĩa** của các xác nhận AMQP:

| Tín hiệu | Phạm vi bảo đảm | Không thể suy luận |
|---|---|---|
| Publisher confirm ACK | Broker/queue trong cluster nhận publish theo semantics loại queue | Cluster B đã có message; consumer đã xử lý |
| Mandatory return | Không route được tới queue nào tại exchange hiện hành | Mọi queue ở cluster khác đều nhận |
| Consumer ACK | Một delivery trên queue đã được settle | Business side effect trên vùng khác đã hoàn tất |
| Quorum majority | Queue replica group có đồng thuận để tiến hoạt động | Zero data loss trong mọi thảm họa đa vùng |
| Federation/Shovel delivery | Cross-cluster message đã đi qua liên kết theo semantics plugin | Atomic transaction giữa hai broker |

### Quy tắc an toàn

1. **Publisher:** lưu business event/outbox bền vững, bật confirms và returns; timeout confirm là **UNKNOWN**.
2. **Consumer:** commit side effect rồi ACK, dedup bằng `eventId`/business key; chấp nhận redelivery sau leader failover.
3. **Cross-cluster relay:** xác minh đích chấp nhận message trước khi ACK nguồn theo semantics hỗ trợ, chấp nhận có thể forward trùng.
4. **Topology:** provision exchange/queue/binding và user permissions của B trước khi failover.
5. **DR:** diễn tập phục hồi A/B, đối soát inbox/outbox/queue lag và kiểm tra RPO/RTO thực tế.

**Quorum queue không phải backup.** Nếu toàn cluster mất hạ tầng vật lý và mọi queue replica đều mất, chúng không thể tự phục hồi từ một cluster khác. Backup/restore, event store, durable outbox và cross-cluster replication là các quyết định bổ sung.

## 21. Vận hành và observability theo từng cấp

### Cấp node và cluster

```bash
# Chạy trên đúng node của cluster được giám sát.
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners

# Kiểm tra replica membership / leader của một quorum queue.
rabbitmq-queues quorum_status -p / orders.created.q

# Kiểm tra liệu node có quorum-critical trước bảo trì hay không.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Khi dùng RabbitMQ stream và plugin tương ứng:
rabbitmq-streams stream_status -p / orders.audit.stream
```

Các câu lệnh phụ thuộc queue/stream đã được tạo và quyền operator trên node. `check_if_node_is_quorum_critical` giúp nhận diện việc dừng node có thể khiến một queue/stream mất majority; cần kết hợp với placement và application SLO, không chỉ dựa một output.

### Cấp ứng dụng và business

| Nhóm metric/log | Một cluster nhiều node | Hai cluster độc lập |
|---|---|---|
| Cluster membership, reachable nodes | Một tập node chung | Theo dõi mỗi cluster riêng |
| Quorum leaders/members, unavailable queues | Theo từng queue trong một cluster | Theo từng queue tại từng cluster |
| Publisher confirm p95/p99, NACK, returns | Theo cluster/node/queue | Thêm nhãn source/destination cluster |
| Queue Ready/Unacked, consumer count, DLQ | Queue logic toàn cluster | Backlog riêng từng cluster, tránh cộng bừa |
| Federation/Shovel links | Chỉ khi dùng links khác | **Bắt buộc** giám sát link state, lag, failures |
| RPO/RTO drill | HA node failover thời gian thực | Cross-region DR và replay/failback |
| App outbox/inbox/eventId | Cần cho idempotency | Càng quan trọng với replay/duplicate xuyên cluster |
| Security | Cookie/inter-node TLS + AMQP ACL | ACL, certificates, auth backend riêng từng cluster/link |

### Alert có ý nghĩa

- Một node không reachable hoặc cluster membership khác baseline.
- Queue/stream thiếu majority hoặc quorum-critical khi chuẩn bị maintenance.
- Quorum leader elections thường xuyên, confirm latency tăng, NACK/timeouts bất thường.
- Queue backlog hoặc DLQ tăng sau node failover hoặc WAN link outage.
- Federation link stopped/failed, Shovel stalled hoặc backlog source không giảm.
- Client reconnect storm, channel errors, expired TLS certificates hoặc permissions drift.
- Cross-cluster consumer side effect **trùng** hoặc event end-to-end latency vượt SLO.

**Không chỉ alert "3/3 RabbitMQ nodes healthy".** Một quorum queue ba members có thể mất majority khi hai member hỏng dù cluster vẫn còn những node khác. Ngược lại, AMQP listener healthy không chứng minh queue leader và consumer đã phục hồi.

## 22. Bảo mật và phân quyền giữa các cluster

**Trong cùng cluster:**

- Node-to-node Erlang distribution dùng shared secret Erlang cookie, node naming, DNS và cổng nội bộ; bảo vệ cookie như secret.
- Từng application vẫn có user/vhost permissions `configure/write/read` cho exchange/queue.
- Inter-node TLS nếu được thiết lập phải được cấp/rotate certificates đúng ở mọi node.

**Giữa các cluster độc lập:**

- Federation/Shovel kết nối AMQP tới upstream/downstream bằng **dedicated user credentials** và vhost permissions.
- Dùng `amqps`, xác minh CA/SAN/hostname, bảo vệ secrets; không chia sẻ Erlang cookie.
- Đừng cấp write/read `.*` cho link nếu chỉ cần một exchange/queue.
- Không tự động đồng bộ users/passwords/policies chỉ vì queue cùng tên: dùng GitOps/IaC và kiểm tra drift.
- Nếu hai vùng phải tuân thủ data residency, kiểm tra **nội dung event được chuyển**: federation có thể mang payload/PII ra vùng khác, không chỉ di chuyển metadata.

**Sự cách ly vật lý vẫn cần đánh giá:** hai cluster độc lập trên cùng một cụm máy lưu trữ, cùng load balancer, cùng mạng, cùng secret store vẫn có thể chịu **common-mode failure**. "Hai cluster" không tự đồng nghĩa DR tốt nếu chia sẻ toàn bộ hạ tầng nền.

## 23. Anti-pattern cần tránh

| Anti-pattern | Vì sao sai | Thay thế |
|---|---|---|
| "Có 3 node nên mọi classic queue có 3 bản" | Metadata replica ≠ queue data replica | Chọn quorum queues/streams và kiểm tra members |
| "Node chết thì mọi client tự chuyển mà không mất publish" | Connection fail và publish UNKNOWN có thể xảy ra | Recovery + confirms/outbox/idempotency |
| "Đưa các node ở 3 vùng WAN vào cùng cluster cho HA" | Raft/metadata/internal network cần LAN-like reliability | Cluster mỗi vùng, Federation/Shovel/relay cross-region |
| "Queue tên giống nhau ở hai cluster là một queue" | Metadata/state/ACK hoàn toàn riêng | Provision & data transfer cụ thể |
| "Load balancer làm replication" | LB chỉ route TCP/connections | Quorum queue/stream replication |
| "Quorum 3 trên cluster 7 sẽ tự thành 7 replicas" | Queue members không tự tăng theo cluster size | Membership management/CMR theo docs |
| "Có 3 cluster nên quorum majority chung 2/3" | Consensus Raft không vượt cluster boundary | Majority của **từng replicated resource trong từng cluster** |
| "Dùng `pause_minority` trên RabbitMQ 4.3+" | Partition strategies cũ của Mnesia đã bị loại | Dùng semantics Khepri/Raft và docs đúng version |
| "Bật Federation là backup mọi queue history" | Federation forwarding theo semantics links/bindings, không là full snapshot | Event store/backfill, backup và DR testing |
| "Queue federation nhân bản mọi message cho từng vùng" | Nó move work queue theo consumer placement | Chọn exchange federation hoặc data replication phù hợp |
| "Shovel chắc chắn exactly-once" | ACK nguồn và publish đích không atomic transaction | Ack-on-confirm + eventId/idempotency |
| "Publisher confirm ACK ở A nghĩa là B đã nhận" | Confirm chỉ ở một broker/cluster | Theo dõi cross-cluster relay/ack, RPO |
| "Tự động đổi endpoint A→B khi A timeout" | Chưa chắc dữ liệu B đầy đủ, có thể duplicate side effect | DR failover có điều phối, reconcile |
| "Hai vùng cùng xử lý một payment để tăng availability" | Side effects có thể bị thực hiện hai lần | Single-writer/fencing/idempotency key |
| "Dừng hai node để thử ngay trên production" | Có thể mất majority và ngừng dịch vụ | Resilience drills trên cluster riêng |

## 24. Checklist ra quyết định kiến trúc

Trước khi chọn **một multi-node cluster** hay **nhiều cluster độc lập**, trả lời:

1. Nodes có ở **cùng vùng** với mạng LAN-like reliability/latency hay nằm xa qua WAN?
2. Mục tiêu là **node/AZ HA**, **migration**, **DR**, **data residency** hay **scaling workloads**?
3. Ứng dụng yêu cầu bao nhiêu message/giây, backlog bao lớn, cần stream replay hay work queue?
4. Queue types là classic, quorum hay stream? Số replicas và vị trí member/leader ở đâu?
5. Node failure, mất majority, WAN partition làm ảnh hưởng **queue cụ thể** ra sao?
6. Client sẽ connect qua danh sách nodes/LB nào? Có initial connection retry và recovery không?
7. Có publisher confirms/returns, consumer ACK sau commit và idempotency không?
8. Hai cluster khác nhau có cần trao đổi **toàn bộ message** hay chỉ một nhóm sự kiện?
9. Federation exchange, queue federation, Shovel hay application outbox/relay phù hợp semantics?
10. RPO/RTO mong muốn có được đo bằng bài DR drill thực tế không?
11. Ai sở hữu IaC của exchange/queue/bindings/users/policies cho **từng cluster**?
12. Ai vận hành TLS, Erlang cookie, Federation links, monitoring và runbook failover/failback?

### Gợi ý lựa chọn theo tình huống

| Tình huống | Kiến trúc gợi ý | Vì sao |
|---|---|---|
| E-commerce một vùng, cần HA khi mất một node/AZ | Một cluster 3 node + quorum queues 3 members phân bố AZ | Metadata chung, queue Raft replication nội vùng |
| Doanh nghiệp có hai vùng xa, muốn nhận event ở cả hai | Một cluster mỗi vùng + exchange Federation hoặc relay | Chấp nhận WAN gián đoạn, routing event bất đồng bộ |
| Migration từ broker/cluster cũ sang cluster mới | Hai cluster độc lập, Shovel/Federation tùy mục tiêu + cutover | Không ép hai RabbitMQ versions tham gia cùng membership |
| Tenant cần cô lập vận hành/data residency | Cluster riêng theo domain/vùng + user/vhost/IaC | Phân tách failure domain và chính sách |
| Một batch consumer được chuyển từ region A sang B | Queue Federation hoặc Shovel được thử nghiệm đúng semantics | Di chuyển work backlog có kiểm soát |
| Payment cần strong single-writer per order trên nhiều vùng | Ownership/fencing ở tầng business + outbox/relay | Tránh hai vùng gây duplicate side effect |

## 25. Câu hỏi tự kiểm tra

1. Ba node trong một cluster có đồng nghĩa ba bản message của mọi queue không?
2. Metadata nào được chia sẻ trong một RabbitMQ cluster?
3. Một client AMQP nối `mq-c` có consume non-exclusive queue leader ở `mq-a` được không?
4. Quorum queue ba members cần bao nhiêu member để tiến các thao tác cần consensus?
5. Cluster bảy node, quorum queue ba members mất hai members: bốn node còn lại có cứu được queue ngay không?
6. Vì sao load balancer không phải data replication?
7. Hai cluster có exchange `orders.events` cùng tên và vhost `/`, message gửi A có tự xuất hiện B không?
8. Trong RabbitMQ 4.3+, Khepri thay thế thành phần nào và điều gì đã thay đổi về partition strategy?
9. Tại sao không nên trải một cluster qua WAN không ổn định?
10. Khác nhau giữa federated exchange và federated queue là gì?
11. Shovel làm gì với queue nguồn và exchange đích?
12. Khi Shovel publish tới B thành công nhưng chưa ACK queue nguồn, có thể xảy ra gì?
13. Publisher confirm ở A bảo đảm điều gì về queue ở B?
14. Tại sao client không nên trộn endpoints của hai cluster độc lập trong cùng một connection factory dự phòng?
15. Một node còn AMQP listener nhưng queue không có majority thì publish vào queue đó có chắc thành công không?
16. RPO khác RTO ra sao? RTO một phút có nghĩa RPO bằng zero không?
17. Khi failover cluster, vì sao cần eventId/idempotency và transactional outbox?
18. Thêm node mới vào cluster có tự mở rộng membership của mọi quorum queue hiện hữu không?
19. Tại sao hai cluster riêng cùng dùng một SAN/TLS secret store vẫn có thể chịu common-mode failure?
20. Khi business cần active-active, làm sao giảm rủi ro hai vùng cùng cập nhật một payment/order?

**Gợi ý đáp án:** (1) Không, classic queue thường chỉ có data ở một node; (2) vhost/exchange/bindings/users/permissions, queue definitions; (3) được qua inter-node routing; (4) hai; (5) không tự động vì queue thiếu majority; (6) LB chỉ chuyển TCP; (7) không; (8) Khepri/Raft metadata, loại Mnesia và pause_minority/autoheal; (9) metadata/queue consensus cần LAN-like reliability; (10) exchange forward/copy event flow, queue federation move theo consumers; (11) consume rồi republish; (12) duplicate sau recovery; (13) broker A chấp nhận, không phải B; (14) sẽ kết nối tới namespace/data khác; (15) không; (16) RPO mất dữ liệu cho phép, RTO thời gian phục hồi; không; (17) retry/redelivery và trạng thái unknown; (18) không, cần member management/CMR phù hợp; (19) có hạ tầng/secret chung; (20) single-writer, fencing, version và idempotency.

## 26. Ghi nhớ

- **Một cluster nhiều node = một RabbitMQ broker logic**: metadata được chia sẻ, nodes bình đẳng; leader của **từng quorum queue/stream** có thể khác nhau.
- **Metadata được replica không đồng nghĩa queue data được replica**. Classic queue có data locality; quorum queue/stream có leader và followers với majority.
- **Một cluster không nên kéo qua WAN kém ổn định**. Với multi-region, dùng các cluster độc lập và liên kết Federation, Shovel hoặc application relay.
- **Hai cluster độc lập có namespace, queue data, permissions, ACK và Raft groups riêng**. Cùng tên exchange/queue không giúp đồng bộ.
- **Quorum majority là theo queue members**; khi leader lỗi có election và in-flight delivery/publish có thể bị redeliver hoặc UNKNOWN.
- **RabbitMQ 4.3+ sử dụng Khepri và không còn Mnesia partition strategies**; đối chiếu docs đúng phiên bản trước khi vận hành.
- **Federation exchange forward event flow**, **queue federation move work theo consumers**, **Shovel consume→republish**; cả ba không phải một shared distributed transaction.
- **Failover cross-cluster không đảm bảo RPO=0**. Cần outbox, publisher confirms/returns, consumer idempotency, backup/replay và DR drills.
- Thiết kế tốt phải đo **cluster/queue health, member placement, link lag, failover time và business correctness**, không chỉ đếm số nodes đang chạy.

## Tài liệu tham khảo

- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed): clustering so với Federation/Shovel, namespace và kỳ vọng mạng LAN/WAN.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): membership, metadata replication, Erlang cookie, node ports, peer discovery, node lifecycle.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): metadata store Raft, join_cluster của RabbitMQ 4.1+.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): thay đổi RabbitMQ 4.3+, majority và leader elections khi network partition.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): cluster queue replication, failover, consumer redelivery và confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): x-queue-type, group size, members, leader/followers và quorum semantics.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream replicas, data retention và replay.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): data locality và client discovery/load balancer caveats.
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation): cross-cluster Federation, links, policy/upstreams và WAN.
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges): exchange forwarding theo bindings.
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues): di chuyển work queue theo consumers, khác Shovel.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): consume/republish cross-cluster, ACK mode và data movement.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): address lists, automatic recovery, confirms, limitations.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): addresses, Spring AMQP, RabbitTemplate và listener configuration.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): HA design, node count, queue replication, data locality, operations.
