# Ranh giới giữa RabbitMQ Streams và một nền tảng Kafka

Một hệ thống có hàng triệu sự kiện `OrderCreated`, `OrderPaid`, `InventoryReserved` và `ShipmentDelivered` mỗi ngày có thể lưu nhật ký, phát lại dữ liệu và phục vụ nhiều nhóm đọc bằng **RabbitMQ Streams** hoặc **Apache Kafka**. Hai công nghệ ngày nay có nhiều điểm chung: append-only log, offsets, replication, batching, retention, replay, các consumer độc lập và xử lý theo partition. Chọn một trong hai chỉ bằng câu “RabbitMQ cho hàng đợi, Kafka cho streaming” là **không còn chính xác**.

Vấn đề kiến trúc thực sự là: **khi nào một RabbitMQ Stream đã đủ**, khi nào phải dùng **hệ sinh thái streaming của Kafka**, và khi nào nên **kết hợp RabbitMQ queues/streams với Kafka**? Câu trả lời phụ thuộc nhiều hơn vào **routing, retention, log compaction, tiered storage, xử lý trạng thái liên tục, CDC/connectors, giao thức tích hợp, vận hành và phạm vi bảo đảm giao dịch** hơn là bảng thông lượng quảng cáo.

Bài thuộc chương **Streams** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ qua exchange, queue, binding, routing và Java/Spring AMQP, cùng publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queues, giới hạn tải, bảo mật, vận hành cluster. Chủ đề hẹp của bài là **ranh giới giữa RabbitMQ Streams và một nền tảng Kafka**; phần so sánh classic/quorum queue chỉ được dùng khi nó làm rõ quyết định.

> **Nguyên tắc chọn:** Bắt đầu từ **yêu cầu dữ liệu và workflow**: cần replay bao lâu, cần log compaction/tiered storage không, các reader phải join/window/stateful ở đâu, có cần broker-side routing hay không, muốn giữ một broker hay vận hành một platform mới, và sự cố nào phải chịu được. Đừng quyết định chỉ vì một bài benchmark hay vì mô hình kiến trúc đã phổ biến trong ngành.

## 1. Mục tiêu, phiên bản và giới hạn so sánh

Sau bài học, người đọc có thể:

1. Ánh xạ **RabbitMQ stream/super stream** sang **Kafka partition/topic** mà không đồng nhất sai khái niệm.
2. Giải thích những tính năng nền tảng **thực sự giống nhau**: append-only, offsets, replay, retention, replication, batching và page cache.
3. Phân biệt **routing tại RabbitMQ exchange** với **Kafka topic + producer partitioning**.
4. So sánh **age/byte retention, Kafka log compaction và tiered storage** với RabbitMQ Streams.
5. Phân biệt **native RabbitMQ stream offset tracking, Single Active Consumer (SAC)** với **Kafka regular consumer groups** và **Kafka share groups**.
6. Đánh giá **publisher confirms, replication, fsync, at-least-once và effectively/exactly-once** đúng phạm vi.
7. Nhận biết khi nào **Kafka Streams, Kafka Connect, Flink, CDC connectors, schema registry** tạo giá trị mà một RabbitMQ stream log đơn thuần không cung cấp.
8. Thiết kế **dual-publish/bridge/migration** giữa hai hệ thống mà không mất thứ tự, sự kiện hoặc nhân side effects.
9. Đề xuất phương pháp benchmark công bằng và chọn SLO/độ bền phù hợp.
10. Xây checklist, lab, runbook để giải thích/kiểm chứng một quyết định kiến trúc có thể vận hành được.

**Mốc tham chiếu (cuối năm 2026):** Tài liệu chính thức RabbitMQ 4.4 và Apache Kafka 4.4 được dùng để định hướng các khác biệt mới nhất. Kafka **share groups** đã được cung cấp ở các phiên bản Kafka hiện đại (đưa vào ở Kafka 4.2), nên kết luận “Kafka hoàn toàn không làm được work queue” là lỗi thời. Không mặc định một managed Kafka, bản Kafka cũ hoặc một RabbitMQ version cũ có mọi tính năng nêu ở bài. Các lựa chọn **cần kiểm version, license/edition, plugins, connector implementations và support matrix** khi triển khai thực tế.

**Chú ý tính khách quan:** Tài liệu so sánh do chính nhà phát triển RabbitMQ công bố hữu ích để hiểu RabbitMQ, nhưng có góc nhìn của sản phẩm. Các khác biệt về Kafka **log compaction, tiered storage, transaction, consumer groups, share groups** cần đối chiếu với tài liệu Apache Kafka độc lập. Phần cuối cung cấp nguồn tham khảo của cả hai.

## 2. Ranh giới cũ đã mờ: hai hệ đều xử lý được log và một phần queue

Trong lịch sử:

```text
RabbitMQ:
  AMQP exchange / queue / delivery / consumer ACK / retry / DLX

Kafka:
  topic / partition / append log / offset / retention / replay
```

RabbitMQ bổ sung **Streams** từ 3.9 và **Super Streams** từ 3.11: append-only log bền vững, replicated, consumer non-destructive, offset, retention và partitioning. Kafka bổ sung **share groups** (KIP-932, các phiên bản Kafka 4.2+) với **per-record acquire/ack/release/reject/renew**, để nhiều share consumers chia việc mà không nhất thiết bị ràng buộc số consumer bằng số partition như regular consumer group.

Vì thế:

| Câu khẳng định cũ | Thực tế hiện đại |
| --- | --- |
| “RabbitMQ chỉ có destructive queues” | Sai: RabbitMQ Streams giữ log và replay |
| “Kafka không bao giờ có per-message acknowledgement” | Sai với Kafka share groups |
| “Kafka mới có offset/partition” | Sai: RabbitMQ streams/super streams cũng có |
| “RabbitMQ Stream là một Kafka topic hoàn toàn tương thích” | Sai: hai hệ dùng protocol, offset/group contract và feature sets khác |
| “Kafka share group là RabbitMQ quorum queue y hệt” | Sai: share group chạy trên Kafka log, delivery state/retry/routing khác |
| “Chọn Kafka vì nhất định nhanh hơn RabbitMQ Streams” | Không có quy luật phổ quát; phải benchmark workload đúng cấu hình |
| “Chọn RabbitMQ vì chắc chắn tiết kiệm hơn Kafka” | Không có quy luật phổ quát; phải tính storage, operator, managed pricing, ecosystem |

### 2.1. Điểm chung thật sự

Cả RabbitMQ Streams và Kafka partitions đều dùng **append-only disk log**, **batch/chunk**, **replicas**, **offset-based reads**, **retention** và **OS page cache**; consumers có thể đọc lại dữ liệu còn giữ mà không xóa từng record. Điều này làm hai hệ **cùng thích hợp** cho nhiều workload event ingestion, log shipping và replay.

```mermaid
flowchart LR
    P["Event Producer"] --> LOG["Replicated append-only log"]
    LOG --> C1["Reader A<br/>offset riêng"]
    LOG --> C2["Reader B<br/>offset riêng"]
    LOG --> C3["Rebuild reader<br/>đọc history"]
    POL["Age / size retention"] --> LOG
```

### 2.2. Khác biệt thường xuất hiện ở các bước ngoài lưu log

Ứng dụng hiếm khi chỉ cần “đưa byte vào log và lấy byte ra”. Hãy hỏi:

- Ai quyết định event **đi tới đích nào**? Broker exchange/bindings, hay producer chọn topic/partition?
- Có cần **giữ giá trị cuối theo key**, hay chỉ dọn dữ liệu theo age/bytes?
- Dữ liệu nhiều tháng/năm sẽ ở **disk broker** hay **object storage**?
- Có phải thực hiện **join/window/aggregate/state store** liên tục với fault recovery?
- Các hệ nguồn/sink có connector được vận hành và hỗ trợ không?
- Một message là **lịch sử sự kiện** hay một **công việc độc lập phải hoàn tất**?
- Cần transaction giữa **read offsets và output records** hay chỉ idempotent business effect?

Đây mới là những điểm tạo ranh giới kiến trúc đáng tin.

## 3. Mapping topology: RabbitMQ stream, super stream và Kafka topic/partition

Hai công nghệ có đối tượng tương ứng, nhưng không phải ánh xạ 1–1 hoàn toàn:

| RabbitMQ | Kafka | Tương đồng | Điểm khác |
| --- | --- | --- | --- |
| **Stream** | **Topic partition** | Một replicated append log với offsets | RabbitMQ stream là logical object **có tên riêng**, Kafka partition thuộc topic |
| **Super stream** | **Partitioned topic** | Một logic stream chia nhiều partitions | Super stream xây từ các stream riêng và routing topology |
| **Stream offset** | **Partition offset** | Vị trí trong log/partition | Namespace, cách truy xuất/checkpoint khác; **không chuyển số offset** nguyên vẹn giữa hệ |
| Native stream **consumer name/SAC** | **Regular consumer group** | Đọc có tổ chức, tiếp nối xử lý theo partition | Không tương đương hoàn toàn về rebalance/ownership, checkpoint semantics |
| RabbitMQ `messageId` / publishing ID | Kafka key / producer sequence | Giúp correlation/dedup khi dùng đúng | `messageId` là business/event property, Kafka key dùng partitioning/compaction, producer sequence là thứ khác |
| RabbitMQ exchange + binding | Kafka topic/subscription/producer partitioning | Xác định record tới ai | Broker routing vs producer-side topic/partition choice |
| RabbitMQ Management UI/vhost | Kafka cluster/topic ACL/quotas | Cô lập tài nguyên truy cập | Vhost là namespace broker rõ ràng; Kafka thường dùng naming/ACL/quota conventions |

### 3.1. Kiến trúc một dòng sự kiện ở RabbitMQ

```mermaid
flowchart TB
    P["Orders Publisher"] --> EX["orders.events<br/>topic exchange"]
    EX -->|"order.#"| SUP["orders.super<br/>logical partitioned stream"]
    SUP --> Q0["orders-0<br/>stream, own offsets"]
    SUP --> Q1["orders-1<br/>stream, own offsets"]
    SUP --> Q2["orders-2<br/>stream, own offsets"]
    Q0 --> A["Reporting consumer group"]
    Q1 --> A
    Q2 --> A
```

**Lưu ý:** Khi publish qua native RabbitMQ Stream protocol, client có thể **ghi trực tiếp vào stream leader**, không cần đi qua exchange trên đường publish native đó. Exchange/bindings vẫn quan trọng khi các ứng dụng AMQP/MQTT/STOMP khác route cùng events tới stream. Super stream sử dụng topology routing của RabbitMQ, nhưng native client che phần chi tiết khi sử dụng abstraction của nó.

### 3.2. Kiến trúc một topic ở Kafka

```mermaid
flowchart TB
    P["Orders Producer<br/>key=orderId"] --> T["orders.events topic"]
    T --> P0["partition 0<br/>own offsets"]
    T --> P1["partition 1<br/>own offsets"]
    T --> P2["partition 2<br/>own offsets"]
    P0 --> A["Reporting consumer group"]
    P1 --> A
    P2 --> A
```

Kafka producer partitioner chọn partition theo key hoặc policy; records trong một partition có thứ tự append. RabbitMQ super stream publisher cũng có thể dùng **partition key stable**. Hai hệ **không bảo đảm total ordering xuyên các partitions**.

### 3.3. Không chuyển offset số giữa hai nền tảng

Ví dụ một event `evt-42` nằm ở:

```text
RabbitMQ:
  stream orders-1, offset=251

Kafka:
  topic orders.events, partition=3, offset=98172
```

Hai offsets là **vị trí lưu trữ tại hai hệ khác nhau**, không phải domain event ID. Khi chuyển nền tảng, cần mapping/ledger theo **stable eventId** và source checkpoint, không cố dùng “RabbitMQ offset 251” làm Kafka offset 251.

## 4. Điểm ranh giới số một: broker-side routing vs producer-side topic choice

RabbitMQ có lợi thế của mô hình **exchange/binding**: một producer publish một envelope và broker quyết định đích theo direct/topic/fanout/headers/filtering. Thêm một subscriber hoặc điều chỉnh binding có thể không cần producer đổi code.

```text
RabbitMQ:
  Event OrderPaid("orders.eu.paid")
     → orders.events exchange
     → billing.work quorum queue
     → audit.events stream
     → marketing.events stream
```

Với Kafka thường là:

```text
Kafka:
  Producer chooses topic "orders.events"
     → key=orderId picks partition
     → Billing consumer group subscribes topic
     → Audit consumer group subscribes topic
     → Marketing consumer group subscribes topic
```

Kafka regular consumers có thể subscribe **topic names hoặc topic-name regex**, nhưng đó **không** là broker-side routing theo message headers hoặc RabbitMQ wildcard routing key. Nếu mỗi group chỉ cần 2% records trong một topic, client thường vẫn **fetch/filter** dữ liệu lớn hơn, hoặc dùng Kafka Streams/Flink xử lý thành **derived topic**. RabbitMQ Streams hỗ trợ **broker-side stream filtering** trên các versions/native interfaces phù hợp, có thể tiết kiệm network khi mỗi reader quan tâm một tập records nhỏ.

### 4.1. Chi phí routing thay đổi theo workload

| Tình huống | RabbitMQ Streams + exchange | Kafka |
| --- | --- | --- |
| Nhiều loại events, subscribers chỉ quan tâm subset nhỏ | Exchange bindings/broker-side filtering có thể hữu ích | Topic design/regex/filter stream processor có thể cần |
| Producer chủ yếu ghi một event bus chung | Cả hai làm được | Cả hai làm được |
| Cần deterministic partition by orderId | Super stream partition key | Topic partition key |
| Cần thay đổi routing khi subscriber mới xuất hiện | Metadata binding có thể cập nhật | Subscriber thêm group/topic; derived topic khi cần selective routing |
| Multi-protocol clients MQTT/AMQP/STOMP | RabbitMQ tích hợp gateway/protocols | Kafka cần clients/bridges/connectors ngoài lõi |
| Mỗi message được xử lý theo priority/TTL/complex DLX | Dùng RabbitMQ **queues** thay vì stream | Kafka **share groups** hỗ trợ một phần queueing; không cung cấp toàn bộ RabbitMQ toolkit |

### 4.2. Đừng kết luận RabbitMQ luôn ít dữ liệu copy hơn

Nếu exchange route một event tới **ba streams khác nhau**, broker có thể lưu ba bản sao ở ba data structures. Nếu giữ **một stream chung**, nhiều consumers có thể đọc cùng log. Với Kafka, một topic chung cũng cho nhiều groups đọc cùng partition log. Chi phí phải tính **số đích thật, replicas, throughput đọc, khả năng lọc và retention**.

### 4.3. Native stream protocol và giới hạn interoperability

RabbitMQ hỗ trợ AMQP 0-9-1/AMQP 1.0/MQTT/STOMP và native Stream protocol; hệ thống có thể route messages từ nhiều protocols vào stream. Nhưng **không có nghĩa Kafka clients có thể kết nối trực tiếp vào RabbitMQ stream** bằng `bootstrap.servers`: RabbitMQ không cung cấp Kafka wire protocol như một broker Kafka-compatible mặc định. Khi chuyển ứng dụng dùng Kafka client sang RabbitMQ, phải dùng thư viện/protocol phù hợp hoặc bridge.

## 5. Partitioning và ordering: đều phải thiết kế key

Một producer phát:

```text
OrderCreated(orderId=42, version=1)
OrderPaid(orderId=42, version=2)
OrderShipped(orderId=42, version=3)
```

Muốn các events cùng order đi tới một log có thứ tự, hãy dùng **stable partitioning key `orderId`** ở Kafka và tương ứng ở RabbitMQ super stream. Không để request bất kỳ chọn random partition cho từng event của cùng order.

### 5.1. Per-partition order không phải business commit order

Ngay cả khi offset order đúng:

```text
offset 100: version 1
offset 101: version 2
offset 102: version 3
```

Consumer dùng thread pool có thể **commit version 3 trước version 2** nếu xử lý song song. Cần version gate/contiguous checkpoint, hoặc single-threaded xử lý mỗi partition khi order quan trọng.

### 5.2. Tăng partitions là quyết định migration

Kafka và RabbitMQ super streams đều chịu ảnh hưởng khi thay số partitions:

- Mapping `key → partition` có thể thay đổi.
- Các events mới của cùng key có thể chuyển partition khác nếu policy thay.
- **Ordering xuyên thời điểm reshard/repartition** cần thiết kế riêng.
- Checkpoint và consumer group ownership thay đổi.
- Rebalance/leader movement tạo pause/replay và có thể tăng duplicate side effects.

**Không tăng partitions ngay giữa incident để “sửa ordering”** mà chưa đánh giá migration/partition key contract.

### 5.3. Consumer parallelism

Kafka **regular consumer group** thường có tối đa một active consumer owner cho mỗi partition tại thời điểm nhất định, nên xử lý cùng một group bị giới hạn bởi partition count (chưa tính async dispatch bên trong consumer). RabbitMQ super stream **SAC per partition** cung cấp mô hình single active consumer có tính liên tục; nhưng group semantics, offset tracking/rebalancing không phải API tương thích Kafka.

Kafka **share groups** có thể cho **nhiều consumers cùng chia records trong một partition** theo cơ chế record acquisition, đổi lại không cam kết xử lý một chuỗi record tuyệt đối tuần tự như regular consumer group. Đừng so sánh Kafka chỉ dựa trên regular groups rồi kết luận “không thể dùng 100 workers với 10 partitions” trong mọi chế độ.

## 6. Bảng tổng quan: chọn theo năng lực, không theo thương hiệu

| Tiêu chí | RabbitMQ Streams / Super Streams | Apache Kafka / hệ sinh thái |
| --- | --- | --- |
| Append-only log, replay, offsets | Có | Có |
| Replicated log | Có | Có |
| Retention age/bytes | Có | Có |
| Multi-group fan-out | Có | Có |
| Partitioning | Super streams | Topic partitions |
| Streaming native producer dedup | Named producer + monotonic publishing ID | Idempotent producer + producer ID/sequence |
| Offset tracking | Named native consumer/broker offset store hoặc external | Consumer-group offsets hoặc external |
| Per-key latest-value retention / log compaction | **Không có Kafka-style log compaction** | Có `cleanup.policy=compact` |
| Tiered remote log storage | Không phải core stream retention vào remote object store | Có tiered storage **khi cấu hình backend hỗ trợ** |
| Kafka Streams DSL/Processor API | Không có Kafka Streams tích hợp | Có library Kafka Streams |
| Kafka Connect connector ecosystem | Cần connector/bridge bên ngoài, số lượng khác | Rộng, tùy connectors |
| Stateful joins/window/materialized views | Ứng dụng/Spark/Flink/processor bổ sung | Kafka Streams/Flink/ksqlDB/other ecosystem |
| Exchange wildcard/header routing | Có khi dùng RabbitMQ routing | Không có native exchange/binding |
| AMQP/MQTT/STOMP ingress | Có | Cần gateways/bridges |
| Queue-style per-message work/TTL/DLX | Dùng RabbitMQ classic/quorum queues | Kafka share groups làm một phần; không trùng tính năng |
| Native Kafka protocol clients | Không | Có |
| Kafka group rebalance API ecosystem | Không tương thích | Có |
| Multi-tenant isolation | RabbitMQ vhost/user permissions + quotas | Topic/ACL/quotas, managed platform features |
| Ops tooling | Management UI/HTTP API, RabbitMQ CLI/Prometheus | Kafka CLI, JMX/Prometheus exporters, third-party/managed UI |
| Backups/DR | Cần thiết kế theo broker/edition | MirrorMaker 2, cluster linking/vendor offerings |
| Throughput/latency “tốt hơn mặc định” | **Không thể kết luận** | **Không thể kết luận** |

**Đọc bảng đúng:** “Kafka có” không đồng nghĩa tính năng được bật mặc định hoặc miễn phí về vận hành; “RabbitMQ không có” có thể chỉ có nghĩa **không có trong core stream** nhưng ứng dụng vẫn tích hợp engine/connector bên ngoài để đạt mục tiêu. Phải kiểm **bản sản phẩm, connector, storage plugin và giấy phép** cho từng phương án.

## 7. Ranh giới lớn: Kafka log compaction khác RabbitMQ stream retention

Một stream của RabbitMQ giữ **các bản ghi append** cho tới khi bị loại theo **retention tuổi/dung lượng** trên các segments. Kafka cũng hỗ trợ delete retention, nhưng còn có **log compaction**: khi bật `cleanup.policy=compact`, hệ thống có thể giữ lại **giá trị mới nhất theo key** trong log, cho phép dựng lại một **keyed changelog** với dấu vết cuối cùng của từng key.

### 7.1. Hai retention models

```text
Input events:
  (user-7, email=a@example.test)
  (user-8, email=b@example.test)
  (user-7, email=new@example.test)
  (user-9, email=c@example.test)
  (user-8, tombstone/null)

RabbitMQ stream (age/bytes retention):
  Giữ các records cho tới khi segments cũ bị loại.
  Không tự xóa riêng bản (user-7,email=a) vì có bản mới.

Kafka compacted topic:
  Có thể dọn bản cũ của user-7 và user-8 theo key,
  giữ giá trị mới nhất cho user-7 và user-9,
  xử lý tombstone theo thời hạn/chính sách phù hợp.
```

Kafka compaction **không diễn ra tức thời mỗi lần append**, không phải một `UPDATE` trên topic, và các versions cũ có thể còn trong lúc cleaner chưa chạy. Tombstone cũng có retention riêng (`delete.retention.ms`), nên phải hiểu điều kiện replay và snapshot consistency khi compaction.

### 7.2. Tình huống thực sự cần compaction

- **CDC state changelog:** một bản ghi đại diện trạng thái mới nhất của `customerId`/`productId`/`inventorySku`.
- **Rebuild cache/projection** từ các records cuối của từng key mà không giữ mọi intermediate event.
- **Kafka Streams changelog topics** giúp phục hồi state store theo keyed updates.
- **KTables/materialized views** từ keyed topic updates.

Nếu yêu cầu là **audit bất biến đầy đủ**: ai thay đổi trường nào và khi nào, thì **compaction có thể là lựa chọn sai** vì xóa intermediate historical values. Cần event history đầy đủ hoặc audit archive riêng.

### 7.3. RabbitMQ Streams có thể thay thế bằng cách nào?

Không có built-in Kafka-compatible compaction switch trên RabbitMQ Stream. Có các hướng:

1. **Giữ event log trong stream**, consumer xây **PostgreSQL/Redis materialized projection** (upsert theo key), có snapshot/backup.
2. **Giữ stream chỉ cho cửa sổ events**, chuyển full history sang object storage/data lake để về sau rebuild.
3. **Viết job rút gọn** tạo một **stream mới** chứa snapshot/key-state, có version và atomic cutover cho consumer.
4. Dùng Kafka compacted topic khi **compaction là primitive cốt lõi**, nhiều systems cần CDC changelog trong hệ Kafka.

Không nên coi việc tạo snapshot mới bằng một scheduled job là **cùng ngữ nghĩa và chi phí** với log compaction được broker hỗ trợ sẵn. Nó có thêm ownership, storage, consistency/cutover và kiểm soát lỗi.

### 7.4. Cấu hình minh họa

Kafka:

```properties
# Topic-level: semantics minh họa, không phải file broker config.
cleanup.policy=compact
min.cleanable.dirty.ratio=0.5
delete.retention.ms=86400000
```

RabbitMQ:

```text
x-queue-type=stream
x-max-age=7D
x-max-length-bytes=50000000000

# Không có x-cleanup-policy=compact tương đương.
```

**Điểm ranh giới:** nếu nhiều consumers cần một changelog keyed compacted **với broker-native retention theo key**, Kafka đáng cân nhắc. Nếu chỉ cần **event history trong 7–30 ngày rồi downstream tự build projections**, RabbitMQ Streams có thể đủ.

## 8. Ranh giới lớn: tiered storage và lịch sử lâu năm

RabbitMQ stream retention hiện dựa vào **local broker storage**, theo age/bytes và segment cleanup. Apache Kafka có **tiered storage** (remote log storage): segments đã đóng có thể chuyển sang **remote object storage** qua một backend triển khai, trong khi local disk giữ một cửa sổ nóng. Đây là lợi thế đáng kể khi dữ liệu phải được replay **nhiều tháng hoặc nhiều năm** với chi phí lưu trữ/capacity của broker hợp lý.

### 8.1. Kiến trúc tiered

```mermaid
flowchart LR
    P["Kafka producer"] --> B["Kafka partition log<br/>local hot segments"]
    B --> R["Remote tier<br/>object storage"]
    C1["Tail consumer"] --> B
    C2["Historical replay consumer"] --> B
    C2 --> R
```

Trong **Apache Kafka self-managed**, tiered storage **không được bật mặc định**, và tài liệu Apache Kafka 4.4 yêu cầu **RemoteStorageManager implementation** cung cấp bởi operator/vendor (không có backend object-store ready-made tích hợp out-of-the-box trong Apache Kafka core). Các managed Kafka platforms có thể cung cấp triển khai riêng với giá và semantics khác.

### 8.2. Quy tắc lưu trữ cần tính

Kafka (đại ý):

```text
remote.log.storage.system.enable=true  # trên cluster, khi backend đã được provision
remote.storage.enable=true             # trên topic phù hợp
local.retention.ms                     # cửa sổ local hot
retention.ms                           # cửa sổ retained tổng theo policy
```

Không bật các properties này trong production chỉ vì ví dụ: phải cấu hình remote store connector, metadata manager, credentials, encryption, lifecycle policies, version compatibility, error recovery và backup/DR.

RabbitMQ Streams:

```text
retained segments → local disk of stream members
oldest segments   → removed by age/bytes retention
```

Nếu cần history lâu hơn retention broker, nên **archive events** sang object store/data lake ngoài RabbitMQ, rồi có cơ chế replay/rebuild riêng. Đây là kiến trúc hợp lệ, nhưng không tương đương hoàn toàn việc Kafka consumers fetch trực tiếp historical offsets từ remote tier.

### 8.3. Ví dụ sizing

Giả sử:

```text
Ingress:   20,000 events/s
Average:   1,000 logical bytes/event
Retention: 90 days
```

Ước lượng logical bytes:

\[
20,000 \times 1,000 \times 90 \times 86,400
= 155,520,000,000,000\ \mathrm{bytes}
\approx 155.5\ \mathrm{TB}
\]

Nếu replication factor 3, local replication footprint có thể tăng lên xấp xỉ **466.6 TB** trước khi tính compression, indexes, segment overhead, slack/operating capacity và peaks. Đây là **mô hình giả định**, không phải đặc điểm của RabbitMQ/Kafka. Dữ liệu có thể nén tốt hơn, nhiều producers có batch/compression khác; phải đo kích thước thực.

Khi cần giữ 90 ngày ở quy mô này, **lưu mọi replica 90 ngày trên disk brokers** có thể tốn hơn **hot tier + remote tier**; đây là lý do xem Kafka/tiered storage hoặc giải pháp archive. Ngược lại, workload **5 GB/ngày giữ 7 ngày** thường có thể dùng RabbitMQ Streams trên cluster đã có với vận hành đơn giản hơn so với đưa thêm một Kafka platform.

### 8.4. Tiered storage cũng không phải archive vĩnh viễn

- Retention tổng vẫn **xóa segments** khi quá age/size.
- Remote object store có lifecycle, permission, outage và egress cost.
- Backfill từ remote tier có thể chậm/đắt hơn đọc page cache local.
- Schema/data contract/PII deletion/compliance không được Kafka tự xử lý.
- Disaster recovery ngoài một cluster vẫn cần replication/backup/restore plan.

**Ranh giới:** Lịch sử dài hạn và nhiều nhóm cần replay qua **Kafka offsets** là tín hiệu mạnh cho Kafka + tiered. Lịch sử ngắn hạn/đã có archive pipeline có thể làm RabbitMQ Streams vẫn phù hợp.

## 9. Consumer model: native stream readers, Kafka consumer groups và share groups

Đừng gộp mọi người đọc vào khái niệm “consumer group”. Cần phân biệt **ba chế độ**:

### 9.1. RabbitMQ native stream readers

- Một consumer có thể attach tại `first`, `last`, `next`, offset cụ thể hoặc timestamp/offset specification.
- Consumers **đọc non-destructively**, mỗi consumer/group tự duy trì checkpoint.
- Native client hỗ trợ **broker-side offset tracking** với stable consumer name, hoặc app lưu offset riêng.
- **Single Active Consumer** (SAC) cho stream/partition có thể giúp **một active reader trong nhóm**, duy trì continuity khi instance thay đổi.
- **Super streams** là tập nhiều partition streams; có consumer coordination trên native client nhưng **không phải Kafka group coordinator protocol**.

### 9.2. Kafka regular consumer groups

- Mỗi group có offset positions riêng cho từng `(topic, partition)`.
- Một partition thường được **gán cho một consumer trong group** tại một thời điểm.
- Khi member join/leave, rebalance và ownership/assignment thay đổi theo client/group protocol.
- Consumer có thể commit offsets tự động hoặc thủ công; commit sớm gây mất processing, commit muộn gây replay.
- Không dùng offset commit đơn lẻ làm bằng chứng external side effect đã hoàn tất.

### 9.3. Kafka share groups (phiên bản hỗ trợ)

Share groups đưa vào **record-level acquisition**:

1. Consumer `poll()` nhận available records, server cấp **time-limited acquisition lock**.
2. Consumer có thể **ACK successful**, **RELEASE** để giao lại, **REJECT** terminal, hoặc **RENEW** lock nếu xử lý lâu.
3. Những consumers trong cùng share group có thể **vượt số partitions**; không bị ràng buộc một consumer/partition như regular groups.
4. Broker theo dõi **delivery attempts/record states**, nhưng records vẫn nằm trong Kafka partition log cho tới retention.
5. Một record đang pending lâu có thể giữ giới hạn **in-flight acquisition window**; hệ thống vẫn có khả năng head-of-line pressure theo phiên bản/chính sách.

Share groups giúp Kafka phù hợp hơn với một số **work distribution**. Nhưng nó **không tạo RabbitMQ exchange/binding routing**, cũng không tự thêm **per-message TTL, broker-managed DLX routing, queue priorities/delayed delivery** tương đương toàn bộ RabbitMQ quorum queue toolkit.

### 9.4. Bảng lựa chọn group semantics

| Nhu cầu | RabbitMQ Stream | Kafka regular group | Kafka share group |
| --- | --- | --- | --- |
| Duy trì tiến độ theo offset | Có | Có | Theo record acquisition/progress state khác |
| Đọc lại history | Có | Có | Cần hiểu share group state và topic retention |
| Một active reader/partition để giữ order | SAC/config native | Có ownership theo partition | Không phải mục tiêu chính |
| Nhiều workers chia record một partition | Không mặc định kiểu queue; dùng app/partitioning | Không theo partition ownership | **Có** |
| ACK từng công việc độc lập | Không xóa record | Offset commit, không per-work item ACK | **Có** |
| Hết hạn record khỏi log khi ACK | Không | Không | Không |
| Broker chọn routing theo headers/keys | Có ở RabbitMQ exchanges/native filters phù hợp | Không qua consumer group | Không qua share group |
| Chạy lại business effect khi replay | Có nguy cơ | Có nguy cơ | Có nguy cơ |

**Không nên viết:** “Kafka không làm được queue” hay “SAC của RabbitMQ bằng Kafka share group”. Chúng giải quyết các bài toán **khác nhau** ở cấp phối hợp đọc.

## 10. Retry, poison messages và ranh giới với RabbitMQ quorum queue

RabbitMQ Stream và Kafka topic đều là **log**, không phải queue có message bị loại ngay khi ACK. Một command lỗi “hãy thử lại sau 5 phút” thường cần **durable retry state** ở tầng ứng dụng hoặc một work-queue lane.

### 10.1. Dùng RabbitMQ quorum queue khi…

- Một work item được **một worker** xử lý, ACK sau commit.
- Có policy **retry/delay/TTL/priority/poison handling/DLX routing** theo message.
- Muốn tách lệnh `CapturePayment` khỏi event history.
- Muốn cơ chế per-message delivery state của queue và retention của message theo work lifecycle.

Kafka share group có per-record ACK/release/reject nhưng vẫn giữ log theo retention, không tự biến thành toàn bộ RabbitMQ queue semantics. Với Kafka regular group, lỗi ở một record có thể gây tiến độ partition dừng hoặc phải xử lý error topic/side lane rồi commit offset có kiểm soát.

### 10.2. Kiến trúc event log + work queue

```mermaid
flowchart TD
    API["Orders API"] --> OUT["Transactional outbox"]
    OUT --> EVENTS["Event log<br/>RabbitMQ Stream hoặc Kafka topic"]
    EVENTS --> REPORT["Analytics/Reporting"]
    EVENTS --> AUDIT["Audit"]
    EVENTS --> DISPATCH["Command dispatcher"]
    DISPATCH --> WORK["RabbitMQ quorum work queue"]
    WORK --> W["Workers: manual ACK<br/>retry/DLX + idempotency"]
```

Nếu đã có Kafka platform lớn, dispatcher từ Kafka sang RabbitMQ có chi phí bridge và thêm một failure boundary. Nếu đã có RabbitMQ queues/streams và không cần Kafka-specific features, thêm Kafka chỉ để “đúng xu hướng streaming” cũng tăng gánh vận hành mà chưa có lợi ích chắc chắn.

### 10.3. Dead-letter logic phải định nghĩa ở cấp ứng dụng

Với stream consumer gặp malformed event tại offset 500:

```text
Read offset 500
    ↓ permanent parse error
Persist durable error case (eventId, source stream/partition/offset)
    ↓
Option A: stop consumer and page owner
Option B: publish error record to quarantine queue/topic with confirm
    ↓ after durable handoff
Advance checkpoint according to approved skip/recovery policy
```

Không `storeOffset(500)` **trước** durable handoff rồi đánh mất event; cũng không hot-loop vô hạn offset 500 khiến cả partition bị kẹt.

## 11. Data safety: replication ACK khác fsync và khác business commit

Một phép so sánh đúng cần đặt **RabbitMQ Streams**, **RabbitMQ quorum queues** và **Kafka topics** cạnh nhau:

| Cơ chế | Điểm bảo đảm | Điều không được suy ra |
| --- | --- | --- |
| RabbitMQ Stream publisher confirm | Record được broker xác nhận sau replication quorum theo stream semantics | Không có guarantee quorum fsync giống quorum queue |
| RabbitMQ quorum queue publisher confirm | Quorum members đã ghi/flush theo quorum-queue durability semantics | Consumer đã hoàn thành business operation |
| Kafka producer `acks=all` | Leader đợi tất cả **in-sync replicas (ISR)** theo config hiện hành, cùng ràng buộc `min.insync.replicas` | Không mặc định `fsync` trên physical disk của mọi ISR |
| Kafka idempotent producer | Chống duplicate append do retry trong đúng producer/session/sequence contract | Chống duplicate business operations từ nhiều producers |
| Kafka transaction / EOS | Atomic commit của Kafka output records và offsets trong phạm vi Kafka txn | Atomic với PostgreSQL/payment gateway/email nếu không có coordination riêng |
| Business DB COMMIT | Business transaction nội bộ đã commit | RabbitMQ/Kafka publish hoặc external side effect tự hoàn tất |

### 11.1. Vì sao `acks=all` chưa đủ nếu sai replication policy?

Kafka thường dùng:

```properties
# Topic/broker policy minh họa, cần triển khai với ISR monitoring
replication.factor=3
min.insync.replicas=2

# Kafka producer:
acks=all
enable.idempotence=true
```

Nếu `min.insync.replicas=1`, một partition với ISR giảm còn một có thể tiếp tục nhận writes theo policy nhưng **khả năng chịu lỗi đã suy giảm**. Kết quả “producer ACK” phải được đọc trong **ngữ cảnh ISR/minISR, leader election và cấu hình**. Không giả định `acks=all` luôn là một số majority cố định như RabbitMQ quorum 2/3. Ngược lại, thiếu ISR tối thiểu có thể khiến produces fail theo cấu hình.

### 11.2. RabbitMQ Stream và Kafka tương tự về page cache/disk tradeoff

Trong các cấu hình mặc định phổ biến, Kafka không fsync mỗi record trước ACK, dựa trên replication và OS page cache; RabbitMQ Streams cũng có **quorum-replication confirm nhưng không áp fsync-before-confirm kiểu quorum queue**. Vì vậy khi quyết định một event rất quan trọng phải chịu **power-loss đồng thời nhiều nodes**, phải đánh giá fault model và chọn durability requirement thay vì tuyên bố “có replicas nên không mất dữ liệu trong mọi tai nạn”.

Quorum queue của RabbitMQ có bảo đảm fsync mạnh hơn với work items, nhưng **không cần chuyển mọi event history Kafka sang quorum queue**: queue lifecycle, replay requirement và throughput storage design khác.

### 11.3. Replication không thay backup/DR

- Một cluster bị xóa topic/stream hoặc retention quá ngắn vẫn mất lịch sử.
- Application bug có thể publish payload sai; replica sao chép **lỗi** rất tốt.
- Loss of entire region/site hoặc credential compromise cần DR/backup/restore.
- Kafka có MirrorMaker 2/managed cluster replication; RabbitMQ có commercial/community strategies tùy edition, nhưng phải lập **RPO/RTO và ownership** rõ.
- Không hứa “zero data loss” nếu chưa test failure domains và backup restore.

## 12. Producer dedup và exactly/effectively-once: điểm giống và giới hạn

Hai hệ có cơ chế ngăn producer retry tạo **trùng bản ghi trên log**, nhưng điều kiện kích hoạt khác:

### 12.1. RabbitMQ native Stream producer dedup

```text
stream=orders.events
producerName=orders-relay-1
publishingId=1001 → append
publishingId=1002 → append
replay publishingId=1002 → broker lọc duplicate
```

Phải dùng **native stream protocol** với named producer và **publishing ID đơn điệu tăng**. Không chỉ đặt AMQP `messageId` mà bật được broker dedup. Nếu gửi ID 5000 rồi 4500 chưa từng append dưới cùng producer name, broker **có thể lọc nhầm** vì nó giữ highest publishing ID. Producer name/sequence ownership và recovery là bài toán correctness.

### 12.2. Kafka idempotent producer

Kafka producer gắn producer ID/epoch, per-partition sequence; broker dùng chúng để lọc duplicates theo semantics idempotent producer. Client configuration và transactional ID/epoch fencing hỗ trợ retry/restart; **Kafka message key** không tự khiến broker bỏ duplicate records. Hai producers gửi cùng business event với hai identity khác nhau vẫn có thể tạo hai Kafka records.

### 12.3. Exactly-once read-process-write trong Kafka

Kafka transactions có thể commit **output records + input offsets** trong cùng phạm vi transaction, nhờ đó một Kafka Streams topology cấu hình `processing.guarantee=exactly_once_v2` có thể bảo đảm kết quả stream-to-stream/state store được phản ánh một lần theo hợp đồng Kafka Streams. Điều đó không có nghĩa method xử lý chỉ **chạy đúng một lần**, hoặc external `chargeCustomer()` được Kafka rollback.

```mermaid
flowchart LR
    I["Kafka source topic"] --> PROC["Kafka Streams<br/>transform/join/state"]
    PROC --> T["Kafka transaction<br/>output + offsets"]
    T --> O["Kafka sink topic"]
    PROC -. "External API side effect" .-> EXT["Gateway/Email/DB"]
```

Mũi tên nét đứt **không nằm trong Kafka transaction**. Side effect ngoài Kafka cần idempotency key, outbox/inbox hoặc reconciliation.

### 12.4. Effectively-once read-process-write trong RabbitMQ Streams

RabbitMQ hướng dẫn một mẫu **effectively-once**: gắn offset đầu vào với publishing ID đầu ra và dùng named native producer/broker dedup, kết hợp offset progress để việc replay không append một kết quả mới. Đây là một kỹ thuật có **điều kiện thứ tự/identity/state contract**, không phải mọi stream reader tự có distributed transaction.

```text
source stream offset=700
  → deterministic transform
  → output stream publishingId derived from source offset
  → replay offset=700
  → duplicate output publishing ID may be filtered
```

Nếu một source record tạo **nhiều output records**, hoặc có multi-partition/multi-source join, mapping một `sourceOffset` → một publishing ID **không còn đủ**. Phải thiết kế state/sequence coordination và idempotency cho từng output, không gán kỹ thuật này thành transaction framework tương đương mọi Kafka Streams use case.

### 12.5. “Exactly-once” không chữa bài toán payment

Giả sử:

```text
Read OrderPaid
  → call external payment capture / send email
  → commit Kafka/RabbitMQ offset
```

Process chết **sau external side effect trước checkpoint** → record được replay. Kafka transaction hoặc RabbitMQ producer dedup **không tự hoàn tiền, không hủy email đã gửi**. Cần business operation ID, external provider idempotency contract, `UNKNOWN`/reconciliation, durable outbox/inbox.

**Ranh giới:** Kafka thường thuận tiện hơn khi cần **transactional stream-to-stream/stateful pipeline** trong hệ Kafka; RabbitMQ Streams vẫn phù hợp khi transform đơn giản, có outbox/dedup hoặc application controls. Không quyết định bằng khẩu hiệu “chỉ Kafka mới exactly-once” hay “RabbitMQ exactly-once cho mọi side effect”.

## 13. Ranh giới hệ sinh thái: Kafka Streams, Connect, Flink, SQL streaming

Một **log broker** không tự là **stream processing engine**. Các hệ thống lớn thường phải tính toán theo thời gian và trạng thái:

```text
Orders stream + Payments stream
   → join theo orderId trong 15 phút
   → windowed conversion rate
   → cập nhật state store
   → phát RevenueByRegion
   → xuất sang data warehouse/lake
```

### 13.1. Kafka có một hệ xử lý dữ liệu bao quanh

| Thành phần | Vai trò | Khi cần |
| --- | --- | --- |
| **Kafka Streams** (Java library) | Stateful stream processing, topology DSL, joins/windows, KStream/KTable, local state stores + changelog | Ứng dụng Java xử lý luồng liên tục, cần EOS trong Kafka pipeline |
| **Kafka Connect** | Source/sink connectors, distributed tasks, offset/connector management | CDC, databases, warehouses, search, object storage, SaaS integrations |
| **Apache Flink / SQL streaming** | Event-time windows, joins, watermarks, stateful compute, checkpoints | Complex event processing, event-time/out-of-order, multi-stream joins |
| **ksqlDB** (hệ sinh thái vendor/community) | SQL-like stream processing phía ứng dụng/server | SQL workflows gần Kafka, cần xét product/license/version |
| **Schema Registry** (vendor/community) | Schema versions, compatibility checks, governance | Nhiều teams/consumers và evolving Avro/Protobuf/JSON Schema |
| **Tiered/managed Kafka** | Lưu history dài hạn/ops abstractions | Long retention, multi-team data platform |

**Chú ý:** Kafka Streams là Java library trong hệ Apache Kafka, còn **Kafka Connect** cũng là dự án của Kafka. **Flink và ksqlDB không phải chức năng “tự có sẵn trong mọi broker Kafka”**; chúng là engine/platform riêng cần deploy/quản lý hoặc managed offering.

### 13.2. RabbitMQ có thể phối hợp compute engines không?

Có. RabbitMQ Streams cung cấp event log để **ứng dụng Java/Spring, Flink/Spark thông qua connector phù hợp** hoặc custom workers xử lý. Nhưng một RabbitMQ stream **không tự tạo** engine tương đương Kafka Streams DSL, state-store changelog, SQL joins, rebalancing workers và connector catalog đầy đủ. Nếu tự xây:

- Phải viết **windowing**, late-arrival handling và watermarks.
- Thiết kế state store/checkpoint snapshot/restore.
- Xử lý backpressure, replays, out-of-order events.
- Chạy deployment, logging, metrics và schema compatibility cho code mới.
- Đảm bảo idempotent downstream effects/transaction boundaries.

### 13.3. Ví dụ windowed join

Yêu cầu: nhận `OrderPlaced(orderId=42)` và `PaymentCaptured(orderId=42)` trong **cửa sổ 15 phút**, không tính thanh toán đến muộn sai.

```mermaid
flowchart LR
    O["Orders events"] --> J["Stateful join - 15-minute window"]
    P["Payment events"] --> J
    J --> M["OrderConversion metric"]
    J --> L["Late/unmatched event lane"]
    STATE["Checkpointed state store - event-time policy"] --> J
```

Với Kafka + Kafka Streams/Flink, có building blocks rõ cho event-time, state stores và fault recovery. Với RabbitMQ Streams, vẫn **làm được** bằng app/service/engine tích hợp, nhưng **chi phí tự xây** phải được tính. Nếu pipeline chủ yếu là **filter/map** không có stateful joins, không nhất thiết cần thêm Kafka platform chỉ để biến đổi JSON.

### 13.4. Khi Connect ecosystem tạo khác biệt lớn

Một doanh nghiệp cần:

- **Debezium CDC** từ hàng trăm database tables.
- Nạp dữ liệu vào warehouse, lakehouse, search index và BI.
- Quản schema theo domain, kiểm compatibility.
- Kết nối nhiều đội ứng dụng thông qua managed connectors.

Kafka Connect ecosystem có thể giảm đáng kể công sức tích hợp so với tự triển khai hàng trăm adapter. Nhưng **không phải mọi connector có cùng bảo đảm exactly-once**; source offsets, sink idempotency, error topics/DLQ và connector version vẫn phải test.

Nếu chỉ có 3–5 services sử dụng RabbitMQ, dữ liệu Kafka Connect không cần thiết, và event history retention ngắn, RabbitMQ Streams có thể **ít thành phần hơn** và đáp ứng đúng mục tiêu.

## 14. Event schemas, versioning và contract governance

Kafka không bắt buộc Avro/Protobuf, cũng không tự có một Schema Registry trong broker OSS. RabbitMQ Streams cũng không bắt producer phải dùng một serialization duy nhất cho domain events. **Schema contract là bài toán kiến trúc độc lập**.

### 14.1. Envelope trung lập nền tảng

```json
{
  "eventId": "evt-order-42-v2",
  "eventType": "OrderPaid",
  "schemaVersion": 3,
  "tenantId": "tenant-blue",
  "aggregateId": "order-42",
  "aggregateVersion": 2,
  "occurredAt": "2026-11-28T04:30:00Z",
  "producer": "orders-service",
  "traceId": "trace-8f7e",
  "data": {
    "paymentRequestId": "pay-42",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

Các ID/domain fields nên giữ nghĩa **như nhau** dù đang ở RabbitMQ offset 100 hay Kafka partition-3 offset 5000. `eventId` **không** được thay bằng Kafka partition offset, RabbitMQ delivery tag hoặc native producer publishing ID.

### 14.2. Những khía cạnh cần governance

1. **Stable event identity** qua publish retry/migration/bridge.
2. **Schema evolution**: backward/forward compatibility và xử lý unknown versions.
3. **Partition key**: giữ `aggregateId/orderId` ổn định qua hệ.
4. **PII retention**: xóa/masking dữ liệu khi có yêu cầu, chú ý replicated logs/remote archives/compacted values.
5. **Business timestamp** vs broker append timestamp, timezone và allowed lateness.
6. **Schema registry ownership** nếu dùng, không đặt sự thành công của pipeline phụ thuộc service registry không có HA.
7. **Cross-platform header mapping**: Kafka headers, RabbitMQ AMQP properties, message annotations không 1–1 mọi field.
8. **Poison event strategy**: quarantine, replay, schema migration và audit.

### 14.3. Payload format vs wire protocol

Hai khái niệm dễ lẫn:

```text
Domain payload:
  Avro / Protobuf / JSON / custom binary

Wire protocol:
  RabbitMQ AMQP 0-9-1 / AMQP 1.0 / RabbitMQ Stream
  Kafka protocol
```

Một JSON/Avro payload có thể được truyền qua cả RabbitMQ và Kafka. Điều đó **không** khiến Kafka client nói chuyện trực tiếp với RabbitMQ Stream listener, hoặc khiến AMQP headers được Kafka chuyển đổi tự động. Bridge phải định nghĩa mapping.

## 15. Multi-tenancy, bảo mật và chính sách dữ liệu

So sánh hệ thống event streaming trong production còn phụ thuộc tenancy, authentication/authorization và isolation.

### 15.1. RabbitMQ

- **Virtual hosts (vhosts)** tách namespace routing/queues/streams, permissions theo user.
- RabbitMQ hỗ trợ TLS, authentication/authorization mechanisms và policies/quota/limits tùy cấu hình, plugins.
- RabbitMQ Stream listener dùng một protocol/port khác AMQP 0-9-1, cần firewall, TLS, advertised hosts/metadata discovery.
- Exchange/binding/queue permissions cần được phân tách giữa application và platform operator.

### 15.2. Apache Kafka

- Topic-based ACLs/roles, client authentication bằng TLS/SASL/OAUTHBEARER theo cấu hình.
- Principal/tenant isolation thường thiết kế bằng **topic naming, ACLs, quotas**, hoặc managed multi-tenancy abstraction.
- Kafka Connect, Schema Registry, Flink/Kafka Streams cũng có **mỗi hệ quyền/tài khoản/secrets** riêng; không chỉ khóa broker port 9092.
- Tiered remote storage cần encryption/IAM/access control và policy retention/PII deletion ngoài broker.

### 15.3. Cấu hình bảo mật không tự biến đổi qua migration

| Yêu cầu | RabbitMQ | Kafka |
| --- | --- | --- |
| Namespace | Vhost/queue/exchange/stream name | Topic prefixes, ACL resources, cluster/namespace conventions |
| Authorization | `configure`/`write`/`read` permissions trên resources | Topic/group/transactional-ID ACLs và cluster permissions |
| TLS | AMQP/Stream listeners | Kafka listener/client TLS |
| Authentication | User, TLS/SASL/OAuth plugins tùy cấu hình | SASL mechanisms/client certs/OAuth |
| Audit | Broker logs, Management/Prometheus, application events | Broker/client audits tùy deployment/vendor |
| Quotas | Per-user/vhost/workload limits và app budgets | Client/user quotas, partitions/tasks limits, managed controls |
| Schema privacy | Payload retention + header hygiene | Payload retention/compaction/remote tier + schema ACL |

**Không đặt `tenantId` trong message header rồi coi đó là quyền truy cập.** Consumer và bridge phải xác thực sender, scope tenant và business entity ownership bằng trust boundaries riêng.

### 15.4. PII và “right to erasure”

Append-only logs và retention lâu có thể lưu PII ngoài ý muốn. Kafka compaction **không phải xóa bí mật tức thời**; RabbitMQ retention age/bytes cũng không đảm bảo xóa ngay mọi copies/backups. Có thể cần pseudonymization, payload encryption, external sensitive-data references, key revocation/erasure workflows và audit theo quy định áp dụng. Đây là tiêu chí để chọn kiến trúc lưu dữ liệu, không chỉ tối ưu throughput.

## 16. Vận hành: một RabbitMQ cluster hay thêm một Kafka platform?

Nếu đội đã vận hành RabbitMQ cho commands và queues:

```text
RabbitMQ cluster
  - quorum queues for work
  - classic queues where appropriate
  - streams/super streams for history and fan-out
  - existing auth/vhost/monitoring/alerts
```

Thêm Kafka có nghĩa thêm một platform:

```text
Kafka platform
  - brokers / KRaft controllers
  - topics, partitions, replication/ISR
  - Kafka consumer/rebalance/lag tooling
  - Connect workers/connectors
  - Schema Registry / compute engines as needed
  - remote storage backend as needed
  - separate upgrade, DR, security, metrics, on-call ownership
```

**Tuy nhiên:** managed Kafka có thể giảm gánh self-host, hoặc tổ chức đã có Kafka data platform với operators/connector teams sẵn. Trong trường hợp đó, **thêm RabbitMQ chỉ để stream đơn giản** cũng có thể tăng chi phí vô ích.

### 16.1. Các câu hỏi chi phí vận hành

1. Bao nhiêu **clusters**, môi trường, tenancy và regions?
2. Ai giữ on-call, security patches, schema upgrades, DR drills?
3. Có connector hỗ trợ **và được vendor vận hành** cho nguồn/sink quan trọng không?
4. Dữ liệu/ngày, retention, replicas, remote tier/egress, replays và fan-out read amplification?
5. Số topics/partitions hoặc streams/super stream members, controller metadata/membership cost?
6. Đội có skillset RabbitMQ BEAM/AMQP hay Kafka/KRaft/JVM/Connect nhiều hơn?
7. Backup/restore/observability hiện tại đã đáp ứng SLO chưa?
8. Tính cả **developer time, testing, migration, incident response, legal/compliance** chưa?

### 16.2. Không dùng bảng “RabbitMQ nhẹ hơn Kafka” thiếu ngữ cảnh

RabbitMQ core Management UI/HTTP API và Prometheus integration thuận tiện; Kafka có broker CLI/JMX, các UI/exporters/managed dashboards phong phú. Việc chọn phải dựa trên **tooling tổ chức thực có**, không phải đánh giá BEAM “tốt hơn JVM” hoặc ngược lại một cách cảm tính.

### 16.3. Upgrade/version compatibility là rủi ro thật

- RabbitMQ Streams native client/plugin versions có thay đổi features/offset tracking/filtering.
- Kafka các tính năng mới như **share groups**, KRaft-only environments, tiered storage, consumer protocols phụ thuộc version/support.
- Client compatibility matrix, rolling upgrade, schema evolution và rollback phải thử trên staging.
- Không thể đưa Kafka transactional consumer vào RabbitMQ bằng cách thay URL bootstrap server.

## 17. Benchmark công bằng: không so Kafka đã batch với stream gửi từng message

Tuyên bố “Kafka nhanh gấp 10 lần RabbitMQ” hoặc “RabbitMQ Streams nhanh gấp 10 lần Kafka” **không có ý nghĩa** nếu không mô tả workload.

### 17.1. Cần giữ cùng các biến

| Nhóm | Cấu hình phải ghi rõ |
| --- | --- |
| Payload | Bytes/message, JSON/Protobuf/binary, nén hay không |
| Producer | Threads, batch size, linger, in-flight budget, confirms/acks |
| Routing | RabbitMQ direct native stream hay AMQP exchange fan-out; Kafka topic/partition |
| Replication | Replication factor, quorum/ISR, minISR, AZ placement |
| Durability | Rabbit stream vs quorum queue; Kafka `acks`, flush/fsync policy |
| Retention | Age/bytes, number of segments, active backlog/history |
| Consumers | Số groups, đọc tail hay replay, processing cost |
| Hardware | vCPU/RAM, disk NVMe/HDD, network RTT/bandwidth |
| Security | TLS enabled hay không |
| Storage | Compression, page cache warm/cold, remote tier on/off |
| Failure | Leader loss, one replica loss, majority outage, backlog catch-up |
| Metrics | p50/p95/p99 publish confirm latency, throughput, disk/CPU, read lag, errors |

### 17.2. Công thức sizing đọc/ghi

\[
B_{\mathrm{ingress}} \approx r \times s
\]

- \(r\): records/s; \(s\): encoded average bytes/record.
- Total local replicated storage roughly \(B_{\mathrm{ingress}}\times T \times RF\) trước compression và storage overhead.
- Network read egress roughly \(B_{\mathrm{ingress}}\times N_{\mathrm{fullReaders}}\) nếu readers đều đọc toàn bộ.

Nếu 40 reader groups đều đọc tất cả sự kiện, chi phí đọc có thể rất lớn trên **cả RabbitMQ Streams và Kafka**. RabbitMQ broker-side filtering hoặc Kafka derived topics có thể thay bài toán, nhưng cần đo selectivity/CPU/storage overhead.

### 17.3. p99 quan trọng khi leader failover

Một benchmark bình thường có thể đạt 500k messages/s trong điều kiện giả lập, nhưng nếu một follower chậm hoặc leader chuyển node:

- Publisher confirmations tăng đột biến.
- Consumers bị tạm dừng và phải re-attach/rebalance.
- Pending buffers/outbox tăng.
- Replay/burst traffic có thể gây retry storm.
- Thời gian phục hồi và duplicate business effects quan trọng hơn peak throughput.

Benchmark phải có **steady state, catch-up, failure và recovery**, ghi rõ SLO/SLI muốn chứng minh.

## 18. Khi RabbitMQ Streams đủ và là lựa chọn hợp lý

Một RabbitMQ cluster đã chạy ổn định, nhu cầu:

- Lưu sự kiện **7–30 ngày** cho audit/monitoring/rebuild đơn giản.
- 5–30 nhóm đọc độc lập, consumer code tự quản persistence/checkpoint.
- Topic exchange routing, broker-side selective fan-out.
- Kết hợp trực tiếp với quorum queues cho commands/retry/DLX.
- Hầu hết services viết Java/Spring AMQP hoặc đã có RabbitMQ integration.
- Stateful processing chỉ là filter/map/upsert vào PostgreSQL, không có join/window phức tạp.
- Throughput và disk retention **đã benchmark đạt SLO**.
- Không cần Kafka Connect ecosystem hoặc remote log object tier.

Khi đó RabbitMQ Streams đáp ứng mục tiêu **mà không phải tạo một hệ thống phân tán thứ hai**. Lợi ích này có thật nếu đội hiện hữu đủ năng lực vận hành; không lấy “một broker” làm lý do bỏ qua stream replication, storage và replay SLO.

### Kiến trúc minh họa

```mermaid
flowchart TB
    P["Orders Spring service"] --> EX["RabbitMQ topic exchange"]
    EX --> S["orders.history.stream - 14D retention"]
    EX --> Q["orders.fulfillment quorum queue"]
    S --> R["Analytics reader"]
    S --> A["Audit reader"]
    Q --> W["Fulfillment workers - ACK/retry/DLX"]
    R --> DB["PostgreSQL projection"]
```

## 19. Khi một Kafka platform tạo giá trị rõ ràng

Một đội Data Platform cần:

- Keyed **log compaction** để state changelogs/rebuild từ latest values.
- **Tiered storage** và object storage cho months/years replay ở quy mô lớn, với backend hỗ trợ.
- **Kafka Streams** DSL/processor API, local state stores, joins/windows/EOS stream-to-stream.
- **Kafka Connect** connectors được hỗ trợ cho CDC, warehouses, data lake, search và SaaS.
- Nhiều nhóm data engineering chia sẻ topics và schema governance hiện có.
- Flink/SQL streaming infrastructure đã chạy với Kafka connectors là “đường chuẩn”.
- Kafka protocol ecosystem, vendor managed services và operational skills đã được chuẩn hóa.
- Workload sizing/benchmark chứng minh Kafka đáp ứng tốt hơn SLO/cost với yêu cầu thật.

Khi đó Kafka có thể là **nền tảng event data backbone**, còn RabbitMQ tiếp tục làm **operational messaging/work queues** nếu chúng còn giá trị. Không ép toàn bộ những lệnh `CapturePayment` vào Kafka chỉ vì event history ở Kafka.

### Ranh giới “cần Kafka” vs “muốn Kafka”

| Lý do đưa ra | Mạnh/yếu | Kiểm chứng |
| --- | --- | --- |
| “Cần CDC connectors đã được vendor hỗ trợ cho 40 databases” | **Mạnh** | Có connector capability/support matrix và team sở hữu |
| “Cần 12 tháng lịch sử, fetch bằng Kafka offsets từ remote tier” | **Mạnh nếu đúng contract** | Có remote backend, cost model, retention test |
| “Cần stateful windows/joins và EOS trên Kafka topic outputs” | **Mạnh** | Kafka Streams/Flink POC |
| “Kafka nổi tiếng nên chắc chắn nhanh hơn” | **Yếu** | Benchmark apples-to-apples |
| “RabbitMQ không có replay” | **Sai** | RabbitMQ Streams replay |
| “Kafka có DLQ tự động cho mọi record” | **Sai/thiếu điều kiện** | Kafka share groups, connector errors, DLQ frameworks khác |
| “Đã có data platform Kafka với SRE/Connect” | **Có thể mạnh** | Tính operational marginal cost |
| “Không muốn triển khai thêm broker thứ hai” | **Có thể mạnh với RabbitMQ** | Test stream SLO/retention/ops hiện tại |

## 20. Kiến trúc kết hợp: RabbitMQ operational messaging + Kafka data backbone

Không bắt buộc chỉ chọn **một** broker cho mọi hệ thống. Một kiến trúc thường thấy:

```mermaid
flowchart TD
    API["Orders / Payments API"] --> DB["Business DB + transactional outbox"]
    DB --> RAB["RabbitMQ quorum queues<br/>commands/retry/DLX"]
    DB --> BR["Event publisher / bridge"]
    BR --> K["Kafka topics<br/>retained, partitioned"]
    K --> CDC["Connect / Flink / Kafka Streams"]
    K --> AUD["Audit / reporting consumers"]
    RAB --> WORK["Operational workers"]
    WORK --> DB
    CDC --> DWH["Data warehouse/lake"]
```

**Điều kiện thành công:** một business event có stable `eventId`; đảm bảo business DB/outbox phát dữ liệu tới các đích bằng cơ chế retry có chứng cứ; consumers có idempotency/offset tracking; và mỗi hệ có **SLO, owner, monitoring, DR** riêng.

### 20.1. Từ một event thành hai publishes không phải atomic transaction

```text
DB COMMIT outbox(eventId=evt-42)
  ↓
Publish RabbitMQ event/command   → ACK
  ↓
Publish Kafka topic             → timeout
```

Nếu process chết sau RabbitMQ ACK trước Kafka ACK, kết quả **không phải rollback cả hai**. Có thể RabbitMQ đã nhận, Kafka chưa; có thể Kafka đã nhận nhưng ACK bị mất. Cần **per-target delivery state**:

```sql
CREATE TABLE outbox_delivery (
    event_id UUID NOT NULL,
    destination VARCHAR(80) NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(event_id, destination)
);
```

Ví dụ `destination='rabbitmq-orders'`, `destination='kafka-analytics'` được theo dõi riêng. **Không** dùng một boolean `published=true` nếu business contract yêu cầu cả hai đích và hai publishes không nằm trong transaction chung.

### 20.2. Hai mẫu bridge khác nhau

**Mẫu A – RabbitMQ stream → Kafka topic**

```mermaid
flowchart LR
    S["RabbitMQ stream<br/>offset 100..."] --> B["Bridge reader<br/>batch + checkpoint"]
    B --> K["Kafka topic<br/>key=orderId"]
    K --> D["Kafka group consumers"]
    B --> STATE["Durable checkpoint map<br/>source offset → Kafka ack"]
```

Bridge đọc RabbitMQ, publish Kafka, **chờ Kafka broker ACK**, rồi mới checkpoint RabbitMQ source progress. Nếu bridge crash **sau Kafka ACK trước checkpoint**, record bị đọc lại → Kafka có thể nhận duplicate; dùng stable event ID và consumer dedup hoặc Kafka transaction/adapter contract phù hợp.

**Mẫu B – Kafka topic → RabbitMQ stream/queue**

```mermaid
flowchart LR
    K["Kafka topic<br/>partition offsets"] --> B["Bridge consumer"]
    B --> R["RabbitMQ stream hoặc quorum queue"]
    B --> STATE["Committed Kafka offset"]
    R --> C["RabbitMQ consumers"]
```

Bridge publish RabbitMQ **với confirm/return handling**, rồi commit Kafka offsets sau khi broker accepted. Nếu crash sau RabbitMQ ACK trước Kafka offset commit, retry sẽ publish duplicate, nên RabbitMQ consumer cần dedup.

### 20.3. Bridge không được sửa event identity

```json
{
  "eventId": "evt-42",
  "source": "orders-service",
  "aggregateId": "order-42",
  "aggregateVersion": 5,
  "occurredAt": "2026-11-28T05:00:00Z"
}
```

Giữ cùng `eventId`, `aggregateId`, `schemaVersion` và các business fields. **Kafka key** có thể là `aggregateId`, **RabbitMQ routing key** như `order.paid`; chúng là metadata routing, **không thay thế event ID**. Lưu thêm `sourceStream`, `sourceOffset`, `targetTopic`, `targetPartition`, `targetOffset` trong audit/bridge ledger nếu cần đối soát.

### 20.4. Bảo vệ partition order

Nếu một RabbitMQ stream có total log order nhưng Kafka topic có nhiều partitions, thứ tự **toàn bộ** stream không còn là total order sau khi fan-out. Chỉ có thể bảo vệ **per-key ordering** nếu bridge partition theo stable key và producer sequencing đúng. Nếu yêu cầu một total order trên mọi event, phải đánh đổi throughput (một partition/log) hoặc thêm sequencer/ordering contract riêng.

### 20.5. Khi bridge cần dùng lại consumer groups

RabbitMQ consumer checkpoint **không có cùng namespace/semantics** với Kafka committed offsets. Bridge mới phải có **offset map** và cutover logic riêng. Không lấy `rabbitOffset=700` gán Kafka committed offset 700; vị trí Kafka topic là do Kafka broker cấp.

## 21. Kế hoạch chuyển RabbitMQ Streams sang Kafka

Một migration an toàn cần xử lý **dữ liệu lịch sử**, **điểm bắt đầu dual-write**, **thứ tự**, **checkpoints**, **duplicate side effects** và **rollback**.

### 21.1. Các giai đoạn

1. **Khóa contract**: `eventId`, schemaVersion, partition key, ordering, retention, consumer groups và business invariants.
2. **Xác minh source**: RabbitMQ stream còn bao nhiêu history (`earliest/latest offset`), có retention gap không, cần archive nào.
3. **Tạo Kafka topics**: partitions, replication factor, minISR, retention, compaction/tiered nếu có, ACL/quota/TLS.
4. **Backfill**: bridge đọc RabbitMQ từ offset/source checkpoint rõ ràng, ghi Kafka với `key=aggregateId`, chờ ACK.
5. **Đối soát**: đếm logical eventIds, duplicates, payload checksums, per-aggregate versions, missing ranges.
6. **Dual-publish hoặc CDC/outbox fan-out**: nguồn sự thật tiếp tục phát events mới, tránh mất dữ liệu giữa backfill và cutover.
7. **Shadow consumers**: chạy Kafka consumers trên database/projection **test riêng**, không gọi payment/email thật.
8. **Canary cutover**: nhóm nhỏ business events dùng Kafka as primary; đo lag/error/side effects.
9. **Chuyển nhóm đọc**: mỗi consumer group có **Kafka offset checkpoint** khởi tạo theo mapping, không reuse Rabbit offsets.
10. **Rollback plan**: Rabbit stream còn chạy đủ retention, idempotency bảo vệ when switching consumers, có owner thay đổi.

### 21.2. Backfill và live events: nguy cơ gap/duplicate

```text
12:00:00 Backfill bridge bắt đầu từ Rabbit offset 100.
12:00:05 Live publisher phát thêm events 1000..1020.
12:00:06 Kafka live ingress đã nhận event 1020.
12:00:10 Backfill đọc tới offset 900 rồi tiếp tục.
```

Kafka có thể nhận **live event 1020 trước backfill event 900**. Nếu downstream dựa vào global append order, migration gây lỗi. Phải chọn một trong các chính sách: **pause/live cutover barrier**, **per-key ordering checks**, **event-time/watermark buffers** hoặc **version-aware projection**. Chỉ “backfill + dual publish” không tự bảo đảm relative order.

### 21.3. Phân loại kết quả migration

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Source event đã có target ACK | Kafka accepted | Đánh dấu bridge attempt confirmed |
| Source event chưa publish | Cần retry | Giữ source checkpoint/durable outbox |
| Publish Kafka timeout | Không biết accepted chưa | `PUBLISH_UNKNOWN`; stable eventId/dedup |
| Target có duplicate eventId | Có thể retry/replay | Dedup theo consumer group/business key |
| Source retention gap | Không đủ dữ liệu backfill | Archive/snapshot/reconciliation |
| Kafka partition order khác source | Có thể hợp lệ hoặc nghiêm trọng | Kiểm per-key order contract |
| Kafka target schema conflict | Không apply/commit bừa | Quarantine/reprocess |
| Kafka consumer side effect trùng | Sự cố nghiệp vụ | Tạm dừng/đối soát, sửa idempotency |

### 21.4. Không tự thay RabbitMQ client bằng Kafka client

RabbitMQ `DeliveryTag`, `x-stream-offset`, native `OffsetSpecification`, `publisher confirm` khác Kafka `ConsumerRecord.offset()`, `poll()`, `commitSync()`, `RecordMetadata`, transactional producer. Một lớp abstraction chung chỉ hữu ích khi **không che mất failure semantics**. Với code migration, ưu tiên adapter rõ ràng và kiểm state transitions.

## 22. Kế hoạch chuyển Kafka sang RabbitMQ Streams

Một hệ thống đang dùng Kafka nhưng muốn chạy RabbitMQ Streams vì:

- Các services dùng RabbitMQ queues/exchange và cần thêm event log ngắn hạn.
- Muốn broker-side routing, multi-protocol ingress.
- Không cần compaction/tiered/các connectors trọng yếu.
- Đã có phương án archive khác và muốn giảm số hệ vận hành.

### 22.1. Những khả năng phải kiểm trước khi chuyển

1. Topic hiện tại có `cleanup.policy=compact`? Nếu có, **không thể tái tạo keyed latest state retention chỉ bằng stream max-age**.
2. Có `remote.storage.enable=true`/long-history replay? Nếu có, RabbitMQ local disk/archiving capacity ra sao?
3. Kafka Streams/Flink/Connect nào đang dựa vào topic? Chúng sẽ kết nối RabbitMQ bằng cách nào?
4. Topic có 300 partitions? RabbitMQ super stream partition count/placement có phù hợp không?
5. Offset/consumer group progress và compaction tombstones được map sang new model thế nào?
6. Có Kafka EOS stream-to-stream transactions? Khi chuyển, tương đương business semantics được đảm bảo bằng cơ chế nào?
7. Có share groups đang dùng per-record ACK? Đích RabbitMQ **stream** hay **quorum queue** phù hợp hơn cho work item?

### 22.2. Chọn đúng đích khi migrate

```text
Kafka source topic:
  analytics/order events  → RabbitMQ stream/super stream
  compacted customer state → DB projection + stream changelog (không equivalence tự động)
  share group job items   → RabbitMQ quorum queue nếu cần TTL/DLX/retries
```

Không mặc định tất cả Kafka topics đều phải chuyển sang **RabbitMQ Streams**, vì một share-group workload công việc sẽ cần work-queue semantics khác.

### 22.3. Lựa chọn archive

Nếu Kafka tiered retention đang giữ 18 tháng lịch sử, mà RabbitMQ stream mới chỉ giữ 14 ngày, cần một **archive replay service** cung cấp lịch sử cũ cho downstream, hoặc chấp nhận thay đổi data-retention contract có phê duyệt. Đừng giảm retention rồi phát hiện sau 30 ngày không thể rebuild projection.

## 23. Thiết kế bridge chống duplicate và giữ checkpoint đúng thời điểm

Một bridge tối thiểu giữa hai brokers cần **mô hình trạng thái rõ ràng**:

```mermaid
stateDiagram-v2
    [*] --> SOURCE_READ
    SOURCE_READ --> TARGET_IN_FLIGHT: publish stable eventId
    TARGET_IN_FLIGHT --> TARGET_CONFIRMED: target ACK + expected route
    TARGET_IN_FLIGHT --> TARGET_UNKNOWN: timeout/disconnect
    TARGET_UNKNOWN --> TARGET_IN_FLIGHT: retry same eventId
    TARGET_CONFIRMED --> SOURCE_CHECKPOINTED: source offset persisted
    SOURCE_CHECKPOINTED --> [*]
```

### 23.1. Cửa sổ crash

| Thời điểm | Hiện tượng | Cách bảo vệ |
| --- | --- | --- |
| Crash trước publish target | Target chưa có hoặc chưa rõ | Resume từ source checkpoint |
| Target ACK thành công rồi crash trước source checkpoint | Publish có thể được gửi lại | Stable eventId + dedup |
| Target ACK bị mất | `TARGET_UNKNOWN` | Retry same event, idempotent target consumer |
| Source checkpoint commit trước target ACK | **Nguy cơ mất event** | Không commit source progress trước durable target |
| Multiple source partitions xử lý song song | Checkpoint có thể nhảy qua gap | Highest contiguous committed per partition |
| Target accepted nhưng binding sai (RabbitMQ) | Event không đến intended stream/queue | Mandatory returns + topology contract |
| Kafka producer transaction commit pending | Output/offset atomicity theo Kafka contract | Không suy transaction này bao trùm RabbitMQ |
| Native Rabbit producer publishing ID sai thứ tự | Broker có thể lọc record chưa từng append | Unique ordered sequence owner |

### 23.2. Mẫu bridge ledger PostgreSQL

```sql
CREATE TABLE bridge_delivery_state (
    bridge_name       VARCHAR(120) NOT NULL,
    source_name       VARCHAR(200) NOT NULL,
    source_partition  VARCHAR(120) NOT NULL,
    source_offset     BIGINT NOT NULL,
    event_id          VARCHAR(160) NOT NULL,
    destination       VARCHAR(120) NOT NULL,
    status            VARCHAR(40) NOT NULL,
    attempt           INTEGER NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(
        bridge_name, source_name, source_partition, source_offset, destination
    )
);
CREATE INDEX ix_bridge_event_id
  ON bridge_delivery_state(event_id, destination);
```

Đây là **schema minh họa**, chưa có lease/generation, payload fingerprint, dedup uniqueness, backoff, indexes theo workload và retention. `source_partition` có thể là stream name ở RabbitMQ và `partition N` ở Kafka. Không dùng **chỉ offset số** làm global unique event ID.

### 23.3. Thứ tự commit checkpoint

```text
read source offset=N
  → validate schema/eventId/tenant/key
  → publish target + await broker ACK / confirm
  → persist bridge delivery TARGET_CONFIRMED
  → advance source checkpoint to highest contiguous confirmed offset
```

Trên một producer nhiều messages in-flight, target ACK cho N+2 có thể tới trước N+1; **không checkpoint N+2** cho tới khi N+1 confirmed theo policy. Đôi khi phải tạo durable retry case cho N+1 để không chặn toàn stream/partition; đây là quyết định ứng dụng có audit, không được âm thầm bỏ record.

## 24. Java: cùng một domain event, hai publish APIs khác nhau

Lập trình viên Java có thể dùng một DTO/envelope chung nhưng **hai client interfaces** khác:

```java
// Java 17+ DTO; eventId lấy từ transactional outbox.
public record DomainEvent(
        String eventId,
        String aggregateId,
        int aggregateVersion,
        byte[] payload) {}
```

Không suy từ `RabbitMQ offset` hoặc `Kafka partition offset` để tạo `eventId`. Dưới đây là **hai đoạn chương trình độc lập**, chủ yếu minh họa broker confirmation. Các credentials, topic/stream đã tồn tại, TLS và error recovery được quản lý bên ngoài lab.

### 24.1. RabbitMQ native Stream publisher

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class RabbitStreamPublishDemo {
    public static void main(String[] args) throws Exception {
        byte[] data = """
            {"eventId":"evt-42","aggregateId":"order-42","type":"OrderPaid"}
            """.getBytes(StandardCharsets.UTF_8);

        try (Environment environment = Environment.builder()
                     .host("localhost")
                     .build();
             Producer producer = environment.producerBuilder()
                     .stream("orders.events.native")
                     .build()) {

            CompletableFuture<Boolean> result = new CompletableFuture<>();
            producer.send(
                    producer.messageBuilder().addData(data).build(),
                    context -> result.complete(context.isConfirmed()));

            Boolean confirmed = result.get(10, TimeUnit.SECONDS);
            if (!confirmed) {
                throw new IllegalStateException(
                        "Rabbit stream append not confirmed");
            }
            System.out.println("Rabbit stream broker confirmed");
        }
    }
}
```

**Giải thích:**

- Đây là `com.rabbitmq.stream` sử dụng **RabbitMQ Stream protocol**, thường cổng 5552; không phải AMQP 0-9-1 `basicPublish`.
- `orders.events.native` phải được provision trước và native stream plugin/listener reachable.
- `CompletableFuture` chỉ là cách nối callback cho **một message trong lab**. Timeout là `PUBLISH_UNKNOWN` chứ không chứng minh append chưa xảy ra.
- Nếu dùng native producer dedup, cần **named producer và publishing ID tăng đơn điệu** được quản lý từ một durable producer sequence; ví dụ trên **không bật dedup**.
- Trong production, tránh `future.get` đồng bộ từng message nếu cần throughput cao; dùng bounded async confirmations và durable outbox.

### 24.2. Kafka Java idempotent producer

```java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.ByteArraySerializer;
import org.apache.kafka.common.serialization.StringSerializer;
import java.nio.charset.StandardCharsets;
import java.util.Properties;
import java.util.concurrent.TimeUnit;

public final class KafkaPublishDemo {
    public static void main(String[] args) throws Exception {
        Properties p = new Properties();
        p.put("bootstrap.servers", "localhost:9092");
        p.put("key.serializer", StringSerializer.class.getName());
        p.put("value.serializer", ByteArraySerializer.class.getName());
        p.put("acks", "all");
        p.put("enable.idempotence", "true");
        p.put("delivery.timeout.ms", "120000");

        byte[] data = """
            {"eventId":"evt-42","aggregateId":"order-42","type":"OrderPaid"}
            """.getBytes(StandardCharsets.UTF_8);

        try (KafkaProducer<String, byte[]> producer =
                     new KafkaProducer<>(p)) {
            ProducerRecord<String, byte[]> record =
                    new ProducerRecord<>(
                            "orders.events",
                            "order-42", // stable partition key
                            data);

            RecordMetadata metadata =
                    producer.send(record).get(10, TimeUnit.SECONDS);
            System.out.printf(
                    "Kafka confirmed topic=%s partition=%d offset=%d%n",
                    metadata.topic(),
                    metadata.partition(),
                    metadata.offset());
        }
    }
}
```

**Giải thích:**

- `bootstrap.servers` trỏ Kafka brokers, không phải RabbitMQ. Topic `orders.events` phải có sẵn hoặc được provision theo policy.
- `acks=all` cần đi với **topic replication/minISR policy** được kiểm tra, không tự bảo đảm fsync trên disk.
- `enable.idempotence=true` giúp Kafka producer retries theo producer identity/sequence, **không tự dedup hai messages từ hai producer sessions với cùng `eventId`**.
- `RecordMetadata.offset()` là Kafka **partition log position**, không phải RabbitMQ stream offset hoặc domain event ID.
- `.get(10s)` chỉ để nhìn rõ confirmation trong lab; nếu timeout, outcome có thể chưa rõ. Production cần bounded callbacks, outbox/retry và metrics.

### 24.3. Ma trận hai ví dụ

| Câu hỏi | Rabbit native code | Kafka code |
| --- | --- | --- |
| Broker endpoint | Stream listener | Kafka bootstrap |
| Mốc success | `context.isConfirmed()` | `RecordMetadata` từ producer future |
| Partitioning | Stream/super stream routing | Producer key/partition |
| Producer dedup | Named producer + publishingId nếu bật | Kafka idempotent producer |
| Event identity | Payload/application property `eventId` | Payload/header `eventId` |
| Timeout | Outcome unknown | Outcome unknown |
| Consumer completed? | **Chưa** | **Chưa** |

## 25. Java: đọc và checkpoint khác nhau nhưng nguyên tắc transaction giống nhau

### 25.1. RabbitMQ native stream reader

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class RabbitStreamReadDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch lifecycle = new CountDownLatch(1);

        try (Environment env = Environment.builder().build();
             Consumer consumer = env.consumerBuilder()
                     .stream("orders.events.native")
                     .name("audit-reader-v1")
                     .offset(OffsetSpecification.first())
                     .manualTrackingStrategy().builder()
                     .messageHandler((context, message) -> {
                         String json = new String(
                                 message.getBodyAsBinary(),
                                 StandardCharsets.UTF_8);
                         System.out.printf(
                                 "Rabbit offset=%d body=%s%n",
                                 context.offset(), json);

                         // Chỉ demo; production phải COMMIT business
                         // và xử lý gap trước khi storeOffset().
                         context.storeOffset();
                     })
                     .build()) {

            lifecycle.await(); // demo chạy tới khi bị dừng
        }
    }
}
```

`first()` đọc lại mọi record **còn retention**, không phải resume checkpoint một cách kỳ diệu. `name("audit-reader-v1")` tạo scope nhận diện cho offset tracking; nếu production cần resume, phải dùng **lựa chọn điểm bắt đầu từ saved offset** theo client/strategy contract, không luôn cố định `first()`.

### 25.2. Kafka regular consumer (manual commit)

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;
import org.apache.kafka.common.serialization.StringDeserializer;
import java.time.Duration;
import java.util.List;
import java.util.Properties;

public final class KafkaReadDemo {
    public static void main(String[] args) {
        Properties p = new Properties();
        p.put("bootstrap.servers", "localhost:9092");
        p.put("group.id", "audit-reader-v1");
        p.put("key.deserializer", StringDeserializer.class.getName());
        p.put("value.deserializer", ByteArrayDeserializer.class.getName());
        p.put("enable.auto.commit", "false");
        p.put("auto.offset.reset", "earliest");

        try (KafkaConsumer<String, byte[]> consumer =
                     new KafkaConsumer<>(p)) {
            consumer.subscribe(List.of("orders.events"));
            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, byte[]> batch =
                        consumer.poll(Duration.ofSeconds(1));

                for (ConsumerRecord<String, byte[]> record : batch) {
                    // Demo chỉ log: production cần commit DB effect.
                    System.out.printf(
                            "Kafka %s-%d offset=%d key=%s%n",
                            record.topic(),
                            record.partition(),
                            record.offset(),
                            record.key());
                }
                if (!batch.isEmpty()) {
                    consumer.commitSync();
                }
            }
        }
    }
}
```

`auto.offset.reset=earliest` chỉ áp dụng khi **không có valid committed offset** cho group, không bắt một group có checkpoint cũ đọc lại từ đầu. `commitSync()` trong demo sau `println` chỉ chứng minh **offset API**, không chứng minh xử lý nghiệp vụ. Production phải chỉ commit offsets **sau durable business outcome**, không cần claim “một Kafka consumer `poll` = một Kafka transaction”.

### 25.3. Nguyên tắc chung: commit business trước tiến độ

```text
Read event from RabbitMQ offset N or Kafka (partition P,offset N)
  → validate schema/identity/authorization
  → DB transaction:
       INSERT processed_events(consumerGroup,eventId) unique
       APPLY business operation/projection
       COMMIT
  → advance source progress ONLY for contiguous completed events
```

Nếu process chết sau DB commit nhưng trước stream checkpoint/Kafka offset commit, event có thể **đọc lại**. Unique event marker và business operation ID ngăn duplicate side effect. Nếu checkpoint trước DB commit, có thể **mất effect** dù log vẫn còn.

### 25.4. Không biến code demo thành exactly-once

Các snippet trên **chưa** có:

- Schema compatibility/auth/tenant validation.
- PostgreSQL transaction + unique keys.
- External payment/email idempotency.
- Concurrent consumers và partition assignment lifecycle.
- Retention gap detection, out-of-order/gap barrier.
- Retry budget/backoff/quarantine.
- Graceful shutdown, recovery, bounded queues và SLO monitoring.

Chúng minh họa **API boundaries**, không phải một ứng dụng production đã có bảo đảm giao dịch hoàn chỉnh.

## 26. Spring Java: RabbitStreamTemplate và KafkaTemplate ở hai transport

Trong một ứng dụng Spring Boot, cùng `OrderPaid` domain event có thể được publish qua:

- **Spring AMQP `spring-rabbit-stream`** với `RabbitStreamTemplate` và `StreamListenerContainer` (RabbitMQ native stream protocol).
- **Spring for Apache Kafka** với `KafkaTemplate` và `@KafkaListener` (Kafka client protocol).

### 26.1. Dependency và transport không thay bằng URL

```text
RabbitMQ:
  spring-rabbit-stream / com.rabbitmq:stream-client
  host=RabbitMQ stream listener, port thường 5552
  RabbitStreamTemplate / StreamListenerContainer

Kafka:
  spring-kafka / org.apache.kafka:kafka-clients
  bootstrap.servers=Kafka broker:9092 (ví dụ lab)
  KafkaTemplate / @KafkaListener container
```

**Không** dùng `RabbitStreamTemplate` gửi vào Kafka broker hoặc `KafkaTemplate` gửi vào RabbitMQ Stream; binary protocols và metadata discovery khác nhau.

### 26.2. Spring Kafka producer illustration

```java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import java.util.concurrent.CompletableFuture;

public class OrderKafkaPublisher {
    private final KafkaTemplate<String, byte[]> template;

    public OrderKafkaPublisher(KafkaTemplate<String, byte[]> template) {
        this.template = template;
    }

    public CompletableFuture<SendResult<String, byte[]>> send(
            String aggregateId, byte[] payload) {
        return template.send("orders.events", aggregateId, payload);
    }
}
```

Spring Kafka producer factory cần cấu hình **serializer, `acks`, idempotence, retries, TLS/ACL** và transaction ID khi dùng Kafka transactions. `CompletableFuture` ACK chỉ là **Kafka broker accepted**; business `OrderPaid` không đồng nghĩa consumer đã xử lý.

### 26.3. Spring Rabbit Stream producer illustration

```java
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import java.util.concurrent.CompletableFuture;

public class OrderRabbitStreamPublisher {
    private final RabbitStreamTemplate template;

    public OrderRabbitStreamPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> send(Object event) {
        return template.convertAndSend(event);
    }
}
```

`RabbitStreamTemplate` cần bean `Environment`, stream topology và converter phù hợp phiên bản Spring AMQP. `true` nghĩa broker confirmed append **theo stream semantics**, không có transaction xuyên PostgreSQL/payment gateway; timeout vẫn có thể là unknown outcome.

### 26.4. Consumer ứng dụng phải giữ ranh giới rõ

```text
Rabbit native stream:
  StreamListenerContainer
    → listener
    → business DB transaction
    → storeOffset / resume policy

Kafka regular group:
  @KafkaListener container
    → listener
    → business DB transaction
    → acknowledge / commit offset
```

Spring container acknowledgment, native stream tracking và Kafka group offsets có **contract khác nhau**; một abstract interface `commit()` có thể che mất khả năng replay/duplicate. **Quyết định làm việc với hai broker** nên kéo theo adapter rõ và integration tests cho mỗi path.

### 26.5. Kiến trúc Spring application không bị khóa broker

Tách:

```text
Domain service:
  process(OrderPaid) → business DB transaction

Rabbit adapter:
  read Rabbit record → parse schema → Domain service

Kafka adapter:
  read Kafka record → parse schema → Domain service

Idempotency repository:
  UNIQUE(consumerGroup,eventId) + business operation invariant
```

Như vậy có thể migration transport mà không viết lại business domain. Nhưng **offset, transactions, retries** phải do adapter riêng xử lý; không mặc định hai transports giống nhau về mọi QoS.

## 27. Observability: Kafka consumer lag và RabbitMQ stream retention gap

Một điểm bất biến là mỗi reader có **latest append position** và **committed progress**. Nhưng cách đo/thu thập khác:

| Đối tượng | RabbitMQ Streams | Kafka |
| --- | --- | --- |
| Append progress | Latest stream/partition offset | Topic-partition end offset |
| Reader progress | Native tracked offset hoặc external DB | Consumer group committed offset |
| Consumer lag | Approx end minus committed (theo stream/partition) | End offset minus group committed offset |
| Group ownership | Native consumer names/SAC/superstream abstractions | Group coordinator/assignment/share group state |
| Retention loss | Earliest retained stream offset vượt checkpoint | Log start offset vượt committed offset |
| Publish outcome | Stream confirm ACK/NACK/UNKNOWN | Producer ACK/exception/UNKNOWN |
| Disk/replication | Stream segment storage, member health | Partition logs, ISR, tiered store state |
| Connector lag | Application bridge lag | Kafka Connect source/sink task lag |
| Stream compute | Application processing status | Kafka Streams/Flink state/counters/changelog |

### 27.1. Đừng chỉ đếm retained messages

RabbitMQ Stream đã giữ 20 triệu records nhưng Billing có thể đã ở tail trong khi Audit chậm hai ngày. Kafka topic có retention 30 ngày cũng vậy. Record còn lưu **không đồng nghĩa backlog công việc chưa xử lý**, cũng không tự nói một consumer nào đã xong.

### 27.2. Khoảng cách cần theo dõi

```text
Rabbit stream:
  earliest retained = 1000
  latest = 4000
  Analytics committed = 3900
  Billing committed = 1200

Kafka topic partition:
  log start = 2000
  end = 5000
  Analytics group committed = 4950
  Billing group committed = 2500
```

Mỗi namespace tính độc lập. Đối với Rabbit Analytics, lag nhỏ; Billing có **retention headroom** rất thấp, nguy cơ checkpoint lọt khỏi earliest retained. Với Kafka cũng phải monitor log start offset, nhất là khi topic/remote retention thay đổi.

### 27.3. Các metric/SLO cần có

```text
event_publish_confirm_latency_seconds{broker,stream_or_topic}
event_publish_unknown_total{broker,reason}
consumer_lag_records{broker,consumer_group,partition}
consumer_lag_age_seconds{broker,consumer_group}
earliest_retained_offset{broker,stream_or_topic,partition}
consumer_checkpoint_age_seconds{consumer_group}
retained_storage_bytes{broker,stream_or_topic}
bridge_pending_records{source,target}
bridge_oldest_pending_seconds{source,target}
schema_conflict_total{event_type}
business_effect_duplicate_skipped_total{effect_type}
business_effect_conflict_total{effect_type}
```

Đây là **metrics ứng dụng đề xuất**, không phải tất cả đều là built-in names ở RabbitMQ/Kafka. Tránh high-cardinality labels như `eventId`, `orderId`, `customerEmail`. Giữ IDs trong structured logs/audit store có retention và RBAC.

### 27.4. Dashboard decision review

Trước khi chuyển broker, snapshot:

- Current p95/p99 publish confirm latency.
- Producer throughput, in-flight count/bytes và retry/timeout rates.
- Consumer groups, lag p95/p99, max observed outage.
- Retention time/bytes, storage/replica placement và network cost.
- Duplicates/replay incidents và business side effect count.
- Kafka Connect/Schema Registry/Flink operational availability nếu có.
- Production incident response và rollback/RPO/RTO metrics.

Sau cutover, so sánh **cùng SLI**, không dùng một chart Kafka messages/s và một chart RabbitMQ consumer ACK/s để kết luận hệ nào nhanh hơn.

## 28. Runbook: reader mất khả năng đọc lại dữ liệu sau khi thay retention

**Dấu hiệu:** RabbitMQ reader muốn resume stream offset=700 nhưng earliest retained=950; hoặc Kafka group committed=8.000 nhưng topic log start=9.000.

### Bước 1 — Kiểm chứng gap

- Đúng broker/vhost/topic/stream/partition và consumer group?
- Checkpoint là **last processed** hay **next to read**?
- Retention age/bytes hoặc Kafka compaction/tiered policy có thay đổi?
- Source eventId/payload có trong archive/remote tier hợp lệ không?
- Có operator force-reset committed offset/consumer name mới không?

### Bước 2 — Đừng auto-skip

Nếu reader còn thiếu records, **không đặt offset vào latest rồi coi đã hoàn tất**. Đối với payment/ledger, missing events có thể làm dữ liệu sai nghiêm trọng; tạm dừng projection, đánh dấu `DEGRADED`, lưu incident and owner.

### Bước 3 — Chọn nguồn phục hồi

| Hệ | Nguồn khả thi |
| --- | --- |
| RabbitMQ stream, còn history | Replay từ earliest/offset hợp lệ |
| RabbitMQ đã bị retention xóa | Archived events, source DB/outbox, snapshot và repair |
| Kafka còn local log | Seek/offset reset đúng group/partition |
| Kafka có remote tier | Đọc historical offsets từ remote tier nếu policy/backend còn data |
| Kafka đã hết total retention | Archive/backup/source truth khác, không thể đòi broker trả record đã xóa |

### Bước 4 — Repair có idempotency

Backfill vào **projection scope riêng** hoặc dùng unique `(group,eventId)` và business version checks. Nếu replay event `PaymentCaptured`, **không tự gọi lại gateway capture**. Khi gap đóng, đối soát event counts/checksums, business aggregates và committed offsets trước khi gỡ cảnh báo.

### Bước 5 — Ngăn tái diễn

Điều chỉnh retention SLO = `max downtime + catch-up + margin`, đặt byte sizing theo peak events, alert earliest-retained vs committed, kiểm policies thay đổi và duy trì archive owner.

## 29. Runbook: bridge RabbitMQ ↔ Kafka bị mất confirm hoặc tăng duplicate

**Dấu hiệu:** Kafka sink ACK timeout, RabbitMQ confirms trễ, bridge replay cùng events, downstream invoice/revenue counters tăng bất thường.

### Bước 1 — Tách publish attempt khỏi business event

Tra:

```text
eventId=evt-42
source=RabbitMQ orders.events.stream offset=1002
destination=Kafka orders.events partition=3
bridgeAttempt=att-77
destinationOutcome=PUBLISH_UNKNOWN
```

Nếu có `RecordMetadata`/RabbitMQ ACK của attempt đúng và source checkpoint vẫn chưa commit, duplicate có thể do crash window **sau destination ACK, trước checkpoint**.

### Bước 2 — Kiểm kiểu duplicate

| Dấu hiệu | Giải thích |
| --- | --- |
| Cùng eventId có hai Kafka offsets | Producer replay sau unknown hoặc hai nguồn publish |
| Hai eventIds khác nhưng cùng business operation | Idempotency key ở upstream bị đổi |
| Cùng source offset được bridge gửi lại | Checkpoint chưa commit hoặc không đúng |
| Kafka producer retry nhưng same record, không duplicate offsets | Idempotent producer có thể hoạt động |
| Rabbit native producer publishing IDs không tăng | Broker có thể lọc record hợp lệ, nguy cơ **missing** hơn là duplicate |
| Target RabbitMQ nhận ACK nhưng stream/queue sai | Routing/topology/mandatory return contract |

### Bước 3 — Bảo vệ hệ thống

1. Giảm/pause bridge intake nếu pending in-flight/UNKNOWN vượt budget.
2. Không xóa source events/offset state hoặc tự thay event IDs để “xóa duplicate”.
3. Tạm dừng **external-effect worker** nếu có nguy cơ double charge.
4. Query source and target eventId inventory, acknowledgements, checkpoints, business DB unique markers.
5. Retry cùng eventId với backoff/jitter và exact target contract.
6. Khi recover, dùng reconciliation report xác minh không có lost ranges.

### Bước 4 — Root cause/rollback

Xác định source retention, target replication/ISR/quorum, network/TLS, schema conflict, processor crashes, checkpoint race, broker throttling và bridge connector version. Nếu bridge mới chưa chứng minh correctness, rollback theo **barrier/cutover plan** đã thiết kế, không bật song song hai pipelines cùng tạo external effect khi chưa có idempotency.

## 30. Case study: từ RabbitMQ Streams đủ dùng đến Kafka có giá trị rõ rệt

Một công ty bán lẻ đang vận hành RabbitMQ cho Order, Billing, Fulfillment. Nhóm Analytics muốn thêm clickstream và xử lý dữ liệu nhiều đội. Có ba giai đoạn yêu cầu (toàn bộ con số là **giả định dùng để học**, không phải benchmark thực tế):

### 30.1. Giai đoạn A — Nhu cầu event history ngắn hạn

```text
RabbitMQ hiện có: 3 nodes
Order events:     500 events/s average
Payload average:  1 KiB
History:          7 days
Readers:          Billing (projection), Audit, Reporting v1, Fraud
Transform:        filter/map/upsert into PostgreSQL
Commands:         payment/fulfillment retry bằng quorum queues
```

Ước lượng logical history:

\[
500 \times 1024 \times 7 \times 86,400
\approx 309.7\,\mathrm{GB}
\]

Chưa tính replication/disk overhead; với 3 replicas cần capacity lớn hơn nhiều. Tuy vậy đây vẫn có thể là quy mô RabbitMQ Streams hợp lý **nếu disk, network và benchmarks đạt SLO**. Kafka chưa tạo lợi ích rõ chỉ vì bốn readers cần replay. Đội chọn:

```mermaid
flowchart LR
    ORD["Orders + outbox"] --> EX["RabbitMQ exchange"]
    EX --> S["orders.history.stream - 7D"]
    EX --> Q["orders.payments.work quorum queue"]
    S --> A["Audit"]
    S --> R["Reporting"]
    Q --> P["Payment worker"]
```

**Lý do:** giữ một broker, reuse routing, consumer/backpressure/ops skills, thêm native stream reader và retention alerts. Không cần Kafka Connect, compaction, tiered storage hay stateful SQL streaming.

### 30.2. Giai đoạn B — Data Platform thay đổi bài toán

Sau một năm, yêu cầu mới:

- CDC từ **40 databases**, nhiều source/sink connectors được các đội data sử dụng.
- Retention clickstream **12 tháng** và replay vào warehouse/lake.
- Keyed customer/account **changelog** dùng compacted data.
- Join orders/payments/returns với **event-time window** và state recovery.
- Data Science và BI có nhiều nhóm khai thác tự phục vụ, cần schema governance.

Lúc này RabbitMQ Streams vẫn có thể **lưu log**, nhưng nếu tự xây compaction/archive/CDC/window-state/metadata governance, chi phí phát triển và vận hành tăng rõ. Đội khảo sát Kafka platform:

```mermaid
flowchart TB
    DB["40 source databases"] --> CDC["Kafka Connect CDC"]
    CDC --> K["Kafka topics"]
    APP["Order events"] --> BR["Outbox publisher / bridge"]
    BR --> K
    K --> STREAMS["Kafka Streams/Flink<br/>joins/windows"]
    K --> COMPACT["Compacted keyed changelog"]
    K --> TIER["Tiered history storage"]
    STREAMS --> DWH["Warehouse/lake"]
    APP --> RAB["RabbitMQ quorum queues<br/>operational commands"]
```

**Lựa chọn hợp lý:** Kafka cho data backbone/CDC/stateful compute/long history, RabbitMQ queues giữ payment/fulfillment work. Không phải “RabbitMQ quá chậm” hay “Kafka tốt hơn mọi thứ” mà **Kafka đáp ứng một bộ yêu cầu mới**.

### 30.3. Giai đoạn C — Migration phát sinh duplicate revenue

Đội bật dual-publish nhưng không dùng stable event ID:

```text
09:00:00  OrderPaid(order-42) → RabbitMQ stream eventId=evt-R-1.
09:00:00  Cùng business event → Kafka eventId=evt-K-9 (UUID mới).
09:00:01  Billing consumer RabbitMQ ghi revenue +125000.
09:00:02  Kafka revenue projection mới ghi revenue +125000.
09:00:03  Dashboard gộp hai projections mà không scope nguồn dữ liệu.
09:00:04  Báo cáo bị nhân đôi.
```

Ngay cả khi `evt-R-1` và `evt-K-9` chứa cùng payload, dedup theo eventId **không phát hiện cùng logical event**. Hơn nữa **hai projections có thể cùng đúng** nếu chúng được lưu trong namespaces riêng, nhưng một dashboard cộng cả hai như hai giao dịch thì sai. Cần xác định **source of truth và cutover boundary**, không chỉ sửa broker.

### 30.4. Các thay đổi để xử lý

1. Tạo `eventId=evt-order-42-paid` một lần trong **transactional outbox**.
2. Gửi cùng event identity tới RabbitMQ/Kafka; giữ `aggregateId=order-42` làm Kafka partition key.
3. Mỗi destination có publish attempt/ACK state riêng, retry same ID.
4. Shadow Kafka projection xây dữ liệu ở **database/table scope riêng**, không cộng ngay vào production financial dashboard.
5. Reconcile event IDs/amounts/aggregate versions giữa hai paths; báo những gaps khác biệt.
6. Cutover tại một barrier/event timestamp/source offset đã được audit, chọn **một source of truth** cho production reporting.
7. Dùng unique business transaction key ở Billing/Revenue, không chỉ eventId, để chịu event IDs khác trong những batch cũ.
8. Khi dự án Kafka chưa đủ SLO/connector/DR, giữ RabbitMQ stream path có khả năng rollback mà không chạy payment effects hai lần.

### 30.5. Architectural Decision Record (ADR) mẫu

| Tiêu chí | Phương án RabbitMQ-only | Phương án Kafka-only | Phương án hybrid |
| --- | --- | --- | --- |
| Operational work queues | Quorum queue tốt | Share group một số trường hợp, thiếu toàn RabbitMQ toolkit | RabbitMQ |
| 7-day event replay | Stream tốt nếu SLO đạt | Kafka tốt | Cả hai/có migration |
| Long remote retention | Cần archive riêng | Tiered với backend phù hợp | Kafka |
| Compacted keyed changelog | Phải tự build projection/snapshot | Topic compaction có sẵn | Kafka |
| CDC/Connect ecosystem | Phải tích hợp adapter/connectors khác | Kafka Connect mạnh | Kafka |
| Stateful windows/joins | App/processor riêng | Kafka Streams/Flink | Kafka |
| Additional ops complexity | Thấp nếu đã có RabbitMQ | Thấp nếu đã có Kafka | **Cao hơn**, cần owner cho bridge |
| Time to value giai đoạn A | Có thể nhanh | Cần setup thêm | Không cần thiết ngay |
| Time to value giai đoạn B | Nhiều custom work | Có thể hợp lý | Thường tốt nhất nếu giữ work queues |

**Kết luận case:** Quyết định kiến trúc có thể **đổi theo thời điểm** mà không mâu thuẫn. RabbitMQ Streams đủ dùng ở giai đoạn A; Kafka tạo giá trị rõ ở giai đoạn B; hybrid chỉ có lợi khi **ranh giới trách nhiệm và dữ liệu rõ**, không phải khi dual-write thiếu kiểm soát.

## 31. Bài thực hành đối chứng RabbitMQ Streams và Kafka

**Yêu cầu môi trường:** RabbitMQ Streams và Kafka là **hai brokers trong lab cô lập**, có vhost/topic test, broker clients Java tương ứng. Kafka share groups yêu cầu version hỗ trợ (4.2+); tiered storage yêu cầu backend triển khai, nếu lab không có thì **thiết kế trên giấy hoặc dùng mock**, không bật remote store vội. Không tác động production, không gửi payment/email thật, không phá disk/mất quorum trên shared cluster. Ghi **eventId, source/target offset, partition, consumer group, publish ACK/UNKNOWN và business effect count** sau mỗi bài.

### Bài 1 — Cùng một event được replay trên cả hai brokers

1. Tạo RabbitMQ stream `orders.lab.stream` retention test, Kafka topic `orders.lab` hai partitions.
2. Publish 10 events mang `eventId=evt-1..evt-10`, `orderId` làm key.
3. Consumer A đọc từ đầu RabbitMQ stream; consumer B Kafka `auto.offset.reset=earliest` với group mới.
4. Restart reader với điểm bắt đầu từ đầu còn retained.
5. Xác minh cả hai đều có thể đọc lại event history.

**PASS:** replay có trên cả hai; business dedup chưa được bảo đảm chỉ vì broker cho replay.

### Bài 2 — So sánh stream offset và Kafka partition offset

1. Ghi Rabbit stream offset, Kafka `(topic, partition, offset)` của mỗi eventId.
2. Sắp xếp theo `eventId`/`aggregateVersion` bên ngoài.
3. Kiểm hai hệ cấp các offsets khác nhau và Kafka có nhiều partition namespaces.
4. Tạo bảng mapping eventId → positions.

**PASS:** không dùng Rabbit offset để commit Kafka group offset.

### Bài 3 — RabbitMQ exchange routing

1. Tạo `orders.events` topic exchange RabbitMQ.
2. Bind `order.*` tới stream A, `order.paid` tới queue B.
3. Publish `order.created`, `order.paid`, `payment.failed`.
4. Kiểm chỉ targets có binding phù hợp nhận events.
5. Thêm binding cho subscriber mới mà không sửa producer.

**PASS:** broker-side routing là điểm mạnh riêng của RabbitMQ.

### Bài 4 — Kafka producer partitioning theo key

1. Tạo topic 3 partitions.
2. Publish `OrderCreated/OrderPaid/OrderShipped` cùng key `order-42`.
3. Kiểm events cùng key đi vào một partition trong cùng partitioning configuration.
4. Thử các keys khác và quan sát phân phối.
5. Ghi rõ version/key serialization để test không kết luận chung mọi partitioners.

**PASS:** Kafka partition routing theo producer key, không qua RabbitMQ exchange.

### Bài 5 — RabbitMQ retention theo age/bytes

1. Cấu hình stream lab với small `max-length-bytes`.
2. Publish records đủ lớn làm segment rotation.
3. Ghi earliest retained offset và latest append offset.
4. Consumer chậm đọc từ offset đã bị cleanup.
5. Kiểm ứng dụng phát hiện **retention gap**, không âm thầm skip.

**PASS:** RabbitMQ retention theo segments, không chờ reader chậm.

### Bài 6 — Kafka delete retention

1. Tạo topic lab `cleanup.policy=delete`, retention ngắn phù hợp môi trường.
2. Publish records và quan sát log start offset sau segment cleanup.
3. Consumer group cũ thử resume trước log start.
4. Kiểm error/reset policy và lưu evidence về records đã mất.

**PASS:** Kafka cũng không giữ lịch sử vô hạn chỉ vì có offsets.

### Bài 7 — Kafka compaction khác RabbitMQ byte retention

1. Tạo Kafka compacted topic test với key `user-42`.
2. Publish nhiều versions của cùng key, thêm `user-43`.
3. Quan sát cleanup/compaction theo segment và schedule; không mong xóa tức thời.
4. Tạo Rabbit stream với cùng data, quan sát không tự giữ latest value theo key.
5. Thiết kế PostgreSQL projection nếu muốn Rabbit làm keyed latest state.

**PASS:** compaction là primitive riêng, không phải Rabbit `max-age`.

### Bài 8 — Kafka tiered storage: review cấu hình an toàn

1. Xem Apache Kafka 4.4 tiered storage docs.
2. Xác nhận lab có `RemoteStorageManager` implementation hỗ trợ hay chưa.
3. Nếu chưa có, mô phỏng config và sizing; **không** enable topic remote storage.
4. Nếu có cluster staging đã cấp phép, test fetch historical segment qua remote tier.
5. So sánh Rabbit local retention + external archive solution.

**PASS:** không tuyên bố tiered storage chạy out-of-box khi thiếu backend.

### Bài 9 — Nhiều consumer groups đọc độc lập

1. RabbitMQ stream: tạo `billing-reader` và `audit-reader`, mỗi name/checkpoint riêng.
2. Kafka: tạo `billing-group` và `audit-group`, cùng topic nhưng offsets riêng.
3. Cho Billing tiến tới tail, Audit dừng giữa history.
4. Kiểm Billing không làm Audit skip hoặc mất retention một cách tự động.
5. Giám sát lag/retention headroom của từng group.

**PASS:** reader progress độc lập trong cả hai hệ.

### Bài 10 — Kafka regular group vs share group

1. Tạo Kafka topic 2 partitions.
2. Với regular group, chạy 4 consumers, quan sát partition assignment/idle members.
3. Trên Kafka version hỗ trợ share group, chạy **KafkaShareConsumer** lab với record-level acquisitions.
4. Kiểm hơn 2 share consumers có thể nhận work và ACK/release theo API.
5. Đối chiếu thời hạn lock/duplicate delivery khi consumer crash.

**PASS:** share groups không bị giới hạn parallelism giống regular group, nhưng không có RabbitMQ DLX/TTL tương đương.

### Bài 11 — Replay sau DB commit trước checkpoint

1. Consumer Rabbit stream hoặc Kafka đọc `evt-11`.
2. DB transaction insert unique processed marker và update projection.
3. Inject crash trước khi commit offset.
4. Restart, đọc lại `evt-11`.
5. Kiểm business effect count vẫn 1.

**PASS:** broker replay không tương đương duplicate business effect khi có idempotency.

### Bài 12 — RabbitMQ named producer dedup

1. Trên native stream lab, named producer `"bridge-lab-1"`.
2. Publish IDs 1,2,3 theo thứ tự; retry ID 3.
3. Quan sát broker có thể lọc repeated publishing ID.
4. Tạo lab riêng thử publish ID 10 rồi ID 4 **chưa từng append**.
5. Ghi nguy cơ event 4 bị lọc nhầm do high-watermark.

**PASS:** cần strict monotonic producer publishing IDs và durable sequence owner.

### Bài 13 — Kafka idempotent producer không giải quyết duplicate business event

1. Publish `evt-13` qua một Kafka producer có `enable.idempotence=true`, simulated retry cùng record.
2. Quan sát producer/broker sequence protection trong lab.
3. Tạo **hai separate Kafka producers** phát cùng logical `evt-13`.
4. Kiểm Kafka vẫn có thể chứa hai records từ hai producers.
5. Consumer dùng `(group,eventId)` marker để tránh business effect trùng.

**PASS:** idempotent producer bảo vệ đúng session/identity contract, không global event dedup.

### Bài 14 — Mất destination confirm trong bridge Rabbit → Kafka

1. Source Rabbit stream chứa `evt-14` ở offset 140.
2. Bridge publish Kafka rồi mock mất ACK trước source checkpoint.
3. Bridge restart, đọc lại source offset 140.
4. Publish same `eventId=evt-14`; Kafka có thể có duplicate record.
5. Kafka sink consumer idempotent xử lý chỉ một business operation.

**PASS:** không checkpoint source trước target confirmed; retry có stable eventId.

### Bài 15 — Mất Rabbit publisher confirm trong bridge Kafka → Rabbit

1. Kafka topic chứa `evt-15`.
2. Bridge đọc Kafka, publish qua Rabbit AMQP với `mandatory=true` và confirm.
3. Mock Rabbit ACK bị mất sau khi message đã route/accepted.
4. Không commit Kafka offset tới khi biết outcome hoặc có durable recovery case.
5. Re-publish cùng event ID; Rabbit consumer dùng inbox dedup.

**PASS:** không kết luận Rabbit message thất bại chỉ từ publisher timeout.

### Bài 16 — Kafka Streams exactly-once vs external side effect

1. Tạo Kafka Streams topology đơn giản source `orders.lab` → output `orders.summary.lab`.
2. Cấu hình `processing.guarantee=exactly_once_v2` trên Kafka staging hỗ trợ.
3. Gây restart sau processing/transaction boundary; kiểm output/offset consistency.
4. Thêm external email mock sau transform; inject timeout sau provider accepted.
5. Chứng minh Kafka transaction **không rollback email mock**.

**PASS:** EOS Kafka read-process-write có giới hạn giao dịch rõ ràng.

### Bài 17 — Rabbit effectively-once transform

1. Tạo source stream, output stream, named output producer.
2. Lấy source offset làm publishing ID theo điều kiện **một input → một output**.
3. Inject crash sau append output nhưng trước checkpoint source.
4. Replay source offset và kiểm output duplicate có thể bị broker lọc.
5. Thử one-to-many outputs, thảo luận vì sao cần mapping IDs/phối hợp phức tạp hơn.

**PASS:** hiểu kỹ thuật effectively-once có điều kiện, không đồng nhất Kafka transactions.

### Bài 18 — Migration Rabbit → Kafka bị đảo thứ tự

1. Source stream có offsets 100–200 và đang live append.
2. Backfill Kafka 100–150 trong khi live producer phát event 201 vào Kafka.
3. Kiểm Kafka có thể nhận event 201 trước 151.
4. Cài **cutover barrier** hoặc aggregate version gate.
5. Đối soát `orderId`, `aggregateVersion`, `eventId`.

**PASS:** dual-write/backfill không tự duy trì total order.

### Bài 19 — Migration Kafka → Rabbit giữ schema nhưng mất compaction

1. Kafka compacted topic chứa user state keyed updates.
2. Bridge records sang Rabbit stream với `max-age`.
3. Publish nhiều versions của cùng user.
4. Kiểm Rabbit stream giữ versions trong cửa sổ retention, **không tự giữ only latest by key**.
5. Thiết kế projection snapshot/DB state và retention policy mới.

**PASS:** không coi Rabbit age retention tương đương Kafka log compaction.

### Bài 20 — Kafka share group không tự tạo DLX

1. Với Kafka share-group lab hỗ trợ, tạo một poison record.
2. Share consumer phân loại lỗi và dùng `REJECT` theo API/chính sách phù hợp.
3. Kiểm record bị terminal trong share group nhưng **không tự xuất hiện trong RabbitMQ DLQ**.
4. Ghi durable error case hoặc publish quarantine topic với broker ACK.
5. Đối chiếu RabbitMQ quorum queue reject/DLX policy trong lab riêng.

**PASS:** hiểu record-level ACK không tương đương toàn bộ RabbitMQ work-queue toolkit.

### Bài 21 — Benchmark throughput không thiên lệch

1. Tạo cùng payload size, data volume, replication factor, consumers và TLS cho hai hệ.
2. Chạy Rabbit **native Stream protocol**, không so AMQP publish từng record với Kafka batched producer.
3. Dùng Kafka producer batching/acks và Rabbit publisher confirmations tương ứng, ghi config.
4. Đo p50/p95/p99 publish ACK, records/s, disk/network, reader lag.
5. Chạy thêm catch-up/backlog test với readers chậm.
6. Viết kết luận trong phạm vi **hardware/workload**, không khái quát mọi hệ thống.

**PASS:** benchmark có cấu hình và dữ liệu đủ để người khác tái lập.

### Bài 22 — Retention và storage cost model

1. Chọn workload giả `10k records/s`, avg 500 bytes, retention 30 ngày.
2. Tính logical bytes; ước lượng local replicated bytes cho RF=3.
3. Xem Kafka hot/remote tier cost khi backend supported, bao gồm object store requests/egress.
4. Xem Rabbit Streams local storage + archive pipeline cost.
5. Thêm peak rate 3x, concurrent readers, compression giả định có căn cứ.
6. Đánh giá metric/failure khi disk alarm và readers mất retention.

**PASS:** dự toán tổng chi phí, không chỉ giá disk lý thuyết.

### Bài 23 — Schema evolution liên nền tảng

1. Tạo event schema v1 `OrderPaid` có `amountMinor/currency`.
2. Thêm schema v2 field `captureRequestId`, xác định default/compatibility.
3. Publish một batch v1 và v2 qua bridge.
4. Kiểm Java/Spring consumers đọc an toàn hoặc quarantine schema chưa hỗ trợ.
5. Giữ same `eventId`, không randomize vì schema chuyển đổi.

**PASS:** schema changes không tạo business operation mới hay làm rơi events.

### Bài 24 — Chọn kiến trúc bằng ADR có chứng cứ

1. Viết một yêu cầu 10 ngày history/5 readers/filter-map/đã có RabbitMQ.
2. Viết một yêu cầu 24 tháng replay/compaction/CDC/joins/40 source systems.
3. Lập decision matrix Rabbit-only, Kafka-only, Hybrid.
4. Gắn SLO, TCO, connector availability, schema governance, DR, migration risk.
5. Đề xuất lựa chọn **cho từng giai đoạn**, không có một đáp án tuyệt đối.
6. Chứng minh bằng POC và các failure injections cần thiết.

**PASS:** chọn dựa trên requirements và operations, không dựa trên nhãn thương hiệu.

### Ma trận nghiệm thu lab

| Hạng mục | Bằng chứng |
| --- | --- |
| Log/replay | Cả hai đọc lại dữ liệu còn retained |
| Mapping | Offset Kafka/Rabbit được giữ namespace riêng |
| Routing | Rabbit broker-side bindings, Kafka producer partition key |
| Compaction | Kafka keyed clean-up, Rabbit retention không thay thế |
| Long history | Tiered backend requirement và archive plan được kiểm |
| Consumers | Regular groups/SAC/share groups đúng semantics |
| Producer dedup | Named publishing IDs/ Kafka producer sequence có giới hạn |
| EOS | Kafka transaction/Rabbit effectively-once có phạm vi rõ |
| Bridge | Source checkpoint sau target ACK, duplicate được dedup |
| Migration | Không tự làm mất per-key order hoặc old retained data |
| Monitoring | Lag, earliest retained, storage, p99 confirms |
| ADR | Có SLO, TCO, ops owners, risks và benchmark |

## 32. Câu hỏi ôn tập và bài tập phỏng vấn kiến trúc

1. Vì sao câu “RabbitMQ chỉ có queues, Kafka chỉ có logs” không còn chính xác?
2. RabbitMQ stream khác quorum work queue ở điều gì khi consumer đã ACK?
3. Kafka share groups được đưa vào để giải quyết giới hạn nào của regular consumer groups?
4. Kafka 4.2+ share group có per-record acknowledgement không?
5. Kafka share group có làm Kafka records biến mất khỏi disk ngay khi ACK không?
6. Một RabbitMQ stream tương đương chính xác một Kafka topic hay một partition? Giới hạn của mapping này là gì?
7. RabbitMQ super stream và Kafka partitioned topic giống và khác ở đâu?
8. Có thể chuyển `RabbitMQ offset=700` thành `Kafka offset=700` mà vẫn giữ vị trí event không?
9. RabbitMQ exchange/bindings khác Kafka producer partitioning thế nào?
10. `mandatory=true` của AMQP có bắt thiếu một RabbitMQ stream đích khi một queue khác vẫn match không?
11. Một event vào ba RabbitMQ streams có nhân storage tương tự ba copies không?
12. RabbitMQ Streams và Kafka đều hỗ trợ replay trong điều kiện nào?
13. Kafka log compaction có ý nghĩa gì đối với một keyed changelog?
14. Kafka compaction có ngay lập tức giữ đúng một record/key không?
15. Vì sao compaction có thể sai cho audit event history bất biến?
16. RabbitMQ Stream `max-age=7D` có tương đương Kafka `cleanup.policy=compact` không?
17. Khi nào nên dùng Rabbit stream + PostgreSQL projection thay vì Kafka compacted topic?
18. Tiered storage Kafka giúp gì khi history nhiều tháng/năm?
19. Apache Kafka OSS 4.4 có remote object-store implementation tự chạy out-of-box không?
20. Kafka tiered storage có phải archival vĩnh viễn không?
21. Nếu Kafka total retention đã xóa record, remote tier có chắc còn record ấy không?
22. RabbitMQ stream chỉ giữ local segments muốn lưu 18 tháng nên thiết kế thêm gì?
23. RabbitMQ native Stream clients dùng cùng Kafka wire protocol không?
24. RabbitMQ Stream plugin khác việc AMQP 0-9-1 khai báo queue type stream ở điểm nào?
25. Kafka Streams Java library khác Kafka broker ở điểm nào?
26. Kafka Connect có thực sự là một phần của Apache Kafka ecosystem không? Connector nào cần được kiểm?
27. Flink/ksqlDB có tự có trong mỗi Kafka broker không?
28. Kafka Streams `exactly_once_v2` bảo đảm trong phạm vi nào?
29. Kafka transaction có rollback một email đã gửi qua provider ngoài Kafka không?
30. RabbitMQ effectively-once stream processing dùng quan hệ nào giữa source offset và output publishing ID?
31. Vì sao one-input-many-output cần coordination/idempotency phức tạp hơn?
32. Native RabbitMQ producer dedup theo những giá trị nào? Có bật mặc định bởi `messageId` không?
33. Nếu named Rabbit publisher gửi ID 10 rồi ID 4 chưa từng append, rủi ro gì?
34. Kafka idempotent producer có dedup hai events business từ hai producers độc lập không?
35. Kafka producer `acks=all` nghĩa là fsync tất cả physical disks không?
36. Kafka `min.insync.replicas` ảnh hưởng khả năng xác nhận thế nào?
37. RabbitMQ quorum queue publisher confirm khác RabbitMQ stream confirm về disk flush như thế nào?
38. Vì sao replicated logs ở cả hai không thay backup/DR?
39. Trong regular Kafka group, parallel active members có bị giới hạn theo partition count không?
40. Kafka share groups có giải quyết hoàn toàn TTL/delay/DLX/priority của RabbitMQ work queues không?
41. Single Active Consumer của RabbitMQ stream có bảo đảm external side effect exactly-once không?
42. Tại sao `orderId` nên dùng làm partition key khi cần per-order ordering?
43. Có total order giữa các Kafka partitions hoặc các RabbitMQ super stream partitions không?
44. Khi backfill Rabbit → Kafka trong lúc vẫn live publish, có thể xuất hiện out-of-order như thế nào?
45. Tại sao checkpoint source bridge phải sau target ACK/confirm?
46. Nếu bridge crash sau target ACK trước checkpoint, chuyện gì xảy ra?
47. Vì sao schema registry và event envelope phải được thiết kế riêng với broker?
48. Kafka consumer lag nhỏ có đủ chứng minh business operation completed không?
49. Retention gap phát hiện thế nào ở mỗi broker, và nên phục hồi bằng gì?
50. Nêu ba yêu cầu khiến Kafka tạo lợi ích rõ so với RabbitMQ Streams đã vận hành.
51. Nêu ba yêu cầu khiến RabbitMQ Streams đủ dùng mà không cần thêm Kafka.
52. Một topic có `cleanup.policy=compact` migrate thẳng sang Rabbit stream `max-age` có cùng semantics không?
53. Vì sao routing bằng Kafka topic name regex không giống RabbitMQ headers exchange?
54. Managed Kafka có luôn rẻ hơn self-managed RabbitMQ không? Cần tính những gì?
55. Tại sao so benchmark Kafka producer batched với RabbitMQ AMQP per-message wait confirm là không công bằng?
56. Khi nhiều consumers đọc cùng history, cần tính network read amplification nào?
57. Kafka share group per-record ACK có nghĩa record đã bị xóa khỏi topic không?
58. Một Kafka Streams join window phức tạp có thể làm trên Rabbit stream không, và ai sẽ sở hữu compute engine?
59. Kafka offset consumer group cũ có thể được copy số nguyên vào RabbitMQ consumer offset store không?
60. Trong ADR chọn broker, vì sao có thể đúng khi chọn Rabbit-only năm đầu và hybrid năm sau?

### Gợi ý trả lời trọng tâm

| Câu | Đáp án ngắn |
| --- | --- |
| 1 | RabbitMQ có streams/super streams; Kafka có share groups |
| 2 | Stream non-destructive, quorum work queue ACK hoàn tất work item |
| 3 | Work sharing hơn số partitions, per-record acquisitions |
| 4 | Có trong phiên bản hỗ trợ |
| 5 | Không, topic retention quyết định disk lifetime |
| 6 | Stream gần partition nhưng là object có tên riêng |
| 7 | Đều partitioned log, topology/identity/protocol khác |
| 8 | Không, offsets của hai brokers độc lập |
| 9 | Broker-side selective routing vs producer topic/partition choice |
| 10 | Không, mandatory chỉ hoàn toàn unroutable |
| 11 | Có thể lưu nhiều logical copies, phải tính targets |
| 12 | Khi record vẫn trong retention và reader chọn offset đúng |
| 13 | Giữ latest value theo key qua log cleaner |
| 14 | Không; compaction là asynchronous/segment-based |
| 15 | Có thể mất intermediate historical updates |
| 16 | Không; age retention khác keyed compaction |
| 17 | Khi cần latest state đơn giản, không cần broker compaction |
| 18 | Tách hot local disk và remote historical segments |
| 19 | Không; cần RemoteStorageManager backend phù hợp |
| 20 | Không; total retention/remote policy vẫn áp dụng |
| 21 | Không; đã hết total retention không tự tồn tại ở remote |
| 22 | Archive/object store/snapshot/replay service riêng |
| 23 | Không; hai binary protocols khác |
| 24 | Native plugin cho dedup/tracking/superstream interfaces |
| 25 | Java stream-processing library, không phải broker |
| 26 | Có; kiểm từng source/sink connector và support |
| 27 | Không; compute engines/services riêng |
| 28 | Kafka source offsets, outputs, state trong Kafka transaction |
| 29 | Không; external side effects nằm ngoài Kafka transaction |
| 30 | Source offset/ID ánh xạ output publishing ID và broker dedup |
| 31 | Một offset không đủ ID nhiều outputs; cần sequence/state |
| 32 | Stream + producerName + publishingId; không tự do messageId |
| 33 | ID 4 có thể bị lọc dù chưa từng append |
| 34 | Không; producer identity/sequence không business identity |
| 35 | Không mặc định fsync all disks |
| 36 | ISR dưới minISR có thể khiến acks=all fail |
| 37 | Quorum queue fsync-before-confirm mạnh hơn stream confirm |
| 38 | Không bảo vệ khỏi xóa nhầm, vùng mất, bad data hoặc retention |
| 39 | Có với regular group partition assignment |
| 40 | Không, toolkit và disk lifecycle khác |
| 41 | Không; replay sau crash còn cần idempotency |
| 42 | Stable aggregate key giúp cùng order vào partition |
| 43 | Không, chỉ per-partition ordering |
| 44 | Live event đến target trước backfill events cũ |
| 45 | Tránh commit source progress khi target chưa durably accepted |
| 46 | Replay có thể tạo duplicate ở target |
| 47 | Serialization/version/schema governance là domain contract |
| 48 | Không; offset advance khác external business completion |
| 49 | Earliest retained/log start vượt checkpoint; archive/repair |
| 50 | Compaction, tiered, Connect, stateful Kafka Streams là các ví dụ |
| 51 | Short replay, few readers, Rabbit routing/work queues có sẵn |
| 52 | Không; phải thêm projection/snapshot/compaction replacement |
| 53 | Regex chọn topic names; Rabbit bind có thể chọn theo metadata |
| 54 | Không; tính ops, storage, connector, egress, migration, DR |
| 55 | Batching và ACK semantics/hardware không tương đương |
| 56 | Ingress bytes × full-reader groups, trừ filtering/optimization |
| 57 | Không, Kafka topic vẫn giữ tới retention |
| 58 | Có thể với engine/app bổ sung, không có Kafka Streams DSL tự động |
| 59 | Không, namespace/protocol/checkpoint contract khác |
| 60 | Nhu cầu và platform capabilities thay đổi theo giai đoạn |

## 33. Những sai lầm thiết kế cần phát hiện trước khi chọn platform

| Nhầm lẫn | Hậu quả | Cách sửa |
| --- | --- | --- |
| “RabbitMQ không replay được” | Thêm Kafka khi chưa có yêu cầu thật | Đánh giá RabbitMQ Streams/super streams |
| “Kafka không có queueing” | Bỏ qua share groups phiên bản mới | Đánh giá Kafka 4.2+ feature matrix |
| “Share group giống RabbitMQ quorum queue y hệt” | Kỳ vọng TTL/DLX/delay không được đáp ứng | Test per-record acquisition, retry, routing và retention |
| “RabbitMQ stream = Kafka topic” | Sai partitioning/offset semantics | Mapping stream ~ partition, super stream ~ topic có giới hạn |
| “Một số offset có thể chuyển broker” | Replay sai/mất event | EventId mapping, target offset riêng |
| “Kafka key tự làm unique event” | Duplicate domain events lọt qua | Producer idempotence + consumer business dedup |
| “Rabbit `messageId` bật producer dedup” | Duplicate appends | Native named producer + publishing ID hoặc app dedup |
| “Rabbit named publisher có thể phát ID ngẫu nhiên” | Broker có thể lọc records hợp lệ | Strictly monotonic sequence |
| “Kafka exactly_once_v2 bảo đảm gateway charge một lần” | Double charge | External idempotency + reconciliation |
| “Rabbit effectively-once áp cho mọi multi-source pipeline” | Output thiếu/trùng | Hiểu mapping input→output và state coordination |
| “Kafka `acks=all` luôn majority fsync” | Đánh giá sai data safety | ISR/minISR và disk-flush fault model |
| “Rabbit Stream confirm giống quorum queue fsync confirm” | Overstate durability | Chọn queue type theo yêu cầu |
| “Replication là backup” | Mất dữ liệu khi xóa nhầm/site failure | DR/backup/restore tests |
| “Compaction = event history đầy đủ” | Mất intermediate state transitions | Audit log độc lập |
| “Rabbit age retention = Kafka compaction” | Không có latest-per-key guarantee | DB projection hoặc Kafka compacted topic |
| “Kafka tiered tự hoạt động khi bật flag” | Service không start/cấu hình lỗi | RemoteStorageManager backend/metadata tests |
| “Tiered storage = lưu trữ vĩnh viễn” | Retention xóa records cũ | Total retention + archive controls |
| “Schema Registry là Kafka broker built-in” | Thiếu component/schema ownership | Provision registry nếu cần |
| “Flink/ksqlDB luôn đi kèm Kafka” | Dự toán thiếu compute infra | Tính engine riêng |
| “RabbitMQ có Kafka wire protocol” | Client không connect được | Client adapter/bridge |
| “Bridge exactly-once giữa hai brokers vì đều có ACK” | Mất/duplicate ở crash windows | Outbox, per-target state, idempotency |
| “Dual publish có global atomic commit” | Một target có event, target khác không | Mỗi destination ack/status riêng |
| “Live + backfill giữ order tự nhiên” | Event mới vượt event cũ | Barrier/per-key version/ordering |
| “Một global processed(eventId) cho mọi groups” | Một service chặn service khác | Scope `(group,eventId)` |
| “Checkpoint source trước target ACK” | Mất logical event khi crash | Target confirmed trước source progress |
| “Consumer lag thấp = business success” | Thất lạc side effect bên ngoài | Business operation completion metrics |
| “Benchmark records/s đo luôn khả năng chịu lỗi” | P99 outage/recovery kém | Failover/catch-up/DR testing |
| “Một stream nhiều readers không có read cost” | Disk/network bão hòa | Batching/filtering/read capacity |
| “Kafka nhiều partitions luôn tốt hơn” | Metadata, rebalances, tiny batches | Đo throughput và partition strategy |
| “Bật SAC nghĩa xử lý chỉ một lần” | Replay tạo duplicate | Unique effect key/checkpoint |
| “`mandatory=true` chứng minh đầy đủ mọi Rabbit routes” | Thiếu một binding nhưng ACK success | Topology contract tests |
| “Work command nào cũng nên vào Kafka topic log” | Retry/TTL/DLX complexity tăng | RabbitMQ quorum queue hoặc Kafka share group với contract rõ |
| “Bắt buộc chọn một broker cho mọi hệ” | Ép công nghệ không phù hợp | Hybrid khi lợi ích vượt ops/bridge cost |

### Nguyên tắc review quyết định

Trước khi một kiến trúc sư đề nghị **thêm Kafka** hay **chuyển toàn bộ khỏi Kafka**, yêu cầu **cụ thể hóa tính năng mà phương án hiện tại không đáp ứng**, **bằng chứng benchmark/POC**, **mức độ khác biệt về độ bền và vận hành**, và **migration/rollback plan**. Thiếu một trong các phần ấy, quyết định dễ bị chi phối bởi xu hướng thay vì nhu cầu.

## 34. Checklist production: chọn và kết hợp RabbitMQ Streams với Kafka

| Câu hỏi | Tiêu chí nghiệm thu |
| --- | --- |
| Đã ghi business goal và data contracts? | Có use case/replay/side-effect definitions |
| Đã kiểm RabbitMQ version hỗ trợ stream/superstream/SAC? | Có version/support matrix |
| Đã kiểm Kafka version nếu cần share groups? | Có Kafka 4.2+ và client compatibility |
| Đã xác định workload là event history hay work item? | Có queue-vs-log design rationale |
| Có stream retention SLA rõ theo thời gian? | Có downtime + catch-up + margin |
| Có stream byte budget theo peak rate và replication? | Có sizing/alert |
| Có yêu cầu keyed compaction thực sự? | Có compaction proof/use case |
| Nếu dùng Rabbit cho keyed state, projection/snapshot owner là ai? | Có design và recovery |
| Có nhu cầu remote tier nhiều tháng/năm? | Có total/local retention và cost model |
| Kafka remote storage backend có được hỗ trợ/vận hành? | Có `RemoteStorageManager` vendor implementation |
| Có tính object storage/egress/request/lifecycle cost? | Có total cost, không chỉ broker disk |
| Có yêu cầu Kafka Streams/Flink stateful joins/window? | Có POC/stateful recovery tests |
| Có Kafka Connect source/sink connectors được support? | Có matrix và data quality tests |
| Có schema registry/compatibility policy nếu cần? | Có owner, HA và schema tests |
| Có stable `eventId`, aggregateVersion, partition key? | Có domain contract |
| Có phân biệt Rabbit offset và Kafka topic-partition offset? | Có namespace/mapping ledger |
| Đã chọn partition count theo scaling và ordering? | Có POC và resharding plan |
| Có kiểm key routing tới đúng partitions? | Có tests theo aggregateId |
| Có phân biệt Rabbit exchange và Kafka topic subscription? | Có topology docs |
| Có `mandatory` returns + binding contract cho Rabbit path? | Có, không coi partial route là success |
| Có Rabbit native Stream protocol nếu cần producer dedup/filtering? | Có plugin/port/TLS/advertised hosts |
| Rabbit producer publishing IDs tăng đúng và có owner? | Có monotonic sequence/recovery tests |
| Kafka producer idempotence/acks/minISR được cấu hình? | Có topic broker policy và failover tests |
| Có ghi đúng fsync/durability fault model? | Có Rabbit stream/quorum vs Kafka comparison |
| Có backup/DR ngoài replication và retention? | Có restore drills, RPO/RTO |
| Kafka regular/share consumer groups được chọn đúng? | Có acceptance tests |
| Rabbit SAC/checkpoint behavior được hiểu đúng? | Có restart/replay tests |
| Có offset checkpoint sau business commit? | Có crash-window integration tests |
| Có contiguous offset barrier khi xử lý parallel? | Không skip gaps |
| Consumer dedup theo group+eventId/business operation? | Có DB unique constraint |
| Kafka EOS chỉ được tuyên bố trong phạm vi Kafka txn? | Có tài liệu giới hạn external effect |
| Rabbit effectively-once có điều kiện input/output mapping? | Có test replay và dedup |
| Có durable error lane cho poison events? | Có retries/quarantine/owners |
| Có flow-control/in-flight budgets trên cả hai brokers? | Có capacity/rate controls |
| Có monitoring consumer lag và retention headroom? | Có alerts theo group/partition |
| Có theo dõi publisher confirmed/unknown/returns? | Có SLO và runbooks |
| Có monitoring remote tier/compaction nếu Kafka dùng? | Có lag, failed uploads, cleaner alarms |
| Có monitoring Rabbit stream member health/replica placement? | Có broker dashboards |
| Có benchmark batches, TLS, RF, failure workload tương ứng? | Có report tái lập |
| Có giải thích selected feature thiếu ở platform hiện tại? | Có ADR và tradeoff |
| Có cân nhắc managed vendor cost và internal SRE skills? | Có TCO/ownership |
| Có per-target outbox state khi dual-publish? | Có retry status Rabbit/Kafka riêng |
| Bridge checkpoint source sau destination confirmation? | Có crash injection tests |
| Bridge giữ stable eventId/schema key, không đổi theo retry? | Có payload integrity checks |
| Có đối soát target event IDs và source ranges? | Có counts/checksums/gap metrics |
| Có plan backfill/live event ordering barrier? | Có per-key ordering tests |
| Có shadow consumers/projections trước cutover? | Có isolated datasets và metrics |
| Có rollback/cutover owner, not both external effects? | Có reversible deployment plan |
| Có PII/tenant security cho cả brokers và remote store? | Có ACL/TLS/IAM/retention review |
| Có documentation “what success means”? | `BROKER_CONFIRMED` khác `BUSINESS_COMPLETED` |

### Pull request / ADR review ngắn

Hỏi mười câu:

1. **Tính năng nào Kafka có mà RabbitMQ Streams không đáp ứng được hợp lý**, hoặc ngược lại?
2. **Retention/compaction/tiered** có đúng data lifecycle cần thiết, đã tính dung lượng/chi phí chưa?
3. **Source of truth** nằm ở đâu khi hai brokers cùng có event?
4. **Event ID và partition key** ổn định qua retry/bridge/resharding không?
5. **Nếu target ACK mất**, outbox và consumer dedup xử lý ra sao?
6. **Nếu checkpoint sai**, có archive/snapshot/reconciliation không?
7. **Exactly-once** tuyên bố trong phạm vi nào, external effects có lũy đẳng không?
8. **Share group/SAC/regular group** có đúng ordering/work semantics không?
9. **Kafka Connect/Streams/Schema Registry** có owner, version và failure monitoring thật không?
10. **Rollback** có thể thực hiện mà không nhân payment/email/ledger effect không?

Khi mọi câu có bằng chứng từ POC, metrics và failure tests, quyết định mới đủ sức đứng vững trước sự cố production.

## 35. Tổng kết: ranh giới là năng lực nền tảng và trách nhiệm vận hành

**RabbitMQ Streams và Kafka có phần lõi giống nhau hơn nhiều người nghĩ.** Cả hai đều có replicated append-only logs, partitions/offsets, replay, retention, batching, page cache và nhiều consumer groups đọc độc lập. RabbitMQ Streams không còn là “queue giả làm log”, và Kafka cũng không hoàn toàn thiếu work-queue semantics khi các phiên bản mới có share groups.

Ranh giới quan trọng nằm ở **các khả năng vượt ngoài append/read**:

- **RabbitMQ Streams có lợi thế trong một hệ đã dùng RabbitMQ**: broker-side exchanges/bindings/filtering, đa giao thức AMQP/MQTT/STOMP, fan-out/replay ngắn hoặc trung hạn, kết hợp dễ với quorum work queues có ACK, retry/DLX và operational routing.
- **Kafka platform có lợi thế khi bài toán là data backbone**: keyed log compaction, tiered remote storage được hỗ trợ, Kafka Streams DSL và state stores, Kafka Connect ecosystem, long-history replay, stateful joins/windows và hệ thống data engineering nhiều đội.
- **Kafka share groups** giúp phân phối work ở mức record, nhưng không tự thay thế đầy đủ RabbitMQ queues với message TTL/priority/delay/DLX và một số khả năng broker routing. **RabbitMQ stream SAC** cũng không tự tương đương toàn bộ Kafka consumer group/share group protocols.
- **Kafka transactions và RabbitMQ effectively-once** có giá trị cho read-process-write trong các điều kiện của chúng, nhưng **không tự bảo đảm exactly-once với payment gateway, email/SMS, PostgreSQL khác transaction hoặc các external side effects**.
- **Durability phải đọc theo fault model**: RabbitMQ Stream confirm và Kafka `acks=all` không đồng nghĩa quorum queue fsync-before-confirm; replication không là backup/DR.

Chọn **RabbitMQ Streams** khi những yêu cầu replay/fan-out/retention/throughput thực tế có thể được đáp ứng bằng broker đã có với chi phí thấp và rủi ro vận hành chấp nhận được. Chọn **Kafka** khi log compaction, remote tier, connector catalog, xử lý trạng thái hay operational standard của tổ chức tạo ra giá trị đo được. Chọn **hybrid** khi cần cả event data backbone và operational work queues — nhưng phải trả chi phí **bridge, dual-publish, schema/identity mapping, checkpoint, đối soát và rollback**.

**Không có công nghệ nào tự “xóa” distributed failure windows.** Một kiến trúc đạt chuẩn production cần `eventId` ổn định, business idempotency, retention và offset contracts, publisher confirms, source checkpoint sau durable target acceptance, consumer lag/retention alert, có thể replay/rebuild an toàn, DR runbook và POC đo đúng workload.

### Tài liệu tham khảo chính thức và nguồn kiểm chứng

**RabbitMQ:**

- [RabbitMQ – RabbitMQ vs Apache Kafka](https://www.rabbitmq.com/docs/compare/kafka): so sánh cập nhật về stream/queue, Kafka share groups, compaction, tiered storage, protocol, durability; đây là góc nhìn do RabbitMQ công bố nên cần đối chiếu tài liệu Kafka.
- [RabbitMQ – Streams and Super Streams](https://www.rabbitmq.com/docs/streams): append-only log, offsets, retention, replication, super streams, SAC và các queue differences.
- [RabbitMQ – Stream Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): khả năng native vs AMQP 0-9-1, broker offset tracking và producer dedup.
- [RabbitMQ – Stream Plugin](https://www.rabbitmq.com/docs/stream): binary protocol, listeners, networking.
- [RabbitMQ – Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): leader discovery, endpoint/connection metadata.
- [RabbitMQ – Stream Filtering](https://www.rabbitmq.com/docs/stream-filtering): chunk Bloom filtering, AMQP filter expressions, phạm vi hỗ trợ.
- [RabbitMQ – Effectively-Once Stream Processing](https://www.rabbitmq.com/docs/stream-effectively-once-processing): output publishing IDs gắn source offsets và giới hạn read-process-write pattern.
- [RabbitMQ – Publisher Confirms and Consumer Acks](https://www.rabbitmq.com/docs/confirms): broker confirms khác business completion.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): work-queue replication, durability và ACK semantics.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): monitoring/metrics/diagnostics.
- [RabbitMQ – Java Stream Client](https://github.com/rabbitmq/rabbitmq-stream-java-client): native API source/Javadocs và examples.
- [Spring AMQP – RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): Spring `RabbitStreamTemplate`, `StreamListenerContainer`.

**Apache Kafka:**

- [Apache Kafka 4.4 – Topic Configurations](https://kafka.apache.org/44/configuration/topic-configs/): `cleanup.policy`, compaction, retention, local/remote storage.
- [Apache Kafka 4.4 – Tiered Storage](https://kafka.apache.org/44/operations/tiered-storage/): RemoteStorageManager requirements, hot/cold retention.
- [Apache Kafka 4.4 – Kafka Streams Core Concepts](https://kafka.apache.org/44/streams/core-concepts/): record processing, windows/stateful computations, exactly-once semantics.
- [Apache Kafka 4.4 – Kafka Streams Configuration](https://kafka.apache.org/44/streams/developer-guide/config-streams/): `processing.guarantee=exactly_once_v2` và operational settings.
- [Apache Kafka 4.4 – KafkaShareConsumer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html): share-group record acquisition, ACK/release/reject/renew.
- [Apache Kafka 4.4 – ShareConsumer API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/ShareConsumer.html): interface share consumption.
- [Apache Kafka 4.4 – Broker Configurations](https://kafka.apache.org/44/configuration/broker-configs/): share group và replication-related broker limits.
- [Apache Kafka 4.4 – Kafka Connect](https://kafka.apache.org/44/kafka-connect/overview/): connector framework; các connectors cụ thể cần kiểm support riêng.
- [Apache Kafka – Documentation](https://kafka.apache.org/documentation/): Kafka protocol, client groups, transactions, security và operations.

**Nguyên tắc sử dụng nguồn:** đối chiếu **phiên bản broker/client/connector thực đang chạy** và tự kiểm chứng bằng POC; tài liệu chính thức có thể thay đổi sau thời điểm bài được soạn. Các khuyến nghị và benchmark minh họa trong bài không thay thế capacity planning và thử nghiệm fault/recovery thực tế.
