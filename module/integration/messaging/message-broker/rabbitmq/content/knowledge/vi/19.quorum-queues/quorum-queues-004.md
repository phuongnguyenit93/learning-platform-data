# Khai báo quorum queue và lựa chọn số bản sao trong RabbitMQ

## 1. Tình huống: vì sao queue nằm trong cluster vẫn có thể không an toàn?

Một ứng dụng Java gửi sự kiện `OrderPaid` tới RabbitMQ exchange `orders.events.x`, routing key `order.paid`; consumer Spring AMQP đọc từ queue `orders.paid.q`, cập nhật database và ACK. Nhóm vận hành triển khai **RabbitMQ cluster có năm nodes** nên kỳ vọng message tự có năm bản sao. Tuy nhiên, **cluster có năm nodes không đồng nghĩa mỗi queue có năm replicas**: loại queue, số quorum members được chọn lúc tạo và vị trí đặt các members mới quyết định khả năng chịu lỗi.

Đối với nghiệp vụ quan trọng, **quorum queue** là loại queue sử dụng thuật toán đồng thuận Raft để duy trì một **replicated log** qua nhiều members: một leader và các followers. Broker chỉ có thể tiếp tục commit các thay đổi cần quorum khi có đủ **đa số members** tham gia. Điều này khác với một classic queue chỉ có một bản lưu dữ liệu; cũng khác với việc chỉ thêm nodes vào cùng cluster rồi giả định mỗi queue đã được nhân bản.

```mermaid
flowchart LR
    P["Java publisher<br/>persistent message + confirms"] --> X{"orders.events.x<br/>direct/topic exchange"}
    X -->|"order.paid"| L[("Quorum member: LEADER<br/>node-a")]
    L <-->|"Raft replication"| F1[("FOLLOWER<br/>node-b")]
    L <-->|"Raft replication"| F2[("FOLLOWER<br/>node-c")]
    L -->|"Khi quorum xác nhận commit"| PC["Publisher confirm ACK"]
    L --> C["Spring AMQP consumer<br/>manual/business ACK"]
    C --> DB[("Business database")]
```

**Lưu ý sơ đồ:** publisher gửi tới **exchange**; RabbitMQ định tuyến message tới queue, không yêu cầu client gửi trực tiếp vào leader bằng API khác. Sơ đồ rút gọn các luồng nội bộ để giải thích replication. Publisher confirm và consumer ACK **khác nhau**: confirm báo broker đã nhận publish theo semantics queue, còn consumer ACK báo delivery đã được xử lý; cả hai không chứng minh database business commit nếu ứng dụng ACK sai thời điểm.

### Mục tiêu sau bài

Người học có thể:

1. Khai báo quorum queue bằng `x-queue-type=quorum` trong Java RabbitMQ Client, Spring AMQP hoặc Management UI.
2. Phân biệt **cluster size**, **initial quorum group size**, **actual members**, **online members**, leader và followers.
3. Tính quorum majority, số lỗi member có thể chịu và đánh giá sự cố mất node/availability zone (AZ).
4. Chọn **ba hoặc năm members** theo yêu cầu availability, storage, latency và failure domains thay vì luôn tăng số replicas.
5. Hiểu `x-quorum-initial-group-size` chỉ kiểm soát **quy mô ban đầu**; về sau phải quản lý membership bằng thao tác vận hành riêng.
6. Kết hợp publisher confirms, mandatory returns, durable/persistent messages, consumer ACK sau commit và idempotency.
7. Thử failover, quan sát quorum status, quản lý membership khi mở rộng/thay node và nhận diện rủi ro mất đa số.

Bài thuộc chương **Quorum queue** trong mô-đun tích hợp RabbitMQ, phục vụ các hệ thống nhắn tin bất đồng bộ Java/Spring AMQP có exchange, queue, binding, routing, retry, dead-letter, giới hạn tải, bảo mật và vận hành cụm.

## 2. Quorum queue là gì và không phải là gì?

### 2.1. Một queue có log được sao chép

Một quorum queue gồm nhiều **members**; mỗi member được đặt trên **một RabbitMQ node khác nhau**. Trong mô hình Raft, leader nhận/điều phối thao tác, duy trì log và sao chép tới các followers. Việc commit cần sự thống nhất của đa số thành viên phù hợp với trạng thái log.

Quorum queue được thiết kế để cung cấp **data safety và availability khi một số nodes bị lỗi**, với đánh đổi: ghi/đọc có thêm chi phí disk, network và đồng thuận. Nó thường phù hợp với các sự kiện nghiệp vụ quan trọng, nhưng không phải lựa chọn cho mọi loại queue hoặc mọi workload.

| Thuộc tính | Classic queue | Quorum queue | Stream |
|---|---|---|---|
| Mục đích điển hình | Work queue, workload linh hoạt | Work queue ưu tiên replicated data safety | Log append-only, replay/large history |
| Replication | Không mặc định Raft replication như quorum | **Raft replicated members** | Replicated stream với retention/offset riêng |
| Acknowledgement | Có consumer ACK và publisher confirms | Có, **rất quan trọng để nhận data-safety semantics** | Offset/consumer model khác queue truyền thống |
| Queue lifecycle | Có thể transient/exclusive tùy cấu hình | **Durable, non-exclusive**, không dùng làm temporary queue | Durable log/stream semantics |
| Chịu lỗi một node | Tùy queue/storage/architecture | **Có nếu còn đa số members** | Phụ thuộc stream replica config/leader |
| Chi phí | Có thể thấp hơn với một bản | Storage/network/consensus cao hơn | Tối ưu lịch sử dài/replay |
| Giao dịch DB | Không tự atomic với DB | **Không tự atomic với DB** | Không tự atomic với DB |

Classic **mirrored queues** trong RabbitMQ 3.x là một cơ chế cũ khác với quorum queue; chúng đã bị loại bỏ ở RabbitMQ 4.0. Không gọi việc thêm replicas cho quorum queue là bật lại classic mirroring.

### 2.2. Quorum không phải một chế độ “message không thể mất”

Giả sử app:

```java
channel.basicPublish(exchange, key, null, bytes);
// Không publisher confirms, không đánh giá publish outcome.
```

Nếu connection ngắt, publisher không thể khẳng định broker đã nhận/commit message. Việc queue có ba hay năm members **không bù được** sự thiếu vắng publisher confirms ở client. Tương tự, nếu consumer dùng auto-ack rồi chết trước khi ghi database, quorum queue cũng **không thể phát lại** message đã được broker coi là ACK.

Một chuỗi an toàn hơn:

```text
Publisher: durable topology + persistent message
  → publish with confirm mode + mandatory returns
  → đợi/đối chiếu broker confirm, retry UNKNOWN cùng event ID

Quorum queue:
  → leader/followers, majority commit
  → phát delivery tới consumer

Consumer:
  → transaction business + idempotent inbox
  → COMMIT
  → basic.ack đúng delivery/channel
```

**Exactly-once business effect** không xuất hiện chỉ vì thay queue type. Publisher retries và consumer redeliveries vẫn có thể tạo bản trùng. Dùng event ID, business operation key, transactional inbox/outbox và reconciliation theo domain.

### 2.3. Khi nào nên cân nhắc queue type khác?

Quorum queue không phù hợp nếu:

- Queue chỉ sống vài giây theo lifecycle connection (`exclusive`/temporary).
- Ứng dụng tạo/xóa hàng nghìn queues mỗi phút, metadata/member churn quá lớn.
- Ưu tiên cực thấp latency hơn replicated data safety, và business chấp nhận mất message.
- Cần lưu lịch sử log rất dài hoặc replay theo offset cho nhiều readers; **RabbitMQ streams** có thể phù hợp hơn.
- Chỉ chạy một RabbitMQ node: quorum queue một member **không tự mang lại high availability**, dù vẫn là quorum queue về kiểu dữ liệu.

Quyết định loại queue phải dựa trên **semantics và SLA**, không đơn thuần dựa trên chữ “quorum” hoặc “durable”.

## 3. Số bản sao, đa số và số lỗi chịu được

### 3.1. Công thức majority

Với `N` members **đã cấu hình trong cùng một quorum queue**, số thành viên tối thiểu để tạo đa số:

\[
Q = \left\lfloor\frac{N}{2}\right\rfloor+1.
\]

Số members có thể ngừng hoạt động **đồng thời** mà đa số vẫn còn:

\[
F = N-Q = \left\lfloor\frac{N-1}{2}\right\rfloor.
\]

Đây là số **member/node failures** trong điều kiện các thành viên còn lại có thể giao tiếp với nhau, leader election diễn ra và không có lỗi tài nguyên khác. Nó **không** phải số sự cố toàn cluster bất kỳ hoặc cam kết latency của một message.

| Members `N` | Majority `Q` | Mất tối đa `F` members vẫn còn quorum | Nhận xét thực tế |
|---:|---:|---:|---|
| 1 | 1 | 0 | Không có HA; vẫn là quorum queue một member |
| 2 | 2 | 0 | Tốn hai bản nhưng không chịu được một lỗi member |
| 3 | 2 | 1 | **Mặc định thực tiễn tốt cho nhiều workloads** |
| 4 | 3 | 1 | Không chịu thêm lỗi so với N=3 nhưng tốn thêm member |
| 5 | 3 | 2 | Phù hợp khi cần chịu hai lỗi độc lập |
| 6 | 4 | 2 | Không tăng fault budget so với N=5 |
| 7 | 4 | 3 | Chi phí cao; chỉ cân nhắc khi thật sự cần |

**Lý do ưu tiên số lẻ:** `N=3` và `N=4` đều chỉ chịu được **một** member failure; `N=5` và `N=6` cùng chịu được **hai**. Member chẵn bổ sung có thể tăng chi phí mà không tăng số lỗi chịu được. Điều này không có nghĩa số chẵn là không hợp lệ về mặt toán học; đơn giản là thường không hiệu quả cho khả năng chịu lỗi.

### 3.2. Ba members khác ba nodes trong cluster

```text
Cluster: node-a, node-b, node-c, node-d, node-e
Queue q-orders: 3 members = node-a, node-c, node-e
Queue q-payments: 5 members = node-a..node-e
```

Nếu `node-b` dừng, `q-orders` **không** mất member nào; `q-payments` mất một member. Nếu `node-c` và `node-e` cùng dừng, `q-orders` còn một trên ba → **mất quorum**, còn `q-payments` vẫn có ba trên năm → **còn quorum** nếu các members còn lại giao tiếp.

Vì vậy dashboard **cluster: 4/5 nodes online** không đủ đánh giá từng queue. Phải xem **actual member list, online members và leader của queue đó**.

### 3.3. Quorum bảo đảm tính an toàn trước, có thể từ chối ghi khi thiếu đa số

Khi phần lớn members không thể giao tiếp do node failures/network partition:

```mermaid
flowchart TD
    L["Quorum queue: 3 members"] --> P{"Còn >= 2 members<br/>giao tiếp để tạo majority?"}
    P -->|Có| W["Leader hợp lệ, tiếp tục ghi/confirm<br/>sau bầu chọn và catch-up"]
    P -->|Không| S["Không thể commit writes cần quorum<br/>và có thể không phục vụ queue"]
    S --> R["Khôi phục node/network hoặc<br/>runbook recovery phù hợp"]
```

Không thể sửa quorum thiếu đa số bằng cách tạo một leader tùy ý trên minority rồi tiếp tục commit như cũ; làm vậy phá mục tiêu tránh split-brain. Quorum queue thiên về **consistency/data safety hơn khả năng luôn tiếp nhận ghi** khi cluster bị partition.

### 3.4. Fault tolerance không phải bảo đảm mất cả availability zone

Giả sử `q-orders` có ba members nhưng tất cả nằm trên ba VMs trong **cùng AZ**. Một sự cố AZ làm mất cả ba members; dù `N=3`, queue **không sống sót**.

Để chịu một AZ outage với ba members, cần đảm bảo ba members thực sự được đặt trên các **failure domains độc lập** theo yêu cầu, ví dụ một member/AZ. RabbitMQ không thể tự biến ba VMs cùng nguồn điện thành ba failure domains khác nhau.

## 4. Chọn ba hay năm members theo yêu cầu thật

### 4.1. Câu hỏi trước khi chọn group size

Trước khi đặt `x-quorum-initial-group-size`, trả lời:

1. Cần chịu **bao nhiêu member failures đồng thời** trước khi mất write quorum?
2. Nodes nằm ở **bao nhiêu AZ/racks/hosts vật lý** và những sự cố nào có tính tương quan?
3. SLO về availability/latency, mức tolerated write unavailability khi bảo trì?
4. Lưu lượng publishes/s, kích thước message p95/p99, tổng queue backlog bytes và retention?
5. Cluster có bao nhiêu nodes, có đủ capacity để một member/node và leaders phân bố cân bằng?
6. Mạng liên node có RTT/bandwidth ổn định và đủ cho replicated log không?
7. Team có runbook grow/shrink membership, leader failover, disks, backups và incident response không?

### 4.2. Bảng quyết định thực tế

| Điều kiện | Lựa chọn khởi đầu thường hợp lý | Cần kiểm chứng |
|---|---|---|
| Lab một node | 1 member **chỉ để học API** | Không có HA, không dùng làm minh chứng failover |
| Cluster ba nodes / chịu một lỗi node | **3 members** | Leader/followers phân bố trên ba nodes; majority=2 |
| Cluster năm nodes / chỉ yêu cầu chịu một lỗi của queue | **3 members** có thể đủ | Placement tránh một lỗi domain làm mất 2/3 |
| Cần chịu hai members lỗi độc lập | **5 members** | Có đủ năm nodes/phân bố failure domains và capacity |
| Cluster bốn/sáu nodes | Thường chọn **3 hoặc 5 members** tùy SLA | Không mặc nhiên cần group size bằng cluster size |
| Muốn tồn tại sau cả AZ bị mất | Chọn số members **và placement** theo phân phối AZ | Một AZ outage phải để lại đa số |
| Hàng nghìn queues nhỏ, latency thấp | Kiểm tra classic/stream/workload design | Chi phí số lượng quorum replicas/leader |
| Event tiền/tồn kho quan trọng | 3/5 + confirms/ACK/idempotency | Quorum không thay DB transaction |

**Số ba không phải định mức tuyệt đối.** Một cluster ba node trong cùng một rack vẫn có shared-risk; một cluster năm node được đặt kém có thể mất quorum trước sự cố AZ. Lựa chọn replicas và topology vật lý phải đi cùng nhau.

### 4.3. Ví dụ phân bố ba AZ

Ví dụ giả định: cluster có sáu nodes, mỗi AZ hai nodes.

```mermaid
flowchart LR
    subgraph AZ1["AZ-1"]
      A1["node-a1"]
      A2["node-a2"]
    end
    subgraph AZ2["AZ-2"]
      B1["node-b1"]
      B2["node-b2"]
    end
    subgraph AZ3["AZ-3"]
      C1["node-c1"]
      C2["node-c2"]
    end
    Q["q-orders (3 members)"] -.-> A1
    Q -.-> B1
    Q -.-> C1
```

Với placement một member/AZ, mất một AZ làm queue còn **hai trên ba** và có thể bầu leader mới. Nếu ba members vô tình nằm trên `node-a1, node-a2, node-b1`, mất AZ-1 làm queue chỉ còn một trên ba → **mất quorum**, dù vẫn còn cả AZ-2 và AZ-3.

Đừng giả định placement một member/AZ chỉ vì cluster chạy trên Kubernetes hoặc có node anti-affinity cho pods. Cần kiểm tra **membership thực tế**; trong các bản RabbitMQ có tính năng **AZ-aware member placement**, cấu hình node tags/policy tương ứng và vẫn xác minh kết quả sau declare.

### 4.4. Vì sao không tăng lên bảy members cho mọi queue?

Nếu một message có kích thước payload lớn, group size tăng từ 3 lên 7 sẽ tăng dữ liệu replication, queue member processes, disk footprint, network overhead và khả năng tail latency. Thêm members **không làm consumer đọc nhanh hơn gấp hai** và có thể làm quá trình recovery/catch-up nặng hơn.

RabbitMQ docs khuyến nghị group size nhỏ/lẻ cho đa số use cases và cảnh báo chi phí ở số members rất lớn. Nếu ứng dụng cần rất nhiều read/replay hoặc backlog cực dài, xem lại **queue-per-task vs stream/log architecture**, không chỉ tăng replicas của một quorum queue.

## 5. Hai optional arguments quyết định khai báo ban đầu

### 5.1. `x-queue-type = quorum`

Để tạo một quorum queue qua AMQP 0-9-1, khai báo queue với argument:

```text
x-queue-type = quorum
```

Đây là **queue type tại thời điểm khai báo**. Không thể biến queue classic đang có dữ liệu thành quorum queue chỉ bằng `queueDeclare` lần nữa hoặc đổi policy. Nếu một queue cùng tên đã tồn tại với type/arguments không tương thích, khai báo có thể nhận `PRECONDITION_FAILED` và channel bị đóng.

**Lưu ý DQT — Default Queue Type:** một số deployments có cấu hình default queue type theo vhost, và các phiên bản RabbitMQ hiện đại có cơ chế kiểm soát property-equivalence khi thiếu/khác `x-queue-type`. Đối với tài liệu học và ứng dụng cần topology rõ ràng, **khai báo type tường minh** rồi xác minh type trên broker; không dựa vào default có thể đổi giữa các vhosts hoặc sau migration.

### 5.2. `x-quorum-initial-group-size = 3 | 5`

Argument này chỉ định **số members ban đầu** mà broker dùng khi lập nhóm quorum:

```text
x-quorum-initial-group-size = 3
```

Giá trị là số nguyên dương, không vượt quá số nodes được cấu hình trong cluster. Tối ưu thông thường dùng **3 hoặc 5**. Mỗi member đặt trên **một RabbitMQ node riêng**, không có hai replicas của cùng quorum queue trên một node.

Khi cluster chưa có đủ nodes/không đủ nodes đang online vào thời điểm khai báo, việc tạo group phải tuân theo giới hạn RabbitMQ version và trạng thái cluster. Không được giả định "tham số yêu cầu 5" đồng nghĩa **cả năm replicas đều online và đồng bộ ngay**. Tốt nhất khai báo lúc cluster đã ổn định, sau đó dùng `quorum_status` để xác minh.

### 5.3. Mặc định group size có thay đổi theo phiên bản

Điểm dễ nhầm:

| Phạm vi tài liệu | Khi không đặt `x-quorum-initial-group-size` |
|---|---|
| RabbitMQ 3.13 docs (lịch sử) | Mô tả mặc định **tối đa 5 replicas** |
| RabbitMQ 4.1/4.2 và tài liệu 4.x hiện đại | Mô tả mặc định **3 members** |
| Bất kỳ deployment thực tế | **Kiểm tra phiên bản, config và actual membership**; không suy ra từ trí nhớ |

Vì vậy, **nêu tường minh 3 hoặc 5** cho topology cần kiểm soát replication. Nếu ứng dụng để mặc định, ghi rõ trong runbook rằng kết quả phải được xác minh sau deploy.

Nguồn tham khảo: [RabbitMQ quorum queues hiện hành](https://www.rabbitmq.com/docs/quorum-queues) và [quorum queues tài liệu 3.13](https://www.rabbitmq.com/docs/3.13/quorum-queues).

### 5.4. Những thuộc tính phải phù hợp với quorum queue

Quorum queue có tính chất durable và **không hỗ trợ** exclusive/transient/auto-delete queue theo cách dùng của temporary queues. Khi khai báo kiểu truyền thống bằng Java Client:

```java
channel.queueDeclare(
    "orders.paid.qq",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 3
    )
);
```

Nếu set `exclusive=true` hoặc `autoDelete=true` rồi kỳ vọng một replicated queue theo connection lifecycle, đó là thiết kế sai loại queue. Queue server-named, RPC reply-to tạm, callback reply per-request thường cần kiến trúc khác.

### 5.5. Initial group size khác membership về sau

Sau khi queue đã tồn tại:

- `x-quorum-initial-group-size` **không** là một nút “resize” cho lần redeclare tiếp theo.
- Thêm node vào cluster **không tự** thêm replica của mọi quorum queue lên node mới.
- Thay số members dùng **membership management operations** do RabbitMQ cung cấp, cần quorum sẵn có.
- Sau member add/delete, kiểm tra leader/followers, online/catch-up và trạng thái quorum, không chỉ số configured.

**Cảnh báo:** không `queueDelete` rồi tạo lại cùng tên với group size mới trên queue có dữ liệu nghiệp vụ. Xóa queue là thao tác phá dữ liệu/handoff và có thể làm mất event chưa được xử lý.

## 6. Khai báo bằng Management UI và topology contract

### 6.1. Môi trường lab

Giả định cluster **ba nodes** cùng một vhost lab `/qq-lab`:

```text
rabbit@lab-a
rabbit@lab-b
rabbit@lab-c
```

Các tên chỉ là ví dụ. Đảm bảo đủ nodes healthy, kết nối cluster đúng và có quyền `configure`, `write`, `read` phù hợp. RabbitMQ Management UI thường ở `http://localhost:15672` khi management plugin được bật, nhưng môi trường thật có thể dùng HTTPS và endpoint khác.

### 6.2. Các bước khai báo queue

1. Vào vhost lab và mục **Queues and Streams** / **Add a new queue** (tên UI có thể khác phiên bản).
2. Chọn tên `lab.qq.orders.paid`, **Durable**.
3. Chọn **Type: Quorum** từ menu chọn queue type.
4. Nếu UI cho phép optional arguments, thêm `x-quorum-initial-group-size` dạng **integer = 3**.
5. Khai báo queue, kiểm tra type `quorum` trong trang chi tiết và topology arguments.
6. Mở trang queue xem **leader và membership/replica status**; nếu UI không hiển thị đủ, dùng `rabbitmq-queues quorum_status`.
7. Khai báo exchange `lab.qq.orders.x` dạng direct và binding `order.paid → lab.qq.orders.paid`.

**Tạo queue không tự tạo binding tới custom exchange.** Nếu publish tới `lab.qq.orders.x` mà thiếu binding, có thể nhận `basic.return` với `mandatory=true`, hoặc message không route được nếu không bật mandatory.

### 6.3. Topology tương ứng

```mermaid
flowchart LR
    P["Producer"] -->|"routing key: order.paid"| X{"lab.qq.orders.x<br/>direct"}
    X -->|"binding order.paid"| Q[("lab.qq.orders.paid<br/>type=quorum<br/>members=3")]
    Q --> C["Consumer manual ACK"]
    C --> DB[("Business database")]
```

Exchange có thể dùng `direct`, `topic`, `fanout` theo routing contract. **Quorum queue là một queue type**, không phải một exchange type mới; routing vẫn do exchange và binding quyết định.

### 6.4. Kiểm tra bằng CLI trên cluster lab

```bash
# Danh sách queue cùng các trường broker/version hỗ trợ.
rabbitmqctl list_queues -p /qq-lab name type durable messages_ready

# Trạng thái quorum riêng của queue.
rabbitmq-queues quorum_status --vhost /qq-lab lab.qq.orders.paid
```

Kết quả cần đối chiếu **actual members, leader, online/offline và Raft status**. CLI `rabbitmq-queues` là công cụ vận hành cục bộ hoặc thông qua môi trường có quyền broker, không phải lệnh Java consumer tự chạy lúc startup production.

Nếu thông tin hiển thị lệch kỳ vọng, không tự xóa queue hoặc force promote một minority member. Kiểm tra node list/cluster status, RabbitMQ version, bootstrap conditions, logs và membership operations trước khi sửa.

## 7. Java RabbitMQ Client: ví dụ khai báo và publisher confirms

### 7.1. Dependency và chuẩn bị

Ví dụ viết cho **Java 17+, RabbitMQ Java Client 5.x**. Chuẩn bị cluster ba nodes, vhost lab và biến môi trường `RABBITMQ_URI` (credentials được cấu hình ngoài mã).

Với Java Client, `ConnectionFactory.setUri` nhận URI kiểu:

```text
amqp://<user>:<password>@rabbitmq-lab.example:5672/%2Fqq-lab
```

Đây là **placeholder**, không phải credential thật. Với môi trường triển khai, ưu tiên TLS `amqps`, CA/hostname verification và secret manager; không đưa password vào Git hoặc logs.

### 7.2. Chương trình Java đầy đủ (lab một message)

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumQueueDeclareLab {
    static final String EXCHANGE = "lab.qq.orders.x";
    static final String QUEUE = "lab.qq.orders.paid";
    static final String ROUTING = "order.paid";

    static void topology(Channel admin) throws Exception {
        admin.exchangeDeclare(
            EXCHANGE, BuiltinExchangeType.DIRECT, true
        );

        admin.queueDeclare(
            QUEUE,
            true, false, false, // durable, non-exclusive, no auto-delete
            Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3
            )
        );
        admin.queueBind(QUEUE, EXCHANGE, ROUTING);
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        // Lab: tắt automatic recovery để quan sát failure windows.
        factory.setAutomaticRecoveryEnabled(false);

        try (Connection conn =
                 factory.newConnection("quorum-declare-lab");
             Channel admin = conn.createChannel();
             Channel publisher = conn.createChannel();
             Channel consumer = conn.createChannel()) {

            topology(admin);

            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            // Lab chỉ publish một message in-flight.
            publisher.addReturnListener(
                ret -> returned.set(true)
            );

            CountDownLatch done = new CountDownLatch(1);
            consumer.basicQos(5); // per-consumer QoS
            String consumerTag = consumer.basicConsume(
                QUEUE, false, // consumer manual acknowledgements
                (tag, delivery) -> {
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                    String payload = new String(
                        delivery.getBody(),
                        StandardCharsets.UTF_8
                    );
                    try {
                        // LAB: giả lập nghiệp vụ thành công.
                        // Production: DB transaction + inbox,
                        // COMMIT rồi mới basicAck.
                        System.out.println("RECEIVED " + payload);
                        consumer.basicAck(deliveryTag, false);
                        done.countDown();
                    } catch (Exception failure) {
                        // Không ACK khi business result chưa chắc chắn.
                        // Production cần supervisor/retry có giới hạn.
                        System.err.println(
                            "Consumer xử lý lỗi: " + failure
                        );
                    }
                },
                tag -> { }
            );

            String eventId = "evt-" + UUID.randomUUID();
            String body = "OrderPaid|" + eventId;
            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("text/plain")
                    .deliveryMode(2) // persistent message
                    .build();

            returned.set(false);
            publisher.basicPublish(
                EXCHANGE, ROUTING, true, props,
                body.getBytes(StandardCharsets.UTF_8)
            );
            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get()) {
                throw new IllegalStateException(
                    "Publish có confirm nhưng không route tới queue"
                );
            }
            System.out.println("CONFIRMED " + eventId);

            if (!done.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Timeout chờ consumer; kiểm tra quorum/route"
                );
            }
            consumer.basicCancel(consumerTag);
            System.out.println("SUCCESS: một delivery đã được ACK");
        }
    }
}
```

### 7.3. Tại sao mã cố ý kiểm tra cả confirms và returns?

Publisher confirm ACK báo broker đã xử lý publish theo semantics của các queues được route tới. Với quorum queue, xác nhận message được đưa ra khi **đa số replicas đã accept/confirm** message tới leader. Tuy nhiên, nếu exchange **không route tới queue nào**, broker cũng có thể confirm publish; khi `mandatory=true`, nó gửi `basic.return` trước confirm.

Do đó:

```text
confirm ACK + no basic.return => broker accepted publish và có route
confirm ACK + basic.return    => UNROUTABLE, không coi thành công nghiệp vụ
confirm NACK                  => broker không accept publish
confirm timeout / conn lost   => UNKNOWN, phải reconcile/retry cùng eventId
```

`AtomicBoolean returned` chỉ phù hợp với **một message đang chờ confirm tại một thời điểm** trong lab này. Khi có nhiều publishes async in-flight, cần track sequence numbers, publish attempt ID hoặc `CorrelationData`, return callback và confirm callback đúng correlation. Không dùng một global boolean cho hàng nghìn messages cùng channel.

### 7.4. Consumer ACK sau business commit

Trong callback demo, nghiệp vụ là `println` nên ACK ngay chỉ dùng **kiểm tra wiring**. Production phải làm:

```java
// PSEUDOCODE của service nghiệp vụ:
var result = inboxService.applyOnce(event); // COMMIT DB xong
channel.basicAck(deliveryTag, false);        // sau COMMIT
```

Nếu consumer database commit xong nhưng ACK mất do network, RabbitMQ có thể redeliver message. **Quorum queue không loại bỏ duplicate deliveries**. Dùng transactional inbox theo `eventId`, unique business operation ID và logic idempotent; không coi `redelivered` là bằng chứng DB đã xử lý hay chưa.

## 8. Spring AMQP: khai báo quorum queue và số members ban đầu

### 8.1. Cấu hình queue bằng `QueueBuilder`

Spring AMQP hỗ trợ `QueueBuilder.durable(...).quorum()`. Kết hợp `withArgument` nếu muốn đặt group size rõ ràng:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumOrderTopology {
    public static final String EXCHANGE = "lab.qq.orders.x";
    public static final String QUEUE = "lab.qq.orders.paid";
    public static final String KEY = "order.paid";

    @Bean
    public Declarables quorumDeclarables() {
        DirectExchange exchange =
            new DirectExchange(EXCHANGE, true, false);

        Queue queue = QueueBuilder.durable(QUEUE)
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .build();

        return new Declarables(
            exchange,
            queue,
            BindingBuilder.bind(queue).to(exchange).with(KEY)
        );
    }
}
```

Đoạn Java cần dependency Spring AMQP và cơ chế khai báo `RabbitAdmin`/topology provisioning theo ứng dụng. Nếu queue cùng tên đã tồn tại là classic hoặc có argument không tương thích, Spring có thể gặp declaration failure. **Không bật tự động redeclare rồi hy vọng nó đổi classic thành quorum mà không migration.**

### 8.2. Publisher confirms và returns trong Spring Boot

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
```

`acknowledge-mode: auto` ở đây là **Spring container AUTO**: container ACK sau khi listener thực thi thành công. Nó **không** giống AMQP `autoAck=true` (broker coi đã ACK ngay khi giao).

Đối với publisher:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuorumOrderPublisher {
    private final RabbitTemplate template;

    public QuorumOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(byte[] payload, String eventId)
        throws Exception {
        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        template.convertAndSend(
            QuorumOrderTopology.EXCHANGE,
            QuorumOrderTopology.KEY,
            payload,
            msg -> {
                msg.getMessageProperties().setMessageId(eventId);
                msg.getMessageProperties().setDeliveryMode(
                    org.springframework.amqp.core.MessageDeliveryMode.PERSISTENT
                );
                return msg;
            },
            correlation
        );

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason()
            );
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Không có queue route đến: mandatory return"
            );
        }
    }
}
```

Ở đoạn này, `CorrelationData` có ID của **publish attempt**; `eventId` giữ nguyên qua retries. Nếu publisher confirm timeout, không kết luận message chưa đến broker; **trạng thái UNKNOWN** cần retry/reconcile theo cùng business event ID và downstream idempotency. Không gọi `getFuture().get` lâu trên một AMQP consumer channel đang giữ nhiều Unacked messages nếu không có thiết kế bounded concurrency.

### 8.3. Listener đồng bộ với transactional service

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuorumOrderListener {
    private final OrderBusinessService business;

    public QuorumOrderListener(OrderBusinessService business) {
        this.business = business;
    }

    @RabbitListener(queues = QuorumOrderTopology.QUEUE)
    public void handle(Message msg) {
        String eventId =
            msg.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Thiếu event ID");
        }
        String body = new String(
            msg.getBody(), StandardCharsets.UTF_8
        );
        // App service @Transactional:
        // INSERT inbox + UPDATE business + COMMIT trước khi return.
        business.applyOnce(eventId, body);
        // Spring container AUTO ACK khi listener return thành công.
    }
}
```

`OrderBusinessService` là **service ứng dụng phải triển khai**, không phải class RabbitMQ/Spring có sẵn. Service cần schema validation, business operation ID/tenant ownership, transactional inbox, DB commit và xử lý retries có giới hạn. Với `AcknowledgeMode.MANUAL`, listener phải tự `basicAck` **sau commit** thay vì dựa vào AUTO.

### 8.4. `prefetch` không phải số replicas

Ba khái niệm độc lập:

```text
quorum group size = 3       → số members sao chép queue
Spring concurrency = 2     → số consumers listener đang đăng ký
prefetch = 10              → số deliveries chưa ACK mỗi consumer
```

Một queue ba members **không** có nghĩa ba consumers bắt buộc, cũng không có nghĩa có thể xử lý ba messages song song một cách tự nhiên. Các consumers có thể kết nối tới bất kỳ node thích hợp, còn broker leader điều phối queue theo semantics nội bộ.

## 9. Leader, followers và cách đặt members trên cluster

### 9.1. Cái gì được chọn lúc declare?

Khi số cluster nodes **lớn hơn** group size, RabbitMQ phải chọn một **tập node** để host members. Ở những phiên bản chưa bật AZ-aware placement, lựa chọn mặc định không đảm bảo tính topology-aware: nhiều members có thể rơi vào cùng một AZ dù cluster tổng có nhiều AZ.

Leader là một trong các members của quorum queue; ứng dụng không “đặt leader” bằng cách nối trực tiếp TCP tới node mong muốn. Vị trí initial leader có thể bị ảnh hưởng bởi **queue leader locator**:

- `client-local`: ưu tiên node client khai báo đang kết nối (mặc định trong nhiều phiên bản).
- `balanced`: cố gắng phân bố initial leaders tốt hơn trên các nodes theo logic phiên bản.

Nên cấu hình bằng broker config/policy khi có thể và kiểm tra phân bố thực. **Leader locator chỉ quyết định initial leader selection**, không bảo đảm leader không chuyển khi failover, cũng không quyết định đầy đủ mọi members placement.

### 9.2. Ví dụ policy leader locator

```bash
# Chỉ minh họa trên VHOST LAB; kiểm tra policy precedence/version.
rabbitmqctl set_policy -p /qq-lab qq-leaders '^lab[.]qq[.]' \
  '{"queue-leader-locator":"balanced"}' --apply-to queues
```

Nếu toàn bộ client topology của deployment đều kết nối tới `node-a`, chọn `client-local` có thể khiến nhiều quorum queue leaders tập trung vào node-a, gây CPU/disk/network hotspot. `balanced` có thể giúp khi tạo queues mới, nhưng **không tự di chuyển toàn bộ leaders cũ**; công cụ `rabbitmq-queues rebalance` phục vụ bài toán khác và cần có runbook vận hành.

### 9.3. Availability zone-aware placement ở phiên bản hỗ trợ

Trong tài liệu RabbitMQ **4.4 trở đi**, có cơ chế **member placement theo node tags**, giúp phân bố members theo zones. Ví dụ mỗi node có tag tương ứng với AZ:

```text
# rabbitmq.conf của các nodes AZ-1:
node_tags.az = az1

# AZ-2:
node_tags.az = az2

# AZ-3:
node_tags.az = az3
```

Để dùng tag có tên `az` làm placement dimension, tài liệu hiện hành mô tả cấu hình:

```text
quorum_queue.member_placement_tag = az
```

hoặc policy `member-placement-tag` phù hợp:

```bash
# Chỉ với RabbitMQ version có hỗ trợ feature.
rabbitmqctl set_policy -p /qq-lab qq-az '^lab[.]qq[.]' \
  '{"member-placement-tag":"az"}' --apply-to queues
```

**Phải kiểm tra version, node tags đã gắn đủ, policy priority và actual membership.** Nếu tag không có trên nodes hoặc cấu hình lỗi, broker có thể fallback về placement mặc định; không suy rằng thêm policy là bảo đảm HA xuyên AZ. Với phiên bản cũ, cần kiểm soát topology/placement thông qua quản lý members và hạ tầng phù hợp.

### 9.4. Phân bố leader và phân bố members là hai bài toán khác nhau

| Vấn đề | Tín hiệu | Công cụ/góc xử lý |
|---|---|---|
| Leader hotspot | Nhiều queues leaders trên cùng node | Queue leader locator, `rabbitmq-queues rebalance` |
| Members cùng AZ | Mất một AZ làm mất quorum | AZ-aware placement nếu hỗ trợ, add/delete members có kiểm soát |
| Quorum group nhỏ hơn SLA | 3 members chỉ chịu một lỗi, cần hai lỗi | Mở rộng group lên 5 bằng membership operations |
| Node mới trống replicas | Cluster có node mới nhưng queue members không tăng | `add_member` / `grow` |
| Replica offline/catch-up | Member lag hoặc không online | Khôi phục node/replication, theo dõi quorum status |

**Lệnh rebalance leaders không đồng nghĩa đổi nodes host replicas.** Nếu members của queue đều ở cùng failure domain, chuyển leader trong tập đó **không** sửa được lỗi placement.

## 10. Quản lý số members sau khi queue đã tồn tại

### 10.1. Các lệnh RabbitMQ CLI dành cho membership

Theo [RabbitMQ quorum queue docs](https://www.rabbitmq.com/docs/quorum-queues) và [rabbitmq-queues manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8):

```bash
# Kiểm tra queue hiện tại:
rabbitmq-queues quorum_status --vhost /qq-lab lab.qq.orders.paid

# Thêm MỘT member trên node đã thuộc cluster:
rabbitmq-queues add_member --vhost /qq-lab \
  lab.qq.orders.paid rabbit@lab-d

# Xóa MỘT member khỏi node đã được xử lý migration:
rabbitmq-queues delete_member --vhost /qq-lab \
  lab.qq.orders.paid rabbit@lab-d

# Thêm members cho nhiều queues theo phạm vi được lọc:
rabbitmq-queues grow rabbit@lab-d all \
  --vhost-pattern '^/qq-lab$' \
  --queue-pattern '^lab[.]qq[.]'

# Rebalance leaders sau khi quan sát load/topology:
rabbitmq-queues rebalance
```

Các lệnh là **ví dụ để lập runbook**, không chạy trên production nếu chưa có change plan/permissions. Tên node phải đúng dạng Erlang node name; việc add/remove member yêu cầu **quorum đang khả dụng** vì membership changes là thay đổi trạng thái Raft.

### 10.2. Cách mở rộng từ ba lên năm members có kiểm soát

Giả sử queue đang có:

```text
current group = [node-a, node-b, node-c] (3/3 online)
target group  = [node-a, node-b, node-c, node-d, node-e] (5 members)
```

Quy trình:

1. Thêm `node-d`, `node-e` vào **cluster** bằng quy trình clustering riêng, đảm bảo network/disk/alarm tốt.
2. Kiểm tra `quorum_status` queue đang có **3 members/leader ổn định**.
3. `add_member ... node-d`; đợi replica được tạo/catch-up, kiểm tra membership.
4. `add_member ... node-e`; tiếp tục đợi/kiểm tra leader, online members.
5. Sau khi có **5 members healthy**, kiểm chứng majority=3 và fault budget=2 trong các tests được cho phép.
6. Cập nhật dashboard, capacity runbook, AZ placement và kế hoạch bảo trì.

**Trong giai đoạn trung gian 4 members**, majority là 3: chỉ chịu được một lỗi như khi có 3 members. Không dừng node khác để “kiểm tra 5 members chịu hai lỗi” cho tới khi nhóm năm members đã hoàn tất và đồng bộ theo trạng thái broker.

### 10.3. Khi thay một node cũ

Nếu `node-b` sắp ngừng vĩnh viễn:

1. Kiểm tra member group hiện có và sức khỏe quorum.
2. Chuẩn bị node mới `node-d`, kiểm tra đã join cluster và phù hợp failure domain.
3. Thêm member mới khi quorum còn đủ, đợi catch-up.
4. Chỉ sau đó loại member trên node cũ, xác minh quorum status lần nữa.
5. Mới ngừng node cũ theo kế hoạch bảo trì.

Điều này an toàn hơn kiểu “tắt node cũ trước rồi hy vọng queue tự tạo replica ở node mới”. **Thêm cluster node không tự thêm queue member**; `forget_cluster_node` có thể tác động membership nhưng không nên là phương pháp migration mặc định khi còn có thể chuẩn bị thay node từ trước.

### 10.4. Khi đã mất quorum

Nếu queue ba members chỉ còn một member online:

- Không dùng `add_member`/leader rebalance như một cách mặc định “đẻ lại majority” khi chưa đủ quorum.
- Ưu tiên phục hồi nodes cũ/network để **đa số thành viên hiện hữu** có thể giao tiếp.
- Xem log Raft, disk, cluster alarms, tình trạng node object và phiên bản.
- Với tình huống mất members vĩnh viễn, dùng **quy trình disaster recovery có thẩm quyền**, có đánh giá khả năng mất dữ liệu/split-brain; không force reset tùy tiện.

Khôi phục “queue đang trả request” bằng cách bỏ safety checks có thể đánh đổi dữ liệu đã xác nhận hoặc tạo hai nhánh trạng thái bất nhất. Runbook phải đặt **data safety** lên trước tốc độ mở lại traffic trong các sự cố Raft partition.

## 11. Khi leader hoặc một follower lỗi, điều gì xảy ra?

### 11.1. Lỗi follower khi còn đa số

Ví dụ queue có ba members:

```text
node-a: LEADER   ONLINE
node-b: FOLLOWER ONLINE
node-c: FOLLOWER OFFLINE
```

Hai trên ba còn online và giao tiếp, **đa số vẫn đủ**. Queue có thể tiếp tục xử lý các writes cần quorum; replicas thiếu phải catch up khi node-c phục hồi. Điều này **không** có nghĩa broker vẫn đang có ba bản sao cập nhật mới nhất; khi một member offline, **biên an toàn còn lại đã giảm**.

Nếu node-b tiếp tục lỗi trước khi node-c trở lại, chỉ còn một trên ba → queue không còn majority. Vì vậy cảnh báo về một member offline trên queue ba members là **sự kiện cần theo dõi**, không phải “còn chạy nên bỏ qua”.

### 11.2. Lỗi leader khi còn hai followers

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant A as Node A - Leader
    participant B as Node B - Follower
    participant C as Node C - Follower
    P->>A: Publish message
    A->>B: Replicate log
    A->>C: Replicate log
    Note over A: A gặp sự cố
    B->>C: Raft election khi còn quorum
    C-->>B: Vote / election response
    Note over B,C: Một member trở thành leader hợp lệ
    P->>B: Retry/recover publish khi connection phục hồi
```

Trong leader failover, publish/consume có thể **tạm gián đoạn**; clients cần retry và connection recovery có backoff. Nếu publisher mất confirm trong lúc failover, message có thể đã được broker commit hoặc chưa. Trạng thái publisher lúc đó là **UNKNOWN**, không tự khẳng định message bị mất.

Producer nên giữ **eventId ổn định** qua attempts, consumer phải idempotent. Việc replication đủ quorum bảo vệ dữ liệu đã được confirm **trong điều kiện đa số data-bearing members không bị mất vĩnh viễn**, nhưng không biến một publish chưa confirm thành an toàn.

### 11.3. Network partition: minority không được commit thay majority

Giả sử partition:

```text
Partition A: node-a (1 member)
Partition B: node-b, node-c (2 members)
```

Partition A chỉ có 1/3 nên không thể commit các thay đổi cần quorum; phía B có thể bầu leader nếu chưa có leader hợp lệ. Một client kết nối tới node-a vẫn có TCP connection tới broker node, nhưng điều đó **không** có nghĩa queue có leader phục vụ publish/consume thành công.

Tại tầng ứng dụng:

- Đặt timeout cho publisher confirms và phân loại UNKNOWN.
- Theo dõi queue leader/majority, cluster partitions, consumer cancellations.
- Không ACK consumer trước khi transaction nghiệp vụ commit.
- Không tạo một queue mới cùng tên trên minority/cluster bị split bằng thao tác force reset.

### 11.4. Quorum không đồng nghĩa luôn zero downtime

Độ sẵn sàng phụ thuộc leader election time, client reconnect, network, queue catch-up, disk I/O, broker alarms, health của exchange routing và application readiness. **Đa số còn sống chỉ là điều kiện cần**, không phải cam kết 0 ms gián đoạn hoặc 0 lần publish timeout.

Khi thiết kế SLO:

```text
RPO của publishes đã confirm (trong quorum assumptions)
  khác
RTO để bầu leader, reconnect, phục hồi producers/consumers
```

Quorum queue ưu tiên dữ liệu đã được commit. Nếu muốn failover cực nhanh cho hệ thống thanh toán, còn phải đo thời gian khôi phục thực tế của clients, broker, DNS/load balancer và transaction retries.

## 12. Số members ảnh hưởng capacity, latency và vận hành thế nào?

### 12.1. Nhân bản dữ liệu và log làm tăng footprint

Một phép ước tính **lower bound** đơn giản:

\[
Storage_{payload}\approx BacklogBytes\times NumberOfMembers.
\]

Ví dụ queue giữ khoảng **2 GiB payload** chờ xử lý:

- Ba members có thể cần khoảng **6 GiB payload replicated**.
- Năm members có thể cần khoảng **10 GiB payload replicated**.

Đây **không** phải estimate disk thực tế: quorum queues còn log/metadata, index, replication state, segment files, compaction, WAL/journal, overhead của broker/OS và các trạng thái unacked/dead-letter. Hãy đo trên staging và dự phòng disk headroom/catch-up capacity.

### 12.2. Replication traffic tăng theo số followers

Một queue ba members có hai followers; queue năm members có bốn followers. Leader phải gửi thêm log entries qua mạng và followers phải xử lý/persist. Điều này tạo áp lực CPU, disk throughput, network bandwidth và latency, đặc biệt khi cross-AZ RTT lớn.

Các yếu tố ảnh hưởng:

- Message rate và bytes/s thực tế, không chỉ message count.
- Kích thước message p50/p95/p99.
- Batch publishing và confirms in-flight.
- Raft quorum commit latency, disk sync và queue leader location.
- Consumer ACK/NACK/redelivery rates, backlog và message TTL/dead-letter workload.
- Số lượng **quorum queues × members per queue**, không chỉ số broker nodes.

### 12.3. Chọn replicas không phải scale throughput của một queue

Nếu một queue cần xử lý 100.000 events/giây (ví dụ giả định), tăng group từ 3 lên 5 **không** tương đương có năm leader cùng tiêu thụ data; một queue vẫn có leader điều phối log state.

Để scale:

- Tách workload theo **nhiều queues/shards với routing key nhất quán** nếu business ordering cho phép.
- Phân bố queue leaders đều để không dồn CPU/disk vào một node.
- Điều chỉnh producer batch/confirm window, consumer concurrency/prefetch và database capacity.
- Với append-only/replay throughput cao, so sánh RabbitMQ streams.
- Đo end-to-end p95/p99 latency và business commit rate thay vì chỉ CPU broker.

### 12.4. Bảng đánh đổi

| Thiết kế | Độ bền trước member failures | Chi phí | Phù hợp |
|---|---|---|---|
| 1 member | Không chịu được node failure | Thấp hơn | Lab một node, không phải HA |
| 3 members | Chịu một member failure | Vừa phải | Nhiều production workloads |
| 5 members | Chịu hai members failures | Cao hơn: thêm replicas/traffic | SLA đòi two-failure tolerance |
| 7 members | Chịu ba members failures | Rất cao, phục hồi/catch-up phức tạp hơn | Chỉ khi SLA/thử nghiệm chứng minh cần |

**Không lấy nhiều replicas để bù thiếu backups hoặc kiểm toán.** Replicated corrupted/invalid data và thao tác xóa nhầm vẫn có thể lan tới mọi members. Quorum replication **không thay** backup, outbox, monitoring, database transaction hoặc access control.

### 12.5. Failure domains và chi phí cross-AZ

Chọn một member/AZ cho ba AZ giúp tồn tại khi mất một AZ, nhưng tăng network path cross-zone so với ba members trong một AZ. Một thiết kế phải đánh giá:

```text
Availability goal
  ↔ latency budget
  ↔ network cost/bandwidth
  ↔ member placement and majority survival
```

Một cluster trải trên **hai AZ** không tự đảm bảo survive trọn một AZ nếu AZ đó chứa đa số members. Ví dụ ba members chia 2+1: mất AZ có hai members → còn một trên ba, queue mất quorum. Với yêu cầu cả hai AZ outage scenarios đều tiếp tục ghi, phải thay đổi **số failure domains/quorum architecture**, không chỉ tăng group size trong hai AZ.

## 13. Quorum queue và các policy liên quan khác

### 13.1. Delivery limit bảo vệ poison messages, không chọn số replicas

Trong RabbitMQ **4.0+**, tài liệu mô tả **quorum delivery limit mặc định là 20**; thời 3.x có thể không có giới hạn mặc định tương ứng. Cơ chế đếm delivery attempts khác nhau tùy bản RabbitMQ/protocol và hành vi `basic.nack`, `basic.reject`, connection loss, vì vậy cần đối chiếu version.

Ví dụ policy:

```bash
# Chỉ dùng trên QUEUE LAB, kiểm tra target queue type/version.
rabbitmqctl set_policy -p /qq-lab qq-delivery '^lab[.]qq[.]' \
  '{"delivery-limit":10}' --apply-to quorum_queues
```

Giới hạn này **không** thay cho `maxAttempts` nghiệp vụ nếu một handler gọi DB/API nhiều lần trong **một delivery**, nếu events đi qua DLX/republish hoặc operator redrive. Với payment, vẫn cần operation ledger và đối soát provider.

### 13.2. DLX trên quorum queue và at-least-once dead-lettering

Quorum queue có thể dead-letter messages vì reject, expiry, delivery-limit hoặc queue length policies theo cấu hình. Để không âm thầm loại poison messages, cần một **terminal DLQ** có binding và retention phù hợp.

```mermaid
flowchart LR
    Q[("Quorum work queue")] -->|"reject / delivery-limit"| DX{"Dead-letter exchange"}
    DX --> D[("Terminal DLQ")]
    D --> R["Manual review / bounded replay"]
```

**Mặc định dead-letter republish có thể không bảo đảm at-least-once** khi target không nhận. RabbitMQ hỗ trợ **at-least-once dead-lettering trên quorum source** khi có điều kiện cần thiết, thường bao gồm:

- Source queue type `quorum`.
- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish` (thay vì drop-head).
- Có `dead-letter-exchange` và routing hợp lệ.
- RabbitMQ version/feature flags/target topology hỗ trợ.

```bash
# PHƯƠNG ÁN LAB, KHÔNG tự áp lên cluster production.
rabbitmqctl set_policy -p /qq-lab qq-reliable-dlx \
  '^lab[.]qq[.]orders[.]paid$' \
  '{"dead-letter-exchange":"lab.qq.dead.x", "dead-letter-strategy":"at-least-once", "overflow":"reject-publish"}' \
  --apply-to quorum_queues
```

Nếu DLX target thiếu/không đủ quorum, source có thể giữ **pending dead letters**, làm tăng queue resource usage. Có thể có **duplicates** trong internal republish. Như vậy **at-least-once DLX không đồng nghĩa exactly-once**. Phải kiểm tra target, metrics, limits và runbook khi sửa policy.

### 13.3. Queue length limits và storage alarms

Queue length / bytes limits có thể kích hoạt overflow hoặc reject new publishes. Khi publisher gửi sự kiện quan trọng, cần phân biệt:

```text
Broker đang có quorum nhưng disk alarm
  → Publisher có thể bị block/chậm

Queue đầy và overflow=reject-publish
  → Broker từ chối publish mới theo semantics

DLX target unavailable
  → Dead-letter pipeline bị ảnh hưởng
```

**Số members khỏe không làm hết disk.** Một cluster replicated queue có thể trở nên unavailable/blocked vì cả nodes cùng gần cạn disk. Khi tính group size, phải có headroom cho backlog, replica catch-up và pending dead letters.

### 13.4. Global QoS không được dùng với quorum queue

Quorum queues **không hỗ trợ global channel-wide QoS prefetch** qua `basicQos(prefetch, true)`. Dùng **per-consumer prefetch**, ví dụ:

```java
channel.basicQos(20);       // per-consumer, không global
// channel.basicQos(20, true); // KHÔNG dùng cho quorum queue
```

Một số clients/framework có `globalQos`/consumer prefetch settings; phải kiểm tra rằng chúng không bật global QoS khi consume quorum. Queue replication count và QoS prefetch là hai vấn đề độc lập.

### 13.5. Single active consumer khi cần thứ tự

Nếu business cần **một active consumer tại một thời điểm** cho queue:

```java
channel.queueDeclare(
    "lab.qq.serial.work", true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 3,
        "x-single-active-consumer", true
    )
);
```

`x-single-active-consumer` giúp một consumer active và những consumers khác standby, nhưng không tự giải quyết mọi thứ tự nghiệp vụ khi:

- Consumer requeue/retry qua queue khác.
- Publisher gửi nhiều event một aggregate không theo version.
- Consumer thực hiện asynchronous tasks và commit out-of-order.
- Có publisher duplicate/redelivery sau connection failures.

Vì vậy dùng **aggregateVersion/business guard** nếu ordering quan trọng. Không nhầm “single leader của quorum queue” với “single active business consumer”.

### 13.6. Chỉ một số optional arguments có thể thay bằng policy

Một số policy keys như TTL, delivery-limit, dead-letter exchange, queue length, overflow có thể được quản lý qua RabbitMQ policies tùy queue type/version. Nhưng **queue type** và **initial group size** là quyết định khai báo, không phải key để user policy tự chuyển từ classic sang quorum hoặc tự resize membership.

Nếu cần đổi số members trên queue đang có dữ liệu, dùng `add_member`/`delete_member` và kiểm tra trạng thái cluster; nếu cần đổi queue type, lập kế hoạch **migrate topology/messages**, không redeclare in place.

## 14. Chuyển từ classic sang quorum queue có dữ liệu

### 14.1. Vì sao không khai báo lại cùng tên?

Một queue đã tồn tại kiểu `classic` là một tài nguyên có dữ liệu, consumers và binding. Chạy:

```java
// SAI nếu tên đã thuộc một classic queue đang tồn tại:
channel.queueDeclare(
    "orders.paid.q", true, false, false,
    Map.of("x-queue-type", "quorum")
);
```

không phải lệnh migrate; broker có thể trả `PRECONDITION_FAILED`. Thay queue type yêu cầu **queue mới** và một **kế hoạch chuyển traffic/message**. Không xóa queue cũ để redeclare ngay trừ khi đã xác nhận không còn nghĩa vụ dữ liệu và có quyền làm vậy.

### 14.2. Migration workflow mức cao

```mermaid
flowchart TD
    A[("Old classic queue")] --> C["Đánh giá backlog / consumers / bindings"]
    C --> N[("New quorum queue<br/>name mới, group size rõ")]
    N --> V["Verify members, quorum, DLX, confirms"]
    V --> P["Chuyển publisher/routing có kiểm soát"]
    P --> D["Drain/migrate old messages<br/>bounded confirmations + ACK"]
    D --> S["Switch consumers sang queue mới"]
    S --> M["Reconcile duplicate/gap/business state"]
    M --> END["Chỉ decommission old queue sau sign-off"]
```

Đây là trình tự khái niệm; thứ tự cụ thể của switch producer/consumer và drain phụ thuộc mục tiêu **ordering, downtime, dual-delivery và downtime budget**. Nếu có strict FIFO/business order, cần pause sources hoặc cutover theo aggregate/version để tránh old/new queues xử lý song song out-of-order.

### 14.3. Di chuyển message phải có handoff an toàn

Một worker chuyển dữ liệu từ classic sang quorum không nên:

```text
ACK old delivery
  → publish new quorum queue
```

Nếu crash sau ACK cũ nhưng trước publish mới, message mất. Pattern tốt hơn:

```text
Read old delivery (manual ACK)
  → publish message sang new exchange/queue
  → publisher confirms + mandatory return check
  → ACK old delivery
```

Pattern này có **crash window tạo duplicate** khi publish mới thành công nhưng ACK old thất lạc. Vì vậy phải giữ `eventId`/business operation ID và downstream idempotency. Trong workload lớn, dùng Shovel/Stream migration tool hoặc application-defined cutover có bounded rates/monitoring theo khả năng deployment; không tự giả RabbitMQ có atomic move xuyên hai queue types.

### 14.4. Các điều cần đối soát trước khi xóa queue cũ

- Total events/operation IDs sent, confirmed, consumed, redelivered, parked.
- Old Ready/Unacked/DLQ depth và tuổi message.
- New quorum group membership, majority/leader health, publish confirm latency.
- Consumer business commits/inbox duplicates và ordering gap.
- Các bindings, policies, TTL/delivery-limit, queue length, DLX và permissions đã được áp dụng đúng.
- Rollback plan: nếu phải quay lại old queue, publisher routing/consumer subscriptions có thể trở về mà không mất/nhân đôi operations?

Một màn hình `Ready=0` của classic queue **không chứng minh** mọi business effect đã hoàn thành. Có thể còn Unacked, DLQ, downstream processing hoặc event bị mất do chuyển giao sai.

## 15. Thiết kế production: bảo mật, quyền vận hành và thay đổi membership

### 15.1. Phân tách role của app và operator

Consumer thường chỉ cần **read** queue và quyền acknowledge trên channel. Publisher thường chỉ cần **write** tới exchange. Topology provisioning cần **configure** exchange/queue/bindings. Quản trị cluster/quorum membership là quyền vận hành **mạnh hơn** quyền gửi message bình thường.

| Thành phần | Quyền/nghiệp vụ cần | Không nên làm |
|---|---|---|
| Java publisher | Publish đúng exchange/vhost, confirms, mandatory returns | Tạo/xóa quorum members theo mỗi publish |
| Spring consumer | Consume queue, validate tenant, ACK sau DB commit | Tự `queueDelete` khi gặp lỗi application |
| Deployment topology job | Declare exchange/queue/binding có version control | Auto-redeclare classic thành quorum khi đã có dữ liệu |
| SRE/cluster operator | Quorum status, maintenance, member add/remove, alarms | Force reset minority hoặc shrink khi chưa xác minh majority |
| DLQ reviewer | Review, controlled replay với audit | Replay hàng loạt không giữ event ID/idempotency |

Tài khoản ứng dụng nên dùng credentials riêng theo môi trường/vhost, TLS, secret rotation và permissions tối thiểu. Không cấp quyền quản trị membership cho mọi application pod chỉ vì nó cần declare queue một lần.

### 15.2. Thay đổi membership là một change có rủi ro

Trước mỗi thao tác `add_member`, `delete_member`, `grow` hoặc `shrink`:

1. Kiểm tra queue `quorum_status`, actual members, leader, online/catch-up status.
2. Kiểm tra node alarms, disk free, CPU, network/inter-node connectivity và AZ/rack placement.
3. Tính majority **trước, trong và sau thay đổi**. Không ngắt nhiều nodes cùng lúc.
4. Xác nhận muốn tăng failure tolerance hay chỉ di chuyển placement sang node khác.
5. Kiểm tra backup/outbox/idempotency và business recovery plan.
6. Thao tác từng bước, theo dõi metrics/leader election/publisher confirm latency.
7. Verify số members và failure domains sau cùng, ghi audit change ID và rollback plan.

Không lập kế hoạch “drain node A/B cùng lúc” khi cả hai đang là **2 trong 3** members của những queue quan trọng. Có thể cluster nodes khác vẫn chạy tốt nhưng queues liên quan mất quorum.

### 15.3. Trước khi restart một node, xác minh nó có quorum-critical không

RabbitMQ có công cụ health check:

```bash
# Chạy trong môi trường broker được quản trị, trước maintenance.
rabbitmq-queues check_if_node_is_quorum_critical
```

Lệnh báo trạng thái theo vai trò node được kiểm tra. Nếu node hiện là thành viên sống cuối cần thiết để nhiều queues giữ đa số, dừng node có thể khiến queues mất quorum. Kiểm tra thêm membership theo queue và các nodes đang offline; không coi một exit code duy nhất là thay thế hoàn toàn maintenance plan.

### 15.4. PII, tenants và message identity

Quorum replication có thể tạo **nhiều bản sao dữ liệu nhạy cảm** trên các nodes/mount disks. Dùng encryption at rest theo nền tảng, TLS client/broker và inter-node transport phù hợp, quyền OS/filesystem hạn chế, backup encryption và retention rõ ràng.

RabbitMQ routing có thể đưa message tới đúng queue nhưng **không tự xác thực tenant business**. Consumer phải kiểm tra tenant identity/authorization và dùng business operation ID để tránh side effect trùng khi publisher retries. Cấm log credential, JWT, dữ liệu thẻ thanh toán hoặc message body đầy đủ chỉ vì muốn debug failover.

## 16. Thực hành có kiểm soát: tự xác minh ba và năm members

### 16.1. Quy tắc lab

Chỉ thực hiện trên **RabbitMQ cluster lab riêng** được phép dừng nodes. Không thực hiện failure injection trên production hoặc broker dùng chung. Chuẩn bị:

- Ba nodes `rabbit@lab-a`, `rabbit@lab-b`, `rabbit@lab-c` healthy; dùng thêm `rabbit@lab-d/e` cho các bài thử năm members.
- Vhost riêng `/qq-lab` và user có quyền thích hợp.
- Management UI, CLI `rabbitmq-queues`/diagnostics và Java/Spring AMQP client.
- Một event publisher sử dụng confirms, returns; một consumer manual ACK sau thao tác lab.
- Một cách kiểm chứng message ID và business state, không chỉ nhìn `Ready`.

Trước khi dừng/bắt đầu nodes, xác nhận cluster đã hoàn toàn đồng bộ và **sao lưu cấu hình/data test cần thiết**. Không dùng force reset/forget node tùy tiện để “mô phỏng” outage.

### 16.2. Test A — Khai báo quorum queue ba members

1. Đảm bảo cluster có ba nodes healthy.
2. Dùng Java `QuorumQueueDeclareLab` hoặc Management UI tạo `lab.qq.orders.paid` với `x-queue-type=quorum`, `x-quorum-initial-group-size=3`.
3. Chạy:

```bash
rabbitmq-queues quorum_status --vhost /qq-lab lab.qq.orders.paid
```

4. Kiểm tra queue type, một leader, hai followers và members trên ba nodes khác nhau.
5. Publish một message persistent với publisher confirms, consume manual ACK.

**Dự kiến:** queue có ba members, majority=2. Nếu group size thực tế không đạt ba hoặc member offline, **không kết luận test HA thành công** chỉ vì một message vẫn được consume.

### 16.3. Test B — Khai báo một quorum queue chỉ một member để so sánh

Trên cluster lab, tạo **queue mới hoàn toàn** `lab.qq.single`:

```java
channel.queueDeclare(
    "lab.qq.single", true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 1
    )
);
```

Sau khi xác minh một member, dừng **đúng node host member đó** trên lab. Queue không còn member online để tạo quorum; không có HA chỉ vì type là `quorum`. Khôi phục node rồi xem quorum status.

**Dự kiến:** `N=1` chịu được `F=0`. Đây là phản ví dụ cho nhận định “chỉ cần chuyển sang quorum queue là luôn chống được node failure”.

### 16.4. Test C — Mất một follower của queue ba members

1. Kiểm tra leader và followers từ `quorum_status`.
2. Trên lab, dừng **một follower**.
3. Đảm bảo hai members còn lại healthy/network connected.
4. Publish một số messages mới với confirms, consume/ACK.
5. Quan sát actual online members, confirm latency và queue health.
6. Khôi phục follower và quan sát nó catch up trước khi test tiếp.

**Dự kiến:** majority=2 vẫn còn, queue có thể tiếp tục hoạt động. Tuy nhiên khi follower offline, khả năng chịu **thêm một lỗi nữa đã cạn**. Thời gian catch-up phụ thuộc backlog/log và I/O.

### 16.5. Test D — Mất leader nhưng vẫn còn hai followers

1. Trước khi test, publisher có thể giữ nhiều publishes với event IDs và confirms (giới hạn in-flight).
2. Dừng **leader hiện tại** của queue ba members trên lab.
3. Quan sát quá trình bầu leader mới trong nhóm hai members còn lại.
4. Xem connection recovery, publisher confirm timeouts/UNKNOWN, consumer cancellation/re-registration.
5. Retry các publishes UNKNOWN với **cùng event IDs** và xác minh consumer idempotency.

**Dự kiến:** có thể có khoảng gián đoạn failover; sau khi leader mới hợp lệ và queue khỏe, publish/consume phục hồi. Đừng hứa tất cả publishes “đang gửi” đều được commit hay bị rollback; chỉ phân loại theo confirm thực sự.

### 16.6. Test E — Mất đa số trong queue ba members

Chỉ khi được phép trên cluster lab:

1. Dừng hai nodes **đang chứa hai members** của queue.
2. Giữ một member còn online.
3. Thử publish với confirm timeout ngắn và có backoff; quan sát failure/UNKNOWN.
4. Không dùng force reset hoặc tạo leader minority.
5. Khôi phục đủ members, đợi quorum/leader healthy rồi cho ứng dụng recover.

**Dự kiến:** một trên ba **không có majority**, vì vậy queue không thể tiếp tục commit writes cần quorum. Đừng coi việc TCP connection tới node còn sống là bằng chứng queue vẫn available.

### 16.7. Test F — Năm members chịu hai lỗi độc lập

1. Mở rộng cluster lab lên ít nhất năm nodes.
2. Tạo **queue mới** `lab.qq.five` với `x-quorum-initial-group-size=5`, hoặc thử grow queue ba members theo runbook.
3. Verify năm members trên năm nodes.
4. Trên lab, lần lượt dừng một rồi hai members, mỗi lần xác nhận remaining healthy members.
5. Kiểm tra publisher confirms, leader và consumer recovery.
6. Phục hồi đầy đủ trước khi thực hiện test khác.

**Dự kiến:** 3/5 members còn đủ đa số, nên queue vẫn có thể tiếp tục sau failover. Nếu chỉ còn 2/5 thì mất quorum. **Không thử cố tình dừng ba production nodes** để chứng minh phép tính.

### 16.8. Test G — Cluster năm nodes nhưng queue chỉ ba members

1. Tạo cluster năm nodes healthy.
2. Tạo một **queue mới** có `x-quorum-initial-group-size=3`.
3. Quan sát `quorum_status`: queue có **ba** members, **hai** nodes cluster còn lại không tự có replica của queue này.
4. Dừng một node **không host member**, so sánh với dừng một **member node**.

**Dự kiến:** dừng node không host member không làm mất quorum member của queue. **Cluster node count ≠ queue member count**. Tập node host queue có thể khác giữa các queues.

### 16.9. Test H — Thêm node mới, membership không tự tăng

1. Tạo queue ba members trên cluster ba nodes.
2. Join `node-d` vào cluster.
3. Xem `quorum_status` **trước** `add_member`.
4. Thực hiện trên lab:

```bash
rabbitmq-queues add_member --vhost /qq-lab \
  lab.qq.orders.paid rabbit@lab-d
```

5. Xem queue trở thành bốn members, quorum mới=3; tiếp tục cân nhắc thêm node-e để đạt năm members.
6. Không kết luận bốn members đã chịu được hai lỗi; bốn cũng chỉ chịu được **một**.

**Dự kiến:** thêm node cluster không tự nhân bản queue; membership thay đổi phải được quản lý.

### 16.10. Test I — Quorum member placement không đúng AZ

Mô phỏng cluster có nodes trải ba AZ, nhưng để một queue ba members nằm **hai trong cùng AZ, một ở AZ khác**. Tính toán trên giấy:

```text
AZ-1 = 2 members
AZ-2 = 1 member
AZ-3 = 0 members
```

Mất AZ-1 làm queue chỉ còn một trên ba → mất quorum. Nếu RabbitMQ version hỗ trợ AZ-aware placement, cấu hình node tags và `member-placement-tag`, tạo **queue lab mới** rồi xác minh một member/AZ.

**Dự kiến:** group size giống nhau nhưng khả năng chịu mất AZ **khác nhau** do placement. Không kết luận anti-affinity của pods đã tự đảm bảo member distribution.

### 16.11. Test J — Đổi `x-queue-type` hoặc initial size bằng redeclare

1. Tạo `lab.qq.declare.test` là quorum queue size=3.
2. Trên connection/channel **lab riêng**, thử khai báo lại cùng tên là classic hoặc với arguments không tương thích.
3. Quan sát `PRECONDITION_FAILED` khi broker áp property equivalence.
4. Mở **channel mới**, xem queue cũ vẫn tồn tại với type/membership cũ.

**Dự kiến:** redeclare không thực hiện migration/resize. Trong một số phiên bản có DQT/property-equivalence relaxations, hành vi check khi thiếu type có thể khác, nhưng **type thực tế vẫn không được chuyển in-place**. Dùng Management UI/CLI để xác minh.

### 16.12. Bảng ghi kết quả

| Test | Điểm cần kiểm chứng | Kết quả mong đợi |
|---|---|---|
| A | Declare 3 members, route/confirm/ACK | Majority=2, type=quorum |
| B | Declare 1 member, mất node host | Không có HA |
| C | Mất follower của 3 | Còn 2/3, tiếp tục nếu khỏe |
| D | Mất leader của 3 | Bầu leader, có recovery gap/UNKNOWN |
| E | Mất hai members của 3 | Còn 1/3 → mất quorum |
| F | 5 members mất hai | Còn 3/5 → còn quorum |
| G | Cluster 5, queue 3 | Hai nodes không có queue replica |
| H | Join node rồi add_member | Membership không tự tăng |
| I | Members tập trung cùng AZ | Có thể mất quorum khi AZ outage |
| J | Redeclare khác type/size | Không phải đường migration |

**Nguyên tắc quan sát:** dùng `quorum_status` cộng với publisher confirm outcomes, queue metrics và business idempotency results. Một biểu đồ `messages_ready=0` có thể là consumer xử lý thành công, queue bị unavailable, message bị dead-letter hoặc chưa từng route được; không dùng mỗi queue depth làm bằng chứng HA.

## 17. Quan sát và runbook cho quorum queue trên cluster

### 17.1. Giám sát cluster và queue cùng lúc

| Lớp | Chỉ số/trạng thái cần theo dõi | Lý do |
|---|---|---|
| Cluster | Nodes online, network partitions, alarms | Queue có thể không có majority dù vẫn có nodes khác |
| Queue membership | Actual members, online members, leader, Raft status | Xác định majority và lỗi node host member |
| Replication | Follower catch-up/lag, leader transitions | Phát hiện độ trễ phục hồi sau node loss |
| Storage | Disk free, I/O, queue bytes, log state | Replication và backlog có chi phí lớn |
| Flow control | `connection.blocked`, publisher confirm latency | Broker resource pressure làm publish chậm/UNKNOWN |
| Consumers | Ready, Unacked, delivery/ACK/NACK/redelivery | Phân biệt queue có message với business processing |
| Failures | Delivery-limit exceeded, dead-letter count, terminal DLQ age | Poison messages và data loss risks |
| Application | Business commit latency, inbox duplicates, outbox pending | Chứng minh end-to-end correctness |
| Topology | Queue type, group size, placement per AZ, bindings | Đảm bảo deployed topology giống runbook |

Các metrics cụ thể của Prometheus/exporter có tên khác nhau theo RabbitMQ version/plugin. Đừng giả định một metric tên `quorum_member_online` tự có trên mọi deployment; dùng Management API/CLI và dashboards phù hợp. Phân biệt **configured members** với **online/caught-up members**.

### 17.2. Một bảng xác định nguy cơ đơn giản

| Queue | Configured | Online | Majority | Có thể tiếp tục quorum writes? |
|---|---:|---:|---:|---|
| `q-pay` | 3 | 3 | 2 | Có |
| `q-pay` | 3 | 2 | 2 | Có nếu hai members giao tiếp/leader hợp lệ |
| `q-pay` | 3 | 1 | 2 | Không |
| `q-audit` | 5 | 4 | 3 | Có nếu đủ liên lạc |
| `q-audit` | 5 | 3 | 3 | Có nếu đủ liên lạc |
| `q-audit` | 5 | 2 | 3 | Không |

Các hàng “Có” là **điều kiện quorum lý thuyết**, không bảo đảm broker không có disk alarms, consumer timeout hoặc config/routing lỗi. Nếu members online nhưng nằm trong partition không giao tiếp được, `online=N` hiển thị kiểu thô cũng chưa đủ đánh giá khả năng commit.

### 17.3. Runbook khi một member offline

1. Xác định queue name/vhost và node hosts từ `quorum_status`.
2. Tính **remaining online / configured** và majority, nhận diện queue nào đang `F=0` remaining budget.
3. Kiểm tra node logs, DNS, inter-node Erlang distribution connectivity, TLS/cert nếu dùng, disk/memory alarms.
4. Nếu còn majority: giảm risky maintenance, tránh dừng node khác; khôi phục member offline.
5. Quan sát follower catch-up, leader health và publisher confirm latency sau node trở lại.
6. Verify publisher confirmed events và business processing metrics, không chỉ queue leader hiện online.
7. Nếu node hỏng vĩnh viễn, lên kế hoạch **replace member** theo phần 10, khi quorum còn khả dụng.

Không delete member offline tùy tiện nếu hành động đó làm giảm safety hoặc bỏ mất bản log dữ liệu cần để khôi phục. Kiểm tra phiên bản/tool và business recovery obligations trước.

### 17.4. Runbook khi không còn majority

1. **Dừng thao tác phá hoại:** không purge/delete/reset queue, không force minority leader.
2. Kiểm tra những nodes đang missing, có thể khởi động lại hoặc sửa network không.
3. Ưu tiên phục hồi majority cũ để consensus hoạt động trở lại.
4. Giữ publisher outbox `PENDING/UNKNOWN`; không ACK mù hoặc xóa events vì timeout.
5. Pause/limit application retries để tránh publish storm khi quorum trở lại.
6. Nếu mất data-bearing nodes vĩnh viễn, thực hiện disaster recovery có phê duyệt, đánh giá data loss và invariant, dựa trên tài liệu RabbitMQ version.
7. Sau phục hồi, reconcile publisher confirms, consumer commits, duplicates và DLQ, không chỉ xem queue length.

Nếu cluster bầu leader lại mà app producer vẫn gửi tới endpoint cũ không phục hồi, kết quả vận hành có thể vẫn lỗi; kiểm tra client load balancing, heartbeat, reconnection và channel restoration. Queue healthy và app healthy là **hai phép đo khác nhau**.

### 17.5. Runbook trước khi dừng node để bảo trì

```text
PRE-CHECK:
  - node cần restart host quorum members nào?
  - có queue nào hiện đang minimum online majority?
  - các members còn lại có thể giao tiếp và khỏe?
  - disk/log replication catch-up có đủ headroom?
  - publisher/consumer có retry/backoff/idempotency?

MAINTENANCE:
  - chỉ thao tác trên một node theo plan
  - quan sát leader changes, confirms, queue status
  - dừng rollout nếu bất kỳ queue nào gần mất majority

POST-CHECK:
  - node/member online, catch-up hoàn tất
  - queue leader và binding hoạt động
  - producer confirms và consumer business commits phục hồi
  - không có DLQ/duplicate spike ngoài dự kiến
```

Với quorum queue ba members, nếu một member đã offline từ trước, việc restart thêm **một member khác** sẽ làm queue chỉ còn một trên ba. Maintenance controller không nên quyết định dựa vào `clusterNodesHealthy >= 2` chung chung mà không biết membership của các queues được đặt trên những nodes đó.

### 17.6. Runbook khi muốn chuyển 3 → 5 members vì SLA mới

1. Chứng minh SLA mới cần chịu **hai lỗi độc lập**, không chỉ vì “thấy năm sẽ tốt hơn”.
2. Xác minh cluster có **năm nodes** phù hợp topology vật lý, disks/bandwidth.
3. Ước lượng thêm storage/traffic/lag, xác định các queues cần tăng.
4. Dùng `add_member` một node/lần hoặc `grow` có pattern cực hẹp.
5. Sau mỗi bước, kiểm tra quorum status và app latency.
6. Đảm bảo group đã đạt năm healthy members và placement phù hợp trước khi cập nhật kỳ vọng vận hành.
7. Không thay `x-quorum-initial-group-size` trong source rồi nghĩ nó tự mở rộng queue đã có.

### 17.7. Log sự kiện nhưng không làm lộ dữ liệu

Log cần có queue/vhost, node, membership change ID, leader switch timestamp, publisher attempt ID, event ID đã được masking phù hợp, confirm outcome và business operation reference. **Không log full message payload** có dữ liệu cá nhân/thanh toán vào các dashboard công khai chỉ để đo quorum.

Nên tránh high-cardinality metric labels chứa từng eventId/userId; dùng structured logs/traces được phân quyền và các metrics tổng hợp có labels thấp như service, queue group, node/AZ, failure category.

## 18. Những hiểu nhầm thường gặp

| Nhận định sai | Phân biệt đúng |
|---|---|
| “Cluster có năm nodes nên mọi queue đều có năm replicas.” | Quorum group size là **theo từng queue**; có thể chỉ ba members |
| “`durable=true` nghĩa queue tự sao chép ra các nodes.” | Durable không đồng nghĩa Raft replication; phải chọn `x-queue-type=quorum` |
| “Queue quorum có một member đã là high availability.” | N=1 chịu được 0 member failures |
| “Hai replicas chịu được một node lỗi.” | N=2 cần majority=2; mất một là mất quorum |
| “Bốn replicas chịu được hai lỗi.” | N=4 cần majority=3; chỉ chịu một lỗi |
| “Bảy replicas luôn tốt hơn ba về mọi mặt.” | Fault budget tăng nhưng replication/storage/latency/catch-up cost cũng tăng |
| “Replica = broker node = AZ.” | Nhiều nodes có thể nằm cùng AZ/rack; cần placement theo failure domains |
| “Cluster có ba nodes healthy nên queue không thể mất quorum.” | Queue members cụ thể có thể offline hoặc nằm partition khác |
| “Gắn thêm cluster node là queue tự có replica mới.” | Membership phải add/grow hoặc reconciliation feature được cấu hình |
| “Đổi `x-quorum-initial-group-size` trong Java rồi deploy là resize queue.” | Argument dành cho **initial declare**, không tự thay members cũ |
| “Đổi `x-queue-type` từ classic sang quorum bằng policy.” | Queue type cố định khi tạo; cần queue mới và migration |
| “Rebalance leader làm members tự chuyển AZ.” | Leader placement và member placement là hai vấn đề khác nhau |
| “Publisher `basicPublish` trả về là message đã an toàn.” | Cần publisher confirms và kiểm tra returns/routing |
| “Confirm ACK nghĩa consumer đã commit database.” | Confirm thuộc broker publish; consumer/business ACK độc lập |
| “Quorum queue không bao giờ redeliver message.” | ACK lost/consumer crash vẫn có thể tạo redelivery |
| “Mất một follower của N=3 không cần cảnh báo.” | Vẫn chạy nhưng không còn spare failure budget |
| “Mất quorum có thể cứ force leader ở node còn sống.” | Phá tính nhất quán; cần restore quorum/disaster recovery plan |
| “Quorum queue hỗ trợ exclusive/transient RPC temp queue như classic.” | Quorum là durable, non-exclusive, không dành cho temporary queues |
| “`basicQos(prefetch,true)` luôn dùng được.” | Global QoS không được quorum queues hỗ trợ |
| “Quorum có replication nên không cần DLQ.” | Poison messages, retry budgets và dead-letter safety vẫn cần |
| “Số replicas càng cao, tốc độ consumer tăng tương ứng.” | Một queue vẫn có leader/consensus; throughput không scale tuyến tính theo members |
| “Queue có quorum nghĩa AZ outage nào cũng sống sót.” | Phải kiểm chứng **members per AZ** và majority còn lại |

### 18.1. Ba câu hỏi tự kiểm nhanh trước khi production

1. Nếu node A và B cùng dừng, **những quorum queues cụ thể nào** sẽ mất đa số? Trả lời từ member lists, không chỉ cluster node count.
2. Khi publisher bị timeout trong leader failover, ứng dụng giữ `eventId` như thế nào và consumer chặn duplicate ở đâu?
3. Nếu một queue classic đang có 10 triệu messages, bạn sẽ chọn đường migration nào, kiểm soát ACK/confirm/ordering ra sao trước khi xóa queue cũ?

Nếu chưa trả lời bằng topology, code và runbook cụ thể, việc đổi group size lên năm chưa chứng minh hệ thống đã an toàn.

## 19. Tự đánh giá: tình huống, đáp án và bài tập kiến trúc

### 19.1. Câu hỏi có đáp án

**Câu 1.** Một quorum queue có `N=3` members. Bao nhiêu members phải online/communicate để commit?

**Đáp án:** **Hai**. Majority `floor(3/2)+1 = 2`. Mất một member queue vẫn có thể hoạt động, nếu leader/followers còn lại có thể bầu/chọn leader và không bị lỗi tài nguyên.

**Câu 2.** Một queue có `N=5` members. Mất hai members thì có thể tiếp tục ghi không? Mất ba thì sao?

**Đáp án:** Mất hai → còn **3/5**, đủ majority=3. Mất ba → còn **2/5**, không đủ majority. Đây là tính toán lý thuyết, không bảo đảm latency hay có thể vượt disk alarms.

**Câu 3.** Cluster có bảy nodes, client khai báo `x-quorum-initial-group-size=3`. Có phải cả bảy nodes cùng lưu bản sao message?

**Đáp án:** Không. Queue dự kiến có ba members trên ba nodes (tùy trạng thái/version/placement), bốn nodes còn lại không tự host member của **queue này**.

**Câu 4.** Một queue có hai members. Một member tắt, member còn lại có đủ quorum không?

**Đáp án:** Không. Majority của N=2 là 2. Đó là lý do chọn N=3 để có fault tolerance một node thay vì hai replicas.

**Câu 5.** Ở RabbitMQ 3.13, default initial replicas được tài liệu mô tả giống RabbitMQ 4.1 không?

**Đáp án:** Không. Tài liệu 3.13 mô tả mặc định tối đa năm, còn 4.x hiện đại mô tả ba members. **Đừng dựa vào default xuyên phiên bản**; đặt explicit group size rồi kiểm chứng actual membership.

**Câu 6.** Một queue classic đã tồn tại tên `orders.paid.q`. Đổi code `x-queue-type=quorum` và redeploy có migrate dữ liệu tự động không?

**Đáp án:** Không. Queue type không đổi in place bằng redeclare/policy. Cần queue mới, controlled routing/consumer handoff, publish confirms/ACK và business reconciliation.

**Câu 7.** Thêm `node-d` vào cluster ba nodes có tự làm queue ba members thành bốn không?

**Đáp án:** Không mặc định. Membership được quản lý riêng; dùng `rabbitmq-queues add_member`/`grow` hoặc cơ chế reconciliation đã được cấu hình, sau đó xác minh `quorum_status`.

**Câu 8.** Một queue ba members phân bố `AZ-1:2`, `AZ-2:1`. Mất AZ-1 còn đủ quorum không?

**Đáp án:** Không. Chỉ một member còn sống; majority cần hai. Số replicas và **phân bố theo failure domain** đều quyết định HA.

**Câu 9.** Leader node A mất, hai followers còn giao tiếp. Publisher có thể thấy confirm timeout dù queue sẽ phục hồi không?

**Đáp án:** Có. Leader election/reconnect tạo gián đoạn. Với publish không nhận confirm, kết quả là **UNKNOWN**; retry cùng event ID với downstream idempotency.

**Câu 10.** Publisher nhận confirm ACK trên exchange nhưng message có `basic.return(NO_ROUTE)`. Message đã vào quorum queue chưa?

**Đáp án:** Không. ACK của publish không đồng nghĩa có queue route; mandatory return báo unroutable. Cần kiểm tra binding/vhost/routing và không đánh dấu outbox thành công cho contract yêu cầu queue nhận.

**Câu 11.** Consumer dùng AMQP autoAck rồi database lỗi ngay sau delivery. Quorum queue có redeliver để cứu việc không?

**Đáp án:** Không thể dựa vào đó. AutoAck khiến broker coi delivery đã được xác nhận ngay; dùng manual ACK hoặc Spring AUTO handler success semantics và chỉ ACK sau DB commit.

**Câu 12.** Queue có N=5, all members online, nhưng disk full trên nhiều nodes. Có chắc publisher confirms nhanh không?

**Đáp án:** Không. Disk/memory alarms, flow control và storage latency vẫn có thể chặn/chậm publish. Replication count không thay resource capacity.

**Câu 13.** Vì sao không đặt queue leader trên cùng node cho toàn bộ `orders-*` queues?

**Đáp án:** Tập trung leader tạo CPU/disk/network hotspot. Dùng leader locator `balanced`, leader rebalance có kiểm soát, nhiều queues/shards và quan sát actual distribution.

**Câu 14.** Có phải `rabbitmq-queues rebalance` sẽ phân bổ lại quorum members sang nhiều AZ?

**Đáp án:** Không. Rebalance leader **khác** với membership placement. Cần node tags/AZ-aware placement (ở version hỗ trợ) hoặc quản lý members có kiểm soát.

**Câu 15.** Khi quorum group tăng từ 3 lên 4, có chịu được hai failures chưa?

**Đáp án:** Chưa. N=4, majority=3, chỉ chịu một lỗi. Chỉ khi đạt N=5 và đủ healthy members thì fault budget lý thuyết là hai.

**Câu 16.** Quorum at-least-once dead-lettering có loại bỏ nhu cầu idempotency không?

**Đáp án:** Không. Internal republish có thể tạo duplicate và consumer vẫn có thể redeliver. Đường DLX target cần route/quorum/resource, còn business effect cần inbox/operation ledger.

**Câu 17.** Có nên dùng `channel.basicQos(50, true)` cho consumer của quorum queue không?

**Đáp án:** Không. Global channel-wide QoS không được quorum queues hỗ trợ. Dùng per-consumer prefetch `channel.basicQos(50)` và đo Unacked/DB capacity.

**Câu 18.** Ba pods RabbitMQ trong cùng một AZ có giúp một quorum queue N=3 sống sót khi mất toàn AZ không?

**Đáp án:** Không. Cả ba members bị mất cùng failure domain. Muốn survive AZ outage, cần thiết kế placement/phân bố đa số trên các failure domains còn lại.

**Câu 19.** Quorum queue được cấu hình durable và publisher bật confirms, vậy `OrderPaid` đã được apply đúng một lần trong database chưa?

**Đáp án:** Chưa. Confirm thuộc broker publish; consumer phải commit DB và ACK, có idempotent inbox chống redelivery, transaction boundaries đúng.

**Câu 20.** Vì sao `x-quorum-initial-group-size` không thể được xem như auto-scaling replica count?

**Đáp án:** Nó quyết định **initial group** khi declare, không phải runtime membership controller. Những thay đổi sau đó dùng membership operations và có yêu cầu available quorum, catch-up và node placement.

### 19.2. Bài tập thiết kế: hệ thống thanh toán trong ba AZ

Giả sử công ty có RabbitMQ cluster **sáu nodes**:

```text
AZ-1: rabbit@az1a, rabbit@az1b
AZ-2: rabbit@az2a, rabbit@az2b
AZ-3: rabbit@az3a, rabbit@az3b
```

Hai queues:

```text
payments.capture.requested.qq
orders.notifications.qq
```

Yêu cầu:

- Event `PaymentCaptureRequested` không được mất khi một node lỗi, và cần duy trì majority sau khi một AZ mất.
- Event `OrderNotification` cho phép delay cao hơn và có thể expire theo business deadline.
- Publisher có Java/Spring AMQP, consumer áp dụng business transactions PostgreSQL.
- Producer có outbox, consumer có inbox và operation IDs.
- Cần bảo trì lần lượt các nodes mà không làm queues quan trọng mất quorum.
- Storage và cross-AZ traffic phải được ước lượng, không có ngân sách vô hạn.

**Câu hỏi cần thiết kế:**

1. Chọn N=3 hay N=5 cho từng queue? Vì sao? Nói rõ SLA node/AZ failure và chi phí.
2. Phân bố members lên AZs thế nào để khi mất một AZ vẫn còn đa số?
3. Dùng `x-quorum-initial-group-size` và version-aware AZ placement policy ra sao?
4. Khai báo exchange, queue, binding, publisher confirms/returns và consumer ACK như thế nào?
5. Khi leader failover giữa publish, xác định `UNKNOWN` và retry tránh double capture ở đâu?
6. Khi mở rộng cluster lên tám nodes, có tự tăng number members không? Kế hoạch grow/rebalance?
7. DLX/terminal DLQ và delivery-limit nên được thiết kế ra sao cho poison messages?
8. Dashboard nào chứng minh queue còn majority, đã bắt được publisher confirm và business operation không lặp?

**Gợi ý:** với ba AZ độc lập, **ba members phân đều một/AZ** có thể chịu mất một AZ (còn 2/3). Năm members phân bố **2+2+1** qua ba AZ cũng có thể chịu mất một AZ nếu mất tối đa hai members, nhưng cần đo cost. Nếu chỉ có hai AZ, không phải cứ tăng members là sống được bất kỳ AZ outage nào. Business payment vẫn cần provider idempotency key, transactional outbox/inbox và reconciliation, vì Raft không bao phủ HTTP payment side effect.

### 19.3. Bài tập phản biện: sửa cấu hình sai

```java
// ANTI-PATTERN: cố tạo replicated queue tạm thời.
channel.queueDeclare(
    "temp.reply.q",
    false,   // non-durable
    true,    // exclusive
    true,    // autoDelete
    Map.of(
        "x-queue-type", "quorum",
        "x-quorum-initial-group-size", 2
    )
);
```

Chỉ ra bốn vấn đề:

- Quorum queue không dành cho **non-durable/exclusive/auto-delete temporary queue**.
- Hai members cần majority=2, không chịu được một member failure.
- Temporary reply queue có lifecycle khác, có thể phù hợp với classic/direct-reply-to khi business chấp nhận.
- Việc ACK/publisher confirm và message identity vẫn cần thiết cho dữ liệu quan trọng; chỉ thay group size không giải quyết toàn hệ thống.

**Sửa cho work queue quan trọng:** dùng `durable=true, exclusive=false, autoDelete=false, x-queue-type=quorum, x-quorum-initial-group-size=3` khi có đủ cluster nodes; đặt tên queue quản lý bền vững, có binding và kiểm tra actual membership. Với reply tạm, thiết kế kênh reply phù hợp chứ không ép quorum vào trường hợp không hợp lý.

## 20. Checklist triển khai, nguồn tham khảo và kết luận

### 20.1. Checklist khai báo quorum queue

- [ ] Biết chính xác **RabbitMQ version** và default queue type/group size của deployment.
- [ ] Khai báo `x-queue-type=quorum` khi tạo queue mới; không dựa vào property của classic queue cũ.
- [ ] Đặt `durable=true`, `exclusive=false`, `autoDelete=false`, với tên queue được quản lý bền vững.
- [ ] Chọn `x-quorum-initial-group-size` tường minh, thường 3 hoặc 5 theo fault-tolerance SLA.
- [ ] Cluster có đủ nodes và members thực tế được phân bố đúng **mỗi member một RabbitMQ node**.
- [ ] Phân biệt **configured cluster nodes** với **actual/online quorum queue members**.
- [ ] Tính majority `floor(N/2)+1` và remaining fault budget với nhóm hiện tại.
- [ ] Kiểm tra **members per AZ/rack/host**, không chỉ số replicas.
- [ ] Nếu dùng AZ-aware placement, version/node tags/policy đúng và membership đã được verify.
- [ ] Exchange type, queue binding, routing key/vhost và queue permissions khớp hợp đồng publish/consume.
- [ ] Không tuyên bố “đã chuyển classic sang quorum” chỉ nhờ redeclare/policy.

### 20.2. Checklist tính đúng đắn của publish/consume

- [ ] Publisher dùng **persistent message** với durable topology theo hợp đồng.
- [ ] Publisher bật confirms, xử lý `basic.return` khi `mandatory=true` và cần chắc chắn có route.
- [ ] Confirm timeout/connection loss được phân loại **UNKNOWN**, retry cùng event ID; không tự tạo business operation ID mới.
- [ ] Consumer dùng manual ACK hoặc Spring AUTO sau handler success, **không** AMQP autoAck trên event quan trọng.
- [ ] ACK chỉ sau DB transaction commit; có transactional inbox/business operation ledger để chống redelivery.
- [ ] Consumer prefetch theo per-consumer semantics, không bật global QoS cho quorum queues.
- [ ] Có giới hạn retry/delivery limit và DLX/terminal queue nếu message không thể xử lý.
- [ ] Nếu dùng quorum at-least-once dead-lettering, đã xác minh strategy, overflow, target routing/quorum và resource implications.
- [ ] Với nghiệp vụ cần ordering, có single active consumer/aggregateVersion hoặc chiến lược key ordering phù hợp.

### 20.3. Checklist vận hành replicas/cluster

- [ ] `rabbitmq-queues quorum_status` hiển thị expected members, leader và online status.
- [ ] Có dashboard theo **quorum member/leader/lag**, không chỉ cluster nodes up/down.
- [ ] Phân bố queue leaders hợp lý, không dồn nhiều queues nóng vào một node.
- [ ] Disk/network capacity dự phòng đủ cho log replication, backlog và catch-up.
- [ ] Biết `add_member`, `delete_member`, `grow`, `shrink`, `rebalance` dùng cho việc nào.
- [ ] Không thử đổi group size hiện tại bằng redeclare initial-size argument.
- [ ] Mọi membership change được thực hiện **khi quorum đang available**, từng bước có readback.
- [ ] Có quy trình replace node: thêm member mới, đợi catch-up, mới loại member node cũ.
- [ ] Có preflight **quorum-critical check** trước khi restart nodes.
- [ ] Nếu mất majority, ưu tiên phục hồi nodes/network thay vì force reset tạo split-brain/data loss.
- [ ] Đã thử follower failure, leader failure, partition và recovery trên **cluster lab cô lập**.
- [ ] Có plan migration classic → quorum, kiểm soát old/new publishers, ACKs, confirms, duplicate và ordering.
- [ ] Cluster maintenance, TLS/secrets, node permissions và audit được kiểm soát ở mức phù hợp.

### 20.4. Mẫu quyết định cuối cùng trước rollout

Ghi lại một **quorum queue design record**:

| Trường quyết định | Ví dụ cần ghi |
|---|---|
| Queue và vhost | `payments.capture.q` trong vhost `/payments` |
| Queue type | `quorum` |
| Broker version | Phiên bản production thực tế |
| Initial members | `3` hoặc `5`, ghi lý do |
| Availability requirement | Chịu một node, hai nodes hay một AZ outage |
| Member placement | Danh sách nodes/AZ dự kiến và thực tế |
| Majority | `2/3` hoặc `3/5` |
| Leader placement | Locator policy và kết quả quan sát |
| Persistent/confirm contract | `deliveryMode=2`, confirms, mandatory returns |
| Consumer contract | ACK sau DB commit, idempotent inbox |
| Backlog/capacity | Peak messages/s, bytes/s, queue depth, disk headroom |
| Retry/DLX | Delivery-limit, terminal queue, dead-letter strategy |
| Maintenance runbook | Grow/shrink/replacement và quorum-critical checks |
| Validation | Test scenarios, dates, owner, evidence/quorum_status |

**Ví dụ nhận định cuối:** “Queue có N=3 và ba members nằm ở ba AZ độc lập, có majority=2; thiết kế có thể chịu mất một AZ, nếu những AZ còn lại giao tiếp và không có broker resource errors.” Nhận định này có điều kiện rõ, tốt hơn câu “đã bật quorum nên HA”.

### 20.5. Tài liệu chính thức để kiểm chứng theo phiên bản

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft consensus, declaring, group size, placement, membership, leader, data safety, limitations và operational notes.
- [RabbitMQ — Quorum Queues 3.13](https://www.rabbitmq.com/docs/3.13/quorum-queues): đối chiếu lịch sử **default replication factor** với 4.x.
- [RabbitMQ — Quorum Queues 4.1](https://www.rabbitmq.com/docs/4.1/quorum-queues): quorum group size, cluster members, default 3 và các giới hạn.
- [RabbitMQ — rabbitmq-queues Command Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `delete_member`, `grow`, `shrink`, `rebalance`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, mandatory returns, consumer acknowledgements và failure windows.
- [RabbitMQ — Cluster Formation](https://www.rabbitmq.com/docs/cluster-formation): join cluster, node discovery, formation and recovery considerations.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): phân biệt cluster và queue replication.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): failures, network partitions, publisher/consumer recovery.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): leader locator, delivery-limit/DLX policy và precedence.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing và at-most-once/at-least-once safety.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): single active consumer, prefetch/concurrency semantics.
- [RabbitMQ — Limits](https://www.rabbitmq.com/docs/limits): queue length limits, delivery limit version changes và resource management.
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder.quorum()`, topology declarations và bindings.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms, returns và `CorrelationData`.

**Version note:** RabbitMQ có các thay đổi giữa 3.13, 4.0, 4.1, 4.3 và 4.4, đặc biệt ở default group size, delivery-limit behavior, delayed retry và AZ-aware placement. Mọi tham số trong bài cần được đối chiếu với **broker version hiện chạy** và tài liệu tương ứng trước khi rollout/migration. Bài không giả định một cluster production cụ thể đang ở một bản phát hành nhất định.

### 20.6. Sơ đồ kết luận

```mermaid
flowchart TD
    REQ["Yêu cầu availability / data safety"] --> F["Chọn số member failures cần chịu"]
    F --> N{"Cần chịu một hay hai lỗi?"}
    N -->|"1 member"| THREE["N=3, majority=2"]
    N -->|"2 members"| FIVE["N=5, majority=3"]
    THREE --> PL["Kiểm tra actual AZ/node member placement"]
    FIVE --> PL
    PL --> CAP["Đo network, disk, leader load, replication/catch-up"]
    CAP --> DECL["Declare x-queue-type=quorum<br/>initial-group-size rõ ràng"]
    DECL --> VERIFY["Verify quorum_status, leader, members online"]
    VERIFY --> SAFE["Publisher confirms/returns<br/>Consumer ACK sau commit + idempotency"]
    SAFE --> RUN["Lab failover, runbook, alerts, membership maintenance"]
```

### 20.7. Kết luận

**Khai báo quorum queue** không chỉ là thêm `x-queue-type=quorum` vào `queueDeclare`. Cần quyết định **số members thực tế, vị trí các members trên failure domains, đa số Raft và chi phí replication**. Với nhiều hệ thống nghiệp vụ, **3 members** là điểm khởi đầu hợp lý để chịu một lỗi node; **5 members** phù hợp khi SLA đòi chịu hai lỗi độc lập và có đủ cluster capacity. Số chẵn thường không tăng fault budget tương ứng với chi phí, còn group size lớn không tự làm một queue xử lý nhanh hơn.

**Số node trong cluster không phải số replica của mỗi queue.** Initial group size chỉ có ý nghĩa lúc khai báo; sau đó quản lý members bằng công cụ vận hành khi vẫn còn quorum. Phải kiểm tra actual membership và placement, đặc biệt khi muốn chịu cả AZ outage, và phải xây dựng runbook leader failover/maintenance để tránh vô tình mất đa số.

Cuối cùng, **quorum replication bảo vệ trạng thái message trong broker**, không thay cho publisher confirms, consumer acknowledgement đúng lúc, transactional inbox/outbox và idempotency của business side effects. Kết hợp đúng những lớp này sẽ giúp ứng dụng RabbitMQ chạy qua Java/Spring AMQP **có cơ sở chứng minh data safety và fault tolerance**, thay vì chỉ kỳ vọng vào nhãn “replicated queue”.
