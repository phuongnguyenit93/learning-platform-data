# Unknown delivery tag và lỗi chia sẻ channel giữa nhiều luồng trong RabbitMQ

## 1. Tình huống mở đầu và mục tiêu

Bài thuộc chương **Chẩn đoán sự cố** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Mục tiêu module là xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, hiểu exchange, queue, binding, routing và cơ chế gửi/nhận qua Java hoặc Spring AMQP; đồng thời thực hành publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Giả sử dịch vụ thanh toán đang chạy bốn Spring Boot consumers, mỗi consumer xử lý message rồi ACK. Đội phát triển thêm `CompletableFuture.runAsync()` để tăng throughput. Sau deploy:

```text
2026-11-28 10:04:12.947 [broker] channel error on connection ...,
  channel 7: operation basic.ack caused a channel exception:
  precondition_failed: unknown delivery tag 42

2026-11-28 10:04:12.951 [client] ShutdownSignalException:
  channel error; protocol method: #method<channel.close>(reply-code=406,
  reply-text=PRECONDITION_FAILED - unknown delivery tag 42, ...)

2026-11-28 10:04:13.003 [app] Consumer cancelled, reconnect scheduled
2026-11-28 10:04:13.113 [broker] messages_unacknowledged fell; redeliveries rose
```

Các dòng trên **minh họa**, không phải log thực tế của một hệ thống cụ thể. Câu hỏi:

- Delivery tag `42` là message ID hay sequence number của một AMQP channel?
- Vì sao channel `7` đóng dù TCP connection có thể vẫn mở?
- Vì sao một message đã được ghi DB vẫn có thể xuất hiện lại?
- Có phải nguyên nhân nằm ở RabbitMQ cluster, quorum queues, disk hoặc routing?
- Nếu cùng một `Channel` bị nhiều worker threads sử dụng, phải phân tích `basicAck(tag,true)` như thế nào?

**Mục tiêu:** xác định chính xác channel ownership của delivery, hiểu lỗi protocol, sửa code Java/Spring AMQP an toàn và chứng minh bằng kiểm thử không gây duplicate side effects.

### 1.1. Kết quả học tập

Sau bài học, bạn có thể:

1. Đọc đúng lỗi `PRECONDITION_FAILED - unknown delivery tag N` và phân biệt channel closure với connection closure.
2. Hiểu delivery tags là **số tăng dần theo từng channel**, không phải ID nghiệp vụ hay publisher-confirm sequence.
3. Tìm nguyên nhân ACK/NACK **hai lần**, ACK/NACK sai channel, ACK trên auto-ack delivery, ACK stale sau recovery và misuse `multiple=true`.
4. Giải thích vì sao dùng một RabbitMQ Java `Channel` đồng thời từ nhiều threads thường nguy hiểm, nhất là publish frame interleaving và out-of-order ACK.
5. Viết consumer Java Client manual-ack đồng bộ đúng, có flow lỗi và xử lý channel shutdown.
6. Thiết kế async worker completion với ACK được điều phối rõ ràng, `multiple=false`, channel/epoch tracking và idempotency.
7. Phân biệt Spring AMQP `AcknowledgeMode.AUTO`, `MANUAL`, `NONE`; tránh manual ACK trùng với container/framework ACK.
8. Điều tra bằng broker/client logs, `rabbitmqctl list_channels`, queue Ready/Unacked, consumer registrations, traces và event IDs.
9. Thiết kế unit/integration/concurrency tests để tái hiện deterministic double-ack, wrong-channel ack, out-of-order completion và recovery.
10. Đánh giá tác động tới publisher confirms, consumer redelivery, DLX/DLQ và dữ liệu đã commit trong database.

> **Phiên bản/phạm vi:** RabbitMQ AMQP **0-9-1** và RabbitMQ Java Client, Spring AMQP ở các releases hiện hành (hướng dẫn RabbitMQ 4.4). Không áp dụng delivery tag semantics này một-một cho RabbitMQ Stream Protocol hoặc AMQP 1.0. Từ RabbitMQ 4.3, acknowledgement timeout semantics đã thay đổi; xem mục riêng, không dùng tài liệu 3.x/4.1 để suy ra hành vi 4.3+.

## 2. Delivery tag: khóa nhận diện delivery trong *một channel*

### 2.1. Kiến trúc tối thiểu

```mermaid
flowchart LR
    Q["Queue orders.work"] --> C["Connection TCP #1"]
    C --> CH1["Channel 1"]
    C --> CH2["Channel 2"]
    CH1 --> D1["Consumer A: tag=1,2,3,..."]
    CH2 --> D2["Consumer B: tag=1,2,3,..."]
    D1 -->|"basic.ack on Channel 1"| CH1
    D2 -->|"basic.ack on Channel 2"| CH2
```

Khi broker gửi `basic.deliver`, frame chứa `delivery_tag`. RabbitMQ định nghĩa:

- Delivery tag là số nguyên dương tăng dần, **chỉ có ý nghĩa trong channel đã nhận delivery**.
- Mỗi channel có không gian delivery tag riêng; tag `1` có thể đồng thời xuất hiện trên Channel A và Channel B.
- ACK hoặc NACK hợp lệ phải được gửi **trên chính channel đã nhận delivery**.
- `basicAck(tag,false)` chỉ xác nhận một delivery có tag tương ứng trên channel.
- `basicAck(tag,true)` xác nhận **tất cả unacknowledged deliveries tới và bao gồm tag** trên channel đó.
- `basicNack(tag,multiple,requeue)` cũng có phạm vi channel; `basicReject(tag,requeue)` chỉ áp dụng một delivery.
- Sau khi một tag đã được ACK/NACK/reject, nó **không còn outstanding**, không thể ACK lại.
- Khi channel đóng và một channel mới được tạo, delivery tags của channel mới có thể bắt đầu lại từ giá trị thấp; không dùng tag cũ để xác nhận delivery mới.

**Tag không phải `messageId`.** Một message redeliver có thể nhận tag khác, một message ID có thể được xử lý nhiều lần, và hai channels có thể cùng có tag `7`. Ứng dụng cần `eventId`/idempotency key riêng để theo dõi business effects.

### 2.2. Ví dụ bằng bảng

| Sự kiện | Channel A | Channel B | Hợp lệ? |
| --- | --- | --- | --- |
| A nhận delivery tag=11 | A có tag 11 outstanding | B không liên quan | Có |
| A gửi `basicAck(11,false)` | Tag 11 được xử lý | Không đổi | Có |
| A gửi lại `basicAck(11,false)` | Tag 11 không outstanding nữa | Không đổi | **Lỗi 406** |
| B gửi `basicAck(11,false)` nhưng B chưa nhận delivery tag=11 | Không đổi | Không tồn tại tag 11 | **Lỗi 406** |
| B đã có *một delivery khác* tag=11 và gửi ACK do nhầm A | Delivery A không được ACK | Delivery B có thể bị ACK sai | **Nguy hiểm; không phải lúc nào cũng báo 406** |
| A nhận tags 12, 13, 14 rồi `basicAck(14,true)` | Cả 12–14 outstanding được xử lý | Không đổi | Có, **nếu tất cả đã xử lý nghiệp vụ xong** |
| A sau đó ACK 12 riêng | Tag 12 đã bị ACK theo lô | Không đổi | **Lỗi 406** |

Điểm quan trọng nhất khi điều tra cross-channel ACK: **sai channel có thể gây exception, nhưng nếu tag số đó trùng một delivery outstanding ở channel sai, broker có thể ACK nhầm delivery khác**. Vì vậy không xem “không có 406” là bằng chứng code an toàn.

### 2.3. Consumer ACK khác Publisher Confirm

```text
Consumer side:
  Broker  --> client: basic.deliver(delivery_tag=42) trên channel X
  Client  --> broker: basic.ack(delivery_tag=42) trên channel X

Publisher confirm side:
  Client  --> broker: basic.publish(sequence=... từ confirm mode)
  Broker  --> client: basic.ack(sequence=...) trên publisher channel Y

Hai luồng acknowledgement có thể dùng tên protocol basic.ack,
nhưng không cùng semantic, tag, trách nhiệm và chiều gửi.
```

Publisher sequence `Channel.getNextPublishSeqNo()` không phải consumer delivery tag. Không lấy publisher-confirm callback tags để gọi `Channel.basicAck` cho message nhận được; cũng không dùng `eventId` để làm delivery tag.

## 3. Khi RabbitMQ báo `unknown delivery tag` thì điều gì xảy ra?

### 3.1. Lỗi protocol ở cấp channel

Thông điệp điển hình:

```text
channel.close(reply-code=406,
              reply-text="PRECONDITION_FAILED - unknown delivery tag 42")
```

Broker không tìm thấy delivery outstanding phù hợp trên **channel gửi ACK/NACK**. Đây là **channel-level protocol exception**, thường gây:

1. Broker gửi `channel.close` và channel không còn usable.
2. TCP connection có thể vẫn mở; các channels khác trên cùng connection có thể tiếp tục hoạt động.
3. Những deliveries chưa ACK trên channel bị đóng sẽ được tự động requeue khi broker kết thúc channel.
4. Consumer trên channel đó bị ảnh hưởng/cancel; container/client có thể khởi tạo channel mới để tiếp tục.
5. Message đã commit DB nhưng ACK chưa chắc đã đến broker có thể **redeliver**.
6. Bất kỳ call tiếp theo trên channel đã đóng đều có thể ném `AlreadyClosedException`/`ShutdownSignalException`/I/O exception ở client.

**Không suy rằng broker bị crash hoặc queue bị mất dữ liệu.** `406 PRECONDITION_FAILED` thường là sai protocol từ phía client. Tuy nhiên việc đóng channel và requeue có thể gây tăng tải/retries nếu ứng dụng không idempotent.

### 3.2. Broker phản hồi bất đồng bộ

Lệnh `channel.basicAck(...)` thường gửi method không yêu cầu broker trả lời đồng bộ. Vì vậy đoạn code gây lỗi có thể **không ném exception ngay tại dòng ACK**, nhưng `ShutdownListener`/container error logs lại nhận `channel.close` sau một khoảng ngắn.

```java
// Phát hiện closure bằng callback thay vì chờ ACK() ném ngay:
channel.addShutdownListener(signal -> {
    System.err.println("Channel closed: " + signal.getReason());
});
```

Đây chỉ là ví dụ logging; production không log payload, secret hay token. Gắn connection name, channel identity, consumer tag, event ID đã xử lý an toàn và delivery tag để tương quan.

### 3.3. Đừng nhầm các mã lỗi khác

| Log/mã lỗi | Bản chất | Nguyên nhân ưu tiên |
| --- | --- | --- |
| `406 PRECONDITION_FAILED - unknown delivery tag N` | ACK/NACK sai state/channel | Duplicate, wrong channel, autoAck, batch race, stale |
| `406 PRECONDITION_FAILED - inequivalent arg x-queue-type` | Declare queue với arguments khác | Topology mismatch; **không phải** delivery ACK |
| `406 ... delivery acknowledgement timed out` | Delivery quá lâu chưa ACK (release/queue-type dependent) | Slow consumer/timeout, không nhất thiết double-ack |
| `403 ACCESS_REFUSED` | AuthZ resource/vhost | User permission |
| `404 NOT_FOUND` | Queue/exchange không có | Topology/resource race |
| `405 RESOURCE_LOCKED` | Exclusive queue bị truy cập sai connection | Queue ownership |
| Connection-level frame error | Có thể publish concurrent trên shared Channel | Frame interleaving, không chỉ consumer ACK |
| `AlreadyClosedException` ở client | Hậu quả channel đã đóng | Tìm *lỗi đầu tiên* trong broker logs |

Tìm **reply-text đầy đủ**, không chỉ `PRECONDITION_FAILED`. Hai lỗi 406 với nội dung khác nhau cần runbook khác nhau.

### 3.4. Sự khác biệt acknowledgement timeout từ RabbitMQ 4.3

Trong RabbitMQ 4.3+, **delivery acknowledgement timeout chỉ áp dụng cho quorum queues** theo consumer documentation. Khi hết hạn:

- Với **AMQP 0-9-1**, broker có thể **cancel consumer** nếu client hỗ trợ consumer cancel notifications; nếu không, channel bị đóng `PRECONDITION_FAILED`.
- Với RabbitMQ 4.2 trở về trước, tài liệu mô tả channel bị đóng khi delivery timeout với phạm vi áp dụng khác.
- Mặc định timeout thường **30 phút**, có cấu hình theo node/policy/queue theo docs.
- Đây là tình huống **delivery chưa ACK kịp**, không đồng nhất với `unknown delivery tag` do ACK sai.

Vì vậy phải ghi **RabbitMQ version**, queue type, timeout config và exact log reason trước khi suy “channel đóng vì duplicate ACK”.

## 4. Bảy nhóm nguyên nhân cần kiểm tra trước tiên

| Ưu tiên | Lỗi | Mô tả gốc | Cách xác nhận |
| --- | --- | --- | --- |
| 1 | **Double ACK/NACK** | Cùng tag bị xác nhận hai lần | Trace mỗi delivery có hơn một terminal action |
| 2 | **Wrong Channel** | Delivery từ channel A, ACK trên B | Log connection/channel identity của receive và ACK |
| 3 | **`autoAck=true` nhưng code vẫn ACK** | Broker đã coi delivery acknowledged tự động | Đọc `basicConsume(...autoAck...)` hoặc Spring `NONE` |
| 4 | **`multiple=true` + async out-of-order** | ACK theo batch làm tags khác bị ACK trước khi worker chúng xong | Ghi completion order và batch ACK scopes |
| 5 | **Spring `AUTO` + manual ACK** | Container tự ACK và listener cũng ACK | Kiểm tra factory `AcknowledgeMode`, listener signature |
| 6 | **Stale ACK sau reconnect/channel recreate** | Task cũ giữ tag/channel từ phiên trước | Ghi recovery generation, shutdown/recreate timeline |
| 7 | **Chia sẻ Channel concurrent** | Threads cùng publish/ACK/close, frame interleaving hoặc ack collisions | Code search `Channel` singleton, Executor/parallel streams |

Ngoài ra, `basicNack`/`basicReject` cũng là **terminal settlement**: gửi NACK/reject xong không được tiếp tục ACK cùng delivery tag. Exception handler gây double-settle là lỗi phổ biến khi `basicAck` phát sinh IOException và code bắt `Exception` rồi lập tức NACK.

### 4.1. Ví dụ lỗi do ACK hai lần

```java
// WRONG: code demo tuyệt đối không copy vào production.
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false); // tag được settle
channel.basicAck(tag, false); // broker sẽ báo unknown delivery tag
```

Hãy kiểm tra mọi nhánh:

- `try` thành công ACK, `finally` lại ACK;
- Error handler NACK rồi một interceptor ACK;
- Listener tự ACK trong khi container ở AUTO;
- Retry helper và callback cùng settle một tag;
- Function return sớm không ngăn logic chung ở `finally`.

### 4.2. Ví dụ sai channel

```java
// WRONG: delivery nhận trên consumerChannel nhưng ack qua anotherChannel.
long tag = delivery.getEnvelope().getDeliveryTag();
anotherChannel.basicAck(tag, false);
```

Một số hệ thống tạo shared `Channel ackChannel` khi khởi tạo và cố dùng nó xử lý ACK cho mọi consumers. Đây là sai: delivery tag không global. Cần giữ channel nhận delivery và ACK trên **chính** channel đó.

### 4.3. Ví dụ autoAck không có outstanding delivery

```java
// WRONG:
boolean autoAck = true;
consumerChannel.basicConsume("orders.work", autoAck, callback, tag -> {});

// Trong callback:
consumerChannel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
```

Broker đã coi delivery được xử lý khi gửi ở chế độ autoAck; không có pending consumer acknowledgement tương ứng để xác nhận. Chọn `autoAck=false` nếu muốn manual ACK.

### 4.4. Ví dụ multiple ACK out-of-order

```text
Một channel giao tags: 41, 42, 43, 44.

Task #44 hoàn thành nhanh.
Thread D gửi basicAck(44, multiple=true).
=> Broker ACK 41/42/43/44, kể cả 41/42/43 còn chạy.

Task #41 sau đó hoàn thành.
Thread A gửi basicAck(41, multiple=false).
=> unknown delivery tag 41 -> broker đóng channel.

Hậu quả phụ:
  nếu #42/#43 fail sau đó, broker đã coi chúng ACK thành công,
  dẫn đến nguy cơ mất xử lý nghiệp vụ dù không có redelivery.
```

**Không sửa bằng cách chỉ `synchronized(channel)`**. Lock giúp tránh frame interleaving, nhưng không đảo lại semantic `multiple=true`: ACK high tag vẫn xác nhận các lower tags chưa hoàn thành. Cần `multiple=false` cho các completions độc lập, hoặc một bộ điều phối batch ACK theo **contiguous completed prefix** đã có kiểm chứng.

## 5. Java Client Channel và thread-safety: mô hình an toàn

### 5.1. Một Connection có nhiều Channels; một Channel không nên chia ngẫu nhiên

```mermaid
flowchart TB
    CN["Một Connection TCP (long-lived)"] --> P1["Publisher channel P1"]
    CN --> P2["Publisher channel P2"]
    CN --> C1["Consumer channel C1"]
    CN --> C2["Consumer channel C2"]
    P1 --> T1["Publisher thread / pool lease"]
    P2 --> T2["Publisher thread / pool lease"]
    C1 --> H1["Consumer callback + ack coordination C1"]
    C2 --> H2["Consumer callback + ack coordination C2"]
```

Theo RabbitMQ Java Client guide:

- Có thể share **Connection** giữa nhiều threads; mỗi consumer/publisher logical path nên có channel riêng hoặc channel pool có **exclusive lease**.
- `Channel` không được thiết kế làm singleton dùng đồng thời cho mọi threads.
- Một số operations có thể chạy đồng thời **trong điều kiện hẹp**, nhưng khả năng này không có nghĩa mọi call thread-safe.
- Concurrent `basicPublish` trên chung channel có thể **interleave AMQP frames**, gây connection-level protocol errors; nếu buộc phải share cần explicit synchronization, nhưng channel riêng dễ an toàn hơn.
- Channel nên reasonably long-lived, **không mở một channel cho mỗi message**.
- Java client dispatch consumer callbacks qua executor riêng của Connection, không phải nhất thiết trên thread đã tạo Channel; callback per-channel được dispatch theo thứ tự received, nhưng worker threads mà code tự tạo có thể hoàn tất ngẫu nhiên.
- Single-message ACK `multiple=false` từ worker thread khác **có thể an toàn** khi channel còn đúng lifecycle; batch ACK `multiple=true` từ concurrent worker completions **không an toàn**.

### 5.2. Anti-pattern: Singleton Channel dùng toàn bộ pool

```java
// WRONG: sharedChannel là singleton, nhiều worker threads cùng sử dụng.
class UnsafePublisher {
    private final Channel sharedChannel;

    UnsafePublisher(Channel sharedChannel) {
        this.sharedChannel = sharedChannel;
    }

    void publish(String key, byte[] body) throws Exception {
        sharedChannel.basicPublish("orders.events", key, null, body);
        // Các threads khác đồng thời publish -> frames có thể interleave.
    }
}
```

Cần **channel per publishing thread** hoặc quản lý channel pool với một owner tại mỗi thời điểm. Với Spring AMQP, dùng `RabbitTemplate`/`CachingConnectionFactory` đúng framework lifecycle thay vì giữ một raw `Channel` global cho mọi listener/publisher.

### 5.3. Vấn đề phân tán callback

Giả sử cùng channel có hai consumers; callback được dispatch sequentially per channel. Nhưng nếu mỗi callback làm:

```java
executor.submit(() -> processAndAck(sharedChannel, tag, body));
```

thì thời điểm hoàn tất sẽ không còn tuần tự. Thậm chí `handleDelivery` kết thúc nhanh và tiếp tục nhận tags mới, trong khi pool đang xử lý tags cũ. Đây là bình thường cho async processing, nhưng đòi hỏi:

- Không dùng batch ACK `multiple=true` khi chưa tính hết outstanding tags;
- Không lưu `deliveryTag` vào queue toàn cục mà bỏ mất owner channel/epoch;
- Giới hạn concurrent in-flight phù hợp `basicQos(prefetch)` và downstream DB capacity;
- Không để old worker completion ACK nhầm sau channel shutdown/recovery;
- Dừng/synchronize pool và ack dispatcher khi cancel consumer.

### 5.4. Publisher confirm callback không phải consumer ACK dispatcher

Một shared `Channel` vừa publish và consume có thể có:

- Publisher confirm callbacks từ broker cho **outbound publish sequences**;
- Consumer delivery callbacks với **inbound delivery tags**.

Không trộn chúng vào một `Map<Long,Message>` chỉ key bằng `long tag`. Nếu cùng một code xử lý cả hai loại, dùng explicit `kind`, channel session identity và correlation IDs riêng; tốt nhất **tách publisher và consumer channels**.

## 6. Java Client: consumer đồng bộ, single-message ACK đúng

### 6.1. Nguyên tắc cấu trúc

Một flow đơn giản:

```mermaid
flowchart TD
    R["basic.deliver(tag, channel)"] --> TRY["Business process"]
    TRY --> OK{"Kết quả"}
    OK -- Success --> DB["DB transaction committed"]
    DB --> ACK["basicAck(tag, false) - SAME channel"]
    OK -- Permanent failure --> NACK["basicNack(tag, false, false) - DLX nếu có"]
    OK -- Transient failure --> REQ["Retry/backoff, not hot infinite requeue"]
    ACK --> E["No second settle"]
    NACK --> E
    REQ --> E
```

**Điều cần tránh:** bao cả `process()` và `basicAck()` trong một `try/catch(Exception)` rồi gọi `basicNack()` ở catch. Nếu ACK đã được gửi nhưng sau đó ném exception bất ngờ, tiếp tục NACK sẽ double-settle; nếu ACK đang trong outcome UNKNOWN do network, NACK cũng không chắc an toàn.

### 6.2. Ví dụ Java Client đơn giản

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class SafeManualAckConsumer {

    interface Processor {
        // Ghi DB business và idempotency trong transaction.
        void commitIdempotently(String json) throws Exception;
    }

    static void start(ConnectionFactory factory, Processor processor)
            throws Exception {

        Connection connection = factory.newConnection("orders-consumer");
        Channel channel = connection.createChannel();

        channel.basicQos(16);
        channel.addShutdownListener(
            signal -> System.err.println("consumer channel closed: "
                                          + signal.getReason()));

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String json = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

            try {
                processor.commitIdempotently(json);
            } catch (Exception businessFailure) {
                // Demo: permanent failure được DLX nếu queue cấu hình DLX.
                // Production phải phân loại transient vs permanent.
                channel.basicNack(tag, false, false);
                return; // KHÔNG ack lần nữa
            }

            // Ack I/O được đặt ngoài catch businessFailure.
            // Không gọi nack như "fallback" nếu ACK vừa phát lỗi I/O:
            // broker outcome có thể chưa xác định.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
            "orders.work", false, callback, consumerTag -> {});

        // Lifecycle của demo đơn giản; real app cần shutdown hooks,
        // đóng channel/connection sau khi drain và kiểm tra in-flight.
        new CountDownLatch(1).await();
    }
}
```

**Giải thích:**

- `false` trong `basicConsume` là **manual-ack mode**.
- Delivery tag lấy từ đúng delivery; `channel` là đúng channel đã tạo consumer.
- `basicAck(tag,false)` xác nhận **một** delivery; không batch ACK vô tình.
- Nếu business permanent failure, `basicNack(tag,false,false)` dead-letter nếu DLX được cấu hình, nếu không có thể bị discard; nên có DLQ.
- Nếu DB commit thành công rồi ACK thất lạc, message có thể redeliver; processor cần eventId unique constraint.
- `new CountDownLatch(1).await()` chỉ làm app demo sống, không phải production lifecycle implementation.
- Chưa có retry/backoff/poison-message circuit breaker; phải thêm theo policy của module.

### 6.3. Không dùng `finally` để ACK mọi trường hợp

```java
// WRONG:
try {
    processor.process(body);
    channel.basicAck(tag, false);
} catch (Exception e) {
    channel.basicNack(tag, false, false);
} finally {
    channel.basicAck(tag, false); // double settle
}
```

Việc settle message cần **một quyết định cuối cùng**. Có thể dùng FSM như `RECEIVED → PROCESSING → ACK_SENT / NACK_SENT / UNKNOWN` và chặn mỗi delivery khỏi hơn một terminal action; tuy nhiên app-side FSM không thay broker check hoặc xử lý network uncertainty.

## 7. Xử lý đa luồng: tách công việc và xử lý ACK

### 7.1. Hai chiến lược có thể chọn

**Chiến lược A — Nhiều consumer channels độc lập:**

- Mỗi consumer/channel xử lý tuần tự hoặc theo mức concurrency của framework.
- Scale bằng nhiều channels/consumers, tránh tự tạo một global channel singleton.
- Với Spring `SimpleRabbitListenerContainerFactory`, tăng `concurrentConsumers`/`maxConcurrentConsumers` có kiểm soát; mỗi consumer có channel lifecycle của container.
- Chọn prefetch theo DB throughput, không tăng concurrency mù quáng.

**Chiến lược B — Một channel giao cho pool làm business, ACK serialized:**

- Consumer callback nhận `deliveryTag` và payload, gắn với `channelIdentity + generation`.
- Worker thread chỉ xử lý business và báo kết quả immutable.
- Một ACK coordinator riêng cho channel kiểm tra lifecycle, kết quả DB và gọi `basicAck(tag,false)` hoặc `basicNack(tag,false,...)`.
- Không ACK `multiple=true` khi workers out-of-order.
- Khi channel bị đóng, coordinator **không cố ACK các deliveries cũ trên channel mới**; để broker redeliver và idempotent consumer xử lý lại.
- Có backpressure và stop/drain để tránh memory queue của executor tăng vô hạn.

### 7.2. Pseudocode ACK coordinator có channel generation

```text
onDelivery(channel, generation, delivery):
    tag = delivery.envelope.deliveryTag
    workerPool.submit(() -> {
        result = processBusinessIdempotently(delivery.body)
        completionQueue.put({
            sameChannel: channel,
            generation: generation,
            tag: tag,
            outcome: result
        })
    })

ackCoordinator(single-thread per-channel):
    completion = completionQueue.take()
    if channel closed OR generation != currentGeneration:
        mark "old outcome; broker redelivery will reconcile"
        do NOT ack/nack on new channel
    else if outcome == BUSINESS_COMMITTED:
        channel.basicAck(tag, multiple=false)
    else if outcome == PERMANENT_FAILURE:
        channel.basicNack(tag, multiple=false, requeue=false)
    else:
        retry according to explicit bounded/backoff policy

onChannelShutdown:
    increment generation
    stop accepting old completions
    close/replace channel via consumer lifecycle owner
    rely on broker redelivery + idempotent DB
```

Đây là **pseudocode kiến trúc**, không phải RabbitMQ Java client API nguyên văn. Cần thực hiện đồng bộ đúng giữa check epoch và thao tác ACK: nếu connection có thể recover trong lúc check rồi ACK, vẫn có race. Phải gắn ownership và shutdown/recovery state vào một serialized lifecycle, không chỉ dựa vào `channel.isOpen()`.

### 7.3. Một ví dụ concurrent ACK nguy hiểm

```java
// WRONG: workers hoàn thành không theo tag, nhưng ACK một dải.
pool.submit(() -> {
    businessWork(body);
    consumerChannel.basicAck(tag, true);
});
```

Kể cả có `synchronized(consumerChannel)` quanh lệnh ACK, thứ tự hoàn tất vẫn có thể 44,41,43,42; ACK 44 theo batch đã bao luôn ba tasks chưa hoàn tất. Fix tối thiểu là `multiple=false` cho từng task, cộng đúng channel lifecycle.

### 7.4. Channel pool cho publisher khác channel pool cho consumer

Publisher có thể dùng **exclusive leased channels** từ pool, với confirms correlated per lease; một publisher thread trả channel về pool **sau khi** state publish/confirm được xử lý theo contract. Không copy mô hình đó trực tiếp thành “borrow any channel just to ACK consumer delivery” vì ACK **bắt buộc thuộc delivery channel gốc**.

Consumer channel nhận message phải được giữ gắn với subscription/delivery tới khi ACK/NACK hoặc shutdown. Borrow channel ngẫu nhiên từ pool để gửi ACK là một thiết kế sai, dù vừa borrow được một channel số giống nhau.

## 8. Spring AMQP: ai sở hữu việc ACK?

### 8.1. Ba chế độ của listener container

Spring AMQP gọi `AcknowledgeMode` với các giá trị **AUTO, MANUAL, NONE**. Chú ý tên `AUTO` khác hẳn thuật ngữ broker `autoAck`:

| Spring mode | Ai phát consumer ACK? | Code listener nên làm gì? | Rủi ro khi làm sai |
| --- | --- | --- | --- |
| `AUTO` | **Container** sau khi listener hoàn tất thành công; xử lý reject/nack theo exception và cấu hình | Business logic, trả về hoặc throw exception; **không tự basicAck** | Manual ack rồi container ACK lại → unknown tag |
| `MANUAL` | **Listener hoặc cơ chế async acknowledgement của framework** theo thiết kế | Settle tag rõ ràng đúng channel; không ACK lại nếu framework async hoàn tất đã ACK | Quên ACK → Unacked/timeout; double ACK |
| `NONE` | **Broker auto-ack** khi delivery được gửi; không có manual pending ack | Không gửi `basicAck`; chấp nhận at-most-once risk | ACK tay → unknown tag hoặc state sai |

Spring `AUTO` là *container-managed manual AMQP ack*, **không** đồng nghĩa `basicConsume(autoAck=true)`. Trong Spring `MANUAL`, người lập trình phải xác định ownership; đừng trộn listener code, error handler, async completion và retry interceptor thành nhiều thành phần cùng gửi settlement.

### 8.2. Cấu hình container dùng MANUAL rõ ràng

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderAckConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory orderManualAckFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(3);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(16);
        return factory;
    }
}
```

Đây là một **factory được chỉ định riêng** cho listener manual ACK. Với Spring Boot, bean factory tự tạo có thể không kế thừa mọi auto-configured customizations; cần xác minh versions, connection factory, retry/advice/error handler configuration thật.

### 8.3. Listener MANUAL với tag/channel do container cung cấp

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderManualAckListener {

    private final OrderProcessor processor;

    public OrderManualAckListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        id = "orders-manual-consumer",
        queues = "orders.work",
        containerFactory = "orderManualAckFactory"
    )
    public void handle(
            String json,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag)
            throws IOException {

        try {
            processor.commitIdempotently(json);
        } catch (NonRetryableOrderException error) {
            channel.basicReject(tag, false); // DLX nếu có
            return; // Chặn mọi ACK sau reject
        } catch (TransientOrderException error) {
            // Trong production: retry bounded/backoff, không hot loop.
            channel.basicNack(tag, false, false);
            return;
        }

        // Chỉ ACK tag của delivery hiện tại, đúng channel container đưa vào.
        channel.basicAck(tag, false);
    }
}
```

`OrderProcessor` và hai exception classes là **thành phần nghiệp vụ giả định**; cần định nghĩa trong ứng dụng thật. Một transient failure ở ví dụ được NACK `requeue=false` để đưa DLQ, sau đó worker retry policy riêng; không tự động coi mọi lỗi transient đều cần nack-requeue nóng. Có thể chọn retry delay/backoff và DLX topology cụ thể theo SLA.

**Lưu ý vận hành:** lỗi I/O khi gửi ACK không được mặc định biến thành `basicNack` cùng tag. Outcome chưa rõ, channel có thể đã đóng; dùng reconnect/redelivery/idempotency thay vì cố settle lần hai.

### 8.4. Listener AUTO: để Spring ACK

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderAutoAckListener {

    private final OrderProcessor processor;

    OrderAutoAckListener(OrderProcessor processor) {
        this.processor = processor;
    }

    // Factory phải thực sự ở AcknowledgeMode.AUTO (default của Spring).
    @RabbitListener(
        id = "orders-auto-consumer",
        queues = "orders.work",
        ackMode = "AUTO"
    )
    void handle(String json) {
        processor.commitIdempotently(json);
        // KHÔNG gọi Channel.basicAck; container sẽ ACK khi method thành công.
    }
}
```

Trong AUTO:

- Exception được throw sẽ đi qua container advice/error handling; requeue vs DLX theo chính sách `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, retries/recoverer.
- Nếu code **bắt exception rồi return bình thường**, container có thể coi là thành công và ACK, dù nghiệp vụ fail.
- Nếu code dùng `@Async void` nhưng method trả về trước khi business work hoàn tất, container có thể ACK sớm; dùng async return types được Spring hỗ trợ thay vì fire-and-forget.
- Không mix AUTO với manual ACK chỉ vì method nhận tham số `Channel`.

### 8.5. Anti-pattern: MANUAL trong listener nhưng AUTO ở factory

```java
// WRONG nếu factory thực sự AcknowledgeMode.AUTO:
@RabbitListener(queues = "orders.work")
public void handle(String json, Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

    processor.commitIdempotently(json);
    channel.basicAck(tag, false); // listener ACK một lần
    // Container AUTO sẽ ACK sau khi method return -> double settle.
}
```

**Fix:** chọn một owner:

1. **AUTO:** xóa `Channel.basicAck/basicNack/basicReject` khỏi listener, để container settle.
2. **MANUAL:** cấu hình `AcknowledgeMode.MANUAL` (factory hoặc `@RabbitListener(ackMode="MANUAL")`), listener settle một lần.
3. **Async return type:** cho framework điều phối completion ACK/NACK; **không** cộng thêm manual ACK tay.

### 8.6. Async `@RabbitListener` return type: framework tự điều phối kết quả

Spring AMQP hỗ trợ listener trả `CompletableFuture<?>`, `Mono<?>` và Kotlin `suspend` trong điều kiện phù hợp. Theo Spring docs, async returns cần `MANUAL` để consumer thread không ACK sớm; từ các versions Spring AMQP 2.2.21/2.3.13/2.4.1, framework có thể tự chọn `MANUAL` khi phát hiện async return.

Ví dụ **mô hình khái niệm**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderAsyncListener {

    private final OrderProcessor processor;
    private final Executor boundedWorkerExecutor;

    OrderAsyncListener(OrderProcessor processor, Executor boundedWorkerExecutor) {
        this.processor = processor;
        this.boundedWorkerExecutor = boundedWorkerExecutor;
    }

    @RabbitListener(
        id = "orders-async-consumer",
        queues = "orders.async",
        ackMode = "MANUAL"
    )
    CompletableFuture<Void> handle(String json) {
        // Spring xử lý ACK/NACK khi future hoàn tất.
        // KHÔNG gọi Channel.basicAck() trong future.
        return CompletableFuture.runAsync(
            () -> processor.commitIdempotently(json),
            boundedWorkerExecutor);
    }
}
```

- `OrderProcessor` giả định xử lý DB idempotently; `Executor` phải có bounded queue/concurrency và rejection policy.
- Cần bắt lỗi *trước khi future được tạo* và trả một failed future phù hợp (thay vì để method ném exception và thiếu async completion contract), theo Spring AMQP docs.
- Spring có thể ACK/NACK khi future complete; **không** để callback khác ACK cùng tag.
- Semantics requeue khi future fail phụ thuộc error type, `defaultRequeueRejected` và container configuration; tránh infinite poison retries.
- Không dùng raw `CompletableFuture.supplyAsync` rồi đồng thời manual ACK ở completion handler.
- Test trên đúng Spring AMQP version: async return handling thay đổi theo versions, không áp dụng giả định từ listener đồng bộ.

### 8.7. Nhiều listener containers không có nghĩa share cùng consumer Channel

Với Spring `SimpleMessageListenerContainer`/`DirectMessageListenerContainer`, framework quản lý channel/consumer lifecycle. `concurrency=8` thường tạo nhiều consumers/channels; nó **không** hợp thức hóa việc lấy Channel từ delivery A rồi giao nó cho mọi threads để ACK tags thuộc consumers khác.

Không lưu container-managed `Channel` trong static field, singleton `ConcurrentHashMap<Long,Channel>` key chỉ bằng tag, hoặc dùng `RabbitTemplate.execute(...)` mượn một publisher channel ngẫu nhiên để ACK consumer deliveries.

## 9. Recovery: ACK trễ từ channel cũ và semantics Java Client

### 9.1. Timeline mất mạng giữa DB commit và ACK

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant CH as Channel epoch N
    participant DB as Business DB
    participant RK as Recovered Channel epoch N+1
    MQ->>CH: Deliver event E-83, tag 17
    CH->>DB: Commit E-83
    Note over CH,MQ: TCP reset trước khi ACK được xác nhận
    MQ->>MQ: Channel lost; delivery outstanding requeued
    CH-->>RK: Client automatic connection/channel recovery
    MQ->>RK: Redeliver E-83, new delivery tag
    RK->>DB: Check idempotency -> already committed
    RK->>MQ: ACK new delivery tag
```

Khi AMQP channel được tạo lại, delivery tag sequence được reset. **Không được** lấy tag `17` từ old epoch để ACK delivery hiện tại trên một channel mới.

### 9.2. Java Client automatic recovery có lớp bảo vệ riêng

Java Client theo official guide:

- Khi connection tự phục hồi, thư viện khôi phục channels, consumers và settings phù hợp.
- Delivery tags ở broker được reset sau recovery.
- Thư viện theo dõi, điều chỉnh và ánh xạ delivery tags để giữ tính đơn điệu từ góc nhìn client.
- `Channel.basicAck/basicNack/basicReject` có thể dịch tag adjusted về tag broker đang dùng.
- **Acknowledgements với stale tags sẽ không được gửi** nếu client xác định tag đã thuộc phiên cũ.
- Ứng dụng vẫn phải chịu được redelivery/idempotency.

Vì vậy **không kết luận mọi ACK trễ sau reconnect luôn gây `unknown delivery tag`**. Đây là hành vi phụ thuộc client/version và cách code giữ raw Channel hay tự tạo channel mới; giải pháp an toàn vẫn là không dùng old tag sau channel lifecycle change.

### 9.3. Protocol channel error không tự được Java Client automatic recovery sửa

Một điểm RabbitMQ Java Client docs nhấn mạnh:

- Automatic recovery xử lý connection/I/O failure, mất heartbeat và các trường hợp tương ứng.
- **Channel-level protocol exception do unknown tag không kích hoạt automatic connection recovery.**
- Channel đã bị đóng vì protocol error sẽ không được hồi sinh tự động chỉ vì connection vẫn tồn tại.
- Ứng dụng hoặc framework container phải quyết định tái tạo channel/consumer đúng, **sau khi sửa nguyên nhân**.

**Đừng viết retry loop `basicAck(tag)` trên một channel đã đóng**. Điều đó chỉ tạo thêm `AlreadyClosedException`. Đồng thời không restart tất cả broker nodes để chữa lỗi protocol phía client.

### 9.4. Spring listener container vs raw Java Client recovery

- Với **raw Java Client**, ứng dụng sở hữu lifecycle channel/consumer; phải đăng ký shutdown/recovery callbacks và xử lý unexpected channel-level errors.
- Với **Spring AMQP**, listener container và `CachingConnectionFactory` có cơ chế reconnect/restart consumers riêng. Đừng kết hợp raw Java automatic recovery thủ công với Spring container recovery mà không có design rõ ràng.
- Các listener invocations cũ (đặc biệt async completions) có thể hoàn tất khi channel/container đã bị restart; framework và ứng dụng cần tránh settle old delivery một cách sai.
- Dùng logs chứa listener ID, channel generation/consumer tag khi debug. Đừng dựa duy nhất vào số channel 7 vì số này cũng có thể được tái sử dụng sau reconnect.

### 9.5. Channel closures do topology khác unknown tag

Nếu stacktrace `AlreadyClosedException` xuất hiện ngay sau deploy, phải tìm **causal broker shutdown reason**:

```text
PRECONDITION_FAILED - inequivalent arg 'x-queue-type' for queue orders.work
```

Đó là queue declaration mismatch, không liên quan double ACK. `RabbitAdmin` tự redeclare trên startup/reconnect có thể là nơi phát ra 406. Không “fix” bằng cách đổi `ackMode` khi nguyên nhân là queue arguments không khớp.

## 10. Runbook điều tra production: theo thứ tự chứng cứ

### 10.1. Mười phút đầu: không vội restart RabbitMQ

1. Ghi chính xác **thời điểm, node, vhost, connection name, channel number, consumer tag, delivery tag, error reply-text**.
2. Xem broker logs và ứng dụng để xác định **lệnh nào là nguồn lỗi đầu tiên** (ACK/NACK/reject vs declare/timeout).
3. Xem trend channel closures/reopens, consumer count, Ready/Unacked, redeliveries và DLQ.
4. Đọc active listener config: Java `basicConsume(autoAck)` hay Spring `AUTO/MANUAL/NONE`?
5. Kiểm tra sau deployment có thêm `ExecutorService`, `CompletableFuture`, parallel stream hoặc callback thay đổi ACK semantics không.
6. Kiểm tra channel sharing: `Channel` static singleton, global pool dùng chung giữa consumers, ACK đúng channel hay không.
7. Nếu có `basicAck(tag,true)`, xác định completion order và outstanding lower tags.
8. Kiểm tra network recovery/restart timeline; liệu worker completion có đến từ epoch cũ không?
9. Bảo vệ business data: publisher outbox/confirm UNKNOWN, consumer DB idempotency, DLX/poison retries.
10. Canary patch trong môi trường test, không làm restart storm hoặc mất quorum ở production.

### 10.2. CLI kiểm tra broker trong phạm vi read-only

```bash
# Bản đồ RabbitMQ cluster và node health:
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics status

# Queue backlog, consumer count theo vhost:
rabbitmqctl list_queues -p /shop \
  name type messages_ready messages_unacknowledged consumers

# Channel-level outstanding deliveries; fields theo RabbitMQ CLI docs:
rabbitmqctl list_channels \
  connection consumer_count messages_unacknowledged messages_unconfirmed prefetch_count

# Ai kết nối? Có bao nhiêu channels/consumers:
rabbitmqctl list_connections name user state peer_host channels

# Consumer metadata:
rabbitmqctl list_consumers -p /shop

# Khi vấn đề queue quorum:
rabbitmq-queues quorum_status -p /shop orders.work
```

**Chú ý:**

- CLI thường chạy trên node đang được chỉ định; cluster-wide view có thể cần tổng hợp theo node/vhost.
- `messages_unacknowledged` là số deliveries chưa ACK, **không phải số business events chưa commit**.
- `messages_unconfirmed` ở channel là outstanding publisher confirms, **không phải consumer ACKs**.
- Khi channel vừa đóng, lệnh list_channels có thể không còn thấy nó; phải đọc historical logs/metrics tại thời điểm xảy ra lỗi.
- Không log full message bodies, passwords hoặc token headers để tìm tag; delivery tag + eventId đã xử lý privacy thường đủ.

### 10.3. Mẫu log field ở ứng dụng

```json
{
  "event": "rabbitmq.consumer.settlement",
  "application": "orders-worker",
  "listenerId": "orders-manual-consumer",
  "connectionName": "orders-worker-pod-07",
  "channelId": "CH-SESSION-93",
  "consumerTag": "orders-ctag-1",
  "deliveryTag": 42,
  "eventId": "E-5832",
  "settlement": "ACK",
  "multiple": false,
  "businessCommit": "COMMITTED",
  "thread": "listener-3",
  "epoch": 93
}
```

`channelId`/`epoch` là **application instrumentation** (không tự động được RabbitMQ cấp theo format trên). EventId nếu có dữ liệu nhạy cảm cần hash/redact hoặc lưu trong secure logs; **không** gắn eventId vào Prometheus labels vì high cardinality.

### 10.4. Đối chiếu ba nguồn

| Nguồn | Cần thu | Điểm hạn chế |
| --- | --- | --- |
| Broker log | `channel.close 406`, exact reply-text, channel/connection | Không biết DB business đã commit |
| Java/Spring log | Lúc nhận tag, lúc ACK/NACK, thread, listener config | App có thể log ACK sent nhưng broker chưa nhận |
| DB/outbox/inbox | Unique event ID, commit timestamps, pending/confirmed | Không tự biết tag/channel của broker |
| Metrics | Rate/duration, channel closures, Ready/Unacked, redelivery | Dữ liệu tổng hợp có thể che một event |
| Distributed traces | Consumer invocation, DB span, outbound publishes | Sampling có thể thiếu event bị lỗi |

Kết luận chính xác phải liên kết **delivery lifecycle** với **business transaction state**, không chỉ nhìn lỗi Java exception một mình.

### 10.5. Lỗi liên tiếp sau một 406

Khi channel đóng, nhiều tasks outstanding cùng trả exception. Chúng có thể tạo hàng trăm stacktraces `AlreadyClosedException`. **Ưu tiên root exception đầu tiên**, sau đó xác nhận liệu remaining Unacked đã requeue và app đã redeliver/idempotently process chưa.

Không tạo alert “RabbitMQ broker outage” từ một channel-level 406 nếu node/cluster vẫn healthy; cần alert chất lượng consumer code, redelivery/DB retry rate và business SLO.

## 11. Tác động tới tính nhất quán và dữ liệu

### 11.1. Ba trạng thái phải phân biệt

| Trạng thái | Có thể xảy ra sau unknown tag? | Rủi ro |
| --- | --- | --- |
| DB transaction chưa commit; delivery requeue | Có | Redelivery bình thường; retry/business failure |
| DB đã commit; ACK bị mất/chưa gửi; delivery requeue | Có | Duplicate processing nếu không có idempotency |
| Message đã ACK theo `multiple=true` trong khi DB chưa commit | Có | **Nguy cơ mất xử lý nghiệp vụ** vì broker không redeliver tag đã được ACK |
| Publisher confirm UNKNOWN từ connection issue | Có thể xuất hiện cùng incident | Duplicate publish khi retry, cần outbox |
| Queue/DLX bị xóa do 406 | Không phải hệ quả trực tiếp | Nếu topology mất phải tìm sự cố khác |
| Channel closed và consumer auto-restarted | Có tùy library/container | Redelivery/lag spike; không chứng minh recovery hoàn chỉnh |

### 11.2. Idempotency ở database

Một mẫu SQL chung:

```sql
-- Tạo bảng inbox trong app DB, không nằm trong RabbitMQ.
CREATE TABLE consumer_inbox (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Trong cùng DB transaction với business side effect:
-- INSERT event_id (unique) -> nếu đã tồn tại, skip side effect.
-- APPLY business change.
-- COMMIT.
-- Sau COMMIT mới gửi RabbitMQ ACK.
```

Tùy database, có thể dùng `INSERT ... ON CONFLICT DO NOTHING` (PostgreSQL), `MERGE` hay cơ chế unique constraint khác. Cần bảo đảm **inbox insert và business mutation** có cùng transaction boundary; chỉ ghi inbox rồi thất bại trước business commit sẽ làm mất việc nếu transaction không rollback.

### 11.3. DLX/DLQ và NACK không có nghĩa “lỗi sẽ tự được lưu mãi”

Nếu `basicNack(tag,false,false)`:

- Có DLX/binding phù hợp: message có thể dead-letter sang destination.
- Không có DLX hoặc dead-letter routing không thành công: message có thể bị discard hoặc mất theo queue type/safety config.
- Quorum queues hỗ trợ dead-lettering strategies và delivery limits riêng; phải theo đúng release.
- Không `basicNack(tag,true,true)` từ nhiều worker threads: đó vừa là batch nack, vừa có thể làm các deliveries khác bị requeue sai.
- Không dùng `basicNack(requeue=true)` vô hạn cho poison message vì dễ tạo hot loop.

Việc requeue khi channel đóng do unknown tag là behavior khác với app chủ động NACK `requeue=false`; đừng gộp hai nhánh trong monitoring.

## 12. Sơ đồ nhận diện lỗi qua hai trục

```mermaid
flowchart TD
    ERR["PRECONDITION_FAILED - unknown delivery tag N"] --> MODE{"Consumer ack mode?"}
    MODE -- "Java autoAck=true / Spring NONE" --> A["Code đã manual ACK vào delivery vốn auto-acked"]
    MODE -- "Spring AUTO" --> B["Kiểm tra listener manual basicAck/Nack + container ACK"]
    MODE -- "Manual" --> CH{"ACK trên same channel + same epoch?"}
    CH -- Không --> W["Cross-channel/stale delivery tag"]
    CH -- Có --> COUNT{"Một tag được settle bao nhiêu lần?"}
    COUNT -- ">=2" --> DOUBLE["Double ACK/NACK/Reject, finally/interceptors"]
    COUNT -- "1 lần" --> MULTI{"Có basicAck(multiple=true) từ pool không?"}
    MULTI -- Có --> BATCH["Batch ACK đã settle lower outstanding tags"]
    MULTI -- Không --> REC["So broker/client logs, recovery, tag collision"]
    A --> FIX["Sửa ownership, test consumer restart và redelivery"]
    B --> FIX
    W --> FIX
    DOUBLE --> FIX
    BATCH --> FIX
    REC --> FIX
```

**Dùng sơ đồ như tuyến điều tra**, không phải công cụ suy đoán chính xác 100%: nếu ACK sai channel mà số tag tình cờ trùng outstanding delivery, không phát 406 mà có thể settle nhầm. Cần kiểm thử negative behavior và observability chủ động mới tìm được loại lỗi này.

## 13. Integration test JUnit 5: tái hiện `unknown delivery tag` có kiểm soát

### 13.1. Môi trường kiểm thử

Chỉ chạy trên broker test riêng, không dùng production queues:

- RabbitMQ 4.3+/4.4 hoặc release đang vận hành;
- JUnit Jupiter và RabbitMQ Java Client bản hỗ trợ;
- RabbitMQ test instance/cluster có thể cung cấp qua Testcontainers hoặc broker local;
- Queue tên ngẫu nhiên/exclusive để không ảnh hưởng các worker khác;
- Không chạy test thay đổi settings của production;
- Mỗi test tạo connection/channels riêng và close ở cuối.

Đối với Testcontainers, có thể dùng `RabbitMQContainer` với image RabbitMQ đã **pin version** (không `latest`), lấy mapped AMQP host/port rồi set vào `ConnectionFactory`. Test class dưới đây dùng broker local `localhost:5672` để không phụ thuộc một major version Testcontainers trong ví dụ; trong CI, thay việc tạo factory bằng factory trỏ đến container tương ứng.

### 13.2. Test ACK trên channel không hề nhận delivery

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.ShutdownSignalException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class AckProtocolIT {

    static ConnectionFactory testFactory() {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("localhost"); // Chỉ cho lab; CI dùng Testcontainers host/port
        f.setPort(5672);
        return f;
    }

    @Test
    void ackOnWrongChannelClosesOnlyThatChannel() throws Exception {
        try (Connection conn = testFactory().newConnection("ack-wrong-channel-it")) {
            Channel receiver = conn.createChannel();
            Channel other = conn.createChannel();

            String q = receiver.queueDeclare(
                "", false, true, true, null).getQueue();

            receiver.basicPublish(
                "", q, null, "E-001".getBytes(StandardCharsets.UTF_8));

            GetResponse delivery = receiver.basicGet(q, false);
            assertNotNull(delivery);
            long tagFromReceiver = delivery.getEnvelope().getDeliveryTag();

            CountDownLatch shutdown = new CountDownLatch(1);
            AtomicReference<ShutdownSignalException> cause =
                new AtomicReference<>();

            other.addShutdownListener(signal -> {
                cause.set(signal);
                shutdown.countDown();
            });

            // WRONG ON PURPOSE: other không nhận delivery nào.
            other.basicAck(tagFromReceiver, false);

            assertTrue(shutdown.await(10, TimeUnit.SECONDS));
            assertNotNull(cause.get());
            AMQP.Channel.Close reason =
                (AMQP.Channel.Close) cause.get().getReason();

            assertEquals(406, reason.getReplyCode());
            assertTrue(reason.getReplyText().contains("unknown delivery tag"));

            // receiver không bị lỗi từ ACK sai trên other.
            assertTrue(receiver.isOpen());
            receiver.basicAck(tagFromReceiver, false);
        }
    }
}
```

Khi chạy lab này:

- `other` không có outstanding deliveries; số tag gửi sang nó là unknown.
- Broker đóng **other channel** với `406`, không phải toàn connection.
- `receiver` vẫn có delivery riêng nên vẫn ACK được.
- Callback shutdown được chờ bằng `CountDownLatch`; không giả định `basicAck` ném ngay lập tức.
- Vì queue exclusive nằm trên connection test, nó tự biến mất khi connection đóng; không purge dữ liệu production.

Nếu backend logs hoặc Java Client release thể hiện error reason bằng subtype khác, hãy assert cả `replyCode=406` và reply text theo actual version. **Đừng đổi kết luận quan trọng:** delivery tags không transferable giữa channels.

### 13.3. Test double ACK trên cùng channel

```java
@Test
void doubleAckClosesConsumerChannel() throws Exception {
    try (Connection conn = testFactory().newConnection("double-ack-it")) {
        Channel ch = conn.createChannel();
        String q = ch.queueDeclare("", false, true, true, null).getQueue();
        ch.basicPublish("", q, null, new byte[] {1});

        GetResponse delivery = ch.basicGet(q, false);
        assertNotNull(delivery);
        long tag = delivery.getEnvelope().getDeliveryTag();

        CountDownLatch shutdown = new CountDownLatch(1);
        AtomicReference<ShutdownSignalException> cause =
            new AtomicReference<>();

        ch.addShutdownListener(s -> {
            cause.set(s);
            shutdown.countDown();
        });

        ch.basicAck(tag, false); // Lần đầu hợp lệ.
        ch.basicAck(tag, false); // WRONG ON PURPOSE.

        assertTrue(shutdown.await(10, TimeUnit.SECONDS));
        assertNotNull(cause.get());
        AMQP.Channel.Close reason =
            (AMQP.Channel.Close) cause.get().getReason();

        assertEquals(406, reason.getReplyCode());
        assertTrue(reason.getReplyText().contains("unknown delivery tag"));
    }
}
```

Phương thức này là **phần tiếp nối cùng class `AckProtocolIT`** ở trên; imports dùng lại. Lý do dùng test async shutdown là broker xử lý `basicAck` không yêu cầu response trên cùng RPC.

### 13.4. Test ACK sau auto-ack delivery

Kịch bản tương tự có thể được kiểm chứng bằng `basicGet(queue,true)`:

```java
// WRONG ON PURPOSE, chỉ trong integration test:
GetResponse delivery = ch.basicGet(q, true); // broker auto-ack ngay
long tag = delivery.getEnvelope().getDeliveryTag();
ch.basicAck(tag, false); // không còn unsettled delivery
// Assert channel.close 406 bằng ShutdownListener/CountDownLatch.
```

**Không dùng test này trên shared production queue** vì autoAck=true có thể loại message khỏi queue dù business chưa xử lý.

### 13.5. Test cross-channel collision – rủi ro còn nặng hơn 406

Test sai channel có delivery tag **trùng giá trị**:

```text
Channel A (consumer A) được giao A-1 với tag=1.
Channel B (consumer B) được giao B-1 với tag=1.

Business A-1 hoàn tất, nhưng code gửi:
    Channel B.basicAck(1,false)

RabbitMQ nhìn thấy tag=1 hợp lệ trên B:
    B-1 có thể bị ACK trước khi được xử lý.
    A-1 vẫn chưa ACK trên A.
    Có thể không có unknown delivery tag 406.

Nếu A đóng:
    A-1 redeliver, B-1 không redeliver.
```

**Trường hợp này bắt buộc kiểm tra business event IDs**, không thể chỉ assert channel-level exception. Trên test cluster, tạo một delivery trên mỗi channel với cùng tag, ACK sai B, kiểm tra B-1 không còn Ready/Unacked và A-1 còn outstanding, rồi xác minh exactly-once business side effects không bị lệch. Không thực hiện trên dữ liệu thật.

## 14. Kiểm thử đa luồng: ACK theo lô và completion đảo thứ tự

### 14.1. Dùng latches thay `sleep`

Một test xác định nên điều khiển completion order bằng `CountDownLatch` hoặc `CompletableFuture`:

```text
1. Broker giao tag 1,2,3 trên cùng Channel C.
2. Worker của tag1 block ở latch WAIT.
3. Worker của tag2 hoàn tất, tag3 hoàn tất.
4. Unsafe code gọi basicAck(3,multiple=true).
5. Thả latch cho worker tag1.
6. Unsafe code gọi basicAck(1,multiple=false).
7. Chờ channel.shutdown 406, không chỉ chờ IOException đồng bộ.
8. Kiểm tra dữ liệu của tag1 có thể đã bị ACK sớm ở bước 4.
9. Sửa code: mỗi completion gọi basicAck(tag,multiple=false).
10. Chạy lại: không có 406 và không ACK trước DB commit.
```

Thử nghiệm phải biết **tất cả deliveries thuộc một channel**. Nếu test vô tình mỗi worker nhận channel riêng thì `multiple=true` không bao phủ các tags trên channel khác, dẫn tới kết luận sai.

### 14.2. Unit test một ACK policy

Có thể tạo một state machine cho logic settlement:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class SettlementTracker {
    private final ConcurrentMap<String, Boolean> settled =
        new ConcurrentHashMap<>();

    // ownerSession có thể là opaque channel epoch,
    // tuyệt đối không chỉ dùng tag làm key global.
    boolean firstDecision(String ownerSession, long deliveryTag) {
        String key = ownerSession + ":" + deliveryTag;
        return settled.putIfAbsent(key, Boolean.TRUE) == null;
    }
}
```

Test:

- Hai callback cho cùng `ownerSession,tag`: chỉ một trả true.
- Hai channels có cùng số tag: hai keys khác nhau, không collision.
- Recovery tạo `ownerSession` mới: old completion không settle tag mới.
- Metrics/count theo business event ID khác tracking theo channel-delivery ID.

**Cảnh báo:** Test tracker chỉ xác minh một logic application-side. Nó **không chứng minh** broker đã nhận ACK hay network không mất. `firstDecision(...)` nên được dùng cùng lifecycle/epoch validation và không được khiến ứng dụng “đánh dấu thành công” chỉ vì dự định gọi ACK; outcomes sau network failure có thể UNKNOWN.

### 14.3. Test worker pool backpressure

Nếu consumer giao 1.000 deliveries nhanh hơn pool xử lý:

- Prefetch mỗi consumer quyết định in-flight limit phù hợp;
- Worker pool queue phải bounded; không giữ vô hạn bodies/channels/tags;
- Khi pool reject, cần xử lý nack/retry policy trên **đúng channel**, không để delivery im lặng không ACK;
- Dừng listener container/drain có kiểm soát khi downstream DB không chịu nổi;
- Trong Spring, tăng `concurrentConsumers` không có nghĩa tăng một channel share toàn pool.

### 14.4. Test recovery epoch

Một race quan trọng:

```text
T0 Callback nhận E-23/tag=17 trên Channel session S1.
T1 Worker chạy DB transaction chậm.
T2 TCP connection mất; client bắt đầu automatic recovery.
T3 Broker requeues E-23.
T4 Worker S1 hoàn tất DB, chuẩn bị ACK tag=17.
T5 Connection recovered thành session S2, broker đã reset delivery tags.
T6 Callback S2 nhận E-23/tag mới.
```

Kỳ vọng:

1. Không cố ACK tag của S1 trên S2.
2. Java Client automatic recovery có thể suppress stale ACKs theo docs; test đúng client version.
3. Consumer S2 nhận redelivery và kiểm tra DB/inbox idempotently.
4. Không có double charge/duplicate DB commits.
5. Không có async completion từ S1 gây lỗi 406 trong S2.
6. Nếu client protocol channel error khiến channel đóng mà không recover, ứng dụng/container tạo consumer mới đúng lifecycle thay vì reuse channel cũ.

### 14.5. Phân biệt kiểm thử channel với kiểm thử publisher confirms

Đặt hai test riêng:

- Consumer: `basicAck(deliveryTag,false)` phải chạy trên delivery channel.
- Producer: `ConfirmListener` nhận publisher sequence numbers; dùng correlation data/`getNextPublishSeqNo()` đúng publisher channel và không gán làm consumer tag.

Không dùng cùng một hash map `Map<Long,Boolean>` cho cả publisher confirm tags và consumer delivery tags. Cả hai chỉ là sequence numbers **tồn tại trong context khác nhau**.

## 15. Ma trận kiểm thử regression: 47 tình huống

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| ACK-01 | Manual ACK tag trên chính channel | Delivery settle, channel còn mở |
| ACK-02 | Double ACK cùng tag | Channel 406 unknown tag |
| ACK-03 | NACK rồi ACK cùng tag | Channel 406 hoặc settlement conflict |
| ACK-04 | Reject rồi ACK cùng tag | Channel 406 |
| ACK-05 | ACK trên channel B không có tag tương ứng | B đóng 406, A còn delivery |
| ACK-06 | ACK nhầm B khi B có trùng numeric tag | Có thể ACK nhầm message B, không nhất thiết 406 |
| ACK-07 | AutoAck=true rồi manual ACK | Không có outstanding tag → 406 |
| ACK-08 | `basicAck(tag,true)` rồi ACK lower tag | 406; có nguy cơ business ACK sớm |
| ACK-09 | Concurrent workers complete out-of-order | `multiple=false`, ACK từng delivery an toàn |
| ACK-10 | Concurrent workers dùng `multiple=true` | Regression test phát hiện auto-settle lower tags |
| ACK-11 | Two consumers trên một channel | Tags cùng channel, callbacks sequential; xử lý pool vẫn out-of-order |
| ACK-12 | Two channels trên cùng connection | Tags scoped riêng; không share settlement |
| ACK-13 | Consumer callback trên khác thread tạo Channel | Không suy thread identity bằng creation thread |
| ACK-14 | `finally` ACK sau catch NACK | Test fail, fix single settlement |
| ACK-15 | IOException khi basicAck | Không tự fallback NACK, đánh dấu outcome UNKNOWN |
| ACK-16 | Error handler và listener cùng NACK | Chặn second terminal action |
| ACK-17 | Channel closed nhưng worker còn chạy | Không ACK vào old channel hoặc channel mới bằng tag cũ |
| ACK-18 | Automatic connection recovery | Java client adjusted/stale ACK semantics, idempotent redelivery |
| ACK-19 | Channel-level 406 | Connection có thể còn mở, channel không auto recover |
| ACK-20 | Broker reconnect và tag reuse | Epoch/session identity phân biệt old/new |
| ACK-21 | Unknown tag error log xuất hiện async | ShutdownListener nhận 406 theo deadline |
| ACK-22 | Java Client channel shared concurrent publishers | Detect frames interleaving/connection error; tách channel |
| ACK-23 | Channel pool lease publisher exclusive | Không nhiều threads publish cùng channel |
| ACK-24 | Một channel mới mỗi publish | Functional nhưng throughput overhead; tránh anti-pattern |
| ACK-25 | Consumer broker restart sau DB commit | Redelivery, inbox dedupe pass |
| SPR-01 | Spring `AUTO` không manual ACK | Container ACK khi listener success |
| SPR-02 | Spring `AUTO` + listener manual ACK | Double-settle, test fail |
| SPR-03 | Spring `MANUAL` + single basicAck | Success, đúng channel |
| SPR-04 | Spring `MANUAL` quên ACK | Unacked tăng, timeout/close tùy release |
| SPR-05 | Spring `NONE` + basicAck | Invalid ACK state |
| SPR-06 | Listener throw exception trong `AUTO` | Container reject/requeue theo policy |
| SPR-07 | Listener catch exception rồi return trong AUTO | Có thể bị ACK dù business failed |
| SPR-08 | Async `CompletableFuture` completion | Framework settle once, no manual ACK duplicate |
| SPR-09 | Async future lỗi trước khi tạo | Failed future/error handler semantics test |
| SPR-10 | `@Async void` listener trả về sớm | Có nguy cơ ACK trước DB commit |
| SPR-11 | Listener channels bị lưu static singleton | Regression detect cross-channel references |
| SPR-12 | `concurrency=8` | 8 consumers/channels, không share tag toàn cục |
| OPS-01 | 406 unknown tag vs inequivalent queue args | Log reason phân biệt |
| OPS-02 | Ack timeout vs unknown tag RabbitMQ 4.3 | Quorum queue cancel semantics phân biệt |
| OPS-03 | DLQ có poison message | NACK requeue=false routed nếu DLX tồn tại |
| OPS-04 | Requeue loop không backoff | Alert redelivery spike, xử lý retry policy |
| OPS-05 | Channel closures sau deploy tăng | Kiểm tra ACK path trước khi restart brokers |
| OPS-06 | DB transaction commit + ACK lost | Idempotent side effects |
| OPS-07 | Publisher confirm UNKNOWN cùng incident | Outbox retry, không kết luận lost |
| OPS-08 | Broker Ready=0, Unacked rất cao | Kiểm tra consumer processing/ACKs |
| OPS-09 | Broker logs thiếu correlation | Add connection name/channel/consumer tag + privacy-safe event ID |
| OPS-10 | Negative test uses production queue | Test phải chặn; dùng broker lab isolated |

**Cách kiểm thử:** mỗi test có input events/correlation IDs, expected broker action, expected app DB state và bounded timeout. Không chỉ assert không có exception: còn phải đo **đúng thông điệp nào đã được ACK/không bị ACK sai**.

## 16. Bảy bài lab từ cơ bản tới nâng cao

### 16.1. Lab A — Đọc protocol logs và xác định nguyên nhân 406

**Mục tiêu:** phân biệt unknown tag, queue declaration mismatch và ack timeout.

1. Thu ba log samples từ RabbitMQ test (hoặc mẫu trong bài).
2. Đánh dấu reply code, reply text, connection/channel, consumer tag.
3. Viết root-cause hypothesis cho từng sample.
4. Với unknown tag, đối chiếu app logs theo delivery tag/channel identity.
5. Với inequivalent arg, xem topology arguments/queue type.
6. Với ack timeout, xem RabbitMQ version/queue type và consumer processing duration.
7. Không quy tất cả `406` thành “RabbitMQ cluster không ổn định”.

**Đạt:** chọn đúng runbook theo **reply text đầy đủ**.

### 16.2. Lab B — ACK đúng channel vs sai channel

1. Tạo broker test queue exclusive.
2. Gửi event E-01, nhận từ Channel A bằng manual ACK.
3. Thử ACK tag trên Channel B không có delivery nào.
4. Dùng shutdown listener xác nhận Channel B nhận 406.
5. Xác nhận Channel A vẫn mở và E-01 vẫn unacked.
6. ACK E-01 trên A; assert queue không còn unacked.
7. Lặp với cùng numeric tag xuất hiện trên A/B để quan sát khả năng ACK nhầm.

**Đạt:** giải thích được vì sao delivery tag cần cả channel identity.

### 16.3. Lab C — Double ACK và `finally`

1. Publish E-02, manual consume trên Channel A.
2. Gọi `basicAck(tag,false)` hai lần trong lab.
3. Chờ channel close 406.
4. Tạo test biến thể handler có `finally` ACK.
5. Sửa handler bằng single decision branch/early return.
6. Chạy lại, assert channel sống và chỉ một terminal action mỗi delivery.
7. Đảm bảo client recovery không che lỗi application protocol.

**Đạt:** không còn double settlement.

### 16.4. Lab D — Out-of-order workers và `multiple=true`

1. Trên một channel nhận tags 1..4, dùng latches khiến tag4 hoàn thành trước tag1.
2. Viết unsafe handler ACK tag4 với `multiple=true`.
3. Chứng minh 1..3 có thể bị settle khi chưa DB commit.
4. Thả tag1, ACK lại tag1 và thấy channel 406.
5. Sửa sang `multiple=false` và channel/epoch guard.
6. Test mỗi event có đúng một business commit, không ACK sớm.
7. Theo dõi memory/backpressure của worker pool khi prefetch tăng.

**Đạt:** hiểu **tính đúng đắn** quan trọng hơn tối ưu số ACK frames.

### 16.5. Lab E — Spring `AUTO/MANUAL/NONE`

1. Viết listener `AUTO` không gọi Channel; test xử lý success và throw.
2. Viết listener `MANUAL` với `ackMode="MANUAL"`, ACK sau DB commit.
3. Cố tạo listener `AUTO` vẫn basicAck; test bắt channel exception.
4. Thử `NONE` và manual ack (lab only), thấy invalid state.
5. Chạy listener async trả `CompletableFuture` với bounded executor, cho framework quản lý completion.
6. Test future failure + DLQ policy, không trộn raw manual ACK.
7. Xác minh listener container concurrency dùng nhiều channels riêng.

**Đạt:** có đúng một ACK owner trong từng mode.

### 16.6. Lab F — Reconnect giữa DB commit và ACK

1. Producer gửi 100 unique event IDs, nhận publisher confirms.
2. Consumer DB transaction commit rồi bị chặn trước ACK bằng test latch.
3. Ngắt connection của **client test**, không ngắt RabbitMQ cluster production.
4. Đợi client/framework reconnect/recreate channel.
5. Thả old task completion, test không ACK stale tags sai channel.
6. Broker redeliver event; inbox unique constraint chặn duplicate.
7. Reconcile event IDs/business commits, Ready/Unacked/DLQ.
8. Ghi rõ Java Client automatic recovery behavior vs Spring container behavior.

**Đạt:** không có double business side effects dù ACK outcome không chắc chắn.

### 16.7. Lab G — Publisher/consumer channels và benchmark concurrency

1. Đặt 4 publishers, mỗi publisher dùng **exclusive leased channel**.
2. So với unsafe shared publisher Channel (chỉ lab), quan sát lỗi frame interleaving/connection stability.
3. Phân biệt publisher confirm sequence map với consumer delivery tag map.
4. Đặt 4 consumers, mỗi consumer own channel, manual ACK single delivery.
5. Đo throughput, channel closures, redeliveries và DB commit rates.
6. Tăng prefetch có kiểm soát, đảm bảo không làm Unacked tăng vô hạn.
7. Ghi CPU/RAM/threads/channels để chọn cấu hình hợp lý, không tạo một Channel cho từng message.

**Đạt:** channel ownership rõ ràng, không đánh đổi dữ liệu lấy throughput.

## 17. Bốn case study điều tra thực tế

### 17.1. Case A — Lỗi xuất hiện ngay sau khi bật parallel processing

**Triệu chứng**

```text
Thứ Hai:
  consumer concurrency=4, mỗi callback xử lý DB đồng bộ.
  channel errors: gần 0
  business throughput: 1.200 unique events/s

Thứ Ba:
  đổi code sang CompletableFuture.runAsync(...), dùng basicAck(tag,true).
  channel errors: tăng 15/min
  message redeliveries: tăng mạnh
  DB duplicate-key exceptions: tăng
```

**Điều tra:**

- Dùng trace ghi tag và completion order: tags `91,92,93,94` nhận theo thứ tự.
- Tag 94 hoàn tất đầu tiên, gửi `basicAck(94,true)`.
- Broker ACK luôn tags 91–93 đang chờ xử lý.
- Worker tag 91 sau đó gọi `basicAck(91,false)` → `unknown delivery tag 91`.
- Channel đóng; những deliveries khác chưa settle được requeue.

**Khắc phục:** đổi `multiple=false` cho mỗi completion, dùng channel/epoch guard và bounded worker pool; sau đó cân nhắc giảm `prefetch` nếu DB quá tải. Regression test có latch ép completion `94→91`.

**Điều không nên làm:** tăng RabbitMQ node count hoặc restart queue leader khi nguồn lỗi nằm ở application ACK semantics.

### 17.2. Case B — Spring listener chuyển `AUTO` nhưng vẫn còn `basicAck`

**Triệu chứng:** Sau refactor một factory từ `MANUAL` sang `AUTO`, broker log có `unknown delivery tag 12`; code listener vẫn nhận `Channel channel` và manual ACK cuối method.

**Điều tra:**

1. `@RabbitListener` dùng factory nào? Có property override `ackMode` không?
2. Factory cuối cùng có `AcknowledgeMode.AUTO`?
3. Listener code có `channel.basicAck`?
4. Advice/error handler/retry interceptor có terminal action riêng?
5. Code có bắt exception rồi return khiến container ACK business failure không?

**Khắc phục:**

- Nếu giữ `AUTO`: bỏ manual ACK/NACK, chỉ throw/return theo error handling.
- Nếu cần DB commit rồi tự điều khiển settlement: chuyển factory/annotation sang `MANUAL` và single ACK.
- Với `CompletableFuture`: framework completion quản lý ACK/NACK; không để handler khác ACK.
- Test cả success, permanent failure, transient failure, cancellation và reconnect.

**Hậu quả dữ liệu:** Một số deliveries có thể redeliver sau channel close; DB cần idempotency để tránh duplicate commits.

### 17.3. Case C — Tag đúng số nhưng sai channel nên message mất xử lý

**Triệu chứng:** Không thấy `406` ở broker, nhưng thỉnh thoảng một business event không được xử lý dù queue depth đã giảm.

**Điều tra:**

- Worker A nhận E-A với tag `17` trên Channel A;
- Worker B nhận E-B với tag `17` trên Channel B;
- ACK dispatcher toàn cục lưu `tag=17` nhưng không giữ channel identity;
- Khi A hoàn tất, dispatcher gửi `basicAck(17,false)` trên B;
- E-B bị ACK dù DB chưa commit, còn E-A chưa ACK trên A.

**Khắc phục:**

1. Gắn key theo **channel session + delivery tag**, không chỉ tag;
2. ACK trên channel gốc, không borrow ngẫu nhiên từ pool;
3. Dùng eventId DB idempotency và source journal/outbox để phát hiện sự kiện E-B chưa commit;
4. Tách channels per consumer, hoặc per-channel serialized ACK coordinator;
5. Regression test hai channels cùng numeric tag.

**Bài học:** `unknown delivery tag` là một tín hiệu nhận biết lỗi, nhưng **không có 406** chưa đủ chứng minh ACK đúng.

### 17.4. Case D — Reconnect giữa DB commit và ACK

**Triệu chứng:** Consumer commit E-100 thành công ở DB, ngay sau đó network reset. Consumer được restart, E-100 redeliver. Team thấy tag mới và định “fix” bằng cách lưu tag cũ trong Redis để ACK bù.

**Điều tra và kết luận:**

- Tag là channel-local, không phải durable business ID;
- Khi channel mất, unacked delivery được broker requeue;
- Tag cũ không thể được dùng để ACK delivery mới;
- Java Client automatic recovery có cơ chế remap/suppress stale tags, nhưng không thay transaction/replay semantics;
- Redis lưu delivery tag chỉ kéo dài lifetime của dữ liệu không còn hợp lệ.

**Khắc phục:** consumer inbox theo eventId, DB commit idempotently, ACK **delivery tag mới** khi redelivery; không ACK bù tag cũ trên new channel.

### 17.5. Case E — Cùng mã 406 nhưng hoàn toàn khác nguyên nhân

**Triệu chứng:** Deploy đổi queue `orders.work` từ classic sang quorum trong Java `queueDeclare` mà không migration. Log:

```text
PRECONDITION_FAILED - inequivalent arg 'x-queue-type' for queue 'orders.work'
```

Đây **không phải unknown tag**. Queue type là thuộc tính bất biến; broker đóng channel vì redeclare mismatch. Vì vậy:

- Tìm full reply text;
- So actual queue type/arguments với IaC/Spring `RabbitAdmin`;
- Không thay `AcknowledgeMode` hoặc tăng ACK retry;
- Thiết kế migration queue type riêng, bảo vệ pending messages.

**Bài học:** `PRECONDITION_FAILED=406` là nhóm protocol errors, còn root cause nằm trong phần reply text cụ thể.

## 18. Sửa mã trong production theo cấp độ rủi ro

### 18.1. Thay đổi an toàn nhất với client code đơn giản

Nếu hiện tại code consumer vừa tự xử lý business vừa manual ACK:

1. Đảm bảo `autoAck=false` (Java Client) hoặc Spring `MANUAL`.
2. Giữ đúng channel do subscription/container cung cấp.
3. Dùng `basicAck(tag,false)` sau DB commit.
4. Error branch có một `basicReject`/`basicNack` theo policy; return ngay.
5. Không ACK/NACK lại trong `finally`.
6. Đăng ký shutdown/error callbacks để log root reason.
7. Không giữ delivery tags qua connection epochs.
8. Duy trì idempotent DB/inbox và publisher outbox.

### 18.2. Nếu không cần manual ACK trong Spring

Sử dụng `AcknowledgeMode.AUTO` với listener đồng bộ hoặc async return types được hỗ trợ; để container/framework settle theo contract:

- Không gọi raw `channel.basicAck`/`basicNack` từ listener.
- Cấu hình retry/backoff, recoverer, `defaultRequeueRejected` và DLX rõ ràng.
- Đảm bảo lỗi business không bị nuốt.
- Không dùng `@Async void` hoặc fire-and-forget mà listener return trước khi DB commit.
- Test listener error handling/transaction semantics đúng bản Spring AMQP.

### 18.3. Nếu cần async processing thực sự

Một bản thiết kế có thể lựa chọn:

```mermaid
flowchart TB
    C["Consumer callback - nhận delivery"] --> W["Bounded worker executor - xử lý DB"]
    C --> META["Immutable delivery context: channel session, tag, eventId"]
    W --> RESULT["Completion outcome"]
    META --> COORD["ACK coordinator theo channel/session"]
    RESULT --> COORD
    COORD -->|"COMMITTED"| ACK["basicAck(tag,false)"]
    COORD -->|"PERMANENT_FAIL"| NACK["basicNack(tag,false,false)"]
    COORD -->|"STALE_EPOCH"| DISCARD["Không ACK old tag; chờ redelivery"]
```

Điều kiện để coi thiết kế đủ an toàn:

- Mỗi channel có owner và session identity rõ;
- Worker result không tự mượn channel khác;
- ACK coordinator không gửi `multiple=true` theo completion timestamp;
- Channel shutdown/recovery thay đổi generation và vô hiệu old completions;
- DB commits/inbox là source of truth cho business idempotency;
- Publisher confirm/return tracking tách khỏi consumer ACK;
- Queue/worker backpressure không tạo hàng triệu pending futures;
- Test concurrency và fault injection đã pass trên RabbitMQ test instance.

### 18.4. Vì sao “tăng lock” chưa phải giải pháp tổng quát?

```java
// Giả sử mọi worker đều:
synchronized (channel) {
    channel.basicAck(tag, true);
}
```

Lock tránh hai Java threads cùng ghi vào channel tại một thời điểm, nhưng nếu tag 44 hoàn thành trước tag 41, `basicAck(44,true)` vẫn xác nhận tag 41 chưa xử lý. Do đó **synchronization ≠ correct acknowledgement semantics**.

Lock có thể giúp serialize `basicPublish` trong một channel shared, nhưng channel per thread/leased pool có isolation tốt hơn. Nếu dùng cả publisher confirms và consumer callbacks, hai state machines vẫn phải độc lập.

### 18.5. Một bản rollback có trách nhiệm

- Nếu vấn đề phát sinh do deploy async ACK, rollback về consumer synchronous/manual single ACK hoặc Spring AUTO chuẩn;
- Không xóa queue/flush backlog để giảm lỗi log;
- Giữ publisher confirms, outbox và consumer dedupe;
- Giảm consumer concurrency hoặc prefetch tạm thời để giữ DB/queue ổn định;
- Theo dõi Unacked và redeliveries sau rollback;
- Kiểm tra số event IDs đã commit và pending, không chỉ số channel errors về 0;
- Chỉ kết thúc incident khi end-to-end business SLO phục hồi.

## 19. Quan sát và alert để phát hiện trước khi mất nghiệp vụ

### 19.1. Ba loại thước đo khác nhau

| Metrics | Đo gì | Diễn giải đúng |
| --- | --- | --- |
| Queue `messages_ready` | Deliveries chưa giao | Ready=0 chưa có nghĩa mọi việc đã xong |
| Queue `messages_unacknowledged` | Deliveries đang ở consumers chưa ACK | Cao có thể do DB chậm, prefetch, missing ACK |
| Broker redelivery rate | Message bị giao lại | Tăng sau channel closes/retries/failover |
| Channel open/close rate | Lifecycle churn | Tăng sau 406 có thể là bug client |
| Consumer registrations | Số consumers đang subscribe | Giảm liên tục có thể do channel errors |
| Listener invocation count | Số attempts | Không bằng unique business events |
| Business commit success rate | Unique events applied/s | Đo throughput hữu ích |
| Idempotency skipped count | Duplicate/redelivery được bỏ qua | Tăng khi ACK mất hoặc retry |
| Publisher confirms/returns/UNKNOWN | Publish outcomes | Không đồng nhất consumer delivery |
| DLQ depth/age | Những events lỗi cần triage | Có thể chứa poison events |
| Ack latency / p95 | Thời gian từ delivery tới ACK | Hữu ích với DB bottleneck/timeout |
| Channel protocol error count | 406/other broker errors | Cần phân nhóm reply-text để tìm root |

### 19.2. Prometheus và Spring Micrometer

RabbitMQ broker exporter và Spring Actuator/Micrometer đo các phần khác nhau:

- RabbitMQ Prometheus endpoint (thường `15692/metrics` và `/metrics/detailed`) giúp theo dõi queue Ready/Unacked, consumers, redelivery, broker/node alarms.
- Spring listener observations/timers đo invocation duration và processing attempts, không tự chứng minh business DB commit.
- Custom business counters phân biệt `committed`, `duplicate_skipped`, `rejected`, `retry_scheduled`.
- Metrics labels cần low-cardinality: `listenerId`, queue grouping, outcome type; **không** dùng raw delivery tag/eventId làm label.
- Logs/traces có thể chứa channel identity và eventId privacy-safe để điều tra trường hợp cá biệt.

### 19.3. Quy tắc alert phối hợp

Ví dụ khái niệm:

```text
ALERT unknown-delivery-tag-rate:
  Tăng số channel protocol errors reply text unknown delivery tag.
  Action: tìm application version, listener mode và ACK path.

ALERT redelivery-and-db-duplicates:
  Redelivery rate cao cùng duplicate inbox skips tăng.
  Action: review channel closures, ACK timeout, network recovery.

ALERT unacked-stalled:
  Queue Unacked cao, business commit rate rất thấp, DB p95 cao.
  Action: DB/consumer processing, prefetch, ack ownership.

ALERT producer-confirm-unknown:
  Publisher connections/channels restart và outbox age tăng.
  Action: reconnection/backpressure, không coi chắc messages bị mất.
```

Không khởi động lại broker tự động chỉ vì unknown tag error. Một 406 do code thường không được chữa bằng broker restart; có thể làm queue/consumer redeliveries tăng.

## 20. Checklist điều tra và sửa lỗi production

### 20.1. Chẩn đoán

- [ ] Đã đọc **reply code + reply text đầy đủ**, không suy từ 406 chung.
- [ ] Biết RabbitMQ version, Java Client/Spring AMQP versions và queue type.
- [ ] Đã xác định connection name, channel, consumer tag, delivery tag, listener ID.
- [ ] Đã phân biệt client channel closure với TCP connection closure.
- [ ] Đã xác nhận `basicConsume(autoAck)` hoặc Spring `AcknowledgeMode` thực tế.
- [ ] Đã tìm double ACK/NACK/Reject paths trong `try/catch/finally` và interceptors.
- [ ] Đã xem code có `basicAck(multiple=true)` từ concurrent worker không.
- [ ] Đã xem cross-channel ACK, global channel singleton/ACK pool không.
- [ ] Đã xét recovery epoch/channel recreate và stale completions.
- [ ] Đã tách publisher confirm sequences khỏi consumer delivery tags.
- [ ] Đã xem broker logs về consumer timeout/queue declaration mismatch.
- [ ] Đã đối chiếu Ready/Unacked, redelivery, DLQ, consumer registrations.
- [ ] Đã đối chiếu unique business commits/outbox/inbox với delivery attempts.

### 20.2. Sửa mã

- [ ] Mỗi delivery ACK/NACK/Reject **một lần** trên **đúng channel**.
- [ ] Java consumer manual ACK chỉ khi `autoAck=false`.
- [ ] Spring AUTO không gửi raw manual ACK.
- [ ] Spring MANUAL chỉ có một owner, không double settle.
- [ ] Async Spring listener trả supported future/reactive type, không fire-and-forget.
- [ ] Worker pool ACK `multiple=false` hoặc có contiguous completion coordinator đúng.
- [ ] Không ACK old delivery tags sau channel shutdown/recovery.
- [ ] Publisher channels được owner/leased, tránh concurrent `basicPublish` shared Channel.
- [ ] Consumer channel không bị mượn từ random pool để ACK.
- [ ] Prefetch và executor queue có backpressure/bounds.
- [ ] Bounded retry/backoff và DLQ cho poison messages.
- [ ] Business DB commit trước ACK, inbox idempotency và outbox cho publishers.
- [ ] Channel shutdown/error handler log root reason và recover lifecycle đúng.

### 20.3. Xác nhận sau sửa

- [ ] Integration test wrong-channel ACK cho kết quả mong đợi 406.
- [ ] Integration test double ACK cho 406 được tái hiện.
- [ ] Test same numeric tag trên hai channels không ACK nhầm business event.
- [ ] Test completion out-of-order, `multiple=false` và business commit ordering.
- [ ] Test Spring AUTO/MANUAL/NONE trên đúng factory/annotation.
- [ ] Test TCP disconnect giữa commit/ACK và idempotent redelivery.
- [ ] Channel protocol errors không tăng lại dưới load tương đương.
- [ ] Ready/Unacked/redeliveries ổn định và DLQ có owner.
- [ ] Publisher confirms/returns và pending outbox bình thường.
- [ ] Business unique events processed/SLO đạt, không còn unexplained gaps.
- [ ] Có runbook và regression tests CI cho lần nâng cấp Spring/Java Client sau.

## 21. Câu hỏi tự kiểm tra có đáp án

1. **Delivery tag có phải messageId không?** — Không, nó là sequence number channel-local của một delivery.
2. **Delivery tag có thể trùng số giữa hai channels không?** — Có.
3. **ACK phải gửi trên channel nào?** — Chính channel đã nhận delivery.
4. **ACK sai channel luôn báo 406 không?** — Không chắc, có thể tag đó thuộc delivery khác trên channel sai và ACK nhầm.
5. **Double ACK gây gì?** — `PRECONDITION_FAILED - unknown delivery tag`, channel bị đóng.
6. **Một channel đóng do 406 có làm connection đóng không?** — Không bắt buộc; các channels khác có thể còn hoạt động.
7. **Unacked deliveries khi channel đóng được xử lý ra sao?** — Broker requeue để redelivery khi phù hợp.
8. **Sao message DB đã commit vẫn redeliver?** — ACK có thể chưa tới broker hoặc channel đóng.
9. **`basicAck(tag,false)` làm gì?** — ACK một delivery có tag trên channel hiện tại.
10. **`basicAck(tag,true)` làm gì?** — ACK tất cả outstanding deliveries tới và gồm tag trên cùng channel.
11. **Vì sao `multiple=true` nguy hiểm với workers?** — Completion out-of-order có thể ACK lower tags trước khi xử lý xong.
12. **Synchronized(channel) có giải quyết multiple=true sai không?** — Không, chỉ serialize calls, không sửa semantic batch.
13. **`basicNack(tag,false,false)` có nghĩa gì?** — NACK một delivery, không requeue; có thể DLX nếu cấu hình.
14. **NACK rồi ACK cùng tag hợp lệ không?** — Không.
15. **Java `basicConsume(autoAck=true)` có nên gửi basicAck không?** — Không.
16. **Spring `AcknowledgeMode.AUTO` có giống broker autoAck=true không?** — Không, Spring container quản lý manual ACK khi listener success.
17. **Spring `MANUAL` ai ACK?** — Listener hoặc framework async completion theo contract.
18. **Spring `NONE` có manual ACK không?** — Không, broker auto-ack.
19. **Spring listener AUTO tự ACK và code manual ACK gây gì?** — Double settlement.
20. **`@Async void` listener ở AUTO có rủi ro gì?** — Method return sớm khiến container ACK trước business completion.
21. **Spring async future completion có nên basicAck tay thêm không?** — Không nếu framework đang sở hữu settlement.
22. **Một Java Channel có nên là singleton toàn ứng dụng không?** — Không, tránh share concurrent giữa threads.
23. **Có thể share Connection giữa nhiều channels/threads không?** — Có, đây là mô hình thường dùng.
24. **Concurrent publishing trên shared Channel có nguy cơ gì?** — Interleaved frames, connection-level protocol errors và confirm mapping rối.
25. **Tạo một Channel cho mỗi message có tối ưu không?** — Không, channel nên reasonably long-lived/pooled.
26. **Java Client tự phục hồi connection có giữ delivery tags cũ y nguyên không?** — Broker reset tags; thư viện có remap/suppress stale tags.
27. **Stale ACK sau recovery chắc luôn gây 406 không?** — Không; Java Client có cơ chế chặn, vẫn phải idempotent.
28. **Channel đóng do protocol error có tự được Java Client connection recovery hồi sinh không?** — Không.
29. **Tại sao không dùng tag cũ sau reconnect?** — Tag scoped theo old channel session, delivery mới có tag riêng.
30. **`redelivered=true` có chứng minh DB đã commit trước đó không?** — Không, chỉ là hint broker delivery đã từng xảy ra.
31. **`messages_ready=0` có chứng minh không còn công việc không?** — Không, có thể nhiều Unacked.
32. **`messages_unconfirmed` trong list_channels là gì?** — Outbound publisher confirms chưa được broker confirm.
33. **Delivery acknowledgement timeout 4.3+ áp dụng queue type nào?** — Quorum queues theo tài liệu hiện hành.
34. **Timeout của quorum consumer AMQP 0-9-1 làm gì?** — Cancel consumer nếu hỗ trợ cancel notifications; nếu không có thể đóng channel.
35. **Một 406 inequivalent arg nghĩa là gì?** — Topology declaration mismatch, không phải unknown tag.
36. **Vì sao cần log channel session/epoch?** — Số channel/tag có thể tái sử dụng qua recovery.
37. **Có nên log deliveryTag làm Prometheus label không?** — Không, high-cardinality; lưu trong structured debug log kiểm soát truy cập.
38. **Sau khi sửa 406, xác minh gì ngoài số exception về 0?** — Event IDs/DB commits, ACKs, retries, DLQ, confirms và business SLO.
39. **Publisher confirm và consumer ACK có cùng sequence number không?** — Không, là hai luồng xác nhận độc lập.
40. **Cách tránh mất xử lý nghiệp vụ khi channel bị đóng?** — Single ACK đúng channel, DB commit trước ACK, idempotency, bounded retries và observability.

## 22. Kết luận

`unknown delivery tag` không phải lỗi ngẫu nhiên của RabbitMQ cluster. Nó là tín hiệu broker không nhận diện được một **delivery chưa settle trên channel đã gửi ACK/NACK**. Nguồn thường gặp là:

- ACK/NACK hai lần;
- ACK trên sai channel;
- Gọi manual ACK trong chế độ broker autoAck hoặc Spring container AUTO;
- Dùng `multiple=true` khi nhiều tasks hoàn tất không theo thứ tự;
- Giữ raw delivery tag/channel reference sai qua reconnect;
- Chia sẻ `Channel` bừa bãi giữa threads, đặc biệt concurrent publishing.

**Mô hình an toàn nhất:** channel có owner rõ ràng, mỗi delivery settle **một lần**, `basicAck(tag,false)` sau DB commit trên channel gốc; dùng Spring container ACK nếu chọn AUTO; tách publisher confirm state khỏi consumer ACK state; có idempotency khi message redeliver và bounded retry/DLQ.

Cuối cùng, **không thấy 406 không có nghĩa hệ thống đúng**: ACK sai channel với tag trùng có thể settle nhầm message khác. Hãy kiểm thử bằng event IDs và business DB outcomes, không chỉ dựa vào số lần channel bị đóng.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags per channel, unknown tag, double ACK, multiple ACK và requeue/redelivery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Channel thread safety, concurrent publishing, callback executor, single ACK và recovery/stale tags.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle, protocol exceptions, shutdown behavior.
- [RabbitMQ — AMQP 0-9-1 Compatibility and Conformance](https://www.rabbitmq.com/docs/specification): delivery-tag channel-local semantics.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): acknowledgement timeout, consumer cancellation và 4.3+ quorum queue changes.
- [RabbitMQ — RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): quorum consumer timeout changes và cancel semantics.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_channels`, `list_consumers`, `list_queues`, `list_connections`.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, dead-lettering và acknowledgement timeout.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): NACK/reject, TTL, dead-letter routing.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnection, retries, duplicates và idempotency.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): AcknowledgeMode AUTO/MANUAL/NONE, prefetch/ack semantics.
- [Spring AMQP — @RabbitListener Annotation-Driven Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): listener factories, `ackMode`, Channel and deliveryTag injection.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): CompletableFuture, MANUAL mode, async ACK/NACK/error handling.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): listener containers, consumers và error handling.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): requeue/reject/error handler behavior.
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): listener configuration và RabbitMQ client integration.




