# Requeue, redelivery và thay đổi thứ tự quan sát trong RabbitMQ

## 1. Khi FIFO vẫn cho kết quả “B được xử lý trước A”

Order Service phát hai sự kiện theo trình tự:

~~~text
A = OrderCreated(orderId=O-1001, version=1)
B = OrderPaid(orderId=O-1001, version=2)
~~~

Publisher dùng **một AMQP channel**, exchange định tuyến A rồi B vào queue `orders.events`. Consumer A nhận A, gặp lỗi database rồi NACK với `requeue=true`. Trong lúc đó consumer B đã nhận và commit B. Sau đó A mới được giao lại.

~~~text
11:00:00.001  Publisher publish A rồi B
11:00:00.010  Consumer-1 nhận A (unacked)
11:00:00.011  Consumer-2 nhận B (unacked)
11:00:00.020  Consumer-2 COMMIT B và ACK
11:00:00.030  Consumer-1 NACK A với requeue=true
11:00:00.050  Consumer-2 nhận lại A, redelivered=true
11:00:00.060  Consumer-2 COMMIT A và ACK
~~~

Không nhất thiết RabbitMQ đã “làm sai FIFO”. Queue có thể enqueue theo thứ tự A → B; **consumer commits** lại theo B → A vì cạnh tranh giữa handlers và requeue.

Bài thuộc chương **Thứ tự và ưu tiên** của module xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, bao gồm exchange, queue, binding/routing và thực hành Java Client/Spring AMQP. Các khái niệm publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm cũng ảnh hưởng tới tình huống này.

### Mục tiêu

Học xong, bạn có thể:

1. Phân biệt **publish order, enqueue order, delivery order và business commit order**.
2. Giải thích ranh giới FIFO khi dùng nhiều publisher channels, competing consumers và prefetch.
3. Dự đoán hậu quả của `basicAck`, `basicNack(requeue=true)`, `basicReject`, `basicRecover` và đóng channel với unacked deliveries.
4. Phân biệt broker redelivery với publisher republish và logical duplicate.
5. Đọc `redelivered` đúng, không sử dụng nó để chứng minh sự kiện đã được xử lý.
6. Thiết kế retry/backoff/DLX và kiểm soát poison-message loop.
7. Hiểu sự khác nhau giữa classic queue, quorum queue, Single Active Consumer (SAC) và message priorities.
8. Viết Java Client/Spring AMQP consumers minh họa thứ tự xử lý và cơ chế bảo vệ.
9. Bảo toàn per-key ordering bằng version validation, partitioning và idempotency.
10. Thiết kế các bài lab để **quan sát** chứ không giả định RabbitMQ luôn redeliver ở một vị trí cố định.

> **Quy tắc cốt lõi:** FIFO của queue không đồng nghĩa với *business effects exactly-once and in order*. Requeue có thể tạo delivery lặp và thay đổi thứ tự mà ứng dụng quan sát hoặc commit.

## 2. Bốn loại thứ tự phải tách bạch

| Tầng | Ai quyết định? | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Publish order** | Các lời gọi trên publisher channel | `publish(A) → publish(B)` | Nhiều channels không có thứ tự toàn cục |
| **Enqueue order** | Exchange/binding và queue | Queue lưu A trước B | Có thể xen kẽ messages từ nhiều publisher channels |
| **Delivery order** | Queue và consumer scheduler | A gửi tới C1, B tới C2 | Competing consumers, priority và redelivery ảnh hưởng |
| **Processing/commit order** | Handler, transaction, external API | B commit trước A | Broker không điều phối thứ tự commit ngoài RabbitMQ |

Điểm quan trọng: số thứ tự **delivery tag** của AMQP không phải sequence nghiệp vụ. Tag chỉ tăng trên một consumer channel để ACK/NACK; nếu message requeue rồi sang channel khác, nó nhận delivery tag theo channel mới.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as RabbitMQ Queue
    participant C1 as Consumer 1
    participant C2 as Consumer 2
    participant DB as Business Database
    P->>Q: Publish A (version 1)
    P->>Q: Publish B (version 2)
    Q-->>C1: Deliver A, redelivered=false
    Q-->>C2: Deliver B, redelivered=false
    C2->>DB: COMMIT B
    C2->>Q: ACK B
    C1->>Q: NACK A, requeue=true
    Q-->>C2: Deliver A again, redelivered=true
    C2->>DB: Check version, then apply/defer A
    C2->>Q: Settle A
~~~

Sơ đồ là **một lịch thực thi có thể xảy ra**, không khẳng định broker luôn giao A cho C2. Khi B đã commit, bất kỳ lựa chọn requeue position nào cũng không thể “hoàn tác thứ tự commit”.

## 3. FIFO mặc định của RabbitMQ — đúng trong phạm vi nào?

Theo RabbitMQ Queues Guide:

- Message được publish qua **một publisher channel** được enqueue theo thứ tự publish vào mỗi queue được route tới.
- Khi publish đồng thời từ **nhiều connections/channels**, các chuỗi độc lập có thể bị xen kẽ.
- RabbitMQ cố cung cấp FIFO ở mức dequeue/delivery.
- Message priorities, nhiều active consumers và redelivery ảnh hưởng thứ tự được **từng consumer** quan sát.

~~~text
Một publisher channel:
  publish A -> publish B -> publish C

Một queue không priority:
  enqueue A -> B -> C

Một consumer xử lý đồng bộ, prefetch=1, không lỗi:
  receive A -> commit A -> ACK A
  receive B -> commit B -> ACK B
  receive C -> commit C -> ACK C
~~~

Phía ngược lại, chỉ cần một consumer async hoặc hai competing consumers là **order commit có thể đổi** dù RabbitMQ giao theo FIFO.

### 3.1. Một event tới nhiều queues không có thứ tự commit chung

Fanout/topic exchange có thể đưa cùng A, B vào cả `billing.events` và `audit.events`. Mỗi queue có consumer riêng. Billing có thể commit B trước A, Audit có thể commit A trước B. Không có một đồng hồ transaction chung cho tất cả subscribers.

## 4. ACK/NACK và cách chúng thay đổi vòng đời message

| API | Ý nghĩa | Tác động đến ordering |
| --- | --- | --- |
| `basicAck(tag,false)` | ACK một delivery | Hoàn tất delivery đó; không còn chờ requeue |
| `basicAck(tag,true)` | ACK mọi unacked deliveries có tag ≤ tag trên channel | Nguy hiểm nếu chưa commit hết nhóm |
| `basicNack(tag,false,true)` | NACK một delivery và yêu cầu requeue | Message trở lại để giao, có thể xen với messages mới |
| `basicNack(tag,true,true)` | NACK nhiều unacked deliveries ≤ tag, requeue | Cả nhóm có thể được giao lại, khó suy luận commit order |
| `basicNack(tag,false,false)` | NACK không requeue | Có thể dead-letter nếu có DLX hoặc drop |
| `basicReject(tag,true)` | Reject một delivery và requeue | Lần giao lại có thể khác thứ tự; quorum counter khác basic.nack ở 4.3+ |
| `basicReject(tag,false)` | Reject một delivery, không requeue | Có thể dead-letter |
| `basicRecover(true)` | Yêu cầu broker requeue unacked deliveries của channel | Tạo redelivery, ảnh hưởng thứ tự quan sát |
| Đóng channel khi còn unacked | Broker có thể requeue deliveries chưa ACK | Consumer khác nhận rồi commit theo lịch mới |

Ví dụ:

~~~java
channel.basicAck(deliveryTag, false);          // ACK một
channel.basicNack(deliveryTag, false, true);   // Requeue một
channel.basicNack(deliveryTag, false, false);  // NACK -> DLX nếu có
channel.basicReject(deliveryTag, true);        // Reject + requeue
~~~

**Không ACK/NACK trên channel khác channel đã nhận delivery**. Delivery tag `17` của channel A không xác định message trên channel B.

### 4.1. `basicCancel` không giải quyết những delivery còn unacked

`basicCancel(consumerTag)` ngừng nhận delivery mới nhưng không tự ACK/NACK các delivery đã được cấp. Nếu handler vẫn chạy, nó có thể ACK trên channel còn mở. Nếu channel đóng khi còn unacked, broker có thể requeue. Graceful shutdown cần drain in-flight, ACK sau commit và xử lý timeout theo hợp đồng.

## 5. Vị trí requeue: không phải luôn “cuối hàng”

RabbitMQ Broker Semantics mô tả rằng từ phiên bản 2.7.0, broker giữ message theo publication order trong cấu trúc queue, ngay cả khi có requeue hoặc channel close. RabbitMQ Acknowledgements Guide cũng giải thích requeue được đặt tại **vị trí ban đầu nếu có thể**, hoặc **gần đầu queue hơn** tùy deliveries/concurrency đồng thời.

Vì vậy hai khẳng định sau đều **không chính xác**:

- “`basicNack(..., true)` chắc chắn đẩy message xuống cuối queue.”
- “`basicNack(..., true)` chắc chắn message được giao ngay lập tức ở lần callback tiếp theo trong mọi môi trường.”

### 5.1. Ví dụ cùng enqueue nhưng khác commit

~~~text
Queue trước dispatch: [A, B, C]
Consumer 1 giữ A (unacked)
Consumer 2 giữ B, xử lý thành công và ACK
Consumer 1 NACK A, requeue=true
Broker lại giao A, trong lúc B đã commit

Enqueue order gốc: A -> B
Commit order nhìn thấy: B -> A
~~~

Vị trí requeue không thể làm thay đổi một commit đã xảy ra. Nếu B cần A, xử lý nghiệp vụ phải kiểm tra version/predecessor thay vì dựa vào vị trí queue.

### 5.2. Hot loop khi A liên tục lỗi

~~~text
A (delivery đầu) -> NACK requeue=true
A (redelivery)   -> NACK requeue=true
A (redelivery)   -> NACK requeue=true
...
~~~

Một poison message có thể xuất hiện lặp rất nhanh, lãng phí CPU/network và đẩy B/C vào trạng thái chờ. Requeue tức thời **không tự có backoff**. Dùng bounded retry, delayed retry hoặc DLQ.

## 6. `redelivered` là metadata của broker delivery

Java Client:

~~~java
boolean redelivered =
    delivery.getEnvelope().isRedeliver();

long deliveryTag =
    delivery.getEnvelope().getDeliveryTag();

String eventId =
    delivery.getProperties().getMessageId();
~~~

`redelivered=true` nghĩa broker đánh dấu delivery đã từng được giao rồi quay lại queue. Nó **không chứng minh handler trước đã chạy**: có thể connection mất trước khi callback nhận message.

`redelivered=false` cho biết lần giao đầu của **broker message này**, nhưng publisher có thể publish cùng logical event lần nữa sau khi mất confirm. Publication mới có delivery đầu tiên `false` dù event nghiệp vụ đã được xử lý.

| Giá trị | Đọc đúng | Suy luận sai |
| --- | --- | --- |
| `true` | Đây là delivery lại của broker message | Event chắc chắn đã commit |
| `false` | Lần đầu giao broker message hiện tại | Business event chắc chắn unique |

**Không** dùng flag để ACK bỏ message, làm khóa dedupe hay đếm retry attempts. Phải có business `eventId`, durable inbox/state và idempotency.

## 7. Prefetch quyết định bao nhiêu message có thể “vượt trước”

~~~java
channel.basicQos(1);
channel.basicConsume(
    "orders.events",
    false, // manual ACK
    callback,
    cancelCallback
);
~~~

`basicQos(1)` giới hạn một delivery unacked **cho mỗi consumer** theo RabbitMQ semantics. Nếu consumer xử lý đồng bộ, ACK xong A mới được cấp B, đây là cơ sở dễ suy luận về thứ tự.

Nhưng **prefetch=1 không bảo đảm global processing order khi có nhiều active consumers**. C1 có thể giữ A, C2 giữ B; B có thể commit trước A.

### 7.1. Prefetch lớn hơn 1

Với prefetch=10, consumer có thể giữ A..J đang unacked. Nếu handler dispatch qua thread pool, B có thể hoàn tất trước A ngay cả khi callback nhận A trước B. Consumer process cần dùng serial executor hoặc transaction version guard nếu strict ordering là yêu cầu.

Spring AMQP từ phiên bản 2.0 sử dụng default prefetch **250**. Tài liệu Spring khuyên **đặt về 1** khi cần strict order, nhưng cũng cần giảm concurrency và tránh async processing phá thứ tự.

| Prefetch | Lợi ích | Cạm bẫy |
| --- | --- | --- |
| `1` | Dễ suy luận, ít unacked | Giảm throughput với I/O chậm |
| `5–20` | Tăng utilization | Cần quản lý công việc đồng thời |
| `250` | Throughput tốt cho consumer phù hợp | Có thể giữ nhiều body trong RAM, reorder khi async |
| `0` | Không giới hạn số outstanding theo QoS | Nguy cơ quá tải client |

## 8. Hai competing consumers: nhận theo FIFO, commit có thể đảo

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Database
    P->>Q: Publish A, then B
    Q-->>C1: Deliver A (unacked)
    Q-->>C2: Deliver B (unacked)
    Note over C1: Lỗi DB / đang chờ
    C2->>DB: Commit B
    C2->>Q: basicAck(B)
    C1->>Q: basicNack(A, false, true)
    Q-->>C2: Redeliver A (hoặc C1)
    C2->>DB: Kiểm tra version trước commit A
    C2->>Q: Settle A
~~~

Với competing consumers, broker không biết rằng `version=2` chỉ được apply sau `version=1`. Ứng dụng có thể:

- Chỉ cho **một active consumer** xử lý queue và đặt prefetch=1.
- Hoặc partition theo entity key, mỗi partition được xử lý nối tiếp.
- Hoặc dùng database version/predecessor validation và defer sự kiện chưa đủ điều kiện.
- Hoặc dùng streams/super streams nếu cần offset, replay và per-partition ordering.

Một log “RECEIVED B” xuất hiện trước log “RECEIVED A” chưa đủ chứng minh broker dispatch B trước A: hai hosts có clock drift, logging async và network delay.

## 9. Nhiều publisher channels: không có total order toàn cục

Giả sử hai publisher cùng gửi vào `orders.events`:

~~~text
Publisher channel P1: A1 -> A2 -> A3
Publisher channel P2: B1 -> B2 -> B3
~~~

Mỗi channel có trình tự riêng, nhưng các chuỗi có thể được enqueue xen kẽ:

~~~text
Một enqueue order hợp lệ: A1, B1, B2, A2, A3, B3
Một enqueue order khác: B1, A1, A2, B2, B3, A3
~~~

Không dùng publisher confirm sequence number làm **global order**: sequence chỉ thuộc một publisher channel. Publisher confirms cũng không cho biết một event đã được consumer commit.

Khi hai services có thể thay đổi cùng `orderId`, cần có **nguồn sequence/version chung** (ví dụ database version), single writer hoặc partitioning theo key. “Cùng queue” không giải quyết race giữa independent producers.

## 10. Connection recovery tạo redelivery kể cả khi không gọi NACK

Với manual ACK:

~~~text
T0 Consumer A nhận event E.
T1 A commit database thành công.
T2 A gửi ACK nhưng socket mất trước khi broker nhận.
T3 Broker đóng channel, requeue E vì còn unacked.
T4 Consumer B nhận E với redelivered=true.
~~~

Nếu consumer B thực hiện side effect lần hai, nghiệp vụ có thể bị sai. Nhưng trong một sự cố khác, A có thể chết **trước cả khi chạy handler**; broker vẫn redeliver E với flag true.

Để tránh mất và trùng:

- ACK sau khi business transaction commit.
- Có transactional inbox/unique event ID hoặc idempotent operation.
- Không ACK bỏ delivery chỉ vì `redelivered=true`.
- Đừng dùng delivery tag làm khóa dedupe: tag chỉ có nghĩa trong channel.
- Có recovery/timeout policy và metrics redelivery.

### 10.1. Graceful shutdown

`basicCancel(consumerTag)` không tự settle delivery đã nhận. Khi shutdown:

1. Dừng intake hoặc hủy subscription.
2. Đợi in-flight handlers hoàn tất trong deadline.
3. ACK những xử lý đã commit.
4. Những delivery còn unacked khi channel đóng có thể quay lại queue.
5. Khi restart, dùng inbox/idempotency để tránh double effects.

Không bật auto-ACK chỉ để “hết Unacked nhanh”: điều đó có thể làm **mất** message khi handler chết sau khi broker đã coi delivery hoàn tất.

## 11. Requeue cả nhóm với `multiple=true`

~~~java
channel.basicNack(
    deliveryTag,
    true,  // multiple: toàn bộ unacked <= tag
    true   // requeue
);
~~~

Nếu consumer đã nhận A,B,C,D (các tags liên tục cùng channel) và không ACK, thao tác trên tag của D có thể requeue **cả bốn**. Những consumer khác có thể đã nhận E,F. Thứ tự xử lý/commit sau đó rất khó suy luận chỉ từ A..F.

| Thao tác | Phạm vi | Nguy cơ |
| --- | --- | --- |
| `basicNack(tag,false,true)` | Một delivery | Hot requeue loop |
| `basicNack(tag,true,true)` | Tất cả unacked tới tag trên channel | Requeue cả message đã làm business nhưng chưa ACK |
| `basicAck(tag,true)` | Tất cả unacked tới tag | ACK mất công việc chưa xử lý |
| `basicRecover(true)` | Các delivery unacked của channel | Tạo đợt redelivery, xen với message khác |

Nếu xử lý async/per-message, dùng `multiple=false` trừ khi đã chứng minh cả dải hoàn tất. Broker bảo vệ thứ tự queue không thể biết một thread nào đó vẫn đang transaction.

## 12. Broker requeue khác republish và DLX/retry queue

### 12.1. Requeue ngay trong work queue

~~~java
channel.basicNack(tag, false, true);
~~~

Broker đưa message hiện tại trở lại queue để có thể delivery lại. Không có backoff mặc định; message lỗi có thể bị giao lại ngay.

### 12.2. Đưa message sang DLX

~~~java
channel.basicNack(tag, false, false);
~~~

Khi queue đã cấu hình DLX, message có thể được dead-letter sang exchange/queue khác. Nếu không có DLX, message có thể bị loại; cần topology và policy rõ ràng trước production.

~~~mermaid
flowchart LR
    PUB["Publisher"] --> W["Work queue"]
    W --> C["Consumer"]
    C -->|"NACK requeue=true"| W
    C -->|"NACK requeue=false"| DX["Dead-letter exchange"]
    DX --> R["Retry queue (TTL)"]
    R -->|"TTL -> dead-letter back"| W
~~~

Khi A (version 1) chuyển sang retry queue 30 giây, B (version 2) còn trong work queue có thể được xử lý ngay. Sau 30 giây A quay lại. Vậy **DLX retry không giữ strict order của business events**. Cần version checks hoặc per-key pause/defer.

### 12.3. Application republish là một publication mới

Nếu consumer tạo một publish mới cho A rồi ACK bản cũ:

~~~text
Consume A -> basicPublish(A') -> ACK A
~~~

A' có thể có `redelivered=false` ở lần giao đầu. Kết quả publish của A' có thể chưa được broker xác nhận nếu không dùng publisher confirms; nếu ACK A trước khi confirm A', có thể mất sự kiện. Retry bằng republish cần phối hợp publisher confirms và outbox/idempotency hoặc cơ chế chuyển giao bền vững thích hợp.

### 12.4. `x-death` không phải tổng attempts

`x-death` ghi lịch sử **dead-lettering** (queue, reason, count và metadata phù hợp), không đếm mọi `basicNack(requeue=true)` và không chứng minh số lần nghiệp vụ đã commit. `redelivered` chỉ là boolean, không phải retry counter.

## 13. Quorum queue: poison message và delivery limit theo phiên bản

Quorum queue là durable replicated queue. Nó hỗ trợ redelivery và poison-message handling, nhưng **không loại bỏ chuyện commit đảo thứ tự** khi có competing consumers.

### 13.1. RabbitMQ 4.0–4.2

RabbitMQ từ **4.0** đặt `delivery-limit` mặc định **20** cho quorum queues. Ở 4.2 trở về trước, cơ chế giới hạn tính cả những lần message bị requeue bằng `basic.nack` theo semantics thời điểm đó.

### 13.2. RabbitMQ 4.3 trở lên

RabbitMQ **4.3** thay cách tính, tách:

| Counter/header | Ý nghĩa |
| --- | --- |
| `x-acquired-count` | Số lần message được broker gán cho consumer, không chứng minh callback đã thấy |
| `x-delivery-count` | Số delivery attempts được coi là thất bại theo tiêu chí broker |
| `delivery-limit` | Giới hạn dựa trên `delivery-count` ở 4.3+ |

Các trường hợp quan trọng trong RabbitMQ 4.3+:

| Thao tác | Tăng acquired-count? | Tăng delivery-count? |
| --- | :---: | :---: |
| AMQP 0-9-1 `basic.nack` | Có | **Không** |
| AMQP 0-9-1 `basic.reject` | Có | **Có** |
| Client crash/connection loss | Có | **Có** |
| Một số return do partition/timeout theo broker semantics | Có | Không |

**Hệ quả:** Nếu app liên tục gọi `basicNack(tag,false,true)` và chỉ dựa vào quorum `delivery-limit` để chặn poison loop, trên RabbitMQ 4.3+ message có thể **requeue mãi** mà không chạm giới hạn đó. Muốn broker tính failed delivery, cân nhắc `basicReject` theo đúng semantics phiên bản, hoặc dùng application retry budget, delayed retry và DLQ.

### 13.3. Không dùng counter thay business version

`x-delivery-count=0` không có nghĩa event được xử lý lần đầu trên toàn hệ thống. Publisher có thể phát lại logical event thành message mới; mỗi message có broker counters riêng. Hãy dùng event ID/inbox để chống duplicate và `aggregateVersion` để kiểm soát business order.

### 13.4. Delayed retry của quorum queue 4.3+

RabbitMQ 4.3 có built-in **delayed retry** với policy/queue arguments, ví dụ:

~~~ini
# Ví dụ cấu hình ở mức policy, KHÔNG phải rabbitmq.conf.
# delayed-retry-type = all
# delayed-retry-min  = 1000
# delayed-retry-max  = 30000
~~~

Công thức delay theo tài liệu:

\[
\text{delay} = \min(\text{min-delay}\times\text{delivery-count}, \text{max-delay})
\]

Tuy nhiên **basic.nack không tăng delivery-count trong 4.3+**, nên khi chọn delayed-retry-type=all/returned cần xem cách broker tính mức delay thực tế; không hứa mỗi lần NACK đều tăng mức backoff theo công thức.

Delayed retry giúp tránh hot loop nhưng **không bảo đảm B sẽ đợi A**. Nó chỉ ảnh hưởng thời gian sẵn sàng redelivery.

## 14. Message priority tương tác với requeue như thế nào?

Chương **Thứ tự và ưu tiên** phải phân biệt **business version** với **message priority**. Priority là lựa chọn scheduling, **không phải causal ordering**.

### 14.1. Classic priority queue

~~~java
Map<String, Object> args = new HashMap<>();
args.put("x-max-priority", 4);
channel.queueDeclare(
    "lab.orders.priority",
    true, false, false, args
);
~~~

Cần imports `java.util.Map` và `java.util.HashMap`. Publisher có thể đặt:

~~~java
AMQP.BasicProperties props =
    new AMQP.BasicProperties.Builder()
        .priority(3)
        .deliveryMode(2)
        .build();
~~~

Trong classic queue, `x-max-priority` chỉ được đặt khi khai báo queue, không thể thay tùy tiện bằng policy lên queue hiện hữu. RabbitMQ khuyến nghị số mức **thấp (khoảng 2–4)** vì nhiều mức tốn CPU/RAM. Nếu không khai báo priority support, classic queue thông thường không thực hiện priority scheduling. Message không có priority được coi như mức 0.

### 14.2. Quorum priority ở 4.3+

RabbitMQ **4.3+** hỗ trợ **strict message priority** cho quorum queue trên **32 mức 0–31**, không cần `x-max-priority` (argument này dành cho classic, bị bỏ qua trên quorum). Message không có trường priority được xử lý như mức **4** trong quorum, khác classic mặc định 0. Ở quorum trước 4.3, priority behavior là hai nhóm normal/high được phân phối theo tỉ lệ, **không phải strict 32-level priority**.

Một ngoại lệ đáng chú ý theo RabbitMQ priority guide: **message được return vào quorum queue qua reject/nack/modify được đưa vào returns queue theo thứ tự return, không giữ nguyên priority scheduling gốc**. Vì vậy strict priority không thể được dùng để khẳng định thứ tự redelivery bất biến.

### 14.3. Priority không “cướp lại” delivery đã prefetch

Nếu consumer đã giữ 10 low-priority messages dưới dạng unacked do prefetch=10, high-priority message mới đến vẫn phải chờ consumer có credit. Priority scheduler không thể thu hồi các delivery đã được cấp.

### 14.4. Đừng dùng priority để ép version 1 trước version 2

Đặt `priority=9` cho `OrderCreated(version=1)` và `priority=1` cho `OrderPaid(version=2)` không tạo bảo đảm tuyệt đối: prefetch, requeue, competing consumers và retries vẫn khiến B commit trước A. Nếu quan hệ phụ thuộc là invariant nghiệp vụ, dùng version gate hoặc per-key ordered processing.

## 15. Single Active Consumer (SAC) và giới hạn của nó

RabbitMQ hỗ trợ Single Active Consumer: queue có thể có nhiều consumer đăng ký nhưng **chỉ một consumer nhận delivery tại một thời điểm**; khi active consumer mất, broker chọn consumer standby.

~~~java
Map<String, Object> args = Map.of(
    "x-single-active-consumer", true
);
channel.queueDeclare(
    "orders.strict",
    true, false, false, args
);
~~~

`x-single-active-consumer` được đặt khi khai báo queue. Nếu queue đã tồn tại với arguments khác, redeclare có thể gây `PRECONDITION_FAILED`; cần lập kế hoạch migration thay vì delete queue có backlog.

### 15.1. Cấu hình để giảm reorder

- Một active consumer trên queue.
- Prefetch=1 khi thực sự cần xử lý nối tiếp.
- Business handler đồng bộ: commit rồi ACK, không offload bất đồng bộ rồi trả về sớm.
- Không dùng message priorities nếu cần FIFO thuần.
- Khi có requeue, xác định rõ policy để không tạo vòng lặp/hành vi lùi–tiến bất ngờ.
- Đối với quorum, xem delivery limit và delayed retry của phiên bản; không dựa vào tính năng này như business ordering tuyệt đối.

SAC giảm **competing consumer reorder**, nhưng không giải quyết nhiều publisher channels, producer duplicates, retry qua queue khác hoặc ứng dụng xử lý message bất đồng bộ.

### 15.2. Với volume lớn: partition theo entity key

Nếu một queue SAC khiến throughput thấp, phân chia theo `orderId` thành N queues, mỗi queue có SAC/prefetch1, và đảm bảo **mọi event của cùng order** luôn vào cùng partition. Consumer song song giữa partitions, nối tiếp trong mỗi partition.

RabbitMQ có `x-modulus-hash` exchange (plugin) hỗ trợ phân phối theo key; nếu chưa có plugin, publisher có thể tính partition bằng hash ổn định rồi route vào các queues cố định. Cần quan tâm thêm khi tăng số partitions: việc di chuyển key giữa partitions có thể làm mất per-key ordering trong migration.

## 16. Thiết kế retry phù hợp với yêu cầu thứ tự

| Chính sách lỗi | Tác động lên thứ tự | Khi dùng |
| --- | --- | --- |
| NACK requeue=true ngay | Message có thể giao lại nhanh và chen vào luồng; poison loop | Lỗi cực ngắn, có giới hạn, đã đo |
| DLX sang retry queue có TTL | B/C có thể đi trước A trong khi A đợi | Hệ thống chấp nhận eventual order |
| Quorum delayed retry 4.3+ | Giảm nóng retry, không tự giữ per-key commit order | Workload quorum có retry được quản trị |
| Giữ A pending trong worker rồi retry có delay | Có thể giữ B cùng key chờ, nhưng tốn slot và cần timeout | Per-key serial executor có bounded queues |
| Tách failed event vào parking-lot/DLQ | Cho queue chính chạy tiếp, key có thể bị thiếu predecessor | Eventual consistency và reconciliation |
| Version-check + defer | B chưa apply nếu A chưa tới/commit | Khi ordering là business invariant |
| Partition theo entity + SAC | Duy trì serial handling trong một partition | Throughput theo nhiều keys, order per key |
| Streams/super streams + offsets | Re-read/replay theo log/partition | Hệ thống cần history và replay có chủ đích |

**Không có một lựa chọn tối ưu cho mọi yêu cầu**. Với payment/ledger, tính đúng đắn quan trọng hơn giữ throughput bằng cách làm bất kỳ event nào trước. Với notification độc lập, xử lý B trước A có thể chấp nhận nếu UI xử lý phiên bản mới đúng.

## 17. Java Client lab: tái hiện B được xử lý trước A

Lab dùng hai consumer trên **hai connection khác nhau**, prefetch=1, một queue durable **tên ngẫu nhiên**. Mục tiêu là tạo một lịch thực thi dễ quan sát:

1. Publisher gửi A rồi B và đợi publisher confirms.
2. Consumer A đăng ký trước, nhận message A và **tạm chờ**.
3. Consumer B đăng ký sau, nhận B, giả lập business commit rồi ACK.
4. Consumer A chỉ NACK A sau khi biết B đã ACK.
5. Broker redeliver A; consumer nhận lần hai ACK.
6. Quan sát B đã hoàn tất trước A, mặc dù publish order là A→B.

**Đây là thử nghiệm có chủ đích**, không phải mô hình production. Nó không thật sự ghi database; dòng `SIMULATED_COMMIT` đại diện cho điểm nghiệp vụ sẽ commit trong ứng dụng thực.

### 17.1. Mã Java tự chứa

Yêu cầu Java 11+, dependency `com.rabbitmq:amqp-client`, RabbitMQ lab tại `localhost:5672`, user/password qua `RABBITMQ_USER`/`RABBITMQ_PASSWORD`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RequeueObservedOrderLab {

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String pass = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || pass == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(pass);

        // Tên riêng mỗi lượt, tránh đụng queue có dữ liệu thật.
        String queue = "lab.requeue.order."
            + UUID.randomUUID().toString().replace("-", "");

        CountDownLatch aReceived = new CountDownLatch(1);
        CountDownLatch bCommitted = new CountDownLatch(1);
        CountDownLatch aCommitted = new CountDownLatch(1);
        AtomicBoolean firstA = new AtomicBoolean(true);

        try (Connection publisherConn =
                 factory.newConnection("order-publisher");
             Connection connA =
                 factory.newConnection("order-consumer-a");
             Connection connB =
                 factory.newConnection("order-consumer-b");
             Channel publisher = publisherConn.createChannel();
             Channel consumerA = connA.createChannel();
             Channel consumerB = connB.createChannel()) {

            publisher.queueDeclare(
                queue, true, false, false, null);
            publisher.confirmSelect();

            publish(publisher, queue, "A");
            publish(publisher, queue, "B");
            publisher.waitForConfirmsOrDie(5_000L);

            // Hai competing consumers có prefetch=1.
            consumerA.basicQos(1);
            consumerB.basicQos(1);

            String consumerTagA = consumerA.basicConsume(
                queue,
                false, // manual ACK
                (tag, delivery) -> {
                    String id = body(delivery.getBody());
                    long dTag = delivery.getEnvelope()
                        .getDeliveryTag();
                    boolean redelivered = delivery.getEnvelope()
                        .isRedeliver();

                    System.out.println(
                        "A receives=" + id
                        + " redelivered=" + redelivered);

                    if ("A".equals(id)
                            && firstA.compareAndSet(true, false)) {
                        aReceived.countDown();

                        try {
                            // B phải hoàn tất trước khi A được NACK.
                            if (!bCommitted.await(
                                    10, TimeUnit.SECONDS)) {
                                System.err.println(
                                    "B was not completed in time");
                            }
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                        }

                        consumerA.basicNack(dTag, false, true);
                        System.out.println(
                            "A was requeued after B commit");
                        return;
                    }

                    // Trong lab: giả lập commit bằng một log.
                    System.out.println(
                        "SIMULATED_COMMIT " + id + " on A");
                    consumerA.basicAck(dTag, false);
                    if ("A".equals(id)) {
                        aCommitted.countDown();
                    } else if ("B".equals(id)) {
                        bCommitted.countDown();
                    }
                },
                tag -> System.err.println(
                    "Consumer A cancelled: " + tag)
            );

            // Chỉ đăng ký B khi A đã thực sự nhận A.
            if (!aReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Consumer A did not receive the first message");
            }

            String consumerTagB = consumerB.basicConsume(
                queue,
                false,
                (tag, delivery) -> {
                    String id = body(delivery.getBody());
                    long dTag = delivery.getEnvelope()
                        .getDeliveryTag();
                    boolean redelivered = delivery.getEnvelope()
                        .isRedeliver();

                    System.out.println(
                        "B receives=" + id
                        + " redelivered=" + redelivered);

                    System.out.println(
                        "SIMULATED_COMMIT " + id + " on B");
                    consumerB.basicAck(dTag, false);

                    if ("B".equals(id)) {
                        bCommitted.countDown();
                    } else if ("A".equals(id)) {
                        aCommitted.countDown();
                    }
                },
                tag -> System.err.println(
                    "Consumer B cancelled: " + tag)
            );

            if (!bCommitted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "B did not finish");
            }
            if (!aCommitted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "A was not redelivered and settled");
            }

            consumerA.basicCancel(consumerTagA);
            consumerB.basicCancel(consumerTagB);

            // Chỉ xóa queue lab unique khi đã thành công.
            publisher.queueDelete(queue);
            System.out.println(
                "PASS: B committed before redelivered A");
        }
    }

    private static void publish(
            Channel channel, String queue, String id)
            throws Exception {

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId("event-" + id)
                .deliveryMode(2)
                .contentType("text/plain")
                .build();

        channel.basicPublish(
            "", queue, true, props,
            id.getBytes(StandardCharsets.UTF_8)
        );
    }

    private static String body(byte[] bytes) {
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
~~~

### 17.2. Vì sao lab này đáng tin cậy hơn `Thread.sleep` tùy ý?

- Publisher đã nhận confirms trước khi consumers đăng ký: A, B được enqueue.
- A đăng ký **trước**, prefetch=1 và callback giữ A unacked.
- Main thread đợi `aReceived` rồi mới đăng ký B, nên B có cơ hội nhận B.
- B ACK và đếm `bCommitted`; A chỉ NACK sau khi latch được giải phóng.
- Lần redelivery của A có thể tới A hoặc B; cả hai callbacks đều xử lý tình huống đó.
- Kết quả kiểm thử tập trung vào **commit B trước commit A** chứ không dự đoán chính xác receiver của A.

### 17.3. Log kỳ vọng

~~~text
A receives=A redelivered=false
B receives=B redelivered=false
SIMULATED_COMMIT B on B
A was requeued after B commit
A receives=A redelivered=true
SIMULATED_COMMIT A on A
PASS: B committed before redelivered A
~~~

Dòng redelivery A có thể do consumer B thay vì A nhận. Hãy ghi cả consumer name, event ID và redelivered flag. Nếu timeout/lỗi môi trường, chương trình cố ý không xóa queue để bạn kiểm tra; tên queue `lab.requeue.order.*` có tính duy nhất cho từng lần chạy.

### 17.4. Giới hạn của lab

- “COMMIT” chỉ là log; production cần DB transaction/unique inbox.
- Không có DLX/bounded retry trong chương trình. Nó NACK A **một lần** bằng `AtomicBoolean`; không chủ động tạo hot loop.
- Dùng queue durable + persistent messages để dễ kiểm tra sau restart, nhưng lab không kiểm tra fault tolerance thực sự của broker.
- Không chạy trên broker production hoặc vhost có dữ liệu nghiệp vụ; chỉ xóa queue unique mà chương trình tự tạo sau khi toàn bộ message đã ACK.
- Exception sau publish mà trước confirm có thể cho kết quả UNKNOWN; chương trình dùng confirm ở cuối batch và sẽ dừng nếu không nhận.
- Cơ chế gọi callback và scheduling phụ thuộc client executor/broker; timeouts bảo vệ lab không treo vô hạn. Trong tình huống sự cố, xem log và queue thay vì khẳng định có thứ tự duy nhất.

## 18. Java Client: biến xử lý nghiệp vụ thành idempotent

Bản lab in log không chống duplicate. Trong consumer thật:

~~~java
long tag = delivery.getEnvelope().getDeliveryTag();
String eventId = delivery.getProperties().getMessageId();

try {
    // Service khác dùng DB transaction với unique inbox key:
    // INSERT processed_events(consumer, eventId)
    // + business UPDATE trong cùng transaction.
    processService.applyOnce("billing", eventId, delivery.getBody());
    channel.basicAck(tag, false);
} catch (BusinessVersionGapException gap) {
    // Event đến sớm so với predecessor.
    // Queue cần DLX/parking-lot hợp lệ để không drop.
    channel.basicNack(tag, false, false);
} catch (TemporaryStorageException transientError) {
    // Có retry budget/backoff, không NACK(true) vô hạn.
    retryCoordinator.schedule(eventId, transientError);
    channel.basicNack(tag, false, false);
}
~~~

Đoạn này là **skeleton trong callback đã được cấu hình**: `processService`, `retryCoordinator` và các exception types cần được ứng dụng triển khai. Với lỗi transient, **không** chỉ schedule vào một queue trong RAM rồi NACK bản gốc; cần durable retry handoff (DLX hoặc outbox với publish confirm) để tránh mất dữ liệu.

### 18.1. Khi A thiếu predecessor, tại sao không ACK ngay?

Nếu A cần business state chưa tồn tại và ta ACK bỏ, hệ thống có thể mất công việc. Nếu NACK requeue=true ngay, nó có thể chạy vòng lặp nóng. Cần lựa chọn **bounded defer/retry** hoặc state machine ghi lại event chưa đủ điều kiện, rồi ACK khi nó đã được lưu bền vững theo hợp đồng.

### 18.2. ACK exception không được tự động chữa bằng NACK cùng tag

Nếu DB đã commit, ứng dụng gọi ACK nhưng mạng ngắt, broker có thể đã nhận hoặc chưa. Không bắt IOException của ACK rồi NACK cùng delivery trên channel không còn chắc hợp lệ. Hãy để recovery/redelivery và idempotency giải quyết; commit state ở database là nguồn sự thật.

## 19. Spring AMQP: cấu hình SAC, prefetch và manual ACK

Nếu dùng Spring Boot với `spring-boot-starter-amqp`, queue có thể bật SAC khi khai báo:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedQueueConfiguration {

    @Bean
    Queue orderedOrdersQueue() {
        return QueueBuilder.durable("lab.orders.strict")
            .withArgument("x-single-active-consumer", true)
            .build();
    }
}
~~~

Spring Boot cấu hình listener container:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: lab-password-change
    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: manual
~~~

Cấu hình và mật khẩu này **chỉ dành cho lab**. Production dùng secret manager/environment, TLS khi cần và permissions tối thiểu theo vhost.

### 19.1. Listener kiểm tra event version

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class OrderedOrdersListener {

    private final VersionedOrderProcessor processor;

    public OrderedOrdersListener(
            VersionedOrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = "lab.orders.strict",
        concurrency = "1",
        ackMode = "MANUAL"
    )
    public void handle(Message message, Channel channel)
            throws IOException {

        MessageProperties props =
            message.getMessageProperties();
        long tag = props.getDeliveryTag();
        String eventId = props.getMessageId();
        boolean redelivered =
            Boolean.TRUE.equals(props.isRedelivered());

        System.out.println(
            "eventId=" + eventId
            + " redelivered=" + redelivered);

        try {
            // Processor chạy DB transaction: version guard,
            // unique inbox và business update atomic.
            processor.applyOrVerify(message.getBody(), eventId);
        } catch (OutOfSequenceException gap) {
            // Queue PHẢI có DLX/parking-lot hợp lệ;
            // nếu không có, requeue=false có thể drop.
            channel.basicNack(tag, false, false);
            return;
        } catch (InvalidEventException bad) {
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK sau khi processor đã commit.
        channel.basicAck(tag, false);
    }
}
~~~

Đây là **mẫu tích hợp**, không phải class compile độc lập: `VersionedOrderProcessor`, `OutOfSequenceException` và `InvalidEventException` là các thành phần nghiệp vụ cần định nghĩa. Đối với lỗi DB transient ngoài các catch này, để container/error handler giải quyết theo ACK mode đã cấu hình, hoặc bắt và NACK theo chính sách dự kiến; trong manual mode cần bảo đảm **mọi delivery cuối cùng được settle**.

### 19.2. Cần chuẩn bị DLX trước khi sử dụng requeue=false

Đoạn listener phía trên dùng `basicNack(...,false)` để chuyển event chưa đủ version sang **parking-lot/DLQ** nếu được cấu hình. Nếu queue không có DLX, message có thể bị drop. Trong production:

- Tạo DLX/queue đích **durable** và routing key phù hợp.
- Giám sát message backlog và age ở parking-lot queue.
- Định nghĩa điều kiện replay khi predecessor đã commit.
- Giữ event ID/version khi replay và idempotency.
- Phân biệt poison event với event bị out-of-order tạm thời.
- Tránh retry queue quay lại tuyến chính quá nhanh gây hot loop.

### 19.3. Spring AUTO khác AMQP autoAck

Spring `AcknowledgeMode.AUTO` thường ACK khi listener method hoàn tất thành công; AMQP `autoAck=true` coi delivery được chấp nhận trước khi handler xác nhận. Nếu listener dispatch async sang thread khác rồi trả về ngay, Spring AUTO có thể ACK quá sớm nếu không dùng cơ chế async reply/ack được framework hỗ trợ.

### 19.4. Spring default requeue policy

Spring listener containers có `defaultRequeueRejected=true` mặc định. Một exception từ listener có thể khiến message bị requeue, lặp vô hạn nếu lỗi không đổi. Có thể cấu hình `defaultRequeueRejected=false` hoặc ném `AmqpRejectAndDontRequeueException` để gửi qua DLX khi topology đã sẵn sàng. `ImmediateRequeueAmqpException` cho phép yêu cầu requeue theo semantics framework.

Chỉ đổi policy sau khi xác định DLX/bounded retry: **false mà không có DLX có thể drop message**. Với yêu cầu ordering, mọi retry đều có tác động quan sát được tới sequence.

## 20. Version gate: bảo toàn thứ tự nghiệp vụ dù delivery đến sai

Nếu message liên quan cùng entity và có version tuần tự:

~~~text
OrderCreated:   orderId=O-1001, version=1
OrderPaid:      orderId=O-1001, version=2
OrderShipped:   orderId=O-1001, version=3
~~~

Một consumer có thể so sánh `event.version` với `currentVersion` trong database:

| Tình trạng | Ý nghĩa có điều kiện | Xử lý |
| --- | --- | --- |
| `eventVersion = currentVersion + 1` | Event tiếp theo hợp lệ | Apply trong transaction, tăng version |
| `eventVersion ≤ currentVersion` | Có thể duplicate/stale | Kiểm tra event ID/inbox, bỏ qua theo quy tắc nghiệp vụ |
| `eventVersion > currentVersion + 1` | Thiếu predecessor hoặc arrival out-of-order | Defer/retry/parking-lot, **không apply sớm** |
| Không có current state | Có thể là bootstrap/create event | Áp dụng quy tắc khởi tạo, không tự suy đoán |

### 20.1. Schema gợi ý

~~~sql
CREATE TABLE order_projection (
    order_id      VARCHAR(100) PRIMARY KEY,
    version       BIGINT NOT NULL,
    status        VARCHAR(40) NOT NULL
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### 20.2. Transaction logic (pseudocode)

~~~text
BEGIN TRANSACTION
  CHECK eventId against processed_events (unique constraint)
  LOCK order_projection(orderId) FOR UPDATE

  IF event.version = current.version + 1:
      APPLY transition
      SET order_projection.version = event.version
      INSERT processed_events
      COMMIT
      ACK RabbitMQ

  ELSE IF eventId already committed:
      COMMIT/ROLLBACK read-only check
      ACK duplicate

  ELSE IF event.version > current.version + 1:
      ROLLBACK
      DEFER durably / route retry with backoff

  ELSE:
      ROLLBACK
      INVESTIGATE stale conflicting event
~~~

Đây là mô hình khái niệm: không phải SQL script chạy thẳng. Unique constraint và transaction isolation phải bảo vệ hai consumers cập nhật cùng order song song. Cấu trúc “version+1” chỉ đúng nếu producer cam kết **không bỏ qua version** cho subscriber này; nếu event stream có filtering, cần sequence riêng theo consumer contract.

### 20.3. Vì sao một business version tốt hơn delivery order?

Một event version 2 đến trước version 1 có thể được **từ chối apply tạm thời** mà không làm hỏng state. Nó chuyển trách nhiệm từ “mong RabbitMQ không bao giờ đảo delivery” sang một **invariant database kiểm chứng được**, phù hợp khi có producer retry, failover và multi-consumer.

## 21. Transactional outbox và inbox khi publisher/consumer retry

Publisher confirms không ngăn publisher **tự publish lại cùng logical event** sau timeout. Một event có thể tồn tại dưới dạng hai broker messages độc lập, cả hai lần giao đầu đều `redelivered=false`.

~~~mermaid
sequenceDiagram
    participant P as Outbox dispatcher
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Inbox + business DB
    P->>Q: publish(evt-42), attempt=1
    Q-->>P: confirm ACK thất lạc
    Q-->>C: delivery 1, redelivered=false
    C->>DB: COMMIT evt-42
    C->>Q: ACK
    P->>Q: retry publish(evt-42), attempt=2
    Q-->>C: delivery 2, redelivered=false
    C->>DB: Inbox detects duplicate evt-42
    C->>Q: ACK, không lặp side effect
~~~

Nếu các event A/B còn có quan hệ version, **idempotency và version ordering là hai điều kiện độc lập**:

- **Idempotency**: một event ID đã commit không làm side effect lần nữa.
- **Ordering**: một event chưa đủ predecessor/version không được apply quá sớm.

Transactional outbox giúp không mất event giữa DB commit và broker publish; transactional inbox giúp không xử lý duplicate sau consumer redelivery hoặc producer republish. Không cái nào tự quyết định thứ tự business state nếu application bỏ qua version checks.

### 21.1. Khóa dữ liệu đúng phạm vi

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Audit và Billing có thể nhận cùng `evt-42` hợp lệ từ hai queues; phải dedupe theo **consumer scope**, không dùng một global flag khiến service khác bị bỏ qua.

### 21.2. External API side effect

Nếu consumer gọi payment gateway, gửi email hoặc ghi object storage, unique inbox trong DB **không tự atomically bao trùm** side effect bên ngoài. Cần idempotency key của API, operation status (`PENDING`/`SUCCEEDED`), reconciliation và outbox/worker để phục hồi sau crash.

## 22. Partition theo business key để vừa song song vừa giữ thứ tự

Một queue duy nhất + SAC/prefetch=1 dễ lý luận nhưng có thể làm throughput thấp nếu có hàng triệu `orderId` độc lập. Một giải pháp là chia `N` queues:

~~~text
partition = stableHash(orderId) % N

orderId O-1001 -> orders.p3
orderId O-1002 -> orders.p7
orderId O-1003 -> orders.p3
~~~

Mỗi queue/partition có một consumer xử lý tuần tự (hoặc SAC) và version guard. Hai đơn hàng khác nhau có thể chạy song song, trong khi mọi event của **một orderId** luôn về cùng partition.

~~~mermaid
flowchart TB
    P["Publishers với stable orderId"] --> H["Hash / partition router"]
    H --> Q0["orders.p0<br/>SAC / prefetch=1"]
    H --> Q1["orders.p1<br/>SAC / prefetch=1"]
    H --> Q2["orders.p2<br/>SAC / prefetch=1"]
    Q0 --> C0["Serial worker 0"]
    Q1 --> C1["Serial worker 1"]
    Q2 --> C2["Serial worker 2"]
    C0 --> DB["Version-checked DB"]
    C1 --> DB
    C2 --> DB
~~~

### 22.1. Điều kiện không thể bỏ qua

- Hash algorithm, encoding, partition count phải **ổn định** giữa producer instances.
- Khi tăng `N`, một entity có thể đổi partition; cần migration/drain fencing để tránh hai partitions cùng xử lý một key.
- Nếu nhiều publishers cùng phát cho một entity mà không phối hợp sequence, partitioning chỉ tập trung xử lý vào một queue, **không tạo thứ tự business gốc từ không khí**.
- Nếu requeue message A trên partition, B cùng partition có thể vẫn được giao tùy consumer mode/retry. Version gate vẫn là lớp bảo vệ cuối.
- Phân vùng quá nhiều có chi phí queue, connection/channel và quorum replication đáng kể.
- Khi cần replay theo log/offset, đánh giá RabbitMQ streams/super streams.

### 22.2. Khi nào dùng x-modulus-hash?

RabbitMQ có plugin `x-modulus-hash` exchange giúp định tuyến theo routing key. Phải xác minh plugin được bật và policy của vận hành trước khi dùng; không giả định broker nào cũng có sẵn. Nếu không có plugin, publisher có thể route đến queue partition cụ thể bằng một hàm hash ổn định và topology cố định.

## 23. Thứ tự và message priorities: khi nên tách queues

Một priority queue giúp phân biệt việc gấp, nhưng không nên dùng priority để mô hình hóa causal dependencies.

| Thiết kế | Thuận lợi | Cạm bẫy với requeue/order |
| --- | --- | --- |
| Một classic priority queue | Ít queue, các mức ưu tiên | CPU/RAM overhead, prefetch và requeue ảnh hưởng |
| Một quorum priority queue 4.3+ | Strict priority 0–31, replication | Low-priority có thể bị starvation, returns exception |
| Nhiều queues `high/medium/low` | Theo dõi và cấp worker capacity riêng | Không có global FIFO giữa queues |
| SAC queue không priority | Serial consumer và dễ lý luận | Head-of-line blocking, throughput giới hạn |
| Partition theo entity key | Parallelism giữa entities, order trong key | Khó migration/resize, cần version gate |

Ví dụ tách ba queues:

~~~text
orders.commands.urgent
orders.commands.normal
orders.commands.bulk
~~~

Bạn có thể cấp worker budget/capacity riêng. Nhưng một event trong `urgent` **không có thứ tự nghiệp vụ tự động** so với event trong `normal` cho cùng order. Tránh rải các version của một aggregate qua những queues độc lập nếu business yêu cầu serial progression.

### 23.1. Priority không preempt delivery đã cấp

Trong classic/quorum, consumer prefetch cao có thể nhận nhiều low-priority messages trước khi high-priority message được publish. Broker không thể lấy lại những deliveries unacked đó để ưu tiên message mới. Do vậy cần cấu hình prefetch phù hợp với latency và throughput mục tiêu.

## 24. Quan sát: phải đo cả broker redelivery lẫn business order

| Metric gợi ý | Ý nghĩa | Điều tra khi tăng |
| --- | --- | --- |
| `consumer_redelivered_total` | Delivery có redelivered=true | Crash, NACK/requeue, shutdown |
| `consumer_nack_requeue_total` | Số NACK yêu cầu requeue | Hot loop, downstream instability |
| `consumer_nack_dlq_total` | NACK không requeue | Poison messages, retry policy |
| `consumer_business_gap_total` | Event.version vượt expectedVersion | Out-of-order, mất predecessor |
| `consumer_stale_event_total` | Event cũ hơn version hiện tại | Duplicates, backfill, reorder |
| `consumer_inbox_conflict_total` | Logical event đã xử lý trước | Publisher retry, redelivery |
| `consumer_commit_latency_seconds` | Handler/database latency | Chậm xử lý, race |
| `queue_ready` | Message chưa giao | Backlog, head-of-line blocking |
| `queue_unacked` | Message đã giao, chưa ACK | Prefetch/concurrency và stuck handlers |
| `quorum_delivery_limit_total` | Message vượt giới hạn theo policy nếu instrument được | Poison messages |
| `retry_queue_oldest_age_seconds` | Event chờ retry quá lâu | Version gap tồn đọng |
| `publisher_confirm_timeout_total` | Publisher không rõ publish outcome | Có thể republish duplicates |

Đây là **tên metric đề xuất**, không khẳng định RabbitMQ export tất cả như built-in. Dùng exporter, structured logs, tracing và application metrics tương ứng.

### 24.1. Structured log nên chứa gì?

~~~text
service=billing
queue=orders.events
consumerTag=amq.ctag-X
deliveryTag=84
redelivered=true
eventId=evt-42
orderId=O-1001
aggregateVersion=1
currentVersion=0
attemptSource=broker-requeue
decision=APPLIED
ackOutcome=SENT
~~~

`consumerTag`/`deliveryTag` chỉ để debug runtime, **không** dùng business dedupe. Không đưa payload, PII hoặc token vào log hàng loạt. Trên quorum, nếu có `x-acquired-count`/`x-delivery-count`, log như dấu hiệu broker-side, không coi chúng là số lần DB commit.

### 24.2. Management UI/CLI

Với RabbitMQ Management Plugin ở `http://localhost:15672`:

1. Mở **Queues and Streams**, kiểm tra queue type, `Ready`, `Unacked`, consumer count.
2. Kiểm tra delivery/redelivery/ack rates và có nhiều consumers cùng queue hay không.
3. Xem queue arguments `x-single-active-consumer`, `x-max-priority` (classic), `x-queue-type`/delivery-limit (quorum).
4. Xem DLX/retry queues, TTL và các effective policies.
5. Tìm event ID trong publisher/consumer application logs, không dựa duy nhất thứ tự UI timestamps.
6. Đối chiếu priority value, prefetch, application concurrency và version-gap metrics.

CLI trên Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Chọn đúng vhost, permissions và RabbitMQ version. Một số tùy chọn field có thể khác giữa versions; dùng `rabbitmqctl ... --help` nếu cần.

## 25. Bài lab A: requeue với một consumer

Mục tiêu: quan sát `redelivered=true` và kiểm tra cách một message quay lại hàng đợi.

1. Tạo queue **lab mới**, không có priority và không có consumers.
2. Publish A, B, C trên **một channel**, đợi publisher confirms.
3. Đăng ký **một consumer** với `basicQos(1)`, manual ACK.
4. Khi nhận A lần đầu, NACK `requeue=true` **một lần**.
5. Ở các lần sau, ACK mỗi delivery.
6. Ghi log event ID, delivery tag, redelivered, order nhận và ACK.
7. Kiểm tra số lần A được giao, không khẳng định mọi phiên bản/scheduling cho A quay lại ở vị trí chính xác giống nhau.
8. Dọn queue lab sau khi đã xác minh không còn message.

Bảng ví dụ:

| Lượt | Event | Redelivered | Hành động |
| ---: | --- | --- | --- |
| 1 | A | `false` | NACK/requeue |
| 2 | A (có thể quay lại sớm) | `true` | ACK |
| 3 | B | `false` | ACK |
| 4 | C | `false` | ACK |

Đây là **một lịch kỳ vọng phổ biến khi chỉ có một consumer/prefetch1**, không phải hợp đồng vị trí cố định sau mỗi requeue.

## 26. Bài lab B: competing consumers đảo thứ tự commit

Dùng chương trình `RequeueObservedOrderLab` ở mục 17:

1. Chạy RabbitMQ local với tài khoản lab.
2. Biên dịch/chạy Java Client lab.
3. Quan sát publisher đã confirm A/B trước khi consumers đăng ký.
4. Consumer A nhận A rồi đợi; consumer B nhận B và ACK.
5. Sau B ACK, A mới được NACK/requeue.
6. Quan sát A được giao lại với `redelivered=true` và ACK.
7. Xác minh **B COMMIT trước A COMMIT**, bất kể lần redelivery do consumer nào nhận.
8. Nếu test timeout, kiểm tra queue lab có tên ngẫu nhiên trước khi dọn.

### 26.1. Ghi kết quả

| Điều quan sát | Giá trị |
| --- | --- |
| Enqueue A trước B | Có theo một publisher channel |
| Consumer A có nhận A đầu tiên? | … |
| Consumer B commit B lúc nào? | … |
| Consumer A NACK A lúc nào? | … |
| Lần giao lại của A do ai nhận? | … |
| Cờ redelivered ở lần giao lại | … |
| Thứ tự business commit | … |

Không chạy fault injection trên queue nghiệp vụ thật. Lab xóa **queue độc lập nó tạo ra** sau khi hai message được ACK; không dùng purge/delete queue sản xuất để kiểm thử.

## 27. Bài lab C: so sánh SAC và prefetch

Trên queue lab riêng:

1. Chạy hai consumer cạnh tranh, prefetch=5, handler A cố tình chậm, B nhanh. Quan sát commit order.
2. Chuyển sang một active consumer/SAC và prefetch=1, handler đồng bộ. Quan sát xử lý nối tiếp trong điều kiện không lỗi.
3. NACK A một lần; quan sát redelivery và hiệu ứng head-of-line.
4. Thử publish trên hai channels song song. Đối chiếu enqueue order và business version; không giả định order toàn cục.
5. Nếu dùng Spring, đặt rõ `concurrency: 1` và `prefetch: 1`, tránh async offload ngầm.
6. Nếu thử quorum, ghi RabbitMQ version và delivery-limit policy.

Điều cần rút ra: SAC/prefetch1 **giảm số nguồn reorder**, nhưng version validation vẫn hữu ích trong failover, duplicates và publishing từ nhiều nguồn.

### 27.1. Lab D: phiên bản business và missing predecessor

1. Tạo projection cho `orderId=O-1001` với `currentVersion=0`.
2. Đưa B(version=2) đến handler trước A(version=1).
3. Handler phát hiện gap và **không apply B**; đưa B vào parking-lot bền vững.
4. Sau khi A được xử lý, retry B.
5. Xác nhận DB tiến từ version 0 →1 →2, không commit version 2 trước 1.
6. Publish lại A cùng `eventId`; inbox chặn duplicate, không giảm version.
7. Kiểm tra parking-lot queue và retention để không giữ B vô hạn.

Nếu workflow event là subset được lọc của một event log lớn, điều kiện “version+1” phải được thay bằng **sequence có hợp đồng tương ứng**; không giả định mọi subscriber nhận mọi event version.

## 28. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / xử lý |
| --- | --- | --- |
| B commit trước A dù publisher gửi A rồi B | Competing consumers / prefetch / A chậm | Đo commit timestamp, ACK, concurrency |
| A redelivered=true nhưng DB chưa có A | Lần giao trước chưa commit | Xử lý theo inbox/version, không skip |
| A redelivered=false nhưng đã xử lý rồi | Publisher retry tạo publication mới | Dedupe theo event ID |
| Requeue liên tục một poison message | NACK requeue=true vô hạn | Bounded retry, backoff, DLQ |
| Một consumer thấy B trước A | Consumer khác nhận/requeue A, priority hoặc multi publisher | Queue consumers, publisher channels, redelivery |
| Spring listener không ngừng requeue exception | `defaultRequeueRejected=true` | Kiểm tra error handler, DLX, retry policy |
| Prefetch1 nhưng vẫn đảo commit | Nhiều active consumers / async handler | SAC, serial executor, transaction |
| SAC mà B vẫn apply trước A | A đi retry queue, nhiều publisher channels hoặc business gap | Version gate, replay/retry design |
| Quorum 4.3 NACK lặp nhưng không vào DLQ | `basic.nack` không tăng delivery-count | Application budget/delayed retry, hoặc reject phù hợp |
| Event có `x-death` nhưng redelivered=false | DLX/republish sang queue mới | Phân biệt broker requeue và republish |
| Priority cao đến sau nhưng xử lý chậm | Low-priority đã prefetch | Giảm prefetch, tách queues nếu cần |
| Classic priority queue nhiều mức gây RAM/CPU | `x-max-priority` quá cao | Giảm mức ở queue mới, migrate có kế hoạch |
| Quorum strict priority làm low priority bị đói | High-priority stream liên tục | Tách queues/worker budgets |
| ACK unknown delivery tag | ACK trên channel sai hoặc double ACK | Ack đúng channel và đúng tag |
| Queue `PRECONDITION_FAILED` sau thêm SAC/priority | Redeclare arguments khác queue hiện có | Lập kế hoạch migration, không xóa backlog |

### 28.1. Runbook điều tra

1. Xác định một `eventId`/`aggregateId` và business version cụ thể.
2. Tìm publish attempts, publisher channel và confirms.
3. Xác định enqueue queue, exchange/binding và priority.
4. Kiểm tra consumers, prefetch, SAC/concurrency, handler async hay sync.
5. Đối chiếu delivery timestamp, delivery tag, redelivered flag và ACK/NACK.
6. Kiểm tra DLX, retry delay, `x-death` và quorum delivery counters.
7. So business DB version/transaction với inbox records.
8. Khắc phục lỗi, rồi replay bằng stable event ID có idempotency.

## 29. Nhận định sai thường gặp

| Nhận định sai | Giải thích |
| --- | --- |
| “RabbitMQ FIFO nghĩa mọi consumer commit theo publish order.” | FIFO queue không đồng nghĩa business completion order |
| “Requeue luôn đẩy xuống cuối queue.” | RabbitMQ cố giữ vị trí ban đầu nếu có thể/gần đầu tùy concurrency |
| “Requeue luôn giao ngay message cũ trước mọi message mới.” | Không cam kết với nhiều consumers, prefetch và priority |
| “Prefetch=1 bảo đảm toàn hệ thống đúng thứ tự.” | Chỉ giới hạn unacked per consumer; competing consumers còn race |
| “NACK true sẽ tự chờ vài giây.” | Không có backoff mặc định |
| “redelivered=true nghĩa handler đã chạy.” | Có thể chưa tới ứng dụng lần trước |
| “redelivered=false nghĩa event chưa từng xử lý.” | Publisher có thể republish cùng event |
| “Publisher confirms bảo đảm consumer order.” | Confirm chỉ thuộc publish responsibility |
| “DLX retry giữ nguyên vị trí business event.” | Event rời queue, B/C có thể đi trước |
| “SAC loại được mọi race.” | Không loại nhiều publishers, duplicate và business-version gaps |
| “Priority bảo đảm version thấp được commit trước.” | Priority là scheduling, không phải invariant |
| “Quorum delivery-limit luôn tăng khi basic.nack.” | Không đúng từ RabbitMQ 4.3 |
| “x-death là tổng số lần consumer xử lý.” | Chỉ là lịch sử dead-lettering |
| “Chỉ cần log timestamps để chứng minh RabbitMQ đảo queue order.” | Clock drift, async logging và thread concurrency |
| “Version ≤ currentVersion luôn là duplicate.” | Cần event ID và hợp đồng state transitions |
| “ACK sau khi submit async task là đủ.” | Có thể ACK trước khi task thực sự commit |
| “Requeue nhiều message cùng lúc sẽ giữ thứ tự commit của cả batch.” | Nhiều consumers có thể xử lý tiếp theo lịch riêng |

## 30. Checklist thiết kế và kiểm thử

- [ ] Phân biệt publish/enqueue/delivery/commit order trong tài liệu hệ thống.
- [ ] Mọi business event quan trọng có `eventId` và `aggregateId` ổn định.
- [ ] Nếu cần causal ordering, có `aggregateVersion`/sequence được định nghĩa rõ.
- [ ] Kiểm tra publisher có nhiều channels/instances cho cùng entity không.
- [ ] Không dùng delivery tag/consumer tag/redelivered flag làm khóa nghiệp vụ.
- [ ] Manual ACK sau DB commit/idempotent processing.
- [ ] Có unique inbox constraint và retention bao phủ duplicate/replay window.
- [ ] Prefetch/concurrency được cấu hình có chủ đích theo ordering SLO.
- [ ] Dùng SAC hoặc per-key partition khi cần serial processing.
- [ ] Nếu dùng async handler, có serial executor/ACK coordination và lifecycle rõ.
- [ ] Có handling cho gap event, không apply version quá sớm.
- [ ] Có bounded retry/backoff, parking-lot/DLQ và reconciliation.
- [ ] Không NACK requeue=true vô hạn với poison message.
- [ ] Khi dùng quorum, kiểm tra semantics delivery counts của RabbitMQ version hiện tại.
- [ ] Hiểu RabbitMQ 4.3+ `basic.nack` không tự tăng delivery-count.
- [ ] Khi dùng priority, phân biệt classic `x-max-priority` và quorum 4.3+ strict priorities.
- [ ] Không kỳ vọng priority preempt deliveries đã được prefetch.
- [ ] Có giám sát Ready/Unacked, redelivery, NACK, DLQ, version gaps và inbox conflicts.
- [ ] Không chạy demo trên queues/virtual hosts production.
- [ ] Đã thử competing consumers, requeue, channel crash và late ACK trong lab.
- [ ] Đã thử publisher retry, duplicate logical event và out-of-order business versions.
- [ ] Có migration/partition-resize plan để không xử lý cùng aggregate ở hai nơi đồng thời.
- [ ] Có rollback/observability khi thay SAC/priority/retry policies.
- [ ] Không log payload nhạy cảm, cấp vhost permissions tối thiểu và TLS nếu cần.

## 31. Tổng kết và tài liệu tham khảo

**Requeue/redelivery là các cơ chế tin cậy giúp RabbitMQ giao lại những delivery chưa được consumer xác nhận**, nhưng chúng thay đổi lịch mà consumer nhìn thấy và có thể làm business commit diễn ra không đúng thứ tự publish ban đầu.

Ghi nhớ những điểm cốt lõi:

1. Queue có FIFO ở phạm vi cụ thể; **processing/commit order** là câu chuyện khác.
2. `basicNack(requeue=true)` không phải luôn append-to-tail, cũng không hứa delivery tiếp theo luôn là message đó.
3. Nhiều consumers, prefetch, async handlers, priority và failover làm tăng khả năng quan sát khác thứ tự.
4. `redelivered` chỉ phản ánh broker delivery history; không thay thế event ID/inbox.
5. DLX/retry queue có thể giúp backoff nhưng không giữ business causality tự động.
6. RabbitMQ 4.3 thay đổi quorum poison handling: `basic.nack` không tính failed delivery count; thiết kế retry phải aware version.
7. SAC/prefetch1 hoặc partition theo key giúp serial processing, nhưng **version guard** là lớp bảo vệ cuối nếu thứ tự nghiệp vụ thật sự quan trọng.
8. Publisher confirms, manual ACK, outbox, idempotency và monitoring là các lớp riêng, cần phối hợp để hệ thống phục hồi sau sự cố mà không đánh mất consistency.

### Tài liệu chính thức

- [RabbitMQ — Queues: Message Ordering](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Broker Semantics: Message Ordering Guarantees](https://www.rabbitmq.com/docs/semantics)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer)
- [RabbitMQ — Quorum Queues (Poison Message Handling, Delayed Retry)](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [Spring AMQP — Asynchronous Consumer and Prefetch](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Message Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
