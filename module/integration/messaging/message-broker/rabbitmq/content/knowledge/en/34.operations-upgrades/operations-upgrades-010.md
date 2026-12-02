# Chuyển từ mirrored classic queue cũ sang quorum queue

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **mirrored classic queue** (MCQ) trong RabbitMQ cũ không còn phù hợp và vì sao **quorum queue** (QQ) là lựa chọn replicated work queue cho RabbitMQ hiện đại.
2. Phân biệt **đổi kiểu queue** với **nâng cấp phiên bản RabbitMQ**, hiểu vì sao không thể đổi `x-queue-type` của queue đang tồn tại để di chuyển dữ liệu.
3. Kiểm kê mirrored queues, policies `ha-*`, message backlog, bindings, retry/DLX và các tính năng không tương thích trước khi lập kế hoạch.
4. Chọn giữa **blue–green cluster**, **new vhost trên cluster hiện tại**, hoặc **in-place có downtime**; diễn giải đúng vai trò Queue Federation và Shovel.
5. Chuẩn bị topology quorum với đúng members, publisher confirms, consumer acknowledgement, idempotency, disk budget và kịch bản giảm tải.
6. Chuyển publishers, consumers và các message còn tồn mà không mất dấu `eventId`; hiểu lúc nào duplicate/reordering có thể xảy ra và cách đối soát.
7. Thiết kế smoke tests, go/no-go gates, phương án rollback hoặc roll-forward có điều kiện, đo backlog/replication/failover và nghiệm thu sau migration.

Bài thuộc chương **Vận hành và nâng cấp** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchanges/queues/bindings/routing, Java hoặc Spring AMQP; sử dụng publisher confirms, consumer ACK, retry, DLX, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

> **Chốt nguyên tắc:** Migrate MCQ → QQ là **migrate dữ liệu và đường đi của ứng dụng**, không phải một lệnh “bật replication” hay thay flag queue type. Đừng xóa MCQ còn message. Đừng nâng cấp một cluster cũ lên 4.x trước khi đã giải quyết những MCQ cần replication.

## 1. Bối cảnh phiên bản: mirrored classic queue đã biến mất khỏi RabbitMQ 4.x

### 1.1. Các mốc cần nhớ

| Phiên bản/tính năng | Trạng thái | Hệ quả khi lập kế hoạch |
| --- | --- | --- |
| RabbitMQ 3.9+ | Classic queue mirroring bắt đầu deprecated từ năm 2021 | Không triển khai thiết kế HA mới dựa vào MCQ |
| RabbitMQ **3.13** | MCQ còn được hỗ trợ với các policies cũ; đây là một nhánh nguồn migration thường gặp | Có thể kiểm kê, dừng/di chuyển message và chuyển sang cluster đích |
| RabbitMQ **4.0+** | **Classic queue mirroring bị loại bỏ** | Policies `ha-mode` không giúp classic queue có replica |
| RabbitMQ **4.x classic queue** | Vẫn tồn tại nhưng **non-replicated** | Phù hợp queue ngắn hạn/không đòi replication; không thay QQ trong bài toán HA |
| RabbitMQ **4.x quorum queue** | Durable replicated Raft work queue | Cần đủ members, majority, disk/IO và consumer semantics phù hợp |
| RabbitMQ streams | Replicated append-only log, giữ bản ghi theo retention | Không phải thay thế 1:1 cho work queue được ACK/xóa |

Nguồn chính thức: [RabbitMQ 3.13 — Migrate Mirrored Classic Queues to Quorum Queues](https://www.rabbitmq.com/docs/3.13/migrate-mcq-to-qq), [Classic Queue Mirroring](https://www.rabbitmq.com/docs/3.13/ha), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [RabbitMQ 4.0 What's New](https://www.rabbitmq.com/docs/4.0/whats-new).

**Quan trọng:** không suy rằng mọi đặc tính “quorum không hỗ trợ” trong tài liệu RabbitMQ 3.13 đều đúng vĩnh viễn. Ví dụ **RabbitMQ 4.3 bổ sung strict message priority** (0–31), trong khi các releases cũ có semantics priority khác hoặc không tương đương classic `x-max-priority`. Khi thiết kế migration phải kiểm tra **phiên bản cụ thể của Green** và test hành vi mong đợi, không chỉ đọc một feature matrix cũ.

### 1.2. Điều gì khiến MCQ và QQ khác nhau?

~~~mermaid
flowchart LR
    subgraph Old["RabbitMQ 3.13: Mirrored Classic Queue"]
        MCL["Leader của MCQ"] --> MM1["Mirror 1"]
        MM1 --> MM2["Mirror 2"]
    end
    subgraph New["RabbitMQ 4.x: Quorum Queue"]
        QL["Raft Leader"] --> QF1["Raft Follower 1"]
        QL --> QF2["Raft Follower 2"]
    end
    MCL -. "Không convert trực tiếp" .-> QL
~~~

| Thuộc tính | Mirrored classic queue (legacy) | Quorum queue |
| --- | --- | --- |
| Replication | Classic mirroring, nhiều mirrors theo policy | **Raft** với các members và leader |
| Cấu hình HA | `ha-mode`, `ha-params`, `ha-sync-mode`… | `x-queue-type=quorum`, membership/majority; không dùng `ha-*` |
| Durable queue | Có thể cấu hình; cần kiểm tra từng queue | **Bắt buộc durable** |
| Message safety | Có những failure cases của classic mirroring | Consensus và publisher confirm semantics của QQ |
| Thao tác khi consumer ACK | Dữ liệu work queue được giải phóng về logic | ACK tạo thêm log activity, reclaim qua WAL/compaction |
| Nhiều nodes | Mirrors có thể lệch/không sync | Members có thể lệch/không healthy; cần kiểm tra majority |
| Quorum 3 members | Không áp dụng khái niệm Raft majority | **2/3** healthy để duy trì majority; còn 1/3 thì không |
| Ưu tiên/overflow/lazy | Tập tính năng MCQ/classic cũ | Phải kiểm tra support theo phiên bản và policy |
| Dữ liệu lưu | Kiểu storage MCQ | Kiểu storage riêng của QQ, **không chuyển được bằng sửa metadata** |

**Kết luận:** chỉ vì cluster có ba nodes **không** có nghĩa một queue classic thuộc RabbitMQ 4.x được sao chép. Và chỉ vì queue mới được đặt tên `orders.quorum.q` **không** chứng minh đó là quorum; kiểm tra trường `type`, member status và publisher/consumer behavior.

## 2. Những sai lầm nguy hiểm trước migration

### 2.1. Không thể sửa một queue hiện có thành quorum

Khi một queue đã được declare ở vhost `/orders`:

~~~text
name = orders.events.q
type = classic
durable = true
messages_ready = 125000
messages_unacknowledged = 700
~~~

Lệnh Java tương đương:

~~~java
channel.queueDeclare(
    "orders.events.q", true, false, false,
    java.util.Map.of("x-queue-type", "quorum"));
~~~

**Không migrate queue cũ!** Nếu queue đã tồn tại với type `classic`, RabbitMQ thường trả `PRECONDITION_FAILED` vì khai báo không tương đương, đóng channel. Chỉnh policy `x-queue-type`/default queue type cũng không biến storage hiện có thành Raft log. Phải có **queue đích mới**, hoặc di chuyển message ra chỗ tạm rồi **delete và recreate có kiểm soát** sau khi nguồn đã được giữ an toàn.

### 2.2. Migrate khác upgrade

| Thao tác | Đang thay đổi gì? | Điều còn phải làm |
| --- | --- | --- |
| Nâng RabbitMQ 3.13 → 4.x | Broker/runtime/node metadata/features | MCQ mirroring đã bị bỏ; phải migration trước |
| Tạo QQ mới trong RabbitMQ 3.13 | Queue type và Raft members của một queue khác | Chuyển publishers, consumers, tồn đọng |
| Tạo cluster 4.x Green | Toàn bộ hạ tầng mới | Export/import definitions, bridge messages, switch client endpoints |
| Sửa `ha-mode` policy | Hành vi classic mirroring trên bản cũ | Không có chuyện tự chuyển message sang QQ |
| Đổi vhost và default queue type | Namespace và kiểu mặc định cho **queue tạo mới** | Old-vhost messages vẫn ở old queues |

Đối với môi trường vẫn ở 3.13, **blue–green sang cluster 4.x mới** là cách giảm rủi ro khi muốn nâng cấp broker đồng thời chuyển queue type. Nó cho phép chuẩn bị/test Green trước khi chuyển ứng dụng, thay vì nâng trực tiếp 3.13 còn MCQ và hy vọng messages tự chuyển.

**Nâng cấp rolling broker có đường đi được hỗ trợ theo từng release**, khác việc dựng cluster Green mới: chẳng hạn tài liệu upgrade hiện hành yêu cầu người ở các nhánh 3.13/4.0/4.1 đi qua **4.2 trước khi rolling upgrade lên 4.3/4.4**. Không đoán có thể rolling-upgrade từ bất kỳ version cũ sang Green version mục tiêu; kiểm tra [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade), Erlang compatibility và feature flags. **Blue–green** là di chuyển giữa hai clusters độc lập, không phải rolling upgrade cùng data directory.

### 2.3. Không dùng các “cách tắt” gây mất dữ liệu

- Không `rabbitmqctl delete_queue` khi backlog chưa được chuyển/đối soát.
- Không `purge` queue để báo “old queue đã rỗng”.
- Không sửa trực tiếp RabbitMQ data directory, message stores, Raft WAL hoặc metadata files.
- Không đổi queue type ngay trong code consumer mà chưa provision queue đích.
- Không cho cả bridge và hai producers viết cùng một event vào QQ nếu chưa kiểm soát duplicate.
- Không coi `messages_ready=0` là hết message khi `messages_unacknowledged>0` hoặc còn DLX/retry queues.
- Không disable publisher confirms/consumer ACK để migration chạy nhanh hơn rồi suy rằng message safety vẫn như cũ.

## 3. Khảo sát hệ thống nguồn (Blue) trước khi động vào dữ liệu

### 3.1. Kiểm kê metadata và policy

Trên cluster **RabbitMQ 3.13 nguồn**, dùng account/quyền vận hành được phê duyệt:

~~~bash
# Chỉ đọc trạng thái:
rabbitmq-diagnostics status
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_cluster_has_classic_queue_mirroring_policy
rabbitmq-diagnostics list_policies_with_classic_queue_mirroring \
  -s --formatter=pretty_table

# Ví dụ vhost lab: /orders.
rabbitmqctl list_queues -p /orders \
  name type durable arguments policy \
  messages_ready messages_unacknowledged consumers
rabbitmqctl list_policies -p /orders
rabbitmqctl list_bindings -p /orders
rabbitmqctl list_exchanges -p /orders name type durable
~~~

Các lệnh `check_if_cluster_has_classic_queue_mirroring_policy`/`list_policies_with_classic_queue_mirroring` dành cho nhánh hỗ trợ chúng (điển hình 3.13). Trên 4.x nguồn sẽ không còn MCQ. Nếu CLI version cũ thiếu cột `type` hoặc command, kiểm tra `rabbitmqctl help`/version và Management API thực tế; **không tự coi thiếu output là không có mirrored queues**.

Các khóa legacy cần tìm:

~~~yaml
# Ví dụ policy CŨ, CHỈ để nhận diện; KHÔNG áp dụng lên Green.
ha-mode: exactly
ha-params: 3
ha-sync-mode: automatic
ha-promote-on-shutdown: when-synced
ha-promote-on-failure: when-synced
~~~

Ngoài ra kiểm tra `ha-sync-batch-size`, `queue-master-locator` và các policy có hiệu lực do operator policy hay inheritance. Source code/client có thể khai báo hardcoded `x-queue-type=classic` hoặc `x-queue-mode=lazy` nên **export policy sạch chưa có nghĩa ứng dụng đã sạch**.

### 3.2. Snapshot những dữ liệu phải có trong worksheet

| Phạm vi | Trường cần thu thập | Vì sao quan trọng |
| --- | --- | --- |
| Vhost/queue | Vhost, queue name, type, durable, exclusive/auto-delete | QQ cần durable, non-exclusive |
| Mirroring | `ha-*` effective policies, mirror/leader status | Xác định queue cũ thực sự được mirror |
| Backlog | Ready, unacked, oldest event age, retry/DLQ | Ước tính dữ liệu và drain window |
| Routing | Exchanges, bindings, routing keys, alternate exchanges | Phải giữ đường publish → destination |
| Size/rate | Body/headers bytes, ingress/ACK rate, burst peak | Dự toán disk, network, downtime |
| Consumer | Prefetch, global QoS, concurrency, ACK mode, transaction | Khác biệt khi chạy QQ |
| Reliability | Confirms, mandatory returns, retry/TTL/DLX, idempotency | Duplicate, lost/unroutable |
| Security | Users, vhost ACL, TLS certificates, client URIs | Green phải cho ứng dụng kết nối đúng |
| Business | Event ID, DB outcomes, ordering requirements, SLA | Reconciliation và cutover criteria |

**Đặc biệt:** có thể có message đang `unacked` vì consumer đã giao nhưng DB chưa commit, hoặc DB đã commit nhưng ACK chưa tới broker. Cần **dừng/điều phối consumers** và chờ outstanding deliveries về trạng thái có thể kiểm chứng trước cutover; không chỉ chuyển `ready` rồi xóa queue nguồn.

### 3.3. Dữ liệu mà export definitions không mang theo

Export definitions của RabbitMQ (users/vhosts/queues/exchanges/bindings/policies/parameters) là export **metadata**, **không chứa message payload và delivery state**. Có một file `blue.json` không đồng nghĩa đã backup/migrate được 100.000 messages trong MCQ. Cần kế hoạch riêng cho:

- Những message **đã publish và chưa được ACK**.
- Những event trong retry queue và DLQ/parking.
- Outbox event ở producer chưa được broker confirm.
- Timestamps, message IDs, headers, content type, priority, expiration.
- Các kết quả nghiệp vụ đã commit để không xử lý side effects hai lần.

Với dữ liệu quan trọng, phải có **nguồn sự thật có thể đối soát** (outbox/durable event ledger, order IDs/completion IDs) hoặc quy trình xác nhận từ ứng dụng, không chỉ so sánh hai queue depths.

## 4. Ma trận tương thích MCQ → QQ: xử lý trước khi chuyển message

### 4.1. Những thuộc tính cần loại bỏ hoặc thiết kế lại

| Tính năng ở MCQ/ứng dụng cũ | Thay đổi khi migrate sang QQ | Hành động bắt buộc |
| --- | --- | --- |
| `ha-mode`, `ha-params`, `ha-sync-mode`, `ha-sync-batch-size`, `ha-promote-*` | Classic mirroring không áp dụng cho QQ; đã bỏ khỏi 4.x | **Xóa khỏi definitions/policies Green**; dùng membership thật |
| `queue-master-locator` | Cấu hình cũ; leader/placement của QQ có cơ chế khác | Đánh giá queue leader/member placement theo tài liệu Green |
| `x-queue-type=classic` | QQ type là thuộc tính lúc tạo queue | Đổi declaration cho queue mới hoặc dùng default queue type phù hợp |
| `durable=false` | QQ yêu cầu durable | Thiết kế lại hoặc giữ classic non-replicated nếu phù hợp |
| `exclusive=true`, `auto-delete=true` | QQ không phù hợp queue exclusive/auto-delete | Giữ classic queue cho reply/temporary queue |
| `x-queue-mode=lazy` | Lazy classic queue mode không dùng ở QQ | **Gỡ** argument/policy legacy |
| `x-max-priority` | Là argument của classic; QQ priority semantics **phụ thuộc version**, 4.3+ hỗ trợ strict priority 0–31 | Test mapping, không sao chép argument nguyên vẹn |
| `overflow=reject-publish-dlx` | Không có chế độ tương đương trực tiếp ở QQ | Dùng `reject-publish` và xử lý NACK ở publisher, hoặc thiết kế parking |
| `global=true` của `basic.qos` | Global QoS theo channel không dùng cho QQ | Dùng per-consumer prefetch, benchmark lại |
| `x-cancel-on-ha-failover` | Gắn với failover của MCQ | Loại bỏ logic phụ thuộc option, làm idempotent |
| Message TTL / queue length / DLX | Hỗ trợ nhưng chi tiết tính giới hạn, delayed/dead-letter và reclaim khác | Test lại retry, poison, TTL, overflow semantics |
| Consumer priority | Hỗ trợ theo tính năng của QQ/release | Test khi có nhiều consumer tiers |
| ACK, redelivery, publisher confirm | Đều có nhưng failure timing và Raft log khác | Bắt buộc idempotency, confirm + return và thử fault injection |

**Không kết luận “quorum không có priority”** theo một tài liệu 3.13 cũ. Ở RabbitMQ 4.3, QQ có **strict message priorities** 0–31, mặc định message không đặt `priority` được xử lý theo semantics cụ thể của QQ. Trong khi đó `x-max-priority` vẫn dành cho classic queue; migration cần so sánh priority mapping và ordering của phiên bản đích. Nếu yêu cầu strict priority của ứng dụng cũ không thể giữ trên Green đã chọn, cân nhắc **tách nhiều quorum queues theo mức độ ưu tiên** với consumers/routing riêng, rồi xác nhận SLA bằng test.

### 4.2. Kiểm tra producer có xử lý publish NACK đúng chưa

Ví dụ policy MCQ cũ có:

~~~json
{
  "max-length": 100000,
  "overflow": "reject-publish-dlx"
}
~~~

Quorum queue không hỗ trợ chế độ `reject-publish-dlx`. Phương án:

~~~json
{
  "max-length": 100000,
  "overflow": "reject-publish"
}
~~~

Tuy nhiên, thay đổi này **không giữ nguyên logic**. Với `reject-publish`, publisher có thể nhận NACK khi queue vượt giới hạn; ứng dụng phải:

1. Bật publisher confirms, nhận kết quả **ACK/NACK/UNKNOWN**.
2. Không đánh dấu outbox “delivered” khi NACK hoặc outcome chưa rõ.
3. Có một **đường retry/parking an toàn** với hạn mức và idempotency, hoặc backpressure lên upstream.
4. Không tự publish vào DLX rồi xóa outbox nếu chưa confirm target thật.
5. Kiểm tra một event khi target queue đầy để bảo đảm **không drop thầm lặng**.

**Lưu ý:** publisher confirms của exchange có thể ACK khi message không route vào queue nào; dùng `mandatory=true`/returns cho những event cần bắt buộc có destination. Đây là một đường lỗi **khác** với queue `reject-publish` vì full.

### 4.3. Global QoS và tăng prefetch

Khi consumer legacy gọi:

~~~java
// Legacy MCQ, global prefetch per channel:
channel.basicQos(200, true);
~~~

Đối với QQ, **không dùng global QoS**. Thay bằng:

~~~java
// Per-consumer prefetch trên channel theo RabbitMQ semantics:
channel.basicQos(200, false);
~~~

Tuy nhiên không có quy tắc “giữ 200 thì throughput vẫn giống”: thay phạm vi credit có thể làm `unacked` tăng khi một channel có nhiều consumers. Theo dõi `messages_unacknowledged`, RAM, DB transaction latency, requeue/redelivery. Với Spring AMQP, cấu hình `prefetch` ở listener container và xác nhận container type/concurrency thực tế.

### 4.4. Queue priority và thứ tự xử lý

Classic priority queue và quorum priority queue có thể chọn message khác nhau, nhất là khi có prefetch/unacked messages hoặc release cũ. Không giả định FIFO tuyệt đối khi:

- Có **nhiều consumers** cạnh tranh trên một queue.
- Có redelivery/retry làm message trở lại.
- Bridge chuyển hai nguồn chạy song song.
- Message được publish vào hai routes (dual-publish) với tốc độ không đồng bộ.
- Quorum priority dispatch phụ thuộc version/config.

Nếu ứng dụng đòi **order theo orderId**, dùng partitioning/serial consumer hoặc một mô hình có sequence number và idempotent state machine, đánh đổi throughput và ghi rõ giới hạn. `Single Active Consumer` có thể giúp thứ tự delivery trong một queue nhưng **không tự khôi phục thứ tự xuyên bridge và redelivery**.

### 4.5. Message delivery limit trên QQ

Các releases RabbitMQ 4.x có **delivery limit** cho quorum queues, trong đó một message bị requeue quá nhiều lần có thể bị dead-letter hoặc drop theo topology/policy. Trường hợp MCQ cũ requeue vô hạn sẽ có hành vi khác. Trước cutover:

~~~text
MCQ:
  Consumer lỗi -> basicNack(requeue=true) -> có thể lặp mãi

QQ:
  Consumer lỗi -> requeue -> delivery count/limit -> có thể vào DLX
  Nếu không có DLX hợp lệ, có thể mất message từ queue sau giới hạn
~~~

Đối với events quan trọng, cấu hình retry bounded và **DLX/parking** rõ ràng, test một poison event, giám sát `x-death`/`x-delivery-count` theo semantics phiên bản. Đừng chỉ kiểm tra happy path rồi tuyên bố migration không mất dữ liệu.

## 5. Ba chiến lược migration: chọn theo downtime và rollback

| Chiến lược | Nơi tồn tại QQ mới | Có thể giữ ứng dụng chạy? | Chuyển backlog | Đánh đổi |
| --- | --- | --- | --- | --- |
| **A. Blue–green cluster** (**khuyên dùng** khi đồng thời nâng RabbitMQ 3.13 → 4.x) | Cluster Green độc lập | Phần lớn thời gian, có cutover window | Queue Federation và Shovel nếu cần | Cần cluster mới, disk/network, chuyển URI/TLS |
| **B. New vhost, same cluster** | Vhost Green mới trên cluster vẫn hỗ trợ MCQ | Có thể chuyển dần clients | Federation queue trong cùng cluster; Shovel để xả nốt | Không cô lập failure domain/broker version; phải còn phiên bản hỗ trợ MCQ |
| **C. In-place, same vhost/name** | Xóa rồi tạo queue cùng tên sau khi giữ an toàn dữ liệu | **Không** cho queue đang migrate; cần downtime | Chuyển vào **temporary queue**, rồi Shovel về | Rủi ro cao, khó rollback, cần freeze mọi publishers/consumers |

### 5.1. Cây quyết định

~~~mermaid
flowchart TD
    START["MCQ còn trong 3.13?"] --> U{"Muốn upgrade broker lên 4.x?"}
    U -->|Có| BG["A: Green cluster 4.x<br/>export/import definitions + Federation"]
    U -->|Chưa| DOWN{"Có vhost mới và cho phép chuyển client URI?"}
    DOWN -->|Có| VH["B: New vhost trên cluster 3.13<br/>Federation + đổi vhost"]
    DOWN -->|Không| STOP{"Có thể dừng producer/consumer<br/>và giữ an toàn backlog?"}
    STOP -->|Có| IP["C: In-place với temp queue<br/>và downtime"]
    STOP -->|Không| PLAN["Chưa đủ điều kiện migrate:<br/>thiết kế idempotency/cutover"]
~~~

**Ưu tiên A** khi cần nâng broker lên 4.x bởi nó tránh việc giữ song song metadata mirroring cũ trong cluster đã đổi version. Phương án B chỉ phù hợp trong giai đoạn cluster **vẫn hỗ trợ MCQ**; phương án C có nhiều thao tác destructive và cần rollback/data recovery kế hoạch chặt chẽ.

### 5.2. Đồng bộ quyết định về ordering

| Mức yêu cầu | Cách tiếp cận |
| --- | --- |
| Không yêu cầu total order, chấp nhận at-least-once | Federation/bridge và chuyển clients theo batches, dedup eventId |
| Order theo key (ví dụ orderId) | Key/partition/sequence-aware consumer; cần kiểm thử crossing point |
| **Strict queue-wide FIFO** trong toàn cutover | Freeze tất cả producers, kiểm tra in-flight, **xả/copy toàn bộ backlog theo một tuyến**, rồi chỉ start producer/consumer Green sau khi barrier đã được xác nhận |
| Exactly-once side effect | Không dựa vào broker một mình; DB unique constraints/idempotent transaction + source/destination reconciliation |

Khi có strict ordering, **consumer Green xử lý message mới** trước khi message cũ được Federation pull/Shovel hết có thể gây đảo thứ tự. Dừng writers và consumers ở ranh giới chuyển, chuyển backlog và xác minh sequence/barrier trước khi mở Green là lựa chọn dễ giải thích hơn so với cố đoán scheduler Federation.

## 6. Chuẩn bị Blue–Green: hạ tầng, data safety và capacity

Ví dụ minh họa:

~~~text
Blue 3.13:
  cluster: rmq-blue
  vhost  : /orders
  exchange: orders.events.x
  queue   : inventory.orders.q (mirrored classic)
  queue   : inventory.orders.retry.q (classic mirrored)

Green 4.x:
  cluster: rmq-green
  vhost  : /orders
  exchange: orders.events.x
  queue   : inventory.orders.q (quorum, 3 members)
  queue   : inventory.orders.retry.q (type/retention theo thiết kế)
~~~

### 6.1. Danh sách điều kiện tiên quyết

1. **Cluster Green độc lập**, phiên bản 4.x đã được chọn theo matrix hỗ trợ và kế hoạch của tổ chức; tối thiểu ba nodes nếu cần QQ chịu một node failure.
2. Green có management plugin (cho `rabbitmqadmin v2`) và **queue federation plugin**; Blue có thể được truy cập từ Green bằng TLS/network ACL.
3. Các **stable feature flags** cần thiết ở Green đã được bật và kiểm chứng.
4. Export definitions và review biến đổi; không đưa nguyên `ha-mode`/MCQ policies sang Green.
5. Green có vhost, users/ACL/permissions, certificates, DNS/LB và monitoring tương đương nhưng **không dùng chung data directory**.
6. Message size/backlog, publisher rate, consumer ACK rate, retry/DLX flow, disk reserve của Green đã tính toán và load-tested.
7. Producer dùng **publisher confirms + mandatory returns**, durable outbox/retry; consumer ACK **sau business commit**, idempotent theo event ID.
8. Đặt **freeze window** (khi cần strict ordering), rollback decision points, on-call owner và giới hạn thời gian quan sát sau chuyển.
9. Business schema của producer/consumer trước và sau cutover tương thích với **message cũ vẫn còn backlog**.
10. Có bảng đối soát confirmed event IDs, terminal outcomes và các event đang pending; không chỉ dựa vào snapshot queue depth.

**Disk budget:** Quorum queue ba members thường cần bản sao đầy đủ trên ba nodes; cộng WAL/segments/compaction/replica catch-up và headroom. Không lập công thức “dữ liệu nguồn 50 GB thì Green cũng cần đúng 50 GB” hoặc lấy tổng cluster chia đều dù member placement không cân bằng.

### 6.2. Không để mất an toàn khi kết nối hai clusters

Federation/Shovel cần tài khoản read từ Blue và publish/write vào Green. Dùng **riêng identity migration** được giới hạn vhost/resources, TLS CA/hostname verification và cách nạp secret không rò rỉ.

~~~text
Green --> TLS AMQP connection --> Blue
  (queue federation đọc old backlog theo nhu cầu)

Blue/Green bridge --> AMQP connection --> Green
  (Shovel di chuyển pending backlog, ACK source theo dest confirm)
~~~

Đối với RabbitMQ 4.x, Federation link và policy vẫn là **một phần của data plane migration**: không cấp admin mọi vhost nếu chỉ cần các resources được chuyển. Dùng profile/config hoặc secret manager của `rabbitmqadmin` để tránh đưa credential vào shell history/CI logs.

### 6.3. Canary đường Green trước khi kéo dữ liệu thật

Provision **một canary quorum queue riêng**, publish test message với `messageId`, `occurredAt`, `correlationId`, SHA-256 payload; xác nhận:

- Publisher nhận confirm ACK, không có mandatory return.
- Queue được khai báo type quorum, đúng members/leader/majority.
- Test consumer nhận đúng event ID/headers/body, ACK sau validation.
- Không có disk/memory alarm; resource capacity còn dự phòng.
- Green production consumer schema parse được một event sample **giống dữ liệu Blue**.

Không chạy `basic.get`/purge trên queue business thật chỉ để “test routing”. Canary tách khỏi business stream để không consume dữ liệu người dùng.

## 7. Runbook A — Blue–Green cluster với rabbitmqadmin v2 và Queue Federation

Đây là lộ trình **ưu tiên** khi nguồn dùng RabbitMQ 3.13 MCQ và muốn chuyển sang RabbitMQ 4.x. RabbitMQ đã công bố kế hoạch thử nghiệm thực tế **Blue 3.13.7 → Green 4.1.2**, và `rabbitmqadmin v2` hỗ trợ chuyển definitions với phép biến đổi chuyên biệt cho MCQ.

~~~mermaid
flowchart LR
    subgraph Blue["Blue: RabbitMQ 3.13 /orders"]
        OP["Old Orders producer"] --> OX{"orders.events.x"}
        OX --> MCQ[("inventory.orders.q<br/>mirrored classic")]
    end
    subgraph Green["Green: RabbitMQ 4.x /orders"]
        GX{"orders.events.x"} --> QQ[("inventory.orders.q<br/>quorum 3 members")]
        QQ --> NC["Inventory consumer v2"]
        NP["New Orders producer"] --> GX
    end
    MCQ -->|"Queue Federation (pull)<br/>hoặc Shovel (drain)"| QQ
~~~

### Bước A0 — Ghi baseline, ngừng các thay đổi topology ngoài kế hoạch

Trước khi import:

1. Ghi snapshot `cluster_status`, disk/memory alarms, queue types, queue membership, old queue ready/unacked, DLQ/retry depths và business outstanding event IDs.
2. Bảo đảm **không có một migration job khác** cùng di chuyển queue, tránh hai bridges cạnh tranh.
3. Tạm khóa thay đổi policies/bindings ngoài luồng migration theo change-control.
4. Dự trù khoảng thời gian Green/Blue **cùng chạy**, dùng hai cụm disk/network độc lập.
5. Gắn release ID và thời điểm cho mọi thay đổi, lập nguồn log chung không in credentials/PII.
6. Lập tiêu chí **GO/NO-GO** và thời điểm cuối cùng được rollback đơn giản trước khi Green bắt đầu nhận dữ liệu mới.

### Bước A1 — Export metadata đã biến đổi, không tự xóa source queue

Từ máy có `rabbitmqadmin v2` kết nối đến Management API của Blue:

~~~bash
# Đọc export metadata và biến đổi các MCQ definitions để import vào QQ.
# --host blue là ví dụ: cần cấu hình HTTP API authentication/TLS tương ứng.
rabbitmqadmin --host blue definitions export \
  --file blue-migration.json \
  -t prepare_for_quorum_queue_migration,drop_empty_policies
~~~

Phép biến đổi này loại bỏ MCQ policies/arguments legacy và chuyển queue được policy mirroring áp dụng sang quorum queue trong **definitions JSON xuất ra**, đồng thời bỏ policies rỗng. **Không** thay queue/data đang chạy trên Blue.

**Review file JSON trước khi import:**

- Queue nào **bắt buộc** phải là QQ? Queue temporary/exclusive nào phải giữ classic?
- Có còn `ha-mode`/`ha-sync-mode`/`x-queue-mode`, `x-max-priority` hoặc `reject-publish-dlx` không tương thích?
- Vhost, queue names, exchanges/bindings và DLX routing có đầy đủ?
- Users/password hashes/permissions/parameters có phải đang được export ngoài phạm vi cần thiết? Giới hạn quyền và nơi lưu file.
- Có queue `durable=false`/`exclusive=true`/`auto-delete=true` cần loại khỏi danh sách QQ?
- Có network/TLS URI hoặc secret nào nằm trong parameters không? Không commit JSON nguyên bản vào Git.

**Cảnh báo:** export definitions **không export message bodies**. Nếu import thành công mà chưa thiết lập Federation/bridge, Green **vẫn chưa có backlog của Blue**.

### Bước A2 — Import Green, xác minh queue types và members

~~~bash
# Chỉ thực hiện trên cluster GREEN chưa có các queue target xung đột.
rabbitmqadmin --host green definitions import \
  --file ./blue-migration.json

# Kiểm tra từ node Green với vhost chính xác.
rabbitmqctl list_queues -p /orders \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmq-queues quorum_status -p /orders inventory.orders.q
rabbitmq-diagnostics cluster_status
~~~

**Không coi việc import JSON là đã replicate đúng:** membership được chọn khi declare, có thể lệch node placement nếu import hàng loạt từ **một connection tới một node**. Ngay cả khi `queue-leader-locator=balanced`, cân bằng **leader** không đồng nghĩa cân bằng **members**. Với nhiều queues trên cluster có 5+ nodes, phải khảo sát phân bố members theo node và rebalance khi cần.

Nếu Green có queue hiện hữu khác type hoặc arguments, không cố import lên đè. Điều tra declaration equivalence, đổi tên/provision lại **chỉ với queue đích chưa chứa business data**, tránh xóa queue Green đã nhận message.

### Bước A3 — Tạo Queue Federation từ Green về Blue

Trước hết bật `rabbitmq_federation` và (khi cần cấu hình qua Management UI/API) `rabbitmq_federation_management` trên Green, đồng thời xác minh network Green → Blue hoạt động.

~~~bash
# Chạy trên GREEN bằng identity có quyền plugin/configuration.
# Không dùng broker public Internet để thử.
rabbitmq-plugins enable rabbitmq_federation
rabbitmq-plugins enable rabbitmq_federation_management
~~~

Trên từng vhost đích, dùng `rabbitmqadmin v2` với upstream URI đã được cung cấp qua **secret manager**, không hardcode password:

~~~bash
# GREEN management API profile phải trỏ đúng vhost /orders.
# FEDERATION_UPSTREAM_URI chứa URL AMQPS Blue đã xác thực đúng vhost.
rabbitmqadmin --host green \
  federation declare_upstream_for_queues \
  --name cmq-qq-migration \
  --uri "$FEDERATION_UPSTREAM_URI"
~~~

Đối với **các policies Green đã có**, có thể cần override policy để thêm `federation-upstream` mà vẫn giữ definition gốc; `rabbitmqadmin v2` cung cấp:

~~~bash
# Ví dụ một policy ở Green đã tên 'orders-policy':
rabbitmqadmin --host green policies declare_override \
  --name orders-policy \
  --definition '{"federation-upstream":"cmq-qq-migration"}'

# Catch-all cho những queues không khớp policy cụ thể:
rabbitmqadmin --host green policies declare_blanket \
  --name cmq-qq-migration-blanket \
  --apply-to queues \
  --definition '{"federation-upstream":"cmq-qq-migration"}'
~~~

Các commands `declare_override`/`declare_blanket` là tính năng **rabbitmqadmin v2**, không phải lệnh `rabbitmqctl`. Với vhost/nhóm policies khác, phải tạo tương ứng. Những policy override/blanket có priority và pattern: review thật để không áp dụng nhầm federation vào temporary queues hoặc tạo vòng lặp.

**Không vừa bật exchange federation vừa queue federation** cho cùng migration khi chưa thiết kế kiểm soát duplicate; hướng dẫn chính thức yêu cầu loại bỏ các policy exchange federation xung đột trong thời gian chuyển.

### Bước A4 — Xác nhận links đã chạy; chưa chuyển producer

~~~bash
rabbitmqadmin --host green federation list_all_links
~~~

Yêu cầu:

- Các links đúng nguồn Blue, đúng vhost/queue và trạng thái `running`.
- Green kết nối TLS/AMQPS và identity migration đúng ACL.
- Không có policy federation nhầm vào DLQ hoặc queue hệ thống không chủ đích.
- Quorum targets có members healthy và còn disk headroom.
- Queue depths của Blue/Green không bất ngờ tăng do tạo vòng lặp.

**Queue Federation cơ bản là pull-driven:** các queue Green sẽ nhận message từ queue Blue khi **consumer ở Green cần delivery** và queue local Green không có sẵn message để phục vụ. Chỉ thấy link `running` **không nghĩa mọi message đã tự được copy ngay sang Green**. Nếu cần dọn backlog ngay, dùng Shovel có chủ đích.

### Bước A5 — Chuyển consumer ứng dụng sang Green trước

1. Triển khai consumer bản tương thích schema cũ/mới và **idempotent**.
2. Dừng hoặc giảm old consumers trên Blue theo từng queue/traffic partition để tránh chia công việc ngoài kế hoạch.
3. Cập nhật AMQP URI, vhost, CA/TLS trust, permissions, topology declarations của consumer mới.
4. Start consumers trên Green, xem số consumers, ACK success rate, unacked và business commits.
5. Đối soát tập event IDs được Green xử lý với Blue outbox/accepted IDs.
6. Nếu queue local Green trống, Federation pull từ Blue; theo dõi source backlog giảm khi có work.
7. Giữ producer trên Blue trong bước này để đường publish **chỉ có một nguồn chủ động**, tránh dual-write không kiểm soát.

**Điều kiện dừng:** Nếu Green consumer liên tục trả `PRECONDITION_FAILED`, thiếu read permission, reject schema cũ hoặc bị stuck DB, **đừng chuyển producer**. Sửa và thử lại khi Green chưa tự nhận lưu lượng live mới.

### Bước A6 — Chuyển producer, có “write fence” rõ ràng

Mục tiêu: cuối bước này **không còn publisher mới nào ghi vào Blue**.

1. Quan sát Blue backlog, ACK rate, Green backlog, DLQ/parking và Federation status.
2. Với yêu cầu ordering nghiêm ngặt, **freeze producers** và thậm chí consumers Green cho tới khi backlog đã chuyển và có barrier theo sequence IDs.
3. Đợi Blue gần trống hoặc xử lý phần còn lại qua Shovel (Bước A7), đối soát các message đang `unacked`.
4. **Fencing**: chặn/stop tất cả writers Blue của dịch vụ được chuyển, xác minh không còn process cũ/connection có quyền write cho exchange của luồng này.
5. Đợi các outbox publishes của Blue nhận confirms hoặc đánh dấu `UNKNOWN` cho reconciliation; không tự bỏ event chưa rõ.
6. Đổi endpoint của producer sang Green, kiểm tra topology/routing, bật correlated confirms + mandatory returns.
7. Mở producers Green có kiểm soát; xác nhận vài synthetic events có business completion ở Green.
8. Quan sát một cửa sổ production traffic; chỉ rút Blue sau khi đã có quyết định go/no-go.

**Không thể dùng một nút đổi DNS duy nhất để đảm bảo tất cả producer connections đã chuyển**: connection pools, automatic connection recovery, retries, jobs còn chạy có thể tiếp tục gửi Blue. Cần ghi nhận và fence thực sự theo process/identity, nếu không sẽ có **split writers**.

### Bước A7 — Shovel phần backlog chưa giải phóng

Nếu Federation pull không theo kịp, có thể dùng **Shovel** để chủ động lấy message từ Blue và publish tới queue QQ tương ứng trên Green. Trong bài toán migration, chọn Shovel `ack-mode=on-confirm` để source được ACK sau khi destination xác nhận; đây là hành vi **at-least-once**, có thể duplicate.

Ví dụ runtime parameter mang tính **mẫu cấu hình** (chỉ áp dụng qua quản trị có secret handling, không chép URI/password thật vào tài liệu/CI logs):

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://BLUE_MIGRATION_USER:BLUE_SECRET@blue.internal/%2Forders",
  "src-queue": "inventory.orders.q",
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://GREEN_MIGRATION_USER:GREEN_SECRET@green.internal/%2Forders",
  "dest-queue": "inventory.orders.q",
  "ack-mode": "on-confirm",
  "src-prefetch-count": 200,
  "reconnect-delay": 5
}
~~~

Kích hoạt và theo dõi khi:

- Migration identity thực sự có quyền `read` Blue / `write` Green, TLS CA đúng.
- Green destination QQ đã khai báo và healthy.
- **Không** đồng thời để hai bridges copy cùng message một cách lặp lại ngoài kế hoạch; tách giai đoạn, theo dõi Federation/Queue Shovel.
- Có giới hạn throughput để không làm Green disk hoặc DB consumer quá tải.
- Đã thống nhất cách kiểm tra source ACK và destination confirmations.

Shovel đặt bằng Management UI/API hoặc `rabbitmqctl set_parameter -p /orders shovel MIGRATION_NAME JSON` khi tham số được chuyển vào tool một cách an toàn; **không nhúng secrets vào process arguments** trên máy chung. Khi đã xác nhận hết backlog và audit, gỡ Shovel theo đúng vhost/name đã tạo.

**Phải provision QQ đích trước khi tạo Shovel:** với cấu hình `dest-queue` mà queue không tồn tại, một số cấu hình Shovel AMQP 0-9-1 sẽ tự khai báo **durable classic queue** nếu không chỉ rõ `dest-queue-args`. Khi đó bridge có thể “chạy tốt” nhưng migration tạo sai type. Kiểm tra `rabbitmqctl list_queues ... type`/`quorum_status` ở Green trước và sau khi bật Shovel.

**Bẫy:** Shovel `on-confirm` không đồng nghĩa exactly-once. Nếu Green đã nhận và confirm, nhưng source ACK bị mất do connection break, event có thể redeliver từ Blue và xuất hiện **thêm lần nữa** ở Green. **EventId + idempotent consumer** là lớp bảo vệ cần thiết.

### Bước A8 — Hậu kiểm, bỏ links tạm, đóng Blue có điều kiện

Chỉ khi Blue không còn writers, source ready/unacked/retry/parking data đã được xử lý theo kế hoạch, business reconciliation PASS và Green ổn định:

~~~bash
# Xem lại links và những policy tạm; tên chính xác do runbook ghi nhận:
rabbitmqadmin --host green federation list_all_links
rabbitmqadmin --host green policies list

# Ví dụ xóa những chính sách ĐÚNG TÊN ĐÃ TẠO trên GREEN.
rabbitmqadmin --host green policies delete \
  --name cmq-qq-migration-blanket
rabbitmqadmin --host green policies delete \
  --name overrides.orders-policy
rabbitmqadmin --host green federation delete_upstream \
  --name cmq-qq-migration
~~~

Không chạy nhóm lệnh xóa này nếu vẫn còn queue cần Federation để nhận backlog, và không xóa policy business gốc. Bản chính thức có thể đặt tên override là `overrides.<policy_name>`; hãy **liệt kê trước khi xóa** vì naming thay đổi khi version/tool hoặc vhost khác.

Sau cửa sổ quan sát được duyệt, cô lập Blue, lưu audit/backup theo chính sách và decommission an toàn. Không xóa vhost/cluster Blue ngay chỉ vì **Green ACK rate tăng**; cần xác nhận **outstanding business events** đã có terminal outcomes.

### Tổng hợp checkpoints trong Blue–Green

| Cửa kiểm tra | Bằng chứng GO | Nếu FAIL |
| --- | --- | --- |
| A2 Green provision | QQ type, durable, 3 members, đủ majority, exchange/binding đúng | Dừng; không chuyển clients |
| A4 Federation | Links running, TLS/ACL đúng, không duplicate/vòng lặp | Dừng; sửa policies/URI |
| A5 Consumer cutover | Green ACK sau business commit, schema cũ được parse | Giữ producer Blue, sửa app |
| A6 Producer cutover | Blue writers đã fence, Green confirms/returns OK | Dừng producer mới, đối soát UNKNOWN |
| A7 Backlog migration | Blue ready/unacked về target, Green business IDs đầy đủ | Không xóa nguồn, tiếp tục đối soát |
| A8 Decommission | Green ổn định, SLO/alarms đạt, không còn old traffic | Duy trì Blue và bridge theo runbook |

## 8. Runbook B — Vhost mới trên cùng RabbitMQ cluster cũ

Nếu **chưa nâng cluster từ 3.13 lên 4.x**, nhưng có thể đổi client vhost, tạo một namespace mới cho quorum queues mà không cần dựng cluster thứ hai. Đây vẫn là migration dữ liệu/đường đi **giữa hai vhosts**, không phải đổi queue type trong cùng vhost.

~~~mermaid
flowchart LR
    subgraph Cluster["Một RabbitMQ cluster 3.13"]
        subgraph Old["Vhost /orders-legacy"]
            MCQ[("inventory.orders.q<br/>mirrored classic")]
        end
        subgraph New["Vhost /orders-green"]
            QQ[("inventory.orders.q<br/>quorum")]
        end
        MCQ -->|"Queue Federation<br/>hoặc Shovel"| QQ
    end
~~~

### 8.1. Tạo vhost đích và kiểm tra queue mặc định

Các commands sau chỉ minh họa cho một **lab**; phải tạo account, phân quyền hạn chế và kiểm tra source/dest vhost trước:

~~~bash
# Chạy trên cluster vẫn hỗ trợ MCQ (ví dụ 3.13).
rabbitmqctl add_vhost /orders-green \
  --default-queue-type quorum

# Kiểm tra vhost mới và cập nhật permissions ở bước provisioning riêng.
rabbitmqctl list_vhosts name
rabbitmqctl list_queues -p /orders-green \
  name type durable messages_ready messages_unacknowledged
~~~

**Default queue type** chỉ áp dụng cho queue **được tạo mới** mà client không khai báo một type tường minh. Nó **không sửa** queue nào đã tồn tại, không tự biến `x-queue-type=classic` hardcoded trong client thành QQ. Nếu cần giữ queue reply/temporary classic, tạo chúng theo đúng loại thích hợp.

### 8.2. Federation upstream nội bộ

RabbitMQ hỗ trợ URI `amqp:///OLD_VHOST` cho Federation **trên cùng cluster** (không hostname), không yêu cầu credentials trong URI vì chỉ hoạt động nội bộ cùng cluster:

~~~bash
# Mẫu ví dụ vhost name không có dấu slash; điều chỉnh URI encoding thật.
rabbitmqctl set_parameter -p /orders-green \
  federation-upstream quorum-migration-upstream \
  '{"uri":"amqp:///orders-legacy"}'
~~~

Trước đó phải bật plugin Federation ở cluster và tạo policy áp dụng đúng các queues đích; không tự bật **cả exchange và queue federation** cùng lúc cho luồng này:

~~~bash
# Ví dụ chỉ áp dụng cho queue đang migrate.
rabbitmqctl set_policy -p /orders-green \
  migration-inventory '^inventory\.orders\.q$' \
  '{"federation-upstream":"quorum-migration-upstream"}' \
  --apply-to queues
~~~

**Điểm cần hiểu:** nguồn `/orders-legacy` và đích `/orders-green` có thể chứa queue **cùng tên** vì vhost là namespace độc lập. Chỉ việc consumer đổi URI sang đích không bảo đảm old backlog đã chuyển hoặc old producers đã ngừng.

### 8.3. Trình tự chuyển vhost

1. Provision definitions ở `/orders-green`, xóa policy keys legacy trong bản definitions đích, khai báo QQ durable đúng membership.
2. Xác minh TLS/ACL ở vhost mới, queue types và bindings, Federation link status.
3. Đưa consumers sang Green vhost và kiểm tra ứng dụng nhận event cũ đúng schema.
4. Theo dõi source backlog/retry/DLQ, chuẩn bị freeze writers khi cần ordering.
5. Ngừng/fence producers ở vhost cũ, chuyển endpoint sang Green vhost.
6. Nếu còn backlog, dùng Shovel source `/orders-legacy` → `/orders-green` có `ack-mode=on-confirm`.
7. Đối soát confirmed event IDs và durable outcomes, giám sát một cửa sổ ổn định.
8. Sau phê duyệt, gỡ Federation/Shovel policies tạm và ngừng sử dụng vhost cũ.

**Giới hạn:** hai vhosts vẫn dùng **chung CPU, disk, network và failure domain của cùng cluster**. Cách B **không** tạo một đường upgrade 3.13 → 4.x không gián đoạn một cách tự động; sau khi chuyển hết MCQ vẫn phải lập kế hoạch **nâng cấp RabbitMQ**, kiểm tra compatibility/feature flags/upgrade path riêng.

## 9. Runbook C — In-place cùng vhost và tên queue (có downtime)

Đây là phương án **cuối cùng** khi không thể đổi cluster/vhost/queue name ở ứng dụng và có thể dừng producers + consumers trong một cửa sổ rõ ràng.

### 9.1. Nguyên tắc data-safety

Để đổi queue `inventory.orders.q` từ classic sang quorum **cùng tên**, bắt buộc queue cũ không còn tồn tại tại thời điểm declare queue mới. Vì vậy phải **có một nơi lưu dữ liệu tạm an toàn**, không xóa old queue trước khi toàn bộ backlog đã được chuyển/kiểm chứng.

~~~mermaid
flowchart LR
    OLD[("inventory.orders.q<br/>MCQ, source")]
    TMP[("inventory.orders.migration.temp.q<br/>durable staging")]
    NEW[("inventory.orders.q<br/>QQ sau recreate")]
    OLD -->|"Shovel ACK on dest confirm"| TMP
    TMP -->|"Shovel ACK on dest confirm"| NEW
    OLD -. "Chỉ delete khi source sạch<br/>và đã xác nhận staging" .-> NEW
~~~

### 9.2. Các pha với điểm dừng kiểm soát

| Pha | Việc làm | Điều kiện mới được đi tiếp |
| --- | --- | --- |
| C0 | Tắt/khóa publishers và consumers của queue trong phạm vi di chuyển | Không có connections tiếp tục ghi/consume vào old queue |
| C1 | Đợi unacked cũ kết thúc hoặc được requeue khi đóng consumer connections | Có trạng thái nguồn có thể đối soát |
| C2 | Provision temp **durable queue**; dùng Shovel `on-confirm` chuyển old → temp | Source ready/unacked về 0, temp confirmed và có audit IDs |
| C3 | **Thủ công xác nhận** backup/audit temp; khóa các thay đổi topology | Có sign-off trước destructive step |
| C4 | Delete **chỉ old queue đã staging xong**; declare QQ cùng tên và bindings | Type=quorum, members healthy, routing đúng |
| C5 | Shovel temp → new QQ; đối soát eventId và counts/duplicates | Temp trống theo định nghĩa, QQ đã nhận đủ |
| C6 | Bật consumer theo quy tắc ordering; rồi producers theo cutover plan | Business commit/ACK/latency đạt |
| C7 | Chỉ xóa temp/migration tools sau cửa sổ rollback và audit | Không còn pending/unknown events |

**Không đưa một lệnh `rabbitmqctl delete_queue` copy-paste trong tutorial để chạy production.** Đó là thao tác destructive, cần operator có quyền, change request, readiness gate và xác nhận **đúng vhost, đúng queue, đúng số message và đúng thời điểm**.

### 9.3. Cách dùng Shovel để chuyển tạm

Giao diện runtime parameters mẫu cho nguồn/đích cùng cluster, khác queue name:

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqp:///orders-legacy",
  "src-queue": "inventory.orders.q",
  "dest-protocol": "amqp091",
  "dest-uri": "amqp:///orders-legacy",
  "dest-queue": "inventory.orders.migration.temp.q",
  "ack-mode": "on-confirm",
  "src-prefetch-count": 200
}
~~~

Đây là **mẫu cấu hình**, không phải file thực tế: tên vhost `orders-legacy` là ví dụ của bài; nếu vhost của bạn là `/orders` phải percent-encode path trong URI AMQP đúng chuẩn và chọn đúng `-p` khi tạo Shovel.

Sau khi temp đủ và old đã được xác minh an toàn, mới có thể recreate queue cùng tên dưới dạng QQ. Lúc này Shovel thứ hai dùng `src-queue=inventory.orders.migration.temp.q` và `dest-queue=inventory.orders.q`.

### 9.4. Cửa sổ downtime và giới hạn rollback

**Rollback đơn giản nhất là trước C4**, khi MCQ source vẫn tồn tại: có thể dừng bridge và cho ứng dụng cũ xử lý lại sau khi xác định outstanding state. Nhưng khi đã xóa MCQ và khai báo QQ cùng tên, rollback **không** còn là “đổi code back”:

- Có thể đã có message ở QQ hoặc consumer đã commit business effects.
- Muốn quay lại MCQ cần **một migration ngược**, tạo queue mới/tạm, bảo vệ event IDs và chạy lại quá trình đối soát.
- RabbitMQ 4.x không còn hỗ trợ MCQ: không thể “bật lại mirroring” chỉ bằng rollback binary ở ứng dụng.
- Dữ liệu tạm và audit phải được giữ đủ lâu để có thể phục hồi.

**Phương án C không lý tưởng cho tải 24/7** với nhiều publishers độc lập hoặc schema/backlog lớn. Nếu không thể fence mọi writer, nên trở lại thiết kế blue–green với versioned queue names/vhosts và idempotency.

## 10. Shovel và Queue Federation không phải hai tên cho cùng một hành động

| Khía cạnh | Queue Federation | Shovel |
| --- | --- | --- |
| Mục đích trong migration | Green consumers lấy backlog từ Blue theo nhu cầu | **Chủ động chuyển** message còn tồn sang QQ đích |
| Khi nào message được chuyển? | Phụ thuộc downstream consumers/local queue trạng thái | Worker consume từ source rồi republish destination |
| Hướng | Upstream → downstream theo queue federation | Từ endpoint source → endpoint destination theo config |
| Xác nhận | Có quản lý transfer/ACK trên federation link | `on-confirm` xác nhận target trước khi ACK source |
| Tác động tới order | Có thể interleave với new Green messages | Có thể interleave khi source/destination cùng nhận live traffic |
| Cửa sổ duplicate | Có, do lỗi/ACK, topology và việc đổi writers | Có, rõ khi destination confirm thành công nhưng source ACK mất |
| Khi nào cleanup | Khi mọi source cũ đã ngừng và không cần pull nữa | Khi backlog nguồn hoàn tất và audit PASS |
| Lỗi cấu hình thường gặp | Policies quá rộng, source URI/vhost sai, link không running | Chọn sai src/dest queue, `ack-mode` không đủ an toàn |

**Không coi “Federation link running” hoặc “Shovel status running” là đã có business success**. Chỉ chứng minh bridge còn hoạt động. Muốn đánh giá migration **không mất event** cần thêm reconciliation theo event IDs và downstream durable completion.

### 10.1. Các nguy cơ khi chạy bridge đồng thời

1. **Hai đường tới cùng đích:** queue federation + Shovel + producers Green cùng gửi message có thể tạo duplicate.
2. **Đổi order:** hai bridges có throughput/latency khác nhau, message đến Green lệch thứ tự.
3. **Chuyển sai vhost:** URI mặc định `/` thay vì `/orders`; message tưởng thành công nhưng vào resource khác.
4. **Source ACK trước dest confirm:** chọn ack mode không phù hợp khiến mất message khi Green lỗi.
5. **Không tính DLQ/retry:** source main queue rỗng nhưng business events vẫn ở delayed retry queue.
6. **Nhiều consumers Blue/Green:** phân chia processing giữa hai versions, khó giải thích khi schema/side effects không tương thích.

Đối sách: mỗi thời điểm biết rõ **ai là owner của queue/writer**, có inventory event IDs, dùng destination confirms, tách các phase và ghi “barrier event”/timestamp khi đổi nguồn. Đối với strict FIFO, dừng streams trước khi switch và kiểm chứng completion theo sequence.

### 10.2. Con số “backlog đã chuyển” không nên chỉ dựa vào `messages_ready`

~~~text
Blue before:
  messages_ready           = 50,000
  messages_unacknowledged  =    200

Blue after:
  messages_ready           =      0
  messages_unacknowledged  =      0

Green:
  messages_ready           = 30,000
  messages_unacknowledged  =  3,000
  business_committed       = 17,000
~~~

Có thể **đúng** nếu 50.200 messages được chuyển/consume và có consumer Green xử lý song song; nhưng chưa chắc đúng nếu một phần bị expired/DLX/drop hoặc duplicate. Để xác minh, phải:

- Chốt source set từ publisher confirmed IDs/outbox.
- Xác nhận **mỗi ID** có ở Green pending hoặc completed/parked/terminal theo chính sách.
- Phân biệt duplicate deliveries (cho phép) với **duplicate business effects** (không cho phép).
- Xem thêm retry/DLQ và các source queues khác.
- Chỉ đánh dấu hoàn tất khi bất kỳ missing/unknown IDs nào đã có giải trình.

## 11. Java Client: tạo quorum queue mới và kiểm tra publisher confirm

Trong thực tế nên provision topology qua IaC/`rabbitmqadmin` với quyền riêng. Hai ví dụ Java dưới đây dùng **queue mới dành cho lab**, không đụng vào MCQ production. Mục tiêu là cho thấy sự khác biệt giữa **declaration type** và **dữ liệu phải chuyển**, đồng thời kiểm tra broker xác nhận publish đúng đích.

### 11.1. Điều kiện chạy lab

Giả định:

~~~text
Java                  : 17+
RabbitMQ cluster      : 3 nodes đã join thật
Virtual host          : /migration-lab
Exchange              : orders.migration.x (direct)
Quorum queue          : inventory.orders.quorum.q (durable)
Routing key           : order.created
Environment variables : RMQ_PROVISION_URI, RMQ_PUBLISH_URI
~~~

Trong Maven:

~~~xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <version>5.28.0</version>
</dependency>
~~~

**Không dùng version trong snippet như lời khẳng định đó là release mới nhất.** Hãy chọn phiên bản Java Client được BOM/team bảo mật phê duyệt, xác minh compatibility với RabbitMQ và thư viện đang chạy. Nếu production Spring Boot đã quản lý version của client, để BOM quản lý thay vì hardcode một version khác.

### 11.2. Provisioner: khai báo queue có type tường minh

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.Map;

public final class QuorumMigrationLabTopology {
    static final String EXCHANGE = "orders.migration.x";
    static final String QUEUE = "inventory.orders.quorum.q";
    static final String KEY = "order.created";

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_PROVISION_URI");
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        if (uri.startsWith("amqps://")) {
            factory.enableHostnameVerification();
        }

        try (Connection connection =
                 factory.newConnection("qq-provisioner");
             Channel ch = connection.createChannel()) {

            ch.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);

            ch.queueDeclare(
                QUEUE,
                true,  // durable: quorum bắt buộc
                false, // không exclusive
                false, // không auto-delete
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3));

            ch.queueBind(QUEUE, EXCHANGE, KEY);
            System.out.printf(
                "Declared %s, exchange %s, key %s%n",
                QUEUE, EXCHANGE, KEY);
        }
    }
}
~~~

**Ràng buộc:**

- `x-quorum-initial-group-size=3` là **yêu cầu ban đầu**, không chứng minh cả ba members đã được tạo và sẵn sàng. Phải đọc `quorum_status`.
- Nếu tên queue đã tồn tại ở type classic, `queueDeclare` với `quorum` **không chuyển dữ liệu**, mà gây lỗi declaration equivalence.
- Nếu cluster lab chỉ một node, không thể tuyên bố có HA ba members dù queue được tạo với tên “quorum”.
- Không chạy provisioner với account app runtime nếu đã tách quyền `configure`.
- Cấu hình TTL, DLX/parking, delivery-limit, max-length có thể được thêm bằng policy **đã review** thay vì nhồi mọi argument vào code. Không sao chép legacy `ha-mode`.

### 11.3. Producer: nhận confirm và kiểm tra mandatory return

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

public final class QuorumMigrationLabPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RMQ_PUBLISH_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Missing RMQ_PUBLISH_URI");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        f.setConnectionTimeout(5_000);
        if (uri.startsWith("amqps://")) {
            f.enableHostnameVerification();
        }

        String eventId = UUID.randomUUID().toString();
        long occurredAtMs = System.currentTimeMillis();
        String bodyJson = """
            {"eventId":"%s","kind":"migration-canary",
             "occurredAtEpochMs":%d,"safe":true}
            """.formatted(eventId, occurredAtMs);

        AtomicReference<String> returned =
            new AtomicReference<>();

        try (Connection connection =
                 f.newConnection("qq-migration-publisher");
             Channel ch = connection.createChannel()) {

            ch.confirmSelect();
            ch.addReturnListener(message ->
                returned.set(message.getReplyText()));

            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .correlationId(eventId)
                    .timestamp(Date.from(
                        Instant.ofEpochMilli(occurredAtMs)))
                    .contentType("application/json")
                    .deliveryMode(2) // persistent
                    .headers(Map.of(
                        "app-event-occurred-at-ms",
                        occurredAtMs,
                        "schema-version", 1))
                    .build();

            ch.basicPublish(
                QuorumMigrationLabTopology.EXCHANGE,
                QuorumMigrationLabTopology.KEY,
                true,  // mandatory = return khi không route
                props, bodyJson.getBytes(StandardCharsets.UTF_8));

            ch.waitForConfirmsOrDie(10_000);
            if (returned.get() != null) {
                throw new IllegalStateException(
                    "Unroutable event: " + returned.get());
            }
            System.out.printf(
                "Broker confirmed eventId=%s%n", eventId);
        }
    }
}
~~~

**Điều kiện PASS:** confirm ACK **và** không có mandatory return. Một publish unroutable vẫn có thể được broker confirm ACK ở exchange; nếu không kiểm tra return, có thể báo xanh giả.

**Giới hạn:** đoạn code **không** minh họa outbox durability khi producer chết trước khi nhận confirm. Khi timeout, outcome có thể là `UNKNOWN`: broker có thể đã accept event nhưng ACK bị mất. Trong hệ thống thật, giữ `eventId` gốc và retry có kiểm soát, consumer idempotent; không tạo UUID mới cho cùng business event mỗi lần retry.

### 11.4. Smoke test không được làm mất business message

Đừng dùng consumer test đọc trộm `inventory.orders.quorum.q` khi có consumer nghiệp vụ thật. Tạo một **quorum canary queue** riêng, bind một routing key khác hoặc sử dụng sandbox entity **được phê duyệt**. Kiểm tra:

1. RabbitMQ node/cluster ready, quorum members majority healthy.
2. Producer canary nhận confirm ACK, không return.
3. Canary consumer nhận đúng `eventId`, `contentType`, timestamp, bytes; manual ACK **sau verify**.
4. Với **business synthetic** chạy trên luồng thật, downstream DB đã commit idempotently và có row theo `eventId`.
5. Không có DLQ/parking/error spikes và các alarm không mong đợi.

Canary client thuần chỉ chứng minh **giao thức gửi–nhận**, không chứng minh business side effect. Nếu hệ thống dùng schema registry/JSON converter, có thêm test dùng **cùng serializer** thật.

## 12. Spring AMQP: chuyển topology và container semantics

### 12.1. Khai báo cấu hình đích bằng Declarables

Ví dụ Spring Boot/Spring AMQP. **Không chạy trên vhost còn MCQ cùng tên**; dùng namespace/queue mới hoặc vhost Green:

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QuorumMigrationTopology {
    @Bean
    public Declarables ordersMigrationResources() {
        DirectExchange exchange =
            new DirectExchange(
                "orders.migration.x", true, false);

        Queue quorum = QueueBuilder
            .durable("inventory.orders.quorum.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-quorum-initial-group-size", 3)
            .build();

        return new Declarables(
            exchange,
            quorum,
            BindingBuilder.bind(quorum)
                .to(exchange).with("order.created"));
    }
}
~~~

**Tương tác auto-declare:** `RabbitAdmin` có thể khai báo `Declarables` khi app startup. Nếu ứng dụng đã được cấp permissions chỉ `read/write`, việc auto-declare sẽ bị từ chối; hãy **provision trong pipeline riêng** hoặc cấu hình phù hợp, không tăng quyền app lên admin chỉ để hết lỗi.

Nếu chạy code trên Green đã import definitions, tham số queue declaration phải **tương đương** với queue có sẵn; khác `durable`, queue type hay những arguments kiểm tra tương đương có thể trả `PRECONDITION_FAILED`. Không sửa queue hiện hữu bằng cách xóa nó nếu đang có backlog.

### 12.2. Cấu hình Spring listener cho QQ

~~~yaml
spring:
  rabbitmq:
    # URI/host/vhost và credentials được cấp qua secret manager.
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 200
        concurrency: 2
        max-concurrency: 8
        default-requeue-rejected: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

**Phân biệt:** `acknowledge-mode: auto` của Spring container là **ACK sau khi listener thành công**; nó khác AMQP `autoAck=true`, nơi message được coi là đã xử lý ngay khi broker gửi delivery. Với QQ dùng manual ACK hoặc Spring AUTO ack sau business commit.

Với `default-requeue-rejected: false`, phải có **DLX/parking** an toàn cho failure path; nếu không có DLX hợp lệ, message có thể bị drop khi reject. Đừng thay đổi retry/error-handler chỉ để migration “không còn redelivery”.

### 12.3. Consumer idempotent dùng DB transaction

~~~java
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class IdempotentInventoryMigrationListener {
    private final InventoryIdempotentService service;

    public IdempotentInventoryMigrationListener(
            InventoryIdempotentService service) {
        this.service = service;
    }

    @RabbitListener(queues = "inventory.orders.quorum.q")
    public void onMessage(Message message) throws IOException {
        String eventId =
            message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException(
                "Missing eventId");
        }

        // Service là một Spring bean KHÁC; transaction phải commit
        // trước khi method return, không chạy async sau listener.
        service.applyOnce(eventId, message.getBody());
        // Spring AUTO ACK sau listener return thành công.
    }
}
~~~

~~~java
public interface InventoryIdempotentService {
    /**
     * Trong MỘT transaction bền vững:
     * - unique constraint trên eventId
     * - nếu chưa xử lý: apply business effect, commit
     * - nếu đã xử lý: return mà không apply lại side effect
     * - throw khi transaction thất bại
     */
    void applyOnce(String eventId, byte[] payload);
}
~~~

Ví dụ bảng PostgreSQL làm idempotency ledger:

~~~sql
CREATE TABLE IF NOT EXISTS processed_migration_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Một implementation thực phải đặt **insert unique + business side effect trong cùng DB transaction**. Không dùng `ConcurrentHashMap`/in-memory set để dedup khi có nhiều pods/restarts, và không ghi “processed” ở DB trước khi business effect được commit nếu hai thao tác khác transaction.

**Cửa sổ duplicate:** Khi Green consumer đã commit DB nhưng connection chết trước ACK, broker redeliver; khi Shovel đích đã confirm nhưng nguồn mất ACK, event lại chuyển; hoặc khi producers retry trạng thái `UNKNOWN`. Idempotency theo **business eventId ổn định** giúp chỉ có một side effect dù số deliveries có thể lớn hơn một.

### 12.4. Publisher Spring dùng confirms và returned messages

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public final class MigrationEventPublisher {
    private final RabbitTemplate template;

    public MigrationEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    // Chỉ minh họa một event; production cần durable outbox
    // và bounded asynchronous confirms cho throughput cao.
    public void publish(String eventId, String bodyJson)
            throws Exception {

        CorrelationData correlation =
            new CorrelationData(eventId);

        template.convertAndSend(
            "orders.migration.x",
            "order.created",
            bodyJson,
            msg -> {
                msg.getMessageProperties()
                    .setMessageId(eventId);
                msg.getMessageProperties()
                    .setContentType("application/json");
                msg.getMessageProperties().setDeliveryMode(
                    org.springframework.amqp.core
                        .MessageDeliveryMode.PERSISTENT);
                return msg;
            },
            correlation);

        var result = correlation.getFuture()
            .get(10, TimeUnit.SECONDS);
        if (!result.isAck()) {
            throw new IllegalStateException(
                "NACK: " + result.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable event: " + eventId);
        }
    }
}
~~~

**Chú ý converter:** Với Spring `convertAndSend(String)`, message conversion thực tế phụ thuộc `MessageConverter` đã cấu hình. Nếu hệ thống có yêu cầu JSON/schema nghiêm ngặt, dùng converter Jackson/protocol phù hợp hoặc publish chính xác bytes theo hợp đồng, test cả consumer cũ và mới. Đừng coi `contentType=application/json` là chứng minh payload hợp lệ.

### 12.5. Không thay đổi tham số “cho đẹp throughput”

Không tắt confirms, đổi consumer sang protocol auto-ACK, bỏ DLX, drop message hoặc tăng prefetch đến mức không giới hạn chỉ vì migration benchmark chậm. QQ có Raft replication nên throughput/disk/latency khác MCQ; cần so sánh **cùng độ an toàn dữ liệu** (persistent + confirms + ACK sau commit) và test với message size/traffic thật.

## 13. Dung lượng, replication và hiệu năng trong cửa sổ chuyển

### 13.1. Quorum không chỉ lưu payload thêm ba lần

Đặt:

- `λ`: ingress vào **một queue** (messages/s).
- `S`: trung bình bytes/message **sau serialization + headers/properties**.
- `T`: số giây tối đa consumer/bridge có thể tạm ngừng.
- `R`: số QQ members thật của queue (ví dụ `R=3`).
- `K_storage`: hệ số WAL/index/log/compaction/metadata đo từ workload tương ứng.
- `U_target`: tỷ lệ volume tối đa cho phép sử dụng ở peak.

Backlog lý tưởng với consumer hoàn toàn không ACK:

\[
N_{\mathrm{backlog}} \approx \lambda \times T
\]

Logical bytes:

\[
B_{\mathrm{logical}} \approx \lambda\times T\times S
\]

Raw replicated bytes across members:

\[
B_{\mathrm{raw}} \approx B_{\mathrm{logical}}\times R
\]

Provisioned capacity cần tính **per-node theo members**, không chia trung bình bừa bãi:

\[
C_{\mathrm{node}} \gtrsim
\frac{B_{\mathrm{raw,node}}\times K_{\mathrm{storage}}}
{U_{\mathrm{target}}}
\]

**Ví dụ minh họa** một queue đi qua cutover:

~~~text
Ingress                         200 messages/s
Body trung bình                   2 KiB = 2048 B
Headers/properties trung bình       256 B
S_effective                      2304 B/message
Consumer bị dừng                90 phút = 5400 giây
Quorum replicas                 3 trên nodes A/B/C
K_storage                       1,30 (GIẢ ĐỊNH LAB)
U_target                        0,70 (70%)

Backlog                         200 × 5400 = 1.080.000 messages
Logical data                    1.080.000 × 2304
                                = 2.488.320.000 B ≈ 2,49 GB
Raw cluster                     2,49 × 3 ≈ 7,46 GB
Raw per node                    ≈ 2,49 GB
Operational footprint per node  ≈ 2,49 × 1,30 = 3,23 GB
Provisioned for this queue only ≈ 3,23 / 0,70 = 4,62 GB/node
~~~

**Không hiểu 4,62 GB là volume production đủ:** còn baseline OS/broker, những quorum queues khác, retry/DLQ/parking, WAL backlog, snapshots, disk alarms và yêu cầu recovery/catch-up. Trong giai đoạn blue–green, cần tính disk **cả Blue và Green** đồng thời. Nếu ứng dụng dual-publish hoặc bridge sao chép message một thời gian, physical data có thể tăng trước khi giảm.

### 13.2. Member placement và hotspot

Một cluster Green có năm nodes nhưng mỗi QQ ba members **không** có nghĩa mỗi node giữ `3/5` bản của mọi queue. Khi import nhiều queues từ một Management connection trên node A, node ấy có thể được chọn làm member của rất nhiều queues; `queue-leader-locator=balanced` chỉ ảnh hưởng leader placement, không tự đảm bảo phân bố member data đều.

~~~bash
# Chạy trên GREEN để xác minh phân bố thực:
rabbitmq-diagnostics cluster_status
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers
rabbitmq-queues quorum_status -p /orders inventory.orders.q
~~~

Trước cutover, tìm node có disk free thấp nhất, disk IOPS cao nhất và các queue leaders/members dồn. Cân nhắc répart membership, tạo queues thông qua nhiều target nodes hoặc quản lý membership theo runbook RabbitMQ; không tự kill leader khi queue đang có backlog critical.

### 13.3. Thời gian drain backlog có producer vẫn chạy

Nếu consumer Green ACK thành công `μ_ack` messages/s, producer tiếp tục gửi `λ_new` messages/s, backlog `B_0`:

\[
T_{\mathrm{drain}} \approx
\frac{B_0}{\mu_{\mathrm{ack}}-\lambda_{\mathrm{new}}}
\quad\text{chỉ khi}\quad
\mu_{\mathrm{ack}}>\lambda_{\mathrm{new}}
\]

Ví dụ `B_0=100.000`, consumer ACK `1.000/s`, producer mới gửi `600/s`:

~~~text
Net drain rate = 1000 - 600 = 400 messages/s
Theoretical drain time = 100000 / 400 = 250 s (4 phút 10 giây)
~~~

**Đây là mô hình đơn giản**, chưa tính bridge throughput, network failures, redelivery, poison messages, DB slowdowns hoặc time-sharing giữa federation và consumers Green. Trong Queue Federation, source messages chỉ chuyển khi link/consumer cần; actual transfer rate phải đo thực. Không tự chia `B_0/1000=100s` khi Green vẫn nhận messages mới.

### 13.4. Test áp lực trước khi mở production

| Giai đoạn | Workload | Điều đo |
| --- | --- | --- |
| Baseline Green | Publish persistent 1–2 KiB, xác nhận và consume ACK | Confirm P95/P99, ACK rate, leader/member disk |
| Soak | Load gần peak trong 30–60 phút | Backlog/IO/disk trend, memory, compaction |
| Burst | 3–5× load nền trong thời gian hữu hạn | Resource alarms, queue swell, TCP blocked |
| Drain | Dừng/restart consumer có kiểm soát | Backlog peak, net drain, duplicate |
| Link reconnect | Disconnect Queue Federation/Shovel trong lab | Outstanding IDs, reconnection, target confirms |
| Failover | Mất một QQ member trong cluster staging 3 nodes | Leader election, confirms, redelivery, catch-up |
| Incompatible payload | Một message schema cũ/poison | DLQ/parking, delivery-limit, no data drop |

Đo với **từng loại message size** và queue count thực tế; QQ với Raft WAL cần disk throughput/latency. Không kết luận throughput từ một classic queue nonpersistent trên single node rồi áp vào QQ 3 replicas.

## 14. Xác minh migration không mất event: business reconciliation

### 14.1. Mẫu số phải là event IDs, không phải publish attempts

Một source outbox event có thể publish 2–3 lần vì timeout, Shovel cũng có thể chuyển lại; broker counters thấy nhiều deliveries nhưng chỉ có **một business event**. Vì vậy định nghĩa:

~~~text
S = tập eventId duy nhất đã được Blue publisher-confirmed
G = tập eventId có durable Green business completion
P = tập eventId đang ở Green pending/retry/parking hợp lệ
F = tập eventId có terminal failure được phê duyệt
U = tập eventId đang UNKNOWN outcome cần tra soát

Điều kiện reconciliation khi kết thúc:
  S - (G union P union F) = empty
  U = empty hoặc có action-owner/deadline cụ thể

Nếu yêu cầu tất cả thành công sau drain:
  S = G  (theo eventId duy nhất, sau cutoff)
~~~

**Không tính** `messages_ready + messages_unacked` ở Blue = 0 là đủ. Đó chỉ là một bằng chứng trạng thái **tại thời điểm quan sát**; còn event đang delayed retry, DLQ, outbox chưa publish, pending Federation hoặc message bị TTL/drop.

### 14.2. Durable completion ledger

Một bảng minh họa để tra migration reconciliation:

~~~sql
CREATE TABLE migration_event_outcomes (
    event_id VARCHAR(128) PRIMARY KEY,
    source_cluster VARCHAR(32) NOT NULL,
    destination_cluster VARCHAR(32) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    outcome VARCHAR(32) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Đối với một migration có sự kiện quan trọng, bảng này cần nối với **business transaction/state thật**, không thay thế hoàn toàn bởi một bảng log tự ghi. Outcomes nên phân loại rõ:

| Outcome | Ý nghĩa |
| --- | --- |
| `PUBLISHED_CONFIRMED_BLUE` | Broker Blue đã confirm; chưa biết business success |
| `DELIVERED_GREEN` | Green đã giao; có thể redelivery |
| `COMPLETED` | Business transaction Green đã commit |
| `DUPLICATE_IGNORED` | EventId đã có completion bền vững |
| `RETRYING` | Event ở bounded retry path, chưa terminal |
| `PARKED` | Event được lưu trong parking queue hoặc status terminal đã phê duyệt |
| `UNKNOWN` | Producer/bridge timeout, chưa xác định outcome; bắt buộc đối soát |

**Không dùng `DELIVERED_GREEN` hoặc `ACK_ATTEMPTED` làm đồng nghĩa `COMPLETED`**. Consumer có thể ACK trước DB commit nếu cấu hình sai, hoặc đã commit rồi mất ACK và bị redeliver.

### 14.3. Đối chiếu payload và contract

Với canary transport, tính SHA-256 trước và sau bridge để so sánh **raw bytes** nếu không có transform. Với business messages, có thể có transform hợp lệ giữa schema versions nên xác minh **semantic fields**:

- `eventId` không đổi qua retries/migration.
- `orderId`, `tenantId`, `amount` hoặc business payload essential không bị đổi.
- `occurredAt` của event gốc giữ nguyên để E2E latency không bị reset.
- `contentType`, `schemaVersion`, trace headers theo contract.
- `deliveryMode=PERSISTENT` và destination quorum queue durable.
- Một eventId chỉ tạo một durable business effect.

**SHA-256 header không phải security signature**: nếu có khả năng sửa cả body lẫn hash thì vẫn có thể giả mạo. TLS/ACL và HMAC/chữ ký ứng dụng nếu cần bảo vệ integrity trước tác nhân có chủ đích.

### 14.4. Đếm số message có thể gây hiểu nhầm

Ví dụ:

~~~text
Blue source published IDs    = 100.000
Blue queued before           = 90.000
Already business completed   = 10.000
Green deliveries             = 91.200  (có 1.200 redeliveries)
Green newly committed IDs    = 90.000
Green duplicate ignored      = 1.200
Missing event IDs            = 0
~~~

Số deliveries **91.200** không có nghĩa 1.200 business events mới được tạo; **90.000 newly committed + 10.000 prior completed = 100.000 unique outcomes**. Nếu chỉ lấy publish_count trừ ACK_count mà không phân biệt duplicate/period, report có thể báo mất dữ liệu oan.

**Các mốc thời gian phải cùng scope:** đếm event IDs trước migration, trong migration và hậu migration đúng cutover watermark. Messages mới được producer Green phát **sau** nguồn `S` đã chốt không nên bị tính lẫn vào đối soát backlog Blue.

## 15. Quan sát cluster trong và sau migration

### 15.1. Broker và link metrics tối thiểu

RabbitMQ management/Prometheus plugins giúp quan sát:

| Nguồn | Chỉ số | Tại sao cần |
| --- | --- | --- |
| Blue broker | `messages_ready`, `messages_unacknowledged` | Source backlog đã rời queue chưa? |
| Blue broker | Publish, deliver, ACK/redelivery rates | Có writers cũ vẫn publish không? |
| Green broker | QQ ready/unacked, consumers, ACK rates | Queue mới có phục vụ clients không? |
| Green quorum | Leader/member status, majority, leader elections | Có đủ redundancy và failover? |
| Federation | Links `running`, connections, errors/reconnect | Green có còn lấy message Blue? |
| Shovel | Status, source/dest URI, reconnect, last error | Bridge có đang chuyển messages? |
| Node metrics | Disk free/limit, memory alarms, CPU, IO, network | Tránh cạn resource trong catch-up |
| Application | Business success/failure/duplicate counters | Không nhầm broker ACK với business commit |
| Outbox/ledger | Old unconfirmed, pending IDs, oldest outstanding age | Phát hiện event bị treo dù queue rỗng |

### 15.2. Prometheus plugin

~~~bash
# Chỉ với node Green/Blue lab đã được cấp quyền quản trị.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

Endpoint `/metrics` có aggregate metrics, `/metrics/detailed` có thể lọc queues/families theo workload. Những tên metric ví dụ cho detailed endpoint (kiểm tra version thực):

~~~promql
# Green QQ ready + unacked backlog nếu các metrics được scrape.
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="inventory.orders.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="inventory.orders.q"
}
~~~

~~~promql
# Tốc độ ACK của Green QQ trong 5 phút.
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/orders", queue="inventory.orders.q"
  }[5m])
)
~~~

**Phải tách `cluster=blue` và `cluster=green` trong Prometheus labels**. Hai clusters có thể cùng vhost/queue name; nếu một dashboard chỉ lọc `queue="inventory.orders.q"` rồi cộng tất cả, sẽ trộn backlog Blue/Green và cho kết quả không thể dùng trong cutover.

### 15.3. Chỉ số cảnh báo

- Blue **publish rate > 0 sau write fence**: còn producer cũ, không được xóa Blue.
- Green publisher confirms NACK/returns/UNKNOWN tăng: route/capacity có vấn đề.
- Green `messages_ready` tăng dài hạn hoặc `unacked` kẹt: consumer/DB/prefetch nghẽn.
- Quorum member thiếu hoặc lost majority: HA gate FAIL.
- Federation/Shovel link không `running` khi source còn backlog: migration stalled.
- Source oldest outstanding event age tăng vượt SLA: đã có event mắc kẹt.
- DLQ/parking tăng sau rollout: schema/retry policy không tương thích.
- Node disk-free thấp: cần dừng tăng ingress/migration, xử lý resource alarm.
- Business completion rate sụt hoặc duplicate business effect xuất hiện: NO-GO.

### 15.4. Đặt alert theo deadline, không chỉ queue rỗng

Một application SLO ví dụ:

> 99% `OrderCreated` đã được Blue broker-confirmed phải có Inventory DB commit trong 30 giây khi chạy bình thường, hoặc trong 15 phút sau cutover khi cho phép planned maintenance.

SLO migration cần ghi rõ **cutover window và allowance**. Không âm thầm đổi `occurredAt` thành thời điểm Green nhận message để histogram đẹp hơn; downtime migration là một phần độ trễ mà khách hàng trải nghiệm, trừ khi hợp đồng nghiệp vụ quy định khác.

Một event đã vào DLQ hoặc pending but no success sample vẫn phải được tính vào **outstanding/deadline miss**, không biến mất khỏi dashboard chỉ vì consumer dừng và histogram ngừng ghi.

## 16. Rollback, roll-forward và ranh giới không thể quay lại đơn giản

### 16.1. Rollback chỉ dễ trước khi Green nhận traffic mới

| Giai đoạn | Dữ liệu chủ yếu ở đâu? | Phương án khả dĩ | Cảnh báo |
| --- | --- | --- | --- |
| Chưa bật Federation | Blue MCQ; Green chỉ definitions/canary | Có thể ngừng kế hoạch, sửa Green | Không xóa Blue |
| Federation chạy, consumers mới xử lý một phần | Blue và Green; DB có một số completions | Dừng migration và đối soát; consumer Blue có thể quay lại khi schema cho phép | Đã có business effects ở Green, không reset IDs |
| Producers đã chuyển một phần sang Green | **Hai clusters có dữ liệu mới** | Cần fence cả writers, đối soát, có thể reverse bridge sau review | Đổi DNS về Blue **không** chuyển Green backlog về Blue |
| Blue writers đã fence, Green nhận toàn bộ writes | Green là nguồn phát sự kiện mới | Ưu tiên **roll-forward** sửa Green; rollback phải thiết kế data migration ngược | MCQ cũ chưa biết các events mới |
| Blue đã decommission | Chỉ Green/archives/ledger | Roll-forward/rebuild theo backup/outbox | Không có đường “switch back” tự động |

**Định nghĩa rollback point rõ ràng:** nơi an toàn nhất để dừng mà không tạo migration ngược phức tạp là **trước cutover producer**. Sau khi producer Green đã ghi dữ liệu mới, mọi rollback phải giải quyết **message tồn ở Green** và business effects đã commit.

### 16.2. Runbook cho trạng thái FAIL trước producer cutover

1. Dừng việc chuyển thêm consumers; giữ Blue producers hoạt động theo kế hoạch nếu an toàn.
2. Chặn các migration bridges gây duplicate/vòng lặp **sau khi xác định outstanding confirmations**.
3. Điều tra Green: queue type, membership, schema/DLX, DB failures, ACL/TLS, disk alarm.
4. Ghi tất cả eventIds đã được Green business-commit để consumer Blue idempotent không áp dụng lại.
5. Chỉ quay consumer về Blue khi ứng dụng cũ tương thích với event messages và đường retry/ACK còn an toàn.
6. Không xóa Green messages vừa nhận chỉ vì muốn “về như cũ”; chúng có thể chưa có business outcome.
7. Chạy lại preflight/canary và đối soát theo từng queue sau khi sửa.

### 16.3. Runbook khi Green đã có producer writes

Đây là **cutover có dữ liệu ở cả hai bên**, không được giải quyết bằng restart application:

~~~mermaid
flowchart TD
    FAIL["Green FAIL sau producer cutover"] --> FENCE["FENCE Blue + Green publishers<br/>ghi nhận outstanding confirms"]
    FENCE --> SNAP["Snapshot event ledger/queues,<br/>Green committed outcomes"]
    SNAP --> DEC{"Có thể sửa Green mà không mất SLO/data?"}
    DEC -->|Có| FW["Roll-forward:<br/>sửa Green, replay pending IDs"]
    DEC -->|Không| REV["Kế hoạch reverse migration có phê duyệt:<br/>đích tạm, Shovel/replay, idempotency"]
    FW --> VERIFY["Đối soát IDs + Canary + SLO"]
    REV --> VERIFY
~~~

**Bất biến:** không bao giờ xoá source/switch DNS khi chưa giải quyết trạng thái `UNKNOWN` của những publish chưa nhận confirm. Nếu Green publisher gửi thành công nhưng mất ACK, event đã nằm trong Green có thể được replay từ outbox; dùng lại **eventId gốc**.

### 16.4. Khôi phục từ lỗi migration bằng cách nào?

| Triệu chứng | Nguyên nhân khả dĩ | Hành động an toàn |
| --- | --- | --- |
| Green queue trả `PRECONDITION_FAILED` | App vẫn declare type classic/arguments legacy | Sửa declaration; không xóa QQ có dữ liệu |
| `ACCESS_REFUSED` ở Green | ACL/vhost/URI khác | Sửa quyền theo phạm vi, xác minh probe identity |
| Federation không `running` | Upstream unreachable, TLS/cert, policy/vhost mismatch | Kiểm tra link status và logs, chưa chuyển producers |
| Green không nhận message Blue | Queue federation pull-driven, local messages hoặc consumer chưa request | Kiểm tra consumer demand, queues, Shovel khi phù hợp |
| Shovel gửi duplicate | Source ACK mất sau destination confirm | Idempotent consumer, đối soát event IDs |
| Source queue giảm nhưng business completion không tăng | Event chuyển retry/DLQ, consume chưa commit | Kiểm tra tất cả destinations và durable outcomes |
| Quorum queue có 1 member | Initial group/member placement sai hoặc cluster thiếu nodes | Dừng cutover HA, sửa membership an toàn |
| Một node disk alarm | Quorum/WAL/bridge backlog quá lớn | Dừng tăng traffic, khôi phục headroom |
| Producer chuyển DNS nhưng old publish rate vẫn >0 | Connection pool/old pods/jobs chưa restart | Fence old writers và tra connection list |
| Consumer schema cũ không parse event mới | Rollout order/compatibility sai | Giữ message an toàn, triển khai compatible consumer trước |
| DLQ tăng đột biến | Delivery limit/overflow/retry behavior khác | Điều tra poison events, sửa policy có change control |
| Ordering đảo sau cutover | Two bridges/consumer interleaving | Dừng writes, dùng sequence barrier, reprocess idempotently |

### 16.5. Khi nào rollback binary là không đủ?

- Queue type đã đổi, app cũ hardcode `x-queue-type=classic` → không declare được QQ.
- App cũ không hiểu `schemaVersion` đã được producer Green publish.
- Events đã vào Green/retry/parking nhưng source Blue không có copy.
- DB đã commit một phần events do Green consumer xử lý.
- RabbitMQ cluster đã nâng lên 4.x, không còn khả năng tái kích hoạt MCQ replication.

Mọi rollback plan phải ghi rõ **kiểu migration ngược hoặc roll-forward** nếu rơi vào những trường hợp này. Không quảng cáo “rollback trong 30 giây” nếu vẫn phải chuyển hàng triệu messages và đối soát từng eventId.

## 17. Ma trận integration test cho migration

| ID | Kịch bản | Bằng chứng PASS/FAIL mong đợi |
| --- | --- | --- |
| M01 | MCQ 3.13 có mirroring policy `ha-mode` | Inventory nhận diện đúng policies legacy |
| M02 | Definitions export transform | Không còn `ha-*`, những queues cần replication đã chuyển type thành quorum |
| M03 | Source export có backlog | Metadata JSON **không** được coi là message backup |
| M04 | Green quorum declare | Queue `type=quorum`, durable, không exclusive/auto-delete |
| M05 | Green 3 members | `quorum_status` cho biết majority/membership đúng |
| M06 | Queue legacy `x-max-priority` | Mapping priority/version cụ thể được xác minh bằng test |
| M07 | `reject-publish-dlx` trên MCQ | Green không import sai; publisher xử lý NACK với `reject-publish` |
| M08 | Legacy global QoS | Per-consumer prefetch được thử với nhiều consumers |
| M09 | Legacy lazy queue argument | Không còn `x-queue-mode=lazy` trong QQ declaration |
| M10 | Queue durable false/exclusive | Không cố khai báo QQ không tương thích |
| M11 | Queue Federation link | `running`, TLS/ACL/source vhost đúng |
| M12 | Green consumers pull từ Blue | Old eventId được commit bên Green, không tạo effect trùng |
| M13 | Old consumers stop/requeue unacked | Unacked cũ được đối soát và không biến mất |
| M14 | Shovel `ack-mode=on-confirm` | Source ACK chỉ sau target confirm; duplicate được dedup |
| M15 | Bridge connection break | Reconnections không mất eventIds, duplicate hợp lệ |
| M16 | Producer Green chuyển endpoint | Mandatory returns/confirm NACK/UNKNOWN được xử lý |
| M17 | Old writer còn hoạt động | Write fence gate FAIL, chưa xoá Blue |
| M18 | Blue ready=0 nhưng retry queue chưa rỗng | Gate không báo hoàn tất khi còn pending business IDs |
| M19 | Synthetic canary transport | `messageId`, checksum, content type đúng, publisher confirm OK |
| M20 | Synthetic business outcome | DB commit theo eventId, exactly-once side effect qua idempotency |
| M21 | Poison message / delivery limit | DLX/parking đúng, không hot requeue loop hoặc silent drop |
| M22 | Burst/soak với persistent+confirms | Throughput/latency/disk phù hợp SLO và capacity |
| M23 | Mất một quorum member staging | Còn majority, failover/reconnect và catch-up theo RTO |
| M24 | Mất hai trong ba members staging | Không tuyên bố service available nếu không có majority |
| M25 | Green disk alarm staging | Publishers block/timeout được báo đúng và phục hồi có kiểm soát |
| M26 | Strict order cutover | Sequence barrier xác nhận old trước new theo phạm vi định nghĩa |
| M27 | Shadow/dual publish có chủ đích | Dedup và thống kê nguồn không double-count business event |
| M28 | Rollback trước producer switch | Blue còn đủ dữ liệu và có thể khôi phục application path |
| M29 | Rollback sau producer switch | Không chỉ đổi DNS; có reverse data plan/audit |
| M30 | Hậu kiểm và remove migration links | Không còn writers Blue, Federation/Shovel tạm đã gỡ đúng |

**Không chạy fault injection vào production khi thực hiện migration thật.** Các ca như M23–M25 phải kiểm thử trong staging hoặc môi trường được phê duyệt. Trong cutover production chủ yếu dùng read-only health, canary an toàn, observability và business reconciliation.

## 18. Checklist GO/NO-GO tại từng ranh giới

### Gate G0 — Trước khi triển khai Green

- [ ] Đã xác định RabbitMQ release của Blue/Green và đường upgrade được hỗ trợ.
- [ ] Kiểm kê toàn bộ MCQ có `ha-*` policies, source queue/dlq/retry, producers/consumers.
- [ ] Đã phân loại classic temporary queues **không nên** thành quorum.
- [ ] Đã chốt xử lý priority, global QoS, lazy, overflow, delivery-limit và DLX theo Green version.
- [ ] Đã ghi nhận backlog, event IDs, latency baseline, cluster nodes/disk alarms.
- [ ] Đã chuẩn bị idempotency, publisher confirms, consumer ACK sau commit.
- [ ] Đã có runbook ngừng/fence writers và rollback/roll-forward.

### Gate G1 — Trước khi bật Federation

- [ ] Green cluster/vhost/queue types/permissions/TLS và user secrets đã sẵn sàng.
- [ ] Green QQ leader/members, majority và node placement đạt HA SLO.
- [ ] Green disks/IOPS/network đủ cho replicated backlog và catch-up.
- [ ] Definitions đã loại `ha-*` và arguments cũ không tương thích.
- [ ] Canary publish/consume xác minh đúng exchange/binding/queue và payload.
- [ ] Chưa có queue Green xung đột hoặc dữ liệu Green bị bỏ sót.

### Gate G2 — Trước khi chuyển producer

- [ ] Consumers Green đọc schema cũ và commit idempotently.
- [ ] Federation/Shovel paths và retries/DLQ đã kiểm thử trong staging.
- [ ] Đã xác định owner/connection của **tất cả old writers**.
- [ ] Đã chốt freeze window hoặc business acceptance về out-of-order.
- [ ] Blue backlog đang giảm theo kế hoạch; các eventId pending có trace.
- [ ] Ready/unacked và oldest age có dashboard tách Blue/Green.

### Gate G3 — Trước khi xoá/đóng Blue

- [ ] Không còn producer/connection viết vào Blue theo observation window.
- [ ] Source ready và unacked đã về 0 **hoặc** mọi exception có outcome được audit.
- [ ] Các retry/DLQ/parking queues cũ đã di chuyển hoặc có kế hoạch vận hành rõ.
- [ ] Mọi confirmed event IDs trước cutoff có completion/pending/terminal được đối soát.
- [ ] Green publisher ACK/NACK/returns được giám sát; consumer commit đạt SLO.
- [ ] Quorum members healthy, no disk/memory alarms, backlog và P95/P99 đạt.
- [ ] Operators đã duyệt xóa Federation/Shovel tạm; không xoá policy business.
- [ ] Rollback boundary/post-migration recovery plan được lưu và bàn giao.

**Kết luận gate:** nếu có **UNKNOWN** chưa phân loại, source data chưa được đối soát, producer Blue chưa fence hoặc Green thiếu quorum majority, ghi **NO-GO**. Không ép trạng thái PASS bằng cách giảm scope test hoặc xóa dữ liệu.

## 19. Bài thực hành migration theo từng cấp

### Lab A — Kiểm kê mirrored classic queue và những thứ không tương thích

**Môi trường:** cluster **3.13 lab** có ba nodes, một MCQ đã được tạo bằng mirroring policy **chỉ dành cho lab**, vhost `/migration-lab`.

1. Ghi lại broker version, cluster members và `rabbitmq-diagnostics list_policies_with_classic_queue_mirroring`.
2. Dùng `rabbitmqctl list_queues -p /migration-lab`, xem type/durable, ready/unacked và arguments; ghi mirror policies.
3. Xác định một queue sử dụng `x-max-priority`, một queue có `reject-publish-dlx` và một queue có `x-queue-mode=lazy`.
4. Viết bảng “Giữ nguyên/loại bỏ/thiết kế lại” theo Green version cụ thể.
5. Ghi rõ những queue exclusive/auto-delete **không** chuyển sang quorum.
6. Xác định producer code nào vẫn `basicQos(...,true)` hoặc hardcode `x-queue-type=classic`.

**Tiêu chí đạt:** có inventory dựa trên **metadata hiện hữu**, không dựa vào tên queue hoặc số nodes; migration plan xử lý rõ các features cũ.

### Lab B — Migrate một queue bằng vhost khác trên cluster cũ

1. Trên cluster 3.13 lab, tạo vhost nguồn `/blue-lab` và đích `/green-lab`; queue nguồn MCQ, queue đích QQ.
2. Gửi 1.000 persistent events với `eventId` duy nhất, publisher confirms và mandatory returns.
3. Tạo Queue Federation từ Green vhost tới Blue, policy chỉ áp dụng cho queue test.
4. Start consumer idempotent trên Green, quan sát Blue queue depth giảm và Green business completion tăng.
5. Stop Blue producer có kiểm soát, xác nhận các event IDs chưa có outcome.
6. Nếu còn backlog, thử Shovel trong lab với `ack-mode=on-confirm`.
7. Đối soát 1.000 event IDs, thử lặp một eventId để xác minh idempotency.
8. Chỉ sau khi audit PASS, gỡ policy/upstream và tài nguyên test sở hữu.

**Tiêu chí đạt:** không có **missing event ID**; duplicate deliveries được nhận diện nhưng business effect chỉ một lần.

### Lab C — Thử blue–green 3.13 → 4.x bằng rabbitmqadmin v2

1. Dựng **hai clusters tách biệt** (không phải hai vhosts), Blue 3.13 và Green 4.x trong lab.
2. Kiểm tra CA/TLS, DNS/network route Green → Blue, users/permissions, plugins và stable feature flags Green.
3. Export Blue definitions với `prepare_for_quorum_queue_migration,drop_empty_policies`.
4. Review JSON export; xác minh messages không nằm trong JSON, giữ file chứa secrets an toàn.
5. Import Green, đọc `list_queues`/`quorum_status` xác nhận QQ membership/majority.
6. Tạo Queue Federation upstream/policies; kiểm tra `list_all_links` có trạng thái `running`.
7. Chuyển consumers Green trước, theo dõi business completion; sau đó freeze/đổi producers.
8. Xả backlog qua Federation/Shovel và đối soát per-event ID + retry/DLQ.
9. Chạy canary, đo confirm/ACK latency, disk free, P95/P99 và record GO/NO-GO.
10. Gỡ các migration policies/upstream theo tên đã ghi, không xóa Green business queues.

**Tiêu chí đạt:** Green 4.x phục vụ đúng traffic, dữ liệu còn nguyên, old producer write rate về 0, migration links có thể gỡ an toàn.

### Lab D — Thử race conditions và dữ liệu trùng lặp

1. Publish một eventId vào Blue, bridge chuyển sang Green.
2. Giả lập mất connection **sau khi Green đã accept** nhưng trước khi Blue ACK, chỉ trong lab.
3. Quan sát event có thể redeliver; consumer Green idempotent chỉ commit một effect.
4. Tạo một producer retry với cùng eventId khi confirm outcome `UNKNOWN`.
5. Kiểm tra số deliveries, duplicate counter và durable completion ledger.
6. Tạo một poison event để quan sát `delivery-limit`/DLX và parking; không drop thầm lặng.

**Tiêu chí đạt:** không nhầm **delivery trùng** với **business effect trùng**, và không reset eventId/occurredAt qua retry.

### Lab E — Ordering và strict cutover

1. Gửi events có `sequenceNumber` tăng từ 1 đến 1.000 cho **cùng một orderId**.
2. Trong lab, thử cho Green consumers hoạt động đồng thời với source/bridge và quan sát order dưới tải.
3. Thực hiện lại với **freeze producers**, ngừng consumers, di chuyển mọi source message theo một tuyến và xác nhận barrier.
4. Start Green consumer với concurrency/order semantics được thiết kế, xác minh sequence.
5. Ghi rõ có thể bảo toàn order **theo key** tới mức nào và khi redelivery xảy ra thì state machine xử lý ra sao.

**Tiêu chí đạt:** không tuyên bố global FIFO vô điều kiện với nhiều consumers, priorities hoặc nhiều bridges.

### Lab F — Failover và capacity

1. Dựng Green quorum ba members healthy, đo trạng thái `quorum_status`.
2. Bơm load bằng persistent messages + confirms, ghi disk IOPS/confirm P95/ACK throughput.
3. Dừng một node trong **staging lab**, kiểm tra majority/leader election/recovery.
4. Khôi phục node, quan sát replica catch-up, per-node disk và event IDs.
5. Thử backlog 10 phút và đo `T_drain` dưới ingress còn hoạt động.
6. Không xóa data directory/force-reset node để “chứng minh failover”.

**Tiêu chí đạt:** chịu lỗi theo RTO/RPO thiết kế, có recovery, không thiếu confirmed events và có disk headroom.

## 20. Các lỗi migration thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Upgrade Blue còn MCQ trực tiếp lên 4.x | Mirroring đã bị loại bỏ | Migrate queue/data trước hoặc dùng blue–green |
| Tưởng thay `x-queue-type` là convert queue | `PRECONDITION_FAILED`, không đổi storage | Tạo QQ mới/cutover dữ liệu |
| Import definitions rồi coi messages đã migrate | Green queue trống dù source vẫn backlog | Federation/Shovel + reconciliation |
| Giữ nguyên `ha-mode` trong Green | Không còn classic mirroring semantics | Transform/dọn policies |
| Mọi classic queue đều chuyển sang quorum | Queue reply/exclusive/temporary không tương thích | Phân loại theo SLA và durability |
| Copy `x-max-priority` sang QQ | Semantics khác hoặc argument không áp dụng | Test theo Green version, mapping rõ |
| Copy `reject-publish-dlx` | QQ không hỗ trợ overflow mode | `reject-publish` + NACK/parking strategy |
| Chạy global QoS với QQ | Không tương thích | Per-consumer prefetch + retest |
| Không chuẩn bị delivery limit/DLX | Poison message có thể drop/park khác MCQ | Bounded retry và parking |
| Một cluster có năm nodes nên cho rằng mọi QQ có năm members | Disk/HA sizing sai | `quorum_status` và placement theo queue |
| Cân leader rồi coi member placement cân | Node hotspot/disk đầy | Inspect member distribution |
| Cùng lúc bật queue+exchange Federation | Duplicate/vòng lặp routing | Chỉ bật bridge path đã thiết kế |
| Chỉ nhìn Federation link `running` | Link có thể chưa chuyển message nào | Xem backlog/ACK/business IDs |
| Shovel ACK source trước destination confirm | Có thể mất message khi Green lỗi | `ack-mode=on-confirm` |
| Cho old/new consumers cùng chạy không kiểm soát | Khó xác định side effects/schema/order | Chuyển theo ownership phases |
| Đổi DNS không fence old producer | Hai writers cùng hoạt động | Xem connections, enforce write fence |
| Chỉ kiểm tra `messages_ready=0` | Bỏ unacked/retry/DLQ | Outstanding IDs + toàn bộ queues |
| Dùng delivery count = business success count | Redelivery tạo số lượng giả | Dedup theo eventId sau DB commit |
| Reset `occurredAt` khi shovel/retry | E2E metrics giảm giả | Giữ timestamp event gốc |
| Xóa Blue ngay sau cutover | Mất backlog/đường rollback | Audit, observation window, signoff |
| Rollback app mà không migrate dữ liệu ngược | Green events không có ở Blue | Roll-forward hoặc reverse data migration |
| Thiếu headroom Green | Raft replication/WAL/catch-up kích hoạt alarm | Sizing per-node, load test |
| Dùng user admin cho migration scripts | Rủi ro quyền và lộ secrets | Separate identities, TLS, secret store |

## 21. Câu hỏi tự đánh giá

1. Tại sao mirrored classic queue trong RabbitMQ 3.13 không thể tiếp tục “mirrored” như cũ khi lên RabbitMQ 4.x?
2. Vì sao `x-queue-type=quorum` không chuyển một queue đã có data từ classic sang quorum?
3. Sự khác nhau giữa export definitions và chuyển backlog messages là gì?
4. Vai trò của `rabbitmqadmin v2` transformation `prepare_for_quorum_queue_migration` là gì?
5. Tại sao phải kiểm tra `ha-mode` và `ha-sync-mode` trong policies trước khi import Green?
6. Khi nào nên để một queue vẫn là classic non-replicated thay vì quorum?
7. Điều gì xảy ra nếu legacy client vẫn dùng global QoS prefetch trên QQ?
8. `reject-publish-dlx` được thay thế thế nào về ứng xử publisher?
9. Tại sao không còn chính xác khi nói “quorum queues hoàn toàn không hỗ trợ message priority”?
10. Khi nào Queue Federation pull messages từ Blue, và khi nào Shovel hữu ích hơn?
11. Vì sao một link `running` không chứng minh data đã chuyển hết?
12. Tại sao nên chuyển consumers Green trước producers trong runbook blue–green thông thường?
13. Khi nào phải freeze cả producers/consumers để tránh đảo thứ tự?
14. Tại sao `on-confirm` của Shovel vẫn có thể tạo duplicate?
15. Điều gì xảy ra khi DB consumer commit nhưng ACK tới broker bị mất?
16. Làm sao đối soát message IDs trong retry/DLQ và events chưa hoàn tất?
17. Trong cluster năm nodes, quorum queue ba members có cần năm copies trên disk không?
18. Một node Green chạm disk alarm có thể ảnh hưởng publishers ở các nodes khác như thế nào?
19. Khi nào có thể rollback đơn giản về Blue? Khi nào phải thiết kế migration dữ liệu ngược?
20. Vì sao không nên xóa old queue chỉ vì `messages_ready=0`?
21. Tại sao việc import một trăm QQ bằng cùng connection có thể làm member placement lệch?
22. Khi Green publisher đã gửi event v2 nhưng rollback consumer cũ, điều gì có thể xảy ra?

## 22. Tài liệu tham khảo chính thức

- [RabbitMQ 3.13 — Migrate Mirrored Classic Queues to Quorum Queues](https://www.rabbitmq.com/docs/3.13/migrate-mcq-to-qq): hướng chính thức cho MCQ policies, tính năng không tương thích, new vhost, Queue Federation/Shovel và in-place migration.
- [RabbitMQ — Migrating from Classic Mirrored Queues to Quorum Queues in 2025](https://www.rabbitmq.com/blog/2025/07/29/latest-benefits-of-rmq-and-migrating-to-qq-along-the-way): blue–green 3.13 → 4.x và `rabbitmqadmin v2` export/import/transform/policies.
- [RabbitMQ — Classic Queue Mirroring (3.13)](https://www.rabbitmq.com/docs/3.13/ha): cơ chế legacy, deprecation và giới hạn mirrors.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue trên RabbitMQ 4.x non-replicated và trường hợp sử dụng phù hợp.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, membership, majority, priority theo release, delivery limit, dead lettering và storage.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue type, declaration equivalence, durability/exclusive/auto-delete và hoạt động của consumers.
- [RabbitMQ — Queue Federation](https://www.rabbitmq.com/docs/federated-queues): nguồn/đích, upstream/policies, cách Green pull messages từ Blue.
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel): move/republish across clusters, dynamic shovels, ACK modes và monitoring.
- [RabbitMQ — Shovel Dynamic Parameters](https://www.rabbitmq.com/docs/shovel-dynamic): `src-queue`, `dest-queue`, `ack-mode` và xác thực AMQP endpoints.
- [RabbitMQ — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade): migration khi đổi cluster hoặc RabbitMQ versions.
- [RabbitMQ — Feature Flags](https://www.rabbitmq.com/docs/feature-flags): stable flags, version compatibility và upgrade prerequisites.
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/release-information/deprecated-features-list): `classic_queue_mirroring` removed 4.0 và các obsolete settings.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhost permissions, users, configure/write/read, least privilege.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): AMQPS, CA verification và client certificate auth.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnect, publisher unknown outcomes, duplicates/idempotency.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): broker publish confirm và consumer delivery/ACK là hai ranh giới khác nhau.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retry/parking routing và `x-death`.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk watermarks, publisher blocking và operational reserve.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): node/queue metrics, scrape families và dashboards.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `queueDeclare`, confirms/returns, manual ACK và connection recovery.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): topology với `Declarables`/`RabbitAdmin`.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener ACK modes, prefetch, error handlers và concurrency.

> **Ghi nhớ:** **MCQ 3.13 và QQ 4.x không thể đổi type trực tiếp**. Migration an toàn là: **kiểm kê policies/tính năng cũ → tạo quorum resources mới → kiểm tra majority/ACL/TLS → chuyển consumers → fence producers → chuyển backlog bằng Federation/Shovel có dest confirm → đối soát từng event ID và kết quả DB → quan sát SLO/alarms → chỉ sau đó ngừng Blue/gỡ migration links**. Giữ rollback/roll-forward được thiết kế trước, vì sau khi Green đã nhận message mới, đổi URI ngược về Blue **không tự đưa dữ liệu trở lại**.
