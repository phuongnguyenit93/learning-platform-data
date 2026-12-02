# Lựa chọn Apache RocketMQ, Apache Kafka và RabbitMQ trên Alibaba Cloud

## 1. Bài toán: ba hệ thống hàng đợi nhưng không cùng mô hình

Một nền tảng thương mại điện tử viết bằng **Spring Boot** trên ECS/ACK, lưu đơn hàng ở **ApsaraDB RDS for MySQL**, ảnh ở OSS và cache tại Tair. Khi người dùng đặt hàng, ứng dụng phải xử lý ba nhu cầu:

1. Đơn vừa thanh toán phải phát một **lệnh gửi email** và **tác vụ hết hạn giữ hàng sau một khoảng thời gian**.
2. Trạng thái `CREATED → PAID → SHIPPED` của **cùng một đơn** cần được xử lý theo thứ tự, không được giao hàng trước khi thanh toán.
3. Mọi sự kiện đơn hàng/clickstream cần được giữ nhiều ngày để **nhiều nhóm độc lập** đọc, dựng lại bảng phân tích và replay khi sửa bug.

Có thể đặt cả ba vào cùng một broker rồi tự triển khai rất nhiều logic; nhưng trên **Alibaba Cloud**, ba sản phẩm **ApsaraMQ for RocketMQ**, **ApsaraMQ for Kafka** và **ApsaraMQ for RabbitMQ** có mô hình, khả năng và trade-off khác nhau. Chọn sai có thể khiến code phụ thuộc một broker không đáp ứng yêu cầu replay, mất khả năng kiểm soát retry hoặc phát sinh phí lớn khi lưu lượng tăng.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM/VPC, ECS, OSS, RDS tới container/serverless và tích hợp sự kiện; đồng thời thực hành bảo mật, mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Nhắn tin và xử lý sự kiện**, tập trung vào **lựa chọn Apache RocketMQ, Apache Kafka và RabbitMQ trên Alibaba Cloud** theo ngữ nghĩa nghiệp vụ, không dựa riêng vào tên công nghệ quen thuộc.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **message queue cho tác vụ**, **distributed event log** và **exchange/queue routing**.
- Mô tả tài nguyên và đường đi message trong RocketMQ, Kafka và RabbitMQ managed.
- So sánh **delivery, acknowledgement, consumer groups, retry/dead-letter, ordering, retention/replay, delayed và transactional messages**.
- Chọn dịch vụ theo workload: checkout/order state, email jobs, event streaming, ETL/CDC, analytics, batch và fan-out.
- Nhận biết khác biệt **RocketMQ 5.x so với 4.x**, **Kafka serverless/reserved** và **RabbitMQ managed so với self-hosted**.
- Thiết kế producer/consumer Spring Boot với **idempotency, transactional outbox, schema versioning, backpressure** và chính sách retry an toàn.
- Lập capacity, SLO, alerting, security/RAM/VPC/TLS và ước tính chi phí trên Alibaba Cloud.
- Thực hành gửi, nhận, kiểm trùng, giả lập lỗi và quan sát backlog trước khi chọn broker production.

> **Phạm vi kỹ thuật:** Bài đối chiếu tài liệu Alibaba Cloud năm **2026**, trọng tâm **ApsaraMQ for RocketMQ 5.x**, **ApsaraMQ for Kafka** và **ApsaraMQ for RabbitMQ AMQP 0-9-1**. Phiên bản, region, edition (Serverless/Subscription/Professional/Platinum), protocol, quota, giá và đặc tính ordering/retention phải xác minh trên **instance và link thực tế**. Không áp API RocketMQ 4.x hoặc hành vi RabbitMQ tự quản trị cho dịch vụ managed nếu chưa đọc giới hạn tương thích.

## 2. Phân biệt ba mẫu giao tiếp trước khi chọn broker

| Mẫu giao tiếp | Ví dụ | Điều cần nhất | Sản phẩm thường phù hợp |
|---|---|---|---|
**Task/job queue** | Gửi email sau checkout, resize ảnh | Mỗi job được một worker xử lý thành công; retry/DLQ | RabbitMQ, RocketMQ |
**Business event pub/sub** | `OrderPaid` cho inventory, loyalty, notification | Nhiều subscriber độc lập; các group có tiến độ riêng | RocketMQ, Kafka, RabbitMQ fan-out |
**Durable event log** | Clickstream, order CDC, audit analytics | Lưu theo retention, offset và replay từng group | Kafka |
**Delayed/scheduled action** | Hết hạn đơn chưa thanh toán sau 30 phút | Broker quản lý thời điểm sẵn sàng xử lý | RocketMQ delay, RabbitMQ delay theo edition |
**Ordered workflow** | Xử lý nhiều thay đổi của một order | Thứ tự **trong cùng business key** | RocketMQ FIFO/message group, Kafka key/partition |
**Routing phức tạp** | Theo region, loại event, priority, header | Exchange types, bindings/routing key | RabbitMQ |
**DB + message consistency** | Commit đơn hàng rồi phát sự kiện | Tránh mất message và duplicate side effects | Outbox + bất kỳ broker; RocketMQ transactional message ở điều kiện phù hợp |

**Câu hỏi quan trọng không phải “broker nào nhanh nhất?”** mà là: event cần lưu và đọc lại bao lâu, có bao nhiêu consumer groups, cần thứ tự trong **đơn nào**, lỗi khi retry ra sao và một transaction nghiệp vụ được xác nhận thành công tại thời điểm nào?

### 2.1. Message, event và command khác nghĩa

- **Command** `SendInvoiceEmail`: yêu cầu một thành phần thực thi công việc, có thể fail/retry, thường một worker trong một group xử lý.
- **Event** `OrderPaid`: sự kiện đã xảy ra; nhiều consumers có thể phản ứng độc lập.
- **Event log record** `OrderStatusChanged`: ngoài xử lý trực tuyến còn được giữ để replay, phân tích lại và bootstrap consumer mới.

Một lệnh gửi email không nên bị thực hiện **ba lần** chỉ vì có ba consumer instances. Ngược lại, một `OrderPaid` được **ba consumer groups** (loyalty, warehouse, finance) xử lý **mỗi group một lần về logic**, nhưng mỗi group vẫn phải có idempotency trước khả năng delivery trùng.

## 3. Kiến trúc tham chiếu trên Alibaba Cloud

```mermaid
flowchart TB
    C["Client/API"]
    APP["Spring Boot Checkout Service<br/>ACK/ECS"]
    RDS["RDS MySQL<br/>orders + outbox"]
    PUB["Outbox relay/producer"]
    RMQ["ApsaraMQ for RocketMQ<br/>order workflows + delay"]
    KFK["ApsaraMQ for Kafka<br/>durable event stream"]
    RB["ApsaraMQ for RabbitMQ<br/>task routing"]
    INV["Inventory/fulfillment"]
    BI["Flink/DataWorks/analytics"]
    MAIL["Email/image workers"]
    OBS["ARMS + CloudMonitor + SLS"]
    C --> APP --> RDS
    RDS --> PUB
    PUB --> RMQ --> INV
    PUB --> KFK --> BI
    PUB --> RB --> MAIL
    RMQ -. "metrics / traces" .-> OBS
    KFK -.-> OBS
    RB -.-> OBS
    APP -.-> OBS
```

Sơ đồ có **cả ba broker để so sánh**, **không khuyến nghị** một hệ thống bắt buộc triển khai đồng thời ba sản phẩm. Trên thực tế nên chọn **một broker chính cho một domain/workload**; chỉ thêm broker thứ hai khi có nhu cầu rõ ràng như Kafka cho analytics log và RocketMQ cho workflows.

### 3.1. Synchronous và asynchronous boundary

API trả `200 OrderCreated` không nên phụ thuộc việc email worker gửi email thành công trong cùng HTTP request. Cấu trúc tốt hơn:

1. Trong một **RDS transaction**, ghi `orders` và `outbox_events`.
2. Commit transaction; API có thể trả kết quả đơn hàng.
3. Relay publish event tới broker; retry khi thất bại.
4. Consumer xử lý business side effect, ACK/commit tiến độ **sau khi hoàn thành an toàn**.

Outbox giúp giải quyết **dual-write gap** giữa DB và broker. Nó **không tự bảo đảm exactly-once processing**: relay có thể publish trùng sau timeout và consumer cần deduplication theo business event ID.

## 4. Ba sản phẩm trên Alibaba Cloud là gì?

### 4.1. ApsaraMQ for RocketMQ

RocketMQ được định hướng **business messages** với topic, consumer groups, các loại message được quản lý như **Normal, FIFO, Delay, Transaction** trong RocketMQ **5.x**. Producer gửi messages vào topic; những consumers trong cùng group chia việc, các groups khác có thể nhận sự kiện độc lập. Sản phẩm có managed instances, SDK gRPC/5.x, retry policies, dead-letter configuration và metrics.

**Đặc biệt:** RocketMQ 5.x **mỗi topic chỉ có một message type**. Ví dụ không gửi transactional message tới topic tạo loại Normal; broker 5.x có thể từ chối bởi type mismatch. Đây là điểm khác tài liệu đời 4.x và có tác động lớn tới naming/topic design.

### 4.2. ApsaraMQ for Kafka

Kafka là **distributed append-only log** (với các retention/cleanup chính sách của topic), gồm **topics, partitions, offsets, consumer groups**. Consumer group lưu tiến độ xử lý theo partition, các nhóm khác nhau đọc độc lập, có thể reset/replay trong phạm vi dữ liệu và offset còn giữ. Hợp cho **event streaming, data pipelines, CDC, Flink/Spark, analytics** và những bài toán throughput/retention.

**Đặc biệt:** Kafka không “xóa message ngay khi một group ACK”. Message còn tồn tại theo **retention/compaction/storage policy**; một group chậm không tự quyết định thời hạn giữ của topic. Nhưng retention **không phải kho lưu vô hạn hoặc backup**.

### 4.3. ApsaraMQ for RabbitMQ

RabbitMQ managed trên Alibaba Cloud triển khai mô hình **AMQP 0-9-1**: producer publish vào **exchange**, exchange dùng **routing key/binding** để chuyển tới một hoặc nhiều **queues**, consumers nhận từ queues rồi ACK/NACK. Sản phẩm hỗ trợ exchange như direct, topic, fanout, headers và các extension theo edition, dead-letter exchange (DLX), delayed messages, vhost, ACL và monitoring.

**Đặc biệt:** kiến trúc RabbitMQ managed **không nhất thiết giống mọi tính năng của OSS RabbitMQ classic/quorum queues**. Alibaba Cloud tự quản lý hạ tầng HA và có một số thông số retry/retention/message limits riêng; kiểm guide managed thay vì sao chép toàn bộ tài liệu của cluster RabbitMQ self-hosted.

## 5. Ma trận quyết định nhanh: khác biệt trong một bảng

| Tiêu chí | **RocketMQ 5.x** | **Kafka** | **RabbitMQ** |
|---|---|---|---|
Mô hình | Topic → consumer groups; message types | Topic → partitions → offset-based groups | Exchange → binding → queue → consumer |
Điểm mạnh | Workflow business, FIFO theo group, delay, transactions | Log lưu dài theo retention, replay, streaming/CDC | Routing linh hoạt, task queues, manual ACK/NACK |
Routing chính | Topic, tag/filter theo khả năng | Topic + partition key | direct/topic/fanout/headers exchanges |
Thứ tự | FIFO **trong message group** | Thứ tự **theo partition**, có lưu ý storage mode/failover | Theo queue/consumer mode, concurrency có thể thay đổi thứ tự xử lý |
Replay độc lập | Có cơ chế tiến độ/reset theo SDK/feature, ràng buộc retention | **Mạnh**: seek/reset offsets trong retention | Không mặc định như distributed log; ACK xong không giữ bản copy cho replay |
Delay/scheduling | **Native type** trong 5.x | Không phải primitive chuẩn của core Kafka | Built-in/enhanced delayed exchange theo managed edition |
Transaction message | Có loại Transaction, producer state check | Kafka producer transactions khi phiên bản/ACL hỗ trợ | Publisher confirms + transactional channels là nghĩa khác; thường dùng outbox |
Failure handling | Retry policies + tùy chọn dead-letter retention | Consumer retry/DLQ **do app/topic riêng thiết kế** | NACK/requeue, retry, dead-letter exchange |
Tạo nhiều consumers | Nhiều groups, filtering | Consumer group và partitions | Nhiều queues qua exchange bindings |
Elastic scaling | Theo message TPS, quotas, client count | Theo partition throughput/consumer parallelism | Theo queues/channels/connections/message throughput |
Protocol/SDK | RocketMQ 5.x gRPC SDK | Kafka protocol/standard clients | AMQP 0-9-1/Spring AMQP |
Workload nổi bật | Orders, fulfillment, delayed checkout, workflow | Analytics, data lake, clickstream, CDC fan-out | Email, webhook, notifications, routing per team |
Chi phí chủ yếu | TPS, instances, topic/group/storage/network theo series | Throughput spec, disk, partitions, network theo edition | Serverless requests/TPS hoặc subscription capacity |

**Không tuyệt đối hóa:** Kafka vẫn làm task processing được, RocketMQ vẫn hỗ trợ đa group và analytics events, RabbitMQ vẫn fan-out được. Chọn theo **ngữ nghĩa khó nhất cần bảo đảm**, volume và đội ngũ vận hành, không phải “dịch vụ nào làm được” về mặt lý thuyết.

## 6. Resource model: khái niệm tương tự nhưng không hoán đổi

```mermaid
flowchart LR
    subgraph R["RocketMQ 5.x"]
      RT["Topic: order-paid-normal"]
      RG1["Consumer Group: inventory"]
      RG2["Consumer Group: loyalty"]
      RT --> RG1
      RT --> RG2
    end
    subgraph K["Kafka"]
      KT["Topic: order-events"]
      KP0["Partition 0"]
      KP1["Partition 1"]
      KG1["Group: analytics"]
      KG2["Group: fraud"]
      KT --> KP0 --> KG1
      KT --> KP1 --> KG1
      KP0 --> KG2
      KP1 --> KG2
    end
    subgraph Q["RabbitMQ"]
      EX["Exchange: order.events"]
      Q1["Queue: email"]
      Q2["Queue: analytics-relay"]
      EX -->|"binding email.*"| Q1
      EX -->|"binding order.*"| Q2
    end
```

| Từ khóa | RocketMQ | Kafka | RabbitMQ |
|---|---|---|---|
Nguồn phân phối | Topic | Topic + partition | Exchange |
Đơn vị lưu/đọc bên trong | Broker-managed message queues | Partition log | Queue |
Đối tượng chia việc | Consumer group | Consumer group | Consumers cạnh tranh trên cùng queue |
Phân phối cùng message cho nhiều nghiệp vụ | Nhiều consumer groups | Nhiều consumer groups | Exchange bindings đến nhiều queues |
Định danh tiến độ | Consumer group/receipt theo SDK | Partition offsets | Per-delivery ACK/NACK |
Chọn nơi đến | Topic/filters/message group | Topic/key/partition | Exchange type + routing key/bindings |

**Không nhầm consumer group với queue.** Trong Kafka, thêm group mới có thể đọc một log còn giữ mà không cần producer gửi lại. Trong RabbitMQ, muốn thêm subscriber độc lập thường cần **queue riêng đã binding đúng lúc**, và những messages trước khi binding được tạo có thể đã mất khỏi đường subscription đó.

## 7. Delivery guarantees: “không mất” khác “không lặp”

### 7.1. Các trường hợp producer không biết message đã lưu hay chưa

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>B: Publish msg event_id=E1001
    B->>B: Persist/accept message
    B--xP: ACK response mất do network timeout
    P->>B: Retry cùng business event_id
    B-->>P: Publish ACK
    B->>C: Deliver E1001
    B->>C: Deliver E1001 (có thể lặp)
    Note over C: Phải dedup/idempotent theo event_id
```

Timeout **không chứng minh** broker chưa lưu message. Producer retry có thể tạo bản ghi trùng. Dù một SDK hỗ trợ idempotent producer, business side effects trên RDS hoặc HTTP API vẫn cần **idempotency key và transaction boundary riêng**.

### 7.2. At-most-once, at-least-once, exactly-once

| Guarantee | Khả năng | Rủi ro |
|---|---|---|
**At-most-once** | Consumer ACK/commit tiến độ trước khi xử lý | Có thể **mất** work nếu crash sau ACK |
**At-least-once** | Xử lý rồi mới ACK/commit; retry khi lỗi | Có thể xử lý **trùng** |
**Exactly-once trong broker/stream** | Một số producer/transaction/stream ops giảm duplicate trong scope hỗ trợ | Không tự tạo exactly-once email/payment/DB update ngoài scope |
**Effectively-once business processing** | At-least-once + idempotent consumer + DB unique key/transaction | Cần thiết kế và kiểm thử đầy đủ |

### 7.3. Commit sau side effect chưa phải đủ nếu không idempotent

Ví dụ consumer cập nhật RDS thành công, process crash **trước ACK Kafka/RocketMQ/RabbitMQ**, broker sẽ redeliver. Nếu consumer ghi `INSERT` hoặc gửi email lần nữa, hệ thống sẽ có duplicate. Giải pháp: lưu `event_id` được xử lý trong cùng transaction với thay đổi business; hoặc hệ thống downstream hỗ trợ idempotency token.

### 7.4. “Một lần trên mỗi group” nghĩa logic, không phải đúng một lần vật lý

Đối với RocketMQ/Kafka, mỗi group có tiến độ riêng. Một message thường cần được **mỗi group xử lý một lần về mục tiêu nghiệp vụ**, nhưng ACK bị mất, rebalances, retries và failover có thể gây lần nhận lặp trong cùng group. Không viết SLA ứng dụng “không bao giờ duplicate” chỉ vì broker managed có multi-replica HA.

## 8. Ordering: theo business key, không phải thứ tự toàn cầu

### 8.1. Ví dụ cần thứ tự

```text
order_id=1001:
  E1: CREATED
  E2: PAID
  E3: SHIPPED

order_id=1002:
  F1: CREATED
  F2: CANCELLED

Yêu cầu:
  E1 → E2 → E3 theo cùng order_id=1001.
  Không bắt buộc E2 và F1 có thứ tự tuyệt đối với nhau.
```

**Global total order** trên hàng triệu orders thường là ràng buộc không cần thiết và hạn chế throughput. Cần thiết kế `business key` ổn định.

### 8.2. RocketMQ FIFO message group

RocketMQ 5.x dùng **message group** (và topic loại FIFO) để xử lý các messages cùng group theo thứ tự đã gửi; đặt `messageGroup=orderId` để gom transitions một đơn. Nếu gửi mọi order với **cùng một group** như `"all-orders"`, bạn có thể giới hạn khả năng song song/throughput của cả hệ thống.

Không chỉ gắn message group mà bỏ qua thứ tự producer: nếu hai HTTP requests/threads **publish trái thứ tự nguồn**, broker không thể tự suy ra business sequence đúng. Trong consumer nên kiểm `order_version`/expected state để tránh xử lý trạng thái không hợp lệ.

### 8.3. Kafka key và partition

Trong Kafka, cùng key thường được partitioner đưa vào **cùng partition**, nơi messages có thứ tự log offset. Để duy trì order trên một entity, producer dùng `key=orderId` và consumer không xử lý messages của cùng partition **bất đồng bộ không ràng buộc**.

**Alibaba Cloud có khác biệt theo storage engine:** tài liệu ApsaraMQ for Kafka phân biệt **Normal Message/Cloud Storage** và **Partitionally Ordered Message/Local Storage** trong các edition hỗ trợ. Chế độ Normal có thể **không bảo đảm strict ordering khi broker upgrade/failover**, trong khi local/partitionally ordered ưu tiên thứ tự với đánh đổi availability của partition. Do đó không khẳng định mọi managed Kafka topic luôn strict order xuyên failover mà chưa xem storage mode và phiên bản.

### 8.4. RabbitMQ queue và multiple consumers

RabbitMQ nhận messages vào queue theo thứ tự phù hợp routing, nhưng **thứ tự hoàn thành xử lý** có thể đảo khi:

- Nhiều consumers cùng đọc một queue, mỗi consumer xử lý nhanh/chậm khác nhau.
- Message thất bại được NACK/requeue rồi được nhận lại.
- Consumer có `prefetch > 1`, xử lý song song hoặc redelivery sau timeout.

Nếu cần thứ tự chặt theo order, cân nhắc **single active consumer** được managed hỗ trợ, phân queue/shard theo key hoặc dùng RocketMQ FIFO. Single consumer có thể giới hạn throughput; phải đo trade-off.

### 8.5. Thay số partitions/queues ảnh hưởng thứ tự

Kafka **không hỗ trợ giảm partition count** trên topic hiện tại; tăng partitions có thể thay đổi `key → partition` mapping cho messages mới, gây nguy cơ mất order cross old/new partitions trong giai đoạn chuyển. Lên kế hoạch partition count từ đầu, hoặc migration/repartition strategy và drain/sequence barriers trước khi scale.

## 9. Retry, dead-letter và xử lý poison messages

Một message lỗi không nên làm toàn bộ consumer group ngừng vô thời hạn. Cần phân loại:

- **Transient failure:** database timeout, HTTP 503, mất kết nối; retry với backoff, jitter và giới hạn.
- **Permanent failure:** schema không hợp lệ, không tìm được resource theo contract, lỗi permission không thể tự hồi; đưa vào **dead-letter/quarantine** và điều tra.
- **Business-rejectable failure:** ví dụ coupon đã hết hạn; lưu kết quả nghiệp vụ, không retry vô hạn.
- **Unknown outcome:** request side effect timeout nhưng có thể đã commit; phải kiểm idempotency trước khi retry.

### 9.1. RocketMQ 5.x retry và dead-letter

RocketMQ 5.x có **consumer retry policy** gắn với group; trong tài liệu managed, khi vượt số lần retry, message có trạng thái dead-letter. **Điểm cực quan trọng của 5.x: mặc định dead-letter messages có thể không được lưu** nếu chưa **bật dead-letter retention** và chọn dead-letter topic theo console/group policy. Nếu không bật, message sau khi hết retries có thể bị loại mà không còn để operator reprocess.

```mermaid
flowchart LR
    READY["Ready message"]
    IN["Consumer processing"]
    OK["ACK / Commit"]
    RET["Retry after delay"]
    DL{"Retry limit reached?"}
    TOPIC["Dead-letter topic nếu retention bật"]
    LOST["Discard nếu retention tắt"]
    READY --> IN
    IN -- "Success" --> OK
    IN -- "Failure" --> DL
    DL -- "Chưa" --> RET --> READY
    DL -- "Rồi + enabled" --> TOPIC
    DL -- "Rồi + disabled" --> LOST
```

Trong 5.x, dead-letter topic phải được tạo đúng **message type được hỗ trợ** (normal hoặc FIFO) và không dùng original topic làm destination gây vòng lặp. Message được chuyển sang dead-letter topic là **message mới với broker message ID mới**, nên dedup theo **business event ID trong payload/properties** chứ không dựa duy nhất vào broker ID.

**Khác biệt 4.x:** tài liệu RocketMQ 4.x TCP retries có lịch retry mặc định và cơ chế DLQ khác, bao gồm khác biệt giữa clustering và broadcasting. Không copy con số `MaxReconsumeTimes=16` hay API `Action.ReconsumeLater` của 4.x thành code 5.x mà chưa kiểm SDK.

### 9.2. Kafka retry và DLQ do application topology thiết kế

Kafka lưu log và tiến độ offset, nhưng **không có một cơ chế “consumer ném exception thì broker tự đưa vào DLQ” tương đương mặc định RabbitMQ/RocketMQ**. Với Spring Kafka có thể dùng `DefaultErrorHandler`, `DeadLetterPublishingRecoverer` hoặc topic retry riêng; còn với Kafka Streams/Flink sử dụng cơ chế checkpoint, retry/error policy của engine.

Mẫu:

```text
Topic: orders.events
  -> Consumer handles E123
  -> Transient error: bounded retry/backoff
  -> Permanent error:
       Publish to orders.events.dlq
       (include original topic, partition, offset, error class)
       Confirm DLQ publish
       Then commit original offset

Operational process:
  Inspect / correct / reprocess with idempotency + audit trail.
```

**Nếu commit original offset trước khi DLQ publish được xác nhận**, một lỗi mạng có thể làm message **không còn được consumer xử lý** và cũng **không có DLQ copy**. Cần transaction/recovery strategy phù hợp hoặc outbox, tùy Kafka producer/consumer/driver và external side effects.

### 9.3. RabbitMQ NACK/requeue và DLX

RabbitMQ có `basicAck`, `basicNack`, `basicReject`; nếu reject/NACK với `requeue=false` và queue có DLX, message có thể được route đến dead-letter exchange/queue. ApsaraMQ for RabbitMQ managed còn hỗ trợ **auto retry khi consumption timeout**, với default số lần phát lại được mô tả là **16**, có thể cấu hình theo queue/instance.

```mermaid
flowchart LR
    P["Producer"]
    X["Exchange"]
    Q["Task queue"]
    C["Consumer"]
    D["Dead-letter exchange"]
    L["DLQ"]
    P --> X --> Q --> C
    C -- "ACK" --> DONE["Done"]
    C -- "NACK/retry" --> Q
    Q -- "TTL/Reject/Retry exhausted" --> D --> L
```

Tài liệu **30/09/2026** ghi rõ **dead-letter exchange** có thể được kích hoạt khi `NACK/Reject requeue=false`, retry exhaustion hoặc queue message TTL hết hạn. DLX và queue đích phải được **khai báo/binding đúng**; nếu không cấu hình DLX, message có thể bị bỏ sau khi hết retries.

**Lưu ý:** “Retry policy” của chức năng **Message Integration** RabbitMQ là một sản phẩm/lớp thao tác khác với **retry policy cho AMQP queue consumers**. Không dùng con số retry 3 lần/backoff 10–20 giây của Message Integration làm mặc định cho mọi RabbitMQ consumer.

### 9.4. Vì sao NACK/requeue liên tục nguy hiểm?

Nếu consumer bắt exception rồi ngay lập tức `NACK(requeue=true)` trên một poison message, broker có thể tạo **retry storm** với CPU/network/QPS cao, các messages khác bị starvation và log tăng vọt. Phải:

1. Phân biệt lỗi có thể hồi phục hay không.
2. Đặt max attempts và backoff.
3. Dùng retry queue/dead-letter policy theo broker/edition.
4. Đặt DLQ alerts, ownership, retention và reprocessing procedures.
5. Khi reprocess, giữ event ID, trace ID và lịch sử attempts; tránh dead-letter loop.

### 9.5. Dead-letter không tự sửa dữ liệu

DLQ là nơi **giữ evidence để triage**, không phải “kho chứa lỗi vĩnh viễn”. Cần lưu nguyên nhân, attempts, code version, payload/schema version và next action. Đối với payment event, operator không được bấm “Replay all” nếu chưa biết consumer có idempotency; replay có thể phát sinh side effect lần hai.

## 10. Retention, replay và tiến độ tiêu thụ

| Khái niệm | RocketMQ | Kafka | RabbitMQ |
|---|---|---|---|
Tiến độ consumer | Consumer group state/receipts theo SDK | **Committed offset per topic-partition-group** | Message ACK/NACK theo delivery |
Sau khi ACK, message còn không? | Phụ thuộc retention/topic/state và khả năng reset | **Có thể còn** theo log retention/cleanup | Thường bị removed khỏi queue sau ACK |
Đọc lại lịch sử | Có giới hạn theo version/retention/reset feature | **Core use case**: seek/reset offsets trong còn dữ liệu | Thường phải dùng archive/audit/producer republish |
Consumer mới | Subscription start theo SDK/group mode | `auto.offset.reset` nếu chưa có committed offset | Queue phải tồn tại/bound trước khi publish để nhận bản tương ứng |
DLQ | 5.x yêu cầu chọn retention/policy | App-specific retry topic/DLQ | DLX → DLQ với bindings và TTL/retry |
Mục tiêu chính | Xử lý business message | Replayable event history | Điều phối/routing work queue |

### 10.1. Kafka offset không phải ID message của doanh nghiệp

Một Kafka record được xác định bởi **topic + partition + offset** ở tầng log. Offset **chỉ có ý nghĩa trong partition tương ứng** và không phải mã đơn hàng. Consumer group commit offset như vị trí tiếp tục xử lý; không thể suy offset 100 ở partition A “xảy ra trước” offset 99 ở partition B.

### 10.2. Kafka retention khác consumer offset retention

Trên **ApsaraMQ for Kafka Serverless** (theo tài liệu 21/09/2026):

- Message retention mặc định **7 ngày**, có dải cấu hình **24 giờ–365 ngày**.
- Consumer offset retention mặc định **7 ngày**, có dải **24 giờ–30 ngày**.

Đối với một số **reserved/VPC editions**, tài liệu mô tả message retention mặc định **72 giờ**, range **24–480 giờ**, còn offset retention có thể 7 ngày. **Đây là hai nhóm sản phẩm/instance khác nhau**, không mâu thuẫn: phải kiểm page đúng edition, đừng ghi `7 days` làm default của mọi Kafka instance trên Alibaba.

Nếu consumer group dừng lâu và **offset bị xóa**, khi khởi động lại hành vi phụ thuộc `auto.offset.reset` và server-side offset; nếu default `latest`, consumer có thể **bỏ qua lịch sử còn giữ**. Nếu message retention ngắn hơn thời gian dừng, records cũ có thể đã bị broker xóa dù offset còn.

### 10.3. Kafka disk pressure có thể rút ngắn retention

Tài liệu ApsaraMQ for Kafka reserved editions ghi khi disk usage đạt ngưỡng (ví dụ **85%** theo mode tài liệu), broker có thể xóa **earliest messages trước thời hạn** để bảo vệ dịch vụ. Vì vậy `retention=72h` không phải bảo đảm **mọi message luôn tồn tại đủ 72 giờ dù disk đầy**. Theo dõi disk capacity, topic rate, replication factor, lag và time-to-retention-loss.

### 10.4. Reset offset là thay đổi dữ liệu được xử lý, không chỉ chỉnh metric

```text
Topic orders.events, partition 0:
  earliest retained offset:  500
  committed group offset:    900
  latest offset:           1.000

Lag ≈ 1.000 - 900 = 100 records.

Reset consumer group to offset 500:
  Có thể replay khoảng 500 records.

Reset to latest 1.000:
  Bỏ qua các records 900..999 còn chưa xử lý.
```

Không dùng “reset to latest” chỉ để dashboard hết màu đỏ nếu messages chứa thanh toán/ledger/inventory. Chỉ làm khi **owner nghiệp vụ chấp nhận mất những work đó**, có backup hoặc compensation plan và ghi audit.

### 10.5. RabbitMQ không phải event store dài hạn

Một queue RabbitMQ ACK xong không còn message ở queue để tạo consumer mới replay lịch sử như Kafka. Để phục vụ compliance/replay:

- Gửi bản copy tới **Kafka topic/OSS audit log** bằng pipeline được kiểm.
- Hoặc lưu event trong **RDS outbox/event store**.
- Hoặc tạo consumer/archive queue riêng **trước khi** producers publish.

Không để một email queue backlog 30 ngày rồi coi đó là hệ thống audit dài hạn. RabbitMQ managed có TTL/retention và limits theo edition, phải kiểm sản phẩm.

## 11. Delayed messages, TTL và lịch hẹn

### 11.1. Những trường hợp thường gặp

- Hủy order nếu chưa thanh toán sau 30 phút.
- Gửi reminder sau hai giờ.
- Retry webhook sau backoff 1, 5, 30 phút.
- Thực hiện scheduled notification đúng ngữ nghĩa time zone.

### 11.2. RocketMQ 5.x delayed topic

RocketMQ 5.x có topic loại **Delay** riêng, producer đặt **delivery timestamp/delay** theo API SDK hỗ trợ. Message chưa hiển thị cho consumer trước thời điểm delivery được lên lịch. Điều kiện: **đúng message type**, kích thước, max delay horizon và instance version. Không gửi Delay message vào Normal topic rồi hy vọng broker chấp nhận.

**Độ trễ lịch** không phải hợp đồng “đúng tuyệt đối đến từng mili-giây”: khi broker/consumer bị quá tải hoặc downstream lỗi, việc thực hiện business action có thể trễ. Với order expiry, consumer phải kiểm lại **current RDS status/version** trước khi hủy, tránh hủy đơn vừa thanh toán trong cửa sổ race.

### 11.3. RabbitMQ delayed exchange và TTL+DLX

Alibaba Cloud RabbitMQ managed có **`x-delayed-message` exchange** và delayed delivery theo đặc tính/instance hỗ trợ. Tài liệu product benefits mô tả delayed messages với độ chính xác giây và khoảng delay tối đa theo edition (ví dụ đến **một ngày** trong tài liệu 2026), nhưng cần xác minh giới hạn thật.

Một thiết kế thay thế phổ biến là queue TTL + dead-letter exchange chuyển sang working queue khi hết hạn; nó có những khác biệt về **head-of-line blocking**, TTL semantics và DLQ. Không giả định broker managed hỗ trợ mọi plugin/extension của self-hosted RabbitMQ.

### 11.4. Kafka không phải scheduler gốc

Apache Kafka core không có primitive “giữ record đến đúng 30 phút rồi mới cho consumer đọc” giống delayed messages. Có thể dùng **stream processing timer, Flink, scheduler external, retry topics có delay logic**, nhưng phải lập lịch, checkpoint và xử lý giờ hệ thống. Nếu bài toán chủ yếu là nhiều delayed business jobs, RocketMQ/RabbitMQ thường giảm lượng code hơn.

### 11.5. TTL không đồng nghĩa execution deadline

RabbitMQ **Message TTL** nghĩa là message hết hạn **trong queue**; nó có thể bị dead-letter/discard chứ không nhất thiết được “xử lý vào thời điểm TTL”. Với RocketMQ Delay, thời điểm bắt đầu được phép nhận và lúc business action hoàn tất cũng khác nhau. Cần ghi **business deadline** bên trong payload để consumer quyết định có còn hợp lệ.

## 12. Transactional messaging và bài toán dual write

### 12.1. Lỗ hổng khi ghi RDS và publish độc lập

```mermaid
sequenceDiagram
    autonumber
    participant API as Spring Boot
    participant DB as RDS MySQL
    participant MQ as Message broker
    API->>DB: BEGIN, INSERT order, COMMIT
    DB-->>API: COMMIT OK
    API->>MQ: Publish OrderCreated
    MQ--xAPI: Network timeout
    Note over API,MQ: RDS đã commit nhưng message có thể chưa tới consumer
```

Khi DB commit xong nhưng publish thất bại, order tồn tại nhưng hệ thống giao hàng không nhận sự kiện. Nếu publish trước khi DB commit rồi DB rollback, có thể phát sự kiện cho order **chưa tồn tại**.

### 12.2. Transactional outbox là lựa chọn portable

```mermaid
flowchart TB
    API["OrderService"]
    TX["RDS transaction"]
    ORDER["orders row"]
    OUT["outbox_events row"]
    RELAY["Outbox relay / CDC"]
    MQ["RocketMQ / Kafka / RabbitMQ"]
    CON["Consumer"]
    EFFECT["Idempotent business effect"]
    API --> TX --> ORDER
    TX --> OUT --> RELAY --> MQ --> CON --> EFFECT
```

Trong một transaction, ghi **order và event outbox**; sau commit, relay publish. Relay chỉ đánh dấu đã gửi khi broker trả success. Nếu broker đã nhận nhưng response bị mất, relay sẽ gửi trùng; consumer cần idempotency. Outbox an toàn về **không mất ý định phát event do app crash**, nhưng cần quản lý backlog, retention, retry và thứ tự theo aggregate.

### 12.3. RocketMQ transactional message là một capability riêng

RocketMQ 5.x hỗ trợ **Transaction message** với luồng half message, local transaction execution, commit/rollback decision và transaction status check. Điều này giúp phối hợp **message visibility** với trạng thái local transaction khi SDK/implementation được dùng đúng.

Tuy nhiên:

- Đây **không phải XA/2PC transaction toàn cầu** giữa RDS, broker, email service và mọi bên.
- Producer cần triển khai **local transaction và transaction checker** idempotent.
- Khi broker hỏi lại trạng thái sau network timeout, checker phải xác định được outcome từ **nguồn dữ liệu đáng tin cậy**.
- Consumer vẫn có thể nhận trùng và phải xử lý idempotent.
- Topic RocketMQ 5.x phải có loại **Transaction**.

Với hệ thống có nhiều loại brokers hoặc đã có RDS outbox, **outbox** thường dễ giữ tính portable hơn; transactional message hữu ích khi phù hợp SDK/domain và đội kỹ thuật sẵn sàng kiểm thử toàn bộ failure paths.

### 12.4. Kafka transactions không bao trùm một HTTP payment gateway

Kafka idempotent producer và transaction API có thể giúp những pipeline **consume Kafka → produce Kafka** đạt xử lý exactly-once **trong scope transaction và isolation cấu hình**, nhưng cập nhật RDS hay gửi email ngoài Kafka **không mặc định** nằm trong cùng transaction. Dùng RDS transactional outbox, inbox/dedup, saga hoặc business compensation cho hệ thống đa tài nguyên.

### 12.5. RabbitMQ publisher confirms và AMQP transactions

Publisher confirms xác nhận broker nhận/ghi publish theo nghĩa của protocol. AMQP transactions không biến RDS local transaction và queue publish thành một atomic transaction. Với RDS → RabbitMQ, **outbox** vẫn là mẫu an toàn cho workflow không được phép bỏ lỡ event.

## 13. Idempotent consumer, retry và trạng thái nghiệp vụ

### 13.1. Dùng business event ID thay vì broker ID

Định nghĩa envelope:

```json
{
  "event_id": "evt-order-1001-v3",
  "event_type": "OrderStatusChanged",
  "schema_version": 2,
  "aggregate_type": "Order",
  "aggregate_id": "1001",
  "aggregate_version": 3,
  "occurred_at": "2026-11-29T04:00:00Z",
  "trace_id": "trace-synthetic-001",
  "data": {
    "status": "PAID",
    "amount_minor_units": 199900
  }
}
```

`event_id` do business producer/outbox tạo ra, tồn tại qua retries, DLQ forwarding và broker migration. Broker ID/partition offset/receipt handle là metadata transport, **không nên dùng làm tính duy nhất toàn hệ thống**.

### 13.2. Inbox/dedup trong RDS

```sql
-- Trong DB TEST của Inventory consumer; không chạy trên production.
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Luồng xử lý idempotent:

1. Bắt đầu transaction trong DB của consumer.
2. Chèn `(consumer_name, event_id)` vào inbox có unique constraint.
3. Nếu duplicate key, xác minh đây là event đã xử lý thành công theo protocol, không làm side effect lần nữa.
4. Cập nhật inventory/order projection trong **cùng transaction**.
5. Commit transaction, rồi ACK message hoặc commit Kafka offset.

Nếu consumer gửi email qua API ngoài transaction, **chỉ có inbox table chưa bảo đảm không gửi mail trùng**: crash sau email thành công nhưng trước DB commit vẫn có duplicate khi retry. Dùng idempotency token được email/payment provider hỗ trợ, hoặc lưu pending effect và triển khai reconciliation.

### 13.3. Kiểm aggregate version cho ordered workflows

```text
Stored order projection version = 2.
Incoming event version = 3:
  Apply if transition hợp lệ -> version=3.

Incoming event version = 2:
  Duplicate or stale -> skip, ACK with audit.

Incoming event version = 5:
  Missing 3/4, out-of-order -> retry with limits / quarantine.
```

Không dựa vào FIFO message group/partition key duy nhất để bảo đảm business state hợp lệ. Events có thể được producer publish sai thứ tự, bị replay, hoặc chuyển từ broker cũ; version/invariant ở consumer là tầng bảo vệ bổ sung.

### 13.4. Poison message policy

```text
Transient network failure:
  Retry 3..5 times with bounded backoff.

Permanent parse/schema failure:
  DLQ/quarantine immediately with event_id, schema version.

Business precondition not met:
  Decide skip, compensating event, or manual investigation.

Repeated unknown outcome:
  Check transaction/business idempotency status before retry.
```

Các số retry minh họa, không thay mặc định managed service. Nếu consumer worker có quá nhiều retry, downstream đã lỗi có thể bị **retry amplification** khiến outage kéo dài hơn.

## 14. Throughput, partition, group và capacity planning

### 14.1. Bốn đại lượng cần tính

| Đại lượng | Ý nghĩa | Sai lầm hay gặp |
|---|---|---|
**Messages/s** | Số messages publish/consume mỗi giây | Chỉ tính publish mà bỏ consumer fan-out |
**Bytes/s** | Tổng payload, headers, compression/network | Một message 1 KiB và 1 MiB có cùng TPS về số lượng |
**Consumer processing time** | CPU/IO/downstream latency mỗi message | Broker nhanh không làm RDS hoặc HTTP API nhanh theo |
**Backlog + retention** | Messages tồn đọng và thời gian lưu | Đặt retention nhỏ hơn khoảng outage/consumer catch-up |

Ví dụ một ứng dụng tạo **5.000 events/s**, payload trung bình **2 KiB**, **3 consumer groups**:

```text
Published event rate           = 5.000 msg/s
Average payload                = 2 KiB
Raw producer throughput        = 5.000 × 2 KiB
                               ≈ 9,77 MiB/s

Three independent groups:
  Logical receive attempts     ≈ 15.000 msg/s
  Raw receive throughput       ≈ 29,30 MiB/s

Before protocol overhead, compression, retries, replication,
storage indexes and internal system messages.
```

**Không mặc định phí = 5.000 TPS**: với RocketMQ, specification có cách tính gửi + nhận và multiplier cho message size/loại message; với Kafka billing nhìn throughput/disk/partitions; với RabbitMQ Serverless tính theo phương pháp tính phí instance đã mua.

### 14.2. RocketMQ capacity và TPS

RocketMQ 5.x non-serverless có **message TPS specification**, có thể bật **elastic TPS** trên những editions phù hợp; khi vượt ngưỡng và không có khả năng elastic, request có thể bị **throttled**. Tài liệu Alibaba lưu ý **server trả thất bại cho requests vượt hạn mức**, không giữ những requests đó chờ trong broker.

Vì thế producer phải **retry có backoff**, giới hạn queue nội bộ, theo dõi publish failure và giữ event ở RDS outbox cho tới khi được broker nhận. Không coi “server managed tự mở rộng” nghĩa mọi burst đều được nhận mà không có quota.

RocketMQ 5.x topic/group/client quotas và mức TPS được tính theo series/edition; default message size giới hạn:

- Normal/FIFO message: **4 MB** theo tài liệu message 5.x.
- Transactional/Delay message: **64 KB** mặc định theo tài liệu 5.x.

Đây là **mốc tài liệu theo product/version**, cần xác minh instance thật và các tham số giới hạn. Không nhét ảnh 10 MB hay toàn bộ JSON order history vào một message; đặt content ở OSS rồi gửi **pointer và checksum/version**.

### 14.3. Kafka partition budget

Kafka có thể mở rộng consumer parallelism theo **partition count** trong group: với **8 partitions**, về nguyên tắc tối đa khoảng **8 consumers** cùng group có công việc partition độc lập tại một thời điểm (chưa tính multi-threading bên trong). Tạo 40 consumer instances **không** biến một topic 8 partitions thành 40 partitions xử lý song song.

```text
Topic: order.events (8 partitions)
Consumer Group analytics:
  4 consumers -> mỗi consumer có thể được 2 partitions.
  8 consumers -> có thể mỗi consumer 1 partition.
  12 consumers -> 4 consumer instances có thể idle.

Actual assignment/rebalance depends on group protocol and partitions.
```

**Partition count không phải càng nhiều càng tốt**: nhiều partitions tăng metadata, connections, replication, rebalances, costs và difficulty khi đảm bảo ordering. Alibaba Cloud Kafka pay-as-you-go có **partition quota/cost** bên cạnh disk và throughput; cần dự toán trước.

### 14.4. RabbitMQ queue/channels và prefetch

RabbitMQ xử lý đồng thời qua **queues, channels, consumers và prefetch**; một queue có thể nhận nhiều consumers (competing consumers), còn exchange bindings phân nhánh theo nghiệp vụ.

Nếu consumer gọi API 200 ms/message và xử lý tuần tự:

```text
Throughput một consumer theo mô hình lý thuyết:
  1 / 0,2 s = 5 messages/s.

Muốn 500 messages/s:
  Cần xấp xỉ 100 worker slots nếu mỗi slot xử lý nối tiếp.

Nhưng API downstream, connection limits, CPU và retries
có thể làm throughput thực tế thấp hơn đáng kể.
```

`prefetch` quá cao có thể giữ nhiều messages **unacknowledged** ở một worker, tăng memory và kéo dài redelivery khi worker chết. Với task nặng, bắt đầu prefetch nhỏ (ví dụ 1–10 theo đo tải) rồi tune; không mặc định `prefetch=1000` luôn tốt.

### 14.5. Backlog drain time

```text
Ví dụ:
  Inbound:  8.000 msg/s
  Consumers: 10.000 msg/s
  Backlog: 7.200.000 messages

Net drain = 10.000 - 8.000 = 2.000 msg/s.
Expected drain ≈ 7.200.000 / 2.000
               = 3.600 seconds = 1 hour.
```

Đây là **xấp xỉ đơn giản**; message sizes, hot partitions, delays, failure retries và downstream load có thể thay đổi throughput. Nếu consumer capacity **≤ inbound**, backlog sẽ không giảm dù số worker đang “Healthy”.

## 15. Data streaming và reprocessing: lợi thế thực sự của Kafka

### 15.1. Một log, nhiều pipeline

```mermaid
flowchart TB
    API["Spring Boot / CDC source"]
    K["Kafka Topic: orders.events<br/>partitioned log + retention"]
    F["Flink / fraud rules"]
    LAKE["OSS / data lake ETL"]
    M["Materialized read model"]
    REP["New consumer group replay past offsets"]
    API --> K
    K --> F
    K --> LAKE
    K --> M
    K --> REP
```

Tất cả groups có thể dùng cùng records theo tiến độ riêng. Khi nhóm Finance sửa lỗi cách tính refund, nhóm có thể tạo group/replay lại **phạm vi còn trong retention**, xây lại Gold table, không cần producer tái gửi.

### 15.2. Kafka retention không phải archive vô hạn

Ví dụ với **5.000 msg/s × 2 KiB/message × 72 giờ**, chỉ payload gốc:

```text
5.000 × 2.048 bytes × 72 × 3.600 seconds
= 2.654.208.000.000 bytes
≈ 2,41 TiB dữ liệu logic

Chưa gồm replication, log indexes, partitions, protocol overhead
và consumer re-fetch/network.
```

Nếu broker giữ **3 replicas**, phần storage cần thiết trước nén/overhead có thể lớn hơn dữ liệu logic đáng kể theo kiến trúc. Và nếu có 5 consumer groups, **network/read load** tăng; không phải cứ thêm group là miễn phí.

### 15.3. Kafka log compaction khác retention delete

Kafka có thể hỗ trợ **log compaction** theo key trên topic/storage modes phù hợp, giữ gần nhất một value cho một key trong quá trình compact, thay vì giữ nguyên mọi event theo time retention. Điều này hữu ích cho **latest-state changelog** nhưng **không phù hợp nếu cần audit đầy đủ mọi lần chuyển trạng thái**.

Alibaba Cloud docs phân biệt **Delete** và **Compact** cleanup policies theo **Local Storage/Professional Edition** và tài nguyên được hỗ trợ. Không chọn compact rồi nói “vẫn replay được mọi event lịch sử”; compaction có thể xóa những record cũ của cùng key.

### 15.4. Consumer offset và correctness

Spring Kafka có thể chạy auto-commit hoặc manual ack. Với critical consumer:

1. Poll records từ assigned partitions.
2. Xử lý business transaction + idempotency.
3. Chỉ commit offsets khi các records tương ứng đã xử lý an toàn.
4. Khi rebalance, đảm bảo in-flight work/commit logic không phá thứ tự hoặc ghi trùng.

Nếu app xử lý records song song rồi commit **offset cao nhất** trước khi các offset thấp hơn xử lý xong, crash sẽ **bỏ qua** work chưa hoàn thành. Đây là lỗi ứng dụng, không phải lỗi Kafka broker.

### 15.5. Không dùng RabbitMQ task queues như event log thay Kafka mà không có archive

Nếu tiêu chí chính là **một tuần sau tạo consumer group mới để đọc lại toàn bộ sự kiện**, Kafka phù hợp hơn. RabbitMQ có thể làm fan-out realtime, nhưng bản copy queue đã ACK bị xóa nên muốn replay cần thiết kế **audit sink/archival queue/OSS/RDS event store**.

## 16. Exchange routing và task queues: thế mạnh của RabbitMQ

### 16.1. Bốn exchange căn bản

| Exchange | Matching | Ví dụ |
|---|---|---|
`direct` | Routing key **khớp chính xác** binding | `mail.high` đến queue priority |
`topic` | Wildcard segments `*`/`#` | `order.*`, `order.#` |
`fanout` | Broadcast tới mọi bound queues | Refresh caches ở nhiều services |
`headers` | Header-value predicates | Route theo language/tenant/class |

Managed RabbitMQ còn có `x-delayed-message` và `x-consistent-hash` exchanges theo tài liệu/edition. Cần kiểm availability và library compatibility trước khi triển khai.

### 16.2. Fan-out từ một event tới nhiều queues

```mermaid
flowchart LR
    P["Producer publishes order.paid"]
    EX["Topic Exchange: commerce.events"]
    E["Queue: email.q<br/>binding order.paid"]
    L["Queue: loyalty.q<br/>binding order.*"]
    F["Queue: fulfillment.q<br/>binding order.paid"]
    P --> EX
    EX --> E
    EX --> L
    EX --> F
```

Ba consumers trên **cùng một queue** không được ba bản event độc lập; chúng **cạnh tranh nhận work từ queue đó**. Muốn ba business services đều nhận, dùng **ba queues** và bindings tương ứng. Mỗi queue có backlog, TTL, ACK, DLX và consumer capacity riêng.

### 16.3. Publisher confirms và mandatory return

Producer cần bật **publisher confirms** và xem liệu message có thực sự được broker chấp nhận. Nhưng khi exchange không có binding phù hợp, publish vào exchange có thể thành công mà không có queue nào nhận. Với AMQP có thể dùng **mandatory publishing/returns** để phát hiện unroutable messages tùy library/config.

Trong Spring AMQP, dùng `RabbitTemplate` với **publisher-confirm-type=correlated** và **publisher-returns=true**, cùng callbacks để xử lý lỗi; không kết luận `convertAndSend` trả về bình thường là message đã đến đúng queue và consumer hoàn thành.

### 16.4. Queue durability ≠ message persistence ≠ business idempotency

- Queue/exchange `durable` nghĩa tài nguyên tồn tại qua restart theo semantics.
- Persistent delivery mode yêu cầu broker persist messages theo điều kiện.
- Publisher confirm xác nhận publish theo broker/protocol.
- Consumer ACK cho biết xử lý được đánh dấu thành công.
- **Không thứ nào tự đảm bảo business side effect exactly-once**.

### 16.5. Vhost là ranh giới logic, không thay account isolation

ApsaraMQ RabbitMQ dùng **vhost** phân namespace của exchanges/queues/bindings. Vhost khác có thể tách ACL và tên resources, nhưng vẫn dùng chung managed instance resources/cost giới hạn; production/dev có độ nhạy khác nhau nên cân nhắc **instance riêng**.

## 17. RocketMQ message types và thiết kế topics

### 17.1. Normal

Phù hợp notification events, async tasks và fan-out tiêu chuẩn không cần FIFO/delay/transaction semantics.

### 17.2. FIFO

Khi order state transitions phải theo thứ tự, tạo topic **FIFO** và gán **message group = orderId**. Mọi events cùng order ID cần được gửi theo đúng business sequence, và consumer không tự xử lý cùng message group song song phá ordering.

### 17.3. Delay

Tạo topic **Delay** cho nhắc việc hoặc timeout; truyền delivery timestamp theo SDK. Đừng nhầm delay message type với TTL expiry hoặc retry backoff.

### 17.4. Transaction

Tạo topic **Transaction** khi dùng producer local transaction checker và khả năng transaction message 5.x. Đây là contract riêng; không được mix với Normal/Delay/FIFO trong cùng topic.

### 17.5. Mẫu quy ước topic

```text
commerce-order-events-normal-v1
commerce-order-state-fifo-v1
commerce-order-expiry-delay-v1
commerce-order-tx-transaction-v1

Consumer groups:
  fulfillment-service-v1
  billing-reconciler-v1
  notification-service-v1
```

Tên mang ý nghĩa **domain + event/message purpose + type + version**. Cần tôn trọng naming constraints của RocketMQ managed và quota per instance. RocketMQ 5.x **không tự động tạo topics**, kể cả DLQ topic; khởi tạo theo IaC/console/API và kiểm quyền trước deploy.

### 17.6. Subscriber filters/tags

RocketMQ có filter theo tags/SQL expressions theo capabilities, nhưng phải quản trị **subscription consistency** của consumers trong cùng group; nếu mỗi consumer trong group subscribe tags khác nhau tùy tiện có thể mất/không đều messages. Kafka có thể filter ở consumer/stream job; RabbitMQ filter ở exchange bindings trước queue.

## 18. Bảo mật và quyền truy cập trên Alibaba Cloud

### 18.1. Mô hình ba lớp

| Lớp | Kiểm soát | Cảnh báo |
|---|---|---|
Cloud control plane | RAM roles/policies cho tạo/sửa instances, topics, groups, queues | Cloud admin không thay application auth |
Messaging data plane | SDK authentication/ACL, producer/consumer permissions | Chỉ được publish topic A không có nghĩa được consume topic B |
Network/transit | VPC/private endpoint, security group/allowlist, TLS/SASL theo edition | Private VPC không tự encryption mọi connection |

**Không trộn lẫn RAM console/API với client credentials**. RocketMQ 5.x, Kafka và RabbitMQ có cơ chế SDK/protocol riêng để cấp quyền gửi/nhận; phải cấu hình theo docs cụ thể. Không dùng AccessKey dài hạn hardcode trong application.yml.

### 18.2. RocketMQ

RocketMQ 5.x gRPC SDK được Alibaba khuyến nghị cho 5.x, có endpoint và session/auth theo instance. RAM policy/STS credential mode tùy SDK, role và feature support; ưu tiên RAM role/temporary credentials khi chạy ECS/ACK theo service identity được hỗ trợ. Chỉ cấp publish topic/consume group cần thiết; không dùng access key của owner cloud account.

### 18.3. Kafka

Kafka client dùng bootstrap servers và protocol như **PLAINTEXT, SASL_PLAINTEXT, SSL, SASL_SSL** theo loại endpoint/ACL/TLS hỗ trợ. Không đặt `security.protocol=SASL_SSL` nếu instance chưa bật SASL/TLS; cũng không hạ TLS về PLAINTEXT để giải quyết lỗi xác thực trên public Internet.

Tài liệu ApsaraMQ for Kafka nhắc **ACL có thể phụ thuộc Professional/Serverless editions**, và một số VPC transmission encryption chỉ khả dụng với ACL enabled. Cấu hình network, Kafka version, SASL mechanism/JAAS phải lấy từ instance Console.

### 18.4. RabbitMQ

RabbitMQ managed tương thích **AMQP 0-9-1** với username/password cấp qua Console hoặc cơ chế RAM-role SDK theo identity. Namespace vhost, exchange/queue permissions và client authentication khác với Kafka SASL. TLS và whitelist/PrivateLink theo instance edition; không mặc định tất cả AMQP clients có TLS mà không bật SSL port/cert validation.

### 18.5. Secrets và audit

- Lưu client credentials trong **KMS Secrets Manager** hoặc secret system được phê duyệt.
- Dùng VPC/private endpoints khi có thể; hạn chế public access.
- Rotate secrets/certificates theo quy trình, kiểm client reconnect, graceful shutdown.
- Không ghi payload chứa PII, JWT, raw AccessKey hoặc payment data trong broker console test logs.
- Bật ActionTrail/cloud logs cho control-plane changes và monitor auth failures.
- Phân tách dev/test/prod **theo instance hoặc principal**, không để test workers subscribe production financial topics.
- Với data residency, chọn region/zone và DR/cross-region replication theo quy định; việc broker có HA không tự bảo đảm recovery khi toàn region lỗi.

## 19. Message schema, versioning và data governance

### 19.1. Thông tin tối thiểu mỗi event

| Trường | Mục đích |
|---|---|
`event_id` | Dedup xuyên broker/retry |
`event_type` | Consumer dispatch và contract |
`schema_version` | Deserialize compatible payload |
`aggregate_id` | FIFO group/Kafka key/route |
`aggregate_version` | Monotonic business order và stale-event detection |
`occurred_at` | Business event time |
`trace_id / correlation_id` | Distributed tracing |
`source_service` | Ownership/audit |
`data` | Payload business tối thiểu |

### 19.2. Schema change không chỉ là đổi JSON field

Ví dụ thêm field `currency` nullable có thể backward-compatible; đổi `amount_minor_units` từ integer sang string hoặc từ gross sang net là breaking change dù cùng field name. Đặt policy:

- Producer không xóa fields cũ trước khi consumers sẵn sàng.
- Consumer chấp nhận optional fields mới và xử lý unknown fields theo contract.
- Giữ schema-version trong message payload/header và tài liệu.
- Test old/new versions giữa các deploy.
- Dữ liệu trong Kafka retention **còn dùng schema cũ** dù app mới đã deploy.
- DLQ replay sau vài ngày có thể chứa schema từ release trước.

### 19.3. Không gửi dữ liệu lớn và nhạy cảm trực tiếp

Đối với ảnh sản phẩm, hóa đơn PDF hoặc log dump lớn:

```json
{
  "event_id": "evt-image-1001",
  "object_uri": "oss://shop-lab-bucket/uploads/order-1001.png",
  "checksum_sha256": "synthetic-hash",
  "schema_version": 1
}
```

Consumer dùng OSS SDK/STS role có quyền cần thiết và xác minh checksum/content type; payload không cần chứa binary file. Không đưa URL public có chữ ký truy cập vĩnh viễn hoặc password vào event; quyền OSS và message retention là hai security boundaries khác nhau.

## 20. Spring Boot tích hợp Kafka, RabbitMQ và RocketMQ

Các ví dụ dưới đây hướng tới **Spring Boot 3.x** với Java 17+, dùng instance **test** và các endpoint do Alibaba Cloud Console cung cấp. Đây là hướng dẫn cấu trúc code chứ không phải ba ứng dụng hoàn chỉnh sẵn sàng deploy. Để chạy phải bổ sung cấu hình authentication/TLS đúng instance, serialization/schema, health, retry, transaction, logging, dependency versions và bean wiring.

### 20.1. Spring Kafka: dependency

```xml
<!-- POM tối giản; versions được Spring Boot dependency management quản lý. -->
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
```

Spring Kafka dùng standard Kafka client; không phải thay hết ứng dụng bằng SDK riêng chỉ vì broker chạy Alibaba Cloud.

### 20.2. Spring Kafka: cấu hình datasource của broker

```yaml
# application.yml — mẫu cho instance TEST, tham số security chỉ là ví dụ.
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      group-id: order-analytics-test
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      enable-auto-commit: false
      auto-offset-reset: earliest
    listener:
      ack-mode: manual_immediate
```

**Chưa cấu hình TLS/SASL trong đoạn trên**; thêm `security.protocol`, SASL mechanism, JAAS/truststore theo chính xác endpoint/edition, lấy secrets từ secret manager. `auto-offset-reset=earliest` **chỉ áp khi group chưa có committed offset hoặc offset không hợp lệ**, không tự rewind group đang chạy.

### 20.3. Spring Kafka: producer và consumer với manual ACK

```java
// MẪU API sử dụng Spring Kafka, cần imports và bean/config đúng dự án.
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String eventJson) {
        // Async send: caller phải xử lý future success/failure thật.
        kafkaTemplate.send("orders.events", orderId, eventJson)
            .whenComplete((result, ex) -> {
                if (ex != null) {
                    // Không đánh dấu outbox SENT; retry có backoff.
                    log.error("Kafka publish failed", ex);
                } else {
                    // Chỉ đánh dấu outbox SENT theo transaction/repository policy.
                    log.info("Kafka record acknowledged");
                }
            });
    }
}
```

Ví dụ consumer:

```java
// Chỉ minh họa processing/ACK; phải định nghĩa OrderEvent, handler và errors.
@Component
public class OrderAnalyticsConsumer {
    private final OrderEventService service;

    public OrderAnalyticsConsumer(OrderEventService service) {
        this.service = service;
    }

    @KafkaListener(topics = "orders.events", groupId = "order-analytics-test")
    public void onEvent(
            ConsumerRecord<String, String> record,
            Acknowledgment acknowledgment) {
        // Business transaction + dedup by event_id bên trong method.
        service.processIdempotently(record.value());
        acknowledgment.acknowledge();
    }
}
```

**Không gọi `acknowledge()` trong `finally` nếu xử lý thất bại.** Với lỗi, để Spring Kafka error handler đã cấu hình thực hiện bounded retry/DLT; điều chỉnh `DefaultErrorHandler`/`DeadLetterPublishingRecoverer` để không retry mãi poison event và chỉ commit offset khi an toàn. Với xử lý records song song, bảo vệ offset order.

### 20.4. Spring AMQP: dependency

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

### 20.5. Spring AMQP: kết nối và consumer

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST}
    port: 5672
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: commerce-lab
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
        max-concurrency: 8
    publisher-confirm-type: correlated
    publisher-returns: true
```

Đoạn trên minh họa **non-TLS default port** và chưa có SSL settings. **Không dùng nguyên mẫu để kết nối qua Internet**. Với instance yêu cầu TLS, bật `spring.rabbitmq.ssl.enabled=true` và đúng TLS port, truststore/certificate validation theo console, không chỉ đổi port ngẫu nhiên.

```java
// MẪU Spring AMQP: manual ack sau business transaction.
@Component
public class MailQueueWorker {
    private final MailJobService service;

    public MailQueueWorker(MailJobService service) {
        this.service = service;
    }

    @RabbitListener(queues = "mail.jobs")
    public void consume(
            String body,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {
        try {
            service.processIdempotently(body);
            channel.basicAck(deliveryTag, false);
        } catch (PermanentMessageException ex) {
            // Chỉ nếu DLX đã được bind đúng; không tạo infinite loop.
            channel.basicNack(deliveryTag, false, false);
        } catch (TransientMessageException ex) {
            // Trong production, để policy retry có delay xử lý;
            // requeue=true liên tục có thể tạo retry storm.
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
```

Đoạn code ở trên **đưa cả transient failure vào DLX** để tránh immediate requeue storm; một hệ thống production thường dùng **retry queue có delay** hoặc **managed queue retry policy** để thử lại lỗi tạm thời, không DLQ ngay. Bảo đảm các exception classes, DLX bindings, retry routes, callbacks và channel handling được triển khai/test. Nếu DLX chưa cấu hình, `requeue=false` có thể làm mất message.

### 20.6. Spring AMQP producer với routing key

```java
// Bean RabbitTemplate đã cấu hình publisher confirms và returns.
@Service
public class MailJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public MailJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String jsonPayload) {
        rabbitTemplate.convertAndSend(
            "commerce.events",
            "mail.send",
            jsonPayload);
        // Không coi lệnh return bình thường là delivery đã thành công:
        // xử lý confirm/return callbacks và outbox status.
    }
}
```

**Exchange + queue + binding phải tồn tại đúng vhost**. Có thể khai báo bằng Console hoặc Spring AMQP beans/IaC theo môi trường; với managed Alibaba Cloud, kiểm hạn chế resource declaration và quyền RAM/AMQP trước khi để application tự khai báo.

### 20.7. RocketMQ 5.x gRPC SDK: phần cần cấu hình

RocketMQ 5.x ưu tiên **RocketMQ 5.x gRPC Java SDK** được Alibaba Cloud khuyến nghị, không dùng ví dụ client `DefaultMQProducer` của 4.x cho topic 5.x khi chưa xác minh protocol/compatibility.

```java
// PSEUDOCODE biểu đạt API 5.x; phiên bản jar/import/credential
// provider phải lấy từ RocketMQ SDK reference của instance.
ClientServiceProvider provider = ClientServiceProvider.loadService();

ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
    .setEndpoints("<ROCKETMQ_5X_ENDPOINT>")
    .setCredentialProvider(credentialProviderForThisInstance)
    .build();

Producer producer = provider.newProducerBuilder()
    .setClientConfiguration(clientConfig)
    .setTopics("commerce-order-events-normal-v1")
    .build();

Message message = provider.newMessageBuilder()
    .setTopic("commerce-order-events-normal-v1")
    .setKeys("evt-order-1001-v3")
    .setBody(eventJson.getBytes(StandardCharsets.UTF_8))
    .build();

SendReceipt receipt = producer.send(message);
producer.close();
```

Trong ứng dụng Spring Boot, **Producer nên là bean dùng chung, được đóng ở shutdown**, không tạo/đóng mỗi HTTP request như đoạn cô đọng này. Để gửi FIFO, SDK cần đặt `message group` và dùng topic FIFO; để gửi Delay, đặt delivery timestamp và topic Delay; để dùng Transaction, triển khai transaction checker và topic Transaction. Tên method/credentials có thể khác theo phiên bản SDK nên không coi pseudocode này là một chương trình chạy được khi chưa bổ sung dependencies/config.

### 20.8. RocketMQ 5.x consumer: chỉ ACK sau khi xử lý an toàn

```java
// PSEUDOCODE định hướng xử lý callback/consume result ở 5.x.
MessageListener listener = view -> {
    try {
        orderService.processIdempotently(
            StandardCharsets.UTF_8.decode(view.getBody()).toString());
        return ConsumeResult.SUCCESS;
    } catch (Exception ex) {
        // Broker retry policy xử lý; sau max retries sẽ vào DLQ
        // chỉ khi dead-letter retention đã cấu hình.
        return ConsumeResult.FAILURE;
    }
};
```

Trong implementation thật cần kiểm `MessageView.getBody`, buffer/charset, listener API của SDK, consumer group, subscription expression/filters, queue/fifo handling, concurrency và recovery. **Không ACK SUCCESS nếu write RDS rollback hoặc downstream side effect vẫn chưa chắc đã hoàn tất**.

### 20.9. Spring Cloud Alibaba RocketMQ và API 4.x

Một số tutorials dùng Spring Cloud Alibaba RocketMQ starter với `RocketMQTemplate`, `@RocketMQMessageListener`, nhưng compatibility/phụ thuộc RocketMQ **4.x vs 5.x** có thể khác lớn. Trước khi chọn:

1. Kiểm instance RocketMQ 5.x hay 4.x.
2. Kiểm SDK/protocol (5.x gRPC hay legacy TCP).
3. Kiểm starter/client dependency version tương thích broker.
4. Kiểm FIFO/Delay/Transaction message API thực tế.
5. Chạy integration tests với Alibaba Cloud **instance test**, không chỉ mock Producer.

Không “cứ import RocketMQTemplate” rồi tuyên bố đã dùng được toàn bộ tính năng 5.x.

## 21. Bảng chọn dịch vụ theo tình huống cụ thể

| Yêu cầu | Lựa chọn ưu tiên | Vì sao | Khi nào chọn cách khác |
|---|---|---|---|
Gửi email, webhook, resize ảnh | **RabbitMQ** | Task queues, routing key, manual ACK, DLX | RocketMQ nếu đã dùng thống nhất và delay mạnh |
Checkout cần delayed timeout và FIFO per order | **RocketMQ 5.x** | Delay/FIFO message types | RabbitMQ với design queue/delay/ordering được test |
Tạo 10 consumer groups đọc lịch sử 7 ngày | **Kafka** | Offset/replay trong retention | RocketMQ nếu chỉ fan-out online, retention scope nhỏ |
Clickstream 100.000 events/s, Flink analytics | **Kafka** | Partitioned log + streaming ecosystem | RocketMQ ở link/flink connector phù hợp và no replay long-term |
Fan-out theo headers/route chính xác | **RabbitMQ** | Exchange bindings flexible | RocketMQ tags/filters nếu rules đơn giản |
MySQL CDC → data lake/analytics | **Kafka** hoặc DTS/Flink theo pipeline | Event log, replay, connectors | Nếu managed DTS one-way sync trực tiếp đáp ứng nhu cầu |
Workflow order state cần FIFO và retries managed | **RocketMQ** | Message group/FIFO, consumer retry | Kafka ordered partitions khi replay/log là yêu cầu mạnh |
Multi-tenant per-tenant queue routing | **RabbitMQ** | Exchanges/queues/vhosts | Nhưng rất nhiều queues cần quản trị quota/cost |
Transactional message producer có checker | **RocketMQ 5.x** | Transaction message native | Outbox với Kafka/Rabbit hoặc bất kỳ broker |
Đọc lại sự kiện 30 ngày để sửa report | **Kafka** với retention/storage sizing | Core log replay | OSS/RDS event store nếu retention quá dài/chi phí |
Thông báo business fan-out ngắn hạn | **RocketMQ hoặc RabbitMQ** | Phụ thuộc routing/order/delay | Kafka khi cần independent log replay |
Strict global ordering toàn hệ thống | **Không broker nào là giải pháp “miễn phí”** | Trade-off throughput/availability | Thiết kế single-writer + total order source nếu bắt buộc |

### 21.1. Quy trình chốt quyết định qua 7 câu

1. Message là **command** hay **event**? Nếu command cần routing đa dạng, RabbitMQ đáng xem.
2. Có cần **replay lịch sử và nhiều consumer groups** trong nhiều ngày? Nếu có, ưu tiên Kafka.
3. Có cần **native FIFO/delay/transactional message types**? Nếu có, cân nhắc RocketMQ 5.x.
4. Cần **strict order đến mức nào**: trong order/customer, partition hay toàn hệ thống? Kiểm behavior khi failover.
5. Khi consumer fail 20 lần, message **đi đâu**? Với RocketMQ 5.x bật retention DLQ; RabbitMQ cấu hình DLX; Kafka tạo DLT handler.
6. SLO tải bao nhiêu **send TPS + receive TPS + bytes/s + consumer backlog**? Kiểm quota/billing theo edition.
7. Đội đang có SDK/monitoring và security tooling nào? Tránh thêm một broker chỉ để giảm 10 dòng code.

### 21.2. Mẫu quyết định kiến trúc (ADR)

```text
Title: Broker for order fulfillment notifications
Business owner: Commerce / Fulfillment
Candidates: RocketMQ 5.x, Kafka, RabbitMQ
Must-have:
  - Per-order state ordering
  - Delay cancel-unpaid-order up to 30 min
  - Bounded retry + observable DLQ
  - p99 processing latency < 5 sec for normal events
Nice-to-have:
  - Replay 7 days of full event history
  - Open-source client portability
Decision:
  - Candidate & edition:
  - Trade-offs:
  - Failure modes:
  - Security controls:
  - Capacity/cost:
  - Migration & rollback:
  - Validation evidence:
```

Người thiết kế cần ghi rõ **phiên bản/edition/region và bằng chứng benchmark**; một ADR chỉ có dòng “chọn Kafka vì throughput cao” chưa đủ.

## 22. High availability, disaster recovery và failure semantics

### 22.1. Managed broker không bằng availability end-to-end

Alibaba Cloud có các dịch vụ messaging managed với nhiều replicas và multi-zone/HA features tùy edition. Nhưng một instance đạt SLA cao vẫn không bảo đảm hệ thống kinh doanh luôn thực thi thành công:

```mermaid
flowchart LR
    API["API Producer"]
    DNS["Endpoint / routing"]
    BROKER["Managed ApsaraMQ instance"]
    CON["ACK Consumer"]
    DB["RDS / downstream API"]
    API --> DNS --> BROKER --> CON --> DB
```

Mỗi cạnh có thể lỗi: network partition, DNS không resolve, token hết hạn, producer timeout, consumer crash, DB quá tải. SLO phải đo **“event tới lúc business effect hoàn thành”**, không chỉ broker `PublishSuccess`.

### 22.2. Các trường hợp lỗi

| Sự kiện | Điều xảy ra | Phòng vệ |
|---|---|---|
Broker unavailable 20 giây | Producer publish fail/timeout | RDS outbox, retry/backoff, no duplicate |
Network loss sau broker ACK | Producer không rõ publish outcome | Retry với stable business event ID |
Consumer crash sau RDS commit trước ACK | Message redeliver | Inbox/unique constraint/idempotent apply |
Consumer chạy chậm nhiều phút | Backlog/lag tăng | Scale theo partitions/queue throughput, downstream quotas |
Downstream RDS outage | Retry storm/poison | Circuit breaker, DLQ, pause/resume có kiểm soát |
One availability zone gặp sự cố | Broker có thể failover/partial availability | Kiểm edition/multi-zone, reconnect/rebalance |
Entire region outage | Endpoint mất | Cross-region backup/replication plan, RPO/RTO, manual/automated failover |
Credential rotation/revocation | Client auth lỗi | Secret rotation rollout + readiness |
Schema breaking change | Old events không parse được | Backward-compatible consumers/DLQ replay |
Message retention expired | Consumer không còn replay được | OSS archive/rebuild + lag alerts |

### 22.3. Cross-region failover không phải tự động mọi sản phẩm

Đối với RocketMQ/Kafka/RabbitMQ, khả năng cross-region sync/migration và DR khác theo edition. Nếu yêu cầu **RPO=0** hoặc không được xử lý trùng trong toàn vùng, cần kiểm **data replication semantics, offset/message-group preservation, client switchover và conflicting writers**. Không tự tuyên bố “broker có multi-zone là chịu được mất cả region”.

### 22.4. Khi switch instance, business event ID là nền tảng

Nếu producer publish lại các event chưa có ACK sang instance dự phòng, events có thể đã được xử lý ở instance chính trước outage. Dùng **event ID không đổi** để consumer ở instance mới không tạo duplicate side effects. Cần kiểm việc **chuyển group/offset/subscriptions, DLQ và pending delayed messages**; không chỉ cập nhật DNS.

### 22.5. Graceful shutdown Spring Boot workers

Khi ACK Pod nhận SIGTERM:

1. Ngừng nhận thêm messages/HTTP traffic theo framework.
2. Chờ in-flight business operations hoàn thành trong bounded grace period.
3. ACK/commit offsets những records đã xử lý an toàn.
4. Không ACK sớm phần chưa xử lý; chấp nhận redelivery và dùng idempotency.
5. Đóng client connections sạch, đo rebalances và retries.

Với Kafka, consumer group rebalance khi Pod scaling có thể tạm giảm throughput. Với RabbitMQ, những unacked deliveries của connection chết có thể được phân phối lại. Với RocketMQ 5.x, message inflight có retry/visibility semantics riêng. Test failure injection **ở môi trường test**.

## 23. Giám sát và cảnh báo: metric nào cho broker nào?

### 23.1. SLO phải có cả broker lẫn business

| SLI | Câu hỏi | Ví dụ mục tiêu tham khảo |
|---|---|---|
Publish success rate | Bao nhiêu events được broker xác nhận? | Ví dụ ≥99,9% theo mức quan trọng |
Publish latency p95/p99 | Producer chờ broker bao lâu? | Theo API SLO |
Consumer processing success | Messages qua business handler thành công? | Theo domain |
End-to-end event age | Event source commit → business action done | 5 giây cho notification |
Backlog/time-to-drain | Có đang tích tụ nhanh hơn xử lý? | Không vượt retention/deadline |
Retry/DLQ rate | Lỗi lặp hoặc poison events? | DLQ phải alert theo severity |
Message schema errors | New producer version phá contract? | Không âm thầm discard |
Auth/network errors | TLS/STS/ACL/route failures? | Alert sớm |
Cost per processed event | Chi phí broker + compute + downstream | Theo budget |

Các mục tiêu con số là **giả định để thực hành**, không phải SLA của Alibaba Cloud. Với nghiệp vụ tồn kho/thanh toán, chỉ nhìn broker p99 mà không đo lỗi/idempotency sẽ thiếu.

### 23.2. RocketMQ metrics

Tài liệu RocketMQ 5.x dashboard nêu các metrics:

- Topic message sending TPS/success/latency.
- Consumer group **queueing latency** và **consumer lag latency**, đều tính thời gian từ mốc message ready/oldest pending theo định nghĩa.
- **Dead-letter messages/min**, ví dụ `rocketmq_send_to_dlq_messages`.
- Message storage size, instance API request/reply và quotas/throttling.
- Online consumer clients, pending/inflight và retry rate theo edition.

**Đừng nhầm “queueing latency” với tổng business processing latency**; một consumer có thể nhận nhanh nhưng gọi downstream RDS mất 30 giây. Đồng thời DLQ count bằng 0 **không chứng minh không có message bị loại** nếu RocketMQ 5.x dead-letter retention chưa bật; xem retry exhaustion policy.

### 23.3. Kafka metrics

ApsaraMQ for Kafka CloudMonitor hỗ trợ:

- `message_accumulation` theo consumer group, topic/partition.
- `instance_disk_capacity`, với cảnh báo sớm trước ngưỡng ảnh hưởng retention.
- Instance input/output B/s, network, partition usage, throttling.
- Consumer connection state, rebalance rate, committed offsets, lag.

Tài liệu CloudMonitor 21/09/2026 lưu ý các metrics theo **committed offsets**, và có thể trễ ~1 phút; nếu consumer **không commit** hoặc commit sai, dashboard lag có thể hiển thị **khác đáng kể so với việc app đã xử lý**. Kết hợp ứng dụng `lastProcessedEventTime`/`processed_event_count` và Kafka group committed offsets để phát hiện.

### 23.4. RabbitMQ metrics

Theo RabbitMQ Queue/Monitoring docs, quan sát:

- Ready messages, unacked messages, queue total length.
- Publish/deliver/ACK/NACK/reject rates.
- Consumer count, channel/connection count, connection churn.
- Message retry attempts, dead-letter exchanges/queues.
- Queue backlog age, consumer processing latency và routing failures.
- Quota/TPS throttling, EIP/VPC networking và auth errors.

Một queue có `ready=0` nhưng `unacked=100000` **không có nghĩa mọi job đã hoàn tất**; có thể workers prefetch nhiều messages rồi treo. Cần phân biệt messages **chưa giao** và **đã giao nhưng chưa ACK**.

### 23.5. Alert rules mẫu

```text
High severity:
  Payment/order consumer DLQ > 0,
  event end-to-end lag > business SLO,
  consumer cannot commit DB transaction,
  unexpected broker auth revocation,
  Kafka retention at risk / disk critical.

Medium severity:
  Backlog increasing for > 10 minutes,
  RocketMQ throttled send attempts > baseline,
  RabbitMQ unacked messages rising,
  Consumer rebalance/reconnect rate spike,
  Kafka partition utilization > planned capacity.

Cost/operation:
  Instance deployed but unused for > owner review window,
  Message retention and storage exceed forecast.
```

**Các mốc 10 phút/threshold là ví dụ**, điều chỉnh theo hệ thống. Một queue email marketing có thể chấp nhận delay 2 giờ; queue cập nhật tồn kho không thể.

## 24. Chi phí: so theo khối lượng thực, không lấy giá instance đơn

### 24.1. Cấu phần bill theo dịch vụ

| Sản phẩm | Billing models trong tài liệu 2026 | Hạng mục cần tính |
|---|---|---|
**RocketMQ 5.x** | Non-Serverless subscription/pay-as-you-go; Serverless shared/dedicated pay-as-you-go | Messaging TPS, instance compute, storage, topics/groups, network, elastic TPS theo series |
**Kafka** | Reserved/pay-as-you-go và Serverless theo edition | Traffic/throughput spec, disk, partition count, network/EIP |
**RabbitMQ** | Subscription Enterprise/Platinum; Serverless pay-by-request hoặc provisioned+elastic | Messaging requests/TPS, provisioned capacity, connections, queues, network/edition |

Tài liệu RabbitMQ 02/06/2026 và Kafka 09/07/2026 nêu nhiều hình thức tính phí; **không áp một bảng đơn giá cho mọi edition**. RocketMQ 28/08/2026 tách **Serverless** và **non-Serverless**, đồng thời có TPS/request-billing khác nhau.

### 24.2. Fan-out làm tăng bill

Giả sử **10.000 messages/s** với **5 independent consumer groups**:

```text
Producer sends:    10.000 messages/s
Logical receives:  50.000 messages/s (nếu mọi group nhận đủ)
Total send + receive attempts:
                   60.000 requests/s trước retries
```

Với RocketMQ, cách tính TPS có multiplier cho **message size/advanced type** và series riêng; với Kafka, fan-out làm tăng read throughput/network/consumer compute, nhưng không nhất thiết tính per receive operation; với RabbitMQ, nhiều queues/ACKs liên quan request metering. **Đừng dùng một công thức chung nhân 6 rồi gọi đó là hóa đơn của cả ba**.

### 24.3. Kafka storage + retention impact

Retention 7 ngày thay vì 1 ngày có thể tăng dung lượng log cần thiết gần gấp 7 lần ở traffic ổn định, **trước compression/replicas/compaction**. Nếu consumer mới chỉ cần 3 giờ replay nhưng bạn giữ 90 ngày, trả phí lưu trữ không nhất thiết tạo thêm business value. Nếu compliance yêu cầu lưu 1 năm, lưu bản audit vào OSS/warehouse có thể hợp lý hơn giữ Kafka hot log 1 năm, tùy nhu cầu replay.

### 24.4. RocketMQ elastic TPS và capacity

Một số RocketMQ instance tiers cho phép **elastic TPS**; tài liệu ghi phí phần vượt base TPS có thể tính theo **mức excess TPS cao nhất trong chu kỳ một giờ**. Một burst rất ngắn vẫn có thể ảnh hưởng chi phí giờ đó. Với workload flash sale:

- Đo peak TPS thay vì chỉ average.
- Tính publish + consume traffic và type multiplier.
- Dự phòng producer retry khi bị throttled.
- Khi vượt base thường xuyên, cân nhắc instance spec/tier thay vì chịu elastic surcharge liên tục.

### 24.5. RabbitMQ request billing không thể ước chỉ từ số business orders

Một order có thể tạo 1 business event nhưng RabbitMQ publish tới 3 queues và mỗi queue có ACK/NACK/retry. Retry storm làm số operations và downstream compute tăng. Cần đo **per exchange/queue operations** theo edition và cách sản phẩm quy đổi request units, không chỉ đếm `OrderCreated`.

### 24.6. Cost of ownership

```text
Messaging TCO =
  Broker instance / TPS / partition / request charges
  + Storage retention and replication
  + Network/public endpoint/EIP where applicable
  + App producers/consumers CPU/RAM/pod autoscaling
  + RDS/OSS/third-party side effects
  + Monitoring, SLS/ARMS logs, traces, DLQ archives
  + Migration, DR testing and on-call operations.
```

Một broker giảm phí hàng tháng nhưng yêu cầu đội tự viết nhiều logic replay/DLQ/transaction orchestration có thể có **TCO cao hơn** giải pháp managed phù hợp. Ngược lại, dùng cả ba sản phẩm chỉ vì “best of breed” có thể làm bảo mật/vận hành phức tạp hơn nhiều.

## 25. Quy trình triển khai production và thay đổi có kiểm soát

### 25.1. Preflight tài nguyên

1. Chọn **region/edition/instance type** đáp ứng SLA, retention, network và quota.
2. Ghi rõ **topic/exchange/queue/consumer group taxonomy** và owner.
3. Đặt producer/consumer identities và **least-privilege permissions**.
4. Cấu hình TLS/SASL/AMQP credentials, KMS secrets, VPC/SG/PrivateLink khi phù hợp.
5. Xác định message schema, max size, event IDs, producer retry và idempotency.
6. Định nghĩa retry/DLQ/dead-letter retention và reprocessing owner.
7. Cài metrics/alerts **trước** khi mở consumer traffic.
8. Dự báo QPS/TPS, bytes/s, partitions/queues, retention, fan-out và bill.
9. Dùng IaC/ROS/Terraform khi resource providers hỗ trợ, tránh drift giữa staging/prod.
10. Lên kế hoạch resource cleanup, credential rotation và incident runbook.

### 25.2. Canary producer/consumer

```mermaid
flowchart TD
    A["Provision test broker + ACL"]
    B["Publish synthetic events"]
    C["Start test consumer group/queue"]
    D["Validate ACK/idempotency/order"]
    E["Inject timeout/retry/DLQ scenario"]
    F{"SLO và recovery đạt?"}
    G["Canary 1-5% business events"]
    R["Rollback / fix configuration"]
    H["Expand traffic + monitor"]
    A --> B --> C --> D --> E --> F
    F -- "Đạt" --> G --> H
    F -- "Không" --> R --> D
```

**Chỉ dùng dữ liệu giả hoặc data đã được phê duyệt**, không chạy lỗi giả lập trên queue production/payment. Producer should have outbox so **canary failure không làm mất business events**.

### 25.3. Không tự tạo DLQ lần đầu sau incident

Khi có poison messages, team cần DLQ và alert **đã có sẵn**. Với RocketMQ 5.x, tạo DLQ topic và bật retention **trước traffic**. Với RabbitMQ, khai báo dead-letter exchange + queue + binding và policy. Với Kafka, tạo retry/DLT topics, error handlers và permission trước.

### 25.4. Release schema và consumer deployments

Quy trình **consumer-first** thường giảm rủi ro:

1. Consumers đọc được schema cũ và mới.
2. Deploy updated consumers và quan sát metrics.
3. Producer bắt đầu phát schema mới với version.
4. Theo dõi poison/DLQ và errors ở tất cả consumer groups.
5. Chỉ deprecate field/schema cũ sau retention + lag window đủ.

Đối với Kafka, consumer mới phải còn đọc được **old records trong retention**; với RocketMQ/RabbitMQ, DLQ có thể giữ event schema cũ hơn deployment hiện tại.

### 25.5. Managed resource lifecycle

Sau test/PoC, không chỉ dừng consumers rồi để broker chạy:

- Kafka pay-as-you-go instances có thể **tiếp tục tính phí khi còn tồn tại**, kể cả không có topic traffic.
- RocketMQ non-serverless instance compute và RabbitMQ managed subscription có billing theo runtime/purchased tier.
- Delete resources theo đúng scope test, bảo đảm không chứa message chưa xử lý.
- Thu hồi clients/RAM grants, update audit, clean logs/secrets theo retention.

## 26. Runbook sự cố: broker healthy nhưng business messages không hoàn thành

### 26.1. Thứ tự xác định vấn đề

```mermaid
flowchart TD
    A["Business event không hoàn thành"]
    B{"Producer nhận broker ACK?"}
    C["Check producer timeout, auth, TLS, quota, outbox"]
    D{"Message route tới đúng topic/queue/group?"}
    E["Check topic message type / Kafka partition / Rabbit binding"]
    F{"Consumer đang nhận?"}
    G["Check group offsets, connections, queue ready/unacked"]
    H{"Business handler thành công?"}
    I["Check RDS/API latency, poison, retry/DLQ"]
    J["Check ACK/offset commit + idempotency state"]
    A --> B
    B -- "Không/không rõ" --> C
    B -- "Có" --> D
    D -- "Không" --> E
    D -- "Có" --> F
    F -- "Không" --> G
    F -- "Có" --> H
    H -- "Không" --> I
    H -- "Có" --> J
```

### 26.2. Bảng triệu chứng theo broker

| Triệu chứng | Nguyên nhân khả dĩ | Điều tra và xử lý |
|---|---|---|
RocketMQ send trả type mismatch | Topic Normal nhưng producer gửi FIFO/Delay/Transaction | Tạo/đổi đúng topic type, SDK 5.x |
RocketMQ publish bị throttled | TPS vượt quota, elastic chưa bật/capacity thấp | Backoff producer, outbox, sizing, quota |
RocketMQ retry hết và message biến mất | Dead-letter retention **chưa bật** | Bật retention, tạo DLQ topic, alert trước production |
RocketMQ FIFO group nghẽn | Poison message hoặc tất cả keys cùng one group | Fix handler, đúng business key, DLQ, capacity |
RocketMQ subscriber không nhận tags | Subscription expressions không nhất quán trong group | Kiểm consumer filters/group identity |
Kafka topic có data nhưng group không đọc lịch sử | Group mới dùng `auto.offset.reset=latest` | Reset policy có kiểm, replay nếu còn retention |
Kafka backlog tăng | Consumer chậm, partition quá ít, rebalances, downstream DB quá tải | Offsets, CPU, partition count, app p99 |
Kafka lag metric sai thực tế | Consumer không commit offsets đúng hoặc metrics chậm | App-level processed count + committed offsets |
Kafka record bị mất sau thời gian | Retention expiry/disk pressure | Disk alerts, retention/archival architecture |
Kafka ordering thay đổi quanh failover | Storage/message mode hoặc repartition | Check local/partitionally ordered mode và key |
RabbitMQ publish ACK nhưng consumer không nhận | Exchange không có binding, wrong routing key/vhost | Publisher returns/mandatory, bindings |
RabbitMQ `Ready=0, Unacked cao` | Prefetch giữ nhiều messages, worker treo | Connection/channel/prefetch/handler timings |
RabbitMQ queue liên tục NACK | Poison message requeue loop | Bounded retries + DLX thay immediate requeue |
RabbitMQ message không vào DLQ | DLX thiếu binding/requeue=true hoặc TTL chưa tới | Queue DLX config, routing, retry policy |
RabbitMQ lỗi `AccessDenied` | ACL/RAM/vhost/AMQP user không hợp lệ | Identity mapping và scoped privileges |
Cả ba: business side effect lặp | Crash sau DB commit trước ACK | Inbox/dedup/event ID, idempotent downstream |
Cả ba: sự kiện bị mất sau commit RDS | App publish thất bại chưa có outbox | Transactional outbox, relay retry |
Cả ba: lag tăng sau flash sale | Consumer bottleneck/downstream TPS | Scale có quota, rate limit, failure isolation |
Cả ba: timeout sau credential rotation | Clients giữ key/cert cũ | Secret rollout, TLS verification, reconnect |
Cả ba: phí bất ngờ | Retention quá dài, queue backlog, idle instance | Inventory, Billing và cleanup plan |

### 26.3. Runbook khi duplicate payment/email

1. **Không xóa toàn bộ topic/queue** để ngăn duplicates; dữ liệu và tiến độ cần giữ để điều tra.
2. Lấy `business event_id` và `aggregate_id/version` của những messages bị nghi lặp.
3. Kiểm consumer `processed_events`/inbox DB và downstream effect IDs.
4. Tìm producer retries, Kafka rebalances, RocketMQ retry/DLQ replay, RabbitMQ ACK lost hoặc manual redrive.
5. Xác định side effects thật đã thực thi bao nhiêu lần, có provider idempotency key không.
6. Nếu có giao dịch tài chính sai, thực hiện **business compensation** được duyệt; không xóa DB row để che lỗi.
7. Sửa handler: unique constraints, ACK/commit timing, relay outbox và retry policy.
8. Dùng synthetic test reproduce `commit success → ACK timeout` trong test trước release.

### 26.4. Runbook khi Kafka consumer lag đột biến

1. Xác định **topic/partition/group**, lag count và elapsed time từ last committed offset.
2. Kiểm consumer CPU, GC, poll loop, max processing time, stuck HTTP/RDS calls.
3. Xem partition skew: một partition hot có thể tạo backlog dù các others rỗng.
4. Phân biệt **broker throttling** với **consumer saturation**.
5. Nếu partitions=8 và consumers=32, tăng lên 64 Pods không giúp phân phối thêm partitions.
6. Tối ưu batch, database writes, concurrency có ràng buộc, hoặc tăng partitions có migration ordering plan.
7. Tránh reset offset tới latest khi business chưa cho phép bỏ messages.
8. Sau catch-up, kiểm **data correctness** và replay group offset, không chỉ metric lag về 0.

### 26.5. Runbook khi RabbitMQ queue backlog tăng

1. Đọc `Ready/Unacked/Consumers`, phân biệt chưa được giao và đang xử lý.
2. Kiểm `prefetch` và `channel/connection`; tránh hàng ngàn consumers gắn trên một shared connection không hợp lý.
3. Đo processing p95, downstream latency và exception/retry rate.
4. Kiểm exchange binding/routing có gửi sai queue/tăng fan-out bất thường.
5. Đặt bounded retry; nếu poison, route DLX an toàn và triage.
6. Tăng consumers/queues khi phù hợp, kiểm per-instance throughput and billing quotas.
7. Có requeue storm thì tạm điều tiết producers/consumers có kiểm soát, không purge queue đang chứa nhiệm vụ quan trọng.

### 26.6. Runbook RocketMQ 5.x dead-letter

1. Mở Console, xác minh group đang có **dead-letter retention enabled**.
2. Xem `rocketmq_send_to_dlq_messages`/DLQ topic metrics.
3. Kiểm dead-letter topic có đúng loại và retention period đủ.
4. Lấy business event ID/payload schema, lỗi gốc, retry count và consumer revision.
5. Sửa lỗi parser/business hoặc điều kiện hạ tầng trước khi replay.
6. Dùng consumer redrive riêng, **idempotent**, giới hạn QPS và có audit.
7. Không route DLQ về original topic bằng một vòng lặp vô hạn.

### 26.7. Thay đổi cấu hình broker có thể gây gián đoạn

Tài liệu Kafka ngày 21/09/2026 cảnh báo **sửa message configuration** trên một số editions có thể kích hoạt **rolling restart**, gây disconnect ngắn. Khi tăng retention/max message size:

- Đánh giá tác động và maintenance window.
- Kiểm client auto reconnect/backoff.
- Kiểm partitions/lag trước và sau.
- Không thực hiện cùng lúc broker config change, producer schema change và consumer deploy nếu không có orchestration.

RocketMQ/RabbitMQ thay instance specs/editions cũng có impact riêng; đọc change impact docs của chính instance trước thao tác.

## 27. Bài thực hành: chọn broker cho ba workload, kiểm chứng failure modes

### 27.1. Bối cảnh và yêu cầu

Team phát triển ứng dụng **Commerce Lab** dùng Spring Boot trên ECS hoặc ACK test. Có **RDS MySQL lab** với bảng order và outbox. Ba use cases:

- **Workload A — Email job:** một lệnh gửi email, có nhiều workers; retry thất bại, route poison message tới DLQ.
- **Workload B — Order workflow:** mỗi order có `CREATED → PAID → SHIPPED`, cần ordering per order và delayed expiry cho đơn chưa thanh toán.
- **Workload C — Analytics event log:** các events cần được **2 consumer groups độc lập** đọc; nhóm thứ ba được tạo sau đó để replay history còn giữ.

Học viên **không bắt buộc tạo đủ cả ba managed instances** nếu chi phí/quota không phù hợp. Có thể chọn một service triển khai thực tế trong account test, còn hai dịch vụ còn lại mô hình hóa/so sánh theo docs và test matrix. Nếu có đủ sandbox, chạy ba tracks độc lập với dữ liệu giả.

### 27.2. Điều kiện trước khi tạo tài nguyên

| Tài nguyên | Yêu cầu | Giới hạn |
|---|---|---|
Alibaba Cloud account test | RAM role có quyền tạo resource trong region lab | Không dùng root account |
RDS MySQL test | Orders + outbox và unique event_id | Không chứa dữ liệu khách hàng thật |
RocketMQ 5.x test | Topics Normal/FIFO/Delay, groups và DLQ topic | Billing/TPS/quota được duyệt |
Kafka test | Topic 4 partitions, 3-day retention tùy edition hỗ trợ | Disk/partition limits |
RabbitMQ test | Vhost, topic exchange, work queue + DLX | Retry/DLX/TTL được cấu hình |
Spring Boot test | Producer + consumers; metrics/structured logs | Secrets không nằm trong Git |
CloudMonitor/ARMS/SLS | Publish/consume/lag/DLQ/traces | Không log PII/credentials |
Cost budget | Budget alerts + cleanup checklist | Xóa resource test đúng scope |

Không đặt timeout cố tình gây lỗi hoặc purge queue của instance shared. **Tất cả steps chỉnh thông số/ACL chỉ áp trong lab mà người học sở hữu.**

### 27.3. Dataset test

```json
[
  {
    "event_id": "lab-order-1001-v1",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1001",
    "aggregate_version": 1,
    "data": {"status": "CREATED"}
  },
  {
    "event_id": "lab-order-1001-v2",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1001",
    "aggregate_version": 2,
    "data": {"status": "PAID"}
  },
  {
    "event_id": "lab-order-1001-v3",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1001",
    "aggregate_version": 3,
    "data": {"status": "SHIPPED"}
  },
  {
    "event_id": "lab-order-1002-v1",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1002",
    "aggregate_version": 1,
    "data": {"status": "CREATED"}
  }
]
```

Khi thêm email/notify job, dùng `event_id=lab-mail-...` với payload synthetic, không gửi tới địa chỉ email thật hoặc hệ thống thanh toán thật.

### 27.4. Track A — RabbitMQ work queue và dead-letter

1. Tạo ApsaraMQ for RabbitMQ **instance test**, vhost `commerce-lab`.
2. Tạo topic exchange `commerce.events`, queue `mail.jobs`, binding key `mail.send`.
3. Tạo DLX `commerce.dlx`, queue `mail.jobs.dlq` và binding đúng routing key.
4. Cấu hình **dead-letter policy** và retry limit/consumer timeout theo khả năng instance.
5. Publish một `SendMail` test; xác minh một worker ACK đúng.
6. Tạo 2 workers cùng queue; gửi 10 jobs và kiểm **không có mail job bị xử lý song song trùng** trong happy path.
7. Tạo một message payload `schema_version=999` để consumer classify permanent failure; xác minh DLQ nhận event sau chính sách retry.
8. Đo `Ready`, `Unacked`, publish/deliver/ACK/NACK và DLQ metrics.
9. Test routing key không có binding: kiểm mandatory return/publisher callbacks để phát hiện unroutable message.
10. Reprocess DLQ sau khi sửa payload/parser bằng **consumer riêng**, giữ event ID và audit.

**Kỳ vọng:** business work xử lý hiệu quả, retry có giới hạn và DLX thực sự giữ evidence. Nếu DLX chưa có, không chạy thử poison message có giá trị quan trọng.

### 27.5. Track B — RocketMQ FIFO/Delay và DLQ

1. Tạo **RocketMQ 5.x instance test**.
2. Tạo topic Normal, FIFO, Delay đúng message types, không trộn types.
3. Tạo consumer groups riêng; bật **dead-letter retention** và DLQ topic test.
4. Publish `lab-order-1001-v1/v2/v3` với **message group=1001** vào FIFO; các order khác dùng group riêng.
5. Consumer xử lý và ghi log version; kiểm version tăng 1 → 2 → 3.
6. Publish delayed expiry cho `order_id=1002`, đặt delay ngắn theo limitation lab; consumer đọc RDS test để xác minh order còn CREATED trước khi đánh dấu expired.
7. Tạo message sai schema; consumer trả failure, theo dõi retries rồi DLQ.
8. Thử gửi **Delay message tới Normal topic** trên sandbox, ghi lại lỗi type mismatch; không khẳng định broker sẽ tự convert.
9. Đo send/consume TPS, queueing lag, DLQ metric và throttling.
10. So sánh code/protocol 5.x với tutorial 4.x và nêu khác biệt.

**Kỳ vọng:** FIFO đúng **theo message group**, delay chỉ làm message eligible sau thời gian, DLQ được lưu theo policy. Không đo exact scheduling bằng giả định “mili-giây tuyệt đối”.

### 27.6. Track C — Kafka partitions, offsets và replay

1. Tạo **ApsaraMQ for Kafka instance test** đúng edition/region và topic `orders.events` có 4 partitions.
2. Producer dùng key `aggregate_id/orderId` và gửi 4 records test.
3. Tạo group `analytics-lab`, đọc/commit offsets đúng.
4. Tạo group `fraud-lab` độc lập, đọc cùng records mà không làm group analytics mất data.
5. Tạo group `replay-lab` **sau khi records đã publish**; đặt `auto.offset.reset=earliest` nếu group chưa có offset; kiểm records còn retention.
6. Consumer dừng sau khi xử lý RDS side effect nhưng **trước offset commit**; khởi động lại để chứng minh có thể nhận trùng, inbox unique constraint chặn duplicate business effects.
7. Đọc metrics `message_accumulation`, partition offsets và p95 xử lý.
8. Thử consumer scale từ 2 lên 6 Pods cho 4 partitions, giải thích vì sao 2 Pods có thể idle.
9. Mô phỏng poison record; dùng retry/error handler hoặc DLT topic riêng, không kỳ vọng broker auto-DLQ.
10. Lập kế hoạch tăng partition count hoặc giữ 4 partitions nếu cần ordering, không thay partition count tùy tiện trong bài kiểm strict order.

**Kỳ vọng:** ba groups có tiến độ riêng, replay được trong retention và business consumer idempotent sau crash/restart.

### 27.7. Mẫu test matrix ba broker

| Test | RocketMQ | Kafka | RabbitMQ |
|---|---|---|---|
Happy path publish/receive | Normal/FIFO send success | Topic read by group | Exchange → queue → ACK |
Multiple subscribers | Multiple groups | Independent groups | Multiple bound queues |
Ordered business key | FIFO/message group | Key/partition + storage mode | Single-active/queue design |
Delayed business action | Delay topic | External scheduler/stream timer | Delayed exchange/TTL route |
Transient failure | Group retry | App retry/error handler | NACK/retry/DLX |
Permanent schema failure | DLQ retention **enabled** | DLT custom | DLX configured |
Duplicate after crash | Idempotency via event ID | Offset commit + inbox | ACK + inbox |
Historical replay | Within product retention/reset support | Offset reset within retention | Requires archive/re-publish |
Consumer lag | Queueing/lag latency | Offset accumulation | Ready+Unacked counts |
Security negative case | Unauthorized topic/group denied | SASL/ACL/transport denied | Vhost/queue/exchange permission denied |
Cost/capacity | Send+receive TPS and size multiplier | Traffic+disk+partitions | Requests/TPS/channels/queues |

### 27.8. Negative permission tests

Thực hiện trong **sandbox** với principals tách biệt:

- RocketMQ producer role chỉ được gửi Normal topic; thử gửi vào FIFO topic không được phép → bị từ chối.
- Kafka consumer ACL chỉ đọc `orders.events`; thử topic ngoài whitelist → fail theo security protocol.
- RabbitMQ AMQP user chỉ được publish `commerce.events` trong `commerce-lab`; thử queue/vhost không được cấp → AccessDenied.
- Không “sửa” bài kiểm bằng cách cấp `*:*` hoặc vô hiệu hóa TLS.

### 27.9. Bảng số liệu nộp bài

| Hạng mục | Bằng chứng |
|---|---|
Use-case lựa chọn | ADR có tiêu chí must-have/optional |
Product/edition/region | Instance type và quota đã kiểm |
Topic/queue schema | Naming, message type, partitions, bindings |
Reliability | Producer ACK, outbox events, inbox dedup |
Ordering | Per-order version trace |
Retry/DLQ | Poison test và alert |
Replay | Consumer group/offset/retention (Kafka) |
Security | Positive/negative permission tests, TLS |
Throughput | Producer TPS/bytes/s, consumer TPS |
Lag | RocketMQ/RabbitMQ/Kafka metric đúng |
Costs | Budget TPS/partition/storage/traffic |
Rollback/cleanup | Lab resources released, secrets revoked |

### 27.10. Tiêu chí chấm lab

Lab đạt khi học viên giải thích được **vì sao một consumer/ACK group không tương đương queue**, làm rõ **trường hợp message nhận trùng và biện pháp idempotency**, chứng minh **DLQ hoạt động trước khi cần production**, đo **backlog vs throughput** và đưa ra lựa chọn broker với **bằng chứng metric + trade-off**, không chỉ có screenshot tạo topic thành công.

## 28. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
“Kafka, RocketMQ và RabbitMQ cùng là queue nên đổi tên client là xong.” | Có mô hình topic/offset/exchange/ACK và retry khác nhau; migration cần semantics mapping. |
“Một consumer instance nhận message nghĩa mọi subscriber đã nhận.” | Groups/queues khác nhau có tiến độ riêng; một instance không đại diện toàn fan-out. |
“Thêm nhiều consumers vào một RabbitMQ queue giúp mỗi consumer có một bản.” | Consumers **cạnh tranh** lấy tasks cùng queue; broadcast cần **nhiều queues**. |
“Kafka message bị xóa khi một group commit offset.” | Log retention/cleanup độc lập với group offset. |
“Kafka retention 7 ngày là mặc định mọi edition.” | Serverless và reserved/older editions có mặc định/dải cấu hình khác nhau. |
“Kafka giữ lịch sử vô hạn, bất kể disk đầy.” | Retention hữu hạn; disk pressure có thể khiến deletion sớm theo mode. |
“Consumer Kafka mới luôn nhận event đã publish trước đó.” | Phụ thuộc retention và `auto.offset.reset` khi chưa có group offset. |
“Reset Kafka offset tới latest chỉ xóa cảnh báo, không mất việc.” | Có thể **bỏ qua unprocessed records**. |
“Kafka offset là business event ID toàn topic.” | Offset có scope topic-partition, không định danh đơn hàng. |
“Kafka có DLQ tự động khi listener throw.” | DLT/retry phải được thiết kế ở consumer framework/topic. |
“Kafka luôn strict FIFO xuyên mọi failover trên Alibaba.” | Storage/message mode có thể khác strict ordering; kiểm Cloud vs Local Storage. |
“Cùng key luôn cùng partition mãi dù tăng partition count.” | Mapping có thể đổi khi partition count tăng. |
“Tăng consumers từ 8 lên 40 giúp topic 8 partitions chạy nhanh gấp 5.” | Trong group, số partitions giới hạn assignment concurrency. |
“RocketMQ 5.x topic Normal gửi được Transaction/Delay/FIFO messages.” | Broker 5.x kiểm **type match** và có thể reject. |
“RocketMQ 5.x tạo topics tự động như một số open-source setups.” | Managed 5.x không hỗ trợ auto topic creation. |
“RocketMQ có trạng thái DLQ nghĩa message chắc được lưu.” | 5.x dead-letter retention **mặc định không bật**; phải cấu hình. |
“RocketMQ broker message ID đủ làm dedup key xuyên DLQ.” | Chuyển sang DLQ tạo message ID mới; giữ business event_id. |
“RocketMQ FIFO tự sửa events publish sai thứ tự business.” | Chỉ giữ thứ tự send trong message group; application state version vẫn cần. |
“RocketMQ transactional message là XA toàn cục giữa DB, broker, email.” | Giải quyết message visibility theo local transaction/checker; external side effects không tự atomic. |
“RabbitMQ queue durable là mọi messages có exactly-once.” | Durable/persistence/ACK/consumer idempotency là các lớp khác nhau. |
“RabbitMQ publish vào exchange thành công chứng minh một queue đã nhận.” | Exchange có thể không có binding; publisher returns/mandatory giúp phát hiện. |
“RabbitMQ ACK có nghĩa message sẽ còn trong queue để replay lịch sử.” | ACK thường xóa message khỏi queue; cần audit archive riêng. |
“RabbitMQ `NACK requeue=true` mãi là retry tốt nhất.” | Có thể gây retry storm, starving messages, CPU/quota pressure. |
“RabbitMQ TTL là lịch hẹn chạy business task.” | TTL là expiration trong queue, có thể DLX/discard, khác scheduled delivery. |
“RabbitMQ managed giống mọi plugin/quorum queue self-hosted.” | Alibaba managed có distributed HA và compatibility/limits riêng. |
“Message được ACK/offset commit thì side effect chắc chắn exactly-once.” | Crash/retry có thể xử lý trùng; cần inbox/idempotency. |
“Producer timeout nghĩa broker không nhận message.” | Broker có thể đã persist nhưng ACK mất; retry có thể tạo duplicate. |
“Chỉ cần Kafka idempotent producer là không bao giờ gửi email trùng.” | Kafka transaction scope không bao trùm email provider/RDS mặc định. |
“Outbox đảm bảo consumer chỉ nhận một lần.” | Relay retry có thể publish trùng; consumer phải idempotent. |
“Đặt mọi order vào một FIFO group thì an toàn và vẫn scale tuyến tính.” | Single group có thể tạo bottleneck nghiêm trọng. |
“Một queue luôn xử lý theo thứ tự hoàn tất.” | Multiple consumers, prefetch và redelivery có thể đảo completion order. |
“Bật DLQ là hết trách nhiệm xử lý sự cố.” | Cần retention, alert, owner, triage, replay và audit. |
“Message size càng lớn càng hiệu quả vì ít requests.” | Vượt limits, latency/memory/retry cost tăng; có thể dùng OSS pointer. |
“VPC endpoint mặc định mã hóa mọi bytes trên wire.” | Cần kiểm TLS/SASL/SSL theo edition/endpoint. |
“Cloud RAM user có quyền List Topics tức app tự có quyền consume.” | Control-plane RAM và data-plane ACL/protocol là hai lớp khác nhau. |
“Dùng 3 brokers sẽ luôn tối ưu cho từng microservice.” | Tăng TCO, skill burden, access policies, monitoring và DR complexity. |
“Broker Managed có HA nghĩa toàn bộ business workflow SLA 100%.” | Producer, consumer, RDS và external APIs vẫn có failure paths. |
“Backlog count về 0 nghĩa KPI đã cập nhật.” | Có thể offset ACK sớm, DLQ discard hoặc consumer side effect fail. |
“Kafka CloudMonitor lag count luôn phản ánh chính xác messages đã xử lý.” | Metrics dựa committed offsets, có độ trễ và cần đối chiếu app metrics. |
“Bỏ consumers sẽ dừng bill Kafka pay-as-you-go.” | Reserved resources vẫn tính phí khi instance còn tồn tại. |
“Tăng RocketMQ elastic TPS không thể tạo phí đột biến.” | Có thể bị tính theo peak excess TPS theo giờ. |
“Quy trình schema chỉ cần producer deploy trước consumer.” | Old consumers có thể không parse new payload; dùng consumer-first/compatibility tests. |
“Replay DLQ hoặc Kafka offsets không thể làm tác động tới tài chính.” | Replay có thể tái kích hoạt side effects nếu thiếu idempotency. |

## 29. Câu hỏi ôn tập

1. Phân biệt command, business event và durable event log trong một nền tảng thương mại điện tử.
2. ApsaraMQ for RocketMQ, Kafka và RabbitMQ khác nhau ở resource model/consumer semantics như thế nào?
3. Tại sao worker email thường phù hợp RabbitMQ hoặc RocketMQ hơn Kafka khi không cần replay lịch sử dài?
4. Trường hợp nào Kafka là ứng viên tốt cho dữ liệu clickstream/CDC và Flink?
5. Vì sao RocketMQ 5.x yêu cầu loại message phù hợp loại topic và điều gì xảy ra nếu gửi sai?
6. Liệt kê bốn loại message trong RocketMQ 5.x và ví dụ nghiệp vụ từng loại.
7. RocketMQ FIFO ordering được định nghĩa theo message group như thế nào?
8. Tại sao dùng cùng một group `all-orders` có thể gây bottleneck?
9. Kafka key được dùng để chọn partition và bảo đảm thứ tự ở phạm vi nào?
10. Vì sao tăng số partitions Kafka có thể làm thay đổi thứ tự theo key trong quá trình migration?
11. Alibaba Cloud Kafka Normal Message/Cloud Storage và Partitionally Ordered Message/Local Storage khác gì về guarantee khi failover?
12. RabbitMQ exchange direct, topic, fanout, headers phân phối messages thế nào?
13. Vì sao một exchange broadcast tới 3 queues khác với 3 consumers trên 1 queue?
14. Vhost của RabbitMQ giải quyết isolation gì và giới hạn gì?
15. Khi nào `publisher confirm` chưa chứng minh một queue đã nhận message?
16. Vì sao producer timeout có thể dẫn tới duplicate khi retry?
17. Phân biệt at-most-once, at-least-once, exactly-once trong broker và effectively-once business processing.
18. Nếu consumer RDS commit rồi crash trước ACK, làm sao đảm bảo không tạo side effect trùng?
19. Vì sao nên dùng business `event_id` thay broker message ID cho dedup?
20. Mô tả transactional outbox từ RDS order tới một broker đã chọn.
21. RocketMQ transactional message khác RDS transactional outbox ở đâu?
22. Kafka producer transaction có bao trùm một external payment API không? Vì sao?
23. RabbitMQ durable queue, persistent delivery và ACK giải quyết ba vấn đề gì?
24. So sánh RocketMQ 5.x DLQ retention với Kafka DLT và RabbitMQ DLX.
25. Hệ quả nếu RocketMQ 5.x group chưa bật dead-letter retention khi message hết retry?
26. Khi RabbitMQ NACK/requeue liên tục poison message, những metric nào sẽ tăng?
27. Vì sao Kafka không tự có DLQ mặc định cho exception của consumer?
28. Kafka message retention khác consumer offset retention như thế nào?
29. Vì sao một consumer group Kafka mới dùng `auto.offset.reset=latest` có thể không nhận event cũ?
30. Nếu Kafka disk pressure vượt ngưỡng sản phẩm, retention được cam kết ra sao?
31. Tại sao reset Kafka group offset tới latest cần nghiệp vụ phê duyệt?
32. So sánh delayed message RocketMQ, delayed exchange RabbitMQ và timer engine tự dựng trên Kafka.
33. TTL RabbitMQ có đồng nghĩa callback đúng giờ hay không?
34. Vì sao order-expiry consumer phải đọc lại RDS status trước khi hủy?
35. Với 5.000 events/s × 2 KiB × 3 groups, tính raw ingress/egress theo mô hình đơn giản.
36. Nếu Kafka topic 8 partitions và group có 12 consumers, bao nhiêu có thể không được gán partition?
37. Ước lượng backlog drain time khi inflow 8.000 msg/s, consumer 10.000 msg/s, backlog 7,2 triệu.
38. RocketMQ TPS sizing cần tính publish và consume groups khác Kafka như thế nào?
39. Điều gì làm RabbitMQ `Ready` và `Unacked` tăng khác nhau?
40. Làm sao chọn prefetch cho email worker xử lý request HTTP 200 ms?
41. Những tiêu chí nào giúp quyết định Kafka retention 3 ngày hay 30 ngày?
42. Khi cần audit 1 năm, vì sao có thể dùng OSS archive thay vì Kafka hot log?
43. RocketMQ 5.x 4 MB và 64 KB defaults áp cho các loại message nào?
44. Khi nào nên truyền OSS object URI thay vì binary payload qua broker?
45. Cần kiểm gì về ACL/TLS khi chuyển Spring Kafka từ VPC endpoint sang public?
46. Cloud RAM permissions khác AMQP credentials/Kafka SASL/RocketMQ client auth thế nào?
47. Vì sao metrics Kafka consumer lag có thể không chính xác khi offset commit không đúng?
48. RocketMQ queueing latency khác end-to-end business latency thế nào?
49. Khi RabbitMQ queue không giảm, tìm nguyên nhân từ routing, Prefetch, consumer hay downstream DB theo thứ tự nào?
50. Vì sao cần DLQ alerts và runbook **trước** khi xảy ra incident?
51. Mô tả một quy trình xử lý schema-version mismatch trong message có retention dài.
52. Khi một Pod ACK worker bị kill giữa chừng, cách thử idempotency an toàn trong lab là gì?
53. Cross-region broker failover có thể tạo duplicates, data loss hoặc offset reset như thế nào?
54. Trong cost model, tại sao một business event có thể tạo nhiều lần gửi/nhận tính phí?
55. Khi nào Serverless có thể tiết kiệm hơn subscription và khi nào cần reserved capacity?
56. Hãy viết ADR chọn broker cho order workflow cần FIFO, 30 phút delay và báo cáo replay 7 ngày.
57. Nếu team đang dùng RocketMQ cho business events nhưng cần Kafka replay analytics, cần cân nhắc bridge/outbox như thế nào?
58. Hãy đề xuất các positive/negative permission tests cho một topic order chứa PII.
59. Điều gì có thể xảy ra khi dùng Kafka consumer manual offset commit nhưng ACK trước RDS transaction?
60. Đưa ra một kế hoạch go/no-go triển khai message pipeline dựa trên SLO, retry/DLQ, idempotency, capacity, budget và DR.

## 30. Tài liệu tham khảo chính thức

Các nguồn dưới đây được tham khảo từ **Alibaba Cloud Documentation Center** và tài liệu SDK/Apache/Spring chính thức, ưu tiên trang cập nhật năm **2026**. Các đường dẫn có thể đổi theo edition; luôn xem đúng **RocketMQ 5.x vs 4.x, Kafka Serverless vs reserved, RabbitMQ AMQP 0-9-1 managed**, và region trước khi dùng.

### ApsaraMQ for RocketMQ (5.x)

- [RocketMQ 5.x — Concepts of topics and message types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic)
- [RocketMQ 5.x — Message types and limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages)
- [RocketMQ 5.x — Create/manage topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-topics)
- [RocketMQ 5.x — Dead-letter messages and retention policies](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages)
- [RocketMQ 5.x — Dashboard metrics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards)
- [RocketMQ 5.x — SLA and reliability best practices](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla)
- [RocketMQ 4.x — Consumption retry reference (compare versions)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/message-retry)
- [RocketMQ 5.x — Instance specifications](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/instance-specifications)
- [RocketMQ 5.x — Serverless instance overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/rocketmq-5-x-serverless-instance-overview)
- [RocketMQ 5.x — Billing overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/overview-2)
- [RocketMQ 5.x — Elastic TPS fees](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/elastic-tps-fee)
- [Apache RocketMQ — Official documentation](https://rocketmq.apache.org/docs/)

### ApsaraMQ for Kafka

- [Kafka — Product benefits, compatibility and use cases](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/benefits)
- [Kafka — Glossary and message ordering semantics](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms)
- [Kafka — Create topics and consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/getting-started/step-3-create-resources)
- [Kafka — Serverless instance configuration and retention](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/instance-specification-configuration-and-management)
- [Kafka — Modify message configurations (reserved editions)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/modify-message-configurations)
- [Kafka — Producer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-producers)
- [Kafka — Consumer lag and message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking)
- [Kafka — CloudMonitor metrics/alerting](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting)
- [Kafka — Why partitions cannot be reduced](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-cannot-i-reduce-partitions-for-a-topic)
- [Kafka — Authentication, offsets and client FAQs](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/other-questions)
- [Kafka — Pay-as-you-go billing](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/pay-as-you-go-billing-rules)
- [Kafka — Billing FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/billing-faq)
- [Apache Kafka — Official documentation](https://kafka.apache.org/documentation/)

### ApsaraMQ for RabbitMQ

- [RabbitMQ — What is ApsaraMQ for RabbitMQ?](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/what-is-apsaramq-for-rabbitmq)
- [RabbitMQ — Core concepts and terms](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/terms)
- [RabbitMQ — Create instance, vhost, exchanges, queues and bindings](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/getting-started/create-resources)
- [RabbitMQ — Exchange types and routing](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/exchange-definition)
- [RabbitMQ — Dead-letter exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange)
- [RabbitMQ — Manage queues and retry/dead-letter policy](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/user-guide/manage-queues)
- [RabbitMQ — Comparison with open-source RabbitMQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/comparison-between-apsaramq-for-rabbitmq-and-open-source-rabbitmq)
- [RabbitMQ — Managed service benefits and delay semantics](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/benefits)
- [RabbitMQ — Supported SDKs and AMQP 0-9-1](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/supported-sdks)
- [RabbitMQ — FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq)
- [RabbitMQ — Billing overview](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/billing-overview)
- [RabbitMQ — Serverless billing methods](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/serverless-postpaid-instance-billing-description)
- [RabbitMQ — AMQP errors and permissions](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/error-codes-returned-when-amqp-methods-are-called)
- [RabbitMQ — Official documentation](https://www.rabbitmq.com/docs)

### Spring Boot và thiết kế sự kiện

- [Spring Kafka — Reference documentation](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference documentation](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — Messaging and AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Apache Flink — Official documentation](https://nightlies.apache.org/flink/flink-docs-stable/)

**Ngày đối chiếu:** tháng **11/2026**. Một số mốc tài liệu: RocketMQ 5.x DLQ và topic management trong **2026**, RocketMQ billing **28/08/2026**; Kafka Serverless retention **21/09/2026**, Kafka CloudMonitor **21/09/2026**, Kafka billing pay-as-you-go **09/07/2026**; RabbitMQ DLX **30/09/2026**, RabbitMQ core concepts **11/03/2026**, RabbitMQ billing **02/06/2026**. Những giới hạn được dẫn trong bài là **theo trang/edition tương ứng**, không thay bảng specification của từng instance trên Console.

**Kết luận:** **RocketMQ** thường thuận tiện cho **business workflow cần FIFO theo group, delay hoặc transaction message**; **Kafka** nổi bật khi cần **partitioned event log, nhiều consumer groups và replay trong retention**; **RabbitMQ** phù hợp **task queues và routing bằng exchanges/bindings/ACK/DLX**. Không sản phẩm nào tự bảo đảm hiệu ứng nghiệp vụ exactly-once. Thiết kế đáng tin cậy phải có **transactional outbox, business event ID, consumer idempotency, schema contracts, retry/DLQ có người sở hữu, capacity/lag monitoring, IAM/TLS và chi phí phù hợp**. Chọn broker dựa trên **ngữ nghĩa khó nhất của workload và bằng chứng kiểm thử failure paths**, thay vì chỉ nhìn chỉ số throughput quảng bá.
