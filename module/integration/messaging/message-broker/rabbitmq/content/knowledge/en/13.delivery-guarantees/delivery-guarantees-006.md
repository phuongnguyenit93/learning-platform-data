# Cửa sổ lỗi giữa xử lý nghiệp vụ và gửi acknowledgement

> **Chương:** Bảo đảm giao nhận  
> **Bài học:** Cửa sổ lỗi giữa xử lý nghiệp vụ và gửi acknowledgement  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ; hiểu exchange, queue, binding và routing, gửi/nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Kết quả học tập và câu hỏi trung tâm

Một consumer nhận sự kiện `order.created`, ghi công việc chuẩn bị hàng vào database rồi gửi `basic.ack`. Giữa **database commit thành công** và **broker nhận acknowledgement**, ứng dụng có thể crash hoặc mất mạng. RabbitMQ khi ấy **không biết database đã commit**; message chưa được xác nhận có thể được giao lại. Đây chính là *cửa sổ lỗi* (failure window) trọng tâm của bài.

Sau bài này, bạn có thể:

1. Phân biệt *delivery* (broker giao message), *business commit* (nghiệp vụ đã lưu bền vững), *consumer acknowledgement* (broker được thông báo hoàn tất), và *publisher confirm* (broker phản hồi publisher).
2. Vẽ timeline trước và sau `COMMIT`/`basic.ack`, xác định điểm nào có thể **mất việc** và điểm nào có thể **xử lý trùng**.
3. Giải thích tại sao **ACK sau commit** là nguyên tắc cần thiết nhưng **không đủ** để bảo đảm đúng một lần ở mức nghiệp vụ.
4. Thiết kế consumer idempotent bằng `eventId`, unique constraint và dấu `processed_events` ghi **cùng transaction** với tác dụng phụ local.
5. Nhận biết **ACK đã gửi nhưng chưa chắc broker nhận**, xử lý reconnect, closed channel, redelivery và trạng thái không chắc chắn.
6. Phân loại lỗi trước commit, lỗi dữ liệu, DB transient, lỗi sau commit, consumer timeout; lựa chọn ACK, reject/NACK, retry hoặc DLQ.
7. Thực hành bằng RabbitMQ Java Client + H2 bền vững, mô phỏng rollback, giữ Unacked, đóng channel sau commit mà không ACK và nhận lại cùng event không nhân đôi job.
8. Liên hệ với Spring AMQP `AcknowledgeMode.MANUAL`/`AUTO`, `@Transactional` và các trường hợp có external HTTP, outbox/saga.
9. Đọc chỉ số Ready, Unacked, Total, redelivery rate và kiểm thử fault injection có giới hạn trong lab.

**Tiêu chí nghiệm thu cốt lõi:** gửi một event; consumer commit vào H2 nhưng **không ACK** rồi đóng channel; RabbitMQ redeliver event; lần xử lý thứ hai nhận ra `eventId` đã commit, **không** tạo thêm job và ACK delivery mới. Sau thử nghiệm, số `business_jobs` cho event đó vẫn bằng **1**.

> **Giới hạn thực hành:** chỉ dùng tài nguyên lab `lab.guarantees.006.*`. Không purge/delete queue production, không cố ý tắt broker dùng chung, không gửi request tới dịch vụ thật để tái hiện side effect.

## 2. Ba điểm mốc hoàn toàn khác nhau

Khi producer đã đưa message tới queue, consumer có thể đi qua các bước:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Business database
    Q->>C: basic.deliver M (manual ack)
    Note over Q: M đang Unacked
    C->>C: Parse + validate
    C->>DB: BEGIN + thay đổi dữ liệu
    DB-->>C: COMMIT thành công
    Note over C,Q: Cửa sổ lỗi: DB đã commit, broker chưa nhận ACK
    C-->>Q: basic.ack(deliveryTag)
    Note over Q: Broker kết thúc delivery
```

| Tín hiệu | Ai biết điều gì? | Điều **chưa được bảo đảm** |
|---|---|---|
| `basic.deliver` / `basic.get` | Broker đã giao payload đến consumer theo chế độ ACK đã chọn. | Consumer có parse đúng, commit DB hay xử lý side effect chưa. |
| `COMMIT` từ database | Database đã commit transaction theo bảo đảm của DB. | RabbitMQ đã nhận `basic.ack` hay chưa. |
| `basicAck(tag,false)` trả về trong Java | Client đã thực hiện lời gọi gửi frame ACK. | Broker chắc chắn đã nhận ACK trước khi connection chết. |
| Broker xử lý `basic.ack` | Delivery tương ứng không còn được broker theo dõi là Unacked. | Không tự kiểm tra tính đúng đắn của nghiệp vụ ngoài RabbitMQ. |
| Publisher confirm ACK | Broker xác nhận lần publish theo semantics publisher confirm. | Consumer đã xử lý, commit DB hoặc gửi consumer ACK. |

**Không có một transaction nguyên tử mặc định** bao trùm cả RabbitMQ delivery/ACK và database commit. Tính năng transaction của database và AMQP transaction/callback không tự gộp thành một giao dịch phân tán duy nhất.

### 2.1 Vì sao câu “đã gửi ACK” chưa đủ mạnh?

Ở AMQP 0-9-1, `basic.ack` của consumer là thao tác bất đồng bộ, không có một phản hồi `ack-ok` đồng bộ riêng cho từng delivery. Lời gọi `channel.basicAck(tag, false)` có thể trả về **trước khi broker thực sự xử lý frame**. Nếu network đứt ngay sau đó, consumer không nên khẳng định “broker chắc chắn đã xóa message”.

Vì vậy, ngay cả khi code đã **gọi** ACK sau commit, vẫn phải thiết kế xử lý tình huống broker **không nhận** ACK và message được giao lại.

### 2.2 Ready/Unacked/Total trong cửa sổ lỗi

Với một message và không có tác nhân khác:

| Thời điểm | Ready | Unacked | Total |
|---|---:|---:|---:|
| Message đã route, chưa giao | 1 | 0 | 1 |
| Consumer nhận với `autoAck=false` | 0 | 1 | 1 |
| Database đã COMMIT, chưa ACK | 0 | 1 | 1 |
| Broker nhận ACK hợp lệ | 0 | 0 | 0 |
| Thay vì ACK, channel bị đóng và requeue | Có thể 1 | Có thể 0 | 1 |

Cột `Total` là số message **hiện còn trong queue** ở một snapshot, không phải số message đã xuất bản trong lịch sử. Khi broker requeue và đang có consumer khác, message có thể được giao lại rất nhanh: UI có thể không kịp hiện `Ready=1`.

## 3. Hai thứ tự xử lý và sự đánh đổi mất việc/trùng việc

### 3.1 Sai lầm A — ACK trước commit

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Database
    Q->>C: Delivery M
    C-->>Q: basic.ack
    Note over Q: Broker có thể loại M
    C->>DB: UPDATE/INSERT nghiệp vụ
    Note over C,DB: Process crash hoặc DB rollback
    Note over Q: Không còn delivery để redeliver
```

```java
// SAI nếu tác vụ nghiệp vụ không được phép mất:
channel.basicAck(tag, false);
businessRepository.createShipmentJob(orderId);
```

Khi ACK đã đến broker nhưng DB chưa commit và process chết, message **không còn để xử lý lại** qua queue. Đây là cửa sổ **mất việc**. Đặc biệt nguy hiểm khi code ACK ngay sau khi nhận, parse JSON hay đưa task vào thread pool nhưng chưa có lưu trữ bền vững.

### 3.2 Cách B — COMMIT trước ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Database
    participant B as Consumer B
    Q->>A: Delivery eventId=evt-001
    A->>DB: BEGIN; ghi inbox + job
    DB-->>A: COMMIT thành công
    Note over Q,A: Crash/mất mạng trước khi broker nhận ACK
    Q->>Q: Requeue delivery chưa ACK
    Q->>B: Redelivery eventId=evt-001
    B->>DB: BEGIN; kiểm tra inbox/unique key
    DB-->>B: Event đã commit
    B-->>Q: ACK tag của delivery MỚI
    Note over DB: Không tạo job thứ hai
```

```java
// ĐÚNG VỀ THỨ TỰ, nhưng còn cần chống trùng:
businessService.commitOrderEvent(eventId, orderId);
channel.basicAck(tag, false);
```

Nếu broker không nhận ACK, event **có thể được giao lại** dù DB đã commit. Đây là cửa sổ **duplicate delivery**, không có nghĩa publisher nhất thiết publish hai lần. Cách giải quyết là **idempotent business effects**.

### 3.3 Không thể sửa cả hai bằng cách đảo thứ tự

Với chỉ hai thao tác độc lập `DB COMMIT` và `AMQP ACK`:

- Đặt ACK trước COMMIT → có nguy cơ *message đã bị loại nhưng nghiệp vụ chưa commit*.
- Đặt COMMIT trước ACK → có nguy cơ *nghiệp vụ đã commit nhưng message được giao lại*.
- Đổi thứ tự không tạo được atomicity. Chọn **COMMIT trước ACK** để ưu tiên không mất nghiệp vụ, rồi giải quyết giao lại bằng idempotency.

Trong bài học này, mục tiêu thực tế là **at-least-once delivery + hiệu ứng nghiệp vụ idempotent**, không tuyên bố exactly-once delivery ở mọi tầng.

## 4. Timeline chi tiết và các cửa sổ lỗi

Giả sử một handler cập nhật DB bằng event `evt-order-001`:

```text
T0 Broker có M ở Ready.
T1 Broker giao M (autoAck=false) → Unacked.
T2 Consumer validate payload / bắt đầu transaction.
T3 Database ghi inbox và business row (chưa COMMIT).
T4 Database COMMIT thành công.
T5 Consumer gọi basicAck(tag, false).
T6 Broker thực sự xử lý ACK.
```

| Cửa sổ | Sự cố có thể xảy ra | Trạng thái broker/DB | Hành động khi recovery |
|---|---|---|---|
| **Trước T1** | Consumer chưa nhận, hoặc chưa kết nối. | M còn Ready, DB chưa xử lý. | Consumer khác nhận bình thường. |
| **T1–T2** | Process crash ngay sau delivery. | M Unacked rồi requeue sau khi broker phát hiện channel/connection đóng; DB chưa commit. | Nhận lại và xử lý lần đầu. |
| **T2–T3** | DB timeout/rollback giữa transaction. | Không có commit (giả sử rollback đúng); M chưa ACK. | Retry có backoff, tránh requeue nóng. |
| **T3–T4** | Process mất trong lúc DB đang commit. | **Kết quả COMMIT có thể chưa xác định ở client** nếu response mất. | Query DB/inbox theo `eventId`; không mặc định rollback hay commit. |
| **T4–T5** | DB đã commit, consumer chết trước khi gọi ACK. | DB đã có kết quả; M chưa ACK nên có thể redeliver. | Consumer mới dùng unique `eventId` rồi ACK, không tạo side effect thứ hai. |
| **T5–T6** | Frame ACK đang truyền thì TCP mất. | Broker có thể đã nhận ACK **hoặc chưa**; DB đã commit. | Nếu redeliver, dedupe và ACK tag mới. |
| **Sau T6** | Consumer crash sau khi broker nhận ACK. | M rời queue; DB đã commit. | Không cần redelivery cho M ở queue đó. |
| **Các lúc bất kỳ** | Publisher retry vì mất publisher confirm. | Có thể phát **hai message độc lập** cùng event ID. | Consumer vẫn cần dedupe; cờ redelivered không đủ. |

**Đặc biệt lưu ý T3–T4:** một exception “connection to DB lost” không luôn cho biết DB đã rollback. DB có thể đã commit nhưng response chưa tới consumer. Nếu retry một phép tính tiền/ghi tác dụng phụ không idempotent, hậu quả tương tự mất ACK RabbitMQ.

### 4.1 Vì sao không thể hỏi broker rằng “ACK của tôi đã đến chưa”?

Delivery tag của AMQP có phạm vi **channel**. Khi channel cũ đã đóng, bạn không có API đơn giản “truy vấn tag 17 của channel cũ chắc chắn đã được ACK chưa” để giải quyết nghiệp vụ. Dùng trạng thái bền vững trong database theo `eventId` để suy luận tác dụng phụ đã hoàn tất; dựa vào cơ chế redelivery/ACK để đóng vòng đời delivery mới.

### 4.2 Nhiều message đang Unacked thì sao?

Nếu một channel có 20 delivery đang Unacked và connection mất, broker có thể requeue toàn bộ các delivery chưa ACK. Những message đã COMMIT DB nhưng chưa ACK có thể xuất hiện lại **cùng lúc** với message chưa COMMIT.

Điều đó ảnh hưởng tải hệ thống và yêu cầu:

- Xử lý từng event bằng transaction/idempotency.
- Cấu hình prefetch theo năng lực thực; không nhận quá nhiều việc chưa thể commit.
- Có graceful shutdown để hạn chế bỏ dở delivery, nhưng vẫn chịu được crash bất ngờ.
- Không kết luận mọi message chưa ACK đều chưa được DB xử lý.

## 5. Cần một khóa nghiệp vụ bền vững, không phải delivery tag

### 5.1 Phân biệt các định danh

| Định danh | Ví dụ | Phạm vi | Dùng để làm gì? |
|---|---|---|---|
| `deliveryTag` | `17` | Delivery trên **một channel** RabbitMQ. | `basicAck`, `basicNack`, `basicReject`. |
| `consumerTag` | `amq.ctag-...` | Một subscription `basic.consume`. | Hủy/quan sát consumer, **không** phải tag ACK delivery. |
| `messageId` | `evt-order-001` | AMQP property do publisher đặt; không nhất thiết unique. | Trace/correlate theo contract. |
| `eventId` | `evt-order-001` | ID sự kiện nghiệp vụ ổn định qua retries. | Dedupe/inbox và đối soát. |
| `orderId` | `order-001` | Aggregate/bản ghi nghiệp vụ. | Xác định thực thể; có thể có nhiều sự kiện cho cùng order. |

**Không** dùng `deliveryTag` làm unique key nghiệp vụ. Khi redelivery xảy ra trên channel mới, tag có thể khác hoặc trùng số với tag của delivery khác trên channel mới.

### 5.2 Transactional inbox gắn với business mutation

Ví dụ schema PostgreSQL/H2 tương thích ở mức cơ bản:

```sql
CREATE TABLE processed_events (
    handler_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (handler_name, event_id)
);

CREATE TABLE fulfillment_jobs (
    handler_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    order_id VARCHAR(120) NOT NULL,
    PRIMARY KEY (handler_name, event_id)
);
```

Với `handler_name=fulfillment`, xử lý một event:

1. `BEGIN` transaction.
2. Insert dấu processed theo `(handler_name, event_id)` với **unique constraint**. Nếu conflict, đọc dữ liệu đã commit và **xác minh cùng `orderId`/loại event**.
3. Nếu là event mới, insert job vào `fulfillment_jobs` trong **cùng transaction**.
4. `COMMIT`.
5. Chỉ sau khi commit thành công, consumer gửi `basicAck(tag, false)`.

```mermaid
flowchart TD
    A["Receive delivery\nmanual ack"] --> B{"INSERT inbox trong transaction"}
    B -->|"New event"| C["INSERT/UPDATE business data"]
    C --> D["COMMIT"]
    B -->|"Unique conflict"| E{"Existing eventId\ncùng ý nghĩa?"}
    E -->|"Có"| F["Không tạo business effect lại"]
    E -->|"Không"| G["Contract collision\nquarantine + alert"]
    D --> H["basicAck(tag,false)"]
    F --> H
```

**Tính atomic là then chốt:** nếu insert inbox ở một transaction và ghi business job ở transaction khác, lỗi giữa hai bước có thể để lại dấu “đã xử lý” dù nghiệp vụ chưa xong. Redelivery sẽ thấy inbox và bỏ qua sai. Cả marker lẫn tác dụng phụ DB phải cùng commit.

### 5.3 Vì sao `SELECT trước rồi INSERT` không đủ?

```text
Consumer A: SELECT processed_events WHERE event_id='evt-001' → không có
Consumer B: SELECT processed_events WHERE event_id='evt-001' → không có
Consumer A: tạo job
Consumer B: tạo job
```

Nếu không có unique constraint/atomic insert hoặc isolation phù hợp, hai worker có thể cùng “thấy chưa xử lý” và tạo side effect trùng. Dựa vào `PRIMARY KEY` và transaction để giải quyết race, không dùng một `HashSet` trong RAM.

### 5.4 Cùng ID nhưng payload khác là trường hợp đặc biệt

Nếu `evt-001` đã được xử lý cho `order-A` nhưng lần redelivery/publish khác mang `evt-001` và `order-B`, không được đơn giản kết luận “duplicate an toàn”. Đó có thể là bug producer hoặc vi phạm hợp đồng event ID; nên từ chối/quarantine, ghi log có kiểm soát và đối soát, không im lặng ACK rồi làm mất nghiệp vụ khác.

### 5.5 Phạm vi dedupe cho nhiều subscriber

Một event có thể đến queue của Billing, Fulfillment và Analytics. Nếu cả ba service dùng cùng bảng processed events, khóa chỉ `eventId` sẽ khiến service thứ hai thấy marker của service thứ nhất và bỏ qua công việc riêng. Vì thế dùng `(handler_name, event_id)` hoặc database riêng theo consumer group/handler.

## 6. Cơ chế ACK/NACK cần hiểu đúng tại cửa sổ lỗi

### 6.1 ACK một delivery trên đúng channel

```java
long tag = delivery.getEnvelope().getDeliveryTag();
businessService.commitTransaction(eventId);
channel.basicAck(tag, false);
```

- `tag` chỉ hợp lệ đối với **channel nhận delivery này**.
- `multiple=false` chỉ ACK delivery đó.
- `multiple=true` ACK tất cả delivery còn outstanding trên channel tới tag, có nguy cơ ACK sớm message chưa COMMIT nếu xử lý song song/không theo thứ tự.
- ACK sai channel, ACK lại tag đã xác nhận hoặc ACK một tag không tồn tại có thể gây `406 PRECONDITION_FAILED` và broker đóng channel.
- Khi channel bị đóng, các delivery khác chưa ACK trên channel đó có thể bị requeue.

```java
// Ví dụ sai nếu tag 7 chưa commit nhưng tag 8 đã commit:
channel.basicAck(8, true);  // Có thể ACK cả tag 7.

// Đối với tag 8 riêng biệt:
channel.basicAck(8, false);
```

### 6.2 NACK hoặc reject vì sao cần chính sách rõ?

```java
// Lỗi tạm thời: yêu cầu đưa lại vào queue (có thể redeliver rất nhanh).
channel.basicNack(tag, false, true);

// Lỗi vĩnh viễn: không requeue.
channel.basicReject(tag, false);

// Không requeue nhiều delivery theo phạm vi cẩn trọng:
channel.basicNack(tag, false, false);
```

Với `basicNack(tag, multiple, requeue)`, tham số thứ hai điều khiển phạm vi delivery, tham số thứ ba mới là requeue. `basicReject(tag, requeue)` chỉ xử lý một delivery.

**Cẩn trọng:** `requeue=true` lặp ngay khi DB down hoặc JSON sai có thể tạo vòng redelivery nóng, bão hòa CPU/network và đẩy retry count/quorum delivery limit lên nhanh. Thiết kế retry có backoff, giới hạn và DLQ. Khi `requeue=false`, message chỉ chuyển tới DLQ nếu queue nguồn có DLX và route đúng, với semantics chuyển tiếp phù hợp; không giả định mọi cấu hình đều lưu dead-letter chắc chắn.

### 6.3 Auto-ack làm biến mất cửa sổ Unacked nhưng không giải quyết nghiệp vụ

```java
channel.basicConsume(queueName, true, deliveryCallback, cancelCallback);
```

Với `autoAck=true`, broker coi delivery hoàn tất khi gửi, không đợi business commit. Consumer crash trước commit có thể làm mất tác vụ. **Không** bật autoAck chỉ để dashboard hiển thị Unacked=0.

Spring `AcknowledgeMode.AUTO` **không đồng nghĩa** Java Client `autoAck=true`: Spring AUTO thường quản lý ACK sau khi listener xử lý thành công; chế độ Spring NONE mới tương ứng no-ack ở broker.

### 6.4 Delivery acknowledgement timeout và prefetch

```java
channel.basicQos(5);
```

Trong RabbitMQ, prefetch (mặc định phạm vi `global=false`) giới hạn số delivery Unacked **theo consumer** tương ứng, không phải một tổng đảm bảo bằng 5 cho toàn bộ ứng dụng. Một consumer giữ message nhiều phút có thể vướng **consumer delivery acknowledgement timeout** theo cấu hình broker; RabbitMQ có thể đóng channel và requeue delivery chưa ACK.

Trên hệ thống có DB chậm, nhiều handler hoặc HTTP service latency cao, tăng prefetch vô hạn chỉ tăng in-flight work và số message phải redeliver khi crash. Cần đo processing duration, transaction latency, DB pool, channel lifetime và hạn mức xử lý.

## 7. Mất kết nối, retry và `redelivered` flag

Khi channel/connection bị đóng với delivery chưa ACK, broker có thể đưa delivery trở lại queue và giao lại. Ví dụ:

```text
Message M, eventId=evt-001
  Delivery #1: channel A, tag=5,  redelivered=false
  Database COMMIT ✅
  Connection A mất trước ACK
  Delivery #2: channel B, tag=1,  redelivered=true (có thể)
  Inbox đã có evt-001 → không tạo job nữa → ACK tag=1 trên B
```

Không dựa hoàn toàn vào `delivery.getEnvelope().isRedeliver()` để xác định có cần xử lý không:

- Cờ `redelivered=true` báo delivery đã có lịch sử giao theo semantics broker; không nói database đã commit.
- Cờ `redelivered=false` **không chứng minh** event chưa từng xuất hiện ở consumer: publisher có thể retry và tạo hai publish độc lập cùng event ID (do mất publisher confirm), và cả hai delivery có thể có cờ false.
- Cờ này không phải identity bền vững; **`eventId` + transaction unique constraint** mới bảo vệ tác dụng phụ.

### 7.1 Khi broker đóng channel vì lỗi ACK

Nếu consumer ACK tag đã xử lý hoặc tag không tồn tại, broker có thể gửi `channel.close(406 PRECONDITION_FAILED)`. Lúc đó các delivery khác trên channel còn Unacked có thể được requeue. Vì vậy một bug ACK đơn lẻ có thể khiến nhiều message đã commit bị redeliver. Đây là lý do tránh `multiple=true` khi chưa chứng minh tất cả delivery trong phạm vi đã commit.

### 7.2 Kịch bản mất connection và consumer timeout có thể trùng nhau

Nếu consumer giữ delivery quá lâu rồi bị timeout, broker có thể đóng channel khi tác vụ nghiệp vụ vẫn đang chạy. Consumer cũ có thể tiếp tục commit DB mặc dù message đã được giao lại cho consumer khác, tạo **race giữa hai worker**. Unique constraint và transaction phải xử lý trường hợp concurrent processing, không chỉ restart tuần tự.

### 7.3 Publisher confirm và consumer ACK là hai lớp

Producer có thể đã nhận publisher confirm ACK (broker đã xử lý publish) nhưng consumer mất kết nối trước ACK. Redelivery ở tầng consumer **không làm publisher confirm bị thu hồi**. Ngược lại, producer mất confirm rồi retry có thể sinh hai bản publish độc lập; consumer vẫn phải idempotent. Hai nguồn duplicate có thể xảy ra cùng lúc.

## 8. Khi nghiệp vụ bao gồm dịch vụ ngoài: phạm vi bảo đảm khác

Nếu consumer chỉ ghi một relational DB, `processed_events + business change` có thể nằm trong cùng transaction. Nhưng nếu consumer vừa ghi DB vừa gọi HTTP/API thanh toán hoặc gửi email, một database transaction **không** bao trùm side effect của hệ thống ngoài.

```mermaid
flowchart LR
    Q[("RabbitMQ")] --> C["Consumer"]
    C --> DB[("Local DB")]
    C --> API["External API\npayment/shipping"]
    C -.->|"consumer ACK"| Q
```

### 8.1 Timeout HTTP sau khi provider đã commit

```text
Consumer gọi POST /shipping (Idempotency-Key=evt-001:ship)
Provider tạo shipment thành công
HTTP response bị mất
Consumer nhận timeout → kết quả UNKNOWN
RabbitMQ chưa ACK → redelivery
Consumer mới gọi lại cùng operation
```

Nếu retry bằng key mới, provider có thể tạo **hai shipment**. Cần stable idempotency key, API tra cứu trạng thái hoặc reconciliation. Không suy HTTP timeout là provider chắc chắn chưa làm gì.

### 8.2 Durable handoff qua inbox/outbox

Thay vì giữ delivery Unacked trong suốt một workflow HTTP dài:

1. Consumer nhận event.
2. Một DB transaction ghi inbox `eventId` và outbox intent `create-shipment`.
3. **COMMIT** cả hai.
4. Consumer **ACK RabbitMQ**.
5. Worker khác lấy outbox `PENDING`, gọi external API với operation ID cố định, cập nhật `DONE`/`NEEDS_REVIEW` hoặc lịch retry.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Local DB
    participant W as Outbox worker
    participant API as External service
    Q->>C: Deliver eventId=evt-001
    C->>DB: BEGIN, insert inbox + outbox intent
    DB-->>C: COMMIT thành công
    C-->>Q: basic.ack
    W->>DB: Claim outbox PENDING
    W->>API: POST với stable Idempotency-Key
    API-->>W: Terminal result hoặc UNKNOWN
    W->>DB: DONE / retry / NEEDS_REVIEW
```

**ACK trước HTTP trong phương án này không phải ACK khi chưa làm gì**: trách nhiệm đã chuyển sang một nơi lưu trữ **bền vững**, có worker/retry/monitoring. Nếu chỉ `executor.submit` vào RAM rồi ACK, process chết sẽ mất task, không phải durable handoff.

### 8.3 Khi nào cần saga/compensation?

Nếu có nhiều side effect không chung một transaction (ghi đơn hàng, tạo shipment, trừ tiền, gửi email), dùng workflow/saga ghi trạng thái bền vững và bước bù trừ (hủy shipment/hoàn tiền) khi cần. Compensation cũng cần retry/idempotency và không phải rollback atomic. ACK RabbitMQ sau khi commit bước workflow bền vững, **không** đồng nghĩa toàn bộ saga đã hoàn tất.

### 8.4 Quorum queue có giúp loại bỏ cửa sổ commit–ACK?

Không. Quorum queue sử dụng replication/consensus để tăng khả năng chịu lỗi message theo semantics của nó, nhưng broker **không thấy** transaction của DB hoặc HTTP provider. Vẫn có khả năng DB commit rồi ACK không đến broker; duplicate processing vẫn cần được giải quyết ở consumer. Quorum delivery limit cũng có thể ảnh hưởng số lần redelivery của poison message, vì vậy phải cấu hình DLX/giám sát thích hợp.

**Kết luận phần nền tảng:** cửa sổ lỗi giữa xử lý nghiệp vụ và acknowledgement là hệ quả của **hai hệ thống không có commit nguyên tử chung**. Thứ tự đúng, event ID ổn định và idempotency là các mảnh ghép bổ trợ nhau; không thể bỏ qua bất kỳ mảnh nào chỉ vì RabbitMQ đã bật confirms hoặc durable queue.

## 9. Lab thực hành: mô phỏng chính cửa sổ COMMIT → ACK bằng Java và H2

Lab dưới đây dùng **RabbitMQ Java Client 5.x**, **Java 17+**, **Maven** và database **H2 file**. H2 lưu trạng thái qua những lần chạy Java riêng, giúp ta chứng minh một job đã được commit từ lần xử lý trước ngay cả khi consumer disconnect trước ACK.

### 9.1 Mục đích và giới hạn

Các chế độ:

| Mode | Tác vụ | Điều cần quan sát |
|---|---|---|
| `setup` | Tạo direct exchange, queue nguồn, DLX/DLQ và hai bảng H2 | Queue lab và DB bền vững, không tự xóa dữ liệu cũ. |
| `publish <eventId> <orderId>` | Publish event có ID cố định, bật mandatory + publisher confirms | Message vào Ready khi không có consumer. |
| `receive-ack` | Nhận manual, transaction commit inbox + business job, rồi ACK | Một job được commit và message rời queue. |
| `receive-hold` | Commit xong nhưng chờ Enter trước ACK | DB có job trong khi queue vẫn Unacked. |
| `receive-noack` | Commit xong **cố ý không ACK**, đóng channel | Broker requeue delivery; xử lý sau thấy duplicate. |
| `receive-rollback` | Cố ý rollback trước commit, không ACK, đóng channel | Không có job mới; message vẫn có thể redeliver. |
| `publish-invalid` | Gửi payload lỗi schema để kiểm tra reject | Consumer reject không requeue, message vào DLQ nếu route được. |
| `inspect` | In Ready/consumer count và số bản ghi H2 | Số liệu database và queue chỉ phản ánh hai hệ thống khác nhau. |

**Sử dụng môi trường lab** tại `127.0.0.1:5672` hoặc broker test bạn quản lý. Cần tài khoản có quyền configure/read/write trên vhost đã chọn. Các tài nguyên trong code có tên cố định bắt đầu bằng `lab.guarantees.006`. Không chọn queue production, không purge queue thật, không dùng dữ liệu đơn hàng khách hàng thật.

### 9.2 Cấu trúc dự án và `pom.xml`

```text
rabbitmq-ack-window-lab/
├── pom.xml
└── src/main/java/demo/AckWindowLab.java
```

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-ack-window-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Version chỉ là ví dụ để minh họa API; dự án thật nên dùng phiên bản và BOM được quản lý, kiểm tra bảo mật và tính tương thích với broker. Bài này không yêu cầu chạy Maven/test trên mã nguồn module đang được biên soạn.

### 9.3 Mã nguồn Java — phần topology, parse, DB

Đặt các đoạn `9.3`, `9.4`, `9.5` liền nhau trong **một file `src/main/java/demo/AckWindowLab.java`**. Đoạn đầu mở class, đoạn cuối đóng class.

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AckWindowLab {

    private static final String EXCHANGE =
            "lab.guarantees.006.events";
    private static final String ROUTING_KEY = "job.created";
    private static final String QUEUE =
            "lab.guarantees.006.jobs.q";

    private static final String DLX =
            "lab.guarantees.006.dlx";
    private static final String DLQ =
            "lab.guarantees.006.invalid.q";

    private static final String JDBC_URL =
            "jdbc:h2:file:./ack-window-lab-db";

    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String HANDLER = "fulfillment-lab";

    private record Event(String eventId, String orderId) {}

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory newFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);
        return cf;
    }

    private static java.sql.Connection openDb() throws SQLException {
        return DriverManager.getConnection(JDBC_URL, "sa", "");
    }

    private static void setupDb() throws SQLException {
        try (java.sql.Connection db = openDb();
             Statement s = db.createStatement()) {
            s.execute("""
                    CREATE TABLE IF NOT EXISTS processed_events (
                        handler_name VARCHAR(80) NOT NULL,
                        event_id VARCHAR(120) NOT NULL,
                        order_id VARCHAR(120) NOT NULL,
                        processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY(handler_name, event_id)
                    )
                    """);
            s.execute("""
                    CREATE TABLE IF NOT EXISTS business_jobs (
                        handler_name VARCHAR(80) NOT NULL,
                        event_id VARCHAR(120) NOT NULL,
                        order_id VARCHAR(120) NOT NULL,
                        PRIMARY KEY(handler_name, event_id)
                    )
                    """);
        }
    }

    private static void setupTopology(Channel channel)
            throws Exception {
        channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
        channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);

        channel.queueDeclare(
                DLQ, true, false, false, null);
        channel.queueBind(DLQ, DLX, "invalid");

        channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "invalid")
        );
        channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

        System.out.println("Topology ready: " + QUEUE);
    }

    private static String requiredText(
            JsonNode json, String field) {
        JsonNode value = json.get(field);
        if (value == null || !value.isTextual()
                || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing/invalid " + field);
        }
        return value.asText();
    }

    private static Event parse(byte[] bytes)
            throws JsonProcessingException {
        JsonNode json = JSON.readTree(
                new String(bytes, StandardCharsets.UTF_8));
        if (json == null || !json.isObject()) {
            throw new IllegalArgumentException(
                    "Expected JSON object");
        }

        if (!"lab.job.created".equals(
                requiredText(json, "eventType"))) {
            throw new IllegalArgumentException("Wrong eventType");
        }

        JsonNode version = json.get("schemaVersion");
        if (version == null || !version.canConvertToInt()
                || version.asInt() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion");
        }

        String eventId = requiredText(json, "eventId");
        String orderId = requiredText(json, "orderId");
        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !orderId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    "Invalid eventId/orderId format");
        }
        return new Event(eventId, orderId);
    }

    private static String lookupOrder(
            String table, String eventId) throws SQLException {
        // table là constant nội bộ, KHÔNG lấy từ input ngoài.
        try (java.sql.Connection db = openDb();
             PreparedStatement ps = db.prepareStatement(
                    "SELECT order_id FROM " + table
                    + " WHERE handler_name=? AND event_id=?")) {
            ps.setString(1, HANDLER);
            ps.setString(2, eventId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getString(1) : null;
            }
        }
    }

    // true: tạo business job mới, false: đã commit trước đó.
    private static boolean commitOnce(Event event)
            throws SQLException {

        try (java.sql.Connection db = openDb()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox =
                        db.prepareStatement("""
                            INSERT INTO processed_events
                                (handler_name, event_id, order_id)
                            VALUES (?, ?, ?)
                            """)) {
                    inbox.setString(1, HANDLER);
                    inbox.setString(2, event.eventId());
                    inbox.setString(3, event.orderId());
                    inbox.executeUpdate();
                }

                try (PreparedStatement job =
                        db.prepareStatement("""
                            INSERT INTO business_jobs
                                (handler_name, event_id, order_id)
                            VALUES (?, ?, ?)
                            """)) {
                    job.setString(1, HANDLER);
                    job.setString(2, event.eventId());
                    job.setString(3, event.orderId());
                    job.executeUpdate();
                }

                db.commit(); // Commit TRƯỚC khi code gửi AMQP ACK.
                return true;

            } catch (SQLException failure) {
                db.rollback();

                if ("23505".equals(failure.getSQLState())) {
                    String oldInbox = lookupOrder(
                            "processed_events", event.eventId());
                    String oldJob = lookupOrder(
                            "business_jobs", event.eventId());

                    if (event.orderId().equals(oldInbox)
                            && event.orderId().equals(oldJob)) {
                        return false; // Event đã xử lý thành công.
                    }

                    if (oldInbox != null || oldJob != null) {
                        throw new IllegalArgumentException(
                            "eventId conflict or incomplete business data");
                    }
                }
                throw failure;
            }
        }
    }

    private static void simulateRollback(Event event)
            throws SQLException {
        try (java.sql.Connection db = openDb()) {
            db.setAutoCommit(false);

            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO processed_events
                        (handler_name, event_id, order_id)
                    VALUES (?, ?, ?)
                    """)) {
                ps.setString(1, HANDLER);
                ps.setString(2, event.eventId());
                ps.setString(3, event.orderId());
                ps.executeUpdate();
                System.out.println(
                        "Inserted inbox marker but NOT committed");
                db.rollback();
                System.out.println(
                        "ROLLBACK completed; no AMQP ACK will be sent");
            } catch (SQLException failure) {
                db.rollback();
                throw failure;
            }
        }
    }
```

**Vì sao hai bảng phải cùng transaction?** Nếu chỉ insert `processed_events` và commit rồi mới tạo `business_jobs`, một crash ở giữa sẽ khiến redelivery hiểu sai “đã xử lý” dù job chưa được tạo. Trong `commitOnce`, cả hai insert **cùng commit hoặc cùng rollback**.

**Vì sao dùng H2 file?** Để trạng thái business/processed marker **tồn tại qua lần chạy Java kế tiếp**. Nếu thay H2 bằng `HashSet` trong memory, bạn không thể chứng minh redelivery sau restart được xử lý idempotent.

### 9.4 Mã Java tiếp theo — publish và các cửa sổ xử lý

**Dán phần này ngay sau `simulateRollback`, vẫn bên trong class `AckWindowLab`:**

```java
    private static void publish(
            Channel channel, String eventId, String orderId,
            boolean invalid) throws Exception {

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !orderId.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    "IDs must be stable alphanumeric lab identifiers");
        }

        byte[] body = invalid
                ? "{bad-json".getBytes(StandardCharsets.UTF_8)
                : JSON.writeValueAsBytes(Map.of(
                      "eventId", eventId,
                      "eventType", "lab.job.created",
                      "schemaVersion", 1,
                      "orderId", orderId
                  ));

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        // Lab chỉ publish một message trên channel này.
        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(returnedMessage -> {
            returned.set(true);
            System.err.println("[BASIC.RETURN] "
                    + returnedMessage.getReplyCode() + " "
                    + returnedMessage.getReplyText());
        });

        channel.confirmSelect();
        channel.basicPublish(
                EXCHANGE, ROUTING_KEY, true, properties, body);
        channel.waitForConfirmsOrDie(5_000);

        if (returned.get()) {
            throw new IllegalStateException(
                    "Unroutable message; check topology");
        }
        System.out.println("PUBLISHED eventId=" + eventId);
    }

    private static void receiveOne(
            Channel channel, String mode) throws Exception {

        // basic.get chỉ để giữ một delivery Unacked dễ quan sát.
        // Production nên dùng basic.consume / @RabbitListener.
        GetResponse response = channel.basicGet(QUEUE, false);
        if (response == null) {
            System.out.println("Queue has no READY messages");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();
        System.out.println("Delivery tag=" + tag);
        System.out.println("Redelivered="
                + response.getEnvelope().isRedeliver());

        try {
            Event event = parse(response.getBody());

            if (mode.equals("receive-rollback")) {
                // Transaction rollback, không ACK → requeue khi
                // channel đóng ở try-with-resources main.
                simulateRollback(event);
                return;
            }

            boolean newlyCommitted = commitOnce(event);
            System.out.println(
                    "DB COMMIT complete; new job? " + newlyCommitted);
            System.out.println("Event ID=" + event.eventId());

            if (mode.equals("receive-noack")) {
                System.out.println(
                    "Deliberately skip ACK after COMMIT. "
                    + "Closing channel will requeue delivery.");
                return;
            }

            if (mode.equals("receive-hold")) {
                System.out.println(
                    "DB committed, message is still UNACKED.");
                System.out.println(
                    "Inspect UI/CLI. Press Enter to ACK, "
                    + "or Ctrl+C to simulate crash before ACK.");

                int ch = System.in.read();
                if (ch < 0) {
                    System.out.println(
                        "No interactive stdin; leave unacknowledged");
                    return;
                }
            }

            // ĐÚNG: business đã commit, hoặc đã được xử lý
            // trước đó với cùng ID và payload.
            channel.basicAck(tag, false);
            System.out.println("ACK sent after DB COMMIT");

        } catch (JsonProcessingException | IllegalArgumentException e) {
            System.err.println(
                    "Permanent/invalid message: " + e.getMessage());
            // Queue lab có DLX và binding tới DLQ.
            channel.basicReject(tag, false);

        } catch (SQLException e) {
            System.err.println(
                    "DB failure; do not ACK: " + e.getMessage());
            // Kết thúc lần chạy, channel đóng và broker requeue.
            // Production cần retry/backoff có hạn mức.
        }
    }

    private static void inspect(Channel channel) throws Exception {
        AMQP.Queue.DeclareOk primary =
                channel.queueDeclarePassive(QUEUE);
        AMQP.Queue.DeclareOk dead =
                channel.queueDeclarePassive(DLQ);

        System.out.println(
                "MAIN ready=" + primary.getMessageCount()
                + ", consumer subscriptions="
                + primary.getConsumerCount());
        System.out.println(
                "DLQ ready=" + dead.getMessageCount());
        System.out.println(
                "Unacked / Total: inspect Management UI, CLI or API");

        try (java.sql.Connection db = openDb();
             Statement s = db.createStatement()) {

            try (ResultSet rs = s.executeQuery(
                    "SELECT COUNT(*) FROM processed_events")) {
                rs.next();
                System.out.println(
                        "processed_events rows=" + rs.getInt(1));
            }

            try (ResultSet rs = s.executeQuery(
                    "SELECT COUNT(*) FROM business_jobs")) {
                rs.next();
                System.out.println(
                        "business_jobs rows=" + rs.getInt(1));
            }

            try (ResultSet rs = s.executeQuery("""
                    SELECT event_id, order_id FROM business_jobs
                    ORDER BY event_id
                    """)) {
                while (rs.next()) {
                    System.out.println(
                            "COMMITTED eventId=" + rs.getString(1)
                            + " orderId=" + rs.getString(2));
                }
            }
        }
    }
```

**Các nhánh quan trọng:**

- `receive-rollback` **không** gọi `commitOnce`, chỉ thử insert rồi rollback trong H2 và không ACK; channel đóng khiến broker có cơ hội redeliver.
- `receive-noack` đã **COMMIT** nhưng cố tình không gọi `basicAck`; sau khi method return, channel bị đóng. Đây là cách **deterministic** để làm lộ failure window trong lab mà không cần tắt RabbitMQ.
- `receive-hold` tạo khoảng chờ để bạn nhìn thấy `Unacked=1` khi database đã có job. Ctrl+C trước Enter mô phỏng process crash, broker có thể redeliver sau khi phát hiện connection đóng.
- `receive-ack` COMMIT rồi gửi ACK. Nếu event ID đã commit từ lần trước với cùng `orderId`, không tạo job mới, vẫn ACK delivery hiện tại.
- `publish-invalid` tạo payload sai JSON; consumer `basicReject(tag,false)`, message có thể đi DLQ theo topology lab đã khai báo.

### 9.5 Mã Java cuối — command-line và đóng class

```java
    private static void usage() {
        System.out.println("""
                Usage:
                  AckWindowLab setup
                  AckWindowLab publish <eventId> <orderId>
                  AckWindowLab publish-invalid
                  AckWindowLab receive-ack
                  AckWindowLab receive-hold
                  AckWindowLab receive-noack
                  AckWindowLab receive-rollback
                  AckWindowLab inspect
                """);
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            usage();
            return;
        }

        String mode = args[0];

        if (mode.equals("publish")) {
            if (args.length != 3) {
                usage();
                return;
            }
        } else if (args.length != 1) {
            usage();
            return;
        }

        // Tạo DB schema trong lab nếu cần. Không xóa dữ liệu cũ.
        setupDb();

        try (Connection connection = newFactory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (mode) {
                case "setup" -> setupTopology(channel);

                case "publish" ->
                        publish(channel, args[1], args[2], false);

                case "publish-invalid" ->
                        publish(channel, "evt-invalid-demo",
                                "order-invalid-demo", true);

                case "receive-ack",
                     "receive-hold",
                     "receive-noack",
                     "receive-rollback" ->
                        receiveOne(channel, mode);

                case "inspect" -> inspect(channel);

                default -> usage();
            }
        }
    }
}
```

**Điều cần chuẩn bị trước khi chạy:** lệnh `setup` phải tạo topology. Các mode sau **không** tự tạo lại exchange/queue nếu chưa setup; nếu publish vào exchange không tồn tại, RabbitMQ có thể đóng channel với `404 NOT_FOUND`. Đừng tự khai báo tài nguyên production chỉ để demo.

**Cảnh báo vận hành:** triển khai thật cần xử lý channel/connection shutdown, transient DB failures, invalid event policy, retry có delay và nhiều consumer concurrent. Code lab có chủ đích dùng một process/lần để quan sát chuyển trạng thái, chưa phải template production HA.

## 10. Chạy lab theo đúng các cửa sổ lỗi

### 10.1 Cấu hình kết nối

Mặc định mã kết nối `127.0.0.1:5672`, vhost `/`, user `guest`. RabbitMQ thường chỉ cho tài khoản `guest` kết nối từ loopback; với broker ngoài máy hãy tạo tài khoản dành cho lab và cấp quyền đúng vhost.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**Windows PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

Lệnh trên chỉ minh họa cách nhập từ terminal lab. Trong production, dùng secret manager, TLS nếu cần và không để password trong source code, command history hoặc CI logs.

### 10.2 Bước A — tạo topology và publish một event

Từ thư mục chứa `pom.xml`, chạy:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=setup

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-001 order-001"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=inspect
```

**PowerShell:**

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.AckWindowLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.AckWindowLab" "-Dexec.args=publish evt-ack-001 order-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.AckWindowLab" "-Dexec.args=inspect"
```

Nếu queue ban đầu trống và không có consumer khác, kỳ vọng:

```text
MAIN ready=1, consumer subscriptions=0
DLQ ready=0
processed_events rows=0
business_jobs rows=0
```

`inspect` dùng `queueDeclarePassive(...).getMessageCount()` để lấy **Ready**, không lấy Unacked. Để xem Unacked/Total dùng Management UI/CLI/API ở phần sau.

### 10.3 Bước B — COMMIT xong nhưng không ACK

Chạy:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-noack
```

Trong console:

```text
Delivery tag=1
Redelivered=false
DB COMMIT complete; new job? true
Event ID=evt-ack-001
Deliberately skip ACK after COMMIT. Closing channel will requeue delivery.
```

`try-with-resources` đóng channel/connection lúc kết thúc process. RabbitMQ thấy delivery **chưa ACK** và requeue. Sau khi broker xử lý shutdown và không có consumer khác, có thể quan sát:

```text
MAIN ready=1
processed_events rows=1
business_jobs rows=1
```

**Đây là cửa sổ lỗi muốn chứng minh:** DB đã có job, nhưng broker vẫn có message vì ACK chưa xảy ra. Message chưa ACK có thể quay về Ready, hoặc được giao ngay cho consumer khác; không có gì mâu thuẫn trong trạng thái đó.

### 10.4 Bước C — nhận lại cùng event và ACK

Chạy:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-ack
```

Ví dụ:

```text
Delivery tag=1
Redelivered=true
DB COMMIT complete; new job? false
Event ID=evt-ack-001
ACK sent after DB COMMIT
```

Tag có thể khác tùy channel; trong chương trình mỗi lần mở channel mới, tag của delivery đầu có thể lại là 1. **Đừng dùng số tag để nhận dạng event.**

Sau đó:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=inspect
```

Kỳ vọng:

```text
MAIN ready=0
processed_events rows=1
business_jobs rows=1
COMMITTED eventId=evt-ack-001 orderId=order-001
```

Nhờ `PRIMARY KEY(handler_name,event_id)` và transaction, việc nhận lại không tạo job thứ hai. Nếu process đã commit nhưng lệnh ACK lần hai cũng không đến broker, việc xử lý lại sau đó **vẫn an toàn**: consumer tiếp tục thấy `new job? false`.

### 10.5 Bước D — giữ một delivery ở Unacked sau commit

Publish event mới:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-002 order-002"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-hold
```

Khi chương trình in:

```text
DB COMMIT complete; new job? true
DB committed, message is still UNACKED.
Inspect UI/CLI. Press Enter to ACK, or Ctrl+C to simulate crash before ACK.
```

**Đừng nhấn Enter ngay**. Mở UI/CLI trong một terminal khác. Với một event mới đang được giữ và queue không có delivery cạnh tranh:

```text
Ready=0
Unacked=1
Total=1
business_jobs đã có evt-ack-002
```

Nhấn Enter → Java gửi `basicAck`; broker xử lý ACK thì Total giảm về 0. Hoặc Ctrl+C trước Enter → process mất trước ACK, RabbitMQ requeue khi biết connection kết thúc; lần `receive-ack` sau đó thấy event đã commit và ACK mà không tạo job lần hai.

**Giới hạn terminal:** `System.in.read()` cần stdin tương tác. Nếu chạy Maven trong công cụ không truyền stdin, code phát hiện EOF và **không ACK**, rồi đóng channel. Dùng terminal tương tác hoặc debugger/breakpoint để quan sát Unacked.

### 10.6 Bước E — lỗi trước COMMIT

Để chứng minh chiều ngược lại, dùng event mới hoàn toàn:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-003 order-003"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-rollback
```

Kết quả minh họa:

```text
Inserted inbox marker but NOT committed
ROLLBACK completed; no AMQP ACK will be sent
```

Đối chiếu H2: **chưa có** job của `evt-ack-003`. RabbitMQ vẫn có thể giao lại message vì chưa ACK. Chạy `receive-ack` sau đó mới tạo job `evt-ack-003` và ACK.

**Khác biệt với bước B:** rollback trước COMMIT → chưa có side effect; close sau COMMIT → đã có side effect, cần dedupe khi redelivery.

### 10.7 Bước F — hai publish độc lập với cùng event ID

Ngay cả khi không có consumer redelivery, **publisher** vẫn có thể publish cùng event hai lần. Trên queue trống, dùng event ID mới:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-004 order-004"

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args="publish evt-ack-004 order-004"
```

Hai lệnh publish có thể được broker confirm và queue có **hai message độc lập**. Chạy `receive-ack` hai lần: lần đầu tạo job, lần sau thấy duplicate và không tạo job thứ hai. Cờ `redelivered` của bản publish thứ hai **không bắt buộc true**; đó là một publish khác, không phải redelivery của cùng delivery.

### 10.8 Bước G — dữ liệu lỗi và DLQ

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=publish-invalid

mvn -q compile exec:java -Dexec.mainClass=demo.AckWindowLab -Dexec.args=receive-ack
```

Consumer gặp JSON lỗi nên `basicReject(tag, false)`. Nếu DLX và binding lab hợp lệ, message rời queue nguồn và xuất hiện trong `lab.guarantees.006.invalid.q`. Xem DLQ bằng `inspect` hoặc Management UI.

**Không đồng nhất reject và retry:** `requeue=false` là từ chối không đưa lại vào queue nguồn. Hệ thống retry có delay/backoff hoặc replay từ DLQ cần được thiết kế riêng.

### 10.9 Bảng nghiệm thu của một lần chạy được kiểm soát

| Bước | RabbitMQ Ready | Unacked | H2 job mới | Ý nghĩa |
|---|---:|---:|---:|---|
| `publish evt-ack-001` | 1 | 0 | 0 | Message chờ giao. |
| `receive-noack` đang commit (trước khi đóng) | 0 | 1 | 1 | DB đã commit, broker chưa nhận ACK. |
| `receive-noack` kết thúc và channel đóng | Có thể 1 | Có thể 0 | 1 | Broker requeue nếu chưa ACK. |
| `receive-ack` sau redelivery | 0 | 0 | **0 thêm** | Duplicate được nhận diện và ACK. |
| `receive-hold` đang chờ Enter | 0 | 1 | 1 | Message chưa ACK dù DB xong. |
| Sau nhấn Enter | 0 | 0 | **0 thêm** | ACK hoàn tất delivery. |
| `receive-rollback` kết thúc | Có thể 1 | Có thể 0 | **0** | DB rollback, message vẫn cần xử lý. |
| `receive-ack` sau rollback | 0 | 0 | 1 | Nghiệp vụ commit lần đầu. |

Đây là **giá trị minh họa theo từng scenario độc lập**, không phải tổng số toàn bộ lịch sử các lệnh trong phần 10. Nếu đã chạy các kịch bản liên tiếp, H2 giữ các job cũ. Không cần xóa dữ liệu để “đưa số về 0”; hãy so sánh **số tăng thêm của đúng event ID**.

## 11. Spring AMQP: commit qua transaction proxy, ACK đúng thời điểm

Spring AMQP thường cung cấp `@RabbitListener` và listener container để quản lý các consumers. Cửa sổ lỗi COMMIT → ACK **vẫn tồn tại**, dù dùng annotation, transaction manager và cơ chế tự phục hồi.

### 11.1 Đừng nhầm ACK modes

| Chế độ | Ngữ nghĩa |
|---|---|
| **Java Client `autoAck=true`** | Broker coi delivery hoàn tất khi gửi, không chờ callback nghiệp vụ. |
| **Spring `AcknowledgeMode.AUTO`** | Listener container tự ACK sau khi listener hoàn tất thành công theo cấu hình; **không tương đương** Java Client `autoAck=true`. |
| **Spring `AcknowledgeMode.MANUAL`** | Ứng dụng tự gọi `basicAck`/`basicNack` cho delivery trên channel tương ứng. |
| **Spring `AcknowledgeMode.NONE`** | No-ack ở phía broker, không chờ manual ACK. |

Chọn MANUAL trong ví dụ để xác định chính xác nơi ACK được gửi sau DB commit.

### 11.2 Listener container MANUAL

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualAckConfig {

    @Bean("manualAckAfterCommitFactory")
    public SimpleRabbitListenerContainerFactory listenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        return factory;
    }
}
```

Với hai consumer, mỗi consumer có thể giữ nhiều delivery Unacked theo prefetch (semantics RabbitMQ), nên tổng Unacked của queue **không nhất thiết** giới hạn bằng 5. Cần đo capacity, processing time, DB pool và channel acknowledgement timeout.

### 11.3 Business service có transaction riêng

Ví dụ dưới dùng **Spring JDBC + PostgreSQL**. `ON CONFLICT` là cú pháp PostgreSQL, không phải SQL của mọi database. Giả sử bảng `processed_events` và `business_jobs` đã được tạo với primary key `(handler_name,event_id)` như phần 5.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class FulfillmentService {

    private final JdbcTemplate jdbc;

    public FulfillmentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(String eventId, String orderId) {
        final String handler = "fulfillment";

        int inserted = jdbc.update("""
                INSERT INTO processed_events
                    (handler_name, event_id, order_id)
                VALUES (?, ?, ?)
                ON CONFLICT (handler_name, event_id) DO NOTHING
                """, handler, eventId, orderId);

        if (inserted == 0) {
            String oldOrder = jdbc.queryForObject("""
                    SELECT order_id FROM processed_events
                    WHERE handler_name=? AND event_id=?
                    """, String.class, handler, eventId);

            String oldJobOrder = jdbc.queryForObject("""
                    SELECT order_id FROM business_jobs
                    WHERE handler_name=? AND event_id=?
                    """, String.class, handler, eventId);

            if (!orderId.equals(oldOrder)
                    || !orderId.equals(oldJobOrder)) {
                throw new IllegalArgumentException(
                    "eventId collision or incomplete effect");
            }
            return false;
        }

        jdbc.update("""
                INSERT INTO business_jobs
                    (handler_name, event_id, order_id)
                VALUES (?, ?, ?)
                """, handler, eventId, orderId);

        // @Transactional proxy COMMIT trước khi caller
        // nhận kết quả thành công của method này.
        return true;
    }
}
```

**Ràng buộc quan trọng:** method `@Transactional` phải được gọi **qua Spring proxy** (thường từ bean listener khác), không tự gọi từ một method của cùng class làm transaction advice bị bỏ qua. Nếu insert `business_jobs` lỗi, transaction rollback cả dấu `processed_events`. Vì vậy caller **chỉ ACK khi `applyOnce` trả về thành công qua proxy**.

### 11.4 Listener gửi ACK sau service commit

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class FulfillmentListener {

    private final FulfillmentService business;
    private final ObjectMapper mapper;

    public FulfillmentListener(
            FulfillmentService business, ObjectMapper mapper) {
        this.business = business;
        this.mapper = mapper;
    }

    @RabbitListener(
            queues = "lab.guarantees.006.jobs.q",
            containerFactory = "manualAckAfterCommitFactory")
    public void onDelivery(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            String body = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            JsonNode json = mapper.readTree(body);

            if (json == null || !json.isObject()
                    || !"lab.job.created".equals(
                            json.path("eventType").asText())
                    || json.path("schemaVersion").asInt(-1) != 1) {
                throw new IllegalArgumentException("Invalid schema");
            }

            String eventId = json.path("eventId").asText();
            String orderId = json.path("orderId").asText();
            if (eventId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing IDs");
            }

            // DB transaction trong bean khác, trả về SAU COMMIT.
            boolean created = business.applyOnce(eventId, orderId);
            System.out.println("Created job? " + created);

        } catch (JsonProcessingException
                | IllegalArgumentException invalid) {
            // Lỗi vĩnh viễn, đưa DLX/quarantine theo contract.
            channel.basicReject(tag, false);
            return;

        } catch (DataAccessException dbFailure) {
            // Chính sách minh họa: NACK không requeue nóng,
            // đưa sang DLQ nếu topology đã có DLX hợp lệ.
            // Production phải có retry delayed và redrive an toàn.
            channel.basicNack(tag, false, false);
            return;
        }

        // Chỉ ACK sau khi business.applyOnce đã COMMIT thành công.
        channel.basicAck(tag, false);
    }
}
```

Trong ứng dụng thật cần xử lý thêm lỗi convert JSON, lỗi DB không phải `DataAccessException`, sự cố channel và error handler của listener container, cùng cơ chế delayed retry. Đoạn trên **chọn DLQ/quarantine** cho một số lỗi DB để tránh requeue nóng trong lab; nó **không** tự retry DB. Quyết định này phải phù hợp với mức độ quan trọng của message, tính tin cậy dead-letter và quy trình redrive; không đưa trực tiếp vào production.

### 11.5 Vì sao `@Transactional` không xóa cửa sổ lỗi?

Thời điểm Spring service commit xong vẫn khác thời điểm broker nhận `basicAck`. Nếu JVM chết giữa hai sự kiện, RabbitMQ có thể giao lại. Nếu bean `@Transactional` bị gọi không qua proxy, hoặc listener ACK trước khi transaction hoàn tất, thậm chí có thể xảy ra mất nghiệp vụ.

`AcknowledgeMode.AUTO` có thể thích hợp cho listener đồng bộ với exception handling đã cấu hình và service transaction rõ ràng, nhưng cũng **không** biến RabbitMQ và database thành cùng một transaction nguyên tử.

## 12. Giám sát cửa sổ lỗi bằng UI, CLI và HTTP API

### 12.1 Management UI

Mở RabbitMQ Management UI (thường `http://127.0.0.1:15672`), chọn đúng vhost → **Queues and Streams** → `lab.guarantees.006.jobs.q`.

Các thông số liên quan:

| Chỉ số | Ý nghĩa khi thử nghiệm |
|---|---|
| **Ready** / `messages_ready` | Message còn chờ giao. |
| **Unacked** / `messages_unacknowledged` | Delivery broker đã giao nhưng chưa nhận ACK. |
| **Total** / `messages` | Tổng tồn đọng trong queue ở thời điểm quan sát. |
| **Consumers** | Số subscription `basic.consume`/listener container. `basic.get` không tạo subscription lâu dài nên có thể **Consumers=0** dù Unacked=1. |
| **Deliver/Get rate** | Tốc độ broker giao/consumer lấy message. |
| **Ack rate** | Tốc độ broker ghi nhận ACK của consumer, không nói DB có commit đúng không. |
| **Redeliver rate** | Giao lại sau NACK/requeue/connection failure; không phải mọi duplicate publish đều hiện là redelivery. |
| **Queue type** | Classic/quorum ảnh hưởng lưu trữ, replication và một số chính sách delivery-limit. |

### 12.2 CLI trên broker

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Nếu dùng container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

Trong thời gian `receive-hold` đang chờ Enter, có thể thấy:

```text
name                      messages_ready  messages_unacknowledged  messages  consumers
lab.guarantees.006.jobs.q 0               1                        1         0
```

**Consumers=0 + Unacked=1 là hợp lệ** khi dùng `basic.get`. Để quan sát broker thực tế, kết hợp H2 `business_jobs` đã có row. Nếu poll nhiều lần hoặc có consumer khác, Ready/Unacked có thể thay đổi giữa các snapshot.

### 12.3 HTTP API

Vhost `/` được URL encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.guarantees.006.jobs.q"
```

Ví dụ các trường rút gọn:

```json
{
  "name": "lab.guarantees.006.jobs.q",
  "vhost": "/",
  "messages_ready": 0,
  "messages_unacknowledged": 1,
  "messages": 1,
  "consumers": 0
}
```

Management HTTP 404/403 là phản hồi HTTP của API quản trị; đừng nhầm với lỗi AMQP channel-level `404 NOT_FOUND`. Khi xem dữ liệu xác nhận, nhớ Management statistics được cập nhật theo chu kỳ; dùng cùng timestamp và đối chiếu log/DB thay vì một ảnh dashboard.

### 12.4 Ứng dụng cần metric gì?

| Metric | Tại sao quan trọng? |
|---|---|
| `consumer_processing_duration_seconds` | Đo thời gian từ nhận delivery đến commit, xác định handler chậm. |
| `consumer_commit_success_total` | Số transaction nghiệp vụ commit thành công, khác số ACK broker thấy. |
| `consumer_duplicate_event_total` | Số redelivery/duplicate publish được inbox dedupe. |
| `consumer_ack_attempt_total` | Số lần ứng dụng gọi ACK; **không** đồng nghĩa broker chắc chắn nhận. |
| `consumer_ack_failure_total` | Lỗi client/channel khi ACK, dùng điều tra closed channel. |
| `consumer_redelivery_total` | Lần nhận có redelivered flag; không thay cho duplicate count theo event ID. |
| `consumer_unacked_current` | Message đang in-flight chưa ACK theo broker. |
| `consumer_db_tx_rollback_total` | DB rollback / deadlock / timeout khiến chưa thể ACK. |
| `consumer_poison_reject_total` | Message bị reject vì schema/business invalid. |
| `consumer_dlq_depth` | Hàng đợi xử lý lỗi chưa được giải quyết. |
| `consumer_oldest_pending_age_seconds` | Thời gian tác vụ chờ lâu nhất, liên quan SLA. |

Nếu consumer gọi dịch vụ ngoài qua outbox, đo thêm `outbox_pending_total`, `outbox_oldest_pending_age_seconds`, `external_unknown_outcome_total` và `needs_review_total`. **Queue trống không chứng minh workflow downstream đã hoàn tất.**

### 12.5 Log nào đủ để đối soát?

Ghi log/traces với `eventId`, `handlerName`, `messageId` (nếu theo contract), vhost, queue, transaction outcome, start/commit time, delivery redelivered flag, ACK attempted, channel shutdown code và retry reason.

**Không** log raw payload chứa dữ liệu nhạy cảm, số thẻ, password hoặc authorization header. Tránh dùng event IDs độ đa dạng cao làm Prometheus label; có thể dùng structured logs và trace với retention/phân quyền phù hợp.

## 13. Chẩn đoán và xử lý các tình huống khó

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý đúng |
|---|---|---|
| DB đã có job nhưng queue lại giao cùng event | ACK không đến broker sau COMMIT; consumer/channel chết. | Inbox/dedupe theo event ID, không tạo job mới; ACK delivery mới. |
| Job bị mất dù queue không còn message | ACK quá sớm, autoAck=true hoặc ứng dụng ACK trước COMMIT. | Sửa ACK order, khôi phục từ nguồn bền vững/outbox/audit nếu có. |
| Unacked cao kéo dài | DB/API chậm, handler bị kẹt, chưa gọi ACK/NACK, prefetch lớn. | Đo transaction duration, thread pool, DB locks, prefetch và ack timeout. |
| Ready tăng nhanh, Unacked thấp | Consumer không chạy hoặc throughput thấp. | Kiểm tra consumer subscriptions, queue/vhost, deliver/ack rate và lỗi kết nối. |
| Unacked giảm, Ready tăng sau restart | Delivery chưa ACK được broker requeue. | Dự kiến redelivery; kiểm tra idempotency thay vì xem là lỗi broker. |
| ACK gây `406 PRECONDITION_FAILED` | ACK sai channel/tag, ACK tag đã xử lý hoặc xử lý đồng thời sai cách. | ACK đúng channel với `multiple=false`, kiểm soát callback/channel lifecycle. |
| Cùng `eventId` tạo hai job | Không có unique constraint hoặc marker và nghiệp vụ không cùng transaction. | Atomic inbox + business mutation, test concurrent race. |
| Cùng `eventId` nhưng payload mâu thuẫn | Producer tái sử dụng ID hoặc lỗi schema. | Contract collision/quarantine, alert và đối soát. |
| NACK requeue liên tục, CPU cao | Poison message hoặc DB down mà retry nóng. | Delayed retry, backoff/jitter, giới hạn lần thử và DLQ. |
| Consumer xử lý xong nhưng ACK vẫn timeout | Channel bị broker đóng do ack timeout; handler quá lâu. | Điều tra DB/API latency, prefetch, timeout và thiết kế durable handoff. |
| Message bị loại khỏi queue khi reject nhưng DLQ trống | DLX/binding không phù hợp hoặc dead-lettering không thành công. | Kiểm tra queue arguments/policy, quyền, target queue và broker logs. |
| Sau mạng chập chờn xuất hiện hai publish với cùng event ID | Publisher mất confirm và retry; không nhất thiết redelivered=true. | Publisher outbox + confirms, consumer unique event ID. |
| Consumer retry API thanh toán và bị tính tiền hai lần | External timeout outcome unknown; retry với key khác hoặc provider không idempotent. | Stable idempotency key, query trạng thái, reconciliation/saga. |
| Quorum queue có message poison bị loại sau nhiều lần giao | Delivery limit theo policy/phiên bản. | Kiểm tra delivery count, DLX và điều kiện replay đúng. |
| Queue Ready=0, business workflow còn nhiều việc | Consumer đã ACK sau durable handoff vào outbox. | Theo dõi outbox PENDING, oldest age, worker và external results. |

### 13.1 Không phân loại mọi lỗi sau COMMIT thành “cần NACK”

Khi `COMMIT` đã thành công mà `basicAck` ném exception vì channel mất, **không** được mặc định rollback DB: transaction đã commit độc lập. Trạng thái cần thiết là “business done, broker delivery outcome unknown”. Nếu broker redeliver thì inbox xác minh event đã xử lý và ACK trên **channel mới**, không cố gửi lại tag cũ.

Với một callback khác đang xử lý message trên cùng channel, đóng channel để “làm sạch trạng thái” có thể requeue **nhiều** delivery in-flight khác. Phải tính tải redelivery và chọn cơ chế quản lý channel có kiểm soát.

### 13.2 Khi lỗi xảy ra ngay lúc DB COMMIT

Một client DB báo connection reset có thể không biết DB đã xử lý COMMIT hay chưa. Trong tình huống đó, consumer cần đọc **kết quả bền vững từ DB** theo event ID/operation ID trước khi lặp tác dụng phụ không idempotent. Dùng unique constraint để bảo vệ concurrent retries, thay vì đơn giản coi mọi `SQLException` là rollback chắc chắn.

Với lab H2, phương thức `commitOnce` minh họa giao dịch đã biết kết quả. Với hệ thống thật, xử lý outcome không chắc chắn ở database layer cũng phải là một phần của thiết kế retry.

### 13.3 Consumer mới có thể chạy song song với worker cũ

Một kịch bản khó hơn restart tuần tự:

1. Worker A đã nhận M, đang gọi database và chậm.
2. Broker timeout ACK/đóng channel A, requeue M.
3. Worker B nhận M và bắt đầu transaction.
4. A **vẫn tiếp tục chạy** dù channel đã đóng, cả A và B cùng cố commit theo `eventId`.

Nếu `SELECT not exists` rồi insert thiếu unique constraint, hai worker có thể tạo duplicate. Nếu có unique constraint + transaction atomic, chỉ một worker commit marker/business effect; worker còn lại xử lý conflict/đọc kết quả đã commit. **Idempotency phải an toàn trước concurrency**, không chỉ “mỗi lần chạy một consumer”.

### 13.4 Retry cũng cần chính sách cho lỗi đã phân loại

- **Lỗi dữ liệu vĩnh viễn** (`schemaVersion` không hỗ trợ, payload sai): reject/quarantine với DLX đã kiểm tra.
- **Lỗi DB tạm thời** (deadlock, timeout, overload): retry **có backoff** và giới hạn, không để queue quay vòng liên tục.
- **Kết quả commit chưa chắc chắn**: query inbox/business DB bằng key ổn định trước khi thử lại.
- **Broker connection/channel lỗi**: phục hồi lifecycle, không dùng lại channel đã đóng và không ACK trên tag cũ.
- **External API unknown**: query status hoặc retry với **cùng idempotency key**, không tạo operation mới.

Không khẳng định “mọi failure đều NACK requeue=true”. Có khi cần tạm dừng consumer, chuyển vào delayed retry, quarantine hoặc thực hiện đối soát thủ công tùy nghiệp vụ.

## 14. Checklist thiết kế và kiểm thử trước production

### 14.1 Checklist xử lý nghiệp vụ

- [ ] Định nghĩa chính xác điều kiện *business completed* hoặc *durably handed off*.
- [ ] Consumer dùng acknowledgement mode phù hợp, không vô tình để `autoAck=true`.
- [ ] ACK chỉ được gửi **sau** khi transaction/điểm bàn giao bền vững thành công.
- [ ] Không có nhánh thành công `return` sớm làm quên ACK/NACK vô thời hạn.
- [ ] Có khóa `eventId`/operation ID ổn định qua publish retries và consumer redelivery.
- [ ] `processed_events` và side effect local được ghi **cùng transaction**.
- [ ] Có unique constraint/atomic claim để an toàn khi hai consumer xử lý đồng thời.
- [ ] Payload cùng ID nhưng khác ý nghĩa được phát hiện/quarantine.
- [ ] ACK đúng delivery tag trên chính channel nhận; `multiple=false` khi xử lý không theo thứ tự.
- [ ] Lỗi sau commit **không** làm rollback logic nghiệp vụ một cách giả tạo.
- [ ] Không dựa vào `redelivered` flag làm phương tiện dedupe duy nhất.

### 14.2 Checklist RabbitMQ và môi trường

- [ ] Queue/exchange/binding thuộc đúng vhost, loại queue và routing key theo contract.
- [ ] Producer bật publisher confirms và có chính sách cho mandatory returns khi cần.
- [ ] Consumer prefetch/concurrency đo theo throughput và database capacity.
- [ ] Consumer acknowledgement timeout phù hợp thời gian xử lý thực.
- [ ] Connection/channel shutdown có logging và recovery rõ ràng, không retry ACK trên channel cũ.
- [ ] Queue durable và persistence/quorum phù hợp mức độ bền vững cần có, không nhầm với exactly-once.
- [ ] Retry/DLX/DLQ/policy đúng, có độ trễ và giới hạn poison message, có quy trình redrive.
- [ ] Monitoring Ready, Unacked, redelivery, duplicate event, transaction success, DB rollback và backlog outbox.
- [ ] Graceful shutdown đợi công việc đang xử lý tới hạn hợp lý, nhưng crash đột ngột vẫn an toàn.
- [ ] Secret manager, TLS/permissions theo vhost và retention cho logs/DLQ, không để PII lộ trong event IDs.
- [ ] Có fault injection test **sau commit trước ACK** và **đang commit thì mất connection** trên môi trường staging.

### 14.3 Kiểm thử fault injection theo ma trận

| Điểm tiêm lỗi | Kết quả đúng cần thấy |
|---|---|
| Trước DB BEGIN | Message chưa ACK được giao lại; không có side effect. |
| Sau insert inbox nhưng trước COMMIT | Transaction rollback toàn bộ; không có marker sai “đã xử lý”. |
| Ngay trước DB COMMIT khi connection tới DB mất | Outcome có thể unknown; đọc lại theo event ID rồi retry an toàn. |
| Sau DB COMMIT, trước ACK | Redelivery có thể xảy ra nhưng business side effect **không lặp**. |
| Sau `basicAck` trả về nhưng trước khi broker xử lý frame | Có thể redelivery; consumer tiếp tục idempotent. |
| Hai consumer cùng xử lý một ID | Chỉ một transaction tạo effect; concurrent unique conflict được xử lý. |
| Message sai schema | Vào DLQ/quarantine hoặc kết quả phân loại lỗi theo policy, không hot-loop. |
| Downstream HTTP timeout sau side effect | Retry same idempotency key/status query, không thực hiện side effect thứ hai. |
| Quorum queue leader failover trong khi nhiều Unacked | Recovery/redelivery có thể xảy ra, không phát sinh duplicate effect. |

Mỗi test cần ghi **event ID, queue state, commit state, ACK attempt, redelivery count, business row count**. Chỉ đánh dấu PASS khi có bằng chứng từ cả RabbitMQ **và** database, không chỉ từ một số liệu UI.

## 15. Bài tập thực hành

### Bài tập A — Chọn đúng điểm ACK

Cho đoạn code sau:

```java
Delivery delivery = ...;
channel.basicAck(deliveryTag, false);
jdbcTemplate.update("INSERT INTO fulfillment_jobs (...) VALUES (...)");
```

1. Chỉ ra cửa sổ mất nghiệp vụ.
2. Sắp xếp lại thứ tự.
3. Giải thích vì sao đổi thứ tự thôi vẫn chưa ngăn duplicate.
4. Thêm thiết kế inbox + unique key + transaction.

**PASS:** trả lời ACK sau commit và có idempotency.

### Bài tập B — Đóng channel ngay sau COMMIT

1. `setup` và publish `evt-homework-001`.
2. Chạy `receive-noack`.
3. Quan sát H2 có job nhưng message được requeue.
4. Chạy `receive-ack`.
5. Chứng minh không tạo job thứ hai và ACK delivery mới.

**PASS:** phân biệt “message được giao hai lần” với “nghiệp vụ được thực hiện hai lần”.

### Bài tập C — Giữ Unacked rồi mô phỏng crash

1. Publish `evt-homework-002`.
2. Chạy `receive-hold`, đợi `DB COMMIT complete`.
3. Dùng Management UI hoặc CLI xác nhận `Unacked=1`.
4. Đóng process bằng Ctrl+C trước Enter.
5. Quan sát broker requeue/redeliver và H2 không thêm job trùng.

**PASS:** kết luận đúng cửa sổ COMMIT → ACK và cơ chế redelivery.

### Bài tập D — Lỗi trước COMMIT

1. Publish `evt-homework-003` với ID mới.
2. Chạy `receive-rollback`.
3. Xác minh không có marker/job mới cho ID đó.
4. Chạy `receive-ack` và quan sát một job mới được commit.
5. So sánh kết quả với bài B.

**PASS:** hiểu rollback trước commit và commit xong chưa ACK là hai trạng thái độc lập.

### Bài tập E — Race của hai consumer

Giả sử worker A và B cùng nhận các bản sao của event `evt-race-001`. Cả hai thấy chưa có `processed_events` ở thời điểm bắt đầu.

Hãy mô tả:

- Vì sao `SELECT` rồi `INSERT` không có unique constraint không đủ.
- Transaction nào thắng với `PRIMARY KEY(handler_name,event_id)`.
- Worker thua xử lý conflict và quyết định ACK như thế nào.
- Cách đối chiếu nếu có cùng ID nhưng payload không khớp.
- Cách kiểm thử bằng integration test song song trên database dùng chung.

**PASS:** hiểu nguyên tắc atomic uniqueness và không ACK trước khi biết transaction/dedupe outcome.

### Bài tập F — External service và ranh giới ACK

Consumer phải tạo shipment qua API, provider có idempotency key và có thể trả HTTP timeout sau khi đã tạo shipment.

Hãy so sánh:

1. Gọi HTTP đồng bộ trước ACK, dùng key ổn định và status query.
2. Commit inbox + outbox intent trước ACK, worker xử lý HTTP ở bước riêng.
3. Sai lầm ACK sau `executor.submit` nhưng trước khi lưu bền vững.

**PASS:** chỉ ra được timeout là *unknown outcome*, chọn được điểm ACK theo durable responsibility, không hứa exactly-once vô điều kiện.

### Biên bản thực hành mẫu

```text
Ngày giờ:
RabbitMQ broker/version/vhost:
Exchange, queue và queue type:
Handler name:
Event ID / order ID:
Consumer mode: basic.get / basic.consume / Spring MANUAL
Prefetch / consumer count:
Trước nhận: Ready=..., Unacked=..., Total=...
Sau DB COMMIT, trước ACK:
  DB processed_events row=...
  DB business_jobs row=...
  RabbitMQ Ready/Unacked/Total=...
Hành động fault injection:
  rollback / close without ack / Ctrl+C before ACK / normal ACK
Sau recovery:
  Có redelivery?: ...
  Delivery tag mới:
  DB business_jobs tăng thêm bao nhiêu?:
  Có duplicate event được phát hiện?: ...
  ACK attempt/result:
DLQ/Retry status (nếu có):
Log broker/consumer/DB và ảnh số liệu:
Kết luận PASS/FAIL:
```

## 16. Tự kiểm tra kiến thức

1. Vì sao consumer ACK và DB COMMIT không phải một giao dịch nguyên tử mặc định?
2. Điểm nào tạo nguy cơ **mất việc**: ACK trước COMMIT hay COMMIT trước ACK?
3. COMMIT trước ACK tạo nguy cơ nào khi connection chết?
4. Có thể tin `basicAck` vừa trả về thì broker chắc chắn đã nhận ACK không?
5. Nếu DB đã commit nhưng broker redeliver, consumer nên làm gì?
6. Delivery tag có thể dùng thay event ID làm khóa idempotency không?
7. Vì sao phải có unique constraint hoặc atomic insert trong inbox?
8. Tại sao marker inbox và cập nhật nghiệp vụ phải cùng transaction?
9. Khi hai worker đồng thời xử lý một event ID, điểm nào bảo vệ không tạo job trùng?
10. Cờ `redelivered=false` có chứng minh đây là sự kiện nghiệp vụ mới không?
11. Publisher confirm ACK có nghĩa consumer đã commit nghiệp vụ chưa?
12. Nếu publisher retry sau confirm timeout, consumer có thể nhận duplicate nào?
13. Vì sao không dùng `basicAck(tag,true)` khi nhiều delivery trước chưa hoàn tất?
14. Nếu ACK sai channel/tag, broker có thể phản hồi gì?
15. Nếu DB báo mất connection trong lúc COMMIT, có thể chắc chắn rollback không?
16. `basicNack(tag,false,true)` liên tục gây vấn đề gì?
17. AutoAck Java Client có thích hợp cho payment/fulfillment work queue không?
18. Spring `AcknowledgeMode.AUTO` có giống Java Client `autoAck=true` không?
19. Consumer bị ack timeout nhưng worker cũ vẫn đang chạy có thể gây race gì?
20. Quorum queue có tự loại bỏ khả năng duplicate business effect không?
21. Trong kịch bản external HTTP timeout, vì sao idempotency key phải giữ nguyên?
22. Có thể ACK trước khi gọi HTTP bên ngoài khi nào?
23. RabbitMQ `Total=0` có chứng minh external outbox đã DONE không?
24. Vì sao `basic.get` có thể làm Unacked=1 trong khi Consumers=0?
25. Những loại bằng chứng cần lưu khi kiểm thử cửa sổ COMMIT → ACK?

**Đáp án gợi ý:** (1) Hai hệ thống commit độc lập. (2) ACK trước COMMIT. (3) Redelivery sau khi nghiệp vụ đã commit. (4) Không, ACK consumer là thao tác bất đồng bộ không có ack-of-ack riêng. (5) Tra inbox, không lặp side effect, ACK tag của delivery mới. (6) Không, tag chỉ thuộc channel. (7) Chống race của nhiều consumer. (8) Nếu commit marker riêng, có thể đánh dấu done sai khi business rollback. (9) Unique constraint + transaction. (10) Không, publisher có thể publish duplicate độc lập. (11) Không. (12) Hai publish có cùng event ID. (13) Có thể ACK cả message chưa commit. (14) `406 PRECONDITION_FAILED` và đóng channel. (15) Không luôn; cần đối soát theo ID. (16) Hot redelivery loop. (17) Không, trừ workload chấp nhận mất. (18) Không, Spring AUTO ACK sau listener thành công theo cấu hình. (19) Hai worker cùng commit một event. (20) Không. (21) Tránh provider tạo effect lần hai khi response lần đầu mất. (22) Sau khi commit durable inbox/outbox intent để worker khác tiếp tục. (23) Không. (24) `basic.get` không tạo consumer subscription. (25) Event ID, DB state, queue Ready/Unacked, ACK attempt, redelivery, job count, logs.

## 17. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual ACK, auto-ack, delivery tag, negative acknowledgements và publisher confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — channel/connection failure, recovery và khả năng redelivery.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basic.consume`, `basic.get`, `basicAck` và shutdown behavior.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — giới hạn delivery in-flight/Unacked.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — consumer lifecycle và acknowledgement timeout.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — reject/NACK không requeue và dead-letter policy.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limit và khả năng phục hồi.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue state, consumers và rates.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener acknowledgement modes, container lifecycle, Spring transaction và error handlers.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — idempotent message processing, processed message IDs và transaction.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — lưu intent bền vững trong transaction và xử lý duplicate ở bước relay.

> **Ghi nhớ:** **ACK trước COMMIT có thể làm mất nghiệp vụ; COMMIT trước ACK có thể dẫn tới redelivery nhưng có thể xử lý an toàn bằng idempotency.** Đừng xem việc gửi `basicAck` là bằng chứng broker chắc chắn đã nhận; dùng **unique event ID + transaction inbox/business + ACK đúng channel sau commit**. Với side effect ngoài database, thêm **idempotency key, transactional outbox/saga và đối soát**. Đây là cách biến cửa sổ lỗi không tránh khỏi thành một tình huống có thể phục hồi, thay vì đánh cược vào việc mạng và process luôn hoạt động hoàn hảo.






