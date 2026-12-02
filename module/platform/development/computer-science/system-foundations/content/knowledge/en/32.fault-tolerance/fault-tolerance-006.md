# Hàng đợi bền vững, xác nhận thông điệp và phục hồi bên xử lý

Trong một hệ thống phân tán, producer thường gửi công việc tới message broker hoặc queue để consumer xử lý bất đồng bộ. Cách tổ chức này giúp tách thời điểm gửi khỏi thời điểm xử lý, hấp thụ tải tăng đột biến và cho phép mở rộng số worker. Nhưng để hệ thống chịu được lỗi, cần trả lời ba câu hỏi: thông điệp có còn sau khi broker khởi động lại không, producer biết khi nào broker đã nhận an toàn, và consumer phải làm gì nếu tiến trình chết giữa lúc xử lý?

Ba cơ chế nền tảng là **durable queue/message persistence**, **acknowledgement (xác nhận)** và **consumer recovery (phục hồi bên xử lý)**. Chúng phối hợp để giảm nguy cơ mất thông điệp và khôi phục công việc sau sự cố. Tuy nhiên, ack không tự động bảo đảm một tác vụ chỉ được thực hiện đúng một lần: nếu consumer hoàn tất tác động nghiệp vụ rồi chết trước khi ack, broker có thể gửi lại thông điệp. Vì vậy, thiết kế thực tế thường kết hợp at-least-once delivery với xử lý idempotent.

## 1. Producer, broker, queue và consumer

Một message queue thường có các thành phần:

- **Producer:** ứng dụng tạo và gửi thông điệp.
- **Broker:** dịch vụ nhận, lưu trữ, định tuyến và phân phối thông điệp.
- **Queue hoặc log:** nơi giữ thông điệp chưa được xử lý/hoàn tất theo mô hình của broker.
- **Consumer:** ứng dụng nhận thông điệp và thực hiện công việc.
- **Acknowledgement (ack):** tín hiệu cho broker biết một bước giao nhận hoặc xử lý đã đạt tới mốc xác định.

```mermaid
flowchart LR
    P[Producer] -->|Publish message| B[Message broker]
    B --> Q[(Durable queue / log)]
    Q -->|Deliver| C[Consumer]
    C -->|Ack / commit progress| B
    C --> DB[(Database / external service)]
```

Producer và consumer không cần hoạt động cùng lúc. Broker có thể giữ thông điệp trong lúc consumer tạm dừng, khởi động lại hoặc đang xử lý các thông điệp trước đó.

Queue là một mô hình hàng đợi công việc; log phân vùng như Kafka có cách lưu và theo dõi tiến độ khác. Các nguyên tắc về durability, acknowledgement, retry và phục hồi vẫn liên quan, nhưng tên gọi và semantics cụ thể khác nhau giữa sản phẩm.

## 2. Durable queue và persistent message là hai khái niệm khác nhau

**Durable queue** mô tả khả năng metadata/cấu trúc queue tồn tại qua lần broker khởi động lại. **Persistent message** mô tả yêu cầu lưu bản thân thông điệp vào storage bền vững thay vì chỉ giữ trong RAM.

Hai khái niệm này không thay thế nhau:

| Queue | Message | Ý nghĩa khái quát |
| --- | --- | --- |
| Durable | Persistent | Queue và message được cấu hình để tồn tại qua restart theo semantics broker. |
| Durable | Transient/non-persistent | Queue có thể còn sau restart nhưng message có thể mất. |
| Non-durable | Persistent | Message persistence không bảo đảm queue metadata sẽ còn để phân phối lại sau restart. |
| Non-durable | Transient | Cả cấu trúc queue và message đều có thể mất khi broker restart. |

Chi tiết phụ thuộc broker và loại queue. Ví dụ, trong RabbitMQ, muốn message tồn tại qua restart thường cần queue durable và message được publish với delivery mode persistent; publisher confirms giúp producer biết broker đã xử lý publish tới mốc xác nhận. Durable queue đơn lẻ không biến mọi message thành persistent.

Trong Kafka, dữ liệu được ghi vào partition log trên đĩa theo cấu hình retention và replication. Khái niệm queue durable theo kiểu RabbitMQ không ánh xạ trực tiếp sang Kafka; producer acknowledgement và consumer offset commit là hai mốc tiến độ khác nhau.

## 3. Điều gì làm cho thông điệp bền vững?

Để một message sống sót qua lỗi, hệ thống cần nhiều lớp bảo vệ:

1. **Broker nhận message:** broker chấp nhận publish theo giao thức.
2. **Ghi vào storage:** message hoặc log record được ghi theo chính sách persistence của broker.
3. **Replication (nếu có):** bản sao được truyền tới các node replica theo cấu hình.
4. **Xác nhận publisher:** broker báo producer rằng publish đã đạt mốc xác nhận được định nghĩa.
5. **Retention/queue policy:** message chưa xử lý không bị xóa do TTL, giới hạn dung lượng hoặc chính sách retention ngoài dự kiến.

Durability phụ thuộc cả cấu hình lẫn failure model. Một message được xác nhận có thể được bảo vệ trước process restart nhưng chưa chắc chịu được mất toàn bộ ổ đĩa, mất cả vùng hoặc cấu hình replica không đủ. Cần xác định rõ muốn chịu được loại lỗi nào.

### Ghi đĩa và xác nhận

Broker có thể gom nhiều lần ghi để tăng hiệu năng. Vì vậy, “đã nhận” và “đã được ghi bền vững theo tiêu chí của broker” không phải lúc nào cũng là cùng một thời điểm. Publisher confirm hoặc producer ack có semantics cụ thể theo broker, phiên bản và cấu hình; cần đọc tài liệu của hệ thống đang dùng.

Nếu producer chỉ gửi dữ liệu qua socket rồi đóng kết nối mà không chờ xác nhận, nó không biết broker đã nhận, lưu hay từ chối message. Khi kết nối đứt, producer có thể phải gửi lại và chấp nhận khả năng trùng lặp.

## 4. Publisher confirmation khác consumer acknowledgement

Hai hướng xác nhận thường bị nhầm:

| Cơ chế | Hướng | Trả lời câu hỏi |
| --- | --- | --- |
| Publisher confirm / producer ack | Broker → Producer | Broker đã nhận publish tới mốc xác nhận nào? |
| Consumer ack / offset commit | Consumer → Broker | Consumer đã xử lý hoặc ghi nhận tiến độ tới đâu? |

Publisher confirm không có nghĩa consumer đã xử lý message. Consumer ack cũng không chứng minh producer đã biết message được lưu bền vững. Hai mốc này bảo vệ hai đoạn khác nhau của luồng dữ liệu.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>B: Publish message
    B-->>P: Publisher confirm
    B->>C: Deliver message
    C->>C: Process message
    C-->>B: Consumer ack / commit offset
```

Trong RabbitMQ, publisher confirms và consumer acknowledgements là hai cơ chế độc lập. Trong Kafka, producer `acks` xác nhận việc ghi record theo cấu hình replication; consumer commit offset ghi nhận vị trí đã xử lý trong partition. Không nên gọi hai cơ chế đó chung chung là “ack message” mà không nói rõ chiều và ý nghĩa.

## 5. Consumer acknowledgement: khi nào nên ack?

Consumer ack báo cho broker rằng message đã được xử lý tới một mốc mà ứng dụng cam kết. Với công việc cần bảo toàn tác động nghiệp vụ, quy tắc an toàn phổ biến là:

1. Nhận message.
2. Kiểm tra định dạng và tính hợp lệ.
3. Thực hiện tác động nghiệp vụ bền vững, ví dụ commit transaction vào database.
4. Chỉ sau khi tác động đã commit thành công, gửi ack hoặc commit offset.

Nếu ack trước khi lưu kết quả, consumer có thể chết ngay sau ack và broker sẽ không gửi lại message; công việc bị mất. Nếu lưu kết quả trước rồi chết trước ack, broker có thể gửi lại; công việc có thể chạy hai lần. Trường hợp thứ hai thường được ưu tiên vì có thể xử lý bằng idempotency.

```mermaid
flowchart TD
    A[Receive message] --> B[Validate]
    B --> C[Apply business effect]
    C --> D{Durable transaction committed?}
    D -->|Yes| E[Ack / commit offset]
    D -->|No| F[Do not ack; retry or route to failure handling]
    E --> G[Broker may remove/advance past message]
```

“Xử lý xong” phải được định nghĩa rõ. Nếu consumer gọi một dịch vụ bên ngoài, chỉ nhận HTTP 200 có thể chưa đủ nếu dịch vụ đó xử lý bất đồng bộ hoặc chưa commit dữ liệu. Hợp đồng giữa các hệ thống cần xác định ack được gửi sau mốc bền vững nào.

## 6. At-most-once, at-least-once và effectively-once

Delivery semantics mô tả cách hệ thống xử lý lỗi và gửi lại message:

| Semantics | Cách làm điển hình | Đánh đổi |
| --- | --- | --- |
| At-most-once | Ack/commit trước khi xử lý hoặc không retry | Không xử lý trùng do redelivery, nhưng có thể mất công việc nếu consumer chết sau ack. |
| At-least-once | Xử lý trước, ack/commit sau khi thành công | Giảm nguy cơ mất message, nhưng có thể xử lý trùng nếu chết trước ack. |
| Effectively-once | At-least-once kết hợp idempotency, deduplication hoặc transaction phù hợp | Có thể đạt hiệu ứng nghiệp vụ như một lần trong phạm vi được bảo vệ; cần thiết kế trạng thái và khóa trùng. |

**Exactly-once** là cụm từ cần dùng cẩn thận. Một broker có thể cung cấp exactly-once semantics trong một phạm vi nhất định, chẳng hạn xử lý và ghi kết quả trong cùng hệ sinh thái transaction của broker. Khi tác động còn bao gồm database, email, thanh toán hoặc API bên ngoài, việc đảm bảo toàn bộ chuỗi chỉ xảy ra đúng một lần thường cần phối hợp transaction hoặc idempotency ở phía hệ thống đích.

Không có cách ack nào tự loại bỏ mọi cửa sổ lỗi giữa broker và tác động bên ngoài.

## 7. Cửa sổ lỗi giữa xử lý và ack

Giả sử consumer nhận `message-42`, cập nhật đơn hàng trong database rồi gửi ack. Có các điểm lỗi khác nhau:

| Thời điểm consumer gặp lỗi | Điều gì có thể xảy ra? | Cách giảm rủi ro |
| --- | --- | --- |
| Trước khi bắt đầu xử lý | Message chưa ack; broker có thể giao lại. | Redelivery và retry. |
| Trong lúc xử lý, trước commit | Transaction có thể rollback; message chưa ack. | Transaction DB và redelivery. |
| Sau commit DB, trước ack | DB đã thay đổi nhưng broker chưa ghi nhận ack; message có thể giao lại. | Idempotency/deduplication. |
| Sau ack | Broker có thể loại message/tiến offset; nếu tác động chưa bền vững thì công việc có thể mất. | Ack chỉ sau commit bền vững. |

Đây là lý do thiết kế thường chấp nhận duplicate delivery và làm cho việc xử lý lặp lại an toàn.

## 8. Idempotent consumer và chống xử lý trùng

Một thao tác **idempotent** có cùng kết quả quan sát được khi thực hiện một lần hoặc nhiều lần với cùng đầu vào.

Ví dụ, đặt trạng thái đơn hàng thành `SHIPPED` có thể idempotent nếu thao tác chỉ cập nhật trạng thái tới giá trị đó. Cộng thêm 100 điểm vào tài khoản không idempotent nếu mỗi lần nhận message đều cộng thêm lần nữa.

### Dùng message ID và bảng inbox

Producer gắn một ID ổn định cho mỗi sự kiện, chẳng hạn `event_id`. Consumer lưu ID đã xử lý cùng tác động nghiệp vụ trong một transaction database:

```text
BEGIN DATABASE TRANSACTION

inserted = INSERT INTO processed_messages (consumer_name, message_id)
           VALUES ('billing-worker', 'event-42')
           ON CONFLICT DO NOTHING
           RETURNING message_id

IF inserted contains a row:
    UPDATE invoices
    SET status = 'PAID'
    WHERE invoice_id = 9001

COMMIT
```

Đây là pseudocode mô tả luồng điều khiển; cú pháp `RETURNING` và cách kiểm tra kết quả insert tùy hệ quản trị cơ sở dữ liệu. Chỉ khi insert thực sự tạo bản ghi mới thì consumer mới cập nhật invoice. Khóa duy nhất trên `(consumer_name, message_id)` ngăn cùng consumer áp dụng lại một message đã xử lý.

Luồng đúng:

1. Bắt đầu DB transaction.
2. Thử ghi message ID vào bảng inbox với unique constraint.
3. Nếu ID đã tồn tại, bỏ qua tác động nghiệp vụ vì message đã được xử lý trước đó.
4. Nếu ID mới, thực hiện thay đổi nghiệp vụ trong cùng transaction.
5. Commit transaction.
6. Ack message với broker.

Nếu consumer chết sau commit nhưng trước ack, message được giao lại. Lần xử lý sau thấy ID đã có trong inbox nên không lặp tác động, sau đó ack message.

### Idempotency key ở API bên ngoài

Nếu consumer gọi payment API, có thể gửi một idempotency key ổn định như `payment-order-9001`. Dịch vụ thanh toán cần lưu key và kết quả tương ứng để request lặp lại trả về kết quả cũ thay vì tạo giao dịch mới. Chỉ gửi cùng một key là chưa đủ nếu API đích không thực sự thực thi semantics idempotency.

## 9. Durable queue trong RabbitMQ

RabbitMQ minh họa rõ sự khác nhau giữa queue durability, message persistence, publisher confirms và consumer ack.

### Queue durable và message persistent

Khi khai báo queue, ứng dụng có thể đặt `durable=true`. Khi publish message, ứng dụng có thể đánh dấu delivery mode persistent. Để có khả năng khôi phục message qua broker restart, cần cấu hình phù hợp cho cả queue và message, đồng thời hiểu loại queue đang dùng.

Ví dụ khái niệm:

```text
Declare queue:
  name = orders
  durable = true

Publish message:
  delivery_mode = persistent
  body = {"order_id": 9001}
```

Publisher confirms cho producer biết broker đã xác nhận publish theo semantics của RabbitMQ. Nếu publisher mất kết nối trước khi nhận confirm, producer không biết message đã được broker chấp nhận hay chưa; có thể cần publish lại và dùng message ID/idempotency để xử lý duplicate.

### Consumer manual ack

Với manual acknowledgement, consumer chỉ ack sau khi xử lý thành công:

```text
on_delivery(message, delivery_tag):
    try:
        validate(message)
        database_transaction:
            apply_business_change(message)
            record_processed_id(message.id)
        basic_ack(delivery_tag)
    except TemporaryError:
        basic_nack(delivery_tag, requeue=true)
    except PermanentError:
        reject_or_route_to_dead_letter(message)
```

Đây là pseudocode, không phải API gọi nguyên văn cho mọi client library. Trong RabbitMQ, delivery tag gắn với channel; ack phải được gửi trên đúng channel đã nhận delivery. `basic.ack`, `basic.nack` và `basic.reject` có semantics riêng; tùy chọn requeue quyết định message có được đưa lại hàng đợi hay không.

Nếu channel hoặc connection đóng khi còn delivery chưa ack, broker có thể requeue các message đó để consumer khác nhận. Đây là cơ chế phục hồi phổ biến khi consumer crash.

### Prefetch và số message đang xử lý

QoS/prefetch giới hạn số delivery chưa ack mà broker gửi cho consumer. Prefetch quá cao có thể làm một consumer giữ nhiều message trong khi worker khác rảnh; prefetch quá thấp có thể giảm throughput khi xử lý có latency. Cần cân bằng theo thời gian xử lý, bộ nhớ và mức độ song song.

## 10. Kafka: offset commit thay cho ack từng message kiểu queue

Kafka lưu message thành record trong partition log. Consumer đọc theo offset và theo dõi tiến độ bằng cách commit offset. Offset đã commit thường biểu thị vị trí tiếp theo mà consumer group sẽ đọc lại khi khởi động hoặc rebalance.

Một điểm quan trọng: Kafka không dùng consumer ack từng message theo cùng mô hình RabbitMQ. Consumer thường poll một batch record, xử lý và commit offset. Commit quá sớm có thể bỏ qua record chưa xử lý; commit muộn có thể khiến record đã xử lý bị đọc lại.

Ví dụ một partition có offset 100, 101, 102:

```text
Read:    100  101  102
Process:  OK   OK   đang xử lý
Commit next offset = 102
```

Commit offset 102 cho biết consumer đã xử lý tới offset 101; khi khởi động lại, consumer bắt đầu từ 102. Nếu consumer commit 103 trước khi xử lý xong record 102 rồi crash, record 102 có thể bị bỏ qua.

### Auto commit và manual commit

- **Auto commit:** client tự commit offset theo cấu hình. Cách này tiện nhưng cần hiểu thời điểm commit so với xử lý batch.
- **Manual commit:** ứng dụng quyết định commit sau khi xử lý thành công. Cần tránh commit vượt qua record chưa hoàn tất trong cùng partition.

Với xử lý song song trong một partition, nếu record offset 105 hoàn tất trước 104, không nên commit offset 106 chỉ vì 105 đã xong. Commit đó có thể khiến khi restart bỏ qua 104. Ứng dụng cần theo dõi watermark liên tục đã hoàn tất theo thứ tự offset.

### Consumer group và rebalance

Kafka phân chia partition cho các consumer trong cùng group. Khi consumer chết, rời group hoặc số consumer thay đổi, group có thể rebalance và gán partition lại. Consumer mới tiếp tục từ committed offset. Record đã xử lý nhưng offset chưa commit có thể được xử lý lại; record đã commit nhưng chưa thực sự hoàn tất nghiệp vụ có thể bị mất khỏi luồng xử lý.

## 11. Visibility timeout trong Amazon SQS

Một mô hình queue khác là visibility timeout. Khi consumer nhận message từ SQS, message tạm thời không hiển thị cho consumer khác trong khoảng visibility timeout. Sau khi xử lý thành công, consumer gọi `DeleteMessage` để xóa message khỏi queue.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant Q as SQS queue
    C->>Q: ReceiveMessage
    Q-->>C: Message (ẩn trong visibility timeout)
    C->>C: Process message
    C->>Q: DeleteMessage sau commit
    Note over Q: Message được xóa khỏi queue
```

Nếu consumer không xóa message trước khi visibility timeout hết hạn, message có thể hiển thị lại và được giao cho consumer khác. Vì vậy, visibility timeout phải đủ dài cho thời gian xử lý dự kiến; với công việc dài, consumer có thể gia hạn visibility timeout theo cơ chế của dịch vụ.

Visibility timeout không phải khóa độc quyền tuyệt đối cho toàn bộ thời gian xử lý: nếu timeout hết hạn hoặc gia hạn thất bại, hai consumer có thể cùng xử lý một message. Idempotency vẫn cần thiết.

## 12. So sánh acknowledgement giữa các broker

| Hệ thống | Mốc producer | Mốc consumer | Cách phục hồi điển hình |
| --- | --- | --- | --- |
| RabbitMQ | Publisher confirms | Manual consumer ack/nack/reject | Delivery chưa ack được requeue khi channel/connection đóng; retry hoặc DLQ theo cấu hình. |
| Kafka | Producer `acks` và replication policy | Commit offset theo partition | Consumer group rebalance và đọc lại từ committed offset. |
| Amazon SQS | API gửi trả message ID khi dịch vụ chấp nhận request | `DeleteMessage` sau xử lý | Message xuất hiện lại khi visibility timeout hết hạn nếu chưa xóa. |

Tên API khác nhau nhưng câu hỏi thiết kế giống nhau: producer biết message đã được chấp nhận ở mức nào, consumer xác nhận tiến độ sau mốc nào, và hệ thống khôi phục ra sao khi consumer biến mất.

## 13. Retry: xử lý lỗi tạm thời

Không phải mọi lỗi xử lý đều có cùng nguyên nhân:

- **Transient error:** timeout, lỗi mạng, dịch vụ phụ thuộc tạm thời quá tải; có thể thành công nếu thử lại.
- **Permanent error:** schema không hợp lệ, thiếu trường bắt buộc, dữ liệu không thể xử lý; retry liên tục thường không giúp ích.
- **Poison message:** message luôn làm consumer lỗi hoặc crash, có thể do dữ liệu độc hại, lỗi parser hoặc bug xử lý.

Một retry policy nên xác định:

- Số lần thử tối đa.
- Khoảng chờ giữa các lần thử.
- Exponential backoff và jitter.
- Lỗi nào được retry, lỗi nào chuyển sang DLQ.
- Thời hạn tối đa của message.
- Cách tránh retry storm khi dependency đang gặp sự cố.

### Exponential backoff

Thay vì retry liên tục, thời gian chờ có thể tăng theo số lần thất bại:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n) + jitter
\]

Trong đó `n` là số lần retry đã thực hiện. Jitter ngẫu nhiên giúp nhiều consumer không đồng loạt retry tại cùng thời điểm sau một outage.

Ví dụ delay cơ sở 1 giây, giới hạn 30 giây:

| Lần retry | Delay cơ sở trước jitter |
| ---: | ---: |
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |
| 6 trở đi | Tối đa 30 giây |

Không nên dùng vòng lặp retry nóng bên trong consumer mà giữ message unacked quá lâu nếu broker không hỗ trợ hoặc chính sách vận hành không phù hợp. Có thể dùng retry queue có delay, scheduled retry hoặc cơ chế retry của nền tảng.

## 14. Dead-letter queue (DLQ)

**Dead-letter queue (DLQ)** lưu message không thể xử lý theo luồng bình thường, ví dụ đã vượt số lần retry, bị reject không requeue hoặc hết TTL theo cấu hình dead-letter.

DLQ giúp:

- Ngăn poison message quay vòng vô hạn trong queue chính.
- Giữ lại payload và metadata để điều tra.
- Cho phép sửa lỗi dữ liệu hoặc code rồi redrive có kiểm soát.
- Theo dõi loại lỗi và tỷ lệ message thất bại.

Một DLQ cần có quy trình vận hành:

1. Ghi lại reason, thời điểm, consumer version và số lần thử.
2. Giới hạn quyền đọc vì payload có thể chứa dữ liệu nhạy cảm.
3. Đặt retention phù hợp để DLQ không đầy vô hạn.
4. Có công cụ xem, lọc, sửa hoặc redrive message.
5. Tránh redrive toàn bộ cùng lúc gây quá tải lại dependency.

DLQ không tự sửa lỗi. Nó chỉ cách ly message và hỗ trợ điều tra/phục hồi.

## 15. Retry queue và thứ tự thông điệp

Retry có thể làm thay đổi thứ tự xử lý. Giả sử cùng một đơn hàng có hai message:

```text
M1: OrderCreated
M2: OrderPaid
```

Nếu M1 lỗi tạm thời và được chuyển sang retry queue, M2 có thể được xử lý trước. Điều này có thể làm trạng thái nghiệp vụ không hợp lệ.

Các cách xử lý:

- Phân vùng theo aggregate/entity key để các message cùng entity đi theo một thứ tự.
- Giữ message sau chờ message trước trong cùng partition hoặc sequence.
- Thiết kế consumer kiểm tra version/sequence number trước khi áp dụng sự kiện.
- Đưa các sự kiện phụ thuộc vào cùng transaction hoặc workflow state machine.
- Chỉ dùng retry queue ngoài luồng chính khi thứ tự không quan trọng hoặc consumer có khả năng xử lý lệch thứ tự.

Thứ tự toàn cục trên queue phân tán thường ảnh hưởng throughput và khả năng mở rộng. Nhiều hệ thống chỉ cần thứ tự theo key, chẳng hạn theo `order_id`.

## 16. Transactional outbox: tránh mất sự kiện giữa database và broker

Một lỗi phổ biến xảy ra khi ứng dụng vừa ghi database vừa publish message:

1. DB commit thành công.
2. Ứng dụng crash trước khi publish.
3. Trạng thái nghiệp vụ đã đổi nhưng không có message để consumer khác biết.

Hoặc publish thành công rồi DB rollback, khiến message mô tả một thay đổi chưa tồn tại.

**Transactional outbox pattern** giải quyết vấn đề bằng cách ghi thay đổi nghiệp vụ và một bản ghi outbox trong cùng DB transaction:

```mermaid
flowchart TD
    A[Application command] --> B[DB transaction]
    B --> C[Update business tables]
    B --> D[Insert outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox relay]
    F --> G[Publish to broker]
    G --> H[Publisher confirm]
    H --> I[Mark outbox event sent]
```

Relay đọc các event chưa gửi, publish tới broker và đánh dấu đã gửi sau khi nhận confirm. Nếu relay crash sau publish nhưng trước khi đánh dấu, nó có thể publish lại; do đó consumer vẫn cần idempotency. Outbox ưu tiên bảo đảm event không bị bỏ quên giữa DB commit và publish, chấp nhận khả năng duplicate.

## 17. Transactional inbox và xử lý tác động nghiệp vụ

Outbox bảo vệ chiều phát event. **Inbox pattern** bảo vệ chiều nhận event bằng cách lưu message ID đã xử lý trong cùng transaction với thay đổi nghiệp vụ.

```mermaid
flowchart TD
    A[Receive message] --> B[Begin DB transaction]
    B --> C[Insert inbox ID with unique constraint]
    C --> D{ID mới?}
    D -->|No| E[Skip duplicate effect]
    D -->|Yes| F[Apply business update]
    E --> G[Commit]
    F --> G
    G --> H[Ack / commit broker progress]
```

Nếu transaction rollback, cả inbox ID và business update đều rollback. Nếu transaction commit rồi consumer crash trước ack, message được giao lại; unique constraint phát hiện duplicate và consumer có thể ack mà không lặp tác động.

Inbox chỉ bảo vệ tác động nằm trong cùng transaction database. Nếu consumer gọi một dịch vụ bên ngoài, cần idempotency key hoặc một workflow/outbox tiếp theo cho side effect đó.

## 18. Replication, quorum và failure domain

Durable message trên một node vẫn có thể mất nếu ổ đĩa hoặc máy chủ bị hỏng. Replication lưu bản sao trên nhiều node để giảm nguy cơ mất dữ liệu khi một node lỗi.

Các khái niệm cần phân biệt:

- **Replication factor:** số bản sao của dữ liệu.
- **Leader/follower:** node xử lý ghi hoặc điều phối replication theo mô hình broker.
- **Quorum:** số lượng thành viên cần tham gia để đạt một quyết định hoặc xác nhận an toàn.
- **Failure domain:** phạm vi có thể cùng hỏng, ví dụ process, máy, rack, availability zone hoặc region.
- **Acknowledgement policy:** điều kiện để producer nhận xác nhận publish.

Nhiều bản sao trên cùng một máy hoặc cùng một rack không bảo vệ tốt trước sự cố máy/rack. Cần phân tán replica theo failure domain phù hợp với yêu cầu sẵn sàng và chi phí.

Trong Kafka, producer `acks=all` yêu cầu leader chờ các replica trong tập in-sync replicas theo semantics của Kafka; `min.insync.replicas` đặt ngưỡng ISR tối thiểu để chấp nhận ghi khi cấu hình phù hợp. Cần tránh hiểu `acks=all` là mọi replica từng được cấu hình đều phải xác nhận bất kể trạng thái.

Trong RabbitMQ, quorum queues dùng replication dựa trên quorum để tăng khả năng chịu lỗi so với queue chỉ có một bản sao. Cần chọn loại queue, số replica và failure domain phù hợp; durable queue đơn lẻ không tương đương quorum replication.

Replication làm tăng độ bền và khả năng tiếp tục phục vụ khi node lỗi, nhưng tăng chi phí mạng, lưu trữ và có thể ảnh hưởng latency/availability khi quorum không đạt.

## 19. Consumer recovery sau crash hoặc restart

Khi consumer chết, broker hoặc consumer group cần xác định phần công việc nào chưa được xác nhận và giao lại cho worker còn sống.

### Quy trình phục hồi tổng quát

1. Phát hiện consumer mất kết nối, heartbeat timeout hoặc lease hết hạn.
2. Xác định delivery chưa ack hoặc offset chưa commit.
3. Đưa message trở lại trạng thái có thể giao, hoặc gán partition cho consumer khác.
4. Consumer mới đọc lại message/record từ mốc đã xác nhận gần nhất.
5. Consumer áp dụng idempotency để xử lý an toàn nếu tác động trước đó đã commit.
6. Sau khi xử lý thành công, ack/commit tiến độ mới.

```mermaid
flowchart TD
    A[Consumer đang xử lý] --> B[Process crash / connection lost]
    B --> C[Broker detects failure]
    C --> D[Unacked message requeue / partition reassignment]
    D --> E[New consumer receives or resumes]
    E --> F[Check message ID / idempotency]
    F --> G[Apply effect if not already applied]
    G --> H[Commit transaction]
    H --> I[Ack / commit offset]
```

Phục hồi không đồng nghĩa message chắc chắn được giao lại ngay lập tức. Thời gian phát hiện lỗi phụ thuộc heartbeat, connection timeout, visibility timeout, consumer group protocol và cấu hình broker.

### Restart có kiểm soát

Khi triển khai phiên bản mới hoặc shutdown bình thường, consumer nên:

1. Ngừng nhận message mới hoặc ngừng poll batch mới.
2. Chờ các tác vụ đang xử lý hoàn tất trong thời gian grace period.
3. Commit/ack những tác vụ đã hoàn tất.
4. Không ack tác vụ chưa hoàn tất; để broker giao lại sau khi đóng connection hoặc hết visibility timeout.
5. Đóng channel/client connection sạch sẽ.

Nếu shutdown vượt quá grace period, tiến trình có thể bị kill. Thiết kế idempotent giúp xử lý lại phần công việc chưa được xác nhận.

## 20. Visibility timeout, heartbeat và xử lý dài

Với queue dùng visibility timeout hoặc lease, thời gian ẩn message phải lớn hơn thời gian xử lý dự kiến hoặc được gia hạn định kỳ. Nếu xử lý lâu hơn timeout mà không gia hạn, broker có thể giao cùng message cho consumer khác trong khi consumer cũ vẫn đang chạy.

Với RabbitMQ, heartbeat/connection liveness và unacked delivery liên quan tới việc phát hiện consumer mất kết nối; prefetch và ack timeout (nếu cấu hình) ảnh hưởng hành vi giữ delivery. Với SQS, visibility timeout có thể được gia hạn bằng API phù hợp. Với Kafka, heartbeat và poll interval ảnh hưởng group membership và rebalance.

Các cơ chế này không giống nhau, nhưng đều cần một giới hạn thời gian để hệ thống nhận ra worker không còn tiến triển. Chọn timeout quá ngắn gây redelivery giả; quá dài khiến phục hồi sau crash chậm.

## 21. Backpressure và giới hạn số message đang xử lý

Nếu producer gửi nhanh hơn consumer xử lý, queue depth tăng. Queue hấp thụ burst trong một khoảng thời gian, nhưng không thể lưu vô hạn. Khi backlog tăng kéo dài, hệ thống cần backpressure hoặc tăng năng lực xử lý.

Các biện pháp:

- Giới hạn số message in-flight/prefetch.
- Giới hạn concurrency theo CPU, memory và connection pool.
- Tạm giảm tốc producer hoặc trả tín hiệu overload.
- Scale consumer khi dependency downstream còn đủ năng lực.
- Dùng queue quota, TTL và chính sách overflow phù hợp.
- Tách workload có latency hoặc priority khác nhau thành queue/topic riêng khi cần.

Tăng consumer vô hạn có thể làm database hoặc API downstream quá tải, khiến retry tăng và queue càng lớn. Scale cần dựa trên bottleneck thực tế.

## 22. Ordering, partition và poison message

Một queue FIFO đơn giản có thể duy trì thứ tự giao nhận trong một số điều kiện, nhưng retry, nhiều consumer, redelivery và concurrency có thể làm thứ tự hoàn tất khác thứ tự gửi. Kafka duy trì thứ tự record trong một partition; giữa các partition không có thứ tự tổng thể.

Nếu thứ tự theo entity quan trọng:

- Dùng key ổn định như `customer_id` hoặc `order_id` để phân vùng.
- Giữ một luồng xử lý tuần tự cho mỗi key khi cần.
- Gắn sequence/version vào event để phát hiện sự kiện đến muộn.
- Thiết kế cập nhật có điều kiện, ví dụ chỉ áp dụng version mới hơn.
- Đưa poison message vào DLQ sau số lần thử giới hạn để tránh chặn tiến độ.

Thứ tự toàn cục trên queue phân tán thường ảnh hưởng throughput và khả năng mở rộng. Nhiều hệ thống chỉ cần thứ tự theo key, chẳng hạn theo `order_id`.

## 23. Quan sát sức khỏe của queue và consumer

Các chỉ số nên theo dõi:

| Metric | Điều cần phát hiện |
| --- | --- |
| Queue depth / backlog | Công việc tồn đọng có tăng liên tục không? |
| Age of oldest message | Message cũ nhất đã chờ bao lâu? |
| Publish rate và confirm latency | Producer có gửi được và broker xác nhận chậm không? |
| Delivery/processing/ack rate | Consumer xử lý và xác nhận có theo kịp không? |
| Unacked/in-flight count | Consumer giữ quá nhiều message chưa xác nhận không? |
| Redelivery rate | Có crash, timeout hoặc ack trễ gây gửi lại không? |
| Retry count và DLQ depth | Có lỗi nghiệp vụ hoặc poison message tăng không? |
| Consumer lag (Kafka) | Consumer group đang chậm hơn log bao nhiêu record? |
| Rebalance count/duration | Consumer group có liên tục thay đổi thành viên không? |
| Processing latency/error rate | Tác vụ chậm hoặc thất bại ở giai đoạn nào? |

Queue depth riêng lẻ không đủ để đánh giá sức khỏe. Một queue có depth lớn nhưng consumer vẫn xử lý nhanh và oldest-message age ổn định có thể chỉ đang hấp thụ burst. Ngược lại, depth nhỏ nhưng oldest message rất cũ có thể cho thấy một partition hoặc message bị kẹt.

Log nên có message ID, correlation ID, queue/topic, partition/offset hoặc delivery tag phù hợp, attempt count và consumer version. Tránh log payload nhạy cảm nếu không cần thiết.

## 24. Quy trình xử lý sự cố message bị mất hoặc xử lý trùng

Khi có phản ánh message mất, xử lý hai lần hoặc queue bị kẹt, có thể lần theo chuỗi:

1. Xác định producer có nhận publisher confirm/producer ack hay không.
2. Kiểm tra queue/topic tồn tại, durability, message persistence, replication và retention.
3. Kiểm tra TTL, max length, overflow, dead-letter và retention policy có loại bỏ message không.
4. Xác định consumer nhận message lúc nào và ack/commit ở thời điểm nào.
5. Kiểm tra log consumer quanh cửa sổ crash: trước hay sau DB commit, trước hay sau ack.
6. Kiểm tra redelivery count, visibility timeout, heartbeat, prefetch và consumer group rebalance.
7. Tìm message ID trong inbox/deduplication store để xác định tác động đã được áp dụng chưa.
8. Kiểm tra retry queue và DLQ, phân loại transient/permanent error.
9. Kiểm tra outbox nếu sự kiện được phát sau transaction DB.
10. Đối chiếu queue depth, oldest age, confirm latency, ack rate và consumer lag.

Không nên xóa queue, reset offset hoặc purge DLQ để “làm sạch” trước khi lưu lại bằng chứng. Các thao tác đó có thể xóa dữ liệu cần để phục hồi hoặc điều tra.

## 25. Bài tập tự kiểm tra

### Bài 1: Ack trước hay sau commit?

Consumer nhận một message yêu cầu tạo hóa đơn. Nên ack trước hay sau khi transaction tạo hóa đơn commit?

**Lời giải:** Ack sau khi transaction commit thành công. Nếu ack trước rồi consumer crash trước commit, broker có thể không gửi lại và hóa đơn bị mất. Nếu crash sau commit nhưng trước ack, message có thể được giao lại; dùng message ID và inbox/idempotency để tránh tạo hóa đơn lần hai.

### Bài 2: Durable queue có đủ không?

Queue được khai báo durable nhưng producer gửi message dạng transient. Có thể kết luận message chắc chắn còn sau broker restart không?

**Lời giải:** Không. Durable queue bảo vệ metadata queue; message cần được cấu hình persistence phù hợp và phải xét semantics xác nhận, storage và loại queue.

### Bài 3: Crash sau commit trước ack

Consumer cập nhật database thành công rồi bị kill trước khi gửi ack. Điều gì có thể xảy ra khi consumer khác phục hồi?

**Lời giải:** Broker có thể giao lại message. Consumer mới cần phát hiện message ID đã xử lý hoặc thực hiện tác động idempotent, sau đó ack.

### Bài 4: Kafka commit offset

Consumer đã đọc offset 20, 21, 22. Offset 20 và 22 xử lý xong nhưng 21 chưa xong. Có nên commit next offset 23 không?

**Lời giải:** Không, nếu commit 23 thì khi restart consumer có thể bỏ qua offset 21. Chỉ commit qua watermark liên tục đã xử lý xong, ở đây tối đa next offset 21.

### Bài 5: Visibility timeout

Một message cần xử lý 8 phút nhưng visibility timeout là 2 phút và consumer không gia hạn. Rủi ro là gì?

**Lời giải:** Sau 2 phút, message có thể hiển thị lại và được giao cho consumer khác trong khi consumer đầu vẫn xử lý. Cần tăng/gia hạn timeout và bảo vệ tác động bằng idempotency.

### Bài 6: Retry hay DLQ?

Consumer nhận JSON thiếu trường bắt buộc và lỗi này không thể sửa bằng việc thử lại. Nên retry vô hạn hay chuyển DLQ?

**Lời giải:** Phân loại là lỗi permanent, đưa vào DLQ hoặc luồng xử lý lỗi có giới hạn để điều tra; retry vô hạn chỉ tạo vòng lặp và làm nghẽn queue.

## Ghi nhớ

- Durable queue bảo vệ cấu trúc queue; persistent message bảo vệ nội dung message. Cần cấu hình đúng cả hai theo broker.
- Publisher confirm/producer ack xác nhận publish; consumer ack/offset commit xác nhận tiến độ xử lý. Đây là hai mốc khác nhau.
- Ack trước tác động bền vững có thể làm mất công việc; tác động xong nhưng crash trước ack có thể gây duplicate.
- At-least-once kết hợp idempotent consumer thường là cách thực tế để chống mất message và xử lý trùng.
- RabbitMQ dùng consumer ack/nack và delivery chưa ack có thể requeue; Kafka theo dõi offset commit theo partition; SQS dùng visibility timeout và DeleteMessage.
- Retry cần phân loại lỗi, backoff, jitter và giới hạn số lần; poison message nên được cách ly vào DLQ.
- Outbox bảo vệ chiều publish sau DB commit; inbox/deduplication bảo vệ chiều consumer áp dụng tác động một lần trong transaction.
- Replication, quorum và failure domain quyết định khả năng chịu lỗi của broker; durability không đồng nghĩa chịu được mọi sự cố.
- Consumer recovery dựa trên delivery chưa xác nhận, offset/lease và cơ chế redelivery hoặc reassignment.
- Theo dõi backlog, oldest-message age, unacked, redelivery, retry, DLQ, publish confirm latency và consumer lag để phát hiện lỗi sớm.
