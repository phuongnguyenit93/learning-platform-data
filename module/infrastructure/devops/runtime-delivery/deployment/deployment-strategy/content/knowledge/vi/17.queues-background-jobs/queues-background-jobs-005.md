# Kiểm soát ack, retry và khả năng xuất hiện tác vụ trùng lặp

## 1. Vì sao queue có thể giao một tác vụ nhiều lần?

Queue và background worker giúp tách request người dùng khỏi công việc chạy lâu như gửi email, xử lý đơn, tạo hóa đơn, đồng bộ dữ liệu, gọi dịch vụ ngoài hoặc chạy batch. Broker lưu message và giao cho consumer xử lý. Khi công việc hoàn tất, consumer gửi acknowledgement (ack) để broker biết message đã được xử lý theo semantics của hệ thống.

Trong môi trường phân tán, broker và worker không thể luôn biết chính xác một side effect đã xảy ra hay chưa. Ví dụ:

1. Worker nhận message order-paid.
2. Worker cập nhật trạng thái đơn và gọi dịch vụ thanh toán hoặc thông báo.
3. Worker hoàn tất nghiệp vụ nhưng process bị crash trước khi ack tới broker.
4. Broker không thấy ack nên giao lại message.
5. Worker khác xử lý lại cùng tác vụ.

Một message có thể được giao nhiều lần dù broker hoạt động đúng. Redelivery có thể xuất hiện khi worker restart, network partition, timeout, visibility timeout hết hạn, consumer rebalance hoặc ack bị mất trên đường truyền.

**Nguyên tắc vận hành:** thiết kế consumer để xử lý lặp an toàn; ack sau khi kết quả cần bảo toàn đã được ghi bền vững; retry có giới hạn và có phân loại lỗi; message không thể xử lý phải được cách ly để điều tra.

## 2. Phân biệt delivery semantics

### 2.1. At-most-once

Message được giao tối đa một lần. Nếu consumer xác nhận hoặc bỏ message trước khi xử lý bền vững, lỗi xảy ra sau đó có thể làm tác vụ mất vĩnh viễn.

Ưu điểm là tránh redelivery theo cơ chế đó, nhưng phải chấp nhận khả năng mất tác vụ. Chỉ phù hợp với công việc có thể bỏ qua hoặc được tạo lại từ nguồn khác và khi nghiệp vụ chấp nhận mất một số message.

### 2.2. At-least-once

Broker tiếp tục giao lại message cho đến khi nhận ack hoặc đạt chính sách hết hạn/DLQ. Một message có thể được xử lý một hoặc nhiều lần.

Đây là semantics phổ biến của queue bền vững. Nó giảm nguy cơ mất message khi worker crash, nhưng consumer phải chịu được redelivery và duplicate.

### 2.3. Exactly-once và effectively-once

Exactly-once thường chỉ đúng trong một phạm vi transaction hoặc broker cụ thể. Một broker có thể hỗ trợ transaction hoặc producer idempotence trong phạm vi log của nó; điều đó không tự bảo đảm một lần ghi database, một lần gửi email và một lần thu tiền trên các hệ thống độc lập.

Trong thực tế, thường xây dựng effectively-once business effect bằng:

- Event ID hoặc idempotency key ổn định.
- Bảng deduplication/inbox có unique constraint.
- Ghi dấu đã xử lý và cập nhật nghiệp vụ trong cùng transaction.
- Transactional outbox cho side effect cần phát sang hệ thống khác.
- API bên ngoài hỗ trợ idempotency key hoặc cơ chế đối soát.

Không hứa với nghiệp vụ rằng message chỉ chạy đúng một lần. Hãy mô tả semantics thực tế: broker có thể redeliver, còn business effect được bảo vệ khỏi việc lặp trong phạm vi đã thiết kế.

| Semantics | Nguy cơ mất message | Nguy cơ xử lý lặp | Trách nhiệm của consumer |
| --- | --- | --- | --- |
| At-most-once | Có thể mất khi lỗi xảy ra sau khi xác nhận | Thấp hơn do không redeliver theo cơ chế đó | Chấp nhận mất hoặc có nguồn tái tạo |
| At-least-once | Thấp hơn nếu broker/message bền vững và retry được cấu hình | Có | Bắt buộc idempotent/deduplicate |
| Effectively-once | Phụ thuộc transaction và cơ chế phục hồi | Message vẫn có thể giao lại | Bảo vệ business effect bằng transaction và idempotency |

## 3. Ack đúng thời điểm

### 3.1. Luồng xử lý cơ bản

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant DB as Database
    B->>W: Deliver message
    W->>W: Validate và xử lý
    W->>DB: Commit business change + processed event ID
    DB-->>W: Commit thành công
    W->>B: ACK
    B-->>W: Xóa/đánh dấu message đã hoàn tất
~~~

Ack nên được gửi sau khi consumer đã hoàn thành công việc cần bảo toàn và commit kết quả bền vững. Nếu worker ack trước khi commit, broker có thể xóa message trong khi database chưa có kết quả.

### 3.2. Ack trước khi xử lý xong: nguy cơ mất tác vụ

Tình huống:

1. Worker nhận message.
2. Worker ack ngay.
3. Worker bắt đầu cập nhật database.
4. Process crash hoặc database timeout.
5. Broker đã coi message hoàn tất nên không giao lại.

Kết quả là tác vụ có thể bị mất. Không ack chỉ vì đã nhận được message hoặc đã đưa message vào bộ nhớ process.

### 3.3. Ack sau commit: vẫn có thể nhận duplicate

Tình huống:

1. Worker ghi database thành công.
2. Process crash trước khi ack tới broker.
3. Broker redeliver message.
4. Worker xử lý lại.

Đây là cửa sổ lỗi không thể loại bỏ chỉ bằng cách đổi thứ tự ack. Cần idempotency để lần giao lại nhận ra business effect đã được áp dụng.

### 3.4. Ack sau side effect ngoài database

Giả sử worker gọi payment provider thành công rồi crash trước khi lưu kết quả và ack. Lần redelivery có thể thu tiền lần nữa. Database transaction không thể bao trùm một API bên ngoài trừ khi nhà cung cấp hỗ trợ giao thức transaction chung, điều hiếm gặp.

Giải pháp:

- Gửi idempotency key ổn định theo business operation.
- Lưu trạng thái operation và provider reference.
- Truy vấn hoặc đối soát kết quả trước khi gửi lại nếu response trước đó không rõ.
- Dùng outbox/saga để quản lý nhiều bước và trạng thái trung gian.
- Không tạo idempotency key mới mỗi lần retry.

### 3.5. Ack, nack và reject

Broker thường cung cấp các thao tác:

- **ACK:** message đã được xử lý thành công theo quy ước consumer.
- **NACK/reject với requeue:** từ chối và có thể đưa lại queue để giao tiếp.
- **NACK/reject không requeue:** không giao lại ở queue hiện tại; có thể chuyển DLQ nếu cấu hình.
- **Timeout/lease expiry:** broker coi consumer không còn giữ message và có thể giao lại.

Tên gọi và semantics khác nhau theo RabbitMQ, Kafka, SQS và các hệ thống khác. Đọc tài liệu broker đang dùng; không coi ACK/NACK của mọi sản phẩm là tương đương.

## 4. Idempotency: làm cho xử lý lặp không tạo tác động lặp

### 4.1. Định nghĩa idempotent

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng khóa/đầu vào mà trạng thái nghiệp vụ cuối cùng không bị nhân đôi.

Ví dụ:

- Đặt trạng thái order thành PAID có thể idempotent nếu kiểm tra chuyển trạng thái và payment reference.
- Cộng thêm 100.000 đồng vào số dư không idempotent nếu chạy lại sẽ cộng thêm lần nữa.
- Gửi email thường không idempotent nếu provider không hỗ trợ deduplication.
- Tạo invoice với invoice_id cố định có thể idempotent nếu database enforce unique key.

Idempotency không đơn giản là kiểm tra message đã thấy trong memory. Process có thể restart và nhiều worker có thể xử lý cùng event đồng thời. Cần lưu dấu bền vững và có ràng buộc uniqueness ở nơi thực hiện business effect.

### 4.2. Chọn idempotency key ổn định

Ưu tiên event ID hoặc operation ID do producer tạo một lần và giữ nguyên qua mọi lần retry. Key có thể gồm:

- Consumer/handler name.
- Event ID hoặc operation ID.
- Tenant/account scope nếu ID không unique toàn hệ thống.
- Loại nghiệp vụ nếu cùng một event có nhiều handler độc lập.

Không dùng timestamp hiện tại hoặc random UUID mới tạo ở mỗi lần consumer retry. Không dùng payload hash làm key duy nhất nếu hai giao dịch hợp lệ có payload giống hệt nhau.

### 4.3. Bảng inbox/deduplication

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong một transaction:

~~~sql
BEGIN;

INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('order-projection', '9c1e9c18-3d7f-4e2d-8e21-51c8a7a2a001')
ON CONFLICT DO NOTHING;

-- Ứng dụng kiểm tra affected row count trước khi chạy business update.

COMMIT;
~~~

Đoạn SQL minh họa phần ghi dấu. Ứng dụng phải kiểm tra số dòng được insert; nếu key đã tồn tại thì bỏ qua business update và ack message. Nếu lần đầu insert thành công, thực hiện business update trong cùng transaction. Nếu transaction rollback, cả dấu dedup và business update cùng rollback.

### 4.4. Ghi dedup và business effect trong cùng transaction

Mẫu xử lý:

~~~text
BEGIN DATABASE TRANSACTION

insert processed_messages(consumer, event_id)

if insert affected 0 rows:
    COMMIT
    ACK message
    return

apply business state transition
validate invariant
COMMIT

ACK message
~~~

Unique constraint bảo vệ khi hai worker cùng nhận một event gần như đồng thời. Nếu chỉ SELECT trước rồi mới INSERT, hai worker có thể cùng thấy chưa xử lý và cùng thực hiện side effect.

Nếu business effect nằm ở một hệ thống ngoài database, bảng inbox không thể tự bảo vệ lời gọi đó trong mọi crash window. Cần idempotency key tại API đích, outbox hoặc quy trình saga/reconciliation.

### 4.5. Thời gian lưu dấu dedup

Giữ processed event ID ít nhất trong toàn bộ khoảng thời gian message có thể được redeliver hoặc replay:

- Retention của queue/topic.
- Retry delay lớn nhất.
- Thời gian message nằm trong DLQ.
- Cửa sổ replay/backfill.
- Thời gian khôi phục backup hoặc consumer group offset.
- Yêu cầu pháp lý/nghiệp vụ về đối soát.

Nếu xóa dấu dedup quá sớm, replay một message cũ có thể tạo business effect lần nữa. Có thể partition/TTL bảng theo thời gian, nhưng phải tính tới event replay horizon.

## 5. Transactional outbox cho tác vụ phát sinh từ transaction

### 5.1. Vấn đề dual-write

Ứng dụng thường cần vừa cập nhật database vừa publish message:

1. Ghi order vào database.
2. Publish order-created vào broker.

Nếu database commit nhưng publish thất bại, downstream không biết order đã tạo. Nếu publish thành công nhưng database rollback, consumer nhận event không có bản ghi tương ứng.

### 5.2. Outbox pattern

Ghi business state và outbox row trong cùng transaction:

~~~sql
BEGIN;

INSERT INTO orders(id, status)
VALUES ('ORD-1001', 'CREATED');

INSERT INTO outbox_events(event_id, event_type, aggregate_id, payload)
VALUES (
    '9c1e9c18-3d7f-4e2d-8e21-51c8a7a2a001',
    'order-created',
    'ORD-1001',
    '{"order_id":"ORD-1001","status":"CREATED"}'
);

COMMIT;
~~~

Một relay đọc outbox và publish lên broker. Sau khi broker xác nhận, relay đánh dấu row đã gửi hoặc lưu checkpoint. Relay có thể crash sau publish nhưng trước khi đánh dấu; do đó event có thể publish lặp. Consumer vẫn cần idempotency.

Outbox giải quyết tính nguyên tử giữa business update và việc ghi ý định publish trong cùng database. Nó không tự tạo exactly-once end-to-end.

### 5.3. Inbox + outbox

Trong hệ thống nhiều service:

- Producer dùng outbox để phát event bền vững.
- Consumer dùng inbox/dedup để nhận event lặp an toàn.
- Consumer ghi business state và outbox event tiếp theo trong cùng transaction.
- Relay tiếp tục publish event tiếp theo.

Mô hình này tạo chuỗi xử lý có thể phục hồi và quan sát. Cần theo dõi outbox backlog, tuổi event cũ nhất, số lần publish và dead-letter.

## 6. Retry: phân loại lỗi trước khi giao lại

### 6.1. Lỗi tạm thời và lỗi vĩnh viễn

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Network/transient | Connection reset, DNS timeout, temporary unavailable | Retry có backoff và giới hạn |
| Rate limit | HTTP 429, quota exceeded | Tuân thủ Retry-After, giảm concurrency |
| Service transient | HTTP 5xx, database failover, broker unavailable | Retry có giới hạn, quan sát dependency |
| Lock/contention | Deadlock, optimistic concurrency conflict | Retry transaction an toàn với jitter |
| Validation/permanent | Payload thiếu field bắt buộc, sai format | Không retry vô hạn; đưa DLQ/quarantine |
| Authorization/config | Credential sai, permission thiếu | Pause/alert hoặc retry sau khi cấu hình được sửa; tránh loop dày |
| Business rejection | Đơn đã hủy, trạng thái không cho phép | Áp dụng nghiệp vụ; không tự retry như lỗi mạng |
| Poison message | Payload luôn làm consumer crash hoặc deserialize fail | Cách ly, lưu lỗi và điều tra |

Không phân loại mọi HTTP 4xx là vĩnh viễn hoặc mọi 5xx là tạm thời một cách máy móc. Ví dụ 401 có thể do credential hết hạn có thể refresh; 409 có thể là conflict cần đọc trạng thái mới; 429 thường cần giảm tốc độ.

### 6.2. Exponential backoff và jitter

Retry liên tục ngay lập tức có thể tạo retry storm khi dependency đang quá tải. Exponential backoff tăng thời gian chờ sau mỗi lần lỗi:

[
delay_n = \min(maxDelay, baseDelay \times 2^n)
\]

Thêm jitter để các worker không cùng retry tại một thời điểm:

[
actualDelay = random(0, delay_n)
\]

Ví dụ: base delay 1 giây, max delay 5 phút, tối đa 8 lần retry. Đây chỉ là thông số minh họa; chọn dựa trên timeout budget, SLA, tốc độ phục hồi dependency và mức tồn đọng cho phép.

### 6.3. Giới hạn retry và retry budget

Mỗi message nên có:

- Số lần thử hoặc retry count.
- Thời điểm thử tiếp theo.
- Lỗi gần nhất và nhóm lỗi.
- Thời gian xử lý đã tiêu tốn.
- Hạn cuối nghiệp vụ nếu message hết giá trị sau một thời điểm.

Giới hạn retry theo message và toàn hệ thống. Nếu mọi worker đều retry một dependency lỗi, tổng số request có thể lớn hơn nhiều so với traffic gốc. Có thể pause consumer hoặc mở circuit breaker khi dependency suy giảm.

### 6.4. Không dùng requeue tức thì cho lỗi lặp

Với RabbitMQ, nack với requeue=true ngay lập tức có thể khiến cùng message chạy vòng lặp nóng giữa broker và consumer. Với broker khác, retry không delay cũng có thể tạo tải cao và làm message mới bị đói.

Dùng retry queue/topic có delay, scheduled retry hoặc visibility timeout có kiểm soát. Sau số lần thử tối đa, chuyển message sang DLQ/quarantine.

## 7. Visibility timeout, lease và thời gian xử lý

### 7.1. Visibility timeout quá ngắn

Một số broker ẩn message khỏi consumer khác trong thời gian xử lý. Nếu worker chưa hoàn tất mà visibility timeout hết hạn, message có thể được giao cho worker khác. Hai worker có thể cùng chạy một tác vụ.

Đặt visibility timeout lớn hơn thời gian xử lý dự kiến ở percentile cao, cộng thêm margin cho network/commit. Với job dài, gia hạn lease/visibility định kỳ bằng heartbeat.

### 7.2. Visibility timeout quá dài

Nếu worker crash ngay sau khi nhận message nhưng timeout quá dài, message có thể bị giữ ẩn lâu trước khi retry. Điều này kéo dài thời gian phục hồi.

Chọn timeout cân bằng giữa duplicate do timeout ngắn và recovery chậm do timeout dài. Theo dõi tuổi message đang in-flight và thời gian xử lý thực tế.

### 7.3. Heartbeat và lease renewal

Worker xử lý lâu cần gia hạn lease trước khi hết hạn. Nếu gia hạn thất bại hoặc mất kết nối, worker nên giả định có thể có consumer khác nhận message. Idempotency vẫn bắt buộc; heartbeat không loại bỏ mọi race condition.

Không gia hạn vô hạn một message bị treo. Có giới hạn thời gian tối đa, timeout nghiệp vụ và cơ chế đưa job bị kẹt vào trạng thái cần can thiệp.

## 8. Dead-letter queue và replay

### 8.1. Khi nào đưa message vào DLQ?

Đưa message vào DLQ/quarantine khi:

- Hết số lần retry.
- Payload không hợp lệ hoặc schema không tương thích.
- Business rule từ chối vĩnh viễn và cần điều tra.
- Consumer crash lặp lại trên cùng message.
- Message quá hạn nghiệp vụ.

DLQ cần giữ payload gốc hoặc reference an toàn, event ID, source queue/topic, consumer version, retry count, lỗi cuối, thời điểm và trace/correlation ID. Không ghi secret hoặc PII không cần thiết.

### 8.2. DLQ không phải nơi để quên message

Thiết kế quy trình vận hành:

1. Alert khi DLQ có message mới hoặc tăng nhanh.
2. Phân loại lỗi theo schema, dependency, dữ liệu hay bug.
3. Quyết định sửa dữ liệu, sửa consumer hay bỏ message theo chính sách.
4. Kiểm tra idempotency và side effect trước replay.
5. Replay có giới hạn tốc độ, theo batch và có audit.
6. Xác minh message đã được xử lý và DLQ giảm đúng.

Không replay hàng loạt ngay sau khi sửa consumer nếu dependency vẫn quá tải hoặc message tạo side effect không idempotent.

### 8.3. Poison message

Poison message có thể làm consumer crash mỗi lần nhận. Nếu broker luôn requeue về queue chính, message đó có thể chặn các message sau hoặc tiêu tốn toàn bộ capacity.

Giải pháp:

- Giới hạn delivery count.
- Cách ly message lỗi sau ngưỡng.
- Ghi stack/error fingerprint và payload reference.
- Không log toàn bộ dữ liệu nhạy cảm.
- Tạo công cụ replay sau khi fix.

## 9. Khác biệt giữa các broker

### 9.1. RabbitMQ

Với manual acknowledgement:

- Consumer nhận delivery tag.
- Xử lý và commit business effect.
- Gửi basic.ack sau khi thành công.
- Dùng basic.nack/reject khi lỗi theo chính sách requeue hoặc dead-letter.

Ví dụ pseudocode:

~~~python
def handle_delivery(channel, method, properties, body):
    try:
        event = decode_and_validate(body)
        process_idempotently(event)
        channel.basic_ack(delivery_tag=method.delivery_tag)
    except PermanentMessageError:
        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False
        )
    except TransientError:
        schedule_delayed_retry(body, properties)
        channel.basic_ack(delivery_tag=method.delivery_tag)
~~~

Pseudocode giả định schedule_delayed_retry đã ghi message retry bền vững và có cơ chế tránh mất message giữa publish retry và ack bản gốc. Trong triển khai thật, cần publisher confirms, retry topology hoặc outbox để không tạo cửa sổ mất message. Không ack bản gốc nếu chưa bảo đảm bản retry đã được lưu.

RabbitMQ có thể redeliver khi channel/connection đóng trước khi ack được xác nhận. Prefetch giới hạn số message chưa ack; đặt quá cao có thể khiến nhiều message bị giữ bởi một consumer đang chậm.

### 9.2. Apache Kafka

Kafka thường quản lý tiến độ consumer bằng offset commit theo partition, không dùng ack cho từng message theo cách giống RabbitMQ.

Nguyên tắc:

- Xử lý record và ghi business effect bền vững trước khi commit offset.
- Nếu commit offset trước khi xử lý xong, crash có thể làm record bị bỏ qua.
- Nếu xử lý xong nhưng crash trước commit, record có thể được đọc lại.
- Khi xử lý song song trong một partition, chỉ commit offset cao nhất mà mọi offset trước đó đã hoàn tất liên tục; không commit vượt qua record chưa xử lý.
- Rebalance có thể chuyển partition sang consumer khác; xử lý in-flight và commit phải theo đúng lifecycle.

Ví dụ pseudocode:

~~~text
for record in consumer:
    begin database transaction
    if event_id is not already processed:
        apply business update
        record event_id in inbox
    commit database transaction
    commit Kafka offset after completed record
~~~

Kafka transaction có thể phối hợp consume-process-produce trong phạm vi Kafka khi cấu hình đúng, nhưng không tự làm transaction với database hoặc payment provider trở thành exactly-once. Consumer vẫn cần idempotency cho external side effect.

### 9.3. Amazon SQS

Với SQS:

- Consumer nhận message và message trở nên invisible trong visibility timeout.
- Sau khi xử lý bền vững, gọi DeleteMessage.
- Nếu worker crash hoặc timeout hết trước khi xóa, message có thể xuất hiện lại.
- Với job dài, gia hạn visibility timeout bằng thao tác phù hợp.
- Cấu hình redrive policy/maxReceiveCount để chuyển message sang DLQ.

SQS Standard có at-least-once delivery và có thể giao trùng. FIFO hỗ trợ deduplication/order trong các giới hạn của queue, nhưng không thay thế idempotency ở business database hoặc hệ thống ngoài.

### 9.4. Không trộn semantics giữa broker

| Broker | Cơ chế xác nhận/tiến độ | Cửa sổ duplicate thường gặp |
| --- | --- | --- |
| RabbitMQ | Manual ack/nack theo delivery | Business commit xong nhưng ack chưa tới broker; channel đóng |
| Kafka | Offset commit theo partition | Record xử lý xong nhưng offset chưa commit; rebalance |
| SQS | Delete message trước khi visibility timeout hết | Worker xử lý xong nhưng chưa DeleteMessage; visibility hết hạn |

Adapter abstraction của ứng dụng không nên che giấu khác biệt quan trọng như offset ordering, prefetch, visibility timeout hoặc dead-letter policy.

## 10. Ordering, concurrency và backpressure

### 10.1. Ordering không tự có ở mọi queue

Nếu nghiệp vụ cần thứ tự, xác định ordering key:

- Theo order ID, account ID hoặc aggregate ID.
- Giữ các event của cùng aggregate trong một partition/group.
- Xử lý tuần tự trong phạm vi key.
- Kiểm tra version/sequence để từ chối event cũ đến muộn.

Không yêu cầu thứ tự toàn cục nếu chỉ cần thứ tự theo aggregate; điều đó làm giảm concurrency. Với Kafka, partition key quyết định record cùng key đi vào cùng partition. Với SQS FIFO, message group ID xác định nhóm thứ tự.

### 10.2. Concurrency và duplicate song song

Hai worker có thể nhận cùng message do lease/visibility hết hạn hoặc redelivery. Một worker có thể vẫn đang chạy khi broker đã giao lại cho worker khác. Idempotency và unique constraint cần xử lý race ở database, không chỉ khóa trong process.

Giới hạn concurrency theo capacity của database và dependency. Tăng consumer count không luôn làm throughput tăng nếu bottleneck là connection pool, lock hoặc API rate limit.

### 10.3. Backpressure

Khi tốc độ producer lớn hơn consumer:

- Queue backlog tăng.
- Message age tăng và có thể vượt deadline nghiệp vụ.
- Retry/DLQ tăng khi dependency quá tải.
- Database và external API có thể bị dồn tải khi consumer scale out.

Dùng giới hạn prefetch/batch/concurrency, autoscaling theo queue age/depth có hysteresis, rate limit và circuit breaker. Scale worker cần đồng thời kiểm tra connection budget của dependency.

### 10.4. Batch processing

Nếu một batch có nhiều record:

- Xác định ack/commit theo từng record hay cả batch.
- Không ack toàn batch nếu một phần chưa được ghi bền vững.
- Lưu checkpoint hoặc xử lý lại an toàn khi batch crash.
- Đảm bảo một record lỗi không khiến toàn batch bị retry vô hạn nếu có thể cách ly riêng.

## 11. Triển khai và cập nhật worker an toàn

### 11.1. Mixed-version consumers

Trong Rolling Update, worker cũ và mới có thể cùng consume một queue. Producer có thể phát event mới trong khi worker cũ vẫn đang chạy. Cần:

- Consumer cũ bỏ qua field mới hoặc được nâng cấp trước khi producer phát contract mới.
- Consumer mới đọc được event cũ trong backlog.
- Retry/DLQ message cũ vẫn được xử lý bởi phiên bản mới.
- Database schema tương thích với cả hai phiên bản.
- Business effect không bị thực hiện hai lần khi một message được redeliver giữa worker cũ và mới.

Mở rộng schema/event theo hướng tương thích trước; chỉ contract sau khi queue backlog, retry queue và DLQ không còn message cần consumer cũ.

### 11.2. Recreate

Khi dừng toàn bộ worker cũ trước khi chạy worker mới:

1. Ngừng nhận message mới.
2. Chờ các message in-flight hoàn tất trong giới hạn thời gian.
3. Ack các message đã commit thành công.
4. Với message chưa hoàn tất, để broker redeliver hoặc đưa về retry theo chính sách.
5. Dừng process sau khi drain.
6. Khởi động worker mới và xác minh backlog được xử lý.

Recreate có thể làm backlog tăng trong thời gian downtime. Tính capacity sau khi worker mới khởi động và không ack message chưa xử lý chỉ để drain nhanh.

### 11.3. Rolling Update

Khi worker cũ/mới cùng tồn tại:

- Dùng graceful shutdown để Pod bị terminate ngừng poll message mới.
- Hoàn tất hoặc nhả lease các message đang xử lý.
- Đặt termination grace period đủ cho thời gian drain đã định.
- Kiểm tra worker mới và cũ cùng hiểu schema/contract.
- Theo dõi consumer lag, retry và error theo version.

Kubernetes readiness false có thể loại Pod khỏi Service HTTP nhưng không tự dừng consumer polling. Ứng dụng cần có cơ chế pause consumption khi nhận SIGTERM hoặc khi termination state đổi.

### 11.4. Blue-Green

Hai nhóm worker Blue/Green có thể cùng kết nối queue. Với queue kiểu competing consumers, broker có thể phân phối message cho cả hai nhóm; điều này hợp lệ nếu hai phiên bản tương thích và xử lý cùng semantics. Nhưng nếu mục tiêu là chỉ Green xử lý sau cutover, phải có cơ chế pause/stop Blue hoặc chuyển producer/queue routing rõ ràng.

Không để Blue và Green cùng chạy hai consumer group độc lập trên cùng Kafka topic nếu không muốn cả hai nhóm xử lý toàn bộ record. Hai group độc lập sẽ nhận bản sao luồng dữ liệu riêng; cần kiểm soát side effect hoặc dùng topic/partition routing phù hợp.

### 11.5. Canary cho background worker

Canary worker không thể mặc định dùng 5% Pod để bảo đảm chỉ xử lý 5% message. Cách phân phối phụ thuộc broker:

- Với queue competing-consumer, số consumer và prefetch ảnh hưởng phân phối nhưng không phải tỷ lệ ổn định theo message.
- Với Kafka, thêm consumer vào cùng group sẽ làm rebalance partition; không tạo tỷ lệ xử lý theo phần trăm request một cách trực tiếp.
- Một consumer group Kafka riêng đọc cùng topic sẽ nhận toàn bộ record độc lập, không phải chỉ một phần.
- Có thể route một nhóm tenant/key/partition sang queue/topic riêng hoặc dùng assignment/routing key có kiểm soát.
- Shadow consumer có thể đọc bản sao để so sánh, nhưng phải chặn side effect.

Canary worker cần metrics riêng theo version, queue, partition, tenant cohort và business result. Có khả năng dừng candidate mà không làm mất message hoặc để backlog bị mắc kẹt.

## 12. Graceful shutdown trên Kubernetes

### 12.1. Trình tự dừng worker

Khi Pod nhận SIGTERM:

1. Đánh dấu worker không nhận thêm message.
2. Dừng poll/fetch hoặc pause partition/consumer.
3. Chờ in-flight task hoàn tất trong grace period.
4. Commit business transaction và ack/commit offset cho task đã hoàn tất.
5. Với task chưa hoàn tất, không ack; đóng channel/lease để broker giao lại hoặc thực hiện release theo API.
6. Đóng connection và thoát process.

Không chỉ dựa vào preStop sleep. Một khoảng chờ cố định không chứng minh worker đã drain và có thể làm Pod bị kill khi task vẫn đang chạy. Logic shutdown phải nằm trong ứng dụng và được kiểm thử.

### 12.2. Deployment minh họa

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
  namespace: prod
spec:
  replicas: 4
  selector:
    matchLabels:
      app: invoice-worker
  template:
    metadata:
      labels:
        app: invoice-worker
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.com/invoice-worker:v3.2.0
          env:
            - name: SHUTDOWN_DRAIN_TIMEOUT_SECONDS
              value: "90"
          lifecycle:
            preStop:
              exec:
                command: ["/app/worker-control", "stop-consuming"]
~~~

Đây là ví dụ minh họa; /app/worker-control phải là lệnh thực sự do ứng dụng cung cấp. Thời gian drain phải dựa trên p99 processing time và giới hạn shutdown; terminationGracePeriodSeconds cần lớn hơn thời gian dừng + drain + đóng kết nối. Nếu job có thể chạy lâu hơn, cần checkpoint/lease renewal hoặc tách job thành bước nhỏ.

### 12.3. Scale down và autoscaling

Khi HPA scale in, Pod có thể bị terminate trong lúc đang giữ message. Worker phải hỗ trợ graceful drain và idempotency. Đặt minReplicas phù hợp với SLA và queue age; scale theo oldest-message age hoặc queue depth khi phù hợp, nhưng tránh scale-out làm database/external API quá tải.

PodDisruptionBudget hỗ trợ giới hạn disruption tự nguyện trong một số tình huống, nhưng không thay thế xử lý SIGTERM, ack semantics hoặc bảo vệ duplicate.

## 13. Observability cho ack, retry và duplicate

### 13.1. Metrics vận hành

Theo dõi theo queue/topic, consumer, version và region:

- Messages received, acked, nacked, deleted hoặc committed.
- Redelivery count và duplicate detected.
- Retry count theo nhóm lỗi và retry delay.
- DLQ depth, DLQ oldest age và tốc độ đưa vào DLQ.
- Queue depth, oldest message age và consumer lag.
- In-flight/unacked messages, prefetch và processing concurrency.
- Processing duration p50/p95/p99.
- Ack/commit latency và lỗi khi ack/commit.
- Idempotency hit rate và business operation conflict.
- Outbox backlog, publish retry và inbox/dedup insert conflict.

Không chỉ xem queue depth. Queue có thể ít message nhưng message cũ bị kẹt; queue có thể nhiều message nhưng throughput đủ nhanh. Oldest-message age thường giúp đánh giá SLA tốt hơn.

### 13.2. Log và trace

Mỗi lần xử lý nên ghi:

- Event/message ID và correlation/trace ID.
- Queue/topic, partition và offset/delivery tag khi phù hợp.
- Consumer name, app version và release ID.
- Attempt/delivery count và nhóm lỗi.
- Idempotency decision: first-process hay duplicate-skip.
- Thời gian xử lý, transaction result và ack/commit result.

Không log token, secret hoặc payload chứa PII không cần thiết. Dùng sampling/redaction và kiểm soát quyền truy cập.

### 13.3. Alert gợi ý

| Điều kiện | Ý nghĩa | Hành động |
| --- | --- | --- |
| Oldest message age vượt SLA | Backlog bị chậm | Kiểm tra throughput, dependency và consumer capacity |
| Redelivery tăng đột biến | Worker crash, timeout hoặc visibility quá ngắn | Kiểm tra ack timing, lease và restart |
| DLQ tăng nhanh | Poison message hoặc lỗi contract | Dừng retry loop, phân loại và điều tra |
| Ack/commit error tăng | Broker/network hoặc lifecycle lỗi | Kiểm tra connection, rebalance và permission |
| Duplicate business effect | Idempotency thiếu hoặc race | Dừng consumer/side effect liên quan và đối soát |
| Outbox backlog tăng | Relay không publish kịp | Kiểm tra broker, relay và database |
| Consumer lag tăng sau rollout | Phiên bản mới chậm hoặc lỗi | Pause rollout/canary và so sánh theo version |

## 14. Kiểm thử failure và duplicate

### 14.1. Các cửa sổ lỗi phải mô phỏng

1. Worker crash trước khi ghi database.
2. Worker crash sau commit nhưng trước ack.
3. Ack/offset commit thất bại hoặc network bị ngắt.
4. External API thành công nhưng worker không nhận response.
5. Visibility timeout/lease hết khi task vẫn đang chạy.
6. Hai worker xử lý cùng event đồng thời.
7. Worker nhận SIGTERM giữa transaction hoặc lúc gọi dependency.
8. Consumer rebalance khi đang xử lý record.
9. Retry queue/DLQ publish thành công nhưng ack message gốc thất bại.
10. Replay message cũ sau khi đã hết cửa sổ rollout.

### 14.2. Tiêu chí kiểm thử

- Business state chỉ chuyển một lần theo idempotency key.
- Không mất tác vụ khi worker crash trước khi commit.
- Redelivery không tạo giao dịch, email hoặc event trùng ngoài chính sách.
- Ack/offset chỉ tiến sau khi kết quả bền vững.
- Retry có delay, jitter, max attempts và không tạo storm.
- Poison message được cách ly và có thể điều tra/replay.
- Worker drain không ack task chưa hoàn tất.
- Phiên bản worker cũ/mới xử lý được backlog theo compatibility contract.

### 14.3. Test race condition

Chạy hai consumer cùng nhận một event ID trong môi trường kiểm thử. Xác minh unique constraint chỉ cho một transaction áp dụng business update; transaction còn lại nhận duplicate và bỏ qua. Lặp lại test với timeout/rollback để bảo đảm không có trạng thái đã đánh dấu processed nhưng business update chưa commit.

## 15. Runbook khi retry hoặc duplicate tăng

### Bước 1 – Khoanh vùng

1. Xác định queue/topic, consumer version và thời điểm bắt đầu.
2. Kiểm tra redelivery, retry, DLQ, oldest-message age và consumer lag.
3. Đối chiếu deploy/config/flag change gần thời điểm đó.
4. Kiểm tra dependency latency, timeout, quota và broker connection.

### Bước 2 – Ngăn khuếch đại

1. Pause promotion hoặc rollout worker mới.
2. Giảm concurrency/prefetch nếu dependency quá tải.
3. Tắt retry tức thì hoặc chuyển sang delayed retry.
4. Pause consumer bị lỗi nếu nó tạo poison-message loop.
5. Giữ message bền vững; không purge queue để làm dashboard giảm.

### Bước 3 – Bảo vệ nghiệp vụ

1. Kiểm tra idempotency key và unique constraint.
2. Đối soát payment/order/email/event đã phát sinh.
3. Dừng side effect không idempotent nếu có nguy cơ lặp.
4. Kiểm tra outbox/inbox và transaction state.
5. Cách ly poison message vào DLQ.

### Bước 4 – Phục hồi

1. Sửa lỗi hoặc rollback worker về phiên bản tương thích.
2. Xác nhận schema/event contract và credentials.
3. Resume consumer với concurrency thấp.
4. Theo dõi throughput, oldest age, retry và duplicate.
5. Replay DLQ theo batch sau khi đã kiểm tra idempotency.

### Bước 5 – Kết thúc

1. Xác nhận backlog trở về mức bình thường.
2. Đối soát business effect và số message đã xử lý.
3. Ghi nguyên nhân, cửa sổ lỗi và thời gian phục hồi.
4. Bổ sung failure test, alert hoặc guardrail còn thiếu.

## 16. Bài thực hành: xử lý message trùng và retry

**Bối cảnh:** dịch vụ orders phát order-paid vào queue. Worker invoice nhận message, tạo invoice và gọi notification service. Broker có thể redeliver nếu worker crash trước ack.

### Phần A – Quan sát ack

1. Gửi một event có event ID cố định.
2. Xử lý và commit invoice.
3. Cố ý crash worker trước khi ack.
4. Khởi động worker lại và quan sát redelivery.
5. Ghi nhận vì sao ack timing tạo duplicate window.

### Phần B – Thêm idempotency

1. Tạo bảng processed_messages có unique key theo consumer + event ID.
2. Ghi dedup record và invoice trong cùng transaction.
3. Gửi lại cùng event ID nhiều lần.
4. Gửi hai consumer đồng thời cùng event ID.
5. Xác nhận invoice chỉ được tạo một lần và message duplicate được ack sau khi nhận ra đã xử lý.

### Phần C – Retry và DLQ

1. Mô phỏng timeout tạm thời từ notification service.
2. Cấu hình exponential backoff, jitter và max attempts.
3. Mô phỏng payload sai schema.
4. Xác nhận lỗi vĩnh viễn được đưa vào DLQ thay vì retry vô hạn.
5. Sửa lỗi và replay DLQ có giới hạn.

### Phần D – Deploy worker mới

1. Chạy worker v1 và v2 đồng thời trong lab.
2. Gửi backlog gồm event schema cũ và mới.
3. Thực hiện Rolling Update và gửi SIGTERM khi worker đang xử lý.
4. Xác minh worker drain, ack task hoàn tất và để task chưa hoàn tất được redeliver.
5. Mô phỏng rollback v2 về v1 và kiểm tra message/backlog vẫn tương thích.

**Tiêu chí hoàn thành:** người học giải thích được delivery semantics và duplicate window; đặt ack sau durable commit; triển khai idempotency/inbox/outbox; phân loại retry và DLQ; xử lý visibility timeout/rebalance; và cập nhật worker mà không mất hoặc nhân đôi business effect.

## 17. Checklist vận hành ack, retry và duplicate

### Consumer và acknowledgement

- [ ] Ack chỉ sau khi business effect đã commit bền vững.
- [ ] Không ack message chỉ vì đã nhận hoặc đưa vào memory.
- [ ] Có xử lý redelivery và duplicate đồng thời.
- [ ] Kafka offset không commit vượt qua record chưa hoàn tất.
- [ ] Visibility timeout/lease phù hợp với processing time và có heartbeat khi cần.

### Idempotency và transaction

- [ ] Producer tạo event ID/idempotency key ổn định.
- [ ] Dedup record có unique constraint và được lưu bền vững.
- [ ] Inbox/dedup và business update nằm trong cùng transaction khi có thể.
- [ ] External side effect dùng idempotency key hoặc reconciliation.
- [ ] Outbox/inbox backlog và retention được theo dõi.

### Retry và DLQ

- [ ] Lỗi transient/permanent được phân loại.
- [ ] Retry có exponential backoff, jitter, max attempts và budget.
- [ ] Không có requeue loop tức thì.
- [ ] Poison message được cách ly vào DLQ.
- [ ] DLQ có owner, alert, audit và quy trình replay.

### Deploy worker

- [ ] Worker dừng nhận message mới khi SIGTERM.
- [ ] In-flight task được drain hoặc để broker redeliver an toàn.
- [ ] Grace period đủ dài và không dựa vào sleep cố định.
- [ ] Consumer cũ/mới tương thích schema và backlog.
- [ ] Canary/Blue-Green có routing/partition plan rõ, không nhân đôi consumer group ngoài ý muốn.
- [ ] Rollback không làm mất event, offset hoặc side effect.

### Observability

- [ ] Có queue depth, oldest age, consumer lag và in-flight count.
- [ ] Có ack/commit, redelivery, retry, DLQ và duplicate metrics.
- [ ] Có processing latency, error class, release ID và consumer version.
- [ ] Có alert và runbook cho retry storm, poison message và duplicate business effect.

**Ghi nhớ:** ack xác nhận message đã được xử lý theo semantics của broker, nhưng không làm transaction giữa broker, database và dịch vụ ngoài trở thành nguyên tử. Với at-least-once delivery, redelivery là tình huống bình thường. Hãy ack sau durable commit, bảo vệ business effect bằng idempotency/inbox/outbox, retry có giới hạn và cập nhật worker với graceful drain cùng compatibility cho backlog cũ.
