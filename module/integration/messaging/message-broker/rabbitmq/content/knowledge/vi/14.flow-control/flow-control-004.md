# Prefetch khác số luồng xử lý và kích thước hàng đợi nội bộ

**Chương:** Điều tiết tải  
**Phạm vi:** RabbitMQ AMQP 0.9.1, Java client và Spring AMQP; liên hệ với exchange, queue, binding, routing, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, bảo mật và vận hành cụm.

Một nhóm vận hành phát hiện queue `orders.work` có nhiều message chờ. Nhóm tăng `prefetch` từ 1 lên 100 và kỳ vọng hệ thống xử lý đơn hàng nhanh gấp 100 lần. Kết quả thực tế: số message **Unacked** tăng mạnh, nhưng tốc độ cập nhật database gần như không đổi. Một nhóm khác tăng `ThreadPoolTaskExecutor.queueCapacity` lên 10.000 rồi kỳ vọng RabbitMQ gửi nhanh hơn; thay vào đó JVM giữ nhiều công việc chờ, độ trễ cuối tăng và khi pod chết phải xử lý lại nhiều message.

Hai tình huống trên xuất phát từ việc đánh đồng **ba cơ chế khác nhau**:

1. **Prefetch:** giới hạn số delivery đã được RabbitMQ giao nhưng **chưa được consumer xác nhận**.
2. **Số luồng xử lý / concurrency:** số tác vụ business handler **có thể thật sự chạy đồng thời**.
3. **Hàng đợi nội bộ / local buffer:** nơi client/framework/application giữ **các tác vụ đã nhận nhưng chưa được xử lý**, thường nằm trong RAM hoặc trong hàng đợi của executor.

Ba thông số liên quan nhưng **không tương đương**, không mặc định điều khiển nhau, và đều không phải giới hạn tổng số message trong RabbitMQ queue ở broker.

> **Quy tắc nhớ nhanh:** `prefetch=20` không tạo 20 luồng. `threads=20` không bảo đảm có 20 message để xử lý. `executor.queueCapacity=1000` không làm prefetch thành 1000. Muốn điều tiết tải đúng, hãy quan sát cả **Ready, Unacked, active handlers, local queue depth và năng lực downstream**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt RabbitMQ **Ready**, **Unacked**, consumer prefetch, thread concurrency và buffer nội bộ.
2. Giải thích `basicQos(n)` ảnh hưởng đến delivery như thế nào và vì sao `prefetch=0` nghĩa là **không giới hạn**, không phải cấm nhận.
3. Biết RabbitMQ thường áp dụng prefetch **theo consumer**, không nhất thiết chia một credit chung cho toàn channel.
4. Phân biệt prefetch với số `@RabbitListener`, `concurrentConsumers`, `consumersPerQueue`, thread pool size và `queueCapacity`.
5. Mô tả cách `SimpleMessageListenerContainer` (SMLC) và `DirectMessageListenerContainer` (DMLC) sử dụng thread/hàng đợi khác nhau.
6. Dự báo upper bound của số message Unacked và chi phí RAM khi tăng consumer count hoặc prefetch.
7. Nhận ra tác hại của **ACK ngay khi đẩy message vào executor** thay vì ACK sau khi business commit.
8. Viết Java AMQP 0.9.1 lab cho ba cấu hình `prefetch/concurrency` và kiểm tra số message Ready/Unacked thực tế.
9. Sử dụng Spring AMQP với manual hoặc container-managed acknowledgement, bounded executor và retry có kiểm soát.
10. Thiết kế backpressure từ consumer tới publisher/outbox mà không biến queue hoặc thread pool thành bộ đệm vô hạn.

## 2. Bản đồ các tầng chờ: không phải mọi thứ đều là “queue”

Một ứng dụng thực tế có nhiều vị trí chứa công việc:

```mermaid
flowchart LR
    P["Publisher / Outbox relay"] --> X{"Exchange"}
    X --> R[("RabbitMQ queue<br/>Ready")]
    R --> U["Broker giao delivery<br/>Unacked"]
    U --> CD["Java client dispatch<br/>executor"]
    CD --> I["Spring SMLC internal<br/>handoff queue (nếu dùng)"]
    I --> A["Application handler<br/>đang chạy"]
    CD --> W["Tùy thiết kế:<br/>executor work queue"]
    W --> A
    A --> DB[("Database / API")]

    A -.->|"ACK sau commit"| U
```

Sơ đồ là **mô hình các tầng có thể có**, không phải mọi ứng dụng đều đi qua tất cả. Trong Java client thuần, callback có thể xử lý trực tiếp hoặc chuyển việc cho executor. Trong Spring DMLC, listener chạy trực tiếp trên Java client thread nên **không có tầng handoff kiểu SMLC**.

| Vị trí | Chủ sở hữu | Chứa gì? | Tín hiệu quan sát |
|---|---|---|---|
| **Broker Ready** | RabbitMQ queue | Message chưa giao cho consumer | `messages_ready` |
| **Broker Unacked** | RabbitMQ/channels | Message đã giao nhưng chưa ACK/NACK/reject | `messages_unacknowledged` |
| **Java client dispatch** | Java client | Các callback/delivery đang chờ hoặc được chạy | Executor metrics, thread dump, client diagnostics |
| **SMLC internal queue** | Spring SMLC | Bàn giao delivery từ client thread sang consumer thread | Thread state, listener latency, container metrics; không đồng nhất với broker Ready |
| **Application executor queue** | Ứng dụng | Task `Runnable/Callable` chờ worker | `executor.getQueue().size()`, rejected task count |
| **Business active** | Worker threads | Handler đang dùng CPU/DB/API | Active count, latency, DB pool, thread metrics |
| **Outbox backlog** | Database / nguồn bền | Event chưa publish/confirm | Outbox count, oldest age, relay throughput |

**Một message Unacked có thể đang thực thi hoặc đang chờ ở local buffer.** Vì vậy tổng số Unacked và số thread đang bận **không bằng nhau**. Tương tự, số message Ready trên broker không cho biết executor đang chứa bao nhiêu task.

### 2.1. Ba câu hỏi phải đặt riêng

- **Broker được phép giao trước bao nhiêu delivery?** → `prefetch`.
- **Ứng dụng có thể hoàn thành bao nhiêu handler đồng thời?** → số consumer/threads và năng lực downstream.
- **Một delivery đã nhận sẽ nằm chờ ở đâu, tối đa bao nhiêu, khi đầy thì làm gì?** → client/framework buffering và bounded executor.

Thay đổi một câu trả lời **không tự động thay đổi** hai câu còn lại.

## 3. Prefetch: giới hạn delivery chưa xác nhận, không phải số worker

RabbitMQ dùng `basic.qos` để xác định số lượng delivery Unacked mà broker có thể giao trước cho consumer dùng manual acknowledgement.

```java
Channel channel = connection.createChannel();

// 10 delivery chưa ACK tối đa theo consumer.
channel.basicQos(10);

channel.basicConsume(
        "orders.work",
        false, // autoAck=false
        deliverCallback,
        cancelCallback);
```

Theo tài liệu [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), RabbitMQ áp dụng `basicQos(10)` **theo từng consumer** được đăng ký sau cấu hình, thay vì hiểu là luôn có một giới hạn 10 message chia chung cho tất cả consumer trên channel theo cách diễn giải chặt của AMQP 0.9.1.

### 3.1. Prefetch là “credit” theo số delivery

Giả sử consumer có `prefetch=3`:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Consumer (prefetch=3)
    Q->>C: D1
    Q->>C: D2
    Q->>C: D3
    Note over Q,C: Có 3 delivery Unacked; hết credit
    Q--xC: D4 không được giao thêm
    C->>Q: basicAck(D1, multiple=false)
    Note over Q,C: Đã giải phóng 1 slot
    Q->>C: D4
```

Prefetch không yêu cầu consumer xử lý D1, D2 và D3 **đồng thời**. Một callback có thể xử lý tuần tự, trong khi những delivery khác đã được giao và được tính Unacked.

### 3.2. Prefetch=1

Ưu điểm:

- Consumer chưa ACK D1 không nhận thêm D2.
- Worker chậm khó giữ quá nhiều message đang chờ.
- Dễ hiểu khi xử lý từng task/transaction.
- Ít delivery cần redeliver khi worker chết.

Nhược điểm:

- Với handler rất nhanh và network RTT đáng kể, broker phải chờ ACK để cấp delivery tiếp → có thể giảm throughput.
- Không thể tận dụng nhiều task xử lý song song **bên trong cùng một consumer** nếu chỉ có một delivery Unacked.

**Prefetch=1 không có nghĩa toàn ứng dụng chỉ được xử lý một message**, nếu có nhiều consumer/channel/pod.

### 3.3. Prefetch=20

Ưu điểm:

- Broker có thể gửi thêm message trong khi consumer đang bận.
- Giảm thời gian nhàn rỗi giữa các lần delivery đối với handler nhanh.
- Hữu ích cho batch hoặc processing pipeline có đủ concurrency.

Nhược điểm:

- Một consumer chậm có thể **giữ trước nhiều message Unacked**, khiến consumer khác còn rảnh khó lấy phần việc ấy.
- Số message đã nhận nhưng chưa xử lý và yêu cầu bộ nhớ tăng.
- Khi channel đóng, một lượng delivery lớn hơn có thể redeliver.
- Nếu local queue và downstream đã nghẽn, tăng prefetch chỉ làm backlog chuyển từ broker Ready sang client Unacked.

### 3.4. Prefetch=0

```java
channel.basicQos(0);
```

Trong RabbitMQ, **0 là không đặt giới hạn prefetch** cho consumer. Nó **không phải** “không giao message nào”.

Với consumer xử lý chậm, thiếu giới hạn khiến nhiều delivery Unacked tích lũy; buffer và memory phía client có thể tăng lớn. Trừ khi workload được kiểm soát bằng cơ chế khác và đã đo kỹ, không chọn `0` chỉ vì tưởng rằng đó là “thấp nhất”.

### 3.5. Prefetch không chặn publisher

Consumer đạt giới hạn Unacked thì RabbitMQ **tạm ngừng giao thêm cho consumer ấy**, nhưng producer vẫn có thể tiếp tục publish vào queue.

```text
Producer rate: 500 msg/s
Consumer ACK rate: 100 msg/s
Prefetch per consumer: 10

=> Ready trên broker vẫn có thể tăng khoảng 400 msg/s.
=> Unacked có thể giữ quanh mức 10 khi consumer bận.
=> Prefetch KHÔNG tự giới hạn publish rate hay số message Ready.
```

Muốn giới hạn backlog phía broker cần thêm queue length/bytes policies, producer-side rate limits, outbox relay backpressure và capacity planning. Publisher connection blocked/flow control do memory/disk alarms là cơ chế **khác** với consumer `basic.qos`.

## 4. Phạm vi prefetch: consumer, channel và phiên bản RabbitMQ

### 4.1. Một channel, hai consumer

```java
Channel channel = connection.createChannel();
channel.basicQos(5, false);

channel.basicConsume("queue.A", false, consumerA);
channel.basicConsume("queue.B", false, consumerB);
```

Trong RabbitMQ, hai consumer thường có **năm Unacked riêng cho mỗi consumer**. Tổng số Unacked trên channel có thể lên đến khoảng 10 nếu không có giới hạn kết hợp khác. Vì vậy “channel dùng basicQos(5), chắc chắn toàn channel chỉ có năm delivery” là **kết luận sai** trong cách RabbitMQ áp dụng `global=false`.

### 4.2. Global QoS và RabbitMQ 4.3+

Trong các phiên bản cũ, RabbitMQ còn hỗ trợ prefetch dạng **global/per-channel**:

```java
// Ví dụ lịch sử — KHÔNG dùng làm thiết kế mặc định trên RabbitMQ 4.3+.
channel.basicQos(15, true);
```

**Từ RabbitMQ 4.3, global QoS prefetch đã bị deprecated và bị tắt theo mặc định**. Tài liệu RabbitMQ 4.4 nhấn mạnh dùng **per-consumer prefetch**. Quorum queue **không hỗ trợ global QoS prefetch**; cố sử dụng có thể gây channel error.

Không sao chép những ví dụ `basicQos(n, true)` của RabbitMQ 3.x vào hệ thống 4.3/4.4 mà không kiểm tra version, queue type và feature flags. [Nguồn: Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### 4.3. Một consumer trên một channel dễ vận hành hơn

Mô hình điển hình:

```text
Connection 1
  Channel A → Consumer A → prefetch=5
  Channel B → Consumer B → prefetch=5
  Channel C → Consumer C → prefetch=5

Tổng giới hạn theo consumer ≈ 15 Unacked.
```

Đây là một **upper bound theo credit**, không có nghĩa luôn có 15 message đang chạy CPU. Nếu worker chỉ xử lý từng delivery, có thể chỉ ba handler hoạt động đồng thời.

### 4.4. Client defaults không phải một hằng số bất biến

Nếu ứng dụng không gọi `basicQos`, giới hạn có thể phụ thuộc client/framework/broker config, chẳng hạn cấu hình broker `rabbit.default_consumer_prefetch`. Spring listener containers cũng có giá trị mặc định riêng theo version. Hãy **đặt giá trị mong muốn rõ ràng**, ghi lại version và xác minh trong môi trường đang vận hành.

### 4.5. Prefetch và broker auto-ack

Prefetch giới hạn **Unacked deliveries** khi broker còn chờ acknowledgement. Khi dùng broker autoAck, delivery không được giữ để chờ manual ACK theo cách này; vì vậy prefetch không phải công cụ điều tiết tương đương cho mô hình autoAck.

**Spring `acknowledge-mode: auto` khác broker autoAck**: Spring AUTO để container ACK **sau khi listener hoàn tất thành công**, còn broker-level autoAck là một chế độ khác, tương ứng Spring `NONE`.

## 5. Số consumer, số thread và số task thực thi không phải một giá trị

### 5.1. Consumer là một đăng ký AMQP

`basicConsume` đăng ký một consumer với broker. Consumer không phải một Java thread theo định nghĩa giao thức.

Một Java client connection sử dụng **executor** để dispatch callback của các consumer. RabbitMQ Java client đảm bảo các delivery trên **cùng channel** được dispatch theo thứ tự, trong khi các channel khác có thể dispatch song song.

### 5.2. Thread là tài nguyên thực thi

Một business handler có thể:

- Chạy trực tiếp trên consumer callback thread.
- Được Spring SMLC chuyển sang một consumer listener thread.
- Chạy trên RabbitMQ client thread trong Spring DMLC.
- Được ứng dụng đẩy vào `ExecutorService` khác rồi ACK sau khi task hoàn thành.
- Thực thi async I/O với futures/reactive pipelines mà không gắn một thread cố định cho mỗi request.

**Số consumer không tự bằng số thread ứng dụng**, đặc biệt trong DMLC và custom executor setups.

### 5.3. Một consumer, prefetch=10, handler xử lý đồng bộ

```mermaid
flowchart LR
    Q[("Queue Ready")] --> C["Consumer C<br/>prefetch=10"]
    C --> BUF["Đã giao / Unacked<br/>tối đa 10"]
    BUF --> ONE["Một callback<br/>xử lý tuần tự"]
    ONE --> DB[("Database")]
    ONE -.->|"ACK sau commit"| C
```

Nếu callback chỉ thực thi một handler tại một thời điểm, **active business tasks tối đa là một**, bất kể prefetch là 10 hay 100.

### 5.4. Một consumer, prefetch=10, delegate vào worker pool

```mermaid
flowchart LR
    Q[("Broker Ready")] --> C["Consumer prefetch=10"]
    C --> E["Bounded executor queue"]
    E --> W1["Worker 1"]
    E --> W2["Worker 2"]
    W1 --> DB[("Business DB")]
    W2 --> DB
    W1 -.->|"ACK sau commit"| C
    W2 -.->|"ACK sau commit"| C
```

Ở đây:

- **Prefetch=10:** tối đa mười delivery đang chờ broker ACK trong consumer.
- **Worker threads=2:** tối đa hai task chạy business logic trong pool.
- **Executor queueCapacity=6:** tối đa sáu task **chờ trong application executor queue**, không tính hai task đang chạy.
- Ngoài ra còn có các delivery đang trên đường đến client hoặc chưa được enqueue; không thể cộng các upper bounds để suy số message luôn hiện diện ở từng tầng.

**Đặc biệt:** nếu ứng dụng ACK ngay sau `executor.execute(...)`, message **không còn Unacked** dù tác vụ mới nằm trong queue RAM. Prefetch lúc này **không còn giới hạn độ dài backlog nội bộ theo cách bạn kỳ vọng**.

## 6. Ba biến độc lập: P, C và K

Ký hiệu:

- `P`: prefetch mỗi consumer, khi P>0.
- `C`: số consumer cùng một workload/queue, tính trên **tất cả pod/JVM**.
- `T`: số business handlers có thể chạy song song theo worker pool/kiến trúc thực.
- `K`: số **task chờ** tối đa trong application executor queue, nếu có.
- `U`: số broker Unacked trong phạm vi quan sát.
- `A`: số task thật sự đang chạy.
- `W`: số task đã nhận nhưng đang chờ ở client/framework/executor, không tính task đang chạy.

Với manual acknowledgement và per-consumer limit:

\[
U \le C \times P \quad \text{khi } P > 0
\]

Đây là **upper bound lý thuyết theo số slot** nếu các consumer cùng dùng một P và không có các giới hạn chặt hơn; không phải phép đo `U` thực tại.

Với worker pool có sức chứa T:

\[
A \le T
\]

Trong mô hình đơn giản nơi mỗi task tương ứng một delivery chưa ACK và không có hoạt động khác:

\[
U \approx A + W + D
\]

Trong đó D gồm message đã giao nhưng còn trong network/client dispatch hoặc ở giai đoạn chuyển tiếp. Công thức phân rã này là **mô hình quan sát gần đúng**, không phải phương trình kế toán chính xác ở mọi thời điểm vì snapshot broker và application không lấy đồng thời.

**K không xuất hiện trong bất phương trình `U≤C×P`**. K chỉ giới hạn số task **được phép chờ trong executor được cấu hình đó**.

### 6.1. Bảng cấu hình so sánh

| C (consumer) | P (prefetch) | T (thread nghiệp vụ) | K (task chờ) | Upper bound Unacked | Khả năng xử lý đồng thời |
|---:|---:|---:|---:|---:|---|
| 1 | 1 | 1 | 0 | 1 | Tối đa 1 |
| 1 | 20 | 1 | 20 | 20 | Vẫn chỉ 1 |
| 4 | 1 | 4 | 0 | 4 | Tối đa 4 |
| 4 | 10 | 4 | 100 | 40 | Tối đa 4 |
| 4 | 10 | 2 | 6 | 40 | Tối đa 2; cần điều tiết vùng chờ |
| 2 | 0 | 2 | 100 | **Không có giới hạn từ P** | Tối đa 2 |
| 5 | 8 | 3 | 12 | 40 | Tối đa 3 nếu pool là bottleneck |

Bảng là **mô hình tổng quát** giả định worker pool có T luồng dùng chung và handler ACK khi xử lý xong. Nếu SMLC được cấu hình bốn consumer nhưng TaskExecutor không đủ thread để chạy bốn consumer invokers, con số consumer **thực sự active** phải đo lại.

### 6.2. Ví dụ mà “tăng prefetch” không tăng throughput

```text
C = 1 consumer
T = 1 business thread
DB processing time = 100 ms/message

Trường hợp A: P = 1
  1 handler × 10 msg/s ≈ 10 msg/s

Trường hợp B: P = 100
  Vẫn 1 handler × 10 msg/s ≈ 10 msg/s
  Nhưng có thể tới 100 Unacked thay vì 1.
```

Tăng P đôi khi giúp giảm idle gap do latency nhận message, nên con số thực tế có thể cải thiện ít nhiều. Nhưng **không biến một luồng xử lý thành 100 luồng**, và không vượt trần năng lực DB.

### 6.3. Ví dụ mà “tăng threads” cũng không tăng throughput

```text
C = 1
P = 1
T = 16

Chỉ có tối đa 1 delivery outstanding.
=> Dù có 16 worker threads, không thể có 16 delivery
   của consumer này đang xử lý song song.
```

Để tăng song song, phải tăng prefetch hoặc số consumer phù hợp, **và** đảm bảo handler có thể thực sự chạy đồng thời; nếu business logic yêu cầu cùng-key ordering, tăng concurrency có thể làm sai nghiệp vụ.

## 7. Hàng đợi nội bộ có thể nằm ở ba chỗ khác nhau

### 7.1. Java client callback-dispatch executor

Theo [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide), callback của consumer được dispatch qua `ExecutorService` của Java client. Các callback trên cùng channel được dispatch theo thứ tự, nhưng callback ở nhiều channel có thể chạy song song.

Nó **không phải** queue `orders.work` trên broker và cũng **không nhất thiết** là `ThreadPoolTaskExecutor` do ứng dụng khai báo.

### 7.2. Spring SMLC: internal handoff queue

`SimpleMessageListenerContainer` (SMLC) có cấu trúc:

```mermaid
flowchart LR
    RMQ[("RabbitMQ")]
    RMQ --> CLIENT["Java client callback thread"]
    CLIENT --> INTERNAL["SMLC internal handoff queue"]
    INTERNAL --> L["SMLC consumer listener thread"]
    L --> BUSINESS["handle(event)"]
    BUSINESS -.->|"AUTO ACK hoặc MANUAL"| RMQ
```

Đặc điểm quan trọng:

- SMLC dùng **hàng đợi nội bộ** để bàn giao message từ Java client sang consumer thread.
- Một consumer invoker có thread xử lý riêng trong cách tổ chức thông thường.
- `concurrentConsumers` và `maxConcurrentConsumers` chi phối số consumer invokers có thể chạy.
- `taskExecutor` được cấu hình cho SMLC chạy những consumer invokers đó; **queueCapacity của TaskExecutor không phải kích thước của SMLC internal handoff queue theo công thức 1:1**.
- Tăng `TaskExecutor.queueCapacity` có thể khiến nhiều **long-lived consumer-invoker tasks** bị xếp hàng chờ thread thay vì khởi chạy ngay; không đồng nghĩa cho phép message nhận trước nhiều hơn.

Đây là một điểm rất dễ nhầm khi nhìn tên thuộc tính `queueCapacity`.

### 7.3. Spring DMLC: callback chạy trực tiếp trên client thread

`DirectMessageListenerContainer` (DMLC):

```mermaid
flowchart LR
    RMQ[("RabbitMQ")] --> CLIENT["Java client dispatch thread"]
    CLIENT --> LISTENER["@RabbitListener trực tiếp"]
    LISTENER --> DB[("Database")]
    LISTENER -.->|"ACK sau xử lý"| RMQ
```

DMLC **không dùng internal handoff queue kiểu SMLC**. Concurrency được điều chỉnh bằng `consumersPerQueue` và Java client's dispatch executor, không bằng `concurrentConsumers/maxConcurrentConsumers` của SMLC. Trong DMLC, `taskExecutor` của container chủ yếu phục vụ tác vụ monitor, còn listener chạy trên RabbitMQ client thread pool.

Nếu cấu hình Java client executor quá ít threads, các consumer của DMLC có thể chờ lịch dispatch dù bạn tăng `consumersPerQueue`. Cần đọc đúng [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html) và [Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html).

### 7.4. Application executor là một hàng đợi thứ tư do bạn tạo

Ví dụ một listener nhận message rồi gọi:

```java
businessExecutor.execute(() -> processMessage(message));
```

Nếu `businessExecutor` có queue capacity 1000, sẽ có **nhiều nhất 1000 task chờ** theo cấu hình ấy (không tính các task đang thực thi), nhưng broker có nhìn thấy các task ấy là Unacked hay không còn phụ thuộc **lúc bạn ACK**.

Ứng dụng phải định nghĩa chính sách khi executor đầy:

- **Không ACK trước khi task hoàn thành và commit.**
- Có thể dừng nhận công việc mới, hạ concurrency/prefetch, tạm ngắt consumer hoặc dùng nguồn durable.
- Nếu cần trả delivery về broker, dùng nack/requeue có **backoff/circuit breaker**, không tạo vòng lặp nóng.
- Đừng chọn unbounded work queue chỉ để tránh `RejectedExecutionException`.

## 8. Trạng thái Ready và Unacked: đọc đúng số liệu

RabbitMQ Management UI và CLI giúp thấy:

- `messages_ready`: message còn chờ delivery trên broker.
- `messages_unacknowledged`: delivery đã giao nhưng chưa được ACK/NACK/reject.
- `consumers`: số consumer registrations.
- Delivery, redelivery, ACK rates: tốc độ vào/ra khỏi các trạng thái.

### 8.1. Ví dụ hai cấu hình cùng lượng công việc

Giả sử 100 message ở một queue, chưa có consumer xử lý xong.

**Cấu hình A: một consumer, prefetch=1**

```text
Ready    ≈ 99
Unacked  ≈ 1
Active business handlers = 1
```

**Cấu hình B: một consumer, prefetch=20**

```text
Ready    ≈ 80
Unacked  ≈ 20
Active business handlers = 1
Internal/client waiting ≈ một phần số Unacked
```

Nếu throughput vẫn 10 msg/s, cấu hình B **không xử lý nhanh hơn đáng kể**, chỉ chuyển nơi backlog nằm từ broker sang client. Các số là snapshot minh họa khi tất cả deliveries đã được giao tới giới hạn và chưa có ACK, không phải trạng thái bắt buộc của mọi lần chạy.

### 8.2. Vì sao Ready=0 chưa chắc hệ thống đã xong?

Khi prefetch lớn và nhiều consumer, broker có thể giao hết message làm Ready gần 0, trong khi **Unacked rất lớn** và handler đang xử lý/chờ trong memory.

```text
Ready = 0
Unacked = 5000
Active DB transactions = 20

=> Chưa hề hoàn tất 5000 business tasks.
=> Phần lớn công việc có thể đang chờ.
```

Không báo “queue đã drain hết” chỉ từ Ready=0. Cần theo dõi **Ready + Unacked + business commit/ACK rates + outbox/retry/DLQ**.

### 8.3. Vì sao Unacked cao không chứng minh nhiều thread đang chạy?

Unacked là một **trạng thái ở broker**. Message có thể nằm trong SMLC internal queue, application executor queue hoặc network/client dispatch. Một JVM có thể có 200 Unacked nhưng chỉ hai threads đang làm việc thật.

## 9. Chọn prefetch theo độ trễ, tài nguyên và mục tiêu xử lý

### 9.1. Little's law giúp ước lượng concurrency

Với throughput ổn định `λ` (message/giây) và thời gian xử lý trung bình `W` (giây/message):

\[
L \approx \lambda W
\]

Trong đó `L` là số công việc trung bình **đang ở công đoạn đo**. Ví dụ nếu xử lý bền vững 100 msg/s với mỗi handler dùng 0,2 s, hệ thống cần trung bình khoảng **20 task đồng thời đang xử lý** để duy trì throughput đó (nếu các tác vụ cho phép song song).

Đây không có nghĩa phải đặt prefetch đúng 20. Prefetch cần đủ **để nuôi worker**, nhưng không nên lớn đến mức local memory và redelivery exposure mất kiểm soát.

### 9.2. Ước lượng cửa sổ credit

Một cách kiểm tra sơ bộ:

\[
\text{Số Unacked tối đa} \approx C \times P
\]

Với 12 consumer và `prefetch=50`:

```text
12 × 50 = 600 deliveries Unacked tối đa theo prefetch
```

Nếu mỗi payload trung bình 64 KiB, riêng payload của 600 messages tương đương gần **37,5 MiB**, **chưa** tính object overhead, metadata, JSON tree, decompression và bộ nhớ của business tasks. Không cộng trùng payload đã nằm trong cùng delivery khi xuất hiện ở các lớp đệm; thay vào đó hãy đo **JVM heap/RSS** thực tế theo workload.

### 9.3. Prefetch cho handler nhanh và chậm

| Workload | Gợi ý ban đầu để thử nghiệm | Lý do |
|---|---|---|
| Tác vụ CPU nặng, chạy khá lâu | Prefetch thấp, concurrency theo core | Tránh giữ trước quá nhiều message |
| HTTP I/O nhanh, xử lý ngắn | Prefetch vừa, đo RTT và throughput | Giảm idle gap |
| Handler DB transaction dài | Prefetch thấp-vừa, giới hạn DB pool | Tránh nhiều Unacked và lock contention |
| Batch processing rõ ràng | Prefetch đủ cho batch và ACK policy | Nuôi lô nhưng cân đối duplicate exposure |
| Event cần xử lý theo aggregate order | Ít concurrency mỗi shard/SAC | Không phá thứ tự side effects |
| Message kích thước lớn | Prefetch thấp hơn, giới hạn byte/in-flight | Tránh tăng RAM |
| Quorum queue | Kiểm tra QoS limit/behavior theo version | Không giả định global prefetch hoạt động |

Các giá trị **không phải chuẩn cố định**. Cần chạy benchmark với SLO, p95/p99 latency và profile bộ nhớ của ứng dụng.

## 10. Bài lab Java: cùng prefetch nhưng đổi số consumer

Một chương trình Java đầy đủ giúp kiểm chứng: **prefetch cao không tạo thêm business threads**.

### 10.1. Điều kiện thực hành

- JDK 17+, RabbitMQ AMQP 0.9.1 và Java client phù hợp.
- Broker lab ở `localhost:5672`, không có queue consumer bên ngoài.
- Một queue durable có hậu tố ngẫu nhiên cho mỗi lần chạy.
- Publisher gửi **48 messages persistent**, đợi confirms rồi mới đăng ký consumers.
- Mỗi consumer có **một channel riêng**, `autoAck=false` và `basicQos(prefetch)`.
- Handler mô phỏng mất 120 ms, ACK sau khi hoàn thành.
- In **peak active handlers** và số task từng consumer hoàn thành; dùng UI/CLI để quan sát Ready/Unacked.

Nếu cần broker riêng:

```bash
docker run -d --name rabbitmq-prefetch-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Không tạo container nếu cổng đã có broker đang dùng; đổi host ports và cấu hình client khi cần. Credentials minh họa **chỉ dùng lab local**, không dùng production.

Dependency Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Phiên bản là mốc thực hành; dự án thật cần đối chiếu compatibility và dependency management đang sử dụng.

### 10.2. Mã nguồn có thể chạy độc lập

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicIntegerArray;

public final class PrefetchVsConcurrencyLab {
    private static final int COUNT = 48;
    private static final long PROCESS_MS = 120;

    public static void main(String[] args) throws Exception {
        int prefetch = args.length > 0
                ? Integer.parseInt(args[0]) : 1;
        int consumerCount = args.length > 1
                ? Integer.parseInt(args[1]) : 1;

        if (prefetch < 1 || prefetch > 100
                || consumerCount < 1 || consumerCount > 8) {
            throw new IllegalArgumentException(
                    "Lab requires prefetch=1..100, consumers=1..8");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.prefetch."
                + UUID.randomUUID().toString().substring(0, 8);

        AtomicInteger active = new AtomicInteger();
        AtomicInteger peakActive = new AtomicInteger();
        AtomicIntegerArray perConsumer =
                new AtomicIntegerArray(consumerCount);
        CountDownLatch completed = new CountDownLatch(COUNT);

        try (Connection connection =
                     factory.newConnection("prefetch-vs-concurrency");
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel()) {

            admin.queueDeclare(queue, true, false, false, null);

            // Publish trước, không có consumer khi gửi.
            publisher.confirmSelect();
            for (int i = 1; i <= COUNT; i++) {
                String eventId = UUID.randomUUID().toString();

                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2)
                                .build();

                publisher.basicPublish(
                        "",
                        queue,
                        props,
                        ("task-" + i)
                                .getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(10_000);

            System.out.println("Queue: " + queue);
            System.out.println("Prefetch per consumer: " + prefetch);
            System.out.println("Consumers: " + consumerCount);
            System.out.println(
                    "Ready before consumption: "
                    + admin.queueDeclarePassive(queue)
                            .getMessageCount());

            List<Channel> consumerChannels = new ArrayList<>();
            long startedAt = System.nanoTime();

            try {
                for (int i = 0; i < consumerCount; i++) {
                    final int index = i;

                    // Mỗi consumer sở hữu channel riêng.
                    final Channel channel = connection.createChannel();
                    consumerChannels.add(channel);
                    channel.basicQos(prefetch);

                    DeliverCallback callback = (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope()
                                .getDeliveryTag();

                        int now = active.incrementAndGet();
                        peakActive.accumulateAndGet(now, Math::max);

                        try {
                            // Mô phỏng handler tuần tự của consumer.
                            Thread.sleep(PROCESS_MS);

                            // Production phải commit DB + idempotency
                            // trước khi gửi ACK.
                            channel.basicAck(tag, false);
                            perConsumer.incrementAndGet(index);
                            completed.countDown();
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            // Lab: worker không hoàn tất thì requeue.
                            channel.basicNack(tag, false, true);
                        } finally {
                            active.decrementAndGet();
                        }
                    };

                    channel.basicConsume(
                            queue,
                            false, // Manual ACK, không auto-ack
                            callback,
                            consumerTag -> System.err.println(
                                    "Consumer canceled: "
                                            + consumerTag));
                }

                boolean done = completed.await(
                        30, TimeUnit.SECONDS);
                if (!done) {
                    throw new IllegalStateException(
                            "Timed out: completed="
                                    + (COUNT - completed.getCount()));
                }

                double seconds = (System.nanoTime()
                        - startedAt) / 1_000_000_000.0;

                int sum = 0;
                for (int i = 0; i < consumerCount; i++) {
                    int count = perConsumer.get(i);
                    sum += count;
                    System.out.printf(
                            "Consumer %d handled %d%n", i + 1, count);
                }

                if (sum != COUNT) {
                    throw new IllegalStateException(
                            "Total handled mismatch");
                }

                System.out.printf(
                        "DONE count=%d duration=%.3fs "
                        + "rate=%.1fmsg/s peakActive=%d%n",
                        sum,
                        seconds,
                        sum / seconds,
                        peakActive.get());

                // Không dùng Ready=0 làm chứng minh toàn bộ
                // ACK đã được broker ghi nhận: ACK là bất đồng bộ.
                // Quan sát Unacked / ACK rates bằng UI/CLI.
                System.out.println("Lab queue: " + queue);
            } finally {
                // Chỉ đóng sau khi các callback đã hoàn tất
                // trong trường hợp lab thành công. Nếu timeout,
                // delivery chưa ACK có thể được requeue.
                for (Channel channel : consumerChannels) {
                    try {
                        if (channel.isOpen()) {
                            channel.close();
                        }
                    } catch (Exception ignored) {
                        // Chỉ dùng cho cleanup của lab.
                    }
                }
            }
        }
    }
}
```

### 10.3. Chạy ba biến thể

Trong IDE, đặt Java program arguments hoặc chạy class đã build theo cách phù hợp với dự án:

```bash
# A: Một consumer, một delivery chưa ACK tối đa.
java PrefetchVsConcurrencyLab 1 1

# B: Cũng một consumer, cho phép tới 20 Unacked.
java PrefetchVsConcurrencyLab 20 1

# C: Bốn consumer, mỗi consumer prefetch=1.
java PrefetchVsConcurrencyLab 1 4

# D: Bốn consumer, mỗi consumer prefetch=10.
java PrefetchVsConcurrencyLab 10 4
```

Đây là cách gọi **sau khi class đã được biên dịch cùng dependency Java client**; nếu dùng Maven, IDE hoặc jar classpath, cần khai báo classpath phù hợp. Mỗi run có queue mới và 48 message riêng để không lẫn dữ liệu.

### 10.4. Kỳ vọng định tính

| Run | Prefetch | Consumers | Upper bound Unacked | Peak active handlers (kỳ vọng) | Xu hướng |
|---|---:|---:|---:|---:|---|
| A | 1 | 1 | 1 | ≤1 | Tuần tự, ít Unacked |
| B | 20 | 1 | 20 | ≤1 | Vẫn tuần tự; Unacked có thể cao |
| C | 1 | 4 | 4 | ≤4 | Có bốn callback độc lập |
| D | 10 | 4 | 40 | ≤4 | Có pipeline lớn hơn nhưng không hơn bốn callback |

**Không ép A/B/C/D có một tỷ lệ throughput cứng**: kết quả còn tùy broker, scheduler, network và timer. Điều cần xác minh là **run B không tự tạo hai mươi handler chạy song song**.

### 10.5. Tại sao callback của một channel vẫn tuần tự?

Java client dispatch delivery callbacks **theo thứ tự trên mỗi channel**. Vì code của mỗi consumer callback gọi `Thread.sleep(PROCESS_MS)` rồi ACK mới thoát, một channel thực hiện handler tuần tự. Những delivery đã prefetch có thể chờ trong client dispatch, nhưng không tự biến thành nhiều Java handler.

Khi có bốn channels, các callback của chúng có thể chạy song song; peak active thường tăng nếu Java client executor có đủ thread và máy còn năng lực.

### 10.6. Hạn chế của lab

- Không có database thật; `Thread.sleep` chỉ mô phỏng xử lý.
- Không dùng code này để khẳng định exactly-once; ACK có thể bị mất nếu connection chết.
- Một consumer/channel riêng giúp tránh hazard ACK từ nhiều threads trên cùng channel.
- `perConsumer.incrementAndGet` chỉ ghi nhận ACK method đã được gọi thành công ở client, không chứng minh business commit ngoài RabbitMQ.
- Queue durable mới mỗi run không tự xóa khi chương trình thoát; dọn **đúng tên queue lab** sau khi đã ghi kết quả.
- Khi muốn quan sát Unacked qua UI, tăng COUNT/PROCESS_MS **chỉ trên lab cô lập**, không làm nghẽn broker dùng chung.

## 11. Cách thêm worker pool và local queue mà không ACK quá sớm

Một ứng dụng có thể nhận bằng một consumer nhưng xử lý ở một pool riêng. Ví dụ **sơ đồ cấu hình**, không phải một class độc lập:

```java
// 2 business threads thực thi; tối đa 6 task chờ trong RAM.
ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
        2, 2,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(6),
        new ThreadPoolExecutor.AbortPolicy());

// Khi register consumer:
channel.basicQos(8);
channel.basicConsume(
        "orders.work", false, deliverCallback, cancelCallback);
```

**Khả năng cấp việc theo lý thuyết:** pool xử lý hai và xếp hàng sáu → tối đa tám task đã chuyển vào pool. Prefetch tám giới hạn deliveries outstanding trên consumer. Tuy nhiên số task thực nằm trong pool có thể ít hơn vì message còn trên đường dispatch hoặc có yếu tố khác.

### 11.1. Mẫu ACK sai: ACK ngay sau enqueue

```java
DeliverCallback bad = (consumerTag, delivery) -> {
    businessPool.execute(() ->
            businessService.process(delivery.getBody()));

    channel.basicAck(
            delivery.getEnvelope().getDeliveryTag(),
            false); // SAI: task mới chỉ nằm trong queue RAM!
};
```

Nếu JVM crash sau ACK nhưng trước khi task được worker xử lý, broker sẽ **không requeue** delivery đó. Prefetch slot đã được giải phóng; consumer có thể tiếp tục nhận vô hạn theo tốc độ enqueue dù businessPool không theo kịp.

Đây là một cách vô tình biến at-least-once processing thành **best-effort/at-most-once business execution**.

### 11.2. Mẫu logic đúng: ACK sau business commit

```java
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();

    try {
        businessPool.execute(() -> {
            try {
                // Gồm transaction và idempotency marker.
                businessService.processOnce(delivery.getBody());

                // ACK đúng delivery tag, multiple=false.
                channel.basicAck(tag, false);
            } catch (Exception processingError) {
                // Sơ đồ: chuyển kết quả cho retry/DLQ coordinator;
                // không ACK message chưa commit.
                recordFailureAndApplyPolicy(tag, processingError);
            }
        });
    } catch (RejectedExecutionException saturated) {
        // Không bỏ delivery hoặc ACK để che lỗi quá tải.
        // Phải tạm ngừng nhận/cancel consumer và xử lý
        // requeue theo policy có backoff, tránh hot loop.
        handleSaturationAndStopConsumer(
                consumerTag, tag, saturated);
    }
};
```

Đây là **mã minh họa kiến trúc**, không phải chương trình tự biên dịch: `businessService`, `recordFailureAndApplyPolicy` và `handleSaturationAndStopConsumer` cần được xây dựng, kể cả cách đóng/cancel consumer, xử lý channel failure và nguồn bền. Với Java client, ACK từ worker thread khác callback thread nên dùng **`multiple=false`**; `multiple=true` có thể ACK nhầm các delivery đang chạy đồng thời và gây channel error.

Khi `basicAck` gửi frame nhưng connection chết trước khi broker nhận, outcome vẫn có thể **UNKNOWN**; consumer khác có thể nhận lại. Do đó business handler phải idempotent.

### 11.3. Nếu executor queue đầy thì sao?

`AbortPolicy` ném `RejectedExecutionException`. Đó là **tín hiệu overload hữu ích**, không phải lý do ACK/drop message.

Các chiến lược có thể chọn:

- Dừng/cancel consumer và để broker giữ message ở Ready hoặc requeue Unacked đúng policy.
- Giảm concurrency upstream/producer, điều tiết outbox relay.
- Có retry có delay/backoff thay vì `basicNack(requeue=true)` lặp ngay.
- Dùng semaphore/credit ở tầng business để điều phối nếu hệ thống có nhiều nguồn task.
- Đẩy công việc vào **nguồn bền** trước khi ACK nếu cần tách lifecycle của RabbitMQ khỏi task dài.

**Không dùng `CallerRunsPolicy` mà không hiểu hệ quả**: nó có thể khiến consumer dispatch callback thread tự chạy business task khi pool đầy, làm chậm hoặc chặn dispatch các consumer khác và thay đổi số thread thực thi business. Đặc biệt, khi executor đã shutdown, một số rejection policies có thể không xử lý task như bạn dự định.

### 11.4. Prefetch đã là một loại bound nhưng không bao trùm mọi queue

Nếu application chỉ nhận delivery rồi giữ Unacked cho tới khi xong nghiệp vụ, prefetch hữu hạn gián tiếp giới hạn số message **đang chịu trách nhiệm bởi consumer đó**. Nhưng nó không tự giới hạn:

- Task được tạo từ HTTP requests hoặc lịch công việc khác.
- Dữ liệu đã ACK sớm rồi copy vào executor queue.
- Outbox backlog trong DB.
- Nhiều nguồn consumer/connection/pod khác nhau.
- Những object trung gian rất lớn do giải nén/parse.
- Số retry tasks do scheduler tạo thêm.

Do đó vẫn phải có bounded executor queue, byte budget và resource limits riêng.

## 12. Spring AMQP: cấu hình đúng từng tầng

### 12.1. Một listener SMLC với concurrency và prefetch

Ví dụ Spring Boot sử dụng SMLC:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password từ SPRING_RABBITMQ_PASSWORD
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 8
        acknowledge-mode: auto
```

Ý nghĩa:

- `concurrency: 2`: bắt đầu với hai consumers.
- `max-concurrency: 4`: container có thể tăng lên đến bốn consumer khi hoạt động đủ cao **theo thuật toán scaling của SMLC**, không luôn có bốn.
- `prefetch: 8`: prefetch theo consumer trong điều kiện RabbitMQ phù hợp.
- `acknowledge-mode: auto`: Spring ACK sau khi listener thành công; **không phải broker autoAck=true**.
- Nếu có hai consumers đang chạy, upper bound theo credit khoảng **16 Unacked**; khi scale tới bốn, upper bound có thể khoảng **32**.

**SMLC có internal handoff queue** và một consumer thread/invoker cho mỗi consumer. Một application TaskExecutor có hai threads cố định nhưng container muốn chạy bốn invokers là **mismatch** cần giải quyết; tăng `queueCapacity` của TaskExecutor chỉ để các invoker tasks ngồi chờ không tạo thêm bốn business handlers.

### 12.2. Listener minh họa

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private final OrderService service;

    public OrdersListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void handle(String body) {
        // Method đơn giản: Spring AUTO ACK khi return thành công.
        // Hệ thống thật phải validate, commit DB, idempotency
        // và cấu hình retry/DLQ trước khi đưa vào production.
        service.processOnce(body);
    }
}
```

`OrderService` là thành phần nghiệp vụ do dự án định nghĩa. Nếu handler thực tế chỉ gọi `future = executor.submit(...)` rồi **return thành công ngay**, container `AUTO` có thể ACK trước khi future hoàn tất. Với asynchronous listener returns, dùng kiểu trả về và cấu hình ACK được Spring hỗ trợ theo version để chờ **tác vụ thật sự hoàn thành**, không “fire-and-forget” rồi ACK.

### 12.3. DirectMessageListenerContainer có cơ chế khác

Nếu dùng Spring Boot cấu hình direct listener container:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 3
        prefetch: 8
        acknowledge-mode: auto
```

- `consumers-per-queue` quyết định consumer registrations mỗi queue.
- Listener chạy trên RabbitMQ client dispatch threads.
- SMLC `concurrentConsumers` / `maxConcurrentConsumers` **không điều khiển DMLC**.
- Cần đảm bảo **RabbitMQ client executor** có đủ thread, đặc biệt nếu nhiều queues/listeners dùng chung `CachingConnectionFactory`.
- DMLC không có handoff queue kiểu SMLC; không quy những message chậm cho một SMLC internal buffer không tồn tại.

### 12.4. @RabbitListener(concurrency) thay đổi theo container

```java
// Với SMLC: tạo 2 đến 4 consumer theo autoscaling logic.
@RabbitListener(queues = "orders.work", concurrency = "2-4")
public void handleOrder(String event) {
    // ...
}
```

Với DMLC, thuộc tính `concurrency` là **một số nguyên** biểu diễn consumers per queue, không dùng chuỗi `"2-4"` như SMLC. Khi cấu hình annotation và factory đồng thời, annotation có thể override giá trị của factory — hãy kiểm tra runtime để biết consumer count thực.

### 12.5. Spring TaskExecutor queueCapacity không phải SMLC internal message queue

Giả sử custom TaskExecutor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
ThreadPoolTaskExecutor listenerTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("rabbit-listener-");
    executor.initialize();
    return executor;
}
```

**Đây là executor bean**, chưa được gắn với container nào. Nếu dùng nó làm SMLC `taskExecutor`, nó chạy **consumer invoker tasks**, không có nghĩa RabbitMQ gửi thêm 100 messages hay internal SMLC queue size=100. Với Java/Spring `ThreadPoolTaskExecutor`, pool tăng threads đến max theo quy tắc queue scheduling; queueCapacity lớn có thể khiến tasks được queue trước khi pool tăng từ core lên max.

Muốn có **bốn consumer invokers thực sự đang chạy**, thường phải cấp đủ threads cho số consumers dự kiến; không lấy queueCapacity cao làm giải pháp thay thế cho thread availability.

### 12.6. Nếu có executor cho **business jobs** riêng

Nếu handler bàn giao sang `businessTaskExecutor`:

- `businessTaskExecutor.queueCapacity` mới là số tác vụ nghiệp vụ đã enqueue có thể **chờ** tại tầng đó.
- Không để listener return thành công/ACK trước khi những tác vụ ấy **được commit**.
- Cần cách xử lý async completion, thread safety và local saturation có kiểm soát.
- Nên ghi metric riêng cho `businessTaskExecutor.activeCount` và `businessTaskExecutor.queue.size`, không dùng một metric tên chung `queue_size`.

### 12.7. Batch size và messagesPerAck có thể ảnh hưởng prefetch thực tế

Spring container có các thuộc tính `batchSize` (SMLC), `messagesPerAck` (DMLC) dùng để giảm ACK hoặc xử lý batch. Spring docs nêu khi một số thuộc tính batch/ACK lớn hơn `prefetchCount`, container có thể **nâng prefetch hiệu lực** để đạt batch đó.

Vì vậy nếu config `prefetch=5` nhưng `batchSize=50`, đừng giả định runtime luôn chỉ có tối đa năm Unacked. Cần xem container type, version và computed settings.

Nguồn: [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html).

## 13. Nhiều pod: con số phải nhân lên theo toàn hệ thống

Giả sử một deployment chạy bốn pods, mỗi pod có SMLC bốn consumer và prefetch 25.

```text
Pods                     = 4
Consumers mỗi pod        = 4
Tổng consumers           = 16
Prefetch mỗi consumer   = 25

Upper bound Unacked ≈ 16 × 25 = 400
```

Nếu Kubernetes HPA tăng lên 12 pods, cùng cấu hình thành **48 consumers × 25 = 1200 Unacked**.

Đây là thay đổi tài nguyên dù bạn **không đổi `prefetch`** trong application.yml. Đồng thời số connections/channels, database connections và external API requests cũng có thể tăng.

### 13.1. Consumer scale-out và database pool

Ví dụ DB chỉ cho phép 60 concurrent connections, nhưng mỗi pod có pool 15 và HPA tăng đến 12 pod:

```text
DB pool theoretical demand = 12 × 15 = 180
Database max active connections = 60
```

Thêm RabbitMQ consumers có thể làm **DB latency tăng**, Unacked tăng và lỗi timeout nhiều hơn. Khi đó cần giảm concurrency, dùng rate limiter hoặc cải thiện downstream thay vì tăng tiếp.

### 13.2. Một queue không mở rộng vô hạn

Một queue có giới hạn xử lý nội bộ tại node/queue leader; tăng consumer không thể vượt vô hạn giới hạn của queue, broker CPU, disk, replication, network hoặc downstream. Với workload rất cao, đôi khi cần **shard nhiều queue theo khóa**, chấp nhận trade-off ordering/routing.

### 13.3. Fairness và prefetch

Một worker chậm với prefetch lớn có thể giữ nhiều Unacked, trong khi worker nhanh thiếu việc. Prefetch nhỏ hơn có thể giúp phân phối công việc **công bằng theo tốc độ ACK hơn**, nhưng không có bảo đảm round-robin cố định hoặc chia đúng phần trăm.

## 14. Thứ tự xử lý và nguy cơ ACK sai trong worker pool

### 14.1. Prefetch cao không bảo đảm thứ tự hoàn tất

Một consumer có prefetch=10 có thể nhận D1..D10 theo thứ tự. Nếu ứng dụng đẩy vào executor với nhiều workers, D2 xử lý xong trước D1 là bình thường.

```text
Delivered order: D1, D2, D3
Business commit: D2, D3, D1
```

Nếu nghiệp vụ yêu cầu `OrderCreated` trước `OrderCancelled` của cùng orderId, phải áp version check, partition theo key hoặc xử lý tuần tự phù hợp.

### 14.2. Không dùng ACK multiple=true tùy tiện khi xử lý song song

```java
// Task D3 hoàn tất trước D1, D2.
// SAI nếu D1/D2 chưa commit:
channel.basicAck(deliveryTagOfD3, true);
```

`multiple=true` ACK **mọi delivery Unacked ≤ tag** trên channel, có thể ACK cả D1/D2 chưa xử lý. Java client docs lưu ý đây là hazard khi acknowledgement diễn ra ở thread khác callback.

**Với worker pool dùng chung channel:** ACK từng delivery bằng `basicAck(tag,false)`, tránh double ACK và có cơ chế điều phối channel lifecycle/recovery. Cách đơn giản để giới hạn rủi ro là một consumer/channel chạy business handler tuần tự.

### 14.3. Redelivery làm số business attempts khác số publish

Khi worker crash lúc giữ nhiều Unacked, broker có thể requeue và giao lại. Tăng prefetch lớn làm **nhiều delivery có thể đang dang dở** tại thời điểm crash. Consumer cần idempotency cho khoảng “DB commit xong nhưng ACK chưa tới broker”.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Worker A
    participant DB as Database
    participant B as Worker B
    Q->>A: Deliver event E-42
    A->>DB: Commit business effect E-42
    A--xQ: ACK mất do crash
    Q->>B: Redeliver E-42
    B->>DB: Kiểm tra idempotency key E-42
    DB-->>B: Đã xử lý, không lặp side effect
    B->>Q: basicAck
```

## 15. Consumer prefetch khác publisher flow control và queue length

Các tham số sau thuộc **những lớp khác nhau**:

| Cơ chế | Vị trí | Điều gì bị giới hạn? | Tác dụng khi chạm ngưỡng |
|---|---|---|---|
| Consumer prefetch (`basic.qos`) | Broker → consumer | Số delivery Unacked | Tạm ngừng giao thêm cho consumer ấy |
| Số consumer/concurrency | Application/container | Số consumer registrations/handlers | Tăng/giảm khả năng processing parallel |
| Executor `queueCapacity` | RAM application | Số Runnable chờ trong executor | Rejection hoặc chính sách khác khi đầy |
| Queue `max-length` / `max-length-bytes` | Broker queue | Độ dài/dung lượng theo semantics queue policy | Drop-head hoặc reject-publish |
| Publisher confirms window | Publisher | Số publish chưa có ACK/NACK | Publisher backpressure khi window đầy |
| Broker resource alarm / connection blocking | Broker/node | Memory/disk an toàn | Publisher bị flow control/block theo RabbitMQ |
| Outbox relay batch/rate limit | Producer application/DB | Tốc độ event được publish | Giữ việc bền trong outbox thay vì đẩy ồ ạt |

### 15.1. Trường hợp điều chỉnh sai

```text
Triệu chứng: broker Ready tăng nhanh.
Hành động sai: tăng prefetch 10 → 1000.
Kết quả: nhiều Unacked hơn nhưng DB vẫn nghẽn.

Hành động tốt hơn:
  đo active handlers / latency / DB pool / ACK rate;
  tối ưu downstream hoặc thêm worker trong giới hạn;
  đặt bounded prefetch và producer backpressure.
```

### 15.2. Quorum queue và prefetch

Quorum queue có những giới hạn QoS/prefetch và cơ chế điều tiết riêng. Dùng per-consumer prefetch, không global QoS; theo dõi leader health và replication nếu consumer delay xảy ra cùng publisher confirm latency. Quorum queue không biến `prefetch` thành thread pool.

## 16. Quan sát bằng RabbitMQ Management, CLI và application metrics

### 16.1. Broker metrics

Trong UI queue `orders.work`:

- `Ready` tăng/giảm như thế nào?
- `Unacked` có chạm xấp xỉ `C×P` không?
- `Consumers` là bao nhiêu trên toàn hệ thống?
- Delivery/ACK/redelivery rates có biến động?
- Queue type, overflow/TTL, DLX và cluster health có phù hợp?
- Có connection blocked hoặc disk/memory alarm không?

Lệnh CLI chỉ đọc, chạy trên đúng vhost:

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_channels connection number \
  consumer_count messages_unacknowledged
```

Trong PowerShell, đặt lệnh trên một dòng hoặc dùng cú pháp tiếp dòng của PowerShell; backslash cuối dòng là kiểu Bash. Không chạy các lệnh thay đổi policy/purge chỉ để quan sát.

### 16.2. Application metrics

| Metric đề xuất | Ý nghĩa |
|---|---|
| `rabbit_consumer_configured_prefetch` | Giá trị P đang cấu hình |
| `rabbit_consumers_active` | Số consumer registrations thực tế |
| `business_handlers_active` | Số handler đang chạy |
| `business_processing_latency_seconds` | Độ trễ xử lý p50/p95/p99 |
| `business_tasks_completed_total` | Business commits thành công |
| `business_executor_queue_depth` | Số Runnable đang chờ ở executor |
| `business_executor_rejections_total` | Lần từ chối task do hết chỗ |
| `consumer_ack_total` / `consumer_nack_total` | Hoàn tất hoặc từ chối delivery |
| `consumer_redelivery_total` | Số lần broker giao lại |
| `outbox_pending_events` | Backlog bền chưa publish |
| `db_pool_active` / `db_pool_pending` | Nút thắt database |
| `consumer_oldest_unacked_age_seconds` | Delivery giữ lâu nhất (nếu instrument được) |
| `jvm_heap_used_bytes` / `process_rss_bytes` | Chi phí memory thực |
| `publisher_confirm_latency_seconds` | Phần broker/publisher có bị chậm? |

Tên metric là **gợi ý instrument**, không khẳng định RabbitMQ exporter cung cấp nguyên tên này. Không dùng `eventId` làm Prometheus label vì cardinality cao; dùng logs/tracing có bảo vệ quyền truy cập.

### 16.3. Ví dụ phân tích một incident

```text
queue_ready                  = 0
queue_unacked               = 200
consumers                    = 4
prefetch                     = 50
business_handlers_active    = 4
business_executor_queue     = 180
db_pool_pending             = 25
ack_rate                    = 10 msg/s
publisher_rate              = 80 msg/s
```

Đây là một **snapshot minh họa**, không nhất thiết các số cùng mô hình đã đồng bộ thời điểm.

Nhận xét:

- `4×50=200` Unacked đúng sát mức credit.
- Chỉ bốn handler đang chạy, dù có 200 deliveries outstanding.
- Executor queue 180 task gợi ý công việc đang dồn ở RAM; có thể còn task ở các tầng khác.
- DB pool pending cho thấy downstream bottleneck.
- Publisher nhanh hơn ACK nên broker Ready **có thể tăng trở lại** khi Unacked giữ sát 200.
- Tăng prefetch lên 500 có nguy cơ tăng Unacked/memory, không sửa DB contention.

## 17. Chiến lược cấu hình và điều tiết có hệ thống

### Bước 1 — Đo service time và bottleneck

Thu thập latency p50/p95/p99, CPU, database pool, remote API rate limit, payload size, queue Ready/Unacked, ACK rate và resource alarms. Không bắt đầu bằng thay đổi prefetch khi chưa biết bottleneck.

### Bước 2 — Xác định concurrency budget

Nếu database cho phép tối đa 40 concurrent business transactions cho workload, không cấu hình 100 consumers ở các pod rồi mỗi consumer mở transaction đồng thời. Phân bổ budget giữa pods và các dịch vụ khác.

### Bước 3 — Chọn P đủ nuôi C, không quá lớn

Nếu business handler chậm và không có nội bộ processing pool, P nhỏ (ví dụ 1–10 để thử) thường giảm Unacked và duplication exposure. Nếu xử lý nhanh hoặc network RTT lớn, benchmark P lớn hơn có kiểm soát. Không mặc định P=0.

### Bước 4 — Giới hạn local buffer

Nếu ứng dụng thêm executor, đặt `queueCapacity` hữu hạn, ghi lại số active và queue depth, có policy khi full. Với SMLC, hiểu chính xác `taskExecutor` chạy consumer invokers, không nhầm nó với internal handoff queue.

### Bước 5 — Kiểm soát nguồn publish

Nếu ACK rate thấp hơn arrival rate kéo dài, cần giảm tốc publisher/outbox relay, dùng bounded outstanding confirms, hạn chế sản sinh công việc mới hoặc scale downstream hợp lý. Không kỳ vọng prefetch tự làm publisher ngừng gửi.

### Bước 6 — Rà ACK, retry và fault tolerance

Đảm bảo ACK sau commit, manual ACK đúng channel/tag, bounded retry/backoff, DLQ và idempotency. Nếu có batch ACK hoặc async work, kiểm tra max Unacked và khả năng duplicate khi worker crash.

### Bước 7 — Thay một biến và đo lại

Đừng thay P, C, T, K và HPA đồng thời. Dùng thí nghiệm có kiểm soát:

- Giữ C,T,K cố định, thay P.
- Giữ P,T,K cố định, thay C nếu kiến trúc cho phép.
- Giữ P,C,K cố định, thay T để xem downstream saturation.
- Giữ P,C,T cố định, thử K và cách overload, đo tail latency/memory.

### Bước 8 — Ghi rõ trade-off

Chọn cấu hình mà throughput/latency đạt mục tiêu mà **Unacked, memory, DLQ/retry và database pool** vẫn trong budget. Không lấy cấu hình benchmark lý tưởng làm tham số production nếu traffic burst và failure recovery khác nhau.

## 18. Bài tập thực hành từng bước

### Thí nghiệm A — Tăng prefetch, giữ concurrency

1. Chạy `PrefetchVsConcurrencyLab 1 1` trên queue mới.
2. Chạy `PrefetchVsConcurrencyLab 20 1` trên queue mới.
3. Ghi tổng thời gian, throughput, peak active handler.
4. Quan sát Ready/Unacked qua UI khi còn đang xử lý.
5. Giải thích vì sao prefetch=20 không có 20 task đang chạy.

**Kỳ vọng:** peak active handler vẫn ≤1 trong cả hai run. Unacked có thể tăng khi P=20; throughput có thể thay đổi ít hoặc vừa tùy RTT/dispatch overhead, nhưng không tăng tự động 20 lần.

### Thí nghiệm B — Tăng consumer, giữ prefetch

1. Chạy `1 1`.
2. Chạy `1 4`.
3. Đo peak active handlers, throughput và số message per-consumer.
4. Kiểm tra RabbitMQ Management UI hiển thị bốn consumers trong lúc chạy.
5. Giải thích khi nào bottleneck DB khiến tăng C không cải thiện.

### Thí nghiệm C — Prefetch lớn và nhiều consumer

1. Chạy `10 4`.
2. Quan sát Unacked có thể tới gần 40 trong một thời điểm.
3. So sánh với peak active handlers, tối đa bốn.
4. Thử tạm dừng một worker trong **lab riêng** và quan sát message tích lại.
5. Thảo luận vì sao worker chậm có thể giữ trước nhiều deliveries.

### Thí nghiệm D — Executor queueCapacity

Thiết kế workload mô phỏng hai threads, queue capacity hai task và nguồn nhận nhanh:

1. Đếm active threads và queued tasks riêng.
2. Khi executor đầy, ghi nhận `RejectedExecutionException`.
3. Đảm bảo test không ACK message chưa commit.
4. Mô phỏng graceful shutdown; quyết định task nào hoàn tất và message nào cần redelivery.
5. Thử mở rộng queueCapacity và quan sát tail latency/RAM.

**Không triển khai hot requeue vô hạn hoặc unbounded queue trên broker chung.**

### Thí nghiệm E — Spring SMLC so với DMLC

1. Dùng cùng queue/payload, cùng prefetch và consumer count gần tương đương.
2. Cấu hình SMLC, quan sát listener thread names và internal handoff behavior.
3. Cấu hình DMLC riêng, quan sát Java client callback threads.
4. Đọc thread dumps và metric executor.
5. Kết luận `queueCapacity` ở đâu thực sự chứa **consumer invoker tasks** và ở đâu chứa **business tasks**.

### Thí nghiệm F — ACK sớm và mất công việc

Trên một queue **chỉ dành lab**:

1. Consumer nhận message, ACK **ngay sau enqueue** vào in-memory executor.
2. Dừng process **trước khi business task chạy**.
3. Xác nhận task có thể bị mất dù broker Ready/Unacked đã về 0.
4. Thay bằng ACK sau khi process/commit.
5. Lặp lại, giải thích tại sao manual ACK chỉ hữu ích khi đặt **đúng thời điểm**.

### Thí nghiệm G — Tính upper bound

Giả sử:

```text
Pod count = 6
SMLC concurrency hiện tại = 3
SMLC max-concurrency = 6
Prefetch per consumer = 12
Application work pool = 10 threads/pod
Local executor queueCapacity = 50 tasks/pod
```

Hãy tính:

- Với concurrency hiện tại, số consumer toàn deployment = **18**.
- Upper bound Unacked hiện tại theo prefetch = **216**.
- Khi mỗi pod scale tới sáu consumers: toàn deployment = **36 consumers**, upper bound Unacked = **432**.
- Tổng business workers tối đa theo pool = **60 threads**, nếu không bị giới hạn bởi listener model và downstream.
- Tổng local queue capacity = **300 task chờ**, nhưng **không đồng nghĩa** RabbitMQ cho phép thêm 300 deliveries ngoài upper bound Unacked nếu ACK chỉ sau business completion.

## 19. Các câu hỏi hay gặp

### 19.1. Tăng prefetch có làm RabbitMQ queue giảm Ready nhanh hơn không?

Có thể, vì broker chuyển nhiều message từ Ready sang Unacked nhanh hơn. Nhưng **Ready giảm không chứng minh business throughput tăng**. Phải theo dõi ACK rate và business commit count.

### 19.2. Nếu prefetch=1 mà tôi có mười threads thì sao?

Với **một consumer**, broker chỉ cho một delivery Unacked nên nhiều threads có thể rảnh. Với **mười consumer**, mỗi consumer prefetch=1 có thể có mười delivery đồng thời, nếu framework/executor/downstream đủ sức.

### 19.3. Nếu threads=1 và prefetch=100, message sẽ nằm ở đâu?

Một delivery đang xử lý; những message khác có thể đã được giao và chờ trong Java client dispatch, SMLC internal handoff hoặc application queue tùy kiến trúc. Broker ghi nhận chúng là **Unacked**, không còn Ready.

### 19.4. Tăng executor queueCapacity từ 100 lên 10.000 có tăng tốc xử lý không?

Không tự động. Nó chủ yếu tăng số task **có thể chờ** mà không bị từ chối. Nếu worker threads và DB throughput giữ nguyên, queue dài hơn làm tăng latency và memory usage, có thể làm hậu quả khi crash nặng hơn.

### 19.5. Spring SMLC queue nội bộ và executor queue có giống nhau không?

Không. SMLC có internal handoff queue để bàn giao deliveries; TaskExecutor chạy các consumer invokers. Executor `queueCapacity` điều khiển hàng đợi **tasks của executor**, không phải “prefetch” hoặc một biến đặt trực tiếp capacity của handoff queue.

### 19.6. DMLC có cần ThreadPoolTaskExecutor không?

Nó cần Java client dispatch executor có đủ threads để chạy listener callbacks; `taskExecutor` của DMLC container chủ yếu phục vụ monitor task. Có thể cấu hình executor cho `CachingConnectionFactory` nếu muốn kiểm soát Java client dispatch pool.

### 19.7. Prefetch bao nhiêu là tốt nhất?

Không có giá trị chung. Đo throughput, latency, CPU, DB/API saturation, RAM, duplicate/retry exposure và queue fairness trên workload thật. Bắt đầu mức vừa phải, tăng dần nếu worker nhàn rỗi vì thiếu delivery; giảm khi Unacked quá lớn và downstream bị nghẽn.

### 19.8. Prefetch 0 có nghĩa broker stop consuming?

Không. RabbitMQ diễn giải `prefetch=0` là **không giới hạn**, trừ các giới hạn khác của broker/queue type.

### 19.9. Prefetch có tạo giới hạn message bytes không?

Prefetch theo **số delivery**, không theo bytes. 100 messages nhỏ và 100 messages mỗi cái 5 MiB không có cùng chi phí RAM. Cần thêm byte budget và resource limits.

### 19.10. Sao không ACK message rồi đưa sang Redis/task queue nội bộ?

Có thể làm nếu bạn chủ động **chuyển trách nhiệm bền** sang một hệ thống khác và đã kiểm chứng độ tin cậy chuyển giao. ACK RabbitMQ chỉ sau khi task đã được ghi bền vào đích thay thế và có cơ chế retry. ACK rồi bỏ vào hàng đợi RAM thuần là một điểm có thể làm mất việc khi process chết.

## 20. Checklist triển khai an toàn

- [ ] Đã phân biệt rõ prefetch, consumer count, business thread count và executor queue capacity.
- [ ] `basicQos` được gọi trước `basicConsume` trong ví dụ Java theo ý định thiết kế.
- [ ] Không dùng `prefetch=0` do tưởng đây là “0 message”.
- [ ] Với RabbitMQ 4.3+, không dựa vào global QoS prefetch mặc định; quorum queue dùng per-consumer prefetch.
- [ ] Đã kiểm tra consumer count thực tế trên toàn bộ pods và channels.
- [ ] `C×P` phù hợp budget Unacked và memory, có xét payload bytes.
- [ ] Thread pool đủ chạy consumer invokers (SMLC) hoặc Java client dispatch (DMLC).
- [ ] Đã phân biệt Spring SMLC internal handoff queue với `TaskExecutor.queueCapacity`.
- [ ] Executor application queues hữu hạn và có chính sách khi đầy.
- [ ] Không ACK khi task mới được enqueue vào queue RAM.
- [ ] ACK sau business commit, có idempotency để chống redelivery.
- [ ] Nếu ACK từ worker thread khác, dùng `multiple=false` và quản lý channel lifecycle an toàn.
- [ ] Không dùng hot requeue vô hạn khi executor quá tải hoặc backend unavailable.
- [ ] Không tăng concurrency vượt DB/API downstream budget.
- [ ] Đã giám sát Ready, Unacked, ACK rate, active handlers, local queue depth, thread rejection và heap/RSS.
- [ ] Khi Spring batch size/messagesPerAck tăng, đã kiểm tra effective prefetch.
- [ ] Queue length policy, publisher confirms window và consumer prefetch được quản lý **riêng**.
- [ ] Có kế hoạch scale-out pods mà không nhân ngoài ý muốn số consumer và DB connections.
- [ ] Đã thử graceful shutdown, channel close và redelivery khi còn Unacked.
- [ ] Không dùng queue production hoặc broker chung để thử memory overload/ACK sớm.
- [ ] Logs không lộ payload nhạy cảm; metrics tránh eventId high-cardinality labels.

## 21. Tổng kết và tài liệu tham khảo

**Sáu điểm cần nhớ:**

1. **Prefetch là số delivery Unacked được cấp trước**, không phải số thread. `prefetch=20` có thể chỉ làm tăng lượng message chờ ở client khi handler vẫn chạy tuần tự.
2. **Concurrency mới quyết định khả năng song song của handlers**, nhưng còn phụ thuộc cách Java client/Spring dispatch, CPU, database và API downstream. Số consumer và số threads **không phải luôn cùng một giá trị**.
3. **Hàng đợi nội bộ có nhiều loại**: Java client dispatch queue, SMLC handoff queue, application executor queue và outbox backlog. `queueCapacity` không mặc định là prefetch, cũng không đồng nghĩa broker Ready.
4. **Prefetch và số consumer có thể nhân upper bound Unacked**: `U≤C×P` khi P>0 và cùng cấu hình. Điều này ảnh hưởng memory, fairness, redelivery exposure và shutdown.
5. **ACK sau enqueue vào RAM là nguy hiểm**: broker coi task hoàn tất trước khi business worker xử lý. Dùng ACK sau commit với idempotency và bounded backpressure.
6. **Điều tiết tải là bài toán end-to-end**: phối hợp producer/outbox, broker flow control, queue policies, prefetch, listener concurrency, local buffering và năng lực downstream.

Các tài liệu chính thức:

1. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`, prefetch per-consumer, `prefetch=0`, global QoS deprecation từ 4.3.
2. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): concurrency, consumer lifecycle, prefetch và acknowledgement timeout.
3. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): Ready/Unacked, ACK/NACK, delivery tag và prefetch interactions.
4. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): consumer dispatch executor, per-channel ordering, channel thread safety và ACK `multiple=false` từ worker.
5. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): QoS restrictions, durable queues, leader health và retry/delivery limit.
6. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): queue `max-length`, `overflow=reject-publish` và tác động lên publisher.
7. [RabbitMQ — Alarms and Network Flow Control](https://www.rabbitmq.com/docs/alarms): bộ nhớ/disk alarm và publisher connection blocking.
8. [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC internal queue và DMLC direct callback model.
9. [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): listener taskExecutor vs RabbitMQ Java client executor.
10. [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers` và `consumersPerQueue`.
11. [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, batch size, messagesPerAck và acknowledge modes.
12. [Spring AMQP — Async Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACK sau async completion và failure handling.

Hiểu chính xác **prefetch giới hạn số message được giao trước**, **threads giới hạn khả năng xử lý song song**, còn **hàng đợi nội bộ giới hạn lượng việc chờ trong ứng dụng** giúp bạn điều tiết RabbitMQ theo số liệu thay vì tăng các con số một cách cảm tính. Khi ba lớp được thiết kế đồng bộ cùng ACK đúng thời điểm, retry và idempotency, hệ thống mới có thể mở rộng hiệu quả mà không biến backlog thành rủi ro mất message hoặc tràn bộ nhớ.
