# Vì sao không thể suy ra exactly-once nghiệp vụ chỉ từ acknowledgement trong RabbitMQ

## 1. Mở đầu: nhận một lần không đồng nghĩa thực hiện đúng một lần

Một hệ thống thương mại điện tử gửi lệnh `CapturePayment` qua RabbitMQ. Consumer nhận lệnh, gọi dịch vụ thanh toán, cập nhật cơ sở dữ liệu, rồi gửi `basic.ack` cho broker. Trên môi trường thử nghiệm mọi việc có vẻ ổn: một message dẫn đến một lần ghi nhận thanh toán.

Nhưng hãy xét hai thời điểm khác nhau:

1. Consumer đã **ghi nhận thanh toán thành công** rồi bị mất kết nối trước khi broker nhận ack. RabbitMQ có thể giao lại message. Consumer mới có thể **thu tiền lần hai** nếu xử lý vô điều kiện.
2. Consumer gửi ack **trước khi** cập nhật cơ sở dữ liệu; sau đó process crash. Broker đã loại message khỏi queue nhưng thanh toán chưa hoàn tất. Công việc **bị mất**.

Cả hai đều có thể xảy ra mặc dù ứng dụng “có dùng acknowledgement”. Đó là lý do **không thể suy ra exactly-once ở mức nghiệp vụ chỉ từ publisher confirm hay consumer acknowledgement**.

Trong mô-đun RabbitMQ này, chúng ta đã có các thành phần exchange, queue, binding, routing; Java Client và Spring AMQP; publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải và bảo mật. Bài thuộc chương **Bảo đảm giao nhận**: nối những thành phần đó thành một mô hình đúng về **phạm vi và giới hạn của delivery guarantees**.

### Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt **message delivery**, **broker-accepted publish**, **consumer ack** và **business effect committed**.
- Giải thích đúng `at-most-once`, `at-least-once` và `exactly-once` với **phạm vi xác định**.
- Chỉ ra những failure windows tạo **mất công việc** hoặc **tác dụng phụ lặp** dù đã cấu hình ack/confirm.
- Thiết kế consumer **idempotent** bằng transaction và inbox/unique constraint.
- Hiểu vai trò của **transactional outbox**, idempotency key ở API ngoài, retry/DLQ và kiểm chứng trạng thái.
- Viết ví dụ RabbitMQ Java Client, Spring AMQP và bài lab mô phỏng lỗi có thể tái hiện.

## 2. Có ít nhất ba loại “thành công” khác nhau

Xem đường đi của một message:

```mermaid
sequenceDiagram
    autonumber
    participant APP as Order service
    participant MQ as RabbitMQ
    participant WORKER as Billing consumer
    participant DB as Business database
    APP->>MQ: basic.publish(eventId=evt-9001)
    MQ-->>APP: Publisher confirm ACK
    Note over APP,MQ: Broker đã xử lý publish theo cơ chế confirms
    MQ->>WORKER: basic.deliver(message, deliveryTag=17)
    WORKER->>DB: Transaction nghiệp vụ
    DB-->>WORKER: COMMIT thành công
    Note over WORKER,DB: Business effect đã commit
    WORKER-->>MQ: Consumer basic.ack(tag=17)
    Note over MQ: Broker xử lý ack và hoàn tất delivery
```

| Tín hiệu | Ai gửi cho ai? | Nó chứng minh điều gì? | Nó **không** chứng minh điều gì? |
|---|---|---|---|
| Lời gọi `basicPublish` trả về | Java client method | Client đã thực hiện thao tác gửi theo API | Broker chắc chắn đã ghi nhận; có queue đúng; consumer đã xử lý |
| **Publisher confirm ACK** | Broker → publisher | Broker xác nhận lần publish theo semantics của queue/exchange | Consumer đã nhận hoặc commit; message không thể bị xử lý trùng |
| `basic.return` với `mandatory=true` | Broker → publisher | Message không thể được định tuyến tới queue nào trong đường routing áp dụng | Tình trạng consumer/DB; mọi lỗi route tới **sai queue** |
| `basic.deliver` | Broker → consumer | Broker đã giao một delivery | Công việc đã hoàn thành; side effect không lặp |
| **Consumer `basic.ack`** | Consumer → broker | Consumer báo delivery đã xử lý theo hợp đồng của ứng dụng; broker có thể loại message khi nhận được | Consumer thực sự commit hay không; broker đã nhận ack nếu mạng đứt giữa đường |
| **Database COMMIT** | Cơ sở dữ liệu | Các thay đổi trong transaction DB đã commit | RabbitMQ đã nhận consumer ack; API ngoài cũng đã hoàn tất |

**Hai loại ACK của RabbitMQ không liên quan trực tiếp:** publisher confirm ACK thuộc **lần publish trên channel gửi**; consumer ack thuộc **delivery trên channel nhận**. Chúng có delivery tag/sequence number khác phạm vi, không thể dùng thay cho nhau.

### 2.1. Ack là sự kiện giao thức, không phải bằng chứng kiểm toán nghiệp vụ

RabbitMQ không tự đọc bảng `payments` hoặc gọi hệ thống ngân hàng để biết một giao dịch đã hoàn tất. Broker chỉ biết consumer đã gửi `basic.ack` cho delivery tag cụ thể, hoặc chưa có ack.

Consumer có thể:

- Ack **sai thời điểm**, trước khi commit.
- Ack sau khi log “success” nhưng trước khi ghi dữ liệu bền vững.
- Commit thành công rồi mất kết nối trước khi ack tới broker.
- Nhận lại cùng **business event** dưới dạng một **publish mới** do producer retry.

Vì vậy, câu hỏi “RabbitMQ có bảo đảm exactly-once không?” chưa đủ chính xác. Phải hỏi **exactly-once đối với cái gì**: frame delivery, bản ghi sự kiện, phép cộng số dư, lệnh gọi payment API, email được gửi, hay trạng thái cuối của một đơn hàng?

## 3. Ba mức bảo đảm giao nhận và phạm vi của chúng

### 3.1. At-most-once: có thể mất, không chủ động giao lại

Trong mô hình **at-most-once delivery**, mỗi message được giao nhiều nhất một lần theo phạm vi xét đến, nhưng có thể **không được giao/xử lý** khi xảy ra lỗi. Ví dụ dùng `autoAck=true` hoặc ack trước khi xử lý: broker không giữ quyền giao lại nếu ứng dụng chết sau khi message đã được coi là hoàn tất.

```text
Broker deliver → được coi là đã ack
Consumer crash → tác vụ chưa xong → broker không tự redeliver
```

At-most-once có thể phù hợp với một số telemetry hoặc thông tin có thể bỏ qua, nhưng không mặc nhiên phù hợp cho thanh toán, tồn kho hoặc nhiệm vụ không được mất.

### 3.2. At-least-once: cố gắng không mất nhưng có thể lặp

Với **manual acknowledgement**, publisher confirms, durable queue/persistent messages hoặc quorum queue phù hợp, broker có thể giao lại message khi consumer chưa ack và connection/channel đóng. Lúc đó mục tiêu thực tế thường là **at-least-once delivery** trong những điều kiện của hạ tầng và chính sách lưu trữ.

```text
Deliver → xử lý → connection lỗi trước broker ACK
           ↓
           Requeue/redeliver → xử lý lại → ACK
```

Đây không phải lời hứa tuyệt đối trong mọi sự cố. Nếu queue bị purge/xóa, TTL/overflow loại message, người vận hành cấu hình DLX sai, hoặc không có durability cần thiết, dữ liệu vẫn có thể mất. Quorum replication cải thiện độ bền/khả dụng khi còn majority nhưng không biến consumer nghiệp vụ thành exactly-once.

### 3.3. Exactly-once: phải nói rõ ranh giới

Một yêu cầu nghiệp vụ như “**mỗi `paymentOperationId` chỉ được thu tiền thành công một lần**” có thể được thiết kế bằng **idempotency + transaction + reconciliation**. Điều đó **không có nghĩa** RabbitMQ chỉ giao đúng một delivery duy nhất.

| Phát biểu | Có thể kỳ vọng từ ack đơn thuần? | Cách diễn đạt/thiết kế đúng |
|---|---|---|
| “Consumer chỉ nhận một delivery” | **Không** với manual ack và lỗi kết nối | Có thể redeliver; thiết kế at-least-once |
| “Publisher confirm ACK thì business đã chạy xong” | **Không** | Confirm chỉ chứng minh broker xử lý publish; business cần trạng thái/ack riêng |
| “Mỗi event ID chỉ thay đổi một dòng DB đúng một lần” | **Không** | Transactional inbox với unique key và commit chung side effect |
| “Mỗi đơn được tính tiền đúng một lần qua API bên ngoài” | **Không** | Payment provider idempotency key + state machine + đối soát |
| “Consumer A và B không bao giờ nhận hai bản có cùng event ID” | **Không** | Broker có thể giao lại hoặc producer publish trùng; consumer phải dedup |
| “Kết quả cuối cùng của nghiệp vụ idempotent” | **Có thể thiết kế đạt trong phạm vi** | Xác định key, transaction boundaries, storage, retention và failure handling |

**Không đồng nhất exactly-once delivery với exactly-once effect.** Nhiều hệ thống thực tế cho phép **delivery nhiều lần** nhưng làm cho **tác dụng phụ nghiệp vụ được áp dụng một lần**.

### 3.4. Vì sao chữ “exactly” phải có định nghĩa vận hành?

Trước khi cam kết một bảo đảm, phải làm rõ:

1. **Đơn vị dedup:** `eventId`, `tenantId + eventId`, `paymentOperationId`, hay `orderId + transition`?
2. **Ranh giới tác dụng phụ:** một DB, nhiều DB, ví điện tử, gửi email, hệ thống đối tác?
3. **Thời hạn lưu trạng thái:** bản ghi idempotency giữ trong bao lâu, có thể nhận sự kiện cũ sau thời hạn ấy không?
4. **Tác dụng phụ lặp có chấp nhận được?** Set `status=PAID` hai lần khác với trừ tiền hai lần.
5. **Cách phục hồi:** timeout API ngoài được đối soát theo ID nào, có retry an toàn không?

Không có câu trả lời cho các câu hỏi đó thì một claim “exactly-once” chỉ là mô tả mơ hồ.

## 4. Phân tích cửa sổ lỗi quanh commit và consumer ACK

Giả sử một message `evt-9001` đã được broker giao tới consumer với manual ack:

```text
T0  Broker giao message → Unacked
T1  Consumer bắt đầu transaction nghiệp vụ
T2  Business database COMMIT
T3  Consumer gửi basic.ack(deliveryTag)
T4  RabbitMQ nhận và áp dụng basic.ack
```

### 4.1. Bảng sự cố

| Điểm lỗi | Business DB đã commit? | Ack đã tới broker? | Broker có thể giao lại? | Rủi ro nếu thiếu idempotency |
|---|---|---|---|---|
| Sau T0, trước T1 | Chưa | Chưa | Có | Thường là lặp attempt, tăng thời gian xử lý |
| Trong transaction, trước T2 | Chưa, nếu rollback đúng | Chưa | Có | Side effect bên ngoài transaction có thể đã xảy ra |
| **Sau T2, trước T3** | **Có** | Chưa | **Có** | **Double effect** |
| **Sau khi gọi ack T3 nhưng trước T4** | Có | **Không chắc** | **Có thể** | **Double effect** |
| Sau T4 | Có | Có | Không do chính delivery đã ack | Publisher retry/new publish vẫn có thể trùng |
| **Ack trước T2** (thiết kế sai) | Chưa | Có thể đã có | Có thể **không** | **Mất công việc** |

Một `basic.ack` từ consumer là thao tác **một chiều**, không có “ack-of-ack” mà client có thể dùng để chắc chắn frame đã được broker xử lý trước khi connection đứt.

### 4.2. Crash sau commit nhưng trước ack

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as DB
    participant B as Consumer B
    Q->>A: Deliver evt-9001, tag=7
    A->>DB: COMMIT paymentRecorded=true
    DB-->>A: OK
    A-xQ: Mất connection trước khi broker nhận ACK
    Note over Q: Delivery vẫn chưa được ACK
    Q->>B: Redeliver evt-9001, tag=12
    B->>DB: Kiểm tra inbox / idempotency
    DB-->>B: Event đã commit, bỏ qua side effect
    B-->>Q: ACK delivery mới, tag=12
```

**Nhận xét:** RabbitMQ đang làm đúng trách nhiệm của queue khi giao lại delivery chưa được xác nhận. Chính consumer cần biết lần trước nghiệp vụ đã hoàn tất hay chưa.

### 4.3. Crash sau ack nhưng trước commit

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as DB
    Q->>A: Deliver evt-9001
    A-->>Q: basic.ack
    Note over Q: Broker loại message khỏi queue
    A->>DB: Bắt đầu transaction
    A-xDB: Consumer crash trước COMMIT
    Note over DB: Không có business effect
    Note over Q: Không còn delivery chưa ACK để giao lại
```

**Nhận xét:** ack sớm có thể làm mất công việc ngay cả khi queue là durable hoặc quorum. Broker **không biết** nghiệp vụ chưa hoàn tất để tự phục hồi.

### 4.4. Ack mất ngay trên đường truyền

Consumer gọi:

```java
businessRepository.commit();
channel.basicAck(tag, false);
```

Lời gọi `basicAck` trả về nhưng TCP connection đứt ngay sau đó. Broker **có thể đã nhận hoặc chưa nhận** frame. Ứng dụng không thể dựa vào kết quả lời gọi client để quyết định “đảm bảo không redelivery”.

Vì vậy, quy tắc thiết kế hợp lý là **commit trước, ack sau, có idempotency**. Nó chấp nhận khả năng delivery lặp để tránh mất business work.

## 5. Một số anti-pattern tạo cảm giác “exactly-once” giả

### 5.1. Ack ngay sau khi nhận

```java
channel.basicConsume(
    "payments.commands.q",
    true, // autoAck=true
    (consumerTag, delivery) -> capturePayment(delivery.getBody()),
    consumerTag -> { }
);
```

Với `autoAck=true`, broker **không chờ** kết quả `capturePayment`. Nếu process crash, message có thể đã được coi là xử lý xong trong khi payment chưa được gọi hoặc chưa commit. Đây là lựa chọn có thể làm **mất công việc**, không phải cách làm exactly-once.

### 5.2. Ack sau khi chỉ enqueue vào RAM

```java
workExecutor.submit(() -> capturePayment(payload));
channel.basicAck(deliveryTag, false); // Nguy hiểm
```

Thao tác `submit` có thể chỉ đặt một `Runnable` vào hàng đợi trong heap. Crash sau ack làm cả delivery ở RabbitMQ lẫn work item trong RAM biến mất. Nếu muốn ack trước khi xử lý cuối, phải chứng minh rằng công việc đã được **bàn giao bền vững** sang một hệ thống khác có trách nhiệm phục hồi.

### 5.3. Ack sau khi `System.out.println("Success")`

Một câu log có thể được ghi ngay trước khi transaction thực sự commit, hoặc phản ánh trạng thái của một async future chưa hoàn tất. **Log không phải bằng chứng commit**. Chỉ ack khi persistence/remote outcome đã được xử lý theo đúng hợp đồng nghiệp vụ.

### 5.4. Dùng `redelivered` để quyết định bỏ qua message

```java
if (delivery.getEnvelope().isRedeliver()) {
    channel.basicAck(tag, false); // SAI: bỏ qua vô điều kiện
    return;
}
```

`redelivered=true` chỉ cho biết broker đánh dấu message **có khả năng từng được giao**, không cho biết lần trước đã commit hay chưa. Nếu consumer cũ crash trước commit, bỏ qua mọi redelivery sẽ **mất business work**.

Ngược lại, `redelivered=false` **không** chứng minh business event chưa từng xảy ra. Publisher có thể phát lại **một bản publish mới** với cùng `eventId` sau khi mất publisher confirm. Cả hai bản publish có thể lần đầu được broker giao với `redelivered=false`.

### 5.5. Dùng delivery tag để deduplicate

`deliveryTag` của consumer chỉ có ý nghĩa **trong channel nhận message**. Khi message được giao lại trên channel khác, tag thay đổi. Cơ sở dữ liệu inbox phải dùng `eventId` hoặc business operation key, không dùng tag.

```text
Lần giao 1: eventId=evt-9001, channel=A, tag=17
Lần giao 2: eventId=evt-9001, channel=B, tag=2
```

Delivery tags khác nhau nhưng **cùng business event**.

### 5.6. Quorum queue hoặc persistent message thay thế idempotency

Quorum queue giúp phục hồi trạng thái hàng đợi với replication/quorum khi còn majority. `deliveryMode=2` trên durable classic queue hỗ trợ lưu bền message. Nhưng **độ bền của message** và **độ chính xác của side effect nghiệp vụ** là hai chiều khác nhau.

Sau khi một message được ack hợp lệ, queue không biết database đã commit hay chưa. Ngược lại, nếu broker mất consumer ack, quorum queue vẫn có thể redeliver message dù transaction DB đã commit.

## 6. Publisher retry cũng tạo duplicate, không cần consumer crash

### 6.1. Mất publisher confirm

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as RabbitMQ
    participant C as Consumer
    P->>Q: Publish evt-9001
    Q->>Q: Queue nhận message
    Q--xP: Publisher confirm ACK bị mất do mạng
    Note over P: Timeout, không chắc broker đã nhận
    P->>Q: Retry evt-9001
    Q->>Q: Có thể lưu thêm một bản cùng eventId
    Q->>C: Deliver bản 1
    C->>C: Commit hoặc xử lý idempotent
    Q->>C: Deliver bản 2
    C->>C: Phát hiện duplicate theo eventId
```

Publisher confirm ACK nói broker đã xác nhận publish theo cơ chế queue/exchange, **không nói consumer đã chạy**. Khi confirm bị mất, producer không thể phân biệt “broker chưa nhận” với “broker đã nhận nhưng tín hiệu phản hồi thất lạc”.

Không được thiết kế:

```text
Timeout → tạo event ID mới → publish lại → chắc chắn exactly-once
```

Đúng hơn:

```text
Timeout → kết quả UNKNOWN → reconcile/retry có kiểm soát
          giữ nguyên business event ID, đổi publish attempt ID
          consumer dùng idempotency theo business event/operation
```

### 6.2. Mandatory returns không giải quyết business duplicates

`mandatory=true` và `basic.return` giúp phát hiện message **không route tới queue nào**. Một message không được return **chỉ nói đã có route trong phạm vi kiểm tra**, không chứng minh message được giao đúng consumer hoặc business chỉ xử lý một lần.

Ví dụ khi producer gửi tới queue đúng hai lần vì confirm timeout: **cả hai lần đều có route**, không có return, broker có thể ACK hai lần, và consumer vẫn phải dedup.

### 6.3. Cùng một event có hai nguồn lặp

| Nguồn duplicate | Tình huống | `redelivered` có đủ để nhận biết? |
|---|---|---|
| Consumer redelivery | Commit rồi mất consumer ack, broker giao lại bản đã publish | Có thể `true`; không chứng minh commit |
| Publisher retry | Broker đã nhận publish nhưng ACK mất, producer gửi bản thứ hai | **Không**: cả hai bản có thể `redelivered=false` |
| Operator replay DLQ | Người vận hành phát lại message | Không: có thể là lượt publish mới |
| Outbox dispatcher retry | Dispatcher chưa đánh dấu event sent rồi process restart | Không: vẫn có nhiều lượt publish |
| Phát event sai từ business service | Hai lệnh cùng operation nhưng hai event IDs khác nhau | Không: cần thêm **business operation key** hoặc state transition guard |

Một key tốt phụ thuộc vào điều gì được coi là một thao tác duy nhất. Ví dụ:

```text
messageId       = evt-9001         // ID một event
paymentOpId     = payop-7721       // ID thao tác thu tiền nghiệp vụ
publishAttempt  = attempt-abc123   // ID một lần gửi
deliveryTag     = 17               // ID tạm trên consumer channel
```

Không gộp tất cả các ID thành một khái niệm.

## 7. Vì sao RabbitMQ ACK và transaction DB không nguyên tử?

### 7.1. Hai hệ thống bền vững độc lập

Consumer tương tác với:

1. **RabbitMQ** qua AMQP channel để nhận delivery và ack.
2. **Cơ sở dữ liệu nghiệp vụ** qua connection/transaction khác để commit.

Ngay cả khi cả hai đều đáng tin cậy riêng rẽ, không có một thao tác `COMMIT` duy nhất mặc định điều phối **cả transaction DB và consumer ack** trong RabbitMQ.

Giả sử:

```text
BEGIN DB TRANSACTION
UPDATE orders SET status = 'PAID'
COMMIT DB                 <-- thành công
basic.ack                 <-- connection có thể mất trước khi broker nhận
```

Hoán đổi thứ tự:

```text
basic.ack                 <-- broker có thể loại message
BEGIN DB TRANSACTION
UPDATE orders SET status = 'PAID'
process crash             <-- DB rollback, không còn message
```

**Không có thứ tự đơn giản nào loại bỏ cả hai loại sự cố.** Cần thay đổi tính chất của business effect để một delivery lặp **không làm thêm tác dụng phụ**.

### 7.2. `channel.txSelect()` có giải quyết không?

RabbitMQ AMQP transactions có phạm vi thao tác trên channel/broker và không phải **distributed two-phase commit** với PostgreSQL, MySQL hoặc payment API. Dùng `channel.txCommit()` không biến `DB COMMIT` và `consumer basic.ack` thành một transaction liên hệ với nhau.

Spring `@Transactional` mặc định cũng chỉ điều khiển transaction của resource do transaction manager quản lý. Nếu service method có `@Transactional` với DB, điều đó **không đồng nghĩa** broker ack trở thành một phần của cùng transaction nguyên tử. Một số cơ chế Spring AMQP có transaction/channel synchronization và best-effort one-phase patterns, nhưng vẫn phải hiểu cửa sổ lỗi và không tự nâng chúng thành end-to-end exactly-once.

### 7.3. “Exactly-once processing” ở hệ thống khác có áp dụng y nguyên không?

Một số công nghệ streaming đưa ra guarantees “exactly-once” **trong phạm vi** xử lý và ghi ra những resource được quản lý giao dịch chung hoặc kết hợp dedup. Không thể suy từ quảng cáo đó rằng **mọi API ngoài** như thu tiền, gửi email, hệ thống đối tác đều trở thành giao dịch nguyên tử.

Đối với RabbitMQ + DB + HTTP API, hãy ghi chính xác yêu cầu như:

> Với mỗi `paymentOperationId`, trạng thái thanh toán trong DB chỉ được chuyển sang `CAPTURED` tối đa một lần, dù event được giao lại hoặc publisher gửi trùng. Gọi payment provider phải sử dụng cùng idempotency key và có quy trình đối soát cho kết quả chưa rõ.

Đây là mục tiêu kiểm thử và vận hành được, khác với phát biểu không có phạm vi “RabbitMQ xử lý exactly-once”.

## 8. Nguyên tắc thiết kế: idempotency và khóa dedup đúng

### 8.1. Idempotent effect là gì?

Về mặt trực giác, phép xử lý `f` là idempotent nếu áp dụng hai lần cho cùng yêu cầu không thay đổi kết quả cuối so với một lần:

```text
f(f(state, operationId), operationId) == f(state, operationId)
```

Ví dụ:

- **Tương đối dễ idempotent:** “đặt `order.payment_status = PAID` nếu cùng operation đã được xác nhận”.
- **Không idempotent nếu thực hiện mù:** “`balance = balance - 100`” hoặc “`invoice_count = invoice_count + 1`” mỗi khi có delivery.
- **Có thể idempotent với khóa:** “tạo một `payment_attempt` có unique `paymentOperationId`, ghi nhận trạng thái một lần, không gọi lại side effect khi đã hoàn tất”.

**Idempotency không chỉ là bỏ qua mọi message có cùng `orderId`.** Một đơn có thể có nhiều event hợp lệ: tạo đơn, thanh toán, hủy, hoàn tiền. Khóa quá rộng sẽ làm mất các thao tác hợp lệ.

### 8.2. Chọn phạm vi unique key

| Trường hợp | Khóa dedup đề xuất | Lưu ý |
|---|---|---|
| Một service xử lý event ID toàn cục | `(consumer_name, event_id)` | Nhiều service khác nhau có thể xử lý cùng event |
| Event IDs chỉ duy nhất trong mỗi tenant | `(tenant_id, consumer_name, event_id)` | Bảo đảm tenant context đã xác thực |
| Payment command có retry qua nhiều event IDs | `payment_operation_id` | Chống **thao tác nghiệp vụ** lặp, không chỉ duplicate message |
| Cập nhật trạng thái theo version | `(aggregate_id, version)` hoặc optimistic lock | Ngăn stale event ghi đè trạng thái mới |
| Gửi email có business request ID | `notification_request_id` | Cần giới hạn resend, đồng bộ với provider nếu có |

Nếu xử lý trùng được nhận diện bằng `eventId` nhưng publisher phát hai event IDs khác nhau cho cùng lệnh thu tiền, **inbox theo event ID không đủ**. Cần một business operation key hoặc state machine enforcing invariant.

### 8.3. Không chỉ dùng cache chứa ID

Kiểm tra:

```java
if (!cache.contains(eventId)) {
    chargeCard();
    cache.put(eventId, true);
}
```

không đủ vì:

1. **Race condition:** hai consumers đều thấy cache miss rồi cùng xử lý.
2. **Crash:** side effect đã chạy nhưng cache chưa được ghi.
3. **Eviction/TTL:** cache hết hạn trong khi publisher/consumer có thể retry muộn.
4. **Multi-instance:** mỗi instance có cache cục bộ khác nhau.

Hãy dùng **unique constraint/atomic conditional update** ở một kho bền vững hoặc idempotency primitive do downstream hỗ trợ. Nếu thao tác nghiệp vụ và dấu dedup đều ở **cùng DB**, nên commit chúng trong một transaction.

### 8.4. Retention của inbox cũng thuộc delivery guarantee

Nếu chỉ giữ `processed_events` 24 giờ nhưng DLQ có thể replay sau 30 ngày, message cũ có thể vượt qua kiểm tra dedup khi bản ghi inbox đã bị xóa. Do đó phải thiết kế retention theo **cửa sổ retry/replay tối đa và yêu cầu nghiệp vụ**, không xóa inbox chỉ dựa trên dung lượng.

Khi bắt buộc xóa trạng thái dedup sau một thời hạn, phải có chính sách chống xử lý event quá cũ hoặc kiểm tra trạng thái business invariant, đồng thời ghi rõ phạm vi bảo đảm sau expiry.

## 9. Transactional inbox: thực hiện một lần trong **một cơ sở dữ liệu**

Một trường hợp có thể xây dựng bảo đảm mạnh là: cùng event `OrderPaid` không được làm tăng `paid_transition_count` hai lần trong **cùng PostgreSQL database**. Điều kiện là việc ghi dấu `eventId` và thay đổi order **cùng một transaction**.

### 9.1. Schema lab có unique constraint

```sql
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID',
    paid_transition_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

INSERT INTO orders (order_id, payment_status, paid_transition_count)
VALUES ('ORD-9001', 'UNPAID', 0)
ON CONFLICT (order_id) DO NOTHING;
```

`PRIMARY KEY (consumer_name, event_id)` làm hai consumer đồng thời **không thể commit hai bản ghi xử lý thành công** cho cùng cặp key. Thêm `consumer_name` vì các service độc lập có thể xử lý hợp lệ cùng event mà không triệt tiêu nhau.

Trong multi-tenant SaaS, nếu `event_id` chỉ duy nhất trong phạm vi tenant, schema cần thêm `tenant_id` và khóa `(tenant_id, consumer_name, event_id)`, đồng thời xác thực tenant context trước khi truy cập DB.

### 9.2. Transaction xử lý idempotent

```sql
BEGIN;

-- Ứng dụng đọc số hàng INSERT thực sự tạo ra.
INSERT INTO consumer_inbox (consumer_name, event_id, order_id)
VALUES ('order-payment-projector', 'evt-9001', 'ORD-9001')
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Chỉ khi INSERT tạo đúng một hàng mới:
UPDATE orders
SET payment_status = 'PAID',
    paid_transition_count = paid_transition_count + 1
WHERE order_id = 'ORD-9001'
  AND payment_status = 'UNPAID';

-- Nếu vừa INSERT một inbox row nhưng UPDATE không đúng một hàng,
-- ứng dụng phải kiểm tra business invariant và ROLLBACK khi cần.
COMMIT;
```

**Quan trọng:** Đây là **pseudo-flow SQL có điều kiện ở tầng ứng dụng**, không phải lời khẳng định chạy hai lệnh SQL trên vô điều kiện sẽ dedup. Đối với duplicate, `INSERT ... ON CONFLICT DO NOTHING` trả số hàng được thêm là **0**; ứng dụng **không được chạy UPDATE**. Đối với lần đầu, nếu `UPDATE` không tác động đúng một hàng, cần **rollback cả INSERT inbox** để không đánh dấu event đã hoàn tất sai.

Khi hai consumer cùng xử lý `evt-9001` đồng thời, unique constraint/transaction giúp một transaction thắng; transaction còn lại phải chờ/kiểm tra conflict theo cơ chế database rồi **không thực hiện lại UPDATE** sau khi thấy duplicate.

### 9.3. Phân biệt effect-once với delivery-once

```text
Lần giao 1 evt-9001:
    inbox INSERT = 1
    orders UPDATE = 1
    DB COMMIT
    mất RabbitMQ ACK

Lần giao 2 evt-9001:
    inbox INSERT = 0 (duplicate)
    không UPDATE order
    DB COMMIT/close transaction
    RabbitMQ ACK delivery mới
```

RabbitMQ có thể đã **giao hai lần**, nhưng `paid_transition_count` tăng **đúng một lần** nếu giữ được transaction, unique constraint và không có đường ghi khác phá invariant.

Trong production cần bổ sung kiểm tra payload hash/version, schema, tenant, quyền nghiệp vụ và trạng thái order. Không bỏ qua việc một producer phát **cùng event ID nhưng payload khác**: đây có thể là lỗi dữ liệu hoặc tấn công, không nên âm thầm coi hợp lệ.

## 10. RabbitMQ Java Client: consumer idempotent và ack sau commit

Ví dụ dùng Java 17+, RabbitMQ Java Client (`com.rabbitmq:amqp-client`), PostgreSQL JDBC và Jackson Databind. Mã minh họa một consumer lâu sống trên **một channel riêng**, với `basicQos`, manual ack và transaction PostgreSQL.

### 10.1. Topology và dữ liệu đầu vào

```text
Exchange:       lab.orders.events       direct, durable
Routing key:    orders.paid
Queue:          lab.orders.paid.q       classic, durable
DLX:            lab.orders.dlx          direct, durable
DLQ:            lab.orders.failed.q     durable
DLX key:        orders.failed

Message ID:     evt-9001 (ổn định qua retry)
Body:           {"eventId":"evt-9001","orderId":"ORD-9001","type":"OrderPaid"}
```

Để chạy thử:

- Đặt `RABBITMQ_URI` trỏ đến RabbitMQ lab và đúng vhost; không commit mật khẩu vào code.
- Đặt `JDBC_URL`, `JDBC_USER`, `JDBC_PASSWORD` qua môi trường/secrets.
- Chạy hai câu `CREATE TABLE` và `INSERT INTO orders` ở phần 9 trong PostgreSQL **lab riêng**.
- Queue classic durable dùng để minh họa trên broker một node; khi cần HA thực, đánh giá quorum queue với đủ replica/node. **Đổi queue type** đã tồn tại cần migration, không chỉ sửa argument.

### 10.2. Mã Java minh họa đầy đủ

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public final class OrderPaidConsumer {
    private static final String QUEUE = "lab.orders.paid.q";
    private static final String EXCHANGE = "lab.orders.events";
    private static final String DLX = "lab.orders.dlx";
    private static final ObjectMapper MAPPER = new ObjectMapper();

    // True = event mới đã cập nhật nghiệp vụ và commit.
    // False = event đã được service này xử lý trước đó.
    static boolean applyOnce(String eventId, String orderId)
        throws Exception {
        try (java.sql.Connection db = DriverManager.getConnection(
            System.getenv("JDBC_URL"),
            System.getenv("JDBC_USER"),
            System.getenv("JDBC_PASSWORD")
        )) {
            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement stmt = db.prepareStatement(
                    "INSERT INTO consumer_inbox " +
                    "(consumer_name,event_id,order_id) " +
                    "VALUES (?,?,?) ON CONFLICT DO NOTHING"
                )) {
                    stmt.setString(1, "order-payment-projector");
                    stmt.setString(2, eventId);
                    stmt.setString(3, orderId);
                    inserted = stmt.executeUpdate();
                }

                if (inserted == 1) {
                    int updated;
                    try (PreparedStatement stmt = db.prepareStatement(
                        "UPDATE orders SET payment_status='PAID', " +
                        "paid_transition_count=paid_transition_count+1 " +
                        "WHERE order_id=? AND payment_status='UNPAID'"
                    )) {
                        stmt.setString(1, orderId);
                        updated = stmt.executeUpdate();
                    }
                    if (updated != 1) {
                        throw new IllegalStateException(
                            "Order không hợp lệ/chưa đúng trạng thái: " +
                            orderId
                        );
                    }
                } else {
                    // Production: so sánh nội dung event ID trùng với
                    // orderId/payload hash đã lưu, phát hiện xung đột.
                }

                db.commit();       // cả inbox và business effect
                return inserted == 1;
            } catch (Exception error) {
                db.rollback();     // không ghi dấu inbox nếu chưa commit
                throw error;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (com.rabbitmq.client.Connection rabbit =
                 factory.newConnection("order-paid-consumer");
             Channel channel = rabbit.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                "lab.orders.failed.q", true, false, false, null
            );
            channel.queueBind(
                "lab.orders.failed.q", DLX, "orders.failed"
            );
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "orders.failed"
                )
            );
            channel.queueBind(QUEUE, EXCHANGE, "orders.paid");

            channel.basicQos(10);
            channel.basicConsume(
                QUEUE,
                false, // manual acknowledgement
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String eventId =
                            delivery.getProperties().getMessageId();
                        if (eventId == null || eventId.isBlank()) {
                            throw new IllegalArgumentException(
                                "Thiếu messageId/eventId"
                            );
                        }
                        JsonNode body = MAPPER.readTree(
                            delivery.getBody()
                        );
                        String bodyEventId = body.path("eventId")
                            .asText("");
                        String orderId = body.path("orderId")
                            .asText("");
                        if (!eventId.equals(bodyEventId) ||
                            orderId.isBlank() ||
                            !"OrderPaid".equals(
                                body.path("type").asText("")
                            )) {
                            throw new IllegalArgumentException(
                                "Message sai schema/identity"
                            );
                        }

                        boolean applied = applyOnce(eventId, orderId);
                        System.out.println(
                            applied ? "COMMITTED " + eventId
                                    : "DUPLICATE " + eventId
                        );
                    } catch (Exception processingError) {
                        // Demo: chuyển lỗi sang DLQ để xem, không
                        // requeue nóng. Production: phân biệt lỗi
                        // tạm thời và thiết kế backoff/retry giới hạn.
                        if (channel.isOpen()) {
                            channel.basicNack(tag, false, false);
                        }
                        return;
                    }

                    // Ack phải nằm ngoài catch lỗi nghiệp vụ.
                    // Nếu ack fail do mất mạng, KHÔNG nack lại tag cũ;
                    // broker có thể giao lại và inbox sẽ dedup.
                    channel.basicAck(tag, false);
                },
                consumerTag -> { }
            );
            new CountDownLatch(1).await(); // giữ consumer sống
        }
    }
}
```

### 10.3. Vì sao đặt ack **sau** `applyOnce`?

- Nếu transaction **rollback trước commit**, consumer không ack thành công; demo chọn reject `requeue=false` để DLQ điều tra. Production phải có retry cho lỗi tạm thời.
- Nếu transaction **commit thành công** nhưng ack không tới broker, message có thể redeliver. Lần sau `INSERT ... ON CONFLICT DO NOTHING` không tạo row; consumer bỏ qua UPDATE rồi ack delivery mới.
- Nếu producer **publish thêm một bản** cùng `eventId`, inbox vẫn ngăn UPDATE lặp, dù `redelivered=false`.
- Nếu có hai consumer đồng thời, **unique constraint của DB** quyết định đúng một insert mới, thay vì check-then-insert không nguyên tử trong RAM.

Trong mã demo, `applyOnce` dùng JDBC connection mới cho mỗi delivery để dễ hiểu; production nên dùng connection pool, timeout, metrics và quy trình shutdown đúng. Nếu message sai schema, không trả ACK cho “thành công giả”; việc đưa vào DLQ phải đi kèm quyền đọc/replay, retention và kiểm soát dữ liệu nhạy cảm.

### 10.4. Publisher gửi thử cùng event hai lần

Một publisher Java với `Channel` đã kết nối và topology đã khai báo có thể gửi event:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

String json = """
    {"eventId":"evt-9001","orderId":"ORD-9001","type":"OrderPaid"}
    """;
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .messageId("evt-9001")
    .contentType("application/json")
    .deliveryMode(2)
    .build();

channel.confirmSelect();
channel.basicPublish(
    "lab.orders.events", "orders.paid", true,
    props, json.getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5_000);
```

Publish lại **cùng** `evt-9001` trong lab để xem consumer báo `DUPLICATE` mà `paid_transition_count` vẫn là 1. Khi dùng `mandatory=true`, production còn cần xử lý `basic.return` để phát hiện unroutable; publisher confirm ACK không chứng minh event vào queue mong đợi.

Đối với API ngoài như payment provider, **không gọi charge trực tiếp trong `applyOnce` rồi coi local DB transaction bao phủ API đó**. Phải dùng idempotency key và quy trình ở phần sau.

## 11. Spring AMQP: `@Transactional` và thời điểm container ack

Spring AMQP giúp giảm mã boilerplate khi nhận message, nhưng phải hiểu **hai chế độ ACK khác nhau**:

- AMQP `autoAck=true`: broker **không chờ** consumer xử lý; mất process sau delivery có thể làm mất công việc.
- Spring `AcknowledgeMode.AUTO`: listener container **ack sau khi method hoàn thành thành công** theo semantics của framework. Nó không phải AMQP `autoAck=true`.
- Spring `AcknowledgeMode.MANUAL`: mã listener gọi `basicAck`/`basicNack` với channel/delivery tag thích hợp.

### 11.1. Service business với transaction riêng

Ví dụ dự án Spring Boot có Spring JDBC, transaction manager đúng DB, Jackson và Spring AMQP. Chúng ta giữ cùng schema ở phần 9:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaidProjectionService {
    private final JdbcTemplate jdbc;

    public OrderPaidProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO consumer_inbox " +
            "(consumer_name,event_id,order_id) VALUES (?,?,?) " +
            "ON CONFLICT DO NOTHING",
            "order-payment-projector", eventId, orderId
        );
        if (inserted == 0) {
            // Đã được ghi nhận trong một transaction cũ thành công.
            // Production: đối chiếu payload/version khi eventId trùng.
            return false;
        }

        int updated = jdbc.update(
            "UPDATE orders SET payment_status='PAID', " +
            "paid_transition_count=paid_transition_count+1 " +
            "WHERE order_id=? AND payment_status='UNPAID'",
            orderId
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Order không tồn tại hoặc transition không hợp lệ"
            );
        }
        // Transaction commit khi proxy method return thành công.
        return true;
    }
}
```

`@Transactional` ở **service bean được listener gọi từ bean khác** để giao dịch chạy qua Spring proxy; không đặt method private/self-invocation và giả định annotation chắc chắn mở transaction.

Nếu gặp lỗi SQL, exception lan ra làm transaction rollback **cả dấu inbox lẫn UPDATE**. Nếu event đã xử lý, `inserted=0` làm bỏ qua side effect. Khi hai worker xử lý trùng đồng thời, unique constraint/DB transaction bảo vệ tính nhất quán.

### 11.2. Listener AUTO acknowledgement

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPaidListener {
    private final OrderPaidProjectionService service;
    private final ObjectMapper mapper;

    public OrderPaidListener(
        OrderPaidProjectionService service,
        ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.orders.paid.q")
    public void receive(Message message) throws Exception {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Thiếu eventId");
        }

        JsonNode root = mapper.readTree(message.getBody());
        String orderId = root.path("orderId").asText("");
        if (!eventId.equals(root.path("eventId").asText("")) ||
            orderId.isBlank() ||
            !"OrderPaid".equals(root.path("type").asText(""))) {
            throw new IllegalArgumentException("Sai schema hoặc eventId");
        }

        service.applyOnce(eventId, orderId);
        // Khi @Transactional ở service đã commit thành công,
        // listener return; container AUTO ack theo quy tắc của nó.
    }
}
```

Ví dụ cấu hình Spring Boot:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

**Đừng áp dụng `default-requeue-rejected=false` bừa trong production**: khi listener ném exception, container có thể reject/nack không requeue và message chỉ vào DLQ nếu topology có DLX đúng. Lỗi DB tạm thời cần retry có backoff/giới hạn; nếu DLX thiếu, message có thể bị loại. Cấu hình retry/error handler phải được thống nhất với chiến lược DLQ.

**Điểm mấu chốt:** `@Transactional` bảo vệ **các thao tác ở DB** mà nó quản lý. Khi service return sau commit nhưng container ack chưa tới broker, vẫn có thể redelivery. Inbox khiến redelivery an toàn; annotation không biến hai hệ thống thành exactly-once tự động.

### 11.3. Manual acknowledgement khi cần điều khiển rõ hơn

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderPaidListener {
    private final OrderPaidProjectionService service;
    private final com.fasterxml.jackson.databind.ObjectMapper mapper;

    public ManualOrderPaidListener(
        OrderPaidProjectionService service,
        com.fasterxml.jackson.databind.ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "lab.orders.paid.q",
        ackMode = "MANUAL"
    )
    public void receive(Message message, Channel channel)
        throws Exception {
        long deliveryTag =
            message.getMessageProperties().getDeliveryTag();
        try {
            String eventId =
                message.getMessageProperties().getMessageId();
            String orderId = mapper.readTree(message.getBody())
                .path("orderId").asText("");
            if (eventId == null || eventId.isBlank() ||
                orderId.isBlank()) {
                throw new IllegalArgumentException("Sai schema");
            }
            service.applyOnce(eventId, orderId);
        } catch (Exception processingError) {
            // Demo: park lỗi để điều tra, cần DLX/DLQ.
            // Production: phân biệt lỗi tạm/vĩnh viễn, retry hữu hạn.
            if (channel.isOpen()) {
                channel.basicNack(deliveryTag, false, false);
            }
            return;
        }

        // Ngoài khối catch nghiệp vụ: không nack lại nếu ack fail.
        channel.basicAck(deliveryTag, false);
    }
}
```

Đây là **phương án thay thế** cho listener AUTO, không nên đồng thời đăng ký cả hai lớp listener lên queue lab nếu muốn một kịch bản xử lý dễ kiểm soát. Nếu `basicAck` gặp lỗi mất channel, **không gọi `basicNack` với tag cũ trên channel khác**; cứ để broker đánh giá delivery chưa được xác nhận và consumer mới dựa vào inbox.

### 11.4. Vì sao ack `multiple=true` đặc biệt nguy hiểm khi xử lý song song?

Với nhiều tác vụ xử lý song song trên một channel, dùng:

```java
channel.basicAck(deliveryTag, true);
```

sẽ ack **mọi delivery chưa ack có tag ≤ deliveryTag trên channel**, kể cả những tác vụ trước đó **chưa commit**. Điều này có thể gây mất công việc. Thường dùng `multiple=false` cho các delivery xử lý độc lập; không suy ra message liên tiếp đều đã hoàn tất chỉ từ thứ tự tag.

## 12. Transactional outbox: tránh mất event ở phía publisher

Inbox giải quyết **lặp khi tiêu thụ**. Nhưng còn một lỗ hổng ở phía phát sự kiện: service đã commit `orders` vào DB rồi crash **trước khi gọi `basicPublish`**. Không có message nào để consumer nhận, dù publisher có sử dụng confirms ở những lần gửi bình thường.

### 12.1. Transactional outbox chuyển sự kiện sang cùng DB transaction

```mermaid
sequenceDiagram
    autonumber
    participant API as Order API
    participant DB as Orders DB + Outbox
    participant D as Outbox dispatcher
    participant MQ as RabbitMQ
    participant C as Consumer
    API->>DB: BEGIN, ghi Order + Outbox event
    API->>DB: COMMIT cả hai trong một transaction
    D->>DB: Đọc batch pending có giới hạn
    D->>MQ: Publish (eventId ổn định)
    MQ-->>D: Publisher confirm ACK + không bị return
    D->>DB: Mark outbox broker-accepted
    MQ->>C: Deliver event
    C->>C: Inbox + business commit idempotent
    C-->>MQ: Consumer ACK
```

Trong DB:

```sql
CREATE TABLE IF NOT EXISTS outbox_events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    broker_accepted_at TIMESTAMPTZ
);
```

Ứng dụng tạo order và một event outbox **trong cùng transaction**:

```sql
BEGIN;
INSERT INTO orders (order_id, payment_status)
VALUES ('ORD-NEW-1', 'UNPAID');
INSERT INTO outbox_events (event_id, event_type, payload)
VALUES (
    'evt-order-new-1',
    'OrderCreated',
    '{"eventId":"evt-order-new-1","orderId":"ORD-NEW-1"}'
);
COMMIT;
```

**Cú pháp minh họa riêng:** trong hệ thống thực tế các cột bảng orders phải khớp schema của ứng dụng; các giá trị thử nghiệm không được áp dụng lên DB production. Nếu áp dụng với bảng ở phần 9, cột `paid_transition_count` có default nên câu INSERT được chấp nhận.

Nếu process crash sau `COMMIT` nhưng trước publish, row outbox vẫn còn để dispatcher tiếp tục. Nếu broker nhận message nhưng confirm bị mất, dispatcher có thể gửi lại **cùng `eventId`**, và consumer inbox chặn side effect trùng.

### 12.2. Outbox không bảo đảm publish exactly-once

Nếu dispatcher có trình tự:

```text
Publish evt-9001 → RabbitMQ ghi nhận → ACK tới dispatcher
Dispatcher crash trước khi UPDATE outbox status='SENT'
Restart → thấy outbox vẫn PENDING → publish evt-9001 lần nữa
```

thì broker có thể nhận **hai bản publish**, dù outbox đã bảo vệ việc **không bỏ sót event**. Outbox thường hướng đến **at-least-once publication**; consumer inbox/idempotency mới làm business effect an toàn.

Trạng thái `SENT` nên được đặt **sau khi** publisher nhận xác nhận hợp lệ và kiểm tra mandatory returns/routing contract. Khi confirm timeout, giữ trạng thái cần reconcile, không tự tạo business event ID mới.

### 12.3. Dispatcher cũng phải giới hạn tải

Một outbox lớn không cho phép dispatcher tải toàn bộ `PENDING` rows vào heap rồi publish không giới hạn. Áp dụng:

- Batch/page có hạn mức, ví dụ vài chục hoặc vài trăm rows theo capacity thực đo.
- Tối đa N lượt publish **đang chờ confirm** và giới hạn tổng payload bytes.
- Claim rows hoặc locking phù hợp nếu có nhiều dispatcher cạnh tranh; tránh double-dispatch không kiểm soát.
- Retry có backoff, deadline, cảnh báo tuổi row chưa gửi và DLQ/parking workflow nếu event không route được.
- Giữ business `eventId` qua mọi attempt; mỗi lần gửi có thể có `publishAttemptId` riêng để đối chiếu confirm/return.

**Ghi nhớ:** outbox + inbox là một cách thực tế để đạt kết quả nghiệp vụ idempotent với RabbitMQ at-least-once, nhưng không có nghĩa network đã truyền đúng một frame duy nhất.

## 13. Khi nghiệp vụ gọi API ngoài: không có transaction chung để cứu bạn

### 13.1. Thanh toán, email và webhooks không tự rollback cùng database

Transactional inbox rất hiệu quả khi side effect và dấu dedup cùng nằm trong **một DB transaction**. Nhưng nếu consumer thực hiện:

```text
1. Gọi paymentProvider.capture(...)
2. Ghi DB order = PAID
3. Commit DB
4. basic.ack
```

thì có các trường hợp:

- Provider **đã thu tiền**, nhưng HTTP response bị mất. Consumer timeout không biết giao dịch đã xảy ra hay chưa.
- Provider đã thu tiền, nhưng DB local bị lỗi trước commit; redelivery gọi lại provider có thể thu thêm.
- DB local ghi đã gửi email, nhưng email provider timeout; mail có thể đã được gửi và retry phát thêm một email.

**Một transaction PostgreSQL không hoàn tác được một HTTP request đã được provider xử lý.** Ngay cả khi bạn ghi inbox đúng và ack sau commit, việc đặt side effect remote ở vị trí không an toàn vẫn gây duplicate.

### 13.2. Business operation ID phải đi cùng retry

Ví dụ với payment capture:

```json
{
  "eventId": "evt-pay-capture-100",
  "paymentOperationId": "payop-7721",
  "orderId": "ORD-9001",
  "amountMinor": 125000,
  "currency": "VND"
}
```

`eventId` biểu diễn message/business event; `paymentOperationId` biểu diễn **một thao tác thu tiền bất biến**. Nếu phải retry hoặc redelivery, giữ cùng `paymentOperationId`; không tạo ID mới cho lần thử lại của **cùng ý định thanh toán**.

Nếu payment provider hỗ trợ **idempotency key**, gửi cùng key theo quy tắc của provider và bảo đảm amount/currency/merchant không thay đổi:

```text
POST /capture
Idempotency-Key: payop-7721
amountMinor: 125000
currency: VND
```

Đây chỉ là **mô tả hợp đồng HTTP minh họa**, không phải endpoint thật hoặc cam kết mọi provider đều hỗ trợ header/semantics này. Tài liệu provider quyết định thời gian giữ idempotency key, phạm vi tài khoản, cách phản hồi các request trùng, lỗi cùng key khác payload và API tra cứu trạng thái.

### 13.3. State machine cho remote side effect chưa rõ kết quả

```mermaid
flowchart TD
    A["Nhận CapturePayment<br/>operationId ổn định"] --> B{"Đã có trạng thái cuối<br/>cho operationId?"}
    B -->|Đã CAPTURED| ACK["Không gọi provider lại<br/>ACK delivery"]
    B -->|Chưa rõ / chưa xử lý| P["Ghi/claim operation có kiểm soát"]
    P --> CALL["Gọi provider với idempotency key"]
    CALL --> R{"Response chắc chắn?"}
    R -->|Success| COM["Commit CAPTURED + kết quả<br/>trong DB"]
    COM --> ACK
    R -->|Failure chắc chắn| F["Ghi failed/compensate<br/>theo nghiệp vụ"]
    F --> ACK2["ACK hoặc DLQ theo hợp đồng"]
    R -->|Timeout / UNKNOWN| U["Tra cứu provider/reconcile<br/>không charge mù bằng ID mới"]
    U --> B
```

Nếu provider **không** hỗ trợ idempotency, hệ thống cần cơ chế khác như tra cứu trạng thái theo operation reference, khóa/serialize business operation và reconciliation; vẫn có thể không đạt bảo đảm tuyệt đối nếu API ngoài không cung cấp đủ thông tin. Phải ghi nhận giới hạn đó trong SLA và quy trình hỗ trợ nghiệp vụ.

### 13.4. Không nhầm “chỉ ghi DB một lần” với “chỉ gọi API một lần”

Consumer có thể dùng inbox để bảo đảm đúng một dòng DB được cập nhật nhưng **vẫn gọi provider hai lần** nếu call được đặt **trước** transaction dedup hoặc bên ngoài state machine.

Một thiết kế tốt tách:

1. **Dedup/claim operation:** thao tác bền vững theo `paymentOperationId`.
2. **Remote call:** sử dụng idempotency key, timeout và retry policy.
3. **Reconciliation:** với kết quả `UNKNOWN`, tra cứu lại trước khi tạo request mới.
4. **Commit final state:** lưu provider reference/result, chỉ chuyển trạng thái hợp lệ.
5. **Consumer acknowledgement:** ACK sau khi công việc của consumer đã hoàn tất an toàn hoặc được bàn giao bền vững.

Không coi việc consumer ACK là bằng chứng provider đã xử lý một lần; bằng chứng nghiệp vụ nằm ở **business state + provider confirmation/reference**.

## 14. RabbitMQ durability, quorum, retries, DLQ và stream không thay thế effect-once

### 14.1. Durable classic queue và persistent message

Một classic queue khai báo `durable=true` giữ định nghĩa qua broker restart. Để gửi message cần lưu bền, thường dùng `deliveryMode=2` cùng publisher confirms. Nhưng queue durability **không xác nhận** người nhận đã commit transaction. Nếu consumer chưa ACK khi connection bị đóng, broker có thể giao lại.

Ngoài ra, nếu message hết TTL, queue bị giới hạn max length/overflow, có DLX/alternate routing hoặc bị purge, dữ liệu có thể bị loại/chuyển đi theo chính sách. **At-least-once có điều kiện**, không phải lời hứa vô hạn bất chấp topology.

### 14.2. Quorum queue: majority và khả năng giao lại

Quorum queue duy trì trạng thái replicated bằng cơ chế Raft; với ba thành viên, cần majority hai thành viên khỏe và giao tiếp được để duy trì các thao tác yêu cầu quorum. Nó giúp cải thiện tính sẵn sàng/độ bền khi lỗi node **trong phạm vi số replica hợp lý**, không tạo transaction với DB ngoài.

```text
Quorum queue đủ majority
    → nhận message và xác nhận theo semantics quorum
    → giao message tới consumer
    → consumer commit DB
    → mất connection trước broker ACK
    → message có thể redeliver dù queue đã replicated an toàn
```

Ở các phiên bản RabbitMQ hỗ trợ, **delivery limit** của quorum queue giúp giới hạn số lần message bị giao lại/requeue trong những trường hợp poison-message. Điều này có thể khiến message bị dead-letter hoặc bị loại tùy topology; không suy rằng `at-least-once` có nghĩa **retry vô hạn** cho đến khi consumer thành công. Cần quan sát retry attempts, DLQ, delivery-limit và queue policy.

### 14.3. Dead-letter và retry không biến delivery thành exactly-once

Khi xử lý thất bại, consumer có thể:

```java
channel.basicNack(deliveryTag, false, true);  // requeue
channel.basicNack(deliveryTag, false, false); // reject, có thể DLX
```

Lệnh `basicNack(..., requeue=true)` có thể làm message được giao lại gần như ngay lập tức, gây **hot retry loop**, tăng tải database và đảo thứ tự xử lý. Nack `requeue=false` có thể chuyển sang dead-letter exchange nếu cấu hình đường routing phù hợp; nếu không, message có thể bị loại.

Một chiến lược thường cần:

- **Phân loại lỗi:** schema/permission vĩnh viễn so với DB timeout tạm thời.
- **Retry hữu hạn và backoff:** không chạy vòng lặp vô hạn.
- **DLQ/parking:** nơi giữ message không xử lý được, có quyền truy cập và retention riêng.
- **Replay an toàn:** vẫn dùng `eventId`/business operation key cũ và kiểm tra idempotency.
- **Theo dõi:** dead-letter reason, retry count, tuổi message và ngưỡng cảnh báo.

DLQ giúp **điều tra và phục hồi lỗi**, không hủy khả năng duplicate. Operator redrive một message đã xử lý thành công nhưng ACK mất vẫn phải an toàn nhờ inbox.

### 14.4. Stream: offset/retention là mô hình khác

RabbitMQ stream cho phép nhiều consumer đọc record theo offset và replay khi record còn trong retention. Reader đọc xong **không xóa record** như cơ chế ACK message trong classic/quorum queue.

Ghi/checkpoint offset:

- Cho biết reader đã tiến đến đâu theo hợp đồng của client.
- **Không chứng minh** mọi side effect ngoài stream đã hoàn tất đúng một lần.
- Nếu consumer commit DB rồi crash trước khi lưu offset, nó có thể đọc lại record.
- Nếu lưu offset trước khi DB commit rồi crash, nó có thể bỏ qua record chưa xử lý.

Vì vậy **cửa sổ “commit side effect vs ghi offset” có cấu trúc tương tự cửa sổ “commit DB vs consumer ACK”**. Dùng idempotency/transaction và checkpoint đúng thứ tự; không áp dụng máy móc `basicAck` của classic/quorum queue cho stream-native consumer.

### 14.5. Bảo mật và tenant isolation là điều kiện của tính đúng nghiệp vụ

Một consumer shared queue có thể nhận message nhiều tenant. Nếu tenant ID chỉ được lấy từ JSON không xác thực, một lần giao **hoàn toàn đúng về AMQP** vẫn có thể cập nhật **sai database tenant**, vi phạm yêu cầu nghiệp vụ.

Để kết quả “một lần và đúng đối tượng” có ý nghĩa:

- Lấy tenant context từ nguồn đáng tin cậy, kiểm tra schema, quyền và business operation ID.
- Khóa inbox phải bao gồm `tenant_id` nếu ID chỉ duy nhất theo tenant.
- Dùng vhost/RabbitMQ permissions cho `configure`, `write`, `read` theo quyền tối thiểu; TLS và secret manager.
- Không log body thanh toán, token, password hoặc full URI chứa credentials chỉ để điều tra duplicate.

Routing đúng một queue không đồng nghĩa authorization đúng hay exactly-once effect đúng.

## 15. Bài thực hành: chứng minh delivery lặp nhưng business effect một lần

**Phạm vi an toàn:** chỉ thực hiện trên RabbitMQ và PostgreSQL **lab riêng**. Không kill consumer production, không purge/xóa queue thật và không dùng dữ liệu thanh toán thực. RabbitMQ Management UI thường truy cập tại `http://localhost:15672` khi management plugin được bật; Java client thường kết nối AMQP qua `5672` (hoặc listener TLS do môi trường quy định).

### 15.1. Chuẩn bị topology, DB và publisher

1. Tạo topology `lab.orders.events`, `lab.orders.paid.q`, DLX/DLQ theo phần 10, hoặc chạy chương trình khai báo topology ở phần đó.
2. Chạy câu lệnh tạo bảng `orders` và `consumer_inbox` ở phần 9 trên PostgreSQL lab.
3. Chuẩn bị `ORD-9001` với `UNPAID` và `paid_transition_count=0`.
4. Đảm bảo không có consumer thứ ba và không có TTL/overflow policy làm message biến mất trước khi thử.
5. Chuẩn bị publisher có `messageId=evt-9001` ổn định và publisher confirms. Đối với `mandatory=true`, dùng return listener để biết có lỗi routing.

Chỉ khi lab đã hoàn toàn ngừng consumer và không còn dữ liệu quan trọng, mới reset:

```sql
DELETE FROM consumer_inbox
WHERE consumer_name = 'order-payment-projector'
  AND event_id = 'evt-9001';

UPDATE orders
SET payment_status = 'UNPAID',
    paid_transition_count = 0
WHERE order_id = 'ORD-9001';
```

**Không dùng câu reset trên production**: chúng cố ý xóa dấu dedup và thay đổi trạng thái nghiệp vụ.

### 15.2. Thử nghiệm A — Gửi hai lần cùng event ID

1. Chạy consumer idempotent.
2. Publisher gửi `evt-9001`, đợi confirm hợp lệ.
3. Publisher gửi **lần thứ hai với cùng `eventId`**, dù `messageId` của hai AMQP messages giống nhau.
4. Quan sát consumer log: một lần `COMMITTED`, một lần `DUPLICATE` (thứ tự log tùy concurrency).
5. Kiểm tra DB:

```sql
SELECT order_id, payment_status, paid_transition_count
FROM orders
WHERE order_id = 'ORD-9001';

SELECT consumer_name, event_id, order_id, processed_at
FROM consumer_inbox
WHERE event_id = 'evt-9001';
```

**Kỳ vọng:** `payment_status=PAID`, `paid_transition_count=1`, và đúng một inbox row cho `order-payment-projector/evt-9001`, dù có **hai bản publish**. Đây là tác dụng của database transaction/unique constraint, không phải RabbitMQ tự khử trùng.

### 15.3. Thử nghiệm B — Crash trước COMMIT

1. Reset dữ liệu lab, đảm bảo queue đã sạch hoặc tạo event ID mới và một order tương ứng.
2. Dùng debugger đặt breakpoint trong `applyOnce` **sau UPDATE nhưng trước `db.commit()`**.
3. Publish event một lần. Khi consumer dừng ở breakpoint, quan sát `messages_unacknowledged` tăng.
4. Force-stop **chỉ process consumer lab**, khiến connection DB đóng và transaction chưa commit rollback.
5. Chờ RabbitMQ phát hiện connection/channel đã đóng rồi requeue message chưa ack.
6. Chạy lại consumer, cho transaction hoàn tất và ack.

**Kỳ vọng:** không còn bản ghi inbox do transaction chết dở; lần xử lý kế tiếp thực hiện INSERT+UPDATE và commit đúng một lần. Sự kiện có thể có `redelivered=true` khi giao lại, nhưng **cờ redelivered không nói lần trước đã commit**.

Nếu debugger đóng channel khác với cách process crash, thời điểm redelivery có thể khác. Chú ý consumer acknowledgement timeout/heartbeat khi chờ quá lâu.

### 15.4. Thử nghiệm C — Crash sau COMMIT nhưng trước ACK

1. Reset dữ liệu lab, dừng các consumer khác.
2. Đặt breakpoint **ngay trước `channel.basicAck(tag,false)`**, sau khi `applyOnce` đã return thành công.
3. Publish event. Khi debugger dừng, kiểm tra trong DB đã có một row inbox và `paid_transition_count=1`.
4. Force-stop consumer lab **trước khi gọi ACK**.
5. RabbitMQ requeue và một consumer mới có thể nhận lại.
6. Consumer mới kiểm tra inbox, phát hiện duplicate, **không UPDATE** nữa rồi ACK delivery mới.

**Kỳ vọng:** message có thể được giao ít nhất hai lần nhưng DB vẫn có **một business transition**. Đây là tình huống chứng minh trực tiếp: **acknowledgement một mình không bảo đảm exactly-once nghiệp vụ; inbox/transaction mới chặn side effect lặp**.

### 15.5. Thử nghiệm D — Ack trước COMMIT (cố ý sai)

Trong một consumer thử nghiệm riêng, **đảo thứ tự**:

```java
channel.basicAck(deliveryTag, false); // CỐ Ý SAI
// Giả lập crash ở đây trước khi DB transaction.
applyOnce(eventId, orderId);
```

Chỉ thực hiện trên queue/số liệu lab có thể xóa. Nếu broker đã xử lý ack và consumer bị kill trước DB commit, queue không còn delivery chưa ack để giao lại, trong khi trạng thái order vẫn là `UNPAID`.

**Kỳ vọng:** có khả năng **mất công việc**. Đây không phải bằng chứng ACK giúp exactly-once; nó chứng minh ack sớm có thể chuyển từ at-least-once sang mất dữ liệu nghiệp vụ.

### 15.6. Thử nghiệm E — Publisher confirm bị mất, gửi lại cùng event

Tái hiện mất confirm đúng thời điểm phụ thuộc network và khó làm ổn định. Thay vì cố tắt node production, ta **mô phỏng hệ quả** trên lab:

1. Giữ consumer idempotent.
2. Publisher gọi `basicPublish` cho `evt-9001`, đợi broker confirm.
3. Giả sử phía ứng dụng **không ghi nhận kết quả confirm** (mô phỏng application crash trước khi cập nhật outbox); publish lại **cùng `eventId`**.
4. Kiểm tra kết quả DB vẫn chỉ áp dụng một lần.

Thí nghiệm này chứng minh hệ thống chịu được hai bản publish; nó **không phải** mô phỏng packet-loss/ACK-loss thật ở tầng TCP. Nếu muốn nghiên cứu lỗi mạng, dùng môi trường network fault-injection riêng, có metric và rollback được.

### 15.7. Thử nghiệm F — Hai consumer cạnh tranh cùng event

1. Chạy hai instance consumer lab độc lập cùng đọc một queue, `prefetch` phù hợp.
2. Publish nhiều bản cùng `evt-9001` trong thời gian gần nhau.
3. Quan sát PostgreSQL unique constraint đảm bảo chỉ một `INSERT` mới commit, instance còn lại coi duplicate.
4. Sau khi consumer ACK, kiểm tra `Ready=0` và `Unacked=0` nếu không còn message khác.

**Kỳ vọng:** không dùng check-then-insert trong RAM. **Unique constraint ở database** mới xử lý được race hai consumer process.

### 15.8. Bảng kết quả cần ghi

| Thử nghiệm | Có thể có duplicate delivery? | DB business effect | Nguyên nhân bảo vệ/thất bại |
|---|---|---|---|
| A: hai bản publish | Có | **Một lần** | Inbox/unique constraint |
| B: crash trước commit | Có | **Một lần sau retry** | Transaction rollback + redelivery |
| C: crash sau commit, trước ACK | Có | **Một lần** | Inbox chặn xử lý lại |
| D: ack trước commit | Không nhất thiết redelivery | **Có thể 0 lần** | Thiết kế sai gây mất công việc |
| E: publisher retry | Có | **Một lần** | Event ID ổn định + inbox |
| F: hai consumer cạnh tranh | Có | **Một lần** | Atomic uniqueness trong DB |

**Điểm cần nhớ:** thành công của bài lab chỉ chứng minh invariant trong **phạm vi database thí nghiệm**. Nó **không** chứng minh một payment API bên ngoài đã được gọi đúng một lần hoặc broker không bao giờ giao duplicate.

## 16. Vận hành: quan sát đúng số liệu và tìm nguyên nhân trùng/mất

### 16.1. Metrics giữa các tầng

| Chỉ số/nhóm chỉ số | Tầng quan sát | Câu hỏi trả lời |
|---|---|---|
| Publisher attempts và confirm ACK/NACK/timeout | Ứng dụng publisher | Event được gửi bao nhiêu lần, còn attempts UNKNOWN không? |
| Mandatory returns/`NO_ROUTE` | Publisher/exchange | Có sự kiện không route tới queue nào không? |
| `messages_ready` | RabbitMQ queue | Bao nhiêu message đang chờ giao? |
| `messages_unacknowledged` | RabbitMQ queue | Bao nhiêu delivery đã giao nhưng broker chưa nhận ack? |
| Deliver, ack, nack, redelivery rates | RabbitMQ/consumer | Worker đang xử lý/requeue theo tốc độ nào? |
| Inbox insert success/duplicate count | Application/DB | Bao nhiêu event mới, bao nhiêu duplicate được loại an toàn? |
| Business transaction commit/rollback rate | Application/DB | Side effect thực sự đã hoàn tất hay chưa? |
| Outbox pending rows và oldest age | Application/DB | Có event đã commit mà chưa publish thành công không? |
| Remote operation UNKNOWN/reconciled | Payment/email integration | Có tác dụng phụ ngoài DB chưa rõ kết quả không? |
| DLQ depth, retry attempts, dead-letter reasons | RabbitMQ | Có poison messages hoặc retry loop không? |
| Quorum leader/replica health | RabbitMQ cluster | Queue đủ majority và phục vụ được không? |
| Heap/GC, connections, prefetch, consumer capacity | Ứng dụng/broker | Có backlog/blocked consumers gây timeout không? |

Những tên metric như `consumer.inbox.duplicate` là **đề xuất instrumentation của ứng dụng**; RabbitMQ không mặc định xuất tất cả tên đó. Không tạo một time series cho mỗi event ID hoặc operation ID vì cardinality sẽ rất cao; dùng structured logs/traces có access control và masking.

### 16.2. Phân tích triệu chứng

| Hiện tượng | Điều có thể đã xảy ra | Cách xác minh |
|---|---|---|
| Cùng `eventId` được delivery hai lần | Consumer ACK mất, channel đóng, nack requeue hoặc publisher retry | Đối chiếu publisher attempts, `redelivered`, inbox |
| `redelivered=false` nhưng inbox thấy duplicate | Hai bản publish hoặc replay mới | So `messageId`, outbox history, publish attempt IDs |
| DB cập nhật hai lần cho cùng event | Thiếu unique constraint, transaction không bao gồm side effect, cache race | Kiểm tra SQL, isolation, dedup key và log DB |
| DB không cập nhật nhưng queue trống | Ack trước commit, autoAck, reject không DLX, TTL/overflow/purge | Đối chiếu ack mode, confirm, DLX, DB commit log |
| Message liên tục quay lại và backlog tăng | Nack requeue nóng, DB/provider lỗi, consumer timeout | Xem retry policy, latency, ack timeout và DLQ |
| Lỗi `unknown delivery tag` | Double ack, ack sai channel, `multiple=true` thiếu kiểm soát | Ghi channel ID/tag và audit các lần ack |
| Quorum queue vừa chuyển leader, thấy duplicate | Delivery chưa ACK trong failure window | Kiểm tra quorum health, inbox dedup, reconnect |
| Outbox `PENDING` nhưng consumer đã xử lý | Dispatcher nhận publish ACK nhưng crash trước mark `SENT` | Retry cùng event ID, không tạo business operation mới |
| Remote provider đã thành công nhưng DB chưa cập nhật | HTTP response mất, DB lỗi sau remote call | Tra cứu provider theo operation ID, reconcile trước retry |

### 16.3. Checklist điều tra một giao dịch “bị thực hiện hai lần”

1. **Business operation ID có giống nhau không?** Hai bản ghi cùng event ID khác với hai lệnh hợp lệ khác nhau.
2. **Producer đã publish mấy lần?** Có timeout/confirm lost, outbox replay hoặc duplicate command ở nguồn?
3. **Broker giao bao nhiêu lần?** Có consumer redelivery, channel recovery, ack mất, nack requeue?
4. **Database đã commit lúc nào?** Có dấu inbox trước thời điểm ACK, rollback hoặc race hai consumer?
5. **Khóa dedup có đúng phạm vi không?** Event ID, tenant ID, consumer name, payment operation ID?
6. **Provider ngoài đã nhận idempotency key nào?** Có reference để đối soát kết quả chưa rõ không?
7. **Có DLX, retry, replay thủ công hoặc stream replay không?** Chúng có giữ event ID gốc không?
8. **Có thao tác ack sớm hoặc `multiple=true` không?** Có thể làm mất delivery chưa commit.

Chỉ dựa trên số message `Ready=0` hoặc log “consumer success” là không đủ để kết luận exactly-once hay nguyên nhân duplicate.

## 17. Câu hỏi tự đánh giá, checklist và kết luận

### 17.1. Những câu hỏi cần trả lời đúng

**Câu 1.** Consumer dùng `autoAck=true`, nhận lệnh `ChargeCard` rồi crash trước khi gọi payment provider. Broker có bảo đảm redelivery không?

**Đáp án:** Không. Auto ack không đợi business xử lý thành công. Đây là nguy cơ **mất công việc**, không phải exactly-once.

**Câu 2.** Consumer dùng manual ack, database commit thành công, rồi process crash ngay trước `basic.ack`. RabbitMQ có quyền giao lại message không?

**Đáp án:** Có. Broker chưa biết delivery đã hoàn tất. Nếu side effect không idempotent, lần giao mới có thể làm nghiệp vụ trùng.

**Câu 3.** Consumer gọi `basicAck` trả về bình thường, TCP đứt ngay sau đó. Có thể khẳng định broker đã xử lý ack chưa?

**Đáp án:** Không. Consumer acknowledgement không có ack-of-ack. Cần chấp nhận cả hai khả năng và dựa vào business idempotency khi redelivery.

**Câu 4.** Một message có `redelivered=false`. Điều đó có chứng minh `eventId` chưa từng được xử lý?

**Đáp án:** Không. Đây có thể là bản publish thứ hai của cùng event sau khi producer bị mất confirm. Dedup theo event/business key, không dùng `redelivered` làm bằng chứng duy nhất.

**Câu 5.** Hai consumer đồng thời nhận hai bản cùng `evt-9001`. Cả hai đều chạy `if (!cache.contains(id))`. Có bảo đảm chỉ một consumer cập nhật DB?

**Đáp án:** Không. Hai consumer có thể cùng thấy cache miss. Cần **unique constraint + transaction** hoặc cơ chế atomic conditional update ở kho bền vững.

**Câu 6.** Transactional inbox đã ghi nhận `evt-9001` cùng một DB transaction với `orders.payment_status=PAID`. Sau commit nhưng trước broker ack, consumer crash. Redelivery có thể được xử lý thế nào?

**Đáp án:** Consumer mới thấy event ID trùng, **không thực hiện lại UPDATE**, sau đó ACK delivery mới. RabbitMQ vẫn giao lặp nhưng DB effect không lặp.

**Câu 7.** Service phát event dùng outbox. Sau publisher confirm ACK nhưng trước khi mark row outbox `SENT`, dispatcher crash. Có thể có hai bản publish không?

**Đáp án:** Có. Sau restart dispatcher có thể gửi lại row còn `PENDING`. Outbox tránh bỏ sót event; inbox/idempotency ở consumer chống effect trùng.

**Câu 8.** Quorum queue có ba replica, đạt majority và broker đã confirm publish. Consumer commit database rồi mất ack. Quorum có loại bỏ duplicate nghiệp vụ không?

**Đáp án:** Không. Replication bảo vệ trạng thái queue, không bảo đảm DB commit và consumer ack là một transaction nguyên tử.

**Câu 9.** Một consumer dùng `@Transactional` của Spring ở service cập nhật DB. Listener trả về sau commit và container ACK. Như vậy đã exactly-once chưa?

**Đáp án:** Chưa thể kết luận. Database transaction và broker ack vẫn độc lập; crash giữa hai bước có thể redeliver. Transactional inbox và business invariant vẫn cần thiết.

**Câu 10.** Provider đã xử lý `CapturePayment` nhưng HTTP response timeout. Có an toàn nếu consumer retry với một `paymentOperationId` mới?

**Đáp án:** Không. Có thể tạo hai giao dịch thu tiền. Giữ cùng idempotency key nếu provider hỗ trợ, tra cứu trạng thái theo reference và reconcile kết quả chưa rõ.

**Câu 11.** Tại sao không dùng `deliveryTag` làm khóa bảng `processed_events`?

**Đáp án:** Tag có phạm vi channel; khi redelivery trên channel mới, tag khác. Key cần đại diện event/business operation ổn định.

**Câu 12.** Nếu inbox records chỉ giữ một ngày nhưng DLQ được replay sau một tháng, có nguy cơ gì?

**Đáp án:** Event cũ có thể bị coi là mới sau khi dấu dedup đã hết hạn, gây side effect lặp. Phải đồng bộ retention với cửa sổ replay hoặc kiểm tra business state/operation history bền vững.

### 17.2. Bài tập thiết kế nhỏ

Thiết kế consumer xử lý `ReserveInventory` có trường:

```json
{
  "eventId": "evt-inv-1001",
  "tenantId": "tenant-a",
  "reservationOperationId": "reserve-551",
  "orderId": "ORD-1001",
  "sku": "SKU-ABC",
  "quantity": 2
}
```

Giải thích bằng văn bản:

1. Khóa dedup nào bảo vệ **event** và khóa nào bảo vệ **một lần giữ tồn kho** nếu producer vô tình phát hai event IDs cho cùng operation?
2. Làm sao để transaction vừa giảm `available_quantity`, vừa ghi bản ghi reservation và không ghi dấu “đã xử lý” khi hàng không đủ?
3. Nếu đã commit reservation nhưng mất consumer ack, lần redelivery sẽ làm gì?
4. Nếu một downstream warehouse API cần được gọi, bạn làm gì khi HTTP timeout nhưng warehouse có thể đã giữ hàng?
5. Bạn đặt retry, DLQ, timeout và quyền tenant ở đâu?

**Gợi ý lời giải:** Dùng khóa `(tenant_id, consumer_name, event_id)` cho inbox và unique `(tenant_id, reservation_operation_id)` cho lệnh giữ kho. Một DB transaction dùng conditional UPDATE tồn kho `WHERE available_quantity >= quantity`, INSERT reservation và inbox; rollback toàn bộ nếu thiếu hàng. Sau commit mới ack; khi redelivery, tra reservation/inbox và không giảm kho lần nữa. Remote API cần idempotency key và reconciliation riêng. Tenant context phải được xác thực, không tin mỗi JSON body.

### 17.3. Checklist trước khi tuyên bố hệ thống “exactly-once”

- [ ] **Định nghĩa phạm vi:** “đúng một lần” áp dụng cho một delivery, DB transition, charge, email hay business operation?
- [ ] Đã phân biệt publisher confirm, mandatory returns, consumer ack và business commit.
- [ ] Publisher có confirms/returns, timeout handling, event ID ổn định và outbox khi cần tránh mất event sau DB commit.
- [ ] Consumer dùng ack mode phù hợp; không ack trước khi business transaction commit/bàn giao bền vững.
- [ ] Có idempotency theo **event ID và/hoặc business operation ID** đúng phạm vi tenant/service.
- [ ] Dấu inbox và business effect cùng DB được commit trong **một transaction**, có unique constraint; tránh check-then-act trong RAM.
- [ ] Side effect ở API ngoài có idempotency key/reconciliation được provider hỗ trợ hoặc đã ghi rõ giới hạn.
- [ ] Đã kiểm thử crash trước commit, sau commit trước ack, ack mất, publisher retry và hai consumer cạnh tranh.
- [ ] Có retry giới hạn, backoff, DLX/DLQ, retention và quy trình replay an toàn; không requeue nóng.
- [ ] Đã chọn queue type, durability, persistent message, quorum replica và TTL/overflow theo yêu cầu lưu trữ thực tế.
- [ ] Có cơ chế graceful shutdown, giới hạn prefetch/in-flight, theo dõi consumer acknowledgement timeout và broker alarms.
- [ ] Đã kiểm tra authz/tenant isolation, bảo vệ secrets, TLS, logs và dữ liệu nhạy cảm.
- [ ] Giám sát được business commits, inbox duplicates, outbox pending, publisher confirm unknown và redelivery, không chỉ nhìn `Ready=0`.
- [ ] SLA/contract chỉ tuyên bố điều đã kiểm chứng trong phạm vi xác định, không suy rộng sang mọi downstream.

### 17.4. Những tài liệu nên đối chiếu

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): sự độc lập giữa hai loại acknowledgement, redelivery và publisher confirms.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): lỗi mạng/node, message recovery và tính không chắc chắn của confirms.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limit và các giới hạn của quorum queue.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): các nguyên nhân dead-letter và điều kiện routing.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): giới hạn delivery chưa ack và backpressure.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, acknowledgement modes và error handling theo phiên bản.

### 17.5. Kết luận

**Acknowledgement chỉ xác nhận một bước giao thức của RabbitMQ, không phải một transaction bao trùm trạng thái nghiệp vụ.** Nếu ACK quá sớm, công việc có thể mất; nếu commit rồi ACK, việc mất kết nối có thể gây redelivery; nếu publisher mất confirm, broker có thể nhận hai bản publish. Đây là các tình huống bình thường cần được thiết kế để chịu đựng.

Đối với hệ thống RabbitMQ có yêu cầu tính đúng cao, mô hình thực tế thường là:

```text
Transactional outbox
  → at-least-once publish + publisher confirm
  → durable/quorum queue + manual consumer acknowledgement
  → transactional inbox + idempotent business effect
  → ACK sau commit
  → retry/DLQ/reconciliation khi kết quả chưa rõ
```

**Có thể đạt “tác dụng phụ nghiệp vụ chỉ áp dụng một lần trong phạm vi được định nghĩa” dù cùng message được giao nhiều lần.** Nhưng phải chứng minh bằng **khóa nghiệp vụ đúng, transaction, idempotency, kiểm thử failure windows và đối soát với hệ thống ngoài** — không chỉ bằng việc thấy một lần `basic.ack` trong log.
