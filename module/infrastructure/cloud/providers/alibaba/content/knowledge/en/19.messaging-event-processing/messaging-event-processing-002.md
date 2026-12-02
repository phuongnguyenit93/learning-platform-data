# Managed message queue và lựa chọn mô hình queue hoặc topic trên Alibaba Cloud

> **Chương:** Nhắn tin và xử lý sự kiện
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Tích hợp dịch vụ Alibaba Cloud vào ứng dụng từ tài khoản, RAM, VPC, ECS, OSS và database đến container/serverless/sự kiện, đồng thời thực hành thiết kế hạ tầng an toàn, mở rộng, quan sát và kiểm soát chi phí.

Một nền tảng học trực tuyến triển khai **Spring Boot trên ECS/ACK**, dùng **ApsaraDB RDS** để ghi đăng ký khóa học, **OSS** để lưu video và **Simple Message Queue/ApsaraMQ** để phát công việc hoặc sự kiện. Khi học viên thanh toán thành công, hệ thống cần:

- Gửi email/notification xác nhận **mà không kéo dài latency HTTP**.
- Cấp quyền truy cập khóa học và cập nhật tiến độ.
- Tạo báo cáo doanh thu và cập nhật chỉ mục tìm kiếm.
- Xử lý spike hàng chục nghìn sự kiện trong vài phút nhưng downstream có tốc độ khác nhau.
- Có thể retry an toàn và điều tra khi một worker hoặc downstream lỗi.

Một **queue** hữu ích khi mỗi tác vụ nên được **một worker trong nhóm** thực thi. Một **topic** hữu ích khi một sự kiện cần được **nhiều hệ thống độc lập nhận bản riêng**. Tuy nhiên từ “queue/topic” không hoàn toàn đồng nghĩa giữa SMQ (MNS), RocketMQ, Kafka, RabbitMQ và EventBridge. Phải hiểu **storage topology, consumer group, subscription, acknowledge, retry, retention, ordering, replay** của dịch vụ cụ thể.

**Thời điểm tham chiếu: 29/11/2026.** Alibaba Cloud dùng tên **Simple Message Queue (SMQ, formerly Message Service/MNS)** trong tài liệu và console mới. Họ **ApsaraMQ** có RocketMQ, Kafka, RabbitMQ; **EventBridge** là event routing bus/rules/targets, không chỉ là một queue. Những ví dụ trong bài dùng số liệu/SLO **giả định học tập**; trước khi tạo instance cần kiểm Region, edition, pricing, quota và chính sách của account thật.

## 1. Mục tiêu học tập

Sau bài này người học có thể:

1. Phân biệt **command/work item** với **domain event**, queue competing consumers với topic fan-out.
2. Phân biệt **SMQ Queue**, **SMQ Topic + subscription**, **RocketMQ Topic + MessageQueue + ConsumerGroup**, **Kafka Topic + Partition + Group**, **RabbitMQ Exchange + Queue** và **EventBridge event bus**.
3. Chọn dịch vụ managed theo **throughput, latency, ordering scope, fan-out, replay, retry/DLQ, protocol, vận hành và TCO**.
4. Giải thích **at-most-once**, **at-least-once**, "exactly-once" giới hạn phạm vi, idempotent consumer và các cửa sổ lỗi ack.
5. Hiểu **visibility timeout/receipt handle** ở SMQ, ack/nack/prefetch ở RabbitMQ, **offset** của Kafka, consumer group/retry của RocketMQ.
6. Xác định khi nào cần **FIFO/message group/partition key**, khi nào nhiều consumer groups phải nhận bản độc lập.
7. Dùng **transactional outbox** để phối hợp ghi RDS và phát message, tránh dual-write loss.
8. Thiết kế event envelope có `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `aggregateId` và `traceId`.
9. Tích hợp Spring Boot với worker có **idempotency, bounded retries, DLQ, poison-message handling**.
10. Thiết kế private connectivity, RAM/ACL/SASL/TLS, least privilege, tracing, lag/backlog alerts và chi phí.
11. Thực hành SMQ Queue, SMQ Topic → hai queues và một consumer workflow bằng lab giả/console.
12. Xây ma trận quyết định cho webhook fan-out, sự kiện transaction, clickstream và tác vụ nền.

## 2. Từ bất đồng bộ đến loose coupling

### 2.1. Đồng bộ trực tiếp

Ví dụ `POST /enrollments` thực hiện:

```text
Client -> Enrollment API -> RDS COMMIT
                         -> Email Service HTTP
                         -> Search Index HTTP
                         -> Analytics HTTP
                         -> Response
```

Nếu email timeout 5 giây, HTTP enrollment cũng kéo dài dù RDS đã commit. Nếu Search Index chết, service phải tự quyết định rollback transaction, trả lỗi hay bỏ qua. Mỗi downstream thêm vào tạo coupling deployment/availability và tăng latency chain.

### 2.2. Bất đồng bộ qua broker

```mermaid
flowchart LR
    User["Student"] --> API["Enrollment API\nSpring Boot / ACK"]
    API --> DB[("RDS transaction\nsource of truth")]
    API --> OUTBOX[("Outbox trong RDS\ncùng transaction")]
    OUTBOX --> PUB["Outbox relay\nidempotent publishing"]
    PUB --> BROKER["Managed message queue/topic"]
    BROKER --> MAIL["Notification workers"]
    BROKER --> ACCESS["Access-grant workers"]
    BROKER --> REPORT["Analytics workers"]
    MAIL --> OSS["Email / SMS provider"]
```

Với bất đồng bộ, request HTTP có thể kết thúc sau khi giao dịch RDS và outbox commit, còn các side effects được xử lý sau. **Điều này không tự bảo đảm gửi đúng một lần hay đúng thứ tự.** Queue có thể delivery lặp; publisher/consumer cần failure policy và backpressure.

### 2.3. Command khác event

| Loại | Cách đặt tên | Ý nghĩa | Số người xử lý mong muốn |
|---|---|---|---|
| **Command/task** | `GenerateCertificate`, `SendWelcomeEmail` | Yêu cầu thực hiện một hành động cụ thể | Một worker của nhóm phụ trách công việc |
| **Domain event** | `EnrollmentCompleted`, `PaymentCaptured` | Sự thật đã xảy ra, nhiều downstream có thể phản ứng | Mỗi hệ nghiệp vụ độc lập nhận bản cần thiết |
| **Integration event** | `lms.enrollment.completed.v1` | Domain event công bố qua contract giữa services | Các subscribers được cấp quyền |
| **Operational event** | `ObjectCreated`, `InstanceStateChanged` | Trạng thái hạ tầng/OSS/cloud service | EventBridge rules và target tương ứng |
| **Change data capture** | `row.updated`, `binlog change` | Thay đổi ở database/log | Pipeline sync/index/analytics; cần schema/ordering |

Một event `EnrollmentCompleted` không nên mang nghĩa “hãy chạy chính xác API SendEmail” nếu có nhiều phản ứng khác nhau. Một command `SendWelcomeEmail` không nên bị broadcast tới mọi service và khiến email được gửi nhiều lần.

## 3. Queue model: một tác vụ, các worker cạnh tranh

### 3.1. Mô hình competing consumers

```mermaid
flowchart LR
    P["Producer\nCertificate API"] --> Q[("Queue: generate-certificate")]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    Q --> W3["Worker C"]
    W1 --> O[("OSS certificate")]
    W2 --> O
    W3 --> O
```

Các worker cùng nhận công việc từ một queue. **Một lần delivery** được cấp cho một worker tại một thời điểm trong mô hình phù hợp; nếu worker lỗi hoặc không ack đúng hạn, message có thể **được giao lại** cho worker khác.

- **Ưu điểm:** buffer spike, chia tải, tăng worker count, tách tốc độ request khỏi tốc độ xử lý.
- **Rủi ro:** duplicate processing, poison message, tồn đọng/backlog, retention expiry, worker quá nhiều tạo tải DB/OSS.
- **Sai lầm phổ biến:** cho ba worker cùng queue rồi kỳ vọng **cả ba cùng nhận mỗi message**. Đó là **load balancing**, không phải fan-out tới ba chức năng.

### 3.2. Queue không mặc định FIFO toàn cục

Queue thường lưu trữ có thứ tự nội bộ, nhưng xử lý thực tế có thể song song, retry hoặc redelivery khiến **thứ tự side effects** khác thứ tự gửi. Chỉ yêu cầu FIFO khi nghiệp vụ cần, ví dụ update trạng thái cùng `enrollmentId` phải tuần tự. Mỗi dịch vụ có **scope** bảo đảm riêng.

### 3.3. Khi chọn queue

- Render thumbnail/video transcoding độc lập, gửi email, xuất report, generate PDF certificate.
- Webhook dispatch đến một target xác định với retry.
- Worker farm chạy task có deadline, retry và DLQ.
- Xử lý ingestion batch theo job ID, có queue depth/worker autoscaling.

Không đưa toàn bộ dữ liệu file video lên message; lưu ở OSS, message chỉ chứa **object key/metadata và version**, sau khi xác thực permission.

## 4. Topic model: một sự kiện, nhiều subscription độc lập

### 4.1. Fan-out

```mermaid
flowchart LR
    P["Enrollment service"] --> T[("Topic: enrollment.completed")]
    T --> S1["Subscription: notification"]
    T --> S2["Subscription: access"]
    T --> S3["Subscription: analytics"]
    S1 --> Q1[("Queue: notify")]
    S2 --> Q2[("Queue: grant-access")]
    S3 --> Q3[("Queue: analytics")]
    Q1 --> C1["Notification workers"]
    Q2 --> C2["Access workers"]
    Q3 --> C3["Analytics workers"]
```

Một message gửi tới topic có thể được chuyển thành **nhiều bản delivery**, mỗi subscription có độc lập backlog/retry. Nếu notification lỗi, access grant và analytics không nhất thiết bị chặn.

**Đừng hiểu “topic” luôn là một queue vật lý có nhiều subscriber cùng tranh message.** Trong SMQ Topic, push subscription có thể chuyển mỗi bản tới queue riêng; trong Kafka/RocketMQ, các consumer groups cùng subscribe cùng topic và mỗi group quản lý offset/tiến độ riêng.

### 4.2. Event fan-out khác broadcast đến mọi Pod

Trong RocketMQ/Kafka, **ba groups** `notification`, `grant-access`, `analytics` có thể mỗi group nhận đầy đủ stream theo subscription. Nhưng ba Pods **trong cùng một group** chia partitions/queues để tăng capacity: mỗi message **không** được cả ba Pods tự động xử lý.

Trong RabbitMQ, tạo **ba queues** có bindings tới cùng exchange; mỗi queue có thể có nhiều competing consumers. Nếu chỉ tạo một queue và ba consumer applications khác mục đích, một trong ba sẽ nhận một message, không phải cả ba.

### 4.3. Khả năng replay không đồng nhất

- **Kafka:** log giữ message trong retention; group có committed offsets; có thể reset/replay trong phạm vi retention và chính sách.
- **RocketMQ:** message queues và consumer progress/offset hỗ trợ truy lại lịch sử trong giới hạn retention/API/version; phải kiểm replay procedure.
- **SMQ queue:** nhận rồi delete qua receipt handle; không coi queue như event archive replay được vô hạn.
- **SMQ topic:** push tới subscription endpoints; bản gửi đi không phải event lake giữ mãi.
- **RabbitMQ queue:** ack xong broker có thể xóa message; không mặc định replay sau ack. Nếu cần replay/audit, lưu event log riêng hoặc thiết kế archive.
- **EventBridge:** event bus routing/rules không thay thế event store lịch sử, cần target MQ/OSS/log nếu muốn replay dài hạn.

## 5. Bản đồ dịch vụ nhắn tin Alibaba Cloud năm 2026

| Dịch vụ | Resource chính | Protocol/tooling | Mô hình điển hình |
|---|---|---|---|
| **Simple Message Queue (SMQ, formerly MNS)** | **Queue** hoặc **Topic + subscription** | SMQ REST API/SDK/console | Work queue nhẹ, fan-out tới queues/HTTP/SMS |
| **ApsaraMQ for RocketMQ** | **Topic** gồm MessageQueues; **ConsumerGroup** | RocketMQ 5.x gRPC/SDK, legacy 3.x/4.x theo hỗ trợ | Business events, FIFO per group, delay, transactional |
| **ApsaraMQ for Kafka** | **Topic → partitions**, consumer groups/offsets | Kafka clients, SASL/TLS theo instance | Event streaming, CDC, logs, replay/multi-consumer pipelines |
| **ApsaraMQ for RabbitMQ** | **Exchange → binding → queue** | AMQP 0-9-1, Spring AMQP | Work queue + flexible routing (direct/topic/fanout/headers) |
| **EventBridge** | Event bus, rule, event target, event stream | EventBridge APIs/cloud service integrations | SaaS/cloud events, filtering, routing tới services/MQ |
| **SLS/Kafka streams** | Logstore/topic/partitions tùy sản phẩm | Log/stream APIs | Telemetry/log analytics; không tự thay mọi queue business |

**Tên dễ gây nhầm:** SMQ **không phải** RabbitMQ, dù cả hai có queue; “Topic” của RabbitMQ là **topic exchange có wildcard bindings**, không phải topic log Kafka. EventBridge **event bus** chủ yếu định tuyến, không được mặc định có exactly-once/replay như Kafka.

### 5.1. Cách chọn theo nguồn và người nhận

- **Cần xử lý một tác vụ bởi một worker, không có streaming/replay phức tạp?** Bắt đầu đánh giá **SMQ Queue**.
- **Một event cần đến nhiều hệ thống qua queue/HTTP?** **SMQ Topic + mỗi hệ một subscription**; cân nhắc EventBridge khi nguồn/target là các Alibaba Cloud services.
- **Nhiều microservices, event business với FIFO theo aggregate/transaction/delay?** **RocketMQ**, chọn type topic đúng và group phù hợp.
- **Log/CDC/events streaming, nhiều consumer groups đọc lại lịch sử?** **ApsaraMQ for Kafka**.
- **Đã dùng Spring AMQP/RabbitMQ và cần routing-key pattern + bindings?** **ApsaraMQ for RabbitMQ**.
- **OSS/RDS/Function Compute/SaaS events cần rule transform/route?** **EventBridge** tới MQ/Function Compute/HTTP target.
- **Không cần async?** HTTP sync đơn giản vẫn có thể đủ; tránh thêm broker, DLQ và vận hành khi không có lợi ích rõ.

## 6. Simple Message Queue (SMQ): Queue model

SMQ (tên cũ MNS) có **Queue Model** để xử lý work items. Producer gửi message, consumer `ReceiveMessage` hoặc batch nhận, thực thi, rồi `DeleteMessage` **chỉ sau khi xử lý thành công**.

### 6.1. Visibility timeout và receipt handle

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as SMQ Queue
    participant W as Worker
    participant D as RDS / OSS
    P->>Q: SendMessage(taskId)
    W->>Q: ReceiveMessage(long polling)
    Q-->>W: body + ReceiptHandle
    Note over Q: Message invisible trong VisibilityTimeout
    W->>D: Thực thi idempotent task
    D-->>W: COMMIT/Success
    W->>Q: DeleteMessage(ReceiptHandle)
    Note over Q: Không delete trước khi business effect thành công
```

- **Visibility timeout:** sau khi Receive, message chuyển inactive/ẩn khỏi consumer khác. Nếu chưa xóa khi timeout hết, message trở lại active và có thể **redeliver**.
- **ReceiptHandle:** token gắn với một lần nhận message; dùng cho `DeleteMessage`/`ChangeMessageVisibility`, **không phải MessageId**.
- **ChangeMessageVisibility:** nếu task lâu hơn deadline, mở rộng theo quy tắc SMQ API, nhận **receipt handle mới**. Không reuse handle cũ sau khi đổi.
- **Long polling:** consumer đợi message trong khoảng cấu hình, tránh vòng request trả rỗng liên tục.
- **At-least-once:** consumer phải idempotent; visibility là biện pháp điều phối, không biến message thành exactly-once.

Theo limits Alibaba Cloud cập nhật **05/2026**, SMQ Queue có message size tối đa **64 KiB**, batch tối đa **16**, long polling tối đa **30 s**, retention configurable tối đa **7 ngày**. Đây là **giới hạn có thời điểm**, phải kiểm quota/console hiện hành theo Region và SKU. Nếu message lớn, lưu payload ở OSS với checksum/expiry/access policy, queue chỉ giữ pointer.

### 6.2. Dead-letter policy của queue

Có thể cấu hình **DLQ** và **maximum receive count** cho SMQ queue. Message bị nhận/xử lý lỗi quá giới hạn sẽ chuyển tới DLQ theo policy, phục vụ triage/replay. **Không đặt chính queue nguồn làm DLQ của nó**, và theo tài liệu tổng retention **không được reset** khi chuyển qua DLQ. Trước khi xử lý lại, kiểm dữ liệu nguồn và khắc phục lỗi, không đẩy message poison thành loop vô hạn.

### 6.3. Khi nào SMQ Queue hợp lý?

- Email sender, xuất certificate, resize ảnh từ OSS.
- Không cần Kafka log replay dài hạn, không cần custom AMQP exchange.
- Muốn managed service đơn giản và tích hợp nhanh vào ECS/ACK/Function Compute.
- Có thể xử lý duplicate bằng idempotency và theo dõi queue depth/oldest message age.

**Không phù hợp nhất** nếu cần replay stream hàng tuần, số partition high-throughput có ordering rõ theo aggregate hoặc một tập consumer groups tự quản lý offsets. Khi đó cân nhắc Kafka/RocketMQ.

## 7. Simple Message Queue (SMQ): Topic và subscription

SMQ Topic là **publish/subscribe fan-out**. Producer publish một event, topic push bản sao tới mỗi **active subscription** phù hợp tag/filter.

### 7.1. Queue subscription và HTTP subscription

Ví dụ:

- `lms-enrollment-events` topic.
- Subscription A: `q-lms-email` — worker gửi email.
- Subscription B: `q-lms-search` — worker cập nhật index.
- Subscription C: HTTP endpoint nhận event của hệ thống quản trị, được bảo vệ bằng xác thực/mạng.

Trong SMQ docs, topic có thể đẩy tới **Queue, HTTP, SMS, Direct Mail, Mobile Push** theo hỗ trợ; UI Create Subscription cập nhật **08/2026** có push types Queue và HTTP trong kịch bản console. Không giả định tất cả endpoint types xuất hiện trong mọi Region/giao diện hiện tại.

**Khuyến nghị thực tế:** với workload cần buffer/retry/scale độc lập, dùng **topic → mỗi queue riêng** thay vì đẩy trực tiếp HTTP vào endpoint nhạy cảm với outage. Khi HTTP subscriber lỗi, cần hiểu push retry/backoff/DLQ riêng và quota; không coi HTTP subscriber có tính chất queue visibility giống SMQ Queue.

### 7.2. Retention và filter tags

Theo tài liệu SMQ **05/2026**:

- Topic message size tối đa 64 KiB, tối đa 100 subscriptions/topic.
- Topic retention tối đa **1 ngày** theo giới hạn tài liệu; queue có retention tối đa 7 ngày.
- Mỗi message topic có **một filtering tag** tối đa 16 ký tự trong model được công bố.
- Bản sao đã chuyển qua queue cần theo dõi **retention của queue**, không chỉ topic.

Với yêu cầu lưu audit/event history dài hơn, copy events đến OSS/Kafka/analytical store theo lifecycle, không để toàn bộ dữ liệu lịch sử phụ thuộc vào topic retention.

### 7.3. Lợi ích topic → queue

- Producer không biết có bao nhiêu hệ thống downstream.
- Mỗi downstream nhận bản riêng, tự xử lý bằng nhiều competing workers.
- Cô lập retry, backlog, DLQ và scaling.
- Có thể thêm subscriber mới theo quy trình schema contract/authorization; **không mặc định subscriber mới sẽ tự nhận toàn bộ event lịch sử trước khi subscribe**.

## 8. ApsaraMQ for RocketMQ: Topic, MessageQueue, ConsumerGroup

### 8.1. Topic chứa các MessageQueue

RocketMQ 5.x định nghĩa **Topic** là resource logic chứa một hoặc nhiều **MessageQueue**, phần tử lưu message theo append-only log/offset. Topic phân loại một business event family; MessageQueues mang dữ liệu và song song throughput.

```mermaid
flowchart LR
    P["Producer\nEnrollment service"] --> T[("RocketMQ Topic\nlms.enrollment")]
    T --> Q1["MessageQueue 0"]
    T --> Q2["MessageQueue 1"]
    T --> Q3["MessageQueue 2"]
    Q1 --> G1["Group: notification"]
    Q2 --> G1
    Q3 --> G1
    Q1 --> G2["Group: analytics"]
    Q2 --> G2
    Q3 --> G2
    G1 --> W["2–N notification workers"]
    G2 --> A["Analytics consumers"]
```

- **Trong một consumer group**: consumers cùng mục đích chia khối lượng; group quản lý subscription/delivery order/retry.
- **Giữa các groups khác nhau**: notification và analytics mỗi group nhận event theo subscription riêng.
- **Topic không đồng nghĩa một consumer xử lý toàn bộ messages theo thứ tự gửi**; parallel queues/consumers tạo concurrency.
- Trên RocketMQ 5.x, group có **ordered** hoặc **concurrent delivery** được cấu hình tại group resource, theo docs 03/2026.

### 8.2. RocketMQ 5.x Topic có đúng một message type

Theo tài liệu chính thức cập nhật **09/2026**, một Topic 5.x chỉ có **một** loại message:

| Type | Ý nghĩa | Ví dụ |
|---|---|---|
| `NORMAL` | Message thông thường, không yêu cầu ordering đặc biệt | EnrollmentCompleted event |
| `FIFO` | Ordered messages theo `MessageGroup` | CourseProgressUpdated theo enrollmentId |
| `DELAY` | Scheduled/delayed messages theo delivery timestamp | Nhắc thanh toán sau 30 phút |
| `TRANSACTION` | Transactional half message + commit/rollback/check | Phối hợp local DB transaction và broker |
| `LITE` | Lightweight topic model trong Region/Edition hỗ trợ | Lightweight topic use case |

**Không gửi FIFO message vào NORMAL topic hoặc trộn transaction/delay/FIFO vào một topic.** RocketMQ 5.x kiểm message type và có thể reject `MessageTypeMismatch`. RocketMQ 3.x/4.x có khác biệt compatibility; luôn xem broker version/SDK 5.x gRPC hoặc legacy client và product capabilities.

### 8.3. Ordered messages theo MessageGroup

Với FIFO, chọn `MessageGroup=enrollmentId` để đảm bảo xử lý có thứ tự **trong cùng group**. Muốn end-to-end production order phải gửi liên quan qua **một producer và tuần tự**, tránh nhiều producers phát đồng thời cùng key rồi giả định broker suy ra thứ tự nghiệp vụ.

**Không có total order giữa các MessageGroups.** Cố dùng một MessageGroup toàn hệ thống làm các events bị tuần tự hóa, giảm throughput và tăng head-of-line blocking; chọn granularity theo **business aggregate**.

### 8.4. Transactional message và giới hạn

RocketMQ hỗ trợ **half-message** tạm ẩn, producer chạy local transaction rồi commit/rollback; khi trạng thái không rõ, broker gọi transaction checker. Đây là một cách liên kết việc phát message với DB transaction khi triển khai đúng SDK/version. Nhưng:

- Transaction checker phải tra **trạng thái business thật trong database**, không dựa memory của một process.
- Consumer vẫn có thể retry/deliver lại; transactional producer **không miễn idempotent consumer**.
- Transactional type cần topic/group phù hợp; không lẫn với NORMAL.
- Nếu app không muốn phụ thuộc protocol transactional, **transactional outbox** là phương án phổ biến và độc lập broker.
- Không coi transaction message là distributed SQL transaction cho nhiều databases hoặc thay thế Saga business compensation.

### 8.5. Retry và DLQ

RocketMQ consumer retry theo group policy; sau khi vượt giới hạn có thể vào **DLQ/dead-letter topic** hoặc bị discard tùy cấu hình 5.x. Đừng mặc định mọi retry 5.x giống 4.x. Kiểm `max retries`, interval và dead-letter target của **consumer group**; bật báo động và runbook triage.

Tránh đẩy DLQ trực tiếp ngược vào topic gốc không kiểm soát: message poison có thể tạo retry avalanche và làm consumer lag không hồi phục. Với ordered messages, một message retry có thể chặn những messages sau trong cùng group, tạo head-of-line blocking.

Nguồn: [RocketMQ 5.x Topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic), [MessageQueues](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-queues), [ConsumerGroups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups), [Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).
## 9. ApsaraMQ for Kafka: topic, partition, offset, replay

### 9.1. Kafka topic là log phân vùng, không phải work queue xóa-on-ack

Producer gửi records vào **topic** gồm nhiều **partitions**. Mỗi partition lưu records theo **offset** tăng dần. **Consumer group** theo `group.id` là đơn vị phân chia công việc và checkpoint:

```mermaid
flowchart LR
    P["Producer\nKafka key=enrollmentId"] --> T[("Kafka Topic: enrollment-events")]
    T --> K0["Partition 0\noffsets 0..n"]
    T --> K1["Partition 1\noffsets 0..m"]
    T --> K2["Partition 2\noffsets 0..k"]
    K0 --> GA["Group A: analytics\nA1, A2, A3"]
    K1 --> GA
    K2 --> GA
    K0 --> GB["Group B: search-index\nB1, B2"]
    K1 --> GB
    K2 --> GB
```

- **Trong mỗi group:** một partition được gán cho **một consumer** tại cùng thời điểm, một consumer có thể nhận nhiều partitions.
- Nếu group có **5 consumers nhưng chỉ 3 partitions**, ít nhất 2 consumers không có assignment để xử lý partitions đó.
- **Giữa các groups:** analytics và search-index có offset/tiến độ độc lập, đều có thể đọc stream.
- Kafka messages **không bị xóa chỉ vì một group commit offset**; retention policy của topic quyết định dữ liệu còn tồn tại để replay.
- Broker không tự bảo đảm user application side effects chỉ chạy một lần. Auto-commit/processing ordering có thể tạo duplicate hoặc mất xử lý.

### 9.2. Partition key và ordering

Cùng `enrollmentId` thường được hash về cùng partition để các events của enrollment đó theo thứ tự append trong partition. Nhưng:

1. Producer phải phát events theo **đúng thứ tự nghiệp vụ**; hai service producers phát đồng thời không tự hình thành total order.
2. Consumer không được xử lý bất đồng bộ rồi commit offset vượt qua message chưa hoàn tất trong cùng partition.
3. Thay **số partitions** có thể làm mapping của cùng key đổi; nếu cần strict ordering across reconfiguration, có migration/contract phù hợp.
4. Không có total order giữa partitions.

Kafka có lợi cho **CDC, analytics, activity logs, stream processors** với nhiều groups và khả năng replay khi retention đủ. Không mặc định đó là lựa chọn rẻ nhất cho 10 tasks/ngày.

### 9.3. Offset commit và redelivery

Giả sử group đọc offset 41:

```text
P0: offset 40 -> process OK -> commit next offset 41
P0: offset 41 -> side effect COMMIT vào RDS
Process crash trước khi commit next offset 42
Restart: consumer đọc lại offset 41
=> side effect có nguy cơ lặp nếu consumer không idempotent
```

Nếu commit offset **trước** khi lưu side effect, crash có thể làm business effect **bị bỏ qua**. Với Spring Kafka, auto/manual ack mode và retry/error-handler/DLT cần được thiết kế theo version, không coi cấu hình mặc định là đủ.

### 9.4. Chọn số partitions dựa trên workload

Cân nhắc peak throughput, key skew, consumer count, broker capacity, concurrency và chi phí metadata. Alibaba Cloud Kafka 2026 có gợi ý partition multiples theo serverless/non-serverless instance (3 hoặc 12 trong bối cảnh hướng dẫn tuning). **Đó là hướng dẫn tối ưu phân phối của SKU tương ứng, không phải luật Kafka phổ quát**; xem console recommendation trước khi tạo topic.

Nguồn: [Kafka consumer practices (03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers), [Partition sizing (10/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/how-to-set-the-number-of-topic-partitions-for-a), [Manage offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console).

## 10. ApsaraMQ for RabbitMQ: Exchange → binding → queue

RabbitMQ dùng **AMQP**. Producer **publish tới exchange**, exchange dùng routing key/binding để chọn queue nhận message; consumer đọc từ queue.

```mermaid
flowchart LR
    P["Producer: enrollment events"] --> E{"Exchange: lms.events\nType=topic"}
    E -->|"enrollment.completed"| Q1[("Queue: notification")]
    E -->|"enrollment.*"| Q2[("Queue: search-index")]
    E -->|"payment.*"| Q3[("Queue: billing-audit")]
    Q1 --> W1["Notification workers"]
    Q2 --> W2["Search workers"]
    Q3 --> W3["Billing workers"]
```

### 10.1. Exchange types

| Type | Routing | Dùng khi |
|---|---|---|
| **direct** | Routing key khớp chính xác binding key | `email.send` tới work queue chuyên biệt |
| **topic** | Wildcard patterns: `*` một token, `#` nhiều tokens | `enrollment.*`, `payment.#`, fan-out có lọc |
| **fanout** | Bỏ qua routing key, gửi mỗi queue bound | Broadcast cache invalidation/integration event |
| **headers** | Dựa vào headers/binding arguments | Routing theo metadata nhiều trường |
| **x-delayed-message** | Delay rồi route theo type được khai báo | Delay notification/retry, theo edition hỗ trợ |
| **x-consistent-hash** | Hash routing key/header và phân phối theo weight | Routing ổn định lên nhiều queues theo key |

**“Topic exchange” không phải Kafka topic**: message không nằm trên một topic log cho groups tự quản lý offsets. Exchange quyết định queues nhận bản; ack xong queue có thể xóa message.

### 10.2. Một queue nhiều consumers vẫn là competing consumers

- 3 consumer instances subscribe **cùng queue** → chia tải các messages.
- 3 **queues khác nhau** bound cùng exchange → có thể mỗi queue nhận bản riêng.
- Một consumer crash trước ack → message có thể được redeliver, nên side effects idempotent.
- Với `basicQos/prefetch`, giới hạn số message unacked in-flight trên consumer để tránh dồn hàng cục bộ.
- `basicAck` chỉ sau business transaction commit; `basicNack`/`basicReject` theo failure policy, không requeue poison vô hạn.
- Bật publisher confirms để producer biết broker đã chấp nhận publish theo semantics phù hợp; khi publish outcome unknown vẫn cần dedup/ retry.

### 10.3. Dead-letter exchange (DLX)

RabbitMQ dùng **DLX → DLQ**, không phải RocketMQ consumer-group DLQ. Message bị NACK/reject không requeue, TTL expire hoặc đạt delivery limits theo queue/policy có thể được chuyển sang DLX.

Theo tài liệu ApsaraMQ for RabbitMQ **09/2026**, DLX có thể là direct/fanout/topic/headers exchange; dead-letter routing key quyết định destination queue, và key có thể giữ nguyên nếu không override. Phải cấu hình **binding đúng**, nếu không message có thể không được lưu ở DLQ mong muốn.

### 10.4. TTL và delayed messages

RabbitMQ có nhiều cách delay như `x-delayed-message`, native delayed feature hoặc DLX+TTL. Với queue-level/message-level TTL, **head-of-line blocking** có thể làm message cần hết hạn sớm hơn bị chặn sau một message chưa hết hạn, tùy cấu hình. Không dựng timer production bằng queue TTL naïve mà bỏ qua vấn đề này.

Nguồn: [RabbitMQ Exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/exchange-definition), [Dead-letter exchanges (09/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange), [Delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/delayed-messages).

## 11. EventBridge: định tuyến sự kiện từ cloud/SaaS, không thay mọi broker

**EventBridge** là event-driven integration service với **event bus**, **rule/filter**, **transformation**, **target** và **event stream**. Nó nhận sự kiện từ Alibaba Cloud/ứng dụng/SaaS theo source support, khớp rules rồi dispatch tới Function Compute, MNS/SMQ, RocketMQ, RabbitMQ và các target khác.

```mermaid
flowchart LR
    SRC["OSS ObjectCreated\nhoặc business event"] --> BUS[("EventBridge Event Bus")]
    BUS --> R{"Rule: source/type/filter"}
    R --> FC["Function Compute\nGenerate thumbnail"]
    R --> SMQ[("SMQ Queue\nAsync downstream")]
    R --> MQ[("RocketMQ Topic\nBusiness event")]
```

**Ví dụ:** OSS tạo object video, EventBridge lọc event chỉ từ bucket/prefix hợp lệ rồi đẩy vào queue thumbnail-worker. Không cần producer tự gọi MQ API trong từng service hạ tầng nếu EventBridge có supported source/target.

### 11.1. Event bus vs MQ queue/topic

| Khía cạnh | EventBridge | Queue/stream broker |
|---|---|---|
| Mục tiêu | Quy tắc lọc, routing, transform và tích hợp nguồn/đích | Buffer, worker consumption, ordering/replay theo engine |
| Đơn vị cấu hình | Bus, rule, target, stream task | Queue, topic, partition, consumer group, subscription |
| Fan-out | Một rule tới nhiều targets, nhiều rules | Topic subscriptions hoặc multiple groups/queues |
| Backpressure | Target retry/fault-tolerance policy | Backlog, consumer lag, ack/visibility/retention |
| Replay | Không tự coi event bus là archive dài hạn | Kafka/RocketMQ theo retention; SMQ/RabbitMQ khác |
| Usage | Cloud events, SaaS integration, routing | Processing pipeline, queue workers, event log |

### 11.2. Retry và DLQ theo component

EventBridge **Event Streams** có retry, fault tolerance, DLQ theo task; tài liệu **03/2026** có backoff retry 3 lần hoặc exponential decay tới 176 lần/1 ngày, **DLQ có thể disabled theo mặc định**. **Không áp những mặc định này lên mọi EventBridge rule/target và mọi Region**; kiểm riêng policy được chọn.

Nếu fault tolerance allowed và DLQ không bật, một event không deliver sau retries có thể bị discard theo policy. Vì vậy hệ thống quan trọng nên đặt retry/DLQ target phù hợp, cảnh báo failures và lộ trình replay.

### 11.3. Quota

Quotas EventBridge về number buses/rules/targets/event size/throughput phụ thuộc Region và có thể được cập nhật. Tài liệu **03/2026** nêu 1 default bus/Region, 50 custom buses, 50 rules/bus, 5 targets/rule, event message tối đa 256 KiB. Đừng thiết kế 500 targets trong một rule rồi mới tìm limit khi deploy; dùng fan-out qua MQ khi cần.

Nguồn: [EventBridge targets](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview), [Retry and DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter), [Limits](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits).

## 12. Ma trận chọn queue hoặc topic theo mục tiêu

| Điều kiện | Queue/competing group | Topic/fan-out groups | Vì sao |
|---|---|---|---|
| Một PDF certificate chỉ cần generate một lần theo job | **Queue** | Không cần multi-subscriber | Chia việc cho worker pool, idempotent job ID |
| Sự kiện PaymentCaptured cho email, access và analytics | Một queue **mỗi mục tiêu** | **Topic** → 3 subscriptions/groups | Mỗi downstream phải có bản riêng |
| 10.000 course videos cần transcode | **SMQ Queue** hoặc RabbitMQ work queue | Chỉ nếu thêm nhiều loại processor | Buffer và autoscale workers |
| Kafka clickstream cho BI/anti-fraud/ML | Group riêng mỗi downstream | **Kafka Topic + partitions + groups** | Replay/stream processing độc lập |
| Event bắt buộc thứ tự theo enrollmentId | Ordered queue/partition/message group | Có thể topic với ordering scope | Key/consumer concurrency phải được quản lý |
| OSS event kích hoạt thumbnail job | Queue target sau EventBridge | EventBridge rule route/fan-out | Tận dụng native cloud event source |
| App chỉ cần gửi notification đơn giản | SMQ Queue | SMQ Topic nếu có nhiều destinations | Ưu tiên vận hành nhỏ |
| Spring AMQP migration và wildcard routing | RabbitMQ queues | RabbitMQ topic exchange + bindings | Giữ protocol và routing semantics |
| Transaction trong RDS phải đi kèm business event | Outbox relay hoặc RocketMQ transaction type | Topic nghiệp vụ sau commit | Tránh dual-write loss |
| Replay sự kiện 7 ngày tới group mới | Không giả định SMQ/RabbitMQ có sẵn | **Kafka/RocketMQ** trong retention hỗ trợ | Offset/replay lưu log thay vì delete-on-ack |
| Mỗi downstream retry độc lập | Queue riêng | Topic mỗi group/queue | Cô lập lỗi và DLQ |
| Cần ngay phản hồi chính xác của service khác | HTTP sync hoặc workflow orchestration | MQ chỉ nếu chấp nhận eventual result | Không “fire-and-forget” cho quyết định giao dịch |

**Một topic không giải quyết việc “một email nên gửi một lần” nếu event consumer bị redelivery.** Fan-out giải quyết **ai nhận bản sao**, còn idempotency giải quyết **side effect lặp**.

## 13. Bốn kiến trúc thực tế với Spring Boot + Alibaba Cloud

### 13.1. Command queue: certificate generation

`POST /certificates` ghi `job_id` vào RDS, đăng outbox event/command, queue để workers tạo PDF và upload OSS. **Idempotency key** = job_id; worker nếu đã có object version/checksum hợp lệ thì không tạo duplicate.

- API trả `202 Accepted` + `jobId` nếu hệ thống thực sự nhận job bền vững.
- Queue depth/oldest age điều khiển autoscaling nhưng không vượt quota RDS/OSS.
- Task lỗi do input invalid vào DLQ; task timeout transient có bounded retry.
- Object `oss://bucket/tenant/job-id.pdf` chỉ là dữ liệu output; **không ghi file nhị phân vào queue body**.

### 13.2. Domain event topic: enrollment completed

RDS COMMIT enrollment + outbox, relay publish `EnrollmentCompleted`:

- Consumer group/subscription **notification** → email queue.
- Group/subscription **access-grant** → transaction grant permission.
- Group/subscription **analytics** → append curated fact/stream.
- Failure của analytics không nên trì hoãn việc cấp quyền; mỗi group/queue có deadline và DLQ riêng.

### 13.3. Kafka clickstream + Hologres/AnalyticDB

Browser/web events → API Gateway/Kafka producer → Kafka topic partitions keyed by sessionId/user pseudonym → Flink stream processors → Hologres/AnalyticDB/DataWorks/OSS. Analytics consumer group offset independent với anomaly-detection group. Data retention và replay phải đủ thời gian để backfill khi Flink job lỗi.

### 13.4. EventBridge hạ tầng OSS

OSS event ObjectCreated → EventBridge rule lọc bucket/prefix → SMQ Queue → image/video metadata worker. Worker chỉ đọc **đúng object key/version**, xác thực source/bucket, xử lý duplicate object events và không tạo recursive event loop nếu ghi output vào cùng prefix đang trigger.

## 14. Delivery semantics: at-most-once, at-least-once, exactly-once

### 14.1. At-most-once

Một message được xử lý **0 hoặc 1 lần**; có thể mất nếu lỗi. Ví dụ Kafka commit offset trước business commit, process crash sau commit offset nhưng trước DB update. Trường hợp này không phù hợp payment/access grant quan trọng.

### 14.2. At-least-once

Broker có thể giao message **một hoặc nhiều lần**, cho tới khi ack/offset/visibility policy hoàn tất hoặc hết retention/retry limit. Mẫu phổ biến:

```text
Receive → Write business DB → COMMIT → ACK/delete/commit offset
                 |
                 +--- crash trước ACK
                         ↓
                    Redelivery event
                    => cần idempotent consumer
```

SMQ Queue công bố at-least-once trong phạm vi retention/attempts. RocketMQ/Kafka/RabbitMQ có delivery/retry behavior tùy loại consumer/ack mode. **Không hiểu at-least-once thành cam kết không mất dữ liệu ngay cả khi bỏ hết retries, DLQ hoặc retention đã hết.**

### 14.3. Exactly-once phải nêu **phạm vi**

Kafka transactional producer và stream processing có thể đạt exactly-once semantics trong **phạm vi Kafka transaction/offset/state** phù hợp. RocketMQ transactional message có cơ chế half-message phối hợp local transaction. **Không** tự động đảm bảo side effects ngoài broker (email gửi qua SMTP, payment API bên thứ ba, DB khác) chỉ chạy đúng một lần.

Một business operation "exactly once" thường cần:

- Idempotency key/unique constraint ở **destination database**.
- Record/dedupe status trong transaction cùng business write.
- Nhà cung cấp bên ngoài hỗ trợ idempotency key (nếu có).
- Retry và reconciliation khi ack/response outcome unknown.
- Tách workflow trạng thái và bù trừ (Saga) thay vì tin broker loại duplicate.

## 15. Ordering, throughput và parallelism

### 15.1. Business ordering theo aggregate

Giả sử một enrollment có events `CREATED → PAID → CANCELLED`. Nếu CANCELLED được xử lý trước PAID, downstream có thể cấp quyền sau khi hủy.

| Broker | Scope thứ tự thực tế | Thiết kế |
|---|---|---|
| SMQ Queue | Không mặc định global FIFO end-to-end dưới parallel/retry | State machine version check; tìm sản phẩm FIFO nếu bắt buộc |
| RocketMQ 5.x | FIFO theo **MessageGroup**, với topic FIFO + ordered consumer group | `MessageGroup=enrollmentId` và serial production |
| Kafka | Order theo **partition offsets**; cùng key route vào một partition | `key=enrollmentId`, xử lý tuần tự trong partition |
| RabbitMQ | Queue có thứ tự delivery nhưng multiple consumers/requeue có thể reorder processing | Một consumer/queue hoặc key-based partitioning, version checks |
| EventBridge | Rule routing/order không thay broker ordering | Route tới ordered MQ nếu business yêu cầu |

### 15.2. Bảo vệ bằng entity version

Event envelope chứa `aggregateVersion` tăng mỗi lần state change. Consumer có thể:

1. Nếu event.version <= lastAppliedVersion, coi duplicate/late event và skip.
2. Nếu event.version == lastAppliedVersion+1, apply và cập nhật version transactionally.
3. Nếu event.version > lastAppliedVersion+1, **đừng apply ngay** nếu cần sequential consistency; buffer/retry/repair theo policy.
4. Không suy version từ clock timestamp nếu nhiều producers có clock skew.

Ordering ở broker và version-aware consumer là **hai lớp bảo vệ bổ sung**, không thay nhau.

### 15.3. Thêm partitions/queues không vô hạn tăng throughput

- Kafka consumer count hữu ích trong group thường giới hạn bởi partition count.
- RocketMQ parallelism theo queues/message groups; một FIFO group nóng vẫn tuần tự.
- RabbitMQ prefetch/consumers cần cân với downstream database connection pool.
- SMQ có queue depth và worker concurrency, nhưng tăng workers có thể làm RDS/OSS throttling.
- Mỗi worker mới tăng CPU, network, connections, phí processing; phải đo bottleneck.

## 16. Retry, backoff, DLQ và poison messages

### 16.1. Phân loại lỗi

| Lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| **Transient** | HTTP 503, RDS failover, network reset | Retry có giới hạn, backoff + jitter |
| **Rate limiting** | OSS/SMTP 429/throttled | Tuân thủ Retry-After/limit, giảm concurrency |
| **Permanent validation** | Schema version không hỗ trợ, file key invalid | Không retry vô hạn; DLQ/triage |
| **Authorization** | RAM thiếu permission, Redis/OSS 403 | Dừng và alert, sửa quyền, không spam retries |
| **Business conflict** | Payment cancelled, duplicate enrollment | Idempotent skip/reject theo state machine |
| **Unknown outcome** | DB COMMIT xong timeout ACK, external API response timeout | Query/check idempotency state và reconcile |

### 16.2. Backoff + jitter

```text
attempt = 0..N
delay = min(maxDelay, baseDelay * 2^attempt) + Uniform(0, jitter)

Ví dụ minh họa:
baseDelay=1s, maxDelay=60s, jitter=[0..500ms], maxAttempts=5
```

Đây là thuật toán ví dụ ở **ứng dụng**. Không ghi các giá trị này như mặc định ApsaraMQ; sản phẩm có retry policy cụ thể và có thể tự xử lý. **Tránh double-retry** (SDK retry × application retry × EventBridge retry) khiến số lần gọi downstream tăng theo tích số.

### 16.3. Dead-letter không phải nơi bỏ rác vĩnh viễn

Một DLQ tốt cần:

- Metadata gốc: eventId, topic/queue, schemaVersion, deliveryAttempts, lastErrorClass, firstSeenAt, traceId.
- Quyền truy cập hẹp; payload có thể chứa PII nên encryption/retention phải phù hợp.
- Alert theo new DLQ count và **age**; không chờ retention hết.
- Runbook phân loại/reprocess sau khi fix; replay có rate limit và idempotency.
- Có policy **không tự động ném về topic gốc vô hạn**, tránh poison loops.
- Lưu audit evidence sang OSS/log store nếu cần giữ lâu hơn retention broker.

### 16.4. Không có DLQ ở mọi mode theo cùng cách

- SMQ Queue: DLQ theo policy maximum receives, queue target.
- SMQ Topic: subscription-level dead-letter queue khi push thất bại theo policy.
- RocketMQ 5.x: dead-letter messages có thể vào topic cấu hình, không nhất thiết là group queue 4.x.
- RabbitMQ: DLX + binding DLQ; queue policy/TTL/nack cần đúng.
- Kafka: **thường phải thiết kế DLT/DLQ bằng application/connector**, không giả định mọi Kafka topic tự tạo DLQ.
- EventBridge Event Streams: task retry/fault tolerance/DLQ tùy cấu hình; **DLQ mặc định có thể tắt**.

## 17. Event envelope, schema và kích thước message

### 17.1. Contract JSON gọn

```json
{
  "eventId": "evt-6e1f0a7d",
  "eventType": "lms.enrollment.completed",
  "schemaVersion": 1,
  "aggregateType": "Enrollment",
  "aggregateId": "enr-42001",
  "aggregateVersion": 7,
  "tenantId": "t-13",
  "occurredAt": "2026-11-29T04:30:00Z",
  "traceId": "trace-8a4c",
  "data": {
    "studentId": "stu-1001",
    "courseId": "course-42",
    "enrollmentStatus": "COMPLETED"
  }
}
```

**Không nhét database password, access token, raw card details hoặc toàn email body vào message.** Downstream chỉ nhận fields cần thiết, lấy sensitive data từ authoritative API với auth. `traceId` và `eventId` giúp observability/dedupe, `tenantId` phải được validate theo producer identity/trust policy.

### 17.2. Event key, type và version

- `eventId`: định danh event để dedupe; unique qua retries.
- `aggregateId`: khóa ordering/partition, ví dụ enrollmentId.
- `aggregateVersion`: tăng theo state change để bỏ event cũ.
- `schemaVersion`: version contract, không làm consumer crash khi gặp field mới.
- `occurredAt`: thời gian sự kiện, khác `publishedAt`/`receivedAt` để đo pipeline lag.
- `traceId`: kết nối HTTP request, outbox publish, message consume và side effects.
- `data`: payload đã tối thiểu hóa; có thể chứa OSS object pointer nếu lớn.

### 17.3. Schema evolution

Một consumer mới nên chấp nhận **optional additive fields** ở cùng version nếu contract cho phép. Thay đổi breaking (rename trường bắt buộc, đổi ý nghĩa trạng thái) nên dùng version mới/topic mới hoặc migration compatible trong thời gian chuyển tiếp.

Đừng dùng Java native serialization hoặc arbitrary class deserialization cho untrusted broker input. Parse JSON/Avro/Protobuf với schema validation, depth/size limit và chủ động xử lý poison version.

### 17.4. Message size limit khác nhau

SMQ 2026 giới hạn message 64 KiB; Kafka/RocketMQ/RabbitMQ/EventBridge có mức giới hạn khác theo product/Edition/instance và configurable max. Với payload 20 MiB, cách phổ biến:

1. Đặt object ở **OSS bucket private** với retention và version/checksum.
2. Publish một message nhỏ chứa bucket logical name/objectKey/version/checksum/eventId.
3. Consumer dùng RAM role/STS/signed URL ngắn hạn theo quyền phù hợp.
4. Kiểm integrity và xóa object theo lifecycle **sau khi chắc mọi downstream đã xử lý**.

Không gửi public bucket URL chứa sensitive data và coi đó là đủ bảo mật.

## 18. Transactional outbox: không dual-write RDS và broker naïve

### 18.1. Dual-write failure windows

```text
Cách sai A:
UPDATE RDS; COMMIT
publish(event) -> network failure
=> RDS đã ghi, downstream KHÔNG nhận sự kiện

Cách sai B:
publish(event) -> success
UPDATE RDS -> rollback
=> downstream nhận sự kiện cho giao dịch KHÔNG tồn tại
```

Đổi thứ tự hai calls không loại được failure windows. Transactional outbox giải quyết bằng **ghi business row + outbox row trong cùng một RDS transaction**.

### 18.2. Schema MySQL lab

```sql
-- Chỉ là ví dụ MySQL 8 / InnoDB LAB.
CREATE TABLE enrollment (
    enrollment_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    student_id VARCHAR(64) NOT NULL,
    course_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
    event_id VARCHAR(64) PRIMARY KEY,
    aggregate_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(128) NOT NULL,
    payload_json JSON NOT NULL,
    published_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_unpublished (published_at, created_at)
) ENGINE=InnoDB;

START TRANSACTION;

INSERT INTO enrollment
    (enrollment_id, tenant_id, student_id, course_id, status, version)
VALUES
    ('enr-42001', 't-13', 'stu-1001', 'course-42', 'COMPLETED', 1);

INSERT INTO event_outbox
    (event_id, aggregate_id, event_type, payload_json)
VALUES
    ('evt-6e1f0a7d', 'enr-42001', 'lms.enrollment.completed',
     JSON_OBJECT('eventId', 'evt-6e1f0a7d',
                 'aggregateId', 'enr-42001',
                 'tenantId', 't-13', 'schemaVersion', 1));

COMMIT;
```

Nếu một INSERT lỗi, transaction rollback cả business row lẫn outbox row. Không publish ra broker trong transaction rồi cho rằng DB + broker có cùng ACID atomicity; relay chạy **sau**.

### 18.3. Outbox relay

```mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant DB as RDS Transaction
    participant Relay as Outbox Relay
    participant MQ as Managed MQ
    participant C as Consumer
    API->>DB: BEGIN, business update + INSERT outbox
    DB-->>API: COMMIT
    API-->>API: Return accepted/success
    Relay->>DB: Fetch unpublished outbox rows
    Relay->>MQ: Publish(eventId, payload)
    MQ-->>Relay: Broker accepted
    Relay->>DB: Mark event published
    MQ->>C: Deliver
    C->>C: Idempotent business transaction
    C-->>MQ: ACK after COMMIT
```

Một relay có thể crash **sau broker accepted nhưng trước mark published** → event bị publish **lặp lại** khi relay restart. Vì thế **outbox bảo đảm không bỏ sót event** khi source transaction commit và relay/retry tồn tại, **không bảo đảm broker publish chính xác một lần**.

- Relay phải có locking/leases hoặc row claims nếu nhiều workers song song.
- Dùng eventId ổn định; không tạo id mới khi retry cùng outbox row.
- Ordering per aggregate cần được thiết kế khi nhiều outbox rows/relay partitions; `created_at` đơn thuần không đảm bảo total order nếu nhiều transactions đồng thời.
- Outbox cần retention và cleanup batch, metrics oldest unpublished age, retry policy và archive nếu cần.
- Với high-throughput CDC, có thể stream outbox qua binlog/DTS/Debezium tương thích; kiểm support thực tế trong Alibaba Cloud architecture.

### 18.4. RocketMQ transactional message là lựa chọn khác, không đồng nghĩa outbox

Nếu đã chọn RocketMQ Transaction topic, half-message/commit/rollback/checker có thể phối hợp local DB update theo SDK và product docs. Quyết định theo độ phức tạp code, recovery workflow, dependency provider và yêu cầu team. **Dù chọn phương án nào, downstream consumer phải idempotent và cần monitor unknown outcomes**.

## 19. Idempotent consumer: commit business một lần, ACK sau

### 19.1. Deduplication table

```sql
-- MySQL InnoDB LAB, một row per consumer-purpose + event.
CREATE TABLE consumed_event (
    consumer_name VARCHAR(64) NOT NULL,
    event_id VARCHAR(64) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE course_access (
    tenant_id VARCHAR(64) NOT NULL,
    student_id VARCHAR(64) NOT NULL,
    course_id VARCHAR(64) NOT NULL,
    granted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, student_id, course_id)
) ENGINE=InnoDB;
```

Một consumer `grant-access` phải:

```text
receive(event)
  parse/schema validation + authorization to trust producer
  BEGIN RDS TRANSACTION
    INSERT consumed_event(consumer_name='grant-access', event_id)
      -- unique violation: event đã xử lý -> COMMIT/skip
    UPSERT course_access(tenant, student, course) idempotently
  COMMIT
  ACK / Delete / commit Kafka offset

on business transaction failure:
  ROLLBACK
  do NOT ACK
  apply bounded retry / DLQ policy
```

**Lưu ý:** đoạn trên là thuật toán, không phải SQL runnable trên mọi engine; upsert syntax MySQL/PG khác nhau. Bản ghi `consumed_event` và update business phải ở **cùng database transaction**; nếu lưu dedupe trong Redis TTL 30 giây rồi có redelivery sau 2 giờ, side effect có thể lặp.

### 19.2. Crash matrix

| Điểm lỗi | Hậu quả | Cách phục hồi |
|---|---|---|
| Trước DB BEGIN | Chưa side effect | Redeliver, xử lý như mới |
| Sau insert dedupe nhưng trước business write, chưa COMMIT | Transaction rollback | Redeliver làm lại |
| Sau DB COMMIT trước ACK | DB đã cập nhật | Redeliver; unique key giúp skip, ACK |
| ACK thành công trước DB COMMIT (cách sai) | Có thể mất business effect | **Không thiết kế như vậy** |
| External email gửi thành công, trước ghi “sent” | Email có thể gửi lại | Email provider idempotency key hoặc business reconciliation |
| DLQ nhận message poison | Side effect chưa hoàn tất | Triaging/replay có hạn mức sau khi sửa lỗi |

### 19.3. Idempotency khác “không xử lý gì khi duplicate”

Một event cập nhật **state machine** phải kiểm `aggregateVersion` và business invariants. Nếu dùng unique eventId mà event bị phát lại với payload bị thay đổi/bị giả mạo, không được tin arbitrary data. Cần schema validation, producer trust và consistency policy, không chỉ unique constraint.

## 20. Backpressure, concurrency và bảo vệ downstream

### 20.1. Throughput bất đồng bộ vẫn có giới hạn

Giả sử producer phát 5.000 tasks/s trong 10 phút; worker pool xử lý 2.000 tasks/s:

```text
Accumulation rate = 5,000 - 2,000 = 3,000 messages/s
Backlog after 10 min = 3,000 * 600 = 1,800,000 messages

Nếu sau spike producer trở về 1,000/s:
Drain capacity = 2,000 - 1,000 = 1,000/s
Drain time cho backlog 1.8M ≈ 1,800 s = 30 phút
```

Đây là phép tính lý thuyết **không tính retry, worker heterogeneity, size/partition skew, throttling hoặc retention expiry**. Nó cho thấy queue **hấp thụ spike chứ không làm biến mất tổng công việc**.

### 20.2. Chọn concurrent workers theo bottleneck

- Tối đa worker tasks = `min(worker capacity, DB connections, OSS throughput, provider rate limits)`.
- RabbitMQ `prefetch` giới hạn unacked messages per consumer; một prefetch quá cao gây memory pressure và mất fairness.
- Kafka partition count giới hạn parallelism consumer trong group.
- RocketMQ FIFO message group có thể tuần tự hóa hot key; tăng Pods không giúp khi chỉ một group nóng.
- SMQ nhiều consumers phải cân visibility timeout, retries và max delivery count.
- Autoscaling theo backlog/oldest-age/lag **có cooldown, max replicas và downstream limit**, không scale vô hạn.

### 20.3. Bảo vệ khi backlog tăng

1. Giảm tốc hoặc ngừng producer không critical bằng rate limiting.
2. Ưu tiên transaction-related events nhưng không reorder những messages cần FIFO.
3. Tăng workers trong capacity đã dự toán của RDS/OSS/email provider.
4. Tối ưu xử lý batch/idempotency và connection pooling.
5. Tạm dừng tác vụ poison, đưa DLQ có triage, không để retry vô hạn chặn toàn queue.
6. Kiểm retention còn đủ cho drain/backfill, alert trước mốc hết hạn.
7. Giữ audit/operational event log để kiểm mất mát nếu retention bị vượt.

**Retry storm có thể tệ hơn spike gốc:** mỗi failed message retry 10 lần khiến 5.000/s trở thành hàng chục nghìn downstream attempts/s. Phải đo cả delivery attempts lẫn unique event processing rate.
## 21. Bảo mật: RAM, VPC, broker ACL và dữ liệu sự kiện

### 21.1. Bốn lớp bảo mật

| Lớp | Chức năng | Sai lầm thường gặp |
|---|---|---|
| **RAM (cloud IAM)** | Ai được tạo/sửa/xóa SMQ/ApsaraMQ/EventBridge, lấy metadata, quản lý policy | Cho app `Aliyun*FullAccess` hoặc root AccessKey |
| **Broker authentication/ACL** | Ai có thể publish/subscribe topic/queue/group, SASL/AMQP accounts, user/password | Tưởng RAM role tự cho SQL/AMQP publish quyền |
| **VPC/private endpoint/TLS** | Network path, source IP, encryption và CA validation | Mở public endpoint/`0.0.0.0/0` để sửa timeout |
| **Business authorization** | Event có đến từ producer được tin? Tenant/user được phép thao tác gì? | Consumer tin `tenantId` trong JSON mà không xác minh |

- SMQ REST APIs dùng **RAM permissions** trên queues/topics/subscriptions theo service actions; áp dụng STS/temporary credentials khi SDK hỗ trợ, tránh lưu AccessKey dài hạn trong Pod.
- ApsaraMQ Kafka có SASL authentication/TLS theo instance endpoint mode; RocketMQ 5.x có cách cấu hình identity/endpoint khác 3.x/4.x, không copy legacy credentials sang SDK mới.
- RabbitMQ AMQP dùng broker account/vhost/permissions; RAM điều khiển **cloud resources**, không mặc định thay AMQP username/password.
- Với ACK workloads, dùng RAM roles/RRSA/managed secrets đúng loại sản phẩm. Kubernetes RBAC không tự cho quyền broker.
- Cross-account subscription cần explicit authorization và audit, không bật cho toàn bộ tài khoản.

### 21.2. Network và transport

1. Ưu tiên **private endpoint trong Region/VPC** của ECS/ACK; kiểm vSwitch/CNI source IP, route và security groups.
2. Nếu khác VPC/account/Region, dùng private connectivity/VPC peering/CEN theo kiến trúc được tổ chức phê duyệt.
3. Với TCP/AMQP/Kafka, bật TLS nếu endpoint/Edition hỗ trợ, **verify hostname/certificate**; không dùng `trust-all` trong production.
4. Không log SASL password, broker token, STS credentials, message bodies có PII.
5. Đặt quotas theo producer/group: tránh một tenant phát 100.000 messages/s gây ảnh hưởng hệ khác.
6. Tách môi trường `dev/staging/prod` bằng instances/topics/queues, không chia chung user credentials và DLQ khi không có policy rõ.
7. Dùng topic/queue names theo chức năng, không tạo một topic cho mỗi userID; sẽ đụng quotas và tăng chi phí quản trị.

### 21.3. Threat model message spoofing/replay

Một event có thể bị phát lại hoặc giả mạo nếu producer ACL quá rộng:

- Consumer chỉ nhận topics/queues đã allowlist, validate schema/type, tenant và aggregate references.
- Dedupe eventId với unique constraint, kiểm version để không downgrade state.
- HTTP subscribers cần xác thực signature/source policy và chống SSRF: chỉ nhận requests từ nguồn EventBridge/SMQ được phê duyệt.
- Dữ liệu nhạy cảm dùng encryption at rest/in transit và retention ngắn phù hợp, tránh payload chứa email/secret/card details.
- Bảo vệ OSS payload pointer: object vẫn private và consumer cần role phù hợp, không dùng signed URL thời hạn vô hạn.

### 21.4. Tránh vòng lặp sự kiện

Nếu consumer xử lý `ObjectCreated` trên OSS rồi ghi thumbnail vào cùng prefix mà rule EventBridge lắng nghe, một output object mới lại kích hoạt worker. Dùng **prefix filter/input-output buckets**, idempotency marker hoặc quy tắc loại output paths, và giới hạn max attempts.

## 22. Spring Boot tích hợp ApsaraMQ for RabbitMQ — exchange, queue và binding

Spring Boot + Spring AMQP là lựa chọn dễ thực hành để thể hiện chính xác **exchange topic → nhiều queues**. Đây là ví dụ **RabbitMQ**, không phải đoạn code chạy trực tiếp với SMQ/Kafka/RocketMQ. Cần tài khoản ApsaraMQ for RabbitMQ lab, AMQP endpoint/private connectivity, client auth và TLS theo console.

### 22.1. Cấu hình Spring Boot 3.x (minh họa)

```yaml
spring:
  rabbitmq:
    host: ${AMQP_VPC_HOST}
    port: ${AMQP_PORT:5671}
    username: ${AMQP_USERNAME}
    password: ${AMQP_PASSWORD}
    virtual-host: ${AMQP_VHOST:/}
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

- Các giá trị `${...}` là Spring placeholders (đã thay bằng cú pháp `$` trong file); credentials lấy từ secret store, không commit literal.
- Port 5671 chỉ là minh họa AMQP over TLS thường dùng, **không bảo đảm mọi ApsaraMQ instance dùng port đó**; lấy host/port thực từ console.
- Khi certificate/CA không được hệ thống tin cậy mặc định, cấu hình truststore/hostname validation/SSL context rõ ràng; `ssl.enabled=true` chưa tự giải quyết mọi yêu cầu CA.
- `publisher-confirm-type=correlated` chỉ bật cơ chế trả confirms; **application phải xử lý confirm/return callback và uncertain outcome**, không coi auto config là bảo đảm publish an toàn.
- `acknowledge-mode=manual` yêu cầu consumer xử lý ACK/NACK chính xác; nếu app quên ACK sẽ redeliver khi channel/connection lỗi hoặc visibility/policy tương ứng.
- `prefetch=10` và concurrency ở đây là con số **lab**, phải đo theo CPU, downstream I/O, rate limits và RabbitMQ instance capacity.

### 22.2. Topology khai báo bằng Java

```java
@Configuration
public class LmsRabbitTopology {
    @Bean
    TopicExchange lmsEvents() {
        return new TopicExchange("lms.events", true, false);
    }

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable("lms.notification").build();
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable("lms.analytics").build();
    }

    @Bean
    Binding bindNotification(
            Queue notificationQueue, TopicExchange lmsEvents) {
        return BindingBuilder.bind(notificationQueue)
                .to(lmsEvents).with("enrollment.completed");
    }

    @Bean
    Binding bindAnalytics(
            Queue analyticsQueue, TopicExchange lmsEvents) {
        return BindingBuilder.bind(analyticsQueue)
                .to(lmsEvents).with("enrollment.*");
    }
}
```

**Cú pháp là skeleton:** cần đúng imports, Spring AMQP dependency, xác định injection beans nếu có nhiều Queue/Exchange instances; trên production việc declare topology nên qua IaC/console với approval và permissions tối thiểu (app runtime user có thể không có quyền tạo queue/exchange). Đừng để một application auto-declare queue với settings khác existing production definition, có thể gây PRECONDITION_FAILED.

### 22.3. Producer sau outbox relay

```java
// Chỉ là hàm publish của relay, KHÔNG trực tiếp gọi trước DB COMMIT.
public void publishOutboxEvent(OutboxRow row) {
    String routingKey = "enrollment.completed";
    rabbitTemplate.convertAndSend(
            "lms.events",
            routingKey,
            row.payloadJson(),
            message -> {
                message.getMessageProperties()
                        .setMessageId(row.eventId());
                message.getMessageProperties()
                        .setContentType("application/json");
                return message;
            });
    // KHÔNG mark outbox published ở đây chỉ vì convertAndSend return.
    // Chờ publisher confirm + xử lý returned/unroutable message,
    // rồi mới mark published trong DB. Unknown outcome => retry với same eventId.
}
```

Nếu exchange không có binding phù hợp, message có thể **unroutable**: producer confirm broker accepted nhưng không có queue nào nhận, tùy `mandatory`/return callback. Trong production bật returns và xử lý unroutable như failure; có quyền publish chưa có nghĩa event sẽ đến subscriber mong muốn.

## 23. Spring Boot manual ACK và consumer idempotent

### 23.1. Rabbit listener skeleton

```java
@Component
public class NotificationListener {
    private final ObjectMapper mapper;
    private final NotificationHandler handler;

    // Inject dependencies bằng constructor (đã lược bỏ).
    @RabbitListener(queues = "lms.notification")
    public void handle(Message message, Channel channel)
            throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        try {
            EnrollmentCompleted event =
                    mapper.readValue(message.getBody(), EnrollmentCompleted.class);

            // Validate schema, producer trust, scope, dedupe + DB COMMIT.
            handler.processIdempotently(event);

            // Chỉ ACK sau khi handler commit business state.
            channel.basicAck(deliveryTag, false);
        } catch (InvalidEventException invalid) {
            // Chỉ khi đã cấu hình DLX/DLQ cho queue.
            channel.basicReject(deliveryTag, false);
        } catch (Exception transientOrUnknown) {
            // Không requeue vô hạn tại đây: DLX hoặc retry workflow được quản lý.
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
```

**Đây là cấu trúc mẫu, chưa biên dịch độc lập.** Phải bổ sung imports, dependency injection, `EnrollmentCompleted`, `NotificationHandler`, `InvalidEventException` và cụ thể hóa exception classification. `IOException` khi gọi basicAck/Reject/Nack cần được xử lý với channel lifecycle. Nếu không cấu hình DLX, NACK với `requeue=false` có thể làm message bị loại bỏ theo broker policy — tuyệt đối không dùng mù quáng cho dữ liệu quan trọng.

**Ngoại lệ nghiệp vụ và lỗi transient không giống nhau:** validation không hợp lệ nên DLQ/triage; DB timeout nên retry/backoff có giới hạn (ví dụ delayed queue), khi hết ngưỡng mới DLQ. Không tự động gửi lại vào queue nguồn ngay lập tức với requeue=true liên tục.

### 23.2. Handler idempotent minh họa

```text
processIdempotently(event):
  assert schema and trusted producer/tenant
  BEGIN RDS TX
    if consumed_event(consumer='notification', eventId) exists:
       COMMIT -> return already processed
    record consumed_event row with unique(consumer, eventId)
    record notification_job(eventId, destination, state='PENDING')
  COMMIT
  external email sender processes job with provider idempotency (if available)
```

Tách **nhận event** khỏi **gửi email bên ngoài** bằng một durable notification job có thể cải thiện tính đúng đắn. Nếu gửi email ngay trong RDS transaction rồi crash trước COMMIT, email đã đi nhưng DB ghi chưa xong; không có rollback SMTP.

### 23.3. Nếu dùng Spring Kafka hoặc RocketMQ

- **Spring Kafka:** khai báo topic/consumer group `group.id`, phân biệt commit offset với business commit, chọn `AckMode` manual khi cần, DLT/error handler theo version; cùng key vào partition, retention/replay theo policy.
- **RocketMQ 5.x:** dùng SDK/protocol tương thích broker 5.x, tạo topic đúng `MessageType` và consumer group đúng delivery order/retry; không dùng chung transaction/normal type sai.
- **SMQ:** dùng Alibaba Cloud SDK/API có RAM/STS phù hợp, `ReceiveMessage`/`DeleteMessage` với receipt handle; không dùng `RabbitTemplate` cho SMQ REST.
- **EventBridge:** gửi event có source/type/id/subject theo API/event format và quản lý event rules/targets; không dùng Kafka producer để publish trực tiếp vào EventBridge bus trừ connector chính thức.

## 24. Lab A — SMQ Queue: work queue có retry và idempotency

**Mục tiêu:** tạo queue dành cho một nhóm workers, gửi message, nhận/ack và kiểm redelivery khi xử lý lỗi. Không yêu cầu Redis/Kafka/RabbitMQ trong lab này.

### 24.1. Chuẩn bị

- Alibaba Cloud account/Region lab được phê duyệt, SMQ đã kích hoạt, RAM user/role được cấp quyền tối thiểu để tạo/đọc/gửi/xóa queue tương ứng.
- Queue name `lms-certificate-lab`, DLQ `lms-certificate-dlq-lab` với retention/budget/owner.
- ECS/ACK worker lab có kết nối tới SMQ endpoint theo docs và credentials được cấp bằng STS/secret provider.
- Dữ liệu body chỉ chứa `jobId`, `tenantId` giả, `ossObjectKey` giả; không dùng credentials/PII.
- Theo dõi billing, giới hạn message count và có kế hoạch dọn tài nguyên.

### 24.2. Tạo queue từ SMQ console

1. Vào **SMQ console → Queue Model → Queues → Create Queue**, chọn Region lab.
2. Tạo DLQ riêng `lms-certificate-dlq-lab` trước (đúng quota, retention phù hợp).
3. Tạo queue chính `lms-certificate-lab`:
   - VisibilityTimeout = **30 giây** (chỉ là giả định lab).
   - LongPollingPeriod = **10 giây**.
   - Message retention đủ cho thời gian lab, không vượt giới hạn dịch vụ.
   - Bật dead-letter policy, chọn DLQ và maximum receive count, ví dụ **3** nếu UI/quota hỗ trợ.
4. Ghi queue URL/endpoint/Region nhưng không ghi AccessKey/secrets vào tài liệu chia sẻ.
5. Kiểm IAM đủ `SendMessage`, `ReceiveMessage`, `DeleteMessage`, `ChangeMessageVisibility` theo vai trò; không cấp toàn bộ actions cho mọi worker.

### 24.3. Gửi và nhận

Một message JSON minh họa:

```json
{
  "jobId": "cert-lab-0001",
  "tenantId": "t-13",
  "courseId": "course-42",
  "outputObjectKey": "lab/t-13/cert-lab-0001.pdf",
  "schemaVersion": 1
}
```

Thực hiện qua **console hoặc SDK chính thức**:

1. Gửi message tới queue chính; ghi `MessageId`.
2. Worker A `ReceiveMessage` với long poll; nhận body + **ReceiptHandle**.
3. Worker kiểm schema, lookup job state và tạo artifact **giả lập**, ghi trạng thái DONE trong RDS lab.
4. Chỉ sau khi DB COMMIT thành công, gọi `DeleteMessage(ReceiptHandle)`.
5. Worker B nhận song song cùng queue; với một message đang inactive, nó thường **không** nhận bản đó trước khi visibility hết.
6. Gửi message mới, nhận rồi **cố ý không xóa**. Chờ VisibilityTimeout; thử receive lại và quan sát redelivery.
7. Nếu job cần 45 giây, gọi `ChangeMessageVisibility` trước deadline và dùng **receipt handle mới**, không sử dụng handle ban đầu.
8. Thử một message invalid nhiều lần tới DLQ theo policy; không phát lại vô hạn.
9. Ghi queue depth, age, delivery count, process time và duplicate detection results.

**Không dùng MessageId thay ReceiptHandle để delete.** MessageId định danh message, còn ReceiptHandle là token của một lần receive.

### 24.4. Phép kiểm tối thiểu

| Test | Expected |
|---|---|
| Gửi một job và worker A xử lý | RDS job DONE, message deleted |
| Hai workers cùng queue | Một active delivery tại một thời điểm theo visibility |
| Worker crash trước DeleteMessage | Redelivery, idempotency không tạo duplicate PDF |
| Expire visibility rồi delete bằng handle cũ | Bị từ chối/không hiệu lực tùy API, dùng handle mới |
| Invalid task nhận quá max count | Vào DLQ; alert/triage |
| Queue backlog tăng gấp 10 | Workers không vượt RDS/OSS capacity; alert |
| Queue không có permission | AccessDenied; không xử lý bằng root credentials |

Tài liệu: [SMQ Get Started with Queue](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues), [SMQ Queue](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue), [Change visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility).

## 25. Lab B — SMQ Topic → hai queues: chứng minh fan-out

**Mục tiêu:** một event gửi **một lần**, cả hai downstream queues đều nhận **bản riêng**.

### 25.1. Topology lab

```text
Topic: lms-enrollment-lab
  Subscription: notif-sub
     endpoint = Queue(lms-notif-lab)
  Subscription: analytics-sub
     endpoint = Queue(lms-analytics-lab)

Producer publish EnrollmentCompleted một lần
  => notif queue nhận một bản
  => analytics queue nhận một bản
```

### 25.2. Thao tác

1. Tạo hai **SMQ queues** `lms-notif-lab` và `lms-analytics-lab` (và DLQ riêng nếu muốn).
2. Tạo SMQ topic `lms-enrollment-lab` tại cùng Region.
3. Vào **Topic Model → Topics → View Subscriptions → Create Subscription**, chọn push type **Queue** cho mỗi queue.
4. Đặt subscriptions `notif-sub` và `analytics-sub`, chọn receive endpoints chính xác; kiểm access/binding/permissions.
5. Publish JSON `EnrollmentCompleted` có `eventId` cố định, `tenantId` giả.
6. Nhận message từ **cả hai queues** bằng SDK/console. Nếu format envelope của SMQ subscription khác body gốc, parse đúng `SIMPLIFIED/JSON/XML` mà UI đã chọn.
7. Xóa message notif queue sau xử lý, giữ analytics message chưa xóa; chứng minh progress độc lập.
8. Cho analytics consumer lỗi/visibility expire; notif queue không tự nhiên bị rollback.
9. Tạo một subscriber thứ ba **sau khi publish**, quan sát rằng không thể mặc định subscriber mới nhận toàn bộ event cũ.
10. Cleanup topic, subscriptions, queues và DLQs sau lab theo quyền được cấp.

### 25.3. Sai lầm dễ mắc

- Tạo **một queue** với hai consumers thuộc hai service khác nhau rồi gọi “fan-out”. Nó chỉ load balance.
- Quên subscription queue endpoints, publish có thể thành công nhưng downstream không nhận.
- Nhầm topic retention 1 ngày với queue retention tối đa 7 ngày.
- Một subscriber trả 500 và retry vượt giới hạn nhưng không có DLQ; event có thể mất theo policy.
- Dùng cùng một shared database account/secret cho mọi subscriber.

Tài liệu: [SMQ topic overview](https://www.alibabacloud.com/help/en/mns/developer-reference/topic-topic), [SMQ topic getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics), [SMQ subscriptions](https://www.alibabacloud.com/help/en/mns/create-a-subscription).

## 26. Lab C — RocketMQ 5.x topic và consumer groups

**Mục tiêu:** phân biệt nhóm nhận độc lập và competing consumers **trong cùng group**, sau đó đánh giá ordering theo MessageGroup nếu được cấp lab.

### 26.1. Chuẩn bị

- Instance ApsaraMQ for RocketMQ **5.x** được phê duyệt; gRPC/SDK/endpoint, auth credentials và VPC theo đúng hướng dẫn.
- Một `NORMAL` topic `lms-enrollment-lab`.
- Hai groups: `lms-notification` và `lms-analytics`; mỗi group có 1–2 consumers.
- Producer phát events JSON nhỏ; tất cả có eventId/aggregateId.

### 26.2. Thực hiện

1. Tạo NORMAL topic và hai consumer groups với concurrent delivery.
2. Khởi chạy hai consumers ở group notification, một consumer ở group analytics.
3. Producer gửi 20 events với eventId khác nhau.
4. Kiểm notification group tổng cộng nhận 20 events được chia cho hai instances (không phải mỗi instance 20).
5. Kiểm analytics group độc lập cũng nhận đủ 20 theo tiến độ của group.
6. Cho một notification consumer fail xử lý event; theo dõi retry count, group lag và dead-letter policy.
7. Quan sát message traces và correlation eventId/topic/group; không dùng `sleep` arbitrary để đo correctness.
8. Với yêu cầu FIFO, tạo **topic FIFO riêng** và **ordered group**; set `MessageGroup=enrollmentId`, producer gửi tuần tự các state changes cùng enrollment.
9. Gửi events giữa hai MessageGroups và quan sát parallelism; trong cùng group kiểm ordering, đồng thời xem head-of-line blocking khi một event bị retry.
10. Không gửi FIFO message vào NORMAL topic vì 5.x kiểm type mismatch; thu hồi resources sau lab.

Tài liệu: [RocketMQ 5.x topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic), [Consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups), [Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).

## 27. Lab D — RabbitMQ routing với Spring AMQP

**Mục tiêu:** minh họa topic exchange + hai queues + routing keys, publisher confirms, ack và DLX.

### 27.1. Topology

1. Tạo exchange `lms.events` type **topic**.
2. Tạo queues `lms.notification`, `lms.analytics`, và DLQ phù hợp.
3. Bind notification queue với `enrollment.completed`.
4. Bind analytics queue với `enrollment.*`.
5. Chạy Spring AMQP topology từ mục 22 **chỉ ở lab**, tránh auto-declare trên production đã provision.
6. Publish event routing key `enrollment.completed`; **hai queues** phải có bản sao.
7. Publish event `payment.captured`; hai bindings trên không match → kiểm producer return/unroutable logic, không gọi đó là delivery thành công tới business target.
8. Worker ACK sau DB transaction; thử NACK/reject → DLX (nếu cấu hình), theo dõi queue depth.
9. Đo prefetch 1 vs 10 với vài messages xử lý lâu, kiểm fairness/unacked count.
10. Thử duplicate eventId có unique dedupe trong RDS lab; side effect chỉ apply một lần.

### 27.2. Phân biệt với Kafka/RocketMQ

RabbitMQ exchange không giữ một log dài hạn để group mới tự replay sau ack. Nếu cần audit/replay vài ngày, lưu event vào OSS/Kafka/database event archive. Không gọi routing pattern `enrollment.*` của RabbitMQ tương đương Kafka partition filter; hai cơ chế khác nhau.

## 28. Lab E — Kafka partition và offset (thiết kế hoặc môi trường lab)

Nếu được cấp ApsaraMQ for Kafka instance lab:

1. Tạo topic `lms-clickstream-lab` với số partitions theo quota/SKU/throughput; ví dụ 3 partitions **chỉ là lab**.
2. Producer phát 30 events key theo 3 session IDs (và eventIds riêng).
3. Tạo consumer group `analytics-lab` với 2 consumers, xem assignment partitions và offsets.
4. Tạo group `fraud-lab` khác, xác minh cả hai groups đọc được dữ liệu độc lập.
5. Mở consumer thứ tư trong analytics group nếu chỉ có 3 partitions; quan sát một consumer không có assignment.
6. Cho consumer process business side effect rồi crash giả trước offset commit; restart và kiểm idempotency.
7. Reset offset **chỉ trên topic/group lab**, re-consume trong retention; không reset production offsets khiến duplicate side effects.
8. Test partition key giữ order của cùng key, nhưng không total order giữa các session IDs.
9. Ghi input TPS, consumer lag, time-to-drain, storage/retention cost, group rebalance times.
10. Dọn topic/group/lab instance nếu được phép.

Nếu không có ngân sách, làm **mô phỏng partition assignment/offset table trên giấy**, không giả kết quả benchmark và không cần tạo một Kafka cluster thật.

## 29. Metrics và cảnh báo cho hệ thống messaging

### 29.1. Các chỉ số cốt lõi

| Metric | Ý nghĩa | Trigger/chẩn đoán |
|---|---|---|
| Producer send TPS/errors | Lưu lượng publish/sự cố broker | Publish failures, throttling |
| Publish-to-available latency | Tốc độ enqueue | Broker/network backpressure |
| Consumer delivered/acked TPS | Thông lượng xử lý thật | Rate từ workers xuống downstream |
| **Backlog/queue depth** | Message đang chờ xử lý | Workers thiếu capacity hoặc poison block |
| **Oldest unprocessed age** | Độ trễ sự kiện cũ nhất | Gần retention expiry/SLO fail |
| Kafka consumer lag/offset | Chênh max offset - committed offset per partition | Group chậm/idle/rebalance |
| RocketMQ consumer group lag/retries | Tiến độ từng group | Một downstream lỗi không ảnh hưởng groups khác |
| SMQ inactive/active messages | In-flight vs available, visibility | Workers crash/timeout |
| RabbitMQ ready/unacked counts | Queue state/prefetch | Stuck consumers, unacked buildup |
| Delivery attempts/redelivery rate | Processing duplicate/retries | Downstream errors, idempotency failures |
| Dead-letter arrival rate/age | Poison messages | Contract/security/business issue |
| Outbox oldest unpublished age | DB committed nhưng chưa publish | Relay outage/unknown broker outcomes |
| End-to-end event age | Source commit → downstream persisted | Business freshness SLA |
| Processor p95/p99 and errors | Worker performance | Timeouts/slow external API |
| Downstream DB/OSS connections | Bottleneck ngoài broker | Scale workers có thể phá DB |
| Messages bytes/sec | Bandwidth/storage/network | TCO and quotas |
| RAM/ACL denied events | Unauthorized access | Security misconfig/attack |
| Cost per processed event | Hiệu quả vận hành | Billing/retention/replicas |

### 29.2. Tracing end-to-end

Duy trì `traceId` từ HTTP request, outbox row, publish, receive, DB mutation tới notification job. Không coi messageId của broker là business idempotency ID; khi publish retry, broker có thể cấp messageId mới cho **cùng eventId**. Phân biệt:

- `eventId`: stable logical event ID.
- `brokerMessageId`: identifier broker cho một physical publication.
- `traceId`: correlation cho hành trình yêu cầu.
- `deliveryAttempt`: số lần thử consumer.
- `aggregateId`: key ordering/version.

Không tạo Prometheus metric label với mọi `eventId`/`userId` để tránh high cardinality. Dùng sampling trong SLS/traces và aggregate group/topic labels.

### 29.3. Cảnh báo theo thời gian tồn đọng

Backlog = 200.000 messages có thể bình thường nếu worker xử lý 100.000/s, nhưng nguy hiểm nếu worker chỉ xử lý 100/s. **Oldest age và drain ETA** thường hữu ích hơn chỉ backlog count.

```text
estimated_drain_seconds =
    backlog / max(epsilon, consume_rate - new_produce_rate)

Nếu consume_rate <= new_produce_rate:
    backlog có xu hướng tiếp tục tăng; không có ETA hữu hạn.
```

Tạo alert theo **deadline nghiệp vụ**: email sau enrollment ≤2 phút, cấp quyền ≤30 giây, analytics ≤5 phút (các số **giả định**). Cùng một topic nhưng mỗi group có SLA khác.

## 30. Chi phí: Queue rẻ không nhất thiết hệ thống rẻ

### 30.1. Thành phần TCO

```text
Monthly Messaging TCO =
    Broker instance/edition capacity hoặc per-request charges
  + storage/retention/replicas
  + message size and ingress/egress/traffic
  + partition/topic/queue and subscription overhead
  + cross-region/cross-VPC network fees
  + ECS/ACK/Function Compute worker CPU/memory
  + RDS/OSS/notification downstream processing
  + DTS/Flink/EventBridge integration and transformations
  + observability/SLS/CloudMonitor/trace retention
  + DR/replay/DLQ storage and incident operations
```

- **SMQ**: queue/topic operations, delivered copies, requests/traffic và retention theo billing model hiện hành. Fan-out từ 1 event tới 5 subscriptions có thể làm tổng deliveries tăng.
- **RocketMQ**: instance/specification, TPS/messages, message type, storage/retention và traces theo service/Edition; FIFO/transaction overhead không luôn bằng NORMAL.
- **Kafka**: instance capacity, partition count, disk/retention, ingress/egress, traffic, replicas và client connections.
- **RabbitMQ**: instance/broker resources, queues, exchange routing, connections/channels và message retention.
- **EventBridge**: event operations/rules/routing/stream tasks, deliveries và downstream services.
- **Workers**: queue giảm peak HTTP nhưng không giảm số business actions thực phải làm. Retry có thể tăng cost mạnh khi dependency lỗi.

### 30.2. Ví dụ tính số lần delivery

Một event `EnrollmentCompleted`:

- 1 producer publish tới topic.
- 3 subscriptions: notification, access, analytics.
- Mỗi subscription xử lý một bản ⇒ tối thiểu **3 deliveries** tới 3 mục tiêu.
- Notification lỗi hai lần rồi thành công lần ba ⇒ ít nhất **5 processing attempts** tổng cộng, chưa kể producer retries/broker billing khác.

**Không lấy 1 triệu events × đơn giá publish mà bỏ qua số subscriptions, redeliveries, downstream API và message size.**

### 30.3. Bảng giá minh họa, không phải báo giá thật

| Khoản | Phương án A — Queue (USD/tháng giả định) | Phương án B — Event topic (USD/tháng giả định) |
|---|---:|---:|
| Broker/operations | 80 | 150 |
| Storage/retention | 20 | 35 |
| Worker capacity | 100 | 180 |
| Network and monitoring | 30 | 45 |
| DLQ/replay/ops | 20 | 40 |
| **Tổng** | **250** | **450** |

Các con số là **giả định cho phép tính cộng**, không phải giá Alibaba Cloud 2026. Nếu B giúp ba hệ độc lập và cô lập lỗi, 450 USD có thể hợp lý; nếu chỉ một tác vụ, SMQ Queue có thể đơn giản hơn. Lấy bảng giá thực theo **Region/Edition/SKU và usage**, thử cả normal load, spike×5 và outage drain/replay.

### 30.4. Chi phí bị bỏ quên

- SMS/email provider fees khi duplicate notification.
- RDS write load/idempotency inserts, outbox retention/cleanup/CDC.
- Fan-out × subscribers, retries × attempts, DLQ manual remediation.
- SSL handshakes/connection churn từ nhiều Pods.
- Cross-region replication, backup và operator labor.
- Kafka log retention dài nhiều ngày với high-throughput payload.
- ApsaraMQ trace/CloudMonitor/SLS log retention và BI dashboards.
- Lab instances không được xóa sau khi học.

## 31. Runbook sự cố messaging: bảo vệ dữ liệu trước khi tăng worker

### 31.1. Khi producer không publish được

1. Xác định event nào đã **COMMIT trong RDS**; kiểm outbox pending age và error codes.
2. Kiểm endpoint/VPC/ACL/TLS, instance health, quota/topic message type, payload size.
3. Không tự retry tạo eventId mới: dùng **same logical eventId** và bounded exponential backoff.
4. Nếu broker trả timeout với outcome unknown, kiểm tracing/maybe-delivered; **retry an toàn và consumer idempotent**.
5. Giới hạn producer TPS để không gây retry storm; alert nếu oldest unpublished vượt SLO.
6. Không xóa outbox rows vì đã quá thời gian nếu chưa có quyết định recovery.
7. Khi broker phục hồi, replay outbox **có rate limit** và kiểm duplicate/failed count.

### 31.2. Khi consumer backlog tăng

1. Xem backlog/oldest age **theo queue/topic/group/partition**, không chỉ một metric toàn instance.
2. Kiểm worker readiness, concurrency, CPU, memory, GC, client connection pool và downstream timeouts.
3. Kiểm poison messages/retry loops, DLQ growth và stale consumer group offsets.
4. Kiểm partition skew/MessageGroup hot key, RabbitMQ unacked/prefetch, SMQ invisibility.
5. Nếu tăng worker, áp max replicas và kiểm RDS/OSS/SMS provider headroom.
6. Giảm non-critical producer rate hoặc postpone batch jobs khi còn trong retention.
7. Ưu tiên business critical queues, nhưng không phá ordering của cùng aggregate.
8. Tính ETA drain; alert trước khi messages cũ hết retention.
9. Chốt schema/business correctness sau replay, không chỉ hết backlog.
10. Ghi incident timeline từ source commit → delivered → ack/failed.

### 31.3. Khi DLQ tăng nhanh

- Chặn auto-redrive từ DLQ về original topic nếu có loop.
- Phân loại **schema invalid, security deny, downstream transient, business conflict**.
- Kiểm `eventId`, `schemaVersion`, `aggregateId`, consumer group, retry count và redacted payload.
- Lưu bằng chứng trước retention expiry, hạn chế quyền đọc sensitive messages.
- Fix producer/consumer code hoặc resource permission trên lab/staging, xác minh canary.
- Replay với rate limit và idempotency, **không** chỉnh event payload đã ký/được audit tùy ý.
- Sau replay, đối chiếu business state và archive DLQ evidence theo retention policy.

### 31.4. Khi có nghi vấn mất message

**Không kết luận broker làm mất dữ liệu chỉ vì một consumer không thấy message.** Kiểm lần lượt:

1. RDS business COMMIT có outbox row chưa?
2. Outbox relay có publish và broker confirm không?
3. Message được route đúng topic/exchange/binding/subscription không?
4. Consumer group/queue nào đang xem? Có nhầm group ID hay tenant/Region không?
5. Có filter tags/routing keys làm event bị loại không?
6. Message còn trong retention không? Đã bị DLQ, discard hay ack chưa?
7. Với Kafka, committed offset/consumer assignment có vượt record không?
8. Với SMQ, message inactive vì visibility timeout chưa hết?
9. Với RabbitMQ, publisher confirm nhưng return/unroutable bị bỏ qua?
10. Với RocketMQ 5.x, topic `MessageType` có tương thích, traces và retry policy?
11. Nếu EventBridge, rule/target/filter/transform và task DLQ đã cấu hình chưa?
12. Nếu event đã delivered, downstream idempotent state/DB error có ghi nhận đầy đủ không?

## 32. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| SMQ Queue không nhận được task | Sai Region/queue endpoint, IAM/allowlist | Kiểm queue, endpoint, RAM và payload |
| SMQ ReceiveMessage trả rỗng nhưng depth khác 0 | Messages inactive/visibility, long polling/filter | Kiểm in-flight, timeout và queue metrics |
| SMQ DeleteMessage thất bại | ReceiptHandle cũ/hết hạn | Receive lại và dùng handle hiện hành |
| SMQ message lại xuất hiện | Worker crash/visibility expiry | Idempotency, adjust visibility, extend đúng API |
| SMQ Topic publish nhưng một queue không có event | Subscription/binding/format/filter | Kiểm subscription active và queue target |
| Fan-out chỉ có một downstream nhận | Các services đang cùng một queue | Dùng topic → nhiều subscriptions/queues |
| RocketMQ FIFO publish bị reject | Topic type NORMAL hoặc group mode sai | Topic FIFO riêng, group ordered |
| RocketMQ cùng MessageGroup nhưng thứ tự sai | Producer phát concurrent/multiple senders | Serialize production + version |
| RocketMQ normal và transaction messages trộn topic | 5.x single message type constraint | Chia topics theo type |
| RocketMQ group backlog cao nhưng group khác khỏe | Consumer của group lỗi/retry/DLQ | Chẩn đoán riêng group |
| Kafka group 6 consumers chỉ 3 hoạt động | Topic có 3 partitions | Align consumer count/partition count |
| Kafka re-consume message đã xử lý | Offset commit sau business commit | Dedupe eventId, bình thường trong at-least-once |
| Kafka skip message sau crash | Offset commit sớm trước side effect | Sửa ack/commit policy, replay trong retention |
| Kafka cùng key xuất hiện khác partition sau resize | Partition count/mapping thay đổi | Ordering migration/version safeguards |
| RabbitMQ publisher confirm OK, queue không có message | Không có routing binding/mandatory returns | Kiểm exchange, routing key, return callbacks |
| RabbitMQ `PRECONDITION_FAILED` khi startup | Queue/exchange được auto-declare khác config hiện tại | IaC/console reconciliation, không đổi prod mù |
| RabbitMQ queue ready thấp, unacked tăng | Prefetch cao/consumer treo | Tuning prefetch, timeouts, restart an toàn |
| RabbitMQ requeue message poison liên tục | `basicNack(requeue=true)` vô hạn | DLX/retry with delay/triage |
| RabbitMQ DLX không có message | DLX binding/routing key sai, policy không set | Kiểm queue arguments/target binding |
| EventBridge rule không trigger | Source/type/filter mismatch hoặc service event unsupported | Rule debug, sample event/schema |
| EventBridge target lỗi nhưng không có DLQ | DLQ disabled/skip policy | Bật đúng retry/DLQ cho component |
| Outbox pending tăng sau RDS commit | Relay down/broker publish error | Relay health, publish confirms, retries |
| Email gửi hai lần | Consumer redelivery, provider call unknown outcome | Idempotent job/provider key/reconciliation |
| Business state sai thứ tự | No version/order key, concurrent consumers | Partition/MessageGroup theo aggregate + version |
| Worker tăng không giảm backlog | Downstream bottleneck/hot partition | RDS/OSS quota, skew, retry load |
| Message size vượt SMQ limit | Payload lớn/JSON nhét binary | Dùng OSS pointer và checksum |
| SSL handshake/AMQP auth fail | CA/hostname/credentials/endpoint | TLS verify, broker account/ACL |
| AccessDenied dù app có Kubernetes Role | RAM/broker identity khác K8s RBAC | Cấp quyền phù hợp với product |
| Cost đột biến | Retries × fan-out, retention, workers, logging | Cost breakdown, retry budgets, DLQ |
| Dashboard cũ dù queue empty | Downstream write failed/BI cache | End-to-end data_as_of, reconciliation |

## 33. Ma trận 48 tình huống kiểm thử

| Test | Kịch bản | Kết quả cần chứng minh |
|---|---|---|
| T1 | Một job certificate gửi vào SMQ Queue | Một worker active nhận xử lý theo visibility |
| T2 | Hai workers cùng một queue | Competing consumers, không phải cả hai cùng nhận mọi message |
| T3 | Worker crash trước ACK/delete | Redelivery, xử lý idempotent |
| T4 | Dùng MessageId để xóa SMQ message | Không đúng API, phải dùng ReceiptHandle |
| T5 | Visibility timeout ngắn hơn xử lý | Duplicate concurrent delivery có thể xảy ra |
| T6 | ChangeMessageVisibility | Handle mới; handle cũ không còn hiệu lực |
| T7 | SMQ long polling | Giảm empty polling so với busy loop |
| T8 | Message SMQ lớn hơn 64 KiB | Không dùng như payload large binary |
| T9 | SMQ Queue vượt retention | Có nguy cơ mất event; alert trước hạn |
| T10 | SMQ Topic có hai queue subscriptions | Mỗi queue nhận bản riêng |
| T11 | Subscription mới được tạo sau event | Không mặc định nhận toàn bộ lịch sử |
| T12 | Một subscriber lỗi, subscriber khác khỏe | Backlog/retry cô lập theo subscription |
| T13 | SMQ Topic filter tag sai | Message không được route tới subscription |
| T14 | Dùng một queue có notification và analytics consumers | Không đạt fan-out, thiết kế lại |
| T15 | RocketMQ topic NORMAL, gửi FIFO | Broker 5.x reject message type mismatch |
| T16 | RocketMQ NORMAL topic + hai groups | Cả hai groups nhận stream độc lập |
| T17 | RocketMQ một group có ba consumers | Chia tải, không có triple side effects |
| T18 | RocketMQ FIFO cùng MessageGroup, producer serial | Theo thứ tự trong group |
| T19 | RocketMQ FIFO hai MessageGroups | Không có total ordering giữa groups |
| T20 | RocketMQ FIFO hot key retry | Head-of-line blocking theo group |
| T21 | RocketMQ transaction local DB rollback | Half-message không được công bố để tiêu thụ |
| T22 | RocketMQ transaction status UNKNOWN | Checker tra source DB, không dùng in-memory guess |
| T23 | Kafka topic 3 partitions/group 5 consumers | Chỉ 3 consumers có assignment hữu ích |
| T24 | Kafka topic có hai consumer groups | Cả hai groups tự theo dõi offsets |
| T25 | Kafka same key events serial production | Có partition ordering theo key |
| T26 | Kafka commit offset trước DB commit | Có nguy cơ mất side effect |
| T27 | Kafka DB COMMIT trước offset commit rồi crash | Replay, cần idempotency |
| T28 | Kafka reset offset trong retention lab | Replay được; ngoài retention không có record |
| T29 | RabbitMQ topic exchange + hai bound queues | Hai queues nhận bản theo bindings |
| T30 | RabbitMQ direct exchange routing exact | Chỉ queue có binding đúng key |
| T31 | RabbitMQ fanout exchange | Mỗi bound queue có copy |
| T32 | RabbitMQ publisher confirms nhưng unroutable | Cần return callback/binding validation |
| T33 | RabbitMQ auto-declare queue khác args hiện hữu | Precondition failure, fix topology |
| T34 | RabbitMQ ack trước business commit | Fail design, có thể mất xử lý |
| T35 | RabbitMQ NACK requeue liên tục | Retry storm, cần backoff/DLX |
| T36 | RabbitMQ DLX binding sai | Không lưu DLQ như kỳ vọng |
| T37 | EventBridge rule không match source | Không deliver target |
| T38 | EventBridge Stream fault tolerance allowed không có DLQ | Event có thể bị discard sau retries |
| T39 | Source RDS COMMIT nhưng publish lỗi (dual-write) | Outbox đảm bảo row pending để retry |
| T40 | Relay publish accepted, crash trước mark published | Publish duplicate, consumer dedupe |
| T41 | Consumer DB COMMIT, crash trước ACK | Redelivery, unique consumed_event |
| T42 | Consumer external email success, DB chưa ghi sent | Provider idempotency/reconciliation |
| T43 | Duplicate eventId với khác payload | Validate integrity/version, không tin dữ liệu tự do |
| T44 | Consumer group backlog tăng nhưng broker khỏe | Query downstream bottleneck/poison/skew |
| T45 | Worker scale vô hạn khi RDS ở max connections | Fail design; bulkhead/max replicas |
| T46 | Event JSON chứa access token/PII | Fail security/data minimization |
| T47 | Tạo public broker endpoint/allow all for debug | Fail security; VPC/TLS/ACL |
| T48 | DLQ replay không idempotent | Có thể nhân business effects, phải dedupe |

**Các ca lỗi (không ACK, gửi duplicate, reset offset, failover, DLQ, bảo mật) chỉ chạy trong môi trường lab được cấp phép và có rollback; không inject lỗi hay replay vô điều kiện trên production.**

## 34. Case study: hệ thống sự kiện khi học viên thanh toán

**Bối cảnh giả định:** nền tảng đào tạo có 700.000 học viên, giao dịch enrollment/payment ở RDS MySQL, 20 Pod Spring Boot trên ACK, file certificate lưu OSS. Một payment thành công cần thông báo email, cấp quyền học, phát sự kiện analytics và gửi webhook đối tác (trễ vài phút chấp nhận). Peak 4.000 events/giây khi flash sale; yêu cầu không lặp cấp quyền hoặc gửi email nhiều lần, các nhóm downstream có SLA khác nhau.

### 34.1. Bốn phương án

| Phương án | Thiết kế | Phù hợp khi | Bất lợi |
|---|---|---|---|
| **A. SMQ Queue duy nhất** | Một queue, workers xử lý toàn bộ side effects | Một workflow có worker orchestration hoàn chỉnh | Coupling giữa side effects, không có fan-out độc lập |
| **B. SMQ Topic + 4 queues** | Topic subscription riêng cho email/access/analytics/webhook | Microservices tách biệt, workload vừa, REST SDK đơn giản | Replay lịch sử không như Kafka, quota/retention |
| **C. RocketMQ Topic + groups** | Groups notification/access/analytics/webhook | Business events nhiều groups, FIFO/transaction/delay cần thiết | Topic message type/group config, vận hành và phí |
| **D. Kafka Topic + groups** | Event log partitioned, multiple groups, replay | Clickstream/CDC/analytics/event history | Partition/offset/consumer tuning, lớn hơn nhu cầu queue nhỏ |

Đề xuất ban đầu **không phải luôn một dịch vụ**. Nếu chỉ cần một PDF job/ngày, SMQ Queue là đủ. Với transaction events nhiều microservices, RocketMQ hoặc SMQ Topic → queues là shortlist; nếu analytics/ML cần streaming/replay lịch sử, Kafka đáng POC. Nếu có OSS/SaaS events, EventBridge có thể route tới broker.

### 34.2. Thiết kế ứng viên: Outbox + topic/fan-out

```mermaid
flowchart LR
    API["Payment API"] --> RDS[("RDS COMMIT\npayment/enrollment")]
    API --> OB[("Outbox same TX")]
    OB --> RELAY["Outbox relay"]
    RELAY --> TOPIC[("Managed Topic\nSMQ/RocketMQ/Kafka")]
    TOPIC --> G1["Notification subscription/group"]
    TOPIC --> G2["Access-grant subscription/group"]
    TOPIC --> G3["Analytics subscription/group"]
    TOPIC --> G4["Partner webhook subscription/group"]
    G1 --> N[("Notification jobs\nemail provider key")]
    G2 --> A[("Access RDS\nunique(tenant,student,course)")]
    G3 --> DW[("AnalyticDB/Hologres")]
    G4 --> W["Webhook dispatcher\nretry/DLQ"]
```

### 34.3. Checklist thiết kế cần nộp

1. Phân biệt `PaymentCaptured` là **event**, `SendReceiptEmail` là **command**.
2. Chọn broker/mô hình chính, giải thích group/subscription và cơ chế fan-out.
3. Chọn event envelope có `eventId`, `tenantId`, `aggregateId`, `schemaVersion`, `traceId`.
4. Thiết kế producer RDS transaction + outbox, relay publish confirm và retry same eventId.
5. Thiết kế idempotent access grant SQL unique key; không cấp quyền lặp.
6. Thiết kế email external idempotency (provider key hoặc durable notification job).
7. Chọn ordering scope theo `enrollmentId` và xử lý version gaps.
8. Quy định retry transient vs poison schema, DLQ per subscriber và retention.
9. Lập SLO: cấp quyền ≤30 s, thông báo ≤2 phút, analytics ≤5 phút (**giả định**).
10. Lập kế hoạch xử lý backlog 1 triệu messages và max consumer capacity theo RDS.
11. Thiết kế private VPC, RAM/ACL/TLS, secrets, audit và tenant scoping.
12. Giới hạn message body, large data qua OSS private pointer.
13. Chọn metrics và alerts: outbox lag, group lag, DLQ age, p99 processing, unique event rate.
14. Tính TCO theo events×subscribers×retries và workers/DB/OSS/logs.
15. Viết canary/rollback procedure không bỏ sót committed events hoặc reset production offsets tùy ý.

### 34.4. Mẫu Architecture Decision Record

```text
Decision ID / review date:
Producer and source of truth (RDS):
Event types and business contracts:
Event ID and aggregate ordering key:
Command queues vs domain event topics:
Broker: SMQ / RocketMQ / Kafka / RabbitMQ / EventBridge
Instance/Edition/Region/Network:
Topic/queue/group/subscription topology:
Average/peak msg TPS, size and fanout:
Payload max, OSS pointer/retention:
Delivery guarantees and retry limit:
ACK/visibility/offset/consumer logic:
Outbox and publisher-confirm design:
Idempotency database schema + external effects:
Retry/DLQ routing and retention:
Consumer count/prefetch/partitions/message groups:
Backlog/oldest age alert thresholds:
Security: RAM, ACL, VPC/TLS, STS, PII:
Recovery, replay, reconciliation and RTO:
Cost at normal load, peak x5 and outage recovery:
POC results / owner / follow-up:
```

## 35. Câu hỏi tự kiểm tra

1. **Queue và topic khác nhau nhất ở đâu?** Queue thường chia công việc cho competing workers; topic cho fan-out qua subscriptions/groups.
2. **Hai consumers cùng SMQ Queue có đều xử lý mọi message không?** Không.
3. **Một SMQ Topic có thể fan-out tới hai queues không?** Có, qua hai subscriptions.
4. **SMQ hiện hành là tên mới của gì?** Message Service (MNS), nay Simple Message Queue.
5. **ReceiptHandle dùng làm gì?** Delete/extend visibility của một lần nhận, không phải MessageId.
6. **VisibilityTimeout hết có nghĩa message đã xử lý?** Không; nó có thể được giao lại.
7. **SMQ Queue lưu message tối đa bao lâu theo limits 2026?** Tối đa 7 ngày theo tài liệu; kiểm Region/current limits.
8. **SMQ Topic retention theo limits 2026?** Tối đa 1 ngày theo tài liệu; queue subscription có retention riêng.
9. **RocketMQ topic chứa gì?** Một hoặc nhiều MessageQueues để lưu/routing.
10. **Ba consumer groups subscribe cùng RocketMQ topic có nhận stream độc lập không?** Có theo subscriptions.
11. **Ba Pods cùng một RocketMQ group có phải cả ba cùng xử lý một message?** Không; chia tải.
12. **RocketMQ 5.x topic NORMAL có gửi FIFO message vào được không?** Không, topic chỉ một type.
13. **RocketMQ FIFO thứ tự ở mức nào?** Theo MessageGroup với production/order conditions phù hợp.
14. **RocketMQ TRANSACTION half-message làm gì?** Tạm ẩn để quyết định commit/rollback theo local transaction.
15. **Kafka consumer group có 6 members nhưng topic 3 partitions?** Một số idle.
16. **Commit Kafka offset trước DB write có nguy cơ gì?** Mất side effect khi crash.
17. **Kafka ACK có làm message biến mất ngay khỏi topic?** Không, retention quyết định.
18. **RabbitMQ producer publish tới queue trực tiếp?** Thường publish tới exchange; exchange route tới queue.
19. **RabbitMQ topic exchange giống Kafka topic?** Không, một bên wildcard routing, bên kia partitioned log.
20. **RabbitMQ fanout exchange làm gì?** Chuyển bản message tới mọi bound queue phù hợp.
21. **RabbitMQ một queue có nhiều consumers là fan-out?** Không, competing consumers.
22. **Publisher confirm có tự bảo đảm ít nhất một queue nhận không?** Không nếu unroutable/returns bị bỏ qua.
23. **DLX dùng để làm gì?** Route rejected/expired/dead-lettered messages tới queue triage.
24. **EventBridge thay được Kafka replay archive?** Không mặc định.
25. **EventBridge nguồn OSS ObjectCreated phù hợp dùng với gì?** Rule → SMQ/Function Compute target.
26. **At-least-once có thể có duplicate?** Có, bắt buộc idempotent consumer.
27. **Exactly-once broker có bảo đảm email chỉ gửi đúng một lần?** Không nếu external effect ngoài transaction scope.
28. **Vì sao cần transactional outbox?** Tránh mất event do dual-write RDS COMMIT/publish failure.
29. **Outbox relay có thể publish duplicate không?** Có, crash sau confirm trước mark published.
30. **Khi nào ACK/deleting message?** Sau khi side effect được commit durable.
31. **SMQ DLQ có retention reset từ đầu không?** Theo docs queue DLQ, retention không tự reset khi chuyển.
32. **Kafka DLT tự tạo cho mọi topic?** Không, thiết kế application/connector.
33. **Tăng worker có luôn giải quyết backlog không?** Không nếu bottleneck ở RDS/OSS/hot partition.
34. **Cần MessageGroup theo user hay toàn hệ thống?** Theo aggregate cần ordering, tránh global serialization.
35. **Message có thể chứa password/AccessKey không?** Không, data minimization/secrets và IAM.
36. **RAM FullAccess có thay broker ACL/SASL và business authorization không?** Không.
37. **DLQ replay vô hạn có an toàn không?** Không, có thể gây poison loop/duplicate.
38. **Một eventId với hai subscriptions có chỉ một consumed_event row chung không?** Nên dùng `(consumer_name, event_id)` vì mỗi service cần side effect riêng.
39. **Đọc Kafka lịch sử vô hạn có thể không?** Không, chịu retention và disk/billing.
40. **Quyết định queue/topic nên dựa vào gì?** Contract người nhận, ordering, reliability, replay, throughput, security và TCO.

## 36. Tài liệu tham khảo chính thức (đối chiếu đến 29/11/2026)

Những tài liệu sau dùng để kiểm tra **tên sản phẩm 2026, khả năng/giới hạn service** và các API. Trước khi chạy trên account thật, cần đối chiếu **Region, instance version, SDK/gRPC/AMQP/Kafka protocol, quota và billing**:

1. [SMQ Queue overview (06/2026)](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue): At-least-once, visibility, long polling và retention.
2. [SMQ Topic overview](https://www.alibabacloud.com/help/en/mns/developer-reference/topic-topic): publish-subscribe, filtering, Queue/HTTP/SMS endpoints.
3. [SMQ limits (05/2026)](https://www.alibabacloud.com/help/en/mns/product-overview/limits): 64 KiB, queue/topic retention, batch, subscriptions.
4. [SMQ Queue getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues): tạo queue và send/receive.
5. [SMQ Topic getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics): tạo topic và queue subscription.
6. [SMQ Create Subscription (08/2026)](https://www.alibabacloud.com/help/en/mns/create-a-subscription): queue/HTTP push, tags/retry.
7. [SMQ ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility): extend timeout và receipt handle mới.
8. [SMQ dead-letter queue (06/2026)](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue): maximum receive count và retention.
9. [SMQ subscription DLQ](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue-1): dead-letter theo subscription.
10. [RocketMQ 5.x Topics (09/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic): topic types NORMAL/FIFO/DELAY/TRANSACTION/LITE.
11. [RocketMQ 5.x MessageQueues](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-queues): topic queues/offsets.
12. [RocketMQ 5.x ConsumerGroups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups): subscriptions/order/retry.
13. [RocketMQ 5.x Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1): MessageGroup và ordering conditions.
14. [RocketMQ 5.x Transaction messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages): half-message and checker.
15. [RocketMQ 5.x dead-letter messages (06/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages): DLQ processing.
16. [Kafka Consumer Best Practices (03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers): consumer groups, assignment, lag.
17. [Kafka topic partitions (10/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/how-to-set-the-number-of-topic-partitions-for-a): partition capacity và SKU recommendations.
18. [Kafka Manage offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console): committed offsets/reset.
19. [Kafka Service architecture](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/service-architecture): publish-subscribe.
20. [RabbitMQ Exchange semantics (03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/exchange-definition): direct/topic/fanout/headers/delayed/hash.
21. [RabbitMQ manage exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/user-guide/manage-exchanges): bindings/routing.
22. [RabbitMQ dead-letter exchanges (09/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange): DLX/DLQ.
23. [RabbitMQ delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/delayed-messages): delay patterns/head-of-line risk.
24. [RabbitMQ FAQ (10/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq): prefetch, ack, retention.
25. [EventBridge targets](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview): event routing targets.
26. [EventBridge retry/DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter): stream retry/fault tolerance policy.
27. [EventBridge limits (03/2026)](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits): buses/rules/targets/event size.
28. [Spring AMQP reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate, listener ACK, publisher confirms.
29. [Spring for Apache Kafka](https://docs.spring.io/spring-kafka/reference/): consumer groups, listener ack/retry/DLT.
30. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): lấy giá theo Region/SKU/instance trước khi ra quyết định.

**Kết luận:** Chọn **queue** khi nhiều workers cạnh tranh xử lý cùng một loại tác vụ; chọn **topic** khi sự kiện phải đến **nhiều consumer groups/subscriptions độc lập**. Với Alibaba Cloud, **SMQ Queue/Topic** là lựa chọn managed đơn giản; **RocketMQ** hợp business events/FIFO/delay/transaction types; **Kafka** phù hợp stream có partitions/offset/replay; **RabbitMQ** hợp AMQP exchange routing; **EventBridge** hợp tích hợp và định tuyến cloud events. Dù chọn công nghệ nào, thiết kế đúng còn cần **outbox, idempotent consumer, ACK sau COMMIT, retry/DLQ, bảo mật, observability và TCO**, không chỉ một lệnh publish thành công.
