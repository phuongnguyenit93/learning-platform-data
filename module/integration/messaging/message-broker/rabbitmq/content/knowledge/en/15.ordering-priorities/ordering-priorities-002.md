# Bảo đảm thứ tự trong phạm vi một channel và một queue của RabbitMQ

## 1. Mục tiêu bài học

Giả sử Order Service lần lượt phát ba sự kiện cho cùng một đơn hàng:

```text
orderId = ORD-1001
event 1: OrderCreated       (version=1)
event 2: PaymentAuthorized  (version=2)
event 3: OrderCompleted     (version=3)
```

Billing Service cần xử lý version 1 trước version 2 và version 3. Nếu version 3 ghi database trước khi version 1 hoàn tất, dữ liệu có thể sai dù RabbitMQ không hề đánh mất message nào.

Chúng ta thường nghe câu “RabbitMQ là FIFO”, nhưng phải hỏi tiếp: **FIFO ở tầng nào, đối với publisher/channel/queue/consumer nào, và tại thời điểm enqueue, delivery, callback hay business commit?**

RabbitMQ bảo toàn thứ tự trong một số điều kiện cụ thể. Đặc biệt, **các message được publish theo thứ tự trên một AMQP channel sẽ được enqueue theo thứ tự đó trong từng queue mà chúng được route tới**. Nhưng điều ấy **không tự động bảo đảm** nhiều consumer xử lý hoặc ACK chúng theo đúng thứ tự, hay database nhìn thấy side effect theo đúng version.

Bài thuộc chương **Thứ tự và ưu tiên**, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` (`SERVICE_NAME=INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`). Nội dung phục vụ thiết kế hệ thống nhắn tin bất đồng bộ bằng exchange, queue, binding và routing, dùng RabbitMQ Java client hoặc Spring AMQP; đồng thời kết hợp publisher confirms, consumer acknowledgement, retry/dead-letter, quorum queue, flow control, bảo mật và vận hành cụm.

### Kết quả cần đạt

Sau bài này, bạn sẽ có thể:

1. Nêu đúng **điều kiện bảo đảm thứ tự** của một publisher channel → một exchange → một queue → một consumer channel.
2. Phân biệt thứ tự **publish**, **enqueue**, **initial delivery**, **callback dispatch**, **business completion**, **consumer ACK** và **publisher confirm**.
3. Chỉ ra vì sao nhiều publisher channels, competing consumers, prefetch, xử lý bất đồng bộ, requeue hoặc priority queue có thể làm thứ tự quan sát thay đổi.
4. Tạo Java lab kiểm chứng một publisher channel với một queue/consumer, sau đó cố ý tạo completion out-of-order bằng hai consumers.
5. Cấu hình Spring AMQP với một listener thực thi tuần tự, hoặc dùng **Single Active Consumer (SAC)** khi cần dự phòng.
6. Thiết kế xử lý theo từng `aggregateId`/`orderId` với `eventId`, `version` và database transaction để chống xử lý ngược thứ tự.
7. Đặt câu hỏi đúng khi benchmark, xử lý lỗi, retry, failover và chọn giữa FIFO, ưu tiên, throughput cao.

> Phạm vi giao thức: **RabbitMQ AMQP 0-9-1**. Các đảm bảo thứ tự của stream offsets, AMQP 1.0 và những client/framework khác có thể khác.

---

## 2. “Thứ tự” có ít nhất bảy tầng

| Tầng | Câu hỏi | Điều cần nhớ |
| --- | --- | --- |
| **1. Business event order** | Sự kiện nào xảy ra trước ở domain? | Cần `aggregateVersion`, transaction hoặc nguồn sự thật có thứ tự; RabbitMQ không tự suy ra |
| **2. Publish call order** | Client gọi `basicPublish` theo thứ tự nào? | Một channel do **một publish owner** điều khiển giúp xác định thứ tự |
| **3. Queue enqueue order** | Queue lưu các message theo thứ tự nào? | RabbitMQ bảo toàn publish order **từ cùng channel** trong từng queue đích |
| **4. Delivery order** | Broker cấp delivery theo thứ tự nào? | FIFO thông thường, nhưng multiple consumers, priorities, redelivery có tác động |
| **5. Callback dispatch order** | Thư viện gọi callback theo thứ tự nào? | Java client bảo toàn dispatch order trên **cùng channel**, không trên nhiều channel |
| **6. Processing/commit order** | Nghiệp vụ ghi DB theo thứ tự nào? | Phụ thuộc worker threads, I/O time, locking, exception/retry |
| **7. Acknowledgement/confirm order** | ACK/NACK đến theo thứ tự nào? | Consumer ACK xảy ra theo completion; publisher confirms là luồng độc lập và có thể khác publish order |

**Chỉ nhìn log “publish 1, 2, 3” không đủ để khẳng định database luôn ghi “1, 2, 3”.** Một thiết kế đúng phải chỉ rõ tầng nào yêu cầu thứ tự, và cách chuyển yêu cầu từ tầng đó sang tầng tiếp theo.

### 2.1. Ba chuỗi thường không giống nhau

```text
Publish trên một channel:
    v1 → v2 → v3

Enqueue trong cùng queue (FIFO thông thường):
    v1 → v2 → v3

Hai consumers hoàn thành:
    v2 → v3 → v1     (có thể xảy ra nếu v1 xử lý lâu)

Database commit:
    v2 → v3 → v1     (nếu không có kiểm tra version)
```

Như vậy broker có thể hoàn toàn đúng về enqueue/delivery, nhưng hệ thống vẫn sai về **thứ tự nghiệp vụ**.

## 3. Bảo đảm lõi: publish trên một channel, enqueue vào một queue

Theo tài liệu **RabbitMQ Queues — Message ordering**, khi publish từ **một channel**, message sẽ được enqueue theo **thứ tự publish** tại **từng queue** mà exchange route tới. Khi publish từ **nhiều channel hoặc connection**, các chuỗi sẽ được route song song và có thể **xen kẽ**.

### 3.1. Minh họa một publisher channel

```mermaid
flowchart LR
    P["Order Service<br/>một publish owner"] --> CH["AMQP Channel P1"]
    CH -->|"publish v1, v2, v3"| X["orders.events<br/>topic exchange"]
    X -->|"binding orders.*"| Q["billing.orders.q<br/>v1 → v2 → v3"]
```

Điều kiện minh họa:

- Cả ba message do **cùng một AMQP channel** gửi.
- Lời gọi publish diễn ra tuần tự: v1 trước v2, v2 trước v3.
- Cả ba được route tới **cùng queue**.
- Queue là queue thông thường có FIFO, **không bật chính sách ưu tiên message làm thay đổi thứ tự dispatch**.
- Không có một luồng khác chủ động đưa các message ngược thứ tự vào queue.

**Đối tượng bảo đảm là thứ tự enqueue từ một channel**, không phải tính đúng đắn của `version` mà publisher gắn trên payload. Nếu code gọi publish v3 trước v2 thì RabbitMQ sẽ tôn trọng thứ tự **v3 rồi v2**, không tự sắp xếp theo số version.

### 3.2. Exchange chỉ làm nhiệm vụ routing

Một exchange định tuyến bằng loại exchange và binding:

```text
Publisher channel P1:
  basicPublish("orders.events", "orders.created",  v1)
  basicPublish("orders.events", "orders.paid",     v2)
  basicPublish("orders.events", "orders.shipped",  v3)

Nếu cùng queue billing.orders.q bind được cả 3 routing keys:
  enqueue(v1), enqueue(v2), enqueue(v3)
```

Nếu v2 **không khớp binding**, Billing queue có thể chỉ nhận v1 và v3. Không thể kết luận “RabbitMQ làm mất vị trí 2”: routing contract đã không đưa v2 vào queue.

Nếu exchange route mỗi sự kiện sang **các queue khác nhau**, không có bảo đảm rằng các consumer của những queue độc lập **hoàn thành** theo một thứ tự toàn cục. Mỗi queue có vòng đời, backlog, consumer và retry riêng.

### 3.3. Default exchange không phải trường hợp đặc biệt về FIFO

Default exchange là direct exchange có tên rỗng `""`. Mỗi queue được tự động bind với routing key là **tên queue**.

```java
channel.basicPublish(
    "",                 // default exchange
    "billing.orders.q", // tên queue
    true,               // mandatory
    properties,
    body);
```

Publish v1, v2, v3 tuần tự trên cùng channel tới tên queue này vẫn tuân theo bảo đảm enqueue trong queue. Dùng default exchange **không tạo thêm** bảo đảm về xử lý nghiệp vụ hoặc bảo đảm consumer ACK.

## 4. Điều kiện khó nhất ở publisher: “cùng channel” chưa đủ nếu publish đồng thời

### 4.1. Hai thread dùng chung một channel là anti-pattern

Ví dụ:

```java
// KHÔNG nên thực hiện đồng thời từ hai thread
// trên cùng Channel mà không có cơ chế đồng bộ.
executor.submit(() -> channel.basicPublish(
        "orders.events", "orders.created", null, v1));

executor.submit(() -> channel.basicPublish(
        "orders.events", "orders.paid", null, v2));
```

Dù cùng đối tượng `Channel`, scheduler có thể cho thread publish v2 trước v1. Ngoài ra, RabbitMQ Java client cảnh báo **concurrent publishing trên shared channel có thể interleave frames**, làm protocol error và ảnh hưởng publisher confirms.

**Dùng chung đối tượng Channel không tạo thứ tự nhân quả.** Một thiết kế chắc chắn cần **một owner/thread publish tuần tự**, hoặc một cơ chế queue nội bộ có thứ tự rõ và đồng bộ toàn bộ thao tác publish.

### 4.2. Một publish owner cho một channel

```mermaid
flowchart LR
    T1["Thread API A"] --> O["Ordered publisher inbox<br/>FIFO do ứng dụng quản lý"]
    T2["Thread API B"] --> O
    T3["Thread API C"] --> O
    O --> OWN["Một publish owner<br/>sequential basicPublish"]
    OWN --> CH["Channel P1"]
    CH --> X["orders.events"]
    X --> Q["billing.orders.q"]
```

**Nhưng hãy cẩn thận:** Nếu T1/T2/T3 ghi inbox cùng lúc, phải xác định thứ tự **trước lúc enqueue vào inbox**. Có thể cần database transaction sequence, outbox ID theo aggregate hoặc event log commit order. Inbox cũng không thể suy ra v1 trước v2 chỉ từ **thời điểm các threads chạy**.

### 4.3. Nhiều publisher channels bảo toàn thứ tự cục bộ, không toàn cục

Ví dụ:

```text
Channel P1: A1 → A2 → A3
Channel P2: B1 → B2 → B3

Queue có thể enqueue:
  A1, B1, B2, A2, A3, B3

Điều cần bảo toàn:
  A1 trước A2 trước A3
  B1 trước B2 trước B3

Không hứa:
  A2 trước B2
  hoặc một thứ tự gộp theo timestamp tại client.
```

Tốc độ mạng, scheduler, producer khác node và cơ chế xử lý exchange có thể khiến hai chuỗi xen kẽ. **Một queue không giải quyết được thứ tự giữa nhiều nguồn publish độc lập.**

### 4.4. Không dùng đồng hồ làm nguồn thứ tự duy nhất

- `timestamp` trong AMQP properties là metadata, không phải lệnh RabbitMQ sort.
- Hai service có thể lệch đồng hồ hoặc gửi trễ.
- Event version từ DB hoặc sequence của aggregate có ý nghĩa nghiệp vụ rõ hơn.
- `messageId` dùng nhận diện/dedupe, **không tự động thể hiện thứ tự**.

Để xử lý theo `orderId`, thiết kế một nguồn đảm bảo tạo `version` tăng dần trong **transaction**; sau đó đảm bảo đường publish của **cùng orderId** không đảo thứ tự trước broker.

## 5. Điều kiện ở queue: FIFO là enqueue/dequeue, không phải “mọi thứ luôn có thứ tự”

RabbitMQ queue là tập message có thứ tự; khi không có các yếu tố làm thay đổi thứ tự, broker phân phối theo **thứ tự enqueue**. Tuy nhiên:

1. **Message priorities** có thể cho message ưu tiên cao vượt trước message cũ ưu tiên thấp.
2. **Multiple active consumers** khiến nhiều delivery được xử lý song song; consumer quan sát được các dòng con khác nhau.
3. **Redelivery/requeue** có thể ảnh hưởng thứ tự mà client quan sát, nhất là khi các consumer ACK/NACK ở thời điểm khác nhau.
4. **Basic.get** và các consumer subscriptions cạnh tranh có thể lấy các message vào thời điểm khác nhau.
5. **Queue TTL/max-length/dead-letter** có thể khiến một event rời queue mà không được xử lý như các event khác.

### 5.1. Những bảo đảm cần phát biểu có điều kiện

| Tuyên bố | Kết luận |
| --- | --- |
| “Một channel publish v1→v2→v3 tới cùng một queue FIFO” | Thứ tự **enqueue** là v1→v2→v3 |
| “Một consumer nhận delivery lần đầu từ queue FIFO” | Delivery được broker gửi theo enqueue order trong điều kiện không có yếu tố đổi thứ tự |
| “Java client có nhiều consumers trên cùng channel” | Các callbacks trên **cùng channel** được dispatch theo thứ tự broker gửi; không bảo đảm completion nếu delegate song song |
| “Một queue có 10 competing consumers” | Không có một chuỗi business completion duy nhất được bảo đảm |
| “Queue có priorities” | Không yêu cầu FIFO tuyệt đối giữa các mức ưu tiên |
| “Message v1 được requeue” | Thứ tự quan sát có thể đổi trong thực tế khi nhiều consumer/redelivery |
| “Broker đã ACK publisher v3” | Không suy ra consumer đã hoàn thành v1/v2/v3 |
| “Consumer đã ACK v3” | Không suy ra database đã commit v1/v2 an toàn |

### 5.2. Thứ tự khi message đã được lấy ra khỏi queue

Giả sử queue chứa:

```text
v1 → v2 → v3 → v4
```

Broker giao v1 tới consumer A và v2 tới consumer B. Tại thời điểm đó, hai delivery **đã được lấy ra để giao**; thứ tự hoàn tất phụ thuộc ứng dụng. Broker không chờ A commit v1 trước khi giao v2 cho B nếu prefetch và số active consumers cho phép.

Đây là lý do bạn phải **thiết kế consumer** để có thứ tự end-to-end, thay vì chỉ dựa vào queue FIFO.

## 6. Phạm vi outgoing channel: callback dispatch không đồng nghĩa business commit

Tài liệu **RabbitMQ Java Client API Guide** nêu rằng deliveries được server gửi trên **một channel** sẽ được Java client dispatch tới handler theo **đúng thứ tự chúng đến**. Deliveries của **các channel khác nhau** có thể dispatch song song.

### 6.1. Trường hợp tốt: một consumer, một channel, xử lý đồng bộ

```mermaid
sequenceDiagram
    participant Q as billing.orders.q
    participant CH as Consumer Channel C1
    participant DB as Billing DB
    Q-->>CH: Deliver v1
    CH->>DB: Validate + commit v1
    DB-->>CH: OK
    CH->>Q: ACK v1
    Q-->>CH: Deliver v2
    CH->>DB: Validate + commit v2
    DB-->>CH: OK
    CH->>Q: ACK v2
    Q-->>CH: Deliver v3
    CH->>DB: Validate + commit v3
    DB-->>CH: OK
    CH->>Q: ACK v3
```

Với `prefetch=1`, broker chỉ cấp một delivery chưa ACK cho consumer, nhờ đó không gửi v2 đến cùng consumer khi v1 vẫn Unacked.

Nếu ứng dụng xử lý **inline đồng bộ** và **ACK chỉ sau transaction commit**, sẽ hình thành trình tự nghiệp vụ dễ suy luận. Một consumer callback kéo dài làm throughput thấp hơn nhiều consumers, nhưng dễ bảo toàn ordering.

### 6.2. Prefetch > 1: dispatch vẫn có thứ tự nhưng nhiều delivery Unacked

```text
prefetch = 5
queue gửi v1, v2, v3, v4, v5 cho một consumer

Java client gọi callbacks trên cùng channel:
  callback(v1), callback(v2), callback(v3), callback(v4), callback(v5)
theo thứ tự giao nhận.

Nếu callback xử lý inline đồng bộ:
  thường commit v1 rồi v2 rồi v3...,
  dù v2..v5 đã được broker cấp trước và giữ Unacked.

Nếu callback chỉ submit sang executor:
  worker(v3) có thể commit trước worker(v1).
```

**Prefetch=1 là cách đơn giản để giảm inflight và giúp dễ bảo toàn thứ tự, nhưng không phải định lý rằng prefetch>1 luôn làm mất thứ tự.** Một consumer với callback đồng bộ tuần tự vẫn có thể commit theo thứ tự dispatch, miễn là không có redelivery/failover hoặc thay đổi luồng.

### 6.3. Async executor có thể phá thứ tự ngay khi chỉ có một consumer

```java
// PHẢN VÍ DỤ: callback được dispatch theo thứ tự,
// nhưng worker pool hoàn tất tùy tốc độ tác vụ.
ExecutorService pool = Executors.newFixedThreadPool(4);

channel.basicConsume(
        "billing.orders.q",
        false,
        (consumerTag, delivery) ->
                pool.submit(() -> processEvent(delivery.getBody())),
        consumerTag -> {});
```

Đoạn trên còn **thiếu ACK** và bounded backlog, nên chỉ dùng để chỉ ra lỗi kiến trúc. Nếu thêm ACK trong worker async, vẫn chưa đảm bảo business completion order. Để giữ thứ tự, cần **một execution lane cho cùng business key**, hoặc kiểm tra version có tính nguyên tử tại DB.

## 7. Nhiều consumers trên cùng một queue: delivery FIFO không phải completion FIFO

### 7.1. Competing consumers

```mermaid
flowchart LR
    Q["billing.orders.q<br/>v1 → v2 → v3 → v4"] -->|"v1"| A["Consumer A<br/>DB chậm 600ms"]
    Q -->|"v2"| B["Consumer B<br/>DB nhanh 20ms"]
    Q -->|"v3"| A
    Q -->|"v4"| B
    A -->|"commit v1 trễ"| DB["Billing DB"]
    B -->|"commit v2 sớm"| DB
```

Đây là hình minh họa về cách **delivery có thể được phân phối**, không phải broker luôn chia 1–1 cố định. Prefetch, consumer priorities, tốc độ ACK và số consumer đang active ảnh hưởng kết quả.

Nếu A nhận v1, B nhận v2 và B commit ngay, bảng `orders_projection` có thể thấy version 2 trước version 1. Không phải RabbitMQ vi phạm FIFO enqueue.

### 7.2. Một channel chứa nhiều consumers có giải quyết không?

Không nên xem “đăng ký nhiều `basic.consume` trên cùng một channel” là cách bảo đảm business ordering:

- Java client dispatch các callbacks nhận trên cùng channel theo thứ tự **broker gửi**.
- Callback của consumer A có thể chặn việc dispatch callback B trên cùng channel nếu xử lý inline lâu.
- Nếu callback nhanh chóng delegate sang executor, **thứ tự hoàn tất vẫn mất**.
- Broker còn có consumer credit, priority và requeue; application không có bảo đảm business-level toàn cục.
- Giữ một consumer/channel dễ hiểu và dễ tránh ACK nhầm tag hơn.

### 7.3. Hai queue độc lập càng không có thứ tự toàn cục

Ví dụ `billing.created.q` chứa v1 và `billing.completed.q` chứa v3. Hai consumer groups riêng có thể xử lý v3 trước v1. Nếu require ordering per `orderId`, tách queue theo **event type** không đủ; cần cùng ordering lane/partition theo entity hoặc version-aware processing.

## 8. ACK, NACK, redelivery và thay đổi thứ tự quan sát

### 8.1. Consumer ACK không phải dấu chấm thứ tự toàn queue

Trong AMQP, mỗi delivery có `deliveryTag` thuộc **channel nhận**. ACK trên đúng channel cho biết consumer không cần broker giao lại delivery đó.

- `basicAck(tag, false)` ACK một delivery.
- `basicAck(tag, true)` ACK nhiều delivery chưa xác nhận có tag đến mốc.
- `basicNack(tag, false, true)` từ chối rồi yêu cầu requeue một delivery.
- `basicNack(tag, false, false)` từ chối không requeue; DLX nếu queue có cấu hình phù hợp, nếu không có thể discard.

**ACK tag 12 không chứng minh domain version 12 đã được ghi an toàn.** Delivery tag không phải version, event ID hay sequence publisher.

### 8.2. Requeue khiến client quan sát lại message

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant A as Consumer A
    participant B as Consumer B
    Q-->>A: v1
    Q-->>B: v2
    B->>B: DB commit v2
    B->>Q: ACK v2
    A->>Q: NACK v1, requeue=true
    Q-->>B: Redelivery v1
    B->>B: Xử lý lại v1
```

Về mặt nghiệp vụ, hoàn tất là **v2 trước v1**. Delivery v1 được requeue có thể được giao cho consumer khác; cờ `redelivered` giúp chẩn đoán nhưng **không phải số lần thử** và không chứng minh business transaction cũ đã hoặc chưa commit.

### 8.3. RabbitMQ có giữ vị trí requeue không?

RabbitMQ cố giữ message theo vị trí publish ban đầu hoặc vị trí gần đầu queue khi requeue, phụ thuộc concurrency và điều kiện queue. **Đừng xây logic trên giả định requeue luôn về cuối hay luôn về đầu theo mọi phiên bản/queue type**.

Điều quan trọng từ góc độ ứng dụng: với nhiều consumers, kể cả broker giữ cấu trúc queue có thứ tự, **delivery được consumer quan sát có thể đảo** do những consumer khác đang nhận, ACK/NACK và redeliver. Với yêu cầu nghiêm ngặt, hạn chế việc trả message lại queue bừa bãi và kiểm tra cơ chế đúng queue type/version.

### 8.4. Channel/connection bị đóng khi còn Unacked

Nếu consumer đã nhận v1, xử lý DB thành công nhưng mất kết nối trước khi ACK, broker có thể đưa v1 trở lại để consumer mới nhận. Khi đó có hai rủi ro:

1. **Duplicate:** v1 có thể được xử lý hai lần.
2. **Ordering:** v2/v3 đã được giao hoặc xử lý ở consumer khác, nên v1 đến lại sau.

Giải pháp là **idempotency theo eventId** và **kiểm tra version có transaction**, không chỉ trông đợi requeue.

### 8.5. Không NACK vòng lặp nóng để “đợi message trước”

Giả sử consumer nhận v3 nhưng database mới có version 1. Nếu code liên tục `basicNack(v3,true)`, v3 có thể được nhận lại rất nhanh, gây requeue storm, sử dụng CPU và làm chậm sự kiện v2.

Với gap version, nên có cơ chế **defer có giới hạn / retry delay / parking queue** hoặc lưu pending event theo entity và xử lý khi v2 đã commit, không quay vòng nóng vô hạn.

## 9. Message priorities và consumer priorities có thể thay đổi thứ tự

**Ưu tiên** là một chủ đề cùng chương, nhưng khác yêu cầu FIFO. Cần tách hai cơ chế:

### 9.1. Message priority

Message có `priority` trong AMQP properties; queue có thể áp chính sách ưu tiên để gửi message mới hơn nhưng mức priority cao trước message cũ.

```text
Enqueue order:
  A(priority=0), B(priority=0), C(priority=5)

Priority delivery có thể là:
  C, A, B

Đây là chức năng ưu tiên, không phải lỗi FIFO.
```

**Theo RabbitMQ 4.3 trở lên:**

- **Classic queue**: muốn bật priority queue, khai báo `x-max-priority` khi tạo queue. Dải priority hỗ trợ là 0–255 nhưng tài liệu khuyên chọn **ít mức** (thường 2–4) để giảm overhead.
- **Quorum queue**: hỗ trợ **strict message priorities** 0–31, **luôn bật**; không cần `x-max-priority`, trường đó áp dụng cho classic queue. Quorum queue phiên bản cũ hơn 4.3 có cơ chế phân lớp priorities khác (normal/high) nên không được áp nguyên quy tắc strict vào mọi bản.
- Message đã được prefetch/deliver tới consumer trước khi message ưu tiên cao xuất hiện **không bị broker thu hồi chỉ để xếp ưu tiên lại**.

Vì vậy, nếu chọn strict ordering, **không gắn các mức message priority khác nhau lên cùng chuỗi sự kiện cần FIFO**, đặc biệt khi queue type/quorum version có thể thực thi priority.

### 9.2. Consumer priority

Consumer priority chọn **consumer nào có quyền được ưu tiên nhận delivery**, không sắp lại thứ tự business versions. Consumer ưu tiên cao có thể nhận phần lớn message trong khi còn prefetch credit.

```java
Map<String, Object> consumerArguments =
        Map.of("x-priority", 5);

channel.basicConsume(
        "billing.orders.q",
        false,
        "",
        false,
        false,
        consumerArguments,
        deliverCallback,
        cancelCallback);
```

Đoạn trên minh họa **tùy chọn** consumer priority bằng overload `basicConsume`; không phải cách bảo đảm v1 được xử lý trước v2. Một consumer được ưu tiên vẫn có thể xử lý v1 chậm và consumer khác xử lý v2 sớm.

### 9.3. So sánh tóm tắt

| Cơ chế | Ưu tiên cái gì? | Có bảo đảm thứ tự domain? |
| --- | --- | --- |
| FIFO queue thông thường | Thứ tự enqueue/dequeue | Chỉ trong điều kiện producer/consumer phù hợp |
| Message priority | Message priority cao | **Không** nếu message cùng entity có priority khác nhau |
| Consumer priority | Consumer subscription được cấp delivery trước | **Không** |
| Single Active Consumer | Chỉ một consumer active nhận delivery | Gần hơn với trình tự tuần tự, nhưng còn async/requeue/failover |
| Partition per entity | Gán cùng entity vào cùng ordering lane | Có thể đạt per-key ordering nếu mỗi lane tuần tự và publisher không đảo |

## 10. Single Active Consumer: một consumer nhận, các consumer khác chờ

RabbitMQ hỗ trợ **Single Active Consumer (SAC)** cho queue. Có thể đăng ký nhiều consumer để dự phòng, nhưng tại một thời điểm broker chỉ cấp delivery cho **một consumer active** trên queue đó.

### 10.1. Luồng dự phòng

```mermaid
flowchart LR
    Q["billing.orders.ordered.q<br/>x-single-active-consumer=true"] --> ACTIVE["Consumer A<br/>ACTIVE"]
    Q -. "standby, chưa nhận" .-> B["Consumer B<br/>STANDBY"]
    Q -. "standby, chưa nhận" .-> C["Consumer C<br/>STANDBY"]
    ACTIVE -->|"cancel/disconnect"| FAIL["Broker chọn active mới"]
    FAIL --> B
```

Khi A không còn hoạt động, broker có thể chọn B làm active theo quy tắc queue type và consumer priorities. Điều này giúp **failover** mà không cần một instance duy nhất.

### 10.2. Khai báo SAC ở queue creation

Trong hạ tầng hoặc code provisioning, không phải user runtime tiêu thụ:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

public final class OrderedQueueProvisioning {

    public static void declare(Channel adminChannel)
            throws IOException {

        adminChannel.queueDeclare(
            "billing.orders.ordered.q",
            true,   // durable
            false,  // exclusive
            false,  // autoDelete
            Map.of(
                "x-queue-type", "quorum",
                "x-single-active-consumer", true)
        );
    }
}
```

**Lưu ý:**

- SAC khai báo bằng **queue argument**, **không bật/tắt bằng user policy**.
- Một queue đã tồn tại với arguments khác không được redeclare tùy ý; có thể gặp `PRECONDITION_FAILED`. Muốn đổi nên migration/cutover có kiểm soát.
- Trên quorum queue, `exclusive consumer` không phải cơ chế thay thế SAC; RabbitMQ không hỗ trợ exclusive consume theo cùng nghĩa classic queue.
- Cần kiểm tra queue type/version, consumer priority và các điều kiện activation của SAC khi chuyển active.

### 10.3. SAC chưa đủ nếu business code vẫn xử lý song song

```text
Một active consumer nhận:
  v1, v2, v3  (prefetch=10)

Listener delegate:
  worker-1 xử lý v1: 800ms
  worker-2 xử lý v2: 40ms
  worker-3 xử lý v3: 30ms

Commit order:
  v3 → v2 → v1
```

**SAC chỉ giới hạn nơi broker gửi delivery, không tự serialize việc xử lý sau callback.**

Nếu mục tiêu là hoàn tất đúng thứ tự, cần **sync listener (một execution lane)**, có thể thêm `prefetch=1` để giảm bất định, và thiết kế retry/failover đúng.

### 10.4. Failover còn cần idempotency

Nếu A đã commit v1 nhưng connection mất trước ACK, B khi thành active có thể nhận lại v1. Chống trùng bằng `eventId`, và chỉ xử lý v2 khi state DB đã ở version phù hợp.

Không hứa “SAC tạo exactly-once delivery”; nó giúp chọn một active consumer và giữ delivery ordering tốt hơn, nhưng không thay giao thức ACK, transaction hoặc retry.

## 11. Publisher confirms và consumer acknowledgements có thứ tự riêng

### 11.1. Publisher confirm sequence number không phải event version

Publisher có thể bật:

```java
channel.confirmSelect();

long seq1 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, true, props1, body1);

long seq2 = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, key, true, props2, body2);
```

`seq1` và `seq2` chỉ định **lần publish trên channel confirm mode**. Chúng không tự đồng nhất với `aggregateVersion=1/2` hoặc `consumer deliveryTag`.

RabbitMQ có thể xác nhận publish theo sequence, nhưng **confirm callbacks là bất đồng bộ** và đôi khi ACK/NACK đến không cùng thứ tự publish. Đừng dùng thứ tự nhận publisher ACK để xây domain ordering.

### 11.2. Confirm ACK không cho biết Billing đã xử lý

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant R as RabbitMQ
    participant B as Billing Consumer
    P->>R: Publish v1
    P->>R: Publish v2
    R-->>P: Publisher confirms
    R-->>B: Deliver v1
    B->>B: Commit v1
    B->>R: Consumer ACK v1
    R-->>B: Deliver v2
    B->>B: Commit v2
    B->>R: Consumer ACK v2
```

Phải tách kết quả:

- **Publisher confirm:** broker chấp nhận publish theo ngữ nghĩa broker/storage.
- **Mandatory return:** publish không route vào queue hợp lệ, có thể vẫn nhận confirm ACK.
- **Consumer ACK:** consumer báo đã xử lý delivery.
- **Business commit/version:** database ghi nhận trạng thái nghiệp vụ thật.

Nếu định tuyến sai v2 sang queue khác hoặc consumer ACK trước commit, confirm vẫn không sửa được ordering.

## 12. Java lab A: kiểm chứng FIFO với một publish channel và một consumer

Lab sau chủ động **cô lập topology**, không dùng queue production. Nó:

1. Mở một connection, một publisher channel và một consumer channel.
2. Tạo một queue **server-named, exclusive, non-durable** trên cùng connection.
3. Publish `eventIndex=0..11` tuần tự trên cùng channel tới queue qua **default exchange**.
4. Đợi publisher confirms, rồi đăng ký **một consumer** với `prefetch=1`, `autoAck=false`.
5. Mô phỏng công việc, ghi thứ tự **business completion**, ACK từng delivery.
6. So sánh list completion với `[0..11]` và dọn queue lab.

### 12.1. Dependency và điều kiện

Java 17+ và RabbitMQ Java client 5.x; ví dụ Maven:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Chạy RabbitMQ local trên `localhost:5672`. Dùng vhost/user lab có quyền `configure` để khai báo queue tạm. Những bản code dùng exchange/queue non-durable không được dùng để kết luận độ bền khi crash broker.

### 12.2. Source code đầy đủ

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SingleConsumerOrderingLab {
    private static final int COUNT = 12;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                    factory.newConnection("ordering-single-lab");
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            String queue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            publisher.confirmSelect();

            for (int i = 0; i < COUNT; i++) {
                byte[] payload = Integer.toString(i)
                        .getBytes(StandardCharsets.UTF_8);

                // Default exchange route theo tên queue.
                // Một owner thread publish tuần tự trên một channel.
                publisher.basicPublish(
                        "", queue, true, null, payload);
            }

            publisher.waitForConfirmsOrDie(10_000);

            List<Integer> completed =
                    new CopyOnWriteArrayList<>();
            CountDownLatch latch =
                    new CountDownLatch(COUNT);

            consumer.basicQos(1);

            String consumerTag = consumer.basicConsume(
                    queue,
                    false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        int index = Integer.parseInt(
                                new String(
                                    delivery.getBody(),
                                    StandardCharsets.UTF_8));

                        // Mô phỏng xử lý đồng bộ inline.
                        try {
                            Thread.sleep(30);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            consumer.basicNack(deliveryTag, false, true);
                            return;
                        }

                        // Production: DB commit phải xảy ra TRƯỚC ACK.
                        completed.add(index);
                        consumer.basicAck(deliveryTag, false);
                        latch.countDown();
                    },
                    tag -> System.out.println("Consumer cancelled: " + tag)
            );

            if (!latch.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Lab timed out before all ACKs");
            }

            List<Integer> expected =
                    new ArrayList<>();
            for (int i = 0; i < COUNT; i++) expected.add(i);

            System.out.println("Completed: " + completed);
            System.out.println("Expected:  " + expected);

            if (!expected.equals(completed)) {
                throw new AssertionError("Out-of-order completion!");
            }

            consumer.basicCancel(consumerTag);
            publisher.queueDelete(queue);
        }
    }
}
```

### 12.3. Kết quả kỳ vọng

```text
Completed: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
Expected:  [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
```

**Đây là kết quả dự kiến của lab, không phải kết quả đã chạy trong môi trường của bạn.**

Tại sao nó giữ thứ tự?

- Publish **tuần tự** trên một channel.
- Toàn bộ message có **cùng queue** làm đích.
- Một consumer nhận; không có competing subscriber.
- `prefetch=1` chặn cấp delivery mới trước ACK trước đó.
- Callback xử lý **inline**, không delegate ra pool.
- Không chủ động NACK/requeue hay dùng priority queue trong lab.
- Business completion được ghi trước ACK và không có database concurrency.

**Không suy ra exactly-once từ lab:** Khi broker/connection crash hoặc sau khi DB commit nhưng trước ACK, message có thể redeliver. Message persistent/quorum/confirm, idempotency và xử lý version vẫn phải được triển khai cho nghiệp vụ thật.

### 12.4. Một lưu ý về code mẫu

Để đơn giản, callback mô phỏng business bằng `Thread.sleep`, không có database, retry policy hoặc shutdown manager. Nếu bạn thay bằng DB call, hãy giữ transaction commit **trước ACK**, xử lý exception và lifecycle đúng. Không bắt exception rồi ACK dù DB đã rollback.

## 13. Java lab B: có hai consumer, thứ tự commit có thể đảo

Lab tiếp theo dùng một queue mới với cùng publisher channel. Để minh họa **out-of-order completion một cách dễ thấy**:

1. Publish 12 event theo thứ tự `0..11`.
2. Đăng ký consumer **slow** trước; cho nó nhận event đầu tiên rồi tạm dừng xử lý 900 ms.
3. Đăng ký consumer **fast** sau khi slow đã nhận event đầu tiên; fast xử lý các event tiếp theo trong 20 ms.
4. Quan sát thứ tự **business completion**, không chỉ thứ tự broker deliver.

### 13.1. Source code đầy đủ

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class CompetingConsumersOrderingLab {
    private static final int COUNT = 12;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection =
                    factory.newConnection("ordering-competing-lab");
             Channel publisher = connection.createChannel();
             Channel slow = connection.createChannel();
             Channel fast = connection.createChannel()) {

            String queue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            publisher.confirmSelect();

            for (int i = 0; i < COUNT; i++) {
                publisher.basicPublish(
                        "", queue, true, null,
                        Integer.toString(i)
                                .getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(10_000);

            CountDownLatch slowReceivedFirst =
                    new CountDownLatch(1);
            CountDownLatch allAcked =
                    new CountDownLatch(COUNT);
            List<String> completion =
                    new CopyOnWriteArrayList<>();

            slow.basicQos(1);
            fast.basicQos(1);

            String slowTag = slow.basicConsume(
                    queue, false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        int value = Integer.parseInt(
                                new String(delivery.getBody(),
                                        StandardCharsets.UTF_8));

                        slowReceivedFirst.countDown();
                        try {
                            Thread.sleep(900);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            slow.basicNack(deliveryTag, false, true);
                            return;
                        }

                        completion.add("slow:" + value);
                        slow.basicAck(deliveryTag, false);
                        allAcked.countDown();
                    },
                    tag -> System.out.println("slow cancelled"));

            if (!slowReceivedFirst.await(
                    5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Slow consumer didn't receive first delivery");
            }

            String fastTag = fast.basicConsume(
                    queue, false,
                    (tag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();
                        int value = Integer.parseInt(
                                new String(delivery.getBody(),
                                        StandardCharsets.UTF_8));

                        try {
                            Thread.sleep(20);
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            fast.basicNack(deliveryTag, false, true);
                            return;
                        }

                        completion.add("fast:" + value);
                        fast.basicAck(deliveryTag, false);
                        allAcked.countDown();
                    },
                    tag -> System.out.println("fast cancelled"));

            if (!allAcked.await(20, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Not all deliveries were ACKed");
            }

            System.out.println("Business completion:");
            for (String item : completion) {
                System.out.println("  " + item);
            }

            fast.basicCancel(fastTag);
            slow.basicCancel(slowTag);
            publisher.queueDelete(queue);
        }
    }
}
```

### 13.2. Kết quả có thể xuất hiện

```text
Business completion:
  fast:1
  fast:2
  fast:3
  ...
  fast:11
  slow:0
```

**Kết quả minh họa**, không phải cam kết exact timestamps. Ý chính là slow đã nhận index 0 trước, nhưng fast có thể commit index 1..11 trước khi slow commit 0. RabbitMQ vẫn có thể deliver theo enqueue FIFO.

### 13.3. Những điều cần rút ra

- **Hai channels nhận** và thực thi callbacks độc lập; Java client không đảm bảo completion ordering trên hai channels.
- **Prefetch=1 mỗi consumer** không khôi phục ordering nếu có **nhiều active consumers**.
- Thứ tự publish và enqueue **vẫn giữ**, nhưng business completion có thể đảo.
- Nếu business yêu cầu version 1 trước version 2, mô hình competing consumers trên một queue phải kèm version-aware state hoặc không dùng concurrency kiểu này.
- Code không test crash/requeue; khi có failure, ordering càng cần hợp đồng rõ.

**Không dùng lab có queue exclusive/non-durable làm phép thử durability/quorum.** Nó chỉ minh họa ranh giới thứ tự.

## 14. Spring AMQP: một listener đồng bộ chưa đủ nếu có nhiều replicas

### 14.1. Cấu hình một consumer trong một Spring container

```yaml
spring:
  rabbitmq:
    host: localhost
    listener:
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedBillingListener {

    private final BillingTransactionService service;

    public OrderedBillingListener(BillingTransactionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.orders.ordered.q")
    public void receive(String json) {
        // Sync: service phải commit DB trước khi return.
        service.processInOrderAndIdempotently(json);
        // Spring AUTO: container thường ACK sau return thành công.
    }
}
```

**`BillingTransactionService` là dependency ứng dụng phải triển khai thực tế.** Nếu cần class có thể compile, hãy cung cấp interface/service ở module thật; snippet này mô tả hợp đồng, không chứa xử lý DB giả.

Điểm cần phân biệt:

- Spring `AcknowledgeMode.AUTO` **không đồng nghĩa AMQP `autoAck=true`**: container thường ACK sau khi listener hoàn thành thành công.
- `prefetch=1` đặt giới hạn delivery chưa ACK ở một consumer.
- `concurrency=1`, `max-concurrency=1` giới hạn số consumers trong **container này**.
- **Nếu deployment có 5 Spring pods cùng cấu hình và cùng queue, broker vẫn thấy khoảng 5 competing consumer subscriptions.** Muốn chỉ một active consumer trên toàn queue phải phối hợp replicas hoặc bật SAC ở broker.
- Nếu listener gọi `CompletableFuture.runAsync(...)` rồi return, Spring có thể ACK **trước business commit** nếu không dùng async-return contract được framework hỗ trợ.

### 14.2. SAC cho nhiều replicas nhưng một active

Với `x-single-active-consumer=true` trên queue, nhiều Spring pods có thể đăng ký, nhưng broker cấp delivery cho một active subscription theo quy tắc SAC.

```text
billing.orders.ordered.q:
  pod-1: Consumer C1 → ACTIVE
  pod-2: Consumer C2 → WAITING
  pod-3: Consumer C3 → WAITING

pod-1 disconnect:
  broker chọn pod-2/pod-3 làm active mới
```

**Phải kiểm thử failover**: message Unacked từ active cũ có thể được redeliver; app mới cần idempotency và version guard. Nếu app cũ tiếp tục side effect do mạng phân vùng nhưng broker đã chuyển active, phải dựa vào DB transaction/lease/fencing khi cần xử lý quan trọng.

### 14.3. SMLC và DMLC có mô hình thread khác nhau

- **SMLC** sử dụng thread listener riêng cho consumer và hàng đợi nội bộ. Concurrency tùy `concurrentConsumers`/`maxConcurrentConsumers`.
- **DMLC** gọi listener trên RabbitMQ Java client dispatch threads; concurrency được điều khiển bằng `consumersPerQueue`.
- SMLC `concurrency="1-4"` là khoảng min/max; DMLC dùng một số nguyên cho consumer per queue.
- **Không suy số business threads từ prefetch** và không giả định DMLC có đúng một dedicated OS thread cho mỗi consumer.

Nếu yêu cầu strict ordering, hãy kiểm soát **số active subscriptions thực tế**, không chỉ thread names hoặc cấu hình một pod.

## 15. Thứ tự theo business key: thường quan trọng hơn FIFO toàn hệ thống

Nhiều hệ thống không cần tất cả event của mọi đơn hàng xử lý tuần tự. Chúng cần:

```text
Đơn ORD-A:
  A.v1 → A.v2 → A.v3   (giữ thứ tự)

Đơn ORD-B:
  B.v1 → B.v2 → B.v3   (giữ thứ tự)

Nhưng:
  A.v2 và B.v2 có thể xử lý song song.
```

**Thứ tự theo `aggregateId`** cho throughput tốt hơn serialize mọi event của toàn bộ hệ thống.

### 15.1. Chọn khóa và phiên bản đúng

Payload gợi ý:

```json
{
  "eventId": "evt-a-v3",
  "aggregateId": "ORD-A",
  "aggregateVersion": 3,
  "eventType": "order.completed.v1",
  "occurredAt": "2026-11-28T03:00:00Z",
  "payload": {
    "status": "COMPLETED"
  }
}
```

Ý nghĩa:

- `eventId` **ổn định khi retry** cùng sự kiện; dùng dedupe.
- `aggregateId` xác định nhóm phải xử lý tuần tự.
- `aggregateVersion` tạo thứ tự nhân quả **do nguồn nghiệp vụ chịu trách nhiệm**.
- `occurredAt` hữu ích chẩn đoán, **không thay version** vì clock skew.
- `eventType` giúp chọn converter/validator/routing versioned.

### 15.2. Partition queues theo business key

```mermaid
flowchart LR
    PUB["Order outbox publisher"] --> EX["orders.partitioned<br/>consistent hash/sharding"]
    EX -->|"hash(orderId) → shard 0"| Q0["orders.partition.0.q"]
    EX -->|"hash(orderId) → shard 1"| Q1["orders.partition.1.q"]
    EX -->|"hash(orderId) → shard 2"| Q2["orders.partition.2.q"]
    Q0 --> C0["One active consumer<br/>sequential processing"]
    Q1 --> C1["One active consumer<br/>sequential processing"]
    Q2 --> C2["One active consumer<br/>sequential processing"]
```

Có thể dùng **consistent hash exchange plugin** hoặc publisher tính shard key ổn định rồi route bằng direct exchange. Plugin và topology cần được cài/provision theo chính sách; đừng giả định `x-consistent-hash` có sẵn trên mọi broker.

Ví dụ hash đơn giản bằng producer:

```java
// Minh họa, không dùng hashCode() của object tùy ý
// khi thay đổi ngôn ngữ/rules giữa các services.
int shard = Math.floorMod(orderId.hashCode(), 3);
String routingKey = "orders.shard." + shard;

channel.basicPublish(
        "orders.partitioned",
        routingKey,
        true,
        properties,
        payload);
```

Để chạy, phải bind `orders.partitioned` tới ba queue theo keys trên. Trong hệ thống thật, cần **thuật toán hash và số shard ổn định trong thời gian migration**. Thay 3 thành 4 sẽ đổi shard của nhiều `orderId`, có thể phá thứ tự khi queue cũ chưa drain.

**Cực kỳ quan trọng:** Partitioning chỉ giữ mọi event cùng key vào một lane; nó **không tự sắp xếp** hai publisher channels đã phát v2 trước v1. Upstream vẫn cần outbox sequencing/single ordered publisher per key.

### 15.3. Khi cần scale shard count

Phương án migration:

1. Ghi lại shard mapping hiện tại và owner.
2. Tạm ngừng hoặc phối hợp việc publish các aggregates bị chuyển.
3. Đợi lane cũ xử lý đến watermark an toàn.
4. Chuyển routing version sang shard mapping mới.
5. Cho consumer lane mới hoạt động.
6. Đối soát `aggregateVersion` và missing events.
7. Có rollback không tạo hai active lanes cho cùng business key.

Thay binding live tùy ý trong khi hai lanes vẫn consume có thể làm các event của cùng order đi vào cả queue cũ và mới, phá ordering.

## 16. Database version guard: tuyến phòng thủ cuối

Ngay cả một queue + một channel + SAC cũng cần bảo vệ khi xảy ra retry, duplicate và failover. Một invariant hữu ích:

> Đối với mỗi `aggregateId`, database chỉ chấp nhận event version `v` khi trạng thái hiện tại đã hoàn tất version `v-1`. Event cùng `eventId` đã xử lý phải là no-op.

### 16.1. Thuật toán giao dịch

```text
BEGIN TRANSACTION

Đọc trạng thái/order projection và LOCK theo aggregateId.

Nếu eventId đã tồn tại trong processed_events:
    COMMIT (no-op), consumer ACK.

Nếu event.version <= lastAppliedVersion:
    Xác định duplicate/stale event;
    không ghi tác động nghiệp vụ lần nữa;
    lưu kết quả xử lý an toàn hoặc cảnh báo theo contract.

Nếu event.version == lastAppliedVersion + 1:
    Validate state transition.
    Áp dụng business changes.
    Cập nhật lastAppliedVersion = event.version.
    Ghi processed_events(eventId).
    COMMIT, rồi consumer ACK.

Nếu event.version > lastAppliedVersion + 1:
    ROLLBACK / defer có giới hạn;
    KHÔNG ACK như đã áp dụng;
    không NACK-requeue nóng vô hạn.
```

**Lưu ý domain-specific:** Một số aggregate phát nhiều event cùng version hoặc dùng sequence tách theo event type; khi đó thay invariant theo hợp đồng nguồn. Không copy công thức v-1 nếu version không được nguồn cam kết liền kề.

### 16.2. SQL minh họa guard nguyên tử

Giả sử có bảng trạng thái với `aggregate_id` và `last_version` đã khởi tạo ở 0:

```sql
-- Một transaction, kèm xử lý unique event_id ở processed_events.
UPDATE order_projection
SET
    status = :next_status,
    last_version = :event_version
WHERE
    aggregate_id = :aggregate_id
    AND last_version = :event_version - 1;
```

- **1 row updated**: version kế tiếp được chấp nhận, tiếp tục ghi `processed_events` và commit.
- **0 row updated**: có thể là duplicate, stale event, gap hoặc aggregate chưa tồn tại; **không kết luận cứ retry là xong**, cần đọc trạng thái và phân loại.
- Trong cùng transaction phải bảo đảm không để một side effect ngoài DB chạy hai lần (ví dụ payment capture cần idempotency key ở API đích).
- Với DB phù hợp, row lock/optimistic update và unique constraint giúp hai workers cạnh tranh không ghi đè version.

### 16.3. Kho lưu sự kiện đang chờ gap

Nếu v3 tới trước v2:

```text
DB lastVersion=1
Nhận v3:
  lưu pending_event(orderId, version=3, eventId) một cách bền
  và ACK message CHỈ SAU KHI pending_event đã commit an toàn

Nhận v2:
  commit v2 → lastVersion=2
  lấy pending v3 → commit v3 → lastVersion=3
```

Đây là một thiết kế **durable inbox**. Nếu ACK sau khi đã ghi an toàn vào inbox, nghiệp vụ có thể thực hiện sau mà không cần giữ delivery Unacked vô hạn. Phải có reprocessing worker, TTL/retention, metric gap age và cảnh báo khi v2 thực sự bị thiếu. Không tự ACK một event bị gap nếu chưa có cách lưu/khôi phục đáng tin cậy.

## 17. Các yếu tố điều tiết tải và độ tin cậy liên quan tới ordering

### 17.1. Prefetch và throughput

| Cấu hình | Tính chất | Phù hợp |
| --- | --- | --- |
| 1 consumer, `prefetch=1`, synchronous | Đơn giản nhất để commit tuần tự | Cần ordering chặt, throughput vừa |
| 1 consumer, `prefetch=20`, synchronous | Deliver nhiều nhưng commit vẫn tuần tự | Muốn giảm round trips, vẫn cần quan sát RAM/recovery |
| 1 consumer, `prefetch=20`, async pool 20 | Completion có thể đảo | Chỉ khi business key được serialize hoặc có guard |
| 10 consumers, `prefetch=1` | 10 deliveries có thể xử lý song song | Không giữ global commit order |
| SAC, `prefetch=1`, sync | Một active và một delivery chưa ACK | Ordering + failover, vẫn có redelivery |
| Shards theo orderId, một active/shard | Song song giữa keys, tuần tự trong key | Scale per-aggregate ordered processing |

**Không tăng consumer count vô hạn để giải quyết backlog** nếu SLA yêu cầu global FIFO. Thay đổi concurrency là quyết định về **ngữ nghĩa**, không chỉ hiệu năng.

### 17.2. Quorum queue không tự sửa thứ tự nghiệp vụ

Quorum queue replicate state theo majority để tăng độ bền. Nó **không biến hai active consumers thành một execution lane**, không xác nhận side effects và không biến priority messages thành FIFO.

RabbitMQ có **delivery limit** cho quorum queue: khi message bị redeliver quá giới hạn, có thể bị dead-letter/discard theo cấu hình. Điều này phải đưa vào runbook vì một event version cũ có thể ra khỏi queue chính trước khi event version mới được xử lý.

### 17.3. Không dùng ACK sớm để tránh backlog

Nếu consumer ACK v1 trước DB commit, rồi crash, broker xem v1 đã hoàn thành. Lần xử lý v2 có thể đến mà v1 chưa từng được ghi thành công. Sự cố này **không thể được khắc phục chỉ bằng cùng channel FIFO**.

Đúng hơn:

- Commit DB/idempotency trước consumer ACK.
- Retry có backoff/giới hạn và DLQ với owner.
- Nếu công việc dài, lưu durable inbox + ACK sau khi inbox commit, rồi workflow worker tuần tự xử lý.
- Monitor `lastAppliedVersion`, gap age và số pending per key.

### 17.4. Publisher timeout cũng có thể tạo duplicate

Publisher confirm timeout là **UNKNOWN**, không phải broker chắc chắn chưa nhận. Outbox có thể retry v2 với cùng `eventId`. Quorum replication giúp broker durability nhưng không thay idempotency business.

## 18. Failure matrix: đặt câu hỏi thứ tự ở từng lỗi

| Sự cố | Ảnh hưởng ordering | Kiểm soát |
| --- | --- | --- |
| Một publisher thread bị block, thread khác publish v3 trên channel khác | v3 có thể enqueue trước v2 | Ordered outbox per key, một owner cho cùng key |
| Exchange không route v2 vào queue | Consumer thấy v1 rồi v3 | `mandatory` returns, kiểm tra binding |
| Competing consumers A/B, A xử lý v1 chậm | B commit v2 trước v1 | SAC/một consumer hoặc DB version guard |
| Callback delegate executor pool | v3 commit sớm hơn v1 | Serialize per key, bounded pool + version guard |
| `basicNack(requeue=true)` cho v1 | v1 có thể được quan sát lại sau v2 | Retry design, idempotency/gap handling |
| Consumer crash sau commit v1 trước ACK | v1 redeliver duplicate | Unique eventId, no-op duplicate |
| Priority queue nhận v3 high priority | v3 được cấp trước v1 low priority | Không trộn priority trong sequence cần strict order |
| SAC active consumer mất kết nối | Standby trở active, Unacked có thể redeliver | Failover testing, fencing/idempotency |
| Quorum delivery limit đạt | v1 có thể sang DLQ trước v2 | DLQ alerts, block/repair gap |
| DB lock timeout khi xử lý v1 | v2 có thể được tiếp nhận trong pool khác | DB transaction/version check |
| Publisher confirmations đến không theo publish order | Cập nhật outbox sai nếu dựa vào confirm order | Correlate theo publishSeqNo/eventId |
| Thay số shards/routing hash khi còn backlog | Event cùng order ở hai queues | Drain + watermark/cutover có kiểm soát |
| Spring triển khai thêm 4 replicas | Từ 1 thành 5 competing consumers | SAC hoặc một active lane thực tế |
| Consumer ACK sớm | Event trước có thể mất business effect | ACK sau commit hoặc sau durable inbox commit |
| Queue TTL/overflow discard v2 | Gap v1→v3 xuất hiện | Retention, DLX và business reconciliation |

## 19. Quan sát và chẩn đoán FIFO thực tế

### 19.1. Metrics trên broker

```bash
# Kiểm tra queue, số consumer và Ready/Unacked.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# Xem consumer subscriptions.
rabbitmqctl list_consumers -p /

# Xem các channel cùng số consumer/Unacked.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Kiểm tra bindings.
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key
```

Các trường CLI phụ thuộc RabbitMQ version. Dùng help của bản thực tế. **Không có metric broker nào tự chứng minh database đã commit event theo version 1→2→3** nếu không instrument business state.

### 19.2. Metric ở ứng dụng mới xác nhận thứ tự nghiệp vụ

Cần ghi các trường:

```text
eventId=evt-1001-v2
aggregateId=ORD-1001
aggregateVersion=2
publisherChannelGeneration=11
publishSeqNo=205
queue=billing.orders.ordered.q
consumerTag=billing-ordered-1
redelivered=false
lastAppliedVersionBefore=1
result=COMMITTED
lastAppliedVersionAfter=2
dbTransactionId=...
```

Không log full payload nhạy cảm. Theo dõi:

- `ordering_gap_count`: số sự kiện version vượt `lastVersion+1`.
- `ordering_gap_oldest_age`: tuổi gap lâu nhất.
- `duplicate_event_count`: số eventId đã xử lý.
- `stale_version_count`: event version đã cũ.
- `out_of_order_completion_count`: số lần commit version khác kỳ vọng.
- `business_commit_latency_p95/p99`.
- `redelivery_rate`, `messages_unacknowledged`, `dlq_depth`.
- `active_consumer_count` và SAC active/standby status nếu có.
- `publisher_return_rate` và `publisher_confirm_unknown_count`.

Các tên metrics là **gợi ý instrument ứng dụng**, không phải tên RabbitMQ exporter có sẵn nguyên dạng.

### 19.3. Phân biệt log delivery với log commit

Nếu thấy:

```text
12:00:00.010 Delivered v1
12:00:00.011 Delivered v2
12:00:00.050 Committed v2
12:00:00.700 Committed v1
```

broker có thể giao đúng thứ tự, nhưng application **hoàn tất ngược**. Đừng dùng log delivery để tuyên bố “đã xử lý có thứ tự”; phải đo **DB commit/event version**.

## 20. Bài kiểm thử có chủ đích

Không chỉ chạy hàng trăm message rồi thấy “đúng” một lần. Các test quan trọng:

1. **Single channel/single consumer:** publish 0..N, verify completion list đúng thứ tự.
2. **Same channel/multiple consumer:** bật nhiều subscriptions và delay khác nhau, chứng minh thứ tự completion có thể đảo.
3. **Two publisher channels:** phát A1,A2 và B1,B2 đồng thời, verify **mỗi sequence cục bộ** vẫn đúng enqueue nhưng **không giả định order gộp**.
4. **Prefetch:** cùng một consumer, thử prefetch 1 và 20 với synchronous vs async processing.
5. **NACK/requeue:** gây exception ở v1, theo dõi redelivery và gap.
6. **Connection loss:** commit v1 rồi chặn consumer ACK, reconnect, verify idempotency.
7. **Priority queue:** publish A low, B high trước khi consume, verify priority có thể đổi delivery order.
8. **SAC failover:** tạo hai consumers, chỉ một active; kill active, verify standby lên và không tạo duplicate side effect.
9. **Outbox publisher failure:** kill publisher sau DB commit trước confirm, replay cùng event ID, verify consumer dedupe.
10. **Shard migration:** giả lập đổi routing mapping, chứng minh cần drain/watermark.
11. **Gap event:** cố gửi v3 trước v2; DB guard phải từ chối/defer v3.
12. **Quorum delivery limit/DLQ:** khiến v1 liên tục fail; verify version gap được alert và operator có cách replay.

**Không fault-inject trên production cluster.** Dùng vhost/broker test riêng, theo dõi topology và thời điểm thử nghiệm.

## 21. Bài tập và đáp án

**Câu 1.** Publisher trên một channel lần lượt gửi v1, v2, v3 cùng routing key tới một queue FIFO. Có bảo đảm thứ tự enqueue không?

**Đáp án:** Có, khi publish tuần tự trên **cùng AMQP channel** và cả ba message đều route vào queue đó.

**Câu 2.** Có hai publisher channels: P1 gửi A1→A2, P2 gửi B1→B2. Có chắc queue nhận A1,A2,B1,B2 không?

**Đáp án:** Không. Hai chuỗi có thể xen kẽ; chỉ quan hệ A1 trước A2 và B1 trước B2 có bảo đảm cục bộ theo channel.

**Câu 3.** Một queue FIFO có hai consumers. C1 nhận v1 xử lý 500 ms, C2 nhận v2 xử lý 20 ms. DB có thể commit v2 trước không?

**Đáp án:** Có. FIFO của enqueue/delivery không đồng nghĩa FIFO của business commit khi nhiều active consumers.

**Câu 4.** Cùng một Java consumer/channel nhận v1,v2,v3 và callback xử lý inline đồng bộ, prefetch=10. Có bắt buộc commit đảo không?

**Đáp án:** Không. Java client dispatch có thứ tự trên channel; xử lý inline tuần tự có thể giữ completion order dù nhiều delivery đang Unacked. Prefetch 1 là lựa chọn dễ suy luận hơn.

**Câu 5.** Một consumer và prefetch=1 có loại bỏ mọi duplicate sau crash không?

**Đáp án:** Không. Crash sau DB commit trước ACK có thể redeliver v1. Cần dedupe theo eventId.

**Câu 6.** Một consumer nhận v1,v2,v3, nhưng callback `pool.submit` cho ba threads. Vì sao thứ tự DB có thể đảo?

**Đáp án:** Worker execution không bị serialize theo thứ tự callback; v3 có thể hoàn tất trước v1.

**Câu 7.** SAC có ba subscribers, một active. Có ba business workers xử lý song song không?

**Đáp án:** Không suy ra như vậy. SAC chỉ cấp delivery cho một consumer active; listener đó vẫn có thể delegate nhiều worker, nên cần thêm concurrency constraint.

**Câu 8.** Spring Boot đặt `simple.concurrency=1`, ứng dụng có 6 pods cùng consume queue. Có một active consumer toàn hệ thống chưa?

**Đáp án:** Chưa. Có thể có 6 subscriptions; dùng SAC hoặc chỉ một replica nhận nếu muốn một active.

**Câu 9.** Quorum queue có strict priorities và các message cùng order có priority 1, 5, 2. Có bảo đảm order version không?

**Đáp án:** Không; priority có thể làm dispatch khác FIFO. RabbitMQ 4.3+ quorum queues có strict priority 0–31.

**Câu 10.** Cờ `redelivered=true` có phải bằng chứng consumer cũ đã commit DB không?

**Đáp án:** Không. Nó chỉ cho biết broker đánh dấu delivery có thể được giao trước đó; cần eventId/idempotency và DB state.

**Câu 11.** Consumer nhận v3 trong khi `lastAppliedVersion=1`. Có nên cứ `basicNack(requeue=true)` tới khi v2 xuất hiện không?

**Đáp án:** Không. Có thể requeue loop. Dùng retry delay có giới hạn hoặc durable inbox chờ gap và alert thiếu v2.

**Câu 12.** Một queue được route từ nhiều exchange. Một producer dùng đúng một channel. Điều gì được bảo đảm?

**Đáp án:** Từ producer channel đó, các publish vào cùng queue được enqueue theo publish order. Không có total order bảo đảm giữa các publisher channels khác nhau.

**Câu 13.** Bật publisher confirms rồi nhận confirm v3 trước v2. RabbitMQ có đang enqueue sai thứ tự không?

**Đáp án:** Không suy ra. Publisher confirm timing khác queue enqueue order; cần correlate sequence numbers, không dùng thứ tự ACK để kiểm tra FIFO.

**Câu 14.** Tại sao `deliveryTag=3` không thể dùng làm `aggregateVersion=3`?

**Đáp án:** Delivery tag chỉ có phạm vi channel và tăng theo deliveries nhận, không phải số version domain; reconnect/channel mới tạo tag namespace mới.

**Câu 15.** Hai queue phân loại `orders.created` và `orders.paid` có giữ thứ tự toàn order không?

**Đáp án:** Không. Mỗi queue có consumer/latency riêng. Cần cùng ordering lane hoặc version guard.

**Câu 16.** Khi thay hash từ 3 shards thành 4 shards, cùng orderId có thể đổi queue không?

**Đáp án:** Có. Nếu queue cũ chưa drain, event cùng entity có thể xử lý song song; cần kế hoạch cutover với watermark.

**Câu 17.** Tại sao cần idempotency khi có SAC và quorum queue?

**Đáp án:** Quorum bảo vệ replicated queue, SAC chọn một active, nhưng ACK có thể thất lạc/failover gây redelivery duplicate; database cần idempotency.

**Câu 18.** Consumer nhận event version 7 nhưng DB đang ở version 5. Một bản inbox bền giúp gì?

**Đáp án:** Lưu event v7 an toàn, ACK sau commit vào inbox, chờ v6 rồi áp dụng v7 theo thứ tự; cần monitor/alert khi v6 thiếu.

**Câu 19.** Message v1 có TTL hết hạn trước khi được consumer nhận. V2 vẫn còn. Có thể xử lý v2 hợp lệ theo version guard không?

**Đáp án:** Nếu invariant yêu cầu v1 trước, không. Phải tìm/khôi phục v1 hoặc có chính sách bỏ qua transition có chủ đích và audit rõ ràng.

**Câu 20.** Chọn giữa một queue FIFO toàn cục và 16 partition queues theo orderId như thế nào?

**Đáp án:** Nếu cần strict total order cho mọi event thì dùng một ordered lane; nếu chỉ cần per-order ordering, partition có thể tăng parallelism giữa keys nhưng đòi routing ổn định và từng lane xử lý tuần tự.

**Câu 21.** Chỉ dựa vào `messages_ready=0` có chứng minh version 1..N đều đã commit đúng thứ tự không?

**Đáp án:** Không. Message có thể Unacked, vào DLQ, bị TTL loại hoặc được ACK sớm; phải đối soát với DB version/business state.

**Câu 22.** Consumer priority và message priority giống nhau không?

**Đáp án:** Không. Consumer priority chọn subscriber ưu tiên nhận; message priority thay đổi lựa chọn message để dispatch. Cả hai không tự bảo đảm thứ tự domain.

## 22. Checklist triển khai thứ tự an toàn

- **Đã viết rõ loại thứ tự cần giữ:** total FIFO toàn hệ thống hay chỉ per `aggregateId`?
- **Đã xác định nguồn của `aggregateVersion`** và transaction phát sự kiện?
- **Một publisher owner cho mỗi ordering lane** hoặc có cách đảm bảo publish không đảo trên nhiều channels?
- **Cả chuỗi events cùng key route vào đúng queue/lane**, không có binding/gap sai?
- **Không dùng shared channel để concurrent publish không đồng bộ**?
- **Đã xác nhận queue type và message priority behavior theo RabbitMQ version**?
- **Có đúng số active consumers thực tế**, bao gồm mọi pod/replica?
- **Có SAC khi cần standby**, được bật ở queue declaration và đã kiểm thử failover?
- **Listener xử lý đồng bộ hoặc serialize theo key**, không `runAsync` fire-and-forget rồi ACK?
- **Prefetch hữu hạn**, đặt 1 khi cần đơn giản hóa trình tự delivery/ACK?
- **ACK sau DB commit**, có idempotency theo eventId và unique constraint?
- **Có version guard nguyên tử trong DB**, xử lý duplicate/stale/gap rõ ràng?
- **Có chiến lược retry có delay**, không NACK requeue vô hạn khi gặp gap?
- **Có DLX/DLQ và owner xử lý**, không để event version cũ mất âm thầm?
- **Đã kiểm thử channel/connection loss**, active consumer failover và UNKNOWN publish confirm?
- **Có kiểm tra publisher returns** nếu contract cần mọi version tới cùng queue?
- **Có watermark/drain plan trước khi scale shards**, tránh double active lanes?
- **Có metrics gap/version/commit order**, không chỉ log delivery order?
- **Đã có runbook đối soát Order DB → Outbox → RabbitMQ → Billing DB** khi thiếu event?
- **Đã kiểm soát quyền, secrets, TLS**, không log payload nhạy cảm chỉ để debug ordering?

## 23. Tổng kết

**Bảo đảm thứ tự trong phạm vi một channel và một queue của RabbitMQ là bảo đảm có điều kiện, không phải cam kết mọi tác vụ nghiệp vụ sẽ hoàn thành đúng thứ tự.**

- **Publisher:** Publish tuần tự trên **một channel** vào **cùng queue** thì các message được enqueue theo thứ tự đó. Nhiều channels/connections có thể xen kẽ.
- **Queue:** FIFO mô tả enqueue/dequeue thông thường; priorities và redeliveries có thể thay đổi thứ tự quan sát.
- **Consumer:** Java client giữ callback dispatch order trên cùng channel; **nhiều active consumers hoặc async business workers** có thể commit/ACK out-of-order.
- **Thiết kế đơn giản:** một active consumer, callback đồng bộ, `prefetch=1`, ACK sau business commit; dùng **SAC** nếu cần dự phòng.
- **Thiết kế scale:** partition theo stable business key, một ordered lane per shard, cộng **eventId, aggregateVersion, version guard và durable inbox/outbox**.
- **Độ tin cậy:** publisher confirms, mandatory returns, manual consumer acknowledgements, retry/DLX, quorum queue, idempotency và vận hành cluster giải quyết các rủi ro khác nhau; không cơ chế nào riêng lẻ tạo exactly-once business ordering.

**Câu hỏi quyết định:** *Bạn muốn broker giao message theo đúng thứ tự, hay database ghi nhận nghiệp vụ theo đúng thứ tự?* Câu thứ hai đòi hỏi bảo vệ ở **application và database**, ngay cả khi RabbitMQ đã làm đúng phần việc của mình.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Queues: Message Ordering and Preserving Message Order](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Broker Semantics: Message Ordering](https://www.rabbitmq.com/docs/semantics)
- [RabbitMQ — Consumers: Concurrency and Single Active Consumer](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements and Requeue](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide: Thread Safety and Consumer Dispatch](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Publishers, Mandatory Returns and Routing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Asynchronous Consumer and Prefetch](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html)
