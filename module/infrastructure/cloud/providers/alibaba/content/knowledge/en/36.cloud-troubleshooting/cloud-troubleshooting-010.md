# Message backlog tăng và consumer xử lý lặp trên Alibaba Cloud

## 1. Bối cảnh: hai triệu chứng thường xuất hiện cùng lúc

Trong module `CLOUD_PROVIDERS_ALIBABA`, các ứng dụng Java/Spring Boot chạy trên ECS hoặc ACK có thể phát và tiêu thụ sự kiện qua **ApsaraMQ for RocketMQ**, **ApsaraMQ for Kafka** hoặc **Simple Message Queue (SMQ, trước đây là MNS)**. Một worker xử lý đơn hàng, tạo hóa đơn trong OSS, cập nhật RDS và gửi thông báo có thể hoạt động bình thường trong ngày ít tải nhưng bắt đầu **tồn đọng message (backlog)**, **xử lý lại message (redelivery/duplicate consumption)** hoặc tạo **side effect nghiệp vụ trùng** khi có lỗi mạng, một dependency chậm, restart container hay cấu hình ACK không phù hợp.

Bài học thuộc chương **Khắc phục sự cố**, tập trung vào đề bài **“Message backlog tăng và consumer xử lý lặp”**. Hai hiện tượng cần được phân biệt:

- **Message backlog tăng**: tốc độ sinh message hoặc tốc độ message sẵn sàng vượt tốc độ **xử lý và xác nhận hoàn tất có hiệu lực**. Người dùng nhận kết quả trễ, backlog gần retention có nguy cơ không còn được xử lý.
- **Consumer xử lý lặp**: một message được giao lại/đọc lại, hoặc cùng một business event xuất hiện nhiều lần. Việc *đọc lại* có thể là hành vi bình thường của cơ chế **at-least-once**; **tạo hai hóa đơn, gửi hai email hay tính phí hai lần** là lỗi nghiệp vụ cần ngăn bằng idempotency.

Sau bài học, người học có thể:

1. Đọc các khái niệm **produce rate, successful-ACK rate, backlog, consumer lag, inflight, oldest-message age, retry, DLQ, offset commit và visibility timeout**.
2. Tách sự cố **RocketMQ 5.x PushConsumer/SimpleConsumer**, **Kafka consumer groups** và **SMQ/MNS queues**, không áp một cách chỉnh ACK/offset cho cả ba.
3. Dùng console, **CloudMonitor**, **ARMS**, **SLS**, Kubernetes Events, JVM/DB metrics và message traces để thu thập bằng chứng.
4. Phân tích root cause: producer burst, consumer offline, concurrency giới hạn, partition skew, poison message, chậm RDS/OSS/HTTP, retry storm, timeout, lỗi ACK/commit, consumer rebalance.
5. Thiết kế **at-least-once + idempotent consumer** với unique key và transaction ở RDS; quản lý external side effects bằng outbox/idempotency key.
6. Khôi phục backlog có kiểm soát, kiểm tra DLQ/replay và **không reset offset để làm dashboard xanh** nếu việc đó làm mất dữ liệu nghiệp vụ.
7. Lập runbook incident, SLO/alert, capacity plan và bài lab tạo trễ/lặp an toàn trên dữ liệu giả.

**Tình huống xuyên suốt:** `order-api` trên ACK publish sự kiện `order.created` vào queue/topic; `fulfillment-worker` trên ECS/ACK nhận sự kiện, tạo bản ghi shipment tại RDS, sinh hóa đơn trên OSS và phát sự kiện tiếp theo. Trong giờ cao điểm, dashboard có 240.000 message chưa xác nhận, độ trễ nhận hàng tăng, khách hàng thấy hai email cho một đơn. Nhóm vận hành phải xác định là **lỗi hệ thống hay cùng business event được publish hai lần**, xử lý tác động dữ liệu trước khi tăng số worker.

> **An toàn:** ví dụ dùng tài nguyên và message giả lập, **không** đặt lại consumer offsets, xóa topic/queue, xóa DLQ, đổi visibility timeout hoặc tăng hàng loạt concurrency trong production nếu chưa có change approval. Các mức thông lượng/ngưỡng là minh họa; tên metric và tính năng có thể phụ thuộc edition, region, protocol và SDK. Cần phân biệt rõ **observed evidence**, **giả thuyết** và **hành động đã được phép**.

## 2. Kiến trúc và vòng đời một message

### 2.1. Đường đi end-to-end

```mermaid
flowchart LR
    APP["Spring Boot order-api"] --> OUTBOX["RDS transaction + outbox"]
    OUTBOX --> PUB["Outbox publisher"]
    PUB --> MQ["ApsaraMQ RocketMQ/Kafka hoặc SMQ"]
    MQ --> CON["Consumer group / worker ACK-ECS"]
    CON --> DB["RDS: shipment + dedupe ledger"]
    CON --> OSS["OSS / downstream API"]
    CON --> ACK["ACK / commit offset / delete receipt"]
    ACK --> MQ
    MQ --> RETRY["Retry schedule / redelivery"]
    RETRY --> CON
    MQ --> DLQ["DLQ / quarantine khi hỗ trợ"]
    CON -.-> OBS["CloudMonitor + ARMS + SLS"]
    MQ -.-> OBS
```

**Lưu ý:** sơ đồ là khái niệm, không mô tả một giao dịch phân tán có tính nguyên tử giữa RDS, OSS và broker. **ACK, Kafka offset commit và SMQ DeleteMessage** là các thao tác khác nhau. Producer/consumer cần xác định rõ khi nào nghiệp vụ đã được commit bền vững.

### 2.2. Trạng thái cần theo dõi

| Thuật ngữ | Giải thích | Tác động tới incident |
| --- | --- | --- |
| **Ready/visible** | Message đã có thể cấp cho consumer | Nếu tăng liên tục, consumer chưa lấy kịp |
| **Inflight/invisible** | Đã giao cho consumer nhưng chưa xác nhận xong | Nếu nhiều và age tăng: xử lý chậm, kẹt hoặc mất ACK |
| **Processed + acknowledged/committed** | Logic nghiệp vụ hoàn tất và broker ghi nhận progress | Là throughput có ý nghĩa hơn số lần `receive` |
| **Retry/redelivery** | Broker/client giao lại khi thất bại, quá timeout hoặc chưa ACK | Bình thường ở mô hình at-least-once, có thể làm chi phí/tải tăng |
| **Dead-letter** | Message không xử lý được sau retry policy và được giữ ở DLQ nếu bật | Không mặc định mọi sản phẩm/plan bật DLQ |
| **Retention** | Thời hạn broker lưu message/data theo cấu hình | Backlog lâu có nguy cơ vượt retention và mất khả năng đọc lại |
| **Consumer group** | Nhóm chia trách nhiệm xử lý theo subscription semantics | Cần xác định đúng group, không gộp lag các group có mục đích khác |
| **Business event ID** | ID ổn định cho sự kiện nghiệp vụ, độc lập số lần giao | Khóa dedupe đáng tin hơn việc đếm receive |
| **Message ID** | ID do broker/producer gán cho message vật lý | Hai message khác nhau có thể cùng business event, nên ID broker chưa đủ |

**Phân biệt ba loại trùng**:

1. **Broker redelivery**: cùng message vật lý/ID được giao lại do không có ACK hoặc commit.
2. **Producer duplicate**: producer retry hoặc workflow phát lại và tạo nhiều message với ID broker khác nhau nhưng chung `business_event_id`.
3. **Business duplicate**: consumer tạo side effect hai lần; chỉ một trong hai trường hợp trên đã có thể gây ra.

Chỉ nhìn thấy cùng `message_id` ở hai log **chưa chứng minh** đã có hai shipment; phải đối chiếu ledger, order ID và kết quả DB/OSS/external payment.

## 3. Backlog là bài toán arrival rate và successful completion rate

### 3.1. Công thức hàng đợi

Gọi:

- `λ` là **số message mới được đưa vào mỗi giây** (messages/s).
- `μ` là **số message nghiệp vụ được xử lý thành công và ghi nhận progress mỗi giây**.
- `L(t)` là số lượng chưa hoàn tất tại thời điểm `t`.

Trong mô hình đơn giản chưa xét retry, delayed messages và phân vùng:

```text
L(t + dt) ≈ max(0, L(t) + (lambda - mu) * dt)

Nếu lambda = 1,200 msg/s và mu = 800 msg/s:
  backlog tăng khoảng 400 msg/s
  = 24,000 msg/phút
  = 240,000 msg sau 10 phút

Nếu backlog đã 240,000, nguồn giảm xuống 1,000 msg/s
và consumer đạt 1,600 msg/s:
  tốc độ rút ròng = 600 msg/s
  thời gian thoát backlog lý thuyết = 240,000 / 600
                                   = 400 giây (~6,7 phút)
```

Đây là **ước tính tối giản**. Thực tế có retry, DLQ, partition skew, throttling, message kích thước khác nhau, transaction chậm và consumer poll/caching. Luôn dùng dữ liệu measured theo 1–5 phút và business-SLI age, không lấy một mẫu backlog duy nhất làm dự báo.

### 3.2. Tốc độ nhận khác tốc độ hoàn tất

Ví dụ consumer kéo 1.500 msg/s nhưng chỉ 900 msg/s commit thành công, 400 msg/s fail/retry và 200 còn inflight: metric receive có thể cao trong khi **backlog không giảm**. Khi điều tra, tối thiểu đo:

- Produce rate theo topic và **message type**.
- Receive/delivery attempts rate.
- Successful processing rate **sau transaction commit**.
- Broker ACK/commit success và failure rate.
- Retry attempts per business event.
- DLQ/quarantine rate, unacked/inflight counts.
- **Oldest unprocessed age** và end-to-end event latency.

### 3.3. Little's Law và age

Ở hệ thống ổn định, `L ≈ λ × W`, với `W` là thời gian trung bình message ở trong hệ thống. Nhưng khi backlog đang tăng và tải biến động, không dùng trực tiếp định luật này để bảo đảm SLO. Một queue có **chỉ 100 messages** vẫn nghiêm trọng nếu oldest age đã 40 phút trong khi đơn hàng cần hoàn tất trong 2 phút.

## 4. So sánh cơ chế RocketMQ, Kafka và SMQ/MNS

| Khía cạnh | ApsaraMQ for RocketMQ 5.x | ApsaraMQ for Kafka | Simple Message Queue (SMQ, MNS) |
| --- | --- | --- | --- |
| Đơn vị xử lý | Topic, consumer group, queue, Push/SimpleConsumer | Topic, partition, consumer group, offsets | Queue, visible/invisible messages, receipt handle |
| Khi xử lý thành công | Push: trả `ConsumeResult.SUCCESS`; Simple: `AckMessage` | Commit offset tương ứng *sau* xử lý | `DeleteMessage` bằng receipt handle còn hiệu lực |
| Khi thất bại | Retry theo consumer type/policy; có thể DLQ hoặc discard | Không commit offset → sẽ đọc lại sau restart/rebalance; xử lý retry do ứng dụng | Không xóa message, hết visibility timeout sẽ visible lại |
| Backlog metric | `ConsumerLag` = ready + inflight theo tài liệu 5.x | Chênh end offset và committed offset theo partition | Visible/invisible/delayed counts và tuổi message |
| Một message xử lý lặp | Retry, timeout, loss ACK, lỗi business/producer duplicate | Crash giữa DB commit và offset commit, rebalance, producer duplicate | Visibility hết hạn, receipt handle cũ, DeleteMessage thất bại |
| Scale-out | Theo queue/mode, giới hạn concurrency, ordered MessageGroup | Tối đa số partition hiệu quả cho mỗi group tại một thời điểm | Tăng clients với điều kiện quota/downstream |
| Vấn đề riêng | FIFO head-of-line blocking; DLQ retention có thể tắt | `max.poll.interval.ms`, rebalance, offset reset/retention | ReceiptHandle thay đổi mỗi lần receive; visibility timeout |

**Không chuyển công thức Kafka offset sang RocketMQ SimpleConsumer hoặc SMQ**. Ngược lại, cơ chế visibility/invisible của SMQ và RocketMQ SimpleConsumer không thay thế Kafka offset commit.

### 4.1. Tính chất at-least-once

Cả ba kiến trúc có thể giao message lặp khi retry/recover theo điều kiện cụ thể. **Exactly-once transport** nếu được hỗ trợ trong một topology **không tự bảo đảm exactly-once cho side effects RDS/OSS/HTTP**. Để nghiệp vụ an toàn, consumer phải **idempotent** và theo dõi business event ID qua dữ liệu bền vững.

## 5. ApsaraMQ for RocketMQ 5.x: đọc backlog và retry đúng

### 5.1. Phân biệt ready và inflight

Theo dashboard RocketMQ 5.x:

```text
consumer_lag = ready_messages + inflight_messages

ready_messages:
  chưa được consumer lấy, hiện sẵn sàng xử lý

inflight_messages:
  đã giao cho client, chưa được ACK thành công

consumer_lag_time:
  tuổi của message chưa hoàn tất lâu nhất
  (không chỉ là thời gian nằm trong hàng ready)
```

Ở **CloudMonitor**, các metric quan trọng gồm `ConsumerLag`, `ConsumerLagPerGidTopic`, `ConsumerLagLatencyPerGid`, `ConsumerLagLatencyPerGidTopic`. Cần so sánh theo **instance/topic/group**; cùng topic có hai group là hai tập tiến độ độc lập.

### 5.2. PushConsumer

- SDK tự fetch, cache và gọi listener, listener trả `ConsumeResult.SUCCESS` hoặc `ConsumeResult.FAILURE`.
- Nếu listener ném exception hoặc quá thời gian xử lý, SDK có thể xem như failed và giao lại theo retry policy.
- Listener thread **có thể vẫn đang chạy** dù timeout được báo; đây là một nguồn double side effect nếu không có idempotency.
- Retry interval có thể tăng dần với unordered message; ordered message có hành vi retry khác.
- Cần đo **listener processing time, local cached messages, thread pool/GC và retry count**.

Không kết luận “đã nhận từ broker” đồng nghĩa “đã ACK”. Kiểm tra trace `Consumed / Failed / No Response` và log SDK.

### 5.3. SimpleConsumer

Luồng hợp lệ:

1. `ReceiveMessage` với `InvisibleDuration` phù hợp thời gian xử lý.
2. Xử lý nghiệp vụ **bền vững và idempotent**.
3. `AckMessage` khi xử lý thành công.
4. Nếu xử lý dài, `ChangeInvisibleDuration` **trước khi hết thời gian ẩn**.
5. Nếu crash/không ACK, message lại có thể được giao sau timeout.

Một `InvisibleDuration` quá ngắn làm message được giao lại khi job đầu vẫn xử lý; quá dài làm recovery chậm khi consumer chết. Tài liệu 5.x nêu dải **10 giây–12 giờ** cho SimpleConsumer theo giới hạn hiện hành; phải kiểm tra đúng phiên bản/protocol.

### 5.4. Retry, ordered messages và DLQ

**PushConsumer** xử lý message không ordered theo state machine `Ready → Inflight → WaitingRetry → Ready`; retry count tối đa mặc định của phiên bản hiện hành thường **16**, và cấu hình theo group/SDK có khác biệt giữa **gRPC 5.x và Remoting 4.x**. Không áp một bảng thời gian retry cho cả hai protocol. **SimpleConsumer** dựa vào `InvisibleDuration`.

Với **FIFO/ordered MessageGroup**, một message xử lý lâu hoặc bị lỗi có thể chặn message phía sau trong cùng nhóm; tăng số consumer ngoài giới hạn parallel groups không giải quyết được. Với **Dead Letter Messages** trên RocketMQ 5.x, **Retain Dead-letter Messages có thể mặc định tắt** trong policy group; khi tắt, vượt retry limit có thể dẫn tới discard. Phải kiểm tra trước, đặc biệt với sự kiện quan trọng như payment/order fulfillment.

### 5.5. Các bước xem bằng chứng

1. Vào **ApsaraMQ for RocketMQ → Instances → Topics/Groups → Dashboard**, chọn **đúng group, topic và region**.
2. Xem `Consumer Lag`, `Ready/Inflight`, `Consumer Lag Time`, local cache, send/receive counts và throttled requests.
3. Mở **Message Traces** cho một `message_id` có retry nhiều lần: thời điểm delivery, consumer host, `Consumed/Failed/No Response`, retry count.
4. Đọc SDK client logs và ARMS/SLS trace cùng `business_event_id` để biết handler đã commit DB chưa.
5. Với ordered message, tìm **một message/head-of-line** đang gây block và phân tích deadlock/long DB transaction.
6. Kiểm tra group retry/DLQ retention, không chuyển retry limit thành 0 hoặc bật discard để “xóa lag”.

Nguồn: [RocketMQ 5.x monitoring](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting), [Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types) và [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries).

## 6. ApsaraMQ for Kafka: offset, lag và rebalance

### 6.1. Lag được tính trên committed offset

Với mỗi topic/partition, gần đúng:

```text
lag_per_partition = log_end_offset - committed_next_offset

lag_per_consumer_group = sum(lag_per_partition)

Example:
  partition-0: end 1,000; committed 880  => lag 120
  partition-1: end 2,000; committed 1,790 => lag 210
  total lag = 330 messages
```

**Committed offset** thường là **vị trí message tiếp theo** (đã xử lý tới offset trước đó); không nhầm với last-fetched position. Nếu ứng dụng **đọc nhưng không commit**, dashboard có thể thấy lag tăng dù business transaction đã thành công. Ngược lại, **auto-commit sớm trước khi ghi DB xong** có thể làm số liệu lag đẹp nhưng **mất xử lý nghiệp vụ** khi crash.

Một số thống kê group offline/offset không tồn tại có semantics đặc thù theo instance/version; **lag bằng 0 khi group offline không có nghĩa đã tiêu thụ hết**. Phải xem group membership/committed offsets và monitoring applicability.

### 6.2. Những nguyên nhân Kafka consumer đọc lại

- DB transaction commit rồi **consumer crash trước offset commit**.
- Consumer được rebalance khi mở rộng group, rolling deploy, heartbeat fail, `max.poll.interval.ms` bị vượt hoặc partition count thay đổi.
- Client auto-commit/async commit không theo đúng ranh giới xử lý business.
- Manual reset offset về quá khứ hoặc offset hết retention khiến consumer dùng `auto.offset.reset`.
- Producer retry tạo **một business event thành nhiều Kafka records**.
- Worker xử lý async, commit offset của record phía sau **trước khi record phía trước xong**.

### 6.3. Một số tham số liên quan

| Tham số | Tác động | Nguyên tắc xử lý |
| --- | --- | --- |
| `enable.auto.commit` | Commit offset định kỳ, không phụ thuộc business transaction | Với nghiệp vụ quan trọng, cân nhắc manual commit *sau* xử lý; hiểu trade-off throughput |
| `max.poll.records` | Số record tối đa mỗi lần poll | Đặt đủ nhỏ để xử lý không vượt poll deadline |
| `max.poll.interval.ms` | Thời gian tối đa giữa các lần poll | Xử lý quá lâu → rebalance; đo processing latency trước khi tăng |
| `session.timeout.ms` / `heartbeat.interval.ms` | Khả năng phát hiện consumer offline | Tránh eviction giả; không đặt quá lớn làm hồi phục chậm |
| `max.partition.fetch.bytes` | Lượng dữ liệu fetch theo partition | Tránh heap/OOM với payload lớn |
| `auto.offset.reset` | Hành vi nếu group chưa có offset hoặc offset không hợp lệ | Không dùng `latest` để bỏ backlog quan trọng ngoài quy trình |
| Group `partitions` | Parallelism ceiling cho group | Có 4 partitions thì 20 consumers không tạo 20 luồng active cho group đó |

**Lưu ý:** không có “cấu hình tối ưu chung”. Nếu xử lý một bản ghi mất 2 giây và `max.poll.records=500` trong luồng tuần tự, xử lý cả batch có thể vượt `max.poll.interval.ms=300000` (5 phút). Cần giảm batch, tăng tốc xử lý, hoặc xử lý bất đồng bộ **nhưng giữ commit offset đúng thứ tự và tránh vô hạn inflight**.

### 6.4. Quan sát không chỉnh offsets trước

- Vào ApsaraMQ for Kafka, chọn **instance/topic/consumer group**.
- Xem throughput topic, **`message_accumulation`/`message_accumulation_onetopic`** hoặc metrics tương ứng của instance/edition, consumer count và committed offset.
- Kiểm tra rebalance history, ứng dụng có `CommitFailedException`, `RebalanceInProgressException`, long GC, timeout, Kafka broker throttle không.
- So độ trễ DB/HTTP/OSS và Kafka poll/processing metrics, truy nguyên record IDs trùng business ID.
- Xem retention: nếu age gần data retention, đây là rủi ro khẩn cấp cần bảo vệ dữ liệu.

**Reset offsets** là hành động có thể **bỏ qua hoặc đọc lại toàn bộ một đoạn dữ liệu**. Theo tài liệu ApsaraMQ, cần **stop mọi consumer trong group trước reset**; trong hệ thống đang hoạt động, một commit từ consumer còn chạy có thể ghi đè giá trị reset. Không dùng `latest` hoặc `earliest` tùy tiện để chỉ làm giảm lag.

Nguồn: [Kafka consumer backlog](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking), [Client parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters), [Rebalance details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-rebalance-details).

## 7. Simple Message Queue (SMQ, formerly MNS): visibility timeout và receipt handle

### 7.1. Vòng đời receive/delete

```mermaid
stateDiagram-v2
  [*] --> Visible: Producer sends
  Visible --> Invisible: ReceiveMessage
  Invisible --> Deleted: DeleteMessage(valid ReceiptHandle)
  Invisible --> Invisible: ChangeMessageVisibility
  Invisible --> Visible: Timeout / no successful delete
  Deleted --> [*]
```

Khi consumer nhận message, broker cung cấp `ReceiptHandle` và message chuyển **invisible**. Consumer phải **DeleteMessage** sau khi xử lý thành công; nếu quá visibility timeout mà chưa xóa, message có thể trở lại visible và consumer khác nhận được.

Mỗi **lần receive mới** có thể có **receipt handle mới**, vì vậy dùng handle cũ để delete sẽ lỗi; xem **Message Trace** để kiểm tra receive/delete/change visibility và consumer IP. Visibility timeout không bảo đảm đúng một lần xử lý nếu consumer chết, mạng mất hoặc transaction commit thành công nhưng delete thất bại.

### 7.2. Metrics và cách đọc

| Metric CloudMonitor | Ý nghĩa | Tình huống |
| --- | --- | --- |
| `NumberOfMessagesVisible` | Số message sẵn sàng nhận | Consumer offline/chậm hoặc producer burst |
| `NumberOfMessagesInvisible` | Số message đã receive chưa kết thúc visibility | Handler kẹt, timeout dài, thiếu delete |
| `NumberOfMessagesDelayed` | Message chưa tới thời gian có thể nhận | Không coi mọi delayed message là backlog bất thường |
| Age/retention/receive-delete rate | Độ trễ và sức khỏe end-to-end | Kết hợp application metric nếu sản phẩm không xuất một số latency |

Tài liệu 2026 thông báo các trường cũ **`ActiveMessages`, `InactiveMessages`, `DelayMessages`** trong `GetQueueAttributes` sắp trả về 0 theo thay đổi tương thích, nên **dùng CloudMonitor metric mới** thay vì chỉ polling các API fields cũ.

### 7.3. Tham số visibility cần dựa trên thời gian xử lý

Ví dụ job có p99 xử lý **80 giây** nhưng queue visibility timeout **30 giây**:

```text
00s: consumer A receive, handle H1, invisibility tới 30s
30s: message visible trở lại, consumer B receive, handle H2
40s: consumer A vẫn đang ghi DB / upload file
80s: consumer A hoàn tất business action
90s: consumer B có thể hoàn tất lại action tương tự

Giải pháp: idempotent business action; đặt visibility phù hợp
hoặc ChangeMessageVisibility trước khi hết hạn.
```

**ChangeMessageVisibility** cho phép gia hạn khi đang xử lý; timeout mới bắt đầu từ thời điểm API call, **không cộng vào thời hạn ban đầu**. Dùng heartbeat/renewal có giới hạn, không giữ message vô thời hạn. Với job rất dài, cân nhắc biến thành nhiều task nhỏ có checkpoint thay vì một message treo nhiều giờ.

Nguồn: [SMQ queue model](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue), [ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility), [CloudMonitor metrics](https://www.alibabacloud.com/help/en/mns/user-guide/cloudmonitor-metrics).

## 8. Runbook phân loại nhanh: backlog tăng ở đâu?

### 8.1. Chia nhóm triệu chứng

| Mẫu đồ thị | Giả thuyết ưu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| Produce tăng 3×, successful ACK không đổi | Producer burst hoặc business event tăng thật | Topic ingress, upstream release/campaign, capacity |
| Produce bình thường, successful ACK về 0 | Consumer offline, auth/network, crash, revoked group | Group online count, Pod/ECS status, errors |
| Receive tăng nhưng successful ACK thấp | Handler fail/retry, DB/OSS/HTTP chậm | Retry count, stack trace, dependency latency |
| Ready thấp, inflight rất cao | Client nhận nhưng không hoàn tất | Thread dump, DB lock, visibility/ack deadline |
| Chỉ một partition/MessageGroup kẹt | Poison message/ordering/head-of-line | Partition/topic/group metrics, message trace |
| Backlog tăng theo từng đợt Pod restart | OOM, readiness, rebalance | ACK Events, JVM GC, Kafka coordinator logs |
| Backlog thấp nhưng oldest age rất cao | Một số message bị kẹt, dashboard count gây hiểu lầm | Oldest unprocessed age, ordered queue |
| Backlog tăng sau khi sửa consumer version | Code regression, incompatible schema, DB permissions | Git SHA, deployment revision, release logs |
| Producer/receive ổn nhưng business side effects trùng | Idempotency/commit ordering lỗi | Unique constraints, event ledger, audit DB/OSS |

### 8.2. Cây quyết định

```mermaid
flowchart TD
  A["Alert backlog/duplicate"] --> B["Xác định product + topic + group + region"]
  B --> C{"Consumer online?"}
  C -->|No| D["Khôi phục connectivity/process/quyền"]
  C -->|Yes| E{"Receive cao, ACK thấp?"}
  E -->|Yes| F["Tìm failure/timeout/poison message"]
  E -->|No| G{"Produce > successful throughput?"}
  G -->|Yes| H["Đo CPU, DB, partition, capacity, scale có kiểm soát"]
  G -->|No| I["Kiểm tra metric/offset/inflight/retention"]
  D --> J["Verify recovery + business invariants"]
  F --> J
  H --> J
  I --> J
  J --> K["Lag age giảm và không trùng nghiệp vụ"]
```

**Bước quan trọng:** xác minh **group** nào cần xử lý trước. Cùng một topic có group `billing`, `email` và `analytics`; backlog của `analytics` không chứng minh thanh toán bị kẹt, nhưng có thể hết retention và mất dữ liệu phân tích.

## 9. Bước 0 của incident: bảo toàn dữ liệu và containment

Khi phát hiện nhiều email/payment/shipment lặp lại, không nên tăng consumer replicas ngay. Thực hiện:

1. **Mở incident**: severity theo tác động doanh thu/dữ liệu, người chỉ huy, owner broker/app/DB và đường liên lạc.
2. **Cô lập external side effects**: tạm dừng chỉ consumer group/job gây tác động trùng theo quy trình; có thể bật read-only/degraded mode.
3. **Giữ message và bằng chứng**: tránh delete/purge topic, DLQ, reset offsets hay giảm retention.
4. **Ghi nhanh mốc**: giờ UTC, product/region/instance/topic/group, backlog, age, retry, produce/ACK rates, retention còn lại.
5. **Xác minh liệu đã mất dữ liệu**: so RDS business IDs, outbox, OSS object version và payment provider ledger; không chỉ xem HTTP 200.
6. **Chặn lan truyền**: với lỗi code bản mới, rollback version **mà giữ idempotency ledger và dữ liệu đã commit**, kiểm soát workers còn sống.
7. **Thông báo SLO/khách hàng** theo mức độ ảnh hưởng, tránh “khôi phục kỹ thuật” trước khi biết hậu quả trùng nghiệp vụ.

Một workaround như “ACK mọi message để ngừng retry” có thể làm mất sự kiện chưa xử lý; chỉ hợp lệ khi sự kiện được **ghi bền vững vào quarantine/DLQ riêng** có owner, retention, replay plan và kiểm chứng.

## 10. Thu thập evidence: broker → consumer → dependency

### 10.1. Bộ bằng chứng tối thiểu

```yaml
# Schema incident record nội bộ; không phải API Alibaba Cloud.
incident_id: INC-MQ-007
observed_at_utc: "2026-11-29T08:00:00Z"
environment: production
messaging_product: "ApsaraMQ-for-RocketMQ-5x"
instance_id: "<actual-instance-id>"
topic_or_queue: "order-created"
consumer_group: "fulfillment-workers"
consumer_sdk_version: "<actual-version>"
application_git_sha: "<actual-git-sha>"
message_ids_sample: ["<redacted-id>"]
business_event_ids_sample: ["<redacted-event-id>"]
broker:
  produce_rate_msg_s: null
  delivery_attempt_rate_msg_s: null
  success_ack_rate_msg_s: null
  consumer_lag: null
  oldest_message_age_seconds: null
  retry_rate_msg_s: null
  dlq_count: null
application:
  pod_restarts: null
  processing_p95_ms: null
  hikari_pending_connections: null
  db_error_rate: null
business:
  duplicate_side_effects: null
  completed_orders_per_min: null
decision: "investigating"
```

Mọi giá trị `null` là **chưa đo**, không được đưa vào dashboard như số 0. ID tài nguyên và message có thể là dữ liệu nhạy cảm; log chỉ metadata cần thiết, không lưu payload chứa PII/payment information.

### 10.2. Kết nối bốn nguồn

| Nguồn | Quan sát | Giới hạn |
| --- | --- | --- |
| **ApsaraMQ console / CloudMonitor** | Backlog, oldest age, group online/throughput, throttling | Dữ liệu có thể aggregated/delayed; chưa biết business commit |
| **SLS structured logs** | `business_event_id`, processing attempt, exception, DB commit result | Thiếu logs khi Pod crash hoặc SLS lỗi; không in secret |
| **ARMS tracing/JVM** | Dependency latency, HTTP/RDS/OSS calls, thread, GC, pool saturation | Sampling có thể bỏ qua một số retries |
| **ACK/ECS/RDS metrics** | Pod OOM/restart, CPU, memory, network, RDS QPS/IOPS/locks | Node khỏe không chứng minh consumer xử lý được |
| **Business ledger** | Event IDs, shipment/payment/invoice đã hoàn thành | Phải kiểm tra side effects ngoài transaction DB |
| **ActionTrail / release history** | Thao tác config, RAM changes, autoscale, Git/deploy | Không thay cơ chế event log của broker |

### 10.3. Lệnh Kubernetes chỉ đọc

```bash
# Chỉ chạy trong cluster và namespace đã xác minh.
kubectl config current-context
kubectl get deployment -n order-production
kubectl get pods -n order-production -l app=fulfillment-worker -o wide
kubectl describe deployment fulfillment-worker -n order-production
kubectl get events -n order-production --sort-by=.lastTimestamp
kubectl top pods -n order-production

# Xem log theo label chỉ khi biết nội dung không chứa PII/secrets.
kubectl logs -n order-production -l app=fulfillment-worker \
  --since=15m --tail=300 --prefix=true
```

Nếu có nhiều Pod và logs bị phân đoạn, ưu tiên SLS có `trace_id`/`business_event_id`; không suy luận “không có lỗi” chỉ vì đọc 300 dòng của một Pod. Xác minh `OOMKilled`, liveness probe, HPA scale events và pods đang `Ready` nhưng business consumer thread đã chết.

## 11. Root cause nhóm A: producer burst hoặc sai vòng publish

### 11.1. Producer tạo quá nhiều message

Nguyên nhân:

- Campaign/import tăng thật gấp nhiều lần, capacity consumer chưa theo kịp.
- Producer retry vì send ACK timeout, cùng business event được **publish lại**.
- App **ghi DB và publish** không dùng outbox, crash giữa hai bước, job bù phát sai.
- Connector/event stream routing vòng, event trigger tự gọi lại chính handler, tạo event amplification.
- CI deploy đổi topic/tag/group hoặc gửi double-publish trong quá trình chuyển đổi.

Kiểm chứng:

1. Group by `business_event_id` trong source outbox hoặc log để biết **một event sinh bao nhiêu broker messages**.
2. So producer `send success`, timeout/retry, broker ingress theo topic, upstream order/create rate.
3. Kiểm tra event headers `source_service`, `event_type` và `correlation_id`, xem có vòng publish.
4. Với event từ OSS/RDS/EventBridge, kiểm tra target mapping và thiết kế fan-out; tránh vừa nhận webhook vừa polling tạo cùng sự kiện.

### 11.2. Chặn producer storm không làm mất yêu cầu

Có thể **rate limit** nguồn phát không quan trọng hoặc đưa producer về chế độ queueing phù hợp, nhưng chỉ sau khi đánh giá business demand. Với sự kiện nghiệp vụ cần xử lý, nên dùng **transactional outbox** để lưu sự kiện một lần theo unique ID và publish asynchronously có trạng thái. Tuy vậy, outbox publisher vẫn có thể publish lặp nếu ACK broker mất; **consumer vẫn phải idempotent**.

## 12. Root cause nhóm B: consumer chậm, kẹt hoặc không online

### 12.1. Khám bệnh qua throughput và saturation

| Dấu hiệu | Bước kiểm tra | Hành động sau khi xác minh |
| --- | --- | --- |
| CPU worker > 90%, p99 xử lý tăng | Profile hot method, GC/heap, JSON deserialize, CPU throttling | Tối ưu code/requests, tăng capacity có kiểm soát |
| CPU thấp nhưng p95 message rất cao | RDS locks/pool, OSS/API timeout, network/DNS | Fix downstream, timeout/bulkhead, không scale bừa |
| HikariCP pending > 0 lâu | DB max connections, slow SQL, pool size × Pod count | Optimize SQL/transaction, cân đối pool; đừng nhân quá nhiều connections |
| Consumer online count = 0 | Process health, RAM/ACL, credential, network, broker endpoint | Phục hồi connectivity, group subscription/secret |
| Một Kafka partition lag cao | Key skew, hot partition, slow record | Kiểm tra business key, partition balancing và ordering |
| Một RocketMQ MessageGroup bị block | Ordered message retry/lock/deadlock | Cô lập poison message theo policy, không phá FIFO |
| Receive throttling | Instance quota, CU/bandwidth, client concurrency | Kiểm tra quota/billing/spec trước scale |
| OOM hoặc full GC | Heap/cache local, batch quá lớn, payload | Giảm batch/inflight, fix memory và restart có kiểm soát |
| Đã xử lý DB nhưng ACK fail | Network broker, receipt expired, Kafka commit/rebalance | Idempotency + khôi phục ack/offset path |

**Tăng worker count không luôn tăng μ**. Với Kafka, số partition là trần parallelism trong group; với ordered RocketMQ, mỗi MessageGroup có giới hạn tuần tự; còn RDS/API downstream có thể là bottleneck chính.

### 12.2. Capacity estimation sơ bộ

Giả sử mỗi worker xử lý bền vững `100 msg/s` và có 8 workers:

```text
consumer_sustainable_rate = 8 × 100 = 800 msg/s

producer_avg_rate = 1,200 msg/s
backlog_growth = 400 msg/s

Muốn rút backlog 240,000 trong 10 phút:
  required_net_drain = 240,000 / 600 = 400 msg/s
  target_success_rate = 1,200 + 400 = 1,600 msg/s

Cần ~16 workers nếu linear scaling thật,
NHƯNG phải kiểm tra partitions/ordering, RDS/OSS capacity,
RAM/quota, connection pools và retry amplification.
```

Mở 16 workers khi RDS chỉ phục vụ 800 writes/s có thể làm toàn hệ thống tệ hơn. Đo pilot từ 8 → 10 → 12 và kiểm tra **successful ACK**, DB latency, error rate trước khi nhân tiếp.

## 13. Root cause nhóm C: retry storm và poison message

### 13.1. Poison message là gì?

Một message có schema invalid, thiếu trường bắt buộc, business state không cho phép xử lý, payload quá lớn hoặc resource đích không tồn tại vĩnh viễn có thể **fail lặp lại**. Nếu consumer trả failure mọi lần:

- RocketMQ retry đến giới hạn; nếu retention DLQ tắt, có thể discard.
- Kafka có thể liên tục xử lý cùng record nếu ứng dụng không commit/skip với recovery strategy.
- SMQ trở lại visible sau visibility timeout, tiêu tốn nhiều receive/delete attempts.

**Không giải quyết poison message bằng tăng retry vô hạn.** Phân loại lỗi:

| Loại | Ví dụ | Chiến lược |
| --- | --- | --- |
| **Transient** | RDS failover, OSS 503, HTTP 429 tạm | Retry có backoff/jitter, giới hạn total attempts/deadline |
| **Capacity/throttling** | DB pool full, broker receive quota | Giảm fetch/concurrency, backpressure; không lấy retry làm rate limiter |
| **Permanent** | Schema version không hỗ trợ, invalid business ID | Quarantine/DLQ có retention, alert owner, sửa/republish có kiểm soát |
| **Unknown** | Exception mới sau deploy | Giữ evidence, hạn chế blast radius, điều tra trước khi skip |
| **Non-idempotent side effect** | Payment timeout có thể đã charge | Tra status theo idempotency key trước khi retry |

### 13.2. DLQ không phải thùng rác

Một DLQ/quarantine tốt phải có:

- Source topic/group, `message_id`, `business_event_id`, event type/schema version, failure code.
- First/last failure UTC, attempts, trace ID, source payload checksum (không phát tán PII).
- TTL/retention và quyền truy cập theo RAM/ACL, audit.
- **Replay tool giới hạn tốc độ**, cho phép xem/approve từng batch, idempotency key và dry run.
- Chứng cứ sau replay: data invariants và event ledger, không chỉ “DLQ về 0”.

Không replay cả DLQ trước khi đã sửa bug code/schema. Nếu một record lỗi gây block FIFO, phải có quyết định nghiệp vụ riêng về **bỏ qua, compensate, quarantine rồi tiếp tục** mà vẫn giữ ordering semantics.

### 13.3. Retry amplification

Nếu user request publish lại 3 lần và consumer xử lý lại 5 lần, business handler có thể được gọi tới **15 lần** cho một nghiệp vụ nếu không có dedupe. Giảm retry không loại bỏ trùng hoàn toàn; **idempotency là tuyến phòng thủ bắt buộc**.

## 14. Root cause nhóm D: mất ACK, commit sai thứ tự và timeout

### 14.1. Ba cửa sổ thời gian nguy hiểm

```mermaid
sequenceDiagram
  participant MQ as Broker
  participant C as Consumer
  participant DB as RDS
  MQ->>C: Deliver event E1
  C->>DB: BEGIN + dedupe + business writes
  DB-->>C: COMMIT successful
  Note over C,MQ: Consumer crashes before ACK
  MQ->>C: Redeliver E1
  C->>DB: Check unique ledger, no-op if already committed
  DB-->>C: Already processed
  C->>MQ: ACK/commit progress
```

- **ACK trước DB commit:** broker đánh dấu hoàn tất nhưng DB fail → mất tác động nghiệp vụ.
- **DB commit trước ACK:** nếu ACK fail, broker giao lại → **at-least-once**, an toàn nếu handler idempotent.
- **External call không có transaction chung:** charge/payment/email có thể hoàn tất rồi consumer crash → chỉ dùng DB ledger chưa đủ nếu external side effect không có idempotency/status check.

### 14.2. Tránh false success

Consumer không được trả `SUCCESS`/ACK/delete message chỉ vì đã gọi downstream API mà không biết kết quả. Nếu downstream timeout, cần hỏi trạng thái từ business ID hoặc ghi **pending reconciliation** bền vững trước khi xác nhận broker. Có thể ACK sau khi đưa một work item vào **internal durable outbox/inbox** có cơ chế retry bảo đảm, nhưng không ACK khi chỉ lưu trong heap.

### 14.3. Kafka commit theo partition

Nếu xử lý batch records theo nhiều threads, **không commit offset N+1** khi record offset nhỏ hơn vẫn chưa hoàn tất trên cùng partition. Nếu commit vượt qua record chưa được xử lý rồi process crash, record đó có thể bị bỏ qua khi restart. Dùng **per-partition completion tracking**, serial execution theo partition hoặc thư viện có commit semantics đáng tin.

## 15. Idempotent consumer với RDS MySQL: thiết kế chống side effect trùng

### 15.1. Dedupe key phải bền vững và đúng phạm vi

**Ưu tiên** business event ID do producer tạo **một lần cho một sự kiện nghiệp vụ**, giữ nguyên qua retries. Không dùng attempt ID hoặc trace ID của mỗi request làm dedupe key.

Khóa có thể gồm `consumer_name + business_event_id`, vì một event có thể cần được xử lý độc lập bởi các group `billing` và `shipping`. Đồng thời có unique business key như `shipment.order_id` để bảo vệ khỏi producer phát **hai event IDs cho cùng một đơn**.

### 15.2. Ví dụ schema SQL

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE shipments (
    shipment_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    order_id VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_shipments_order_id (order_id)
) ENGINE=InnoDB;

CREATE TABLE outbox_events (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(128) NOT NULL,
    type VARCHAR(120) NOT NULL,
    payload_json JSON NOT NULL,
    published_at TIMESTAMP(3) NULL,
    UNIQUE KEY uk_outbox_event_id (event_id)
) ENGINE=InnoDB;
```

Schema giả định mỗi đơn chỉ tạo một shipment logic; hệ thống có split shipments cần một **unique business key cụ thể hơn**. `processed_events` phải có retention/archival **ít nhất bằng khoảng thời gian có thể redeliver/replay**, hoặc dùng dedupe ledger bền hơn. Nếu xóa ledger quá sớm, event cũ từ DLQ replay có thể gây side effect lần hai.

### 15.3. Transaction thực hiện dedupe và business writes cùng nhau

Pseudocode:

```text
handle(event):
  validate schemaVersion, eventId, businessKey
  begin MySQL transaction
    INSERT INTO processed_events(consumer, eventId)
      # unique violation => another committed processing exists
    INSERT shipment/order state with unique business key
    INSERT outbox event with deterministic id
  commit MySQL transaction

  only after COMMIT:
    ACK RocketMQ / commit Kafka offset / Delete SMQ message

if unique violation:
  rollback current transaction
  verify processed_events for this same consumer/event ID is committed
  ACK as safe duplicate; do not create business side effects

if DB timeout / transient error:
  do not ACK, retry later with backoff

if permanent invalid event:
  persist in durable quarantine with audit & replay owner
  then ACK only if quarantine policy guarantees no lost business work
```

**Tính nguyên tử chỉ bao gồm các ghi trong cùng một giao dịch InnoDB**. Không gọi OSS/payment trực tiếp **trong DB transaction và cho rằng nó được rollback cùng DB**. Dùng outbox dispatcher với idempotency key ở hệ thống ngoài.

### 15.4. Spring Boot Java: TransactionTemplate + ledger

Đây là khung mã minh họa, dùng `NamedParameterJdbcTemplate/JdbcTemplate`, Spring transaction manager và DAO đã cấu hình. Trong thực tế cần thêm mapping, validation, error classification và tests cho đúng engine/SDK:

```java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class FulfillmentHandler {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate transaction;

    public FulfillmentHandler(JdbcTemplate jdbc,
                              TransactionTemplate transaction) {
        this.jdbc = jdbc;
        this.transaction = transaction;
    }

    public record OrderCreated(String eventId, String orderId) {}

    public void handle(OrderCreated e) {
        requireValid(e);
        try {
            transaction.executeWithoutResult(status -> {
                jdbc.update("""
                    INSERT INTO processed_events(consumer_name, event_id)
                    VALUES (?, ?)
                    """, "fulfillment", e.eventId());

                jdbc.update("""
                    INSERT INTO shipments(order_id, status)
                    VALUES (?, 'REQUESTED')
                    """, e.orderId());

                jdbc.update("""
                    INSERT INTO outbox_events(event_id, type, payload_json)
                    VALUES (?, 'shipment.requested', JSON_OBJECT('orderId', ?))
                    """, "shipment:" + e.orderId(), e.orderId());
            });
        } catch (DuplicateKeyException duplicate) {
            // Không mặc định mọi duplicate key là "đã xử lý".
            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM processed_events
                WHERE consumer_name = ? AND event_id = ?
                """, Integer.class, "fulfillment", e.eventId());
            if (count == null || count != 1) {
                throw duplicate; // lỗi ở shipment/outbox -> cần điều tra
            }
        }
    }

    private void requireValid(OrderCreated e) {
        if (e == null || e.eventId() == null || e.eventId().isBlank()
            || e.orderId() == null || e.orderId().isBlank()) {
            throw new IllegalArgumentException("Invalid event identity");
        }
    }
}
```

**Tính chất đoạn mã:**

- Transaction rollback toàn bộ nếu một lệnh insert lỗi trước commit; một message replay có thể phát hiện ledger đã commit và không ghi trùng.
- `DuplicateKeyException` có thể do một unique business key khác, vì thế phải **kiểm tra ledger đã commit** mới coi là duplicate an toàn; với lỗi khác thì retry/quarantine.
- Nếu DB transaction đã commit nhưng ACK broker lỗi, lần redelivery sau chỉ thấy ledger và có thể ACK.
- Outbox dispatcher gửi `shipment.requested` riêng; có thể publish trùng khi broker ACK mất, consumer tiếp theo vẫn cần idempotency.
- Trên tải cao phải tối ưu index, lịch sử ledger, deadlock retry và batch size; ví dụ **không chứng minh external exactly-once**.
- Cần đảm bảo event schema version, event signature/authorization, payload size và business state trước khi ghi; tránh log payload chứa PII.

## 16. Ví dụ listener logic cho RocketMQ 5.x và Kafka

### 16.1. RocketMQ PushConsumer: ACK chỉ sau transaction

Pseudocode listener (giữ độc lập version SDK cụ thể):

```java
MessageListener listener = message -> {
    try {
        // Chuyển message thành OrderCreated đã được validate.
        OrderCreated event = deserializeAndValidate(message);
        handler.handle(event);  // COMMIT RDS trước khi return
        return ConsumeResult.SUCCESS;
    } catch (RetryableProcessingException ex) {
        logSafeFailure(ex);
        return ConsumeResult.FAILURE;
    } catch (Exception ex) {
        // Permanent error: chuyển vào quarantine bền vững nếu policy có.
        // Nếu chưa quarantine an toàn thì không trả SUCCESS.
        logSafeFailure(ex);
        return ConsumeResult.FAILURE;
    }
};
```

Đây là **fragment minh họa**: `OrderCreated`/`deserializeAndValidate`/`logSafeFailure` là các thành phần ứng dụng cần tự khai báo; `MessageListener`/`ConsumeResult` dùng tên interface theo RocketMQ 5.x PushConsumer, import/SDK version phải theo project thực tế. Với **SimpleConsumer**, không dùng `ConsumeResult` mà gọi `AckMessage` sau khi `handler.handle` hoàn tất.

**Quan trọng:** lỗi permanent cứ trả FAILURE sẽ bị retry tới DLQ/discard theo group policy; cần cấu hình **Retain Dead-letter Messages** trước và có alert, không dùng nó làm chiến lược chính cho invalid event đã biết.

### 16.2. Kafka manual commit: xử lý xong rồi mới commit

Đây là **cấu trúc khái niệm** của consumer đồng bộ; các dependency/identity/topic name cần cấu hình thực, và chưa có recovery cho tất cả exception:

```java
// org.apache.kafka.clients.consumer.KafkaConsumer/ConsumerRecord...
Properties props = new Properties();
props.put("bootstrap.servers", "<approved-broker-endpoint>");
props.put("group.id", "fulfillment-workers");
props.put("enable.auto.commit", "false");
props.put("max.poll.records", "50");
// Bổ sung key/value deserializer, TLS/SASL bằng secret manager,
// request/session/poll timeouts phù hợp phiên bản broker.

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("order-created"));
    while (running) {
        ConsumerRecords<String, String> batch =
            consumer.poll(Duration.ofSeconds(1));

        for (ConsumerRecord<String, String> record : batch) {
            handler.handle(parseAndValidate(record.value())); // DB COMMIT
            TopicPartition tp =
                new TopicPartition(record.topic(), record.partition());
            consumer.commitSync(Map.of(
                tp, new OffsetAndMetadata(record.offset() + 1)
            ));
        }
    }
}
```

**Không xem đoạn này là code hoàn chỉnh:** cần imports, deserializers, error handling, rebalance listener, shutdown và observability. Commit mỗi record giảm throughput; trong production có thể commit batch **nhưng chỉ tới offset liên tiếp cao nhất đã hoàn tất theo partition**. `commitSync` fail có thể khiến record được giao lại, vì vậy handler phải idempotent.

**Không commit offset trong `finally`** nếu handler lỗi, và không bật auto-commit mà vẫn giả định offset phản ánh DB commit.

### 16.3. SMQ delete message sau xử lý

```text
msg, receiptHandle = ReceiveMessage(queue)

try:
    validate and commit business transaction
    DeleteMessage(queue, currentReceiptHandle)
except transient:
    if time_remaining_is_short:
        ChangeMessageVisibility(currentReceiptHandle, approved_duration)
    log failure, leave message for redelivery

# ReceiptHandle từ lần Receive trước có thể đã hết hạn
# hoặc không còn hợp lệ; không xóa message bằng handle cũ.
```

Đây là pseudocode, không phải API literal của một SDK Java cụ thể. Với job quá thời hạn visibility, consumer cũ có thể vẫn đang ghi DB khi consumer khác nhận lại; idempotency luôn cần thiết.

## 17. Khôi phục backlog: cải thiện μ mà không tạo thêm lỗi

### 17.1. Trình tự phục hồi

1. **Xác nhận root cause và lỗi nghiệp vụ trùng**; nếu còn duplicate side effects, containment trước.
2. **Khôi phục dependency**: xử lý RDS slow query/pool/locks, OSS 5xx, HTTP timeout, RAM/ACL, network/VPC.
3. **Cố định code version**: rollback bản worker lỗi hoặc deploy hotfix idempotency qua CI/CD, có canary.
4. **Đo capacity**: partition/MessageGroup count, node CPU/heap, broker throttle, downstream QPS.
5. **Tăng concurrency từng bước** trong giới hạn (ví dụ 8 → 10 → 12) và đo successful ACK, error rate, age.
6. **Giảm producer rate có kiểm soát** nếu business contract cho phép; không mất event order/payment.
7. **Quarantine poison messages** theo policy có retention, audit và plan replay.
8. **Theo dõi backlog drain**: số lượng và tuổi oldest phải giảm đều, DLQ không tăng bất thường.
9. **Reconcile hậu quả nghiệp vụ**: duplicate shipment, invoice, payment, email đã gửi.
10. **Đóng incident** khi data integrity và business latency đạt SLO, không chỉ lag gần 0.

### 17.2. Sơ đồ an toàn khi scale

```mermaid
flowchart TD
    DET["Đã xác định broker/topic/group và lỗi"] --> FIX{"Dependency/code đang lỗi?"}
    FIX -->|Yes| REPAIR["Fix dependency, idempotency, retry"]
    FIX -->|No| CAP["Capacity analysis"]
    REPAIR --> CAP
    CAP --> LIMIT{"Đủ partitions/queue groups và downstream headroom?"}
    LIMIT -->|No| DESIGN["Tối ưu bottleneck, chia tải theo kiến trúc"]
    LIMIT -->|Yes| SCALE["Canary scale, bounded concurrency"]
    DESIGN --> MEASURE["Measure ACK rate, age, errors"]
    SCALE --> MEASURE
    MEASURE --> PASS{"Age giảm, DLQ ổn, business safe?"}
    PASS -->|No| STOP["Stop scale, rollback and investigate"]
    PASS -->|Yes| MORE["Theo dõi đến khi backlog hết"]
```

**Bảo vệ consumer stateful/ordered:** giảm/scale số consumers gây Kafka rebalance hoặc RocketMQ FIFO reassignment; việc này có thể tăng redelivery tạm thời. Xem business invariants và không scale liên tục theo alert jitter.

### 17.3. Tăng limits có thể tạo hại

- Kafka `max.poll.records` quá lớn làm poll lâu, rebalance tăng.
- RocketMQ PushConsumer concurrency lớn trong khi RDS pool nhỏ → retries mạnh hơn.
- SMQ tăng nhiều receive clients nhưng visibility ngắn → nhiều overlap.
- Retry interval giảm để “xử lý nhanh” tạo retry storm khi dependency outage.
- HPA dựa vào CPU nhưng CPU thấp do chờ IO → không scale dù lag tăng.
- HPA dựa vào lag mà không có max replica/downstream guardrail → bão connection DB.

## 18. Offset reset, replay và DLQ: thao tác nguy cơ mất dữ liệu

### 18.1. Ma trận quyết định

| Hành động | Kết quả | Nguy cơ | Chính sách |
| --- | --- | --- | --- |
| Kafka reset offset tới `latest` | Bỏ qua backlog đang giữ | **Mất xử lý message cũ**, có thể mất đơn/payment | Chỉ khi business owner chấp nhận bỏ dữ liệu, có backup/export và ticket |
| Kafka reset offset về quá khứ | Replay nhiều record | Duplicate side effects | Phải có idempotency/replay plan và stop group trước reset |
| Xóa queue/topic/DLQ | Bỏ message/chứng cứ | Không thể phục hồi từ broker trong nhiều trường hợp | Không làm để chữa alert |
| RocketMQ đổi retry/DLQ policy | Thay thời gian/lượng retry | Discard, mất ordering, tăng tải | Test theo protocol/edition và review |
| SMQ giảm visibility timeout | Message được giao lại nhanh hơn | Concurrent duplicate processing | Chỉ sau khi đo processing time và có idempotency |
| Bật nhiều consumers | Tăng concurrency tiềm năng | RDS/OSS saturation, rebalance | Tăng dần sau capacity checks |
| Đưa message vào quarantine bền vững | Cho phép tách poison message khỏi luồng chính | Nếu chưa ACK đúng có thể vẫn retry; nếu không lưu đủ sẽ mất dữ liệu | Có schema, retention, audit, replay |
| Tạm dừng producer | Giảm influx | Trễ nghiệp vụ upstream | Cần business approval và đủ persistence |

### 18.2. Quy trình replay có kiểm soát

1. Định nghĩa **phạm vi**: topic/partition/group, event IDs, UTC time window, nguồn DLQ hay broker retention.
2. **Snapshot evidence** và danh sách IDs/checksum; không kéo payload nhạy cảm ra file không bảo vệ.
3. Xác nhận **side effect** đã hoàn tất hay chưa ở RDS/OSS/external providers.
4. Kiểm thử fix code/schema trên staging với một tập message giả/masked.
5. Chạy replay canary rất nhỏ, xem ledger idempotency và business checks.
6. Tăng batch size/rate có giới hạn, không re-trigger downstream overload.
7. Đối chiếu số lượng **đã xử lý mới**, **đã skip do dedupe**, **lỗi** và **chưa rõ**.
8. Lưu audit, không xóa original DLQ trước khi retention/verification hoàn tất.

**Không dùng offset reset như giải pháp mặc định** cho poison message: offset trong Kafka áp dụng **theo partition**, có thể bỏ qua cả các message lành, không phải chỉ một record lỗi.

## 19. Monitoring và cảnh báo: theo age, lag và dữ liệu đúng

### 19.1. Ba nhóm SLI

**Delivery SLI:**

- Produce rate, successful ACK/commit rate, consumer lag/backlog trend.
- Oldest unprocessed age/p95 end-to-end delay, event delivery SLA.
- Retry rate, DLQ count và retention headroom.

**Consumer health:**

- Online consumer count, poll/receive latency, timeout, local buffer/inflight.
- JVM heap/GC, thread pools, CPU, HikariCP active/pending, HTTP/RDS/OSS latency.
- Broker/ACL/RAM errors, network disconnects, Pod restarts/rebalances.

**Business correctness:**

- Số đơn được hoàn thành, số email/hóa đơn phát ra hợp lệ.
- Duplicate side effect count, idempotency suppression count.
- Outbox publishing delay, unprocessed event age, payment reconciliation.
- Lượng message **bị mất do offset skip** phải là 0 trừ khi có phê duyệt.

### 19.2. Ngưỡng cảnh báo minh họa

| SLI | Ngưỡng trong lab | Gợi ý |
| --- | --- | --- |
| Oldest unprocessed age | > 120 giây trong 3 chu kỳ | Tốt hơn cảnh báo chỉ trên số lượng nhỏ |
| Lag growth | > 5.000 message/phút trong 5 phút | Kiểm tra producer burst và μ |
| ACK success rate | < 90% tổng attempts trong 3 phút | Kiểm tra retry/DB errors |
| Consumer online count | 0 quá 60 giây khi có ingress | Broker/identity/deploy incident |
| DLQ count | > 0 với payment/shipping critical flows | Triage poison message và business impact |
| RDS pool pending | > 0 liên tục 60 giây | Bottleneck/downstream overload |
| Duplicate payment/shipment | Bất kỳ vi phạm được xác nhận | Escalate ngay, containment |
| Kafka rebalance | Tăng bất thường so với baseline | Kiểm tra poll/GC/deployment |
| Message retention headroom | Oldest age gần kỳ retention | Ưu tiên bảo vệ dữ liệu trước tối ưu cost |

Tất cả ngưỡng là **ví dụ**, không phải cấu hình Alibaba Cloud mặc định. Với RocketMQ, tài liệu cảnh báo các thống kê backlog có nhiễu; nếu chỉ vài chục messages nhưng time-sensitive, dùng **lag time/age**. Tách alert **số message** và **thời gian chờ**, đồng thời theo dõi **metric missing** như trạng thái mất quan sát.

### 19.3. Structured log mẫu

```json
{
  "timestamp": "2026-11-29T08:15:23Z",
  "service": "fulfillment-worker",
  "environment": "staging",
  "product": "RocketMQ-5x",
  "topic": "order-created",
  "consumer_group": "fulfillment",
  "business_event_id": "evt-example-42",
  "message_id": "broker-message-id-redacted",
  "attempt": 3,
  "trace_id": "sample-trace-id",
  "outcome": "already_processed",
  "db_transaction_committed": true,
  "ack_result": "success",
  "processing_ms": 48,
  "error_code": null
}
```

Không log thẻ thanh toán, access tokens, đầy đủ thông tin khách hoặc connection secrets. Dùng `business_event_id` nhất quán qua produce/consume/replay.

## 20. Chi phí và capacity planning cho recovery

Chi phí backlog và duplicate không chỉ là broker:

- **ApsaraMQ:** instance specification/throughput, message storage/retention, requests và traffic theo edition.
- **ACK/ECS:** tăng Pod/node-hours, instance sizing, HPA/Cluster Autoscaler.
- **RDS:** retry/duplicate writes, IOPS/CPU/connections, query chậm.
- **OSS:** upload/PUT, object versions, API requests và storage.
- **SLS/ARMS/CloudMonitor:** log volume tăng theo retry, trace sampling/retention.
- **External API:** email/SMS, payment provider fees và rủi ro chargeback/khách hàng.
- **Kỹ sư/incident:** on-call, data reconciliation, replay tooling, hậu kiểm.

Nếu backlog tăng vì retry storm, **scale consumers làm tăng chi phí nhưng không làm giảm số business events chưa xử lý**. Mô hình cost phải dùng **message hoàn tất hợp lệ**, không chỉ receive attempts.

```text
cost_per_1m_successful_business_events =
  allocated_messaging_and_processing_cost
  / (completed_valid_business_events / 1,000,000)

retry_amplification =
  total_receive_or_handler_attempts / distinct_business_event_ids

net_drain_rate =
  successful_completed_business_events_per_second
  - new_distinct_business_events_per_second
```

Tách đơn giá theo region, edition và thời điểm, không giả định một mức USD chung. Cấu hình retention/DLQ tăng phí có thể cần thiết để bảo vệ dữ liệu, không được xóa để giảm bill ngay khi incident chưa đóng.

## 21. Bài thực hành xử lý backlog và duplicate an toàn

### 21.1. Lab A — đo và tính backlog

1. Dựng topic/queue **staging riêng** hoặc simulator, producer tạo 120 msg/s, consumer xử lý bền vững 80 msg/s.
2. Trong 5 phút, tính backlog lý thuyết `(120−80)×300 = 12.000` message.
3. Đo thực tế ingress, ACK success, ready/inflight, oldest age và giải thích sai khác.
4. Tăng successful throughput lên 160 msg/s sau khi kiểm tra DB capacity, tính thời gian drain dự kiến.
5. Ghi dashboard và xác nhận backlog **thực** giảm, không chỉ số receive tăng.

### 21.2. Lab B — tạo redelivery nhưng không gây tác động trùng

1. Tạo `processed_events`/`shipments`/`outbox_events` trên **RDS MySQL staging hoặc Testcontainers MySQL** với schema mục 15.
2. Phát một `order.created` có `event_id=evt-101`, `order_id=ORD-101`.
3. Mô phỏng crash/ACK failure **sau khi DB commit** nhưng trước khi broker nhận ACK.
4. Cho broker hoặc test harness deliver lại cùng event.
5. Xác nhận có **hai attempts** nhưng chỉ **một shipment** và **một outbox event**.
6. Gửi lại **event ID mới nhưng cùng order ID** để kiểm tra unique business key; handler phải xử lý/chẩn đoán theo business policy, không tạo shipment thứ hai.

### 21.3. Lab C — timeout/rebalance/visibility

Chọn một nhánh phù hợp công cụ:

- **RocketMQ 5.x SimpleConsumer:** ở test-only group, đặt `InvisibleDuration` ngắn hơn xử lý rồi quan sát redelivery; tiếp đó thay bằng giá trị phù hợp/`ChangeInvisibleDuration` trước expiry. Không thực hiện khi handler có external side effect thật.
- **Kafka:** giảm `max.poll.records` hoặc mô phỏng long processing trong test group để quan sát poll interval/rebalance; xem committed offset trước và sau crash. Không reset offset production.
- **SMQ:** tạo message giả, nhận nhưng chưa delete và quan sát sau visibility timeout; nhận lại cho thấy receipt handle mới. Dùng `ChangeMessageVisibility` trong lab để kiểm tra extension.
- **Không có cloud account:** dùng simulator/test harness với các trạng thái `ready/inflight/ack/redelivery` và ghi rõ đây là mô phỏng.

### 21.4. Lab D — poison message và DLQ

1. Gửi event schema thiếu trường bắt buộc vào queue test.
2. Xem handler phân loại `permanent` và không retry HTTP/DB vô hạn.
3. Kiểm tra retry policy và **DLQ retention đã bật** ở môi trường/edition tương ứng.
4. Đưa event vào quarantine bền vững, lưu metadata/replay ID, không log payload PII.
5. Sửa consumer schema test, replay một message đã được duyệt, kiểm tra ledger và invariants.
6. Không xóa queue, DLQ hay reset offset để kết thúc lab.

### 21.5. Lab E — báo cáo incident

Mẫu:

```yaml
incident: INC-LAB-MQ-010
product: "RocketMQ-5x-or-Kafka-or-SMQ"
environment: staging
topic_or_queue: "<actual-topic-or-queue>"
consumer_group: "<actual-group>"
hypothesis: "DB timeout reduced successful ACK rate"
baseline:
  produce_rate_msg_s: 120
  successful_ack_rate_msg_s: 120
during_fault:
  produce_rate_msg_s: 120
  successful_ack_rate_msg_s: 80
  estimated_backlog_growth_msg_s: 40
action:
  - "Fix DB bottleneck"
  - "Canary scale after capacity check"
data_integrity:
  duplicate_business_side_effects: 0
  replay_checked: true
results:
  backlog_trend: "decreasing after fix"
  oldest_age_trend: "decreasing after fix"
status: "example-only-not-measured"
```

**Tiêu chí đạt:** người học diễn giải được backlog và redelivery theo **đúng loại broker**, chứng minh producer rate và successful ACK khác nhau, phát hiện ít nhất một bottleneck, mô phỏng ACK thất bại sau DB commit và **không tạo shipment trùng**, có replay/quarantine an toàn, không gây data loss do reset offset.

## 22. Checklist vận hành và câu hỏi ôn tập

### 22.1. Checklist ứng cứu

- [ ] Đúng **region, instance, topic/queue, consumer group, environment**.
- [ ] Đã đo **produce rate, successful ACK rate, lag/age, inflight, retry và DLQ**.
- [ ] Xác minh group online, phiên bản SDK/app, code release và thời điểm thay đổi.
- [ ] Đọc logs/traces theo `business_event_id`, đối chiếu broker message ID.
- [ ] Phân biệt producer duplicate, broker redelivery và business side effect trùng.
- [ ] Xác nhận DB/OSS/API bottleneck, HikariCP/GC/CPU và các quota.
- [ ] Kiểm tra Kafka `max.poll.interval.ms`/commit, RocketMQ retry/invisible, SMQ visibility/receipt.
- [ ] Chưa xóa queue/DLQ, chưa reset offsets, chưa tăng max consumers bừa bãi.
- [ ] Dedupe ledger và unique business constraints hoạt động, external idempotency/compensation có kế hoạch.
- [ ] Có backoff, quarantine/replay, DLQ retention được bật theo nhu cầu và audit.
- [ ] Recovery đo bằng **successful events + oldest age + business correctness**, không chỉ delivery attempts.
- [ ] Có cảnh báo backlog gần retention và duplicate business side effects.
- [ ] Có report root cause, rollback plan, action items và người chịu trách nhiệm.

### 22.2. Câu hỏi ôn tập

1. Backlog tăng có thể xảy ra dù số `ReceiveMessage` tăng không? Vì sao?
2. Tại sao RocketMQ `ConsumerLag` cần phân biệt ready và inflight?
3. Với Kafka, khác biệt giữa fetched offset và committed offset là gì?
4. Vì sao auto-commit Kafka trước khi DB transaction hoàn tất có nguy cơ mất nghiệp vụ?
5. Kafka rebalance xảy ra sau `max.poll.interval.ms` bị vượt tạo duplicate như thế nào?
6. MNS receipt handle thay đổi qua những lần nhận ảnh hưởng tới delete ra sao?
7. RocketMQ SimpleConsumer cần thay visibility khi nào, PushConsumer ACK bằng cách gì?
8. Vì sao một `message_id` có thể được giao nhiều lần mà chỉ nên tạo một shipment?
9. Dedupe bằng broker message ID có đủ chống producer phát hai message cho cùng business event không?
10. Khi consumer ACK fail sau DB commit, phải thiết kế handler thế nào?
11. Khi nào tăng replicas không giúp giảm backlog và còn làm tăng sự cố?
12. Vì sao reset Kafka offset về latest có thể gây mất đơn hàng?
13. Poison message khác lỗi RDS failover tạm thời ở retry policy ra sao?
14. Vì sao DLQ retention phải được kiểm tra thay vì giả định luôn bật?
15. Làm thế nào chứng minh recovery hoàn tất khi dashboard lag đã về 0 nhưng payment vẫn sai?
16. Với 240.000 backlog, λ=1.000 msg/s và μ=1.600 msg/s, thời gian drain lý thuyết là bao lâu?
17. Oldest-message age khác message count khi xây SLO như thế nào?
18. Cần những chỉ số nào để tính chi phí trên **một triệu business events hoàn tất**?

## 23. Tài liệu tham khảo chính thức

- [ApsaraMQ for RocketMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types): PushConsumer, SimpleConsumer, acknowledgment và timeout.
- [ApsaraMQ for RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries): retry states, InvisibleDuration, policy theo group, DLQ và discard.
- [ApsaraMQ for RocketMQ 5.x — Message monitoring and alerts](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting): `ConsumerLag`, retry/throughput và CloudMonitor.
- [ApsaraMQ for RocketMQ 5.x — Dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards): ready + inflight, oldest latency và backlog semantics.
- [ApsaraMQ for RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces): delivery attempts, ACK/failure/no response.
- [ApsaraMQ for RocketMQ 5.x — Troubleshooting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/troubleshooting): ordered queue kẹt và nguyên nhân client-side.
- [ApsaraMQ for RocketMQ 5.x — Alert rules for accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/configure-the-monitoring-and-alerting-feature-for-risk-warning): xây cảnh báo message count và lag time.
- [ApsaraMQ for Kafka — Message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking): công thức backlog/offset, nguyên nhân và xử lý.
- [ApsaraMQ for Kafka — Consumer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/best-practices-for-consumers): poll loop, partitions, throughput và lỗi.
- [ApsaraMQ for Kafka — Client parameter rules](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters): auto-commit, poll intervals, fetch/offset.
- [ApsaraMQ for Kafka — Rebalance details](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-rebalance-details): lý do và tần suất rebalance.
- [ApsaraMQ for Kafka — Reset consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/reset-consumer-offsets): yêu cầu ngừng consumers và rủi ro skip/replay.
- [ApsaraMQ for Kafka — CloudMonitor](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting): `message_accumulation` và consumer metrics theo instance.
- [Simple Message Queue — Queue model](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue): at-least-once, long polling, visibility.
- [Simple Message Queue — ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility): sửa visibility trước timeout.
- [Simple Message Queue — Message trace](https://www.alibabacloud.com/help/en/mns/user-guide/message-track): Receive/Delete/ReceiptHandle và retry evidence.
- [Simple Message Queue — CloudMonitor metrics](https://www.alibabacloud.com/help/en/mns/user-guide/cloudmonitor-metrics): visible/invisible/delayed metrics.
- [Simple Message Queue — GetQueueAttributes](https://www.alibabacloud.com/help/en/mns/developer-reference/api-mns-open-2022-01-19-getqueueattributes): thay đổi dữ liệu fields cũ, khuyến nghị CloudMonitor.

*Bài học cho module `CLOUD_PROVIDERS_ALIBABA`, đối chiếu tài liệu sản phẩm đến **29/11/2026**. Trước khi chỉnh ACK, offset, retry, DLQ, quota hoặc billing trong production phải kiểm tra lại SDK/protocol/edition/region và có phê duyệt; mọi bài lab dùng dữ liệu giả. Bước này chỉ hoàn tất viết nội dung Knowledge, chưa bao gồm vòng Content QA học thuật sau đó.*

