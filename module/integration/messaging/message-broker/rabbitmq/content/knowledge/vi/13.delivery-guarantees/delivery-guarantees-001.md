# Các điểm có thể mất dữ liệu trên hành trình gửi, lưu, nhận, xử lý

Một thông điệp đi từ ứng dụng tạo sự kiện đến ứng dụng xử lý cuối cùng qua **nhiều ranh giới hệ thống**. RabbitMQ có thể vận hành bình thường, publisher không gặp exception, queue không còn message, nhưng tác vụ nghiệp vụ vẫn chưa được hoàn thành. Ngược lại, một message có thể đã được broker lưu an toàn nhưng publisher lại không nhận được xác nhận, khiến ứng dụng gửi lại và tạo ra **bản trùng**.

Để xây dựng hệ thống nhắn tin bất đồng bộ đáng tin cậy, cần phân biệt ba kết quả:

- **Mất dữ liệu / mất công việc:** sự kiện lẽ ra phải được xử lý nhưng không còn nguồn đáng tin cậy để tiếp tục hoặc tái tạo.
- **Kết quả chưa xác định (*unknown outcome*):** một bên không biết thao tác trước đó đã hoàn tất chưa, ví dụ broker đã lưu message nhưng publisher mất kết nối trước khi nhận confirm.
- **Xử lý trùng (*duplicate delivery/effect*):** message được publish hoặc giao lại, đôi khi sau khi nghiệp vụ đã commit, nên cần chống side effect trùng.

Bài thuộc chương **Bảo đảm giao nhận** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Ta sẽ truy vết mọi điểm rủi ro trong đường đi từ **database của producer → publish → exchange/binding → queue/storage → delivery → consumer ACK → database của consumer**, rồi thiết kế biện pháp bảo vệ bằng RabbitMQ Java Client hoặc Spring AMQP. Các khái niệm publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và cluster đều được đặt đúng vị trí.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đọc một sơ đồ RabbitMQ và xác định chính xác **ai chịu trách nhiệm** cho message ở từng thời điểm.
2. Phân biệt **at-most-once**, **at-least-once** và **exactly-once effect ở cấp nghiệp vụ** mà không hứa sai về RabbitMQ.
3. Nhận diện điểm mất dữ liệu khi **DB commit nhưng chưa publish**, publish không có confirm, routing key không khớp, queue không bền vững, TTL/limit xóa message, auto-ack quá sớm, hoặc consumer ACK trước commit.
4. Giải thích vì sao **durable queue + persistent message** chưa đủ, **publisher confirm không phải consumer ACK**, và **quorum queue không cứu message đã bị ACK hoặc xóa theo policy**.
5. Thiết kế **transactional outbox**, publisher confirms/mandatory returns, **manual/container-managed consumer acknowledgements**, retry/DLQ và **idempotent consumer**.
6. Lập ma trận failure windows, quan sát metrics và chạy các bài thử crash/reconnect trên môi trường an toàn.

## 2. Bản đồ toàn bộ hành trình

```mermaid
flowchart LR
    API["1. HTTP / nghiệp vụ tạo đơn"] --> DB1[("2. Producer DB")]
    DB1 --> OUTBOX[("3. Outbox")]
    OUTBOX --> PUB["4. Publisher"]
    PUB -->|"basic.publish"| EX["5. Exchange"]
    EX -->|"Binding + routing key"| Q[("6. Queue / storage")]
    Q -->|"basic.deliver"| CON["7. Consumer"]
    CON --> DB2[("8. Consumer DB / API")]
    CON -.->|"basic.ack / nack"| Q
    EX -.->|"basic.return khi mandatory"| PUB
    Q -.->|"Publisher confirm từ broker"| PUB
```

Trong sơ đồ, các số thể hiện **điểm kiểm soát**, không nhất thiết là những component phải triển khai độc lập. Publisher có thể publish ngay trong một service không dùng outbox; chính việc bỏ outbox sẽ tạo ra một khoảng trống đáng quan tâm khi DB commit và publish không nằm trong một transaction.

| Chặng | Ai đang có trách nhiệm? | Dấu hiệu cần quan sát | Một rủi ro nổi bật |
| --- | --- | --- | --- |
| Trước khi phát event | Producer/DB nghiệp vụ | Transaction commit, outbox record | DB đã commit nhưng event chưa được phát |
| Gửi qua connection | Publisher/client và mạng | Confirm pending, connection/channel state | Client ghi socket nhưng broker chưa chắc nhận |
| Route qua exchange | RabbitMQ topology | Binding, return/unroutable metrics | Exchange tồn tại nhưng không queue nào nhận |
| Lưu ở queue | Broker/queue type/storage | Confirm, durable, quorum, alarms | Node lỗi trước khi lưu bền vững; queue bị xóa/TTL |
| Giao cho consumer | Broker và connection consumer | Ready/unacked, delivery rate | Auto-ack làm broker bỏ trách nhiệm trước khi app xử lý |
| Thực thi nghiệp vụ | Consumer + DB/API bên ngoài | Business commit, processed-event ID | ACK trước commit hoặc commit xong nhưng ACK mất |
| Retry/dead-letter | Queue, policies, ứng dụng | Retry count, DLQ, return, backlog | DLX không có đích/transfer không an toàn, poison message bị drop |

**Không có một ACK duy nhất chứng minh cả đường đi đã thành công.** Cần quan sát ít nhất **xác nhận publish** và **xác nhận xử lý nghiệp vụ** ở hai đầu.

## 3. Ba mô hình giao nhận: thực tế hơn khẩu hiệu

| Mô hình | Ý nghĩa thực tế | Đổi lấy điều gì? | Ví dụ |
| --- | --- | --- | --- |
| **At-most-once** | Mỗi lần giao không chủ động được phục hồi khi chưa hoàn tất; message có thể mất | Giảm độ phức tạp, chấp nhận bỏ sót | Consumer `autoAck=true` rồi process crash |
| **At-least-once** | Giữ ý định gửi và sẵn sàng gửi/giao lại khi chưa có xác nhận chắc chắn | Có thể gặp duplicate | Outbox + publisher confirms + manual ACK + retry |
| **Exactly-once *business effect*** | Với cùng event, side effect nghiệp vụ không bị thực hiện lặp trong phạm vi hợp đồng xác định | Cần unique key, transaction, idempotency/fencing/đối soát | Ghi hóa đơn kèm `processed_events(eventId)` trong cùng DB transaction |

RabbitMQ AMQP 0-9-1 có publisher confirms và consumer acknowledgements phục vụ an toàn dữ liệu, nhưng **không cung cấp transaction phân tán exactly-once tự động** bao trùm database producer, broker, consumer và mọi API ngoài. Một hệ thống thường thực hiện **at-least-once delivery + idempotent processing**, để đạt *exactly-once effect* cho phần nghiệp vụ có thể kiểm soát.

### Đừng đánh đồng bảo đảm của từng chặng

- **Publisher confirm ACK:** broker xác nhận xử lý lần publish, theo đặc điểm routing/queue; không chứng minh consumer đã commit.
- **Consumer ACK:** broker được phép kết thúc trách nhiệm giao một delivery ở queue đó; không chứng minh consumer đã commit **nếu code ACK sai thời điểm**.
- **Persistent message:** một thuộc tính lưu trữ liên quan đến queue type; không tự ngăn expire, overflow, purge hay ACK sớm.
- **Quorum queue:** nâng khả năng chống lỗi dữ liệu nhờ replication/consensus; không có nghĩa message được sao chép tới mọi node hay không bao giờ bị dead-letter/drop.
- **Idempotent consumer:** ngăn side effect trùng theo khóa nghiệp vụ; không tự tạo lại một event producer chưa hề phát.

## 4. Điểm mất dữ liệu số 1: DB đã commit nhưng chưa có event

Giả sử API tạo đơn hàng thực hiện:

```java
orderRepository.save(order); // DB đã commit trong một transaction riêng.
rabbitTemplate.convertAndSend(
        "orders.events", "orders.created", event);
```

Nếu process chết **sau khi transaction DB commit nhưng trước khi publish**, đơn hàng có trong DB nhưng Billing, Audit và các subscriber có thể **không bao giờ nhận sự kiện**. Publisher confirm không cứu được, bởi **chưa có lần publish nào** để xác nhận.

Một lỗi khác xảy ra khi code thực hiện publish trước rồi DB transaction rollback. Consumer có thể đã nhìn thấy `orders.created` mặc dù đơn hàng cuối cùng không tồn tại. Do đó, **thứ tự gọi hai phương thức không tạo ra atomicity**.

### Transactional outbox: lưu ý định phát cùng dữ liệu nghiệp vụ

Thay vì cố gắng ghép DB transaction với kết nối RabbitMQ thành một transaction phân tán, ứng dụng ghi **đơn hàng và outbox event trong cùng DB transaction**:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Producer Database
    participant W as Outbox Worker
    participant R as RabbitMQ
    API->>DB: BEGIN
    API->>DB: INSERT order + INSERT outbox(eventId)
    API->>DB: COMMIT
    Note over DB: Event READY tồn tại bền vững cùng order
    W->>DB: Claim outbox event
    W->>R: basic.publish(eventId)
    R-->>W: confirm ACK hoặc NACK/return
    W->>DB: Ghi trạng thái attempt
```

Nếu API crash trước commit, cả order và outbox cùng rollback. Nếu API crash sau commit, outbox record vẫn còn để worker khác tiếp tục gửi. Điều này giải quyết **không mất ý định publish** khi process chết ở ranh giới DB → RabbitMQ.

**Nhưng outbox vẫn có duplicate window:** broker có thể đã nhận publish, gửi confirm ACK, rồi worker chết trước khi đánh dấu outbox `CONFIRMED`. Lần chạy sau worker sẽ publish lại. Vì vậy outbox **cần** consumer idempotent, không thay thế nó.

Ví dụ schema:

```sql
CREATE TABLE outbox_events (
    event_id           VARCHAR(100) PRIMARY KEY,
    event_type         VARCHAR(120) NOT NULL,
    exchange_name      VARCHAR(200) NOT NULL,
    routing_key        VARCHAR(200) NOT NULL,
    payload_json       TEXT NOT NULL,
    status             VARCHAR(30) NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMP,
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);
```

Các bảng thực tế cần transaction, locking/lease, chỉ mục theo `status/next_attempt_at`, retention và kiểm soát truy cập. Không dùng outbox làm nơi chứa token hoặc dữ liệu nhạy cảm không cần thiết.

## 5. Điểm số 2: publisher tưởng “gửi xong” vì API trả về

`basic.publish` gửi dữ liệu vào AMQP channel. Một lời gọi `channel.basicPublish(...)` trả về bình thường có thể chỉ cho thấy client đã chấp nhận/ghi dữ liệu vào đường gửi, **không tự chứng minh broker đã xử lý và lưu message**. Kết nối có thể mất giữa đường; node có thể gặp sự cố; các confirm có thể chưa tới.

### Hai kịch bản giống nhau từ góc nhìn publisher

```text
Kịch bản A
  Publisher -> mạng đứt -> broker chưa nhận message
  Publisher không thấy confirm

Kịch bản B
  Publisher -> broker nhận và lưu message -> broker gửi confirm
  Mạng đứt trước khi confirm tới publisher
  Publisher vẫn không thấy confirm
```

Trong cả hai trường hợp, producer quan sát **UNKNOWN**, không thể kết luận chắc chắn “đã gửi” hay “chưa gửi”.

### Publisher confirms + lưu trạng thái từng attempt

Bật confirm mode bằng `channel.confirmSelect()` trong RabbitMQ Java Client, hoặc correlated publisher confirms trong Spring AMQP. Mỗi event nên có:

- **`eventId` ổn định** qua các lần thử gửi.
- **`attemptId` riêng** cho từng lần publish.
- **Trạng thái attempt** như `IN_FLIGHT`, `CONFIRMED`, `NACKED`, `RETURNED`, `UNKNOWN`.
- **Retry có backoff/jitter và giới hạn tốc độ**, không retry đồng loạt vô hạn.
- **Idempotent consumer**, vì retry sau UNKNOWN có thể phát cùng event hai lần.

| Tín hiệu | Kết luận hợp lý | Không được kết luận |
| --- | --- | --- |
| Publisher confirm ACK | Broker xác nhận publish theo semantics của RabbitMQ | Mọi queue đích đều đã có business commit |
| Publisher confirm NACK | Broker báo kết quả âm cho lần publish | Consumer đã reject message |
| `basic.return` khi `mandatory=true` | Publish không tới queue đích theo quy tắc mandatory | Broker chưa hề nhận publish |
| Confirm timeout hoặc connection mất | Kết quả chưa rõ; có thể đã lưu | Message chắc chắn chưa vào queue |
| `basicPublish` trả về không lỗi | Lời gọi local hoàn thành | Message chắc chắn đã lưu bền vững |

Đặc biệt, một message **unroutable** có thể nhận **`basic.return` rồi vẫn nhận publisher confirm ACK**. Vì vậy, để đạt yêu cầu “đã đến ít nhất một queue”, cần theo dõi **mandatory return và confirm**.

## 6. Điểm số 3: exchange tồn tại nhưng message không tới queue

Publisher gửi tới **exchange**, không mặc nhiên gửi trực tiếp tới một queue. RabbitMQ dùng exchange type và bindings để quyết định queue nào nhận message.

Ví dụ topic exchange `orders.events`:

```text
Binding 1:
  orders.events --[orders.created]--> billing.orders

Binding 2:
  orders.events --[orders.*]--> audit.orders

Publisher gửi:
  exchange   = orders.events
  routingKey = payments.completed

Kết quả nếu chỉ có hai binding trên:
  Không queue nào khớp routing key.
```

Với `mandatory=false`, broker có thể bỏ message không route được (nếu không có alternate exchange hữu ích) mà publisher không nhận return. **Publisher confirm vẫn có thể ACK** vì broker đã xử lý publish theo quy tắc routing.

Với `mandatory=true`, nếu cuối cùng không có queue nào nhận, broker gửi `basic.return`, thường có mã `312 NO_ROUTE`. Publisher phải đăng ký return listener/returns callback; chỉ bật cờ mandatory mà bỏ qua phản hồi **chưa đủ**.

| Nguyên nhân | Biểu hiện | Cách phòng ngừa |
| --- | --- | --- |
| Sai routing key với direct/topic | Queue dự kiến không tăng; có thể return | Contract định tuyến, kiểm tra binding, mandatory returns |
| Publisher dùng nhầm vhost | Exchange/queue giống tên nhưng ở không gian khác | Cấu hình vhost thống nhất, kiểm tra permission |
| Binding bị xóa hoặc chưa deploy | Publish không route hoặc route thiếu | Provision topology trước khi mở traffic; giám sát drift |
| Exchange không tồn tại | Thường channel-level `404 NOT_FOUND` | Kiểm tra exchange trước publish, không retry trên channel đã đóng |
| Alternate exchange route sang nơi khác | Không return nhưng business consumer đích không nhận | Xác định rõ AE và topology cuối |
| Fanout/topic có thêm queue mới | Dữ liệu đến nhiều queue hơn dự kiến | Kiểm tra quyền bind, contract, PII và chi phí lưu trữ |

**Mandatory chỉ phát hiện không có queue đích nào theo kết quả routing**, chứ không chứng minh message đã vào **đúng queue nghiệp vụ mong muốn**. Nếu exchange có binding nhầm đến queue khác, publish vẫn có thể routable. Cần kiểm thử topology end-to-end.

## 7. Điểm số 4: queue hoặc message không bền vững

Một message đã được route tới queue nhưng có thể vẫn bị mất khi node restart, storage lỗi hoặc queue bị xóa, tùy queue type và cấu hình lưu trữ.

### Ba khái niệm phải kết hợp

| Thành phần | Cấu hình/khái niệm | Điều được bảo vệ | Điều không tự bảo vệ |
| --- | --- | --- | --- |
| **Queue durable** | `queueDeclare(name, true, ...)` | Định nghĩa queue tồn tại qua restart theo semantics queue | Mỗi message bên trong đều bền vững |
| **Message persistent** | `deliveryMode=2` | Yêu cầu lưu message theo cơ chế của queue | Không loại bỏ cửa sổ trước confirm hoặc ACK sớm |
| **Publisher confirms** | `confirmSelect`, callbacks/future | Broker báo khi chấp nhận publish theo queue type và đường lưu | Consumer business transaction |
| **Quorum queue** | `x-queue-type=quorum` | Replication/consensus, chống một số lỗi node | Đa số thành viên không sẵn sàng, message bị discard/ACK/expire |

Với **classic queue**, muốn bảo vệ message quan trọng khi broker restart, cần xem xét queue durable, persistent message và publisher confirms. RabbitMQ có thể nhận message persistent nhưng **chưa xác nhận bền vững** tại thời điểm node hỏng; publish chưa confirm cần được producer theo dõi và gửi lại an toàn.

**Quorum queue** dựa trên Raft, ghi/replicate dữ liệu theo quy tắc loại queue và yêu cầu đa số thành viên để tiến triển ở những thao tác cần quorum. Không phải cứ cluster có ba node là mọi classic queue được sao chép ba nơi, và không phải mọi queue đều tự trở thành quorum queue.

### Một hàng đợi mất rồi có nghĩa gì?

- Queue **non-durable** có thể biến mất khi broker restart theo lifecycle của queue.
- Queue **exclusive/auto-delete** có thể bị xóa khi connection/consumer tương ứng biến mất theo điều kiện của loại queue.
- Queue bị **xóa thủ công**, `purge`, TTL/expiry hoặc overflow policy có thể làm dữ liệu không còn trong queue dù broker không có sự cố.
- Quorum queue không có đa số thành viên có thể **không phục vụ được**; phân biệt **tạm thời không truy cập** với **dữ liệu thực sự bị mất**.

Đừng kết luận “RabbitMQ làm mất message” chỉ vì `messages_ready=0`. Message có thể đang `unacknowledged`, đã được ACK, expired, dead-lettered, bị consumer xử lý rất nhanh hoặc bị route sang queue khác.

## 8. Điểm số 5: TTL, overflow, queue delete và các hành vi loại bỏ có chủ đích

Ngay cả khi mạng và đĩa đều khỏe, RabbitMQ vẫn có thể xóa/di chuyển message **đúng như chính sách đã cấu hình**.

| Chính sách/sự kiện | Hệ quả | Điều cần kiểm tra |
| --- | --- | --- |
| **Message TTL** hoặc per-message `expiration` | Message có thể expire khi còn ở queue | Giá trị TTL, thời gian chờ, có DLX không |
| **Queue length/byte limit** | Có thể drop-head hoặc reject publish tùy overflow strategy | `max-length`, `max-length-bytes`, `overflow` |
| **Quorum delivery limit** | Message bị giao lỗi nhiều lần có thể bị dead-letter/drop | `delivery-limit`, thông tin redelivery và chính sách DLX |
| **Queue TTL / queue expiry** | Queue không dùng có thể bị xóa theo điều kiện expiry | `expires`, lifecycle, consumer |
| **Auto-delete/exclusive queue** | Queue bị xóa theo vòng đời connection/consumer | Không dùng queue tạm cho công việc cần tồn tại khi service offline |
| **Queue purge/delete** | Message bị xóa theo thao tác quản trị | Audit permissions, change management, backup/replay |
| **Consumer reject không requeue** | Message dead-letter nếu DLX phù hợp, hoặc bị loại bỏ | `basic.nack(..., requeue=false)`, DLX và binding |

**Quan trọng:** với chiến lược `reject-publish` hoặc queue đầy, phía publish có thể thấy confirm NACK hoặc cơ chế phản hồi khác tùy kiểu queue/tình huống; cần đối chiếu semantics phiên bản và **đừng thay thông báo lỗi cụ thể bằng giả định “broker sẽ giữ message hộ ứng dụng”**.

### TTL không phải hàng đợi trì hoãn an toàn mặc định

Một số hệ thống dùng TTL và DLX để tạo retry delay. Cách này phải tính tới thứ tự expiry, khả năng định tuyến tới DLQ, giới hạn độ dài queue và kịch bản broker/target queue không khả dụng. Nếu message bị expire và không có đường dead-letter hợp lệ, nó có thể mất. TTL **không đảm bảo** “sau đúng N giây message sẽ được xử lý thành công”.

### Quorum delivery limit có thể khiến message bị loại bỏ

Ở các RabbitMQ release 4.x, quorum queues có những giới hạn delivery attempts mặc định/cấu hình có thể áp dụng. Nếu consumer liên tục NACK/requeue hoặc crash, message có thể đạt ngưỡng rồi đi vào DLX hoặc bị drop. **At-least-once delivery không đồng nghĩa retry vô hạn bằng mọi giá.** Cần chính sách rõ ràng cho poison messages, DLQ, cảnh báo và replay.

## 9. Điểm số 6: chuyển message sang dead-letter exchange không phải lúc nào cũng an toàn

Dead-lettering thường xảy ra khi consumer reject không requeue, message hết TTL, chạm delivery limit hoặc overflow theo ngữ nghĩa queue. RabbitMQ có thể **republish** message từ queue nguồn tới **dead-letter exchange (DLX)**. Đây là **một chặng publish mới** và có thể gặp lỗi định tuyến, storage hoặc target queue không khả dụng.

```mermaid
flowchart LR
    MAIN[("orders.jobs / source queue")] -->|"reject/expire/limit"| DLX["orders.dlx"]
    DLX -->|"binding"| DLQ[("orders.dead / target queue")]
    DLX -.->|"Không exchange/binding/target, mất quorum"| ERR["Rủi ro không chuyển được"]
    DLQ --> OPS["Điều tra / replay có kiểm soát"]
```

**Dead-letter không đồng nghĩa đã lưu vào DLQ**. Cần kiểm tra DLX tồn tại, binding đúng, queue đích có thể nhận và có quyền/cấu hình phù hợp.

### Default: chuyển DLX có thể theo at-most-once

Theo tài liệu RabbitMQ, kiểu dead-letter truyền thống **republish mà không có publisher confirms nội bộ**, rồi queue nguồn có thể loại message trước khi chắc chắn target queue nhận bền vững. Khi target queue đang không có quorum, bị lỗi hoặc không route được, message có thể mất trong quá trình chuyển.

**Quorum queues** có thể được cấu hình chiến lược dead-letter **at-least-once** khi phiên bản và điều kiện hỗ trợ, để giữ message ở source quorum queue cho đến khi internal dead-letter consumer nhận được confirms từ target. Điều này giảm một số rủi ro mất dữ liệu trong chuyển tiếp, nhưng **có thể tạo duplicate ở DLQ khi retry** và tăng sử dụng CPU/memory/storage.

| Chiến lược DLX | Hành vi chính | Đánh đổi |
| --- | --- | --- |
| **At-most-once dead-lettering** | Chuyển tiếp không đợi xác nhận bền vững từ mọi target theo cơ chế nội bộ | Đơn giản hơn, có cửa sổ mất message khi chuyển |
| **At-least-once dead-lettering trên quorum queue** | Giữ message nguồn đến khi chuyển an toàn theo confirms của target | Có thể trùng ở target, tốn tài nguyên, yêu cầu cấu hình thích hợp |

Với quorum at-least-once DLX, cần kiểm tra **`dead-letter-strategy=at-least-once`**, **`overflow=reject-publish`**, DLX hợp lệ và các giới hạn tương ứng của phiên bản RabbitMQ. Nếu chuyển sang `drop-head` hoặc đổi chiến lược về at-most-once, dữ liệu dead-letter đang pending có thể bị loại theo điều kiện được tài liệu mô tả. Không thay policy production khi chưa đánh giá backlog.

Đây là lý do DLQ **không được xem là kho dữ liệu vĩnh viễn mặc định**. Nó cần chính sách bảo vệ, retention, monitoring, quyền truy cập và quy trình replay không gây lặp side effect.

## 10. Điểm số 7: AMQP auto-ack làm broker bỏ trách nhiệm quá sớm

Với RabbitMQ Java Client:

```java
channel.basicConsume("billing.orders", true, callback, cancelCallback);
```

`autoAck=true` là **automatic acknowledgements/no-ack mode ở cấp AMQP**. Broker xem delivery đã hoàn tất khi gửi đi, **không chờ callback hoặc DB commit**. Nếu callback đang tạo hóa đơn mà process bị kill, message đã được broker coi là giao xong và **không còn delivery chưa ACK** để tự giao lại.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Billing consumer
    participant DB as Billing database
    Q->>C: basic.deliver(M1, autoAck=true)
    Note over Q: Không còn chờ explicit ACK
    C->>C: Bắt đầu xử lý M1
    Note over C: Process crash
    C--xDB: Chưa COMMIT
    Note over Q,DB: M1 không tự được redeliver
```

**Quorum queue + persistent message + publisher confirm không cứu được M1 trong trường hợp này**: broker đã hoàn tất nghĩa vụ delivery theo chế độ auto-ack.

### Spring AMQP: `AUTO` không phải AMQP auto-ack

| Chế độ | Thời điểm broker được ACK | Rủi ro |
| --- | --- | --- |
| Java Client `autoAck=true` | Không cần ACK riêng, broker coi delivery hoàn tất khi gửi | Mất công việc nếu app chết trước commit |
| Spring `acknowledge-mode: none` / `ackMode="NONE"` | Tương ứng AMQP no-ack | Cùng nguy cơ với autoAck=true |
| Spring `acknowledge-mode: auto` / `ackMode="AUTO"` | Container thường gửi ACK sau listener thành công | Tốt hơn nếu listener chỉ return **sau business commit** |
| Spring `acknowledge-mode: manual` / `ackMode="MANUAL"` | Code tự gọi `basicAck/basicNack` | Cần quản lý đúng thời điểm và channel/tag |
| Java Client `autoAck=false` | App tự gửi ACK/NACK | Có thể redeliver khi chưa ACK, vẫn cần idempotency |

**Cảnh báo:** nếu listener Spring AUTO chỉ gọi `executor.submit(...)` rồi return, container có thể ACK dù tác vụ chạy trong thread pool **chưa commit**. Điều đó tạo lại cùng lỗ hổng mất công việc như ACK sớm. Với xử lý async, cần future/completion được framework hỗ trợ và quản lý đúng, hoặc lưu job bền vững trước ACK.

## 11. Điểm số 8: ACK trước khi commit nghiệp vụ

Ngay cả khi dùng manual acknowledgement, code vẫn có thể sai:

```java
// KHÔNG AN TOÀN:
channel.basicAck(tag, false);
billingService.createInvoice(message); // Có thể lỗi sau khi ACK.
```

Nếu database lỗi sau `basicAck`, RabbitMQ đã nhận xác nhận và message có thể biến mất khỏi queue. Vì vậy **manual mode không tự động tạo bảo đảm dữ liệu**; quan trọng nhất là **thời điểm gửi ACK**.

Cách tổ chức an toàn hơn:

```text
receive message (autoAck=false)
  -> validate schema, eventId, authorization
  -> trong transaction:
       nếu event đã xử lý: không lặp side effect
       ngược lại: commit side effect + processed event marker
  -> sau khi transaction COMMIT: basic.ack trên đúng channel
  -> nếu lỗi tạm thời: retry có kiểm soát
  -> nếu lỗi cố định: reject không requeue + DLQ đã cấu hình
```

**Không gửi ACK trước transaction commit**, nhưng cũng không tự động ACK mọi exception rồi log. Nếu app nuốt exception và return thành công trong Spring AUTO, container có thể coi message đã xử lý xong.

### Lúc DB đã commit mà ACK mất: rủi ro chuyển từ “mất” sang “trùng”

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Billing DB
    participant B as Consumer B
    Q->>A: deliver M(eventId=evt-1)
    A->>DB: Commit invoice + processed(evt-1)
    DB-->>A: COMMIT OK
    Note over A,Q: Channel mất trước khi ACK được broker ghi nhận
    Q--xA: Connection/channel close
    Q->>B: Redeliver M
    B->>DB: Kiểm tra processed(evt-1)
    DB-->>B: Đã xử lý, bỏ qua side effect
    B-->>Q: basic.ack
```

Đây là một duplicate delivery **hợp lệ**. Thông điệp có thể đến nhiều lần trong mô hình at-least-once, nhưng nghiệp vụ chỉ được thay đổi trạng thái **một lần** nhờ unique key/transaction.

## 12. Điểm số 9: retry sai cách biến dữ liệu thành vòng lặp hoặc duplicate

Để xử lý lỗi tạm thời, consumer có thể dùng `basicNack(tag, false, true)` để yêu cầu requeue. Nếu downstream vẫn lỗi, message có thể quay lại ngay và tiếp tục fail, tạo **hot retry loop**, tăng CPU/network và chặn message hợp lệ.

Trong một mô hình khác, consumer nhận M1, publish M1 vào retry exchange rồi ACK M1 ở queue gốc. Nếu ACK queue gốc **trước khi lần republish được broker xác nhận**, queue retry không nhận thành công sẽ khiến M1 mất. Nếu republish đã thành công nhưng ACK gốc thất bại, M1 có thể xuất hiện **ở cả hai nơi**.

### Hai cửa sổ khi republish trước khi ACK

| Thứ tự | Kịch bản lỗi | Hệ quả |
| --- | --- | --- |
| **ACK nguồn → publish retry** | Process crash sau ACK nhưng trước publish | **Mất việc** nếu không có outbox |
| **Publish retry → ACK nguồn** | Publish retry thành công, ACK nguồn mất | **Duplicate**, cần idempotency |
| **Publish retry + publisher confirm → ACK nguồn** | Bảo vệ tốt hơn khỏi mất khi chuyển, nhưng ACK nguồn vẫn có thể mất | Có thể duplicate, cần idempotency |
| **Transactional outbox cho yêu cầu retry** | Lưu bền vững ý định republish trước ACK | Khả năng phục hồi tốt hơn, vẫn phải chống trùng |

Chọn retry strategy phù hợp với độ quan trọng message, queue type, dead-letter safety, giới hạn attempt và SLA. Không giả định “đã bật DLX” là retry được đảm bảo exactly-once.

### Poison messages và giới hạn giao lại

Với message schema sai, retry mãi không giúp ích. Nên dùng DLQ/quarantine với quyền phù hợp, ghi reason metadata không nhạy cảm, cảnh báo và có công cụ replay đã kiểm tra idempotency. Trên quorum queue, delivery limit có thể ngăn vòng lặp giao lại vô hạn nhưng cũng là **một điểm message bị loại bỏ** nếu không có DLX đích hoạt động.

## 13. Điểm số 10: consumer xử lý xong nhưng kết quả nghiệp vụ chưa thật sự bền vững

Một consumer có thể:

- Ghi dữ liệu vào cache trong RAM rồi ACK, nhưng cache mất khi node crash.
- Gửi request HTTP tới dịch vụ thanh toán, nhận timeout rồi ACK vì nhầm timeout với “đã xử lý”.
- Ghi file tạm vào filesystem trong container rồi ACK, nhưng file biến mất khi pod bị thay thế.
- Khởi chạy asynchronous task và ACK trước khi future hoàn tất.
- Commit vào một database nhưng chưa đảm bảo transaction chứa đủ thay đổi và processed marker.

Các trường hợp này không nhất thiết là RabbitMQ mất message bất thường; broker đã nhận ACK **theo hợp đồng mà ứng dụng chủ động gửi**. Lỗi nằm ở **định nghĩa “xử lý xong”** không đủ mạnh.

Trước khi ACK, hãy xác định **điểm hoàn tất bền vững**:

| Loại tác vụ | Điểm đủ để ACK có thể là | Điều cần thêm |
| --- | --- | --- |
| Tạo bản ghi DB | Transaction DB đã commit thành công | Unique event ID/idempotency |
| Gọi API có idempotency key | API xác nhận trạng thái yêu cầu theo contract | Đối soát kết quả khi timeout |
| Lưu object/file | Object đã lưu bền vững, checksum/metadata xác minh | Quyền, retention và khả năng đọc lại |
| Job chạy hàng giờ | Job/payload đã được ghi vào **durable job store** | Lease, checkpoint, fencing và worker recovery |
| Cập nhật hệ thống ngoài không có transaction chung | Đã có trạng thái/đối soát bền vững để retry an toàn | Saga, compensation hoặc reconciliation |

Không dùng “log đã in SUCCESS” làm bằng chứng. Cần quan sát dữ liệu trạng thái cuối ở **system of record**.

## 14. Ví dụ Java Client: publish có confirm và mandatory return

Ví dụ dưới đây chỉ là một phần của hệ thống an toàn: publisher phải lưu event trong outbox trước khi gọi hàm, broker/vhost đã có topology đúng và code cần đối soát confirm/return trước khi đánh dấu attempt. Mỗi attempt có một event ID ổn định.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class SafePublishAttempt {
    public enum Result { CONFIRMED, ROUTING_FAILED, UNKNOWN }

    public static Result publishOne(
            Channel channel, String eventId, String json) throws Exception {

        AtomicBoolean returned = new AtomicBoolean(false);

        // Chỉ dùng một publish/confirm wait trên một channel riêng
        // để minh họa; không đăng ký listener mới trên channel dùng chung.
        channel.addReturnListener((code, reason, exchange, key, props, body) -> {
            returned.set(true);
        });
        channel.confirmSelect();

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .build();

        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        try {
            channel.basicPublish(
                    "orders.events", "orders.created", true, props, bytes);
            channel.waitForConfirmsOrDie(5_000L);

            return returned.get()
                    ? Result.ROUTING_FAILED
                    : Result.CONFIRMED;
        } catch (TimeoutException | java.io.IOException failure) {
            // Timeout/I/O không chứng minh chắc broker đã hay chưa nhận.
            return Result.UNKNOWN;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Result.UNKNOWN;
        }
    }
}
```

Ví dụ dùng một channel riêng cho một attempt để tránh return listener toàn cục làm trộn kết quả nhiều event. Production phải theo dõi NACK riêng (hoặc phân loại exception chính xác), quản lý connection shutdown, không tạo channel mỗi event nếu throughput cao, và dùng **asynchronous confirms** khi cần. Nếu `waitForConfirmsOrDie` nhận NACK, hàm có thể báo lỗi khác với timeout; tùy phiên bản Java Client, cần đọc nguyên nhân cụ thể trước khi xếp attempt vào `NACKED` hay `UNKNOWN`. Đoạn code trên không phải implementation outbox hoàn chỉnh.

### Cần xử lý cả trường hợp không route

Publisher confirm ACK **có thể được gửi cho message unroutable**. `mandatory=true` cùng return listener mới giúp nhận thấy `NO_ROUTE`. Nếu exchange có alternate exchange, message có thể đi vào queue khác mà không return; vì vậy ứng dụng còn phải kiểm tra **topology contract** để biết đúng subscriber cần nhận hay không.

## 15. Ví dụ Java Client: consumer manual ACK sau khi commit

Một consumer xử lý một message ở chế độ `autoAck=false`, chỉ gửi ACK sau khi `BillingService` xác nhận transaction thành công:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class BillingConsumerLogic {
    public static DeliverCallback handler(
            Channel channel, BillingService billing) {

        return (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                // Hàm đồng bộ phải đảm bảo eventId, schema validation,
                // transaction DB + processed_events và commit trước khi return.
                billing.processIdempotently(delivery.getBody());
                channel.basicAck(tag, false);
            } catch (InvalidEventException invalid) {
                // Cần DLX/quarantine được cấu hình để tránh drop.
                channel.basicNack(tag, false, false);
            } catch (TransientProcessingException retryable) {
                // Retry/DLX có delay khi lỗi tạm thời; không tạo hot loop.
                channel.basicNack(tag, false, false);
            }
        };
    }
}
```

`BillingService`, `InvalidEventException` và `TransientProcessingException` là các thành phần ứng dụng tự định nghĩa. Đoạn callback có thể được đăng ký như sau:

```java
channel.basicQos(10); // Giới hạn delivery chưa ACK theo consumer.
channel.basicConsume(
        "billing.orders",
        false, // manual acknowledgements
        BillingConsumerLogic.handler(channel, billingService),
        consumerTag -> {});
```

**Những điều phải hoàn thiện trước khi dùng production:**

1. Xử lý các exception ngoài dự kiến mà không vô tình ACK/NACK hai lần.
2. Phân biệt DB timeout có thể đã commit với DB chắc chắn rollback; dùng event ID để đối soát.
3. Không ACK từ channel khác hoặc ACK lại tag cũ sau reconnect.
4. Khi `basicAck` ném I/O error, kết quả ACK có thể chưa rõ; message có thể redeliver.
5. Không NACK `requeue=false` nếu chưa có DLX/retention an toàn cho message cần retry.
6. Giới hạn prefetch và concurrency theo khả năng downstream.

## 16. Spring AMQP: producer confirm/return và listener ACK

### 16.1. Cấu hình publisher

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Đây là ví dụ thuộc tính Spring Boot phổ biến; cần đối chiếu Spring AMQP version, container factory và cấu hình TLS/vhost/permissions của môi trường. `acknowledge-mode: auto` của **Spring** thường khiến container ACK **sau khi listener hoàn tất thành công**; **không** đồng nghĩa `autoAck=true` ở tầng AMQP. Ngược lại Spring `NONE` tương ứng no-ack mode.

### 16.2. Producer dùng `CorrelationData`

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean attempt(String eventId, long attemptNo, String validJson)
            throws Exception {
        Message msg = MessageBuilder
                .withBody(validJson.getBytes(StandardCharsets.UTF_8))
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .build();

        CorrelationData correlation =
                new CorrelationData(eventId + ":" + attemptNo);
        template.send("orders.events", "orders.created", msg, correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);
        return confirm.isAck() && correlation.getReturned() == null;
    }
}
```

`attempt(...)` chỉ minh họa trả `true` khi quan sát confirm ACK và không có return, với **correlated returns + mandatory đã cấu hình đúng**. `false` không đủ phân biệt `NACKED` với `RETURNED`; exception/timeout cũng không được tự coi là “chưa gửi”. Production cần mô hình kết quả tường minh, lưu attempt/outbox và callback để xử lý mất kết nối, late confirm và lỗi routing. `messageId` phải ổn định qua retry; correlation attempt ID có thể khác.

### 16.3. Spring listener xác nhận sau commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class BillingListener {
    private final BillingService billing;

    public BillingListener(BillingService billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "AUTO")
    public void onMessage(byte[] bytes) {
        // Xác thực schema, eventId; transaction đồng bộ.
        billing.processIdempotently(bytes);
        // Chỉ khi method return thành công container mới ACK theo cấu hình.
    }
}
```

Nếu listener ném exception, container quyết định reject/requeue theo error handler, retry configuration và phiên bản. Đừng nuốt exception rồi return bình thường; và không `@Async` fire-and-forget khiến listener return trước khi transaction xong. Với Spring MANUAL, code phải ACK/NACK đúng channel và delivery tag.

## 17. Consumer idempotent: chấp nhận giao lại mà không thực hiện trùng

Publisher có thể retry vì UNKNOWN; consumer có thể nhận redelivery vì ACK mất. Cần **event ID ổn định** để cùng event được nhận diện.

```sql
CREATE TABLE processed_events (
    subscriber_name VARCHAR(100) NOT NULL,
    event_id        VARCHAR(100) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (subscriber_name, event_id)
);
```

Một transaction nghiệp vụ:

```text
BEGIN
    INSERT processed_events(subscriber="billing", eventId="evt-123")
    nếu key đã tồn tại:
        kết luận subscriber này đã xử lý event, không lặp side effect
    nếu insert thành công:
        tạo hoặc cập nhật invoice theo hợp đồng
COMMIT
basic.ack trên channel consumer
```

Transaction phải bảo vệ **cả processed marker lẫn business change**. Nếu insert processed marker rồi business update thất bại nhưng marker vẫn commit, event sẽ bị bỏ qua ở lần sau và công việc **mất về mặt nghiệp vụ**. Nếu side effect là gọi API bên ngoài DB, cần **idempotency key, saga hoặc reconciliation** thích hợp.

Với nhiều queue subscriber, khóa nên gồm `subscriber_name` và `event_id`. Billing xử lý xong không có nghĩa Audit cũng xử lý; nếu chia sẻ một global processed flag không đúng phạm vi, Audit có thể bỏ qua event mà nó chưa làm.

## 18. Một ma trận failure windows end-to-end

Giả sử producer tạo order và Billing tạo invoice. Bảng dưới đây là cách nhanh nhất để suy luận **mất, trùng hay chưa rõ**:

| Thời điểm xảy ra lỗi | Không có thiết kế bảo vệ | Thiết kế tốt hơn | Trạng thái cần chấp nhận |
| --- | --- | --- | --- |
| API crash sau DB commit, trước publish | Event không được phát | Producer transactional outbox | Outbox READY để worker tiếp tục |
| Client crash khi ghi socket | Không biết broker có nhận | Publisher confirms + outbox | UNKNOWN, retry an toàn |
| Broker nhận publish nhưng confirm không tới client | Publisher có thể retry trùng | Event ID ổn định + consumer idempotent | Duplicate delivery có thể xảy ra |
| Routing key không khớp | Message bị discard nếu không có đích | Mandatory return + topology contract | ROUTING_FAILED |
| Node chết trước ghi bền vững | Có thể mất message chưa confirm | Durable/persistent/quorum + confirms theo nhu cầu | Producer gửi lại publish chưa xác nhận |
| Queue bị xóa/expire/overflow | Message biến mất theo policy | Retention, DLX, reject strategy, monitoring | Có thể là discard có chủ đích |
| Consumer auto-ack rồi crash trước DB | Mất công việc | Manual/container-managed ACK sau commit | Redelivery nếu chưa ACK |
| Consumer commit DB, ACK mất | Giao lại có thể tạo invoice trùng | Processed event unique + transaction | At-least-once, duplicate-safe |
| Consumer lỗi, NACK requeue liên tục | Retry storm, chặn backlog | Backoff, DLX, delivery limit, alert | Bounded retry |
| Dead-letter target không khả dụng | Có thể mất message khi chuyển | Quorum at-least-once DLX khi phù hợp | Giữ nguồn, có thể duplicate target |
| Consumer job chạy hàng giờ, timeout | Channel/consumer bị thu hồi, giao lại | Checkpoint/job store/lease/fencing | Khôi phục theo workflow |
| Pod mất kết nối, queue quorum mất đa số | Queue tạm không phục vụ | HA và quorum health monitoring | Phân biệt unavailable và lost |

Điểm mấu chốt: **không có cấu hình một dòng nào bảo vệ hết tất cả hàng trong bảng**. Cần thiết kế theo chuỗi trách nhiệm từ producer đến consumer, kèm kiểm thử sự cố.

## 19. Quan sát mất dữ liệu phải dựa vào chứng cứ, không chỉ queue depth

Các chỉ số nên có:

| Tín hiệu | Câu hỏi được trả lời |
| --- | --- |
| Số outbox event READY/UNKNOWN/RETRY_WAIT và tuổi event lâu nhất | Có dữ liệu nghiệp vụ đã commit nhưng chưa có confirm không? |
| Publish attempt count, publisher confirm ACK/NACK, timeout | Broker có xác nhận đường gửi không? |
| Mandatory returns/unroutable count | Routing có đưa message tới ít nhất một queue không? |
| Exchange/queue binding drift | Topology hiện tại còn đúng hợp đồng không? |
| Queue `messages_ready` | Có backlog chưa giao không? |
| Queue `messages_unacknowledged` | Có delivery đã giao nhưng chưa ACK không? |
| Deliver/ack/redelivery/reject rates | Consumer xử lý đều hay đang retry/timeout? |
| Dead-letter count và DLQ backlog | Message lỗi có được giữ để điều tra không? |
| Queue/consumer count, consumer connection state | Consumer còn sống và đủ năng lực không? |
| Disk/memory alarms, blocked connections | Broker có từ chối/chặn publisher vì quá tải không? |
| Quorum leader/majority availability | Queue có đang thiếu quorum hay vừa failover không? |
| DB processed-events count, business error rate | Công việc nghiệp vụ thực sự thành công chưa? |

**Queue `ready=0`, `unacked=0` không chứng minh toàn bộ giao dịch đã thành công.** Message có thể đã được auto-ack, expired, drop theo policy, route khác queue, bị delete/purge, hoặc consumer xử lý xong thật. Chỉ số broker cần được đối soát với **business system of record**.

### Lệnh RabbitMQ cơ bản

```bash
# Exchange và binding trong vhost đang kiểm tra.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Kiểm tra queue, durability, arguments, backlog và consumer.
rabbitmqctl list_queues -p / name type durable arguments messages_ready messages_unacknowledged consumers

# Trạng thái connection và node/cluster.
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Tùy RabbitMQ release, tên cột và kiểu queue/metrics khả dụng có thể khác nhau. RabbitMQ Management/Prometheus nếu được bật giúp quan sát publish, return, confirm, queue depth và resource alarms. Không đọc payload production hoặc dump headers chứa dữ liệu nhạy cảm chỉ để kiểm tra độ tin cậy.

## 20. Runbook: “message mất” phải điều tra từ đầu đến cuối

Khi Billing báo không tạo hóa đơn cho order `O-1001`, hãy đi theo thứ tự:

1. **Xác minh DB producer:** order đã commit chưa? Có outbox event tương ứng `eventId` không? Nếu không, lỗi có thể nằm ở ranh giới nghiệp vụ → phát event.
2. **Xác minh publisher:** attempt nào đã gửi? Có confirm ACK, NACK, return hay UNKNOWN? Callback có được bật trước publish không? Event ID có ổn định khi retry?
3. **Xác minh topology:** publisher dùng đúng vhost, exchange, routing key, bindings, alternate exchange và permissions? Có queue đích đúng contract không?
4. **Xác minh queue:** queue còn tồn tại, durable/type phù hợp, có TTL/max-length/delivery limit/purge hoặc auto-delete nào? Có mất majority/quorum hoặc disk alarm không?
5. **Xác minh delivery:** consumer có đăng ký và `autoAck`/ack mode thực tế là gì? Có message `unacknowledged`, redelivery hay consumer timeout không?
6. **Xác minh business commit:** invoice đã được tạo chưa, processed-event marker có đúng transaction không? Có lỗi API/DB hoặc async task chưa hoàn tất nhưng listener đã ACK không?
7. **Xác minh retry/DLX:** message có đi vào retry queue/DLQ, bị dead-letter sai routing hoặc hết retention không?
8. **Đối soát trạng thái:** phân loại `NOT_CREATED`, `UNKNOWN`, `UNROUTABLE`, `IN_QUEUE`, `IN_FLIGHT`, `PROCESSED` hoặc `DEAD_LETTERED` dựa trên chứng cứ.
9. **Khôi phục có kiểm soát:** chỉ replay bằng `eventId` gốc sau khi đã bật idempotency; tránh tạo invoice thứ hai.
10. **Phòng ngừa tái diễn:** sửa ranh giới lỗi, bổ sung metrics/test crash, runbook và quyền kiểm soát thay đổi topology/policies.

### Tránh các thao tác “chữa nhanh” làm hại thêm

- Không `purge` hoặc xóa queue đang có message production chỉ vì muốn reset backlog.
- Không chuyển mọi queue sang auto-ack để chỉ số `unacked` giảm về 0.
- Không tăng TTL/retention hoặc tắt delivery limit vô hạn mà không đánh giá lưu trữ/chi phí.
- Không retry mọi event UNKNOWN với event ID mới.
- Không dùng DLQ không có retention, permissions và quy trình replay rồi gọi đó là đảm bảo lưu.
- Không xem publisher confirm ACK là bằng chứng Billing đã hoàn tất.

## 21. Bài thực hành có kiểm soát

### Lab A — DB commit nhưng chưa publish

Tạo một service demo ghi order và outbox record trong cùng DB transaction. Cho process dừng ngay sau commit. Khởi động worker outbox và chứng minh event vẫn được publish. So sánh với luồng chỉ `save(order)` rồi `convertAndSend(...)` không dùng outbox.

### Lab B — Publish unroutable

Tạo topic exchange với binding chỉ nhận `orders.created`. Gửi `orders.cancelled` với `mandatory=true` và return callback. Quan sát `basic.return`; nếu bật confirms, phân biệt return với confirm ACK. Sửa binding rồi gửi lại.

### Lab C — Consumer auto-ack bị kill

Trên vhost lab, gửi synthetic event rồi chạy consumer `autoAck=true`, giả lập xử lý chậm. Dừng process trước khi ghi kết quả. Kiểm tra queue không có unacked để redeliver và đối chiếu DB nghiệp vụ chưa có dữ liệu.

### Lab D — Manual ACK bị mất

Chạy consumer `autoAck=false`, commit processed-event marker + business row, rồi cắt connection trước ACK trên môi trường thử nghiệm. Cho worker khác nhận redelivery. Chứng minh database chỉ có **một** business effect nhờ unique key.

### Lab E — TTL và dead-letter

Tạo queue thử nghiệm có TTL rất ngắn, DLX và DLQ được provision rõ. Gửi một event rồi không cho consumer đọc trước expiry. Xác minh message đi đâu; sau đó cố tình xóa binding DLX **chỉ trong lab** để thấy vì sao “có DLX” vẫn chưa đủ khi không route được.

### Lab F — Queue bị quá tải

Kiểm thử `max-length` cùng `drop-head` hoặc `reject-publish` trên vhost cô lập, với đủ quyền. Đo số publish được xác nhận, số bị loại và queue depth. Không gây memory/disk alarm trên broker production.

### Lab G — Republish retry và duplicate

Cho consumer nhận M1 rồi publish M1 vào retry queue; cố ý mất kết nối trước ACK nguồn. Với consumer idempotent, chứng minh side effect không bị nhân đôi dù có delivery ở cả nguồn và retry.

### Lab H — Quorum queue và node failure

Trên cluster lab đủ thành viên quorum, bật publisher confirms, theo dõi message đã confirm và chưa confirm, sau đó mô phỏng một node lỗi theo quy trình test. Phân biệt trường hợp queue tạm không khả dụng, confirm UNKNOWN và dữ liệu được giữ nhờ quorum. Không làm thay đổi cluster production để thử nghiệm.

## 22. Câu hỏi tự kiểm tra

1. Vì sao gọi `basicPublish` xong không chứng minh broker đã lưu message?
2. Producer đã commit order nhưng crash trước publish. Publisher confirm có cứu event chưa gửi không? Cơ chế gì xử lý khoảng trống này?
3. Vì sao publisher thiếu confirm phải phân loại UNKNOWN chứ không chắc chắn “chưa gửi”?
4. `mandatory=true` phát hiện tình huống nào? Nó có bảo đảm message đã vào đúng queue nghiệp vụ không?
5. Queue durable, persistent message, publisher confirms và quorum queue giải quyết những lớp bảo vệ nào khác nhau?
6. Một quorum queue có thể tự khôi phục message đã bị ACK bởi consumer auto-ack không?
7. TTL, queue max-length, auto-delete, purge và delivery limit là các điểm dữ liệu có thể biến mất thế nào?
8. Vì sao dead-letter không đồng nghĩa message đã lưu chắc chắn trong DLQ?
9. Khác biệt giữa at-most-once dead-lettering và quorum at-least-once dead-lettering là gì?
10. Spring `AcknowledgeMode.AUTO` khác Java Client `autoAck=true` thế nào?
11. Nếu consumer ACK trước DB commit, khi DB lỗi broker có redeliver không?
12. Nếu DB commit trước khi ACK tới broker rồi connection mất, rủi ro là mất hay trùng?
13. Tại sao transactional outbox vẫn cần consumer idempotent?
14. Một queue ready=0/unacked=0 có chứng minh mọi event đã xử lý xong không?
15. Khi republish message vào retry queue, thứ tự ACK nguồn và confirm đích ảnh hưởng thế nào tới mất/trùng?
16. Khi nhiều queue cùng exchange nhận một event, Billing ACK có xác nhận Audit đã xử lý không?
17. Vì sao dùng `eventId` mới mỗi lần retry làm giảm khả năng chống trùng?
18. Những chỉ số nào cần có ngoài RabbitMQ metrics để chứng minh nghiệp vụ thực sự hoàn tất?

## 23. Tài liệu tham khảo

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lỗi mạng, xác nhận, trách nhiệm của producer/broker/consumer và at-least-once delivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual/automatic ACK, requeue, confirm và ý nghĩa các tín hiệu.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): an toàn phía publish, return/confirm, recovery và routing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limit, dead-letter strategies và các giới hạn của at-least-once dead-lettering.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): nguy cơ trong chuyển dead-letter và publisher confirms nội bộ.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): các giới hạn liên quan queue, delivery và retention.

## 24. Ghi nhớ

**Mất dữ liệu có thể xảy ra ở mọi ranh giới: trước khi publish, trong mạng, tại routing, trong storage/policy của queue, lúc giao cho consumer và ngay cả sau khi consumer bắt đầu làm việc.** Một message đã được broker xác nhận publish chưa chắc đã tới đúng queue; một message đã tới queue chưa chắc còn tồn tại qua restart nếu cấu hình không phù hợp; một message đã giao cho consumer chưa chắc đã được nghiệp vụ commit.

Muốn bảo vệ dữ liệu quan trọng, hãy kết hợp **transactional outbox ở producer**, **publisher confirms cùng mandatory returns**, **queue type và durability phù hợp**, **manual hoặc container-managed ACK sau commit**, **retry/DLQ có giới hạn**, **consumer idempotency** và **giám sát trạng thái nghiệp vụ**. Chấp nhận rằng retry có thể tạo duplicate và một số lần gửi có kết quả UNKNOWN; nhiệm vụ của thiết kế là **không mất ý định xử lý đã commit và không tạo side effect trùng**, chứ không phải giả định broker tự cung cấp exactly-once end-to-end.
