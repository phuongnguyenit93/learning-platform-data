# Consumer crash trước hoặc sau khi ghi tác dụng phụ

Một consumer thường nhận message từ queue, thực hiện một tác dụng phụ rồi mới ACK hoặc commit offset để broker biết message đã được xử lý. Nếu process crash giữa các bước này, hệ thống có thể giao lại message, bỏ mất công việc hoặc thực hiện tác dụng phụ nhiều lần. Kết quả phụ thuộc vào thứ tự ghi dữ liệu, thời điểm ACK, semantics giao nhận của broker và khả năng idempotent của hệ thống đích.

Điểm khó nằm ở chỗ consumer và hệ thống chứa tác dụng phụ thường là hai resource độc lập. Queue có thể đã ghi nhận ACK trong khi database chưa commit; database có thể đã commit nhưng ACK chưa đến broker; một API thanh toán có thể đã chấp nhận yêu cầu nhưng response bị mất. Không có một transaction cục bộ đơn giản nào tự động bao trùm tất cả các hệ thống đó. Vì vậy, kiểm thử phải cố ý làm consumer crash tại các ranh giới quan trọng và xác minh trạng thái cuối từ cả queue lẫn hệ thống nhận tác dụng phụ.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Queue và xử lý sự kiện, nội dung đi sâu vào consumer crash trước hoặc sau khi ghi tác dụng phụ; cách phân tích delivery/acknowledgment semantics, redelivery, duplicate và message loss; cách bảo vệ bằng idempotency, inbox/outbox và transaction; cùng phương pháp fault injection, reconciliation và đo lường khả năng phục hồi.

## 1. Vòng đời xử lý một message

Một luồng consumer điển hình có các bước:

1. Broker giao message cho consumer.
2. Consumer nhận và giải mã payload.
3. Consumer kiểm tra schema, version, authorization và dữ liệu cần thiết.
4. Consumer thực hiện tác dụng phụ, ví dụ ghi database, cập nhật trạng thái đơn hoặc gọi API bên ngoài.
5. Consumer xác minh kết quả theo hợp đồng.
6. Consumer ACK message hoặc commit offset.
7. Broker đánh dấu message đã được xử lý theo semantics của hệ thống.

Thứ tự chính xác thay đổi theo broker và client library. Một số hệ thống dùng ACK riêng cho từng message; một số dùng offset theo partition; một số hỗ trợ transaction giữa consume và produce; một số tự động commit theo thời gian. Không được suy ra semantics chỉ từ tên hàm `ack()` hoặc `commit()`.

### 1.1. Tác dụng phụ là gì?

Tác dụng phụ (side effect) là thay đổi bên ngoài trạng thái cục bộ của consumer, có thể quan sát được sau khi message được xử lý. Ví dụ:

- Tạo hoặc cập nhật bản ghi trong database.
- Trừ tồn kho, ghi ledger hoặc tạo reservation.
- Gọi payment provider hoặc gửi yêu cầu đến hệ thống đối tác.
- Phát một event tiếp theo sang topic khác.
- Gửi email, notification hoặc webhook.
- Ghi file/object hoặc cập nhật search index.
- Kích hoạt một workflow hoặc job khác.

Một tác dụng phụ có thể gồm nhiều thao tác. Ví dụ xử lý đơn hàng có thể cập nhật order, trừ tồn kho, ghi payment status và phát event `OrderConfirmed`. Nếu consumer crash giữa các thao tác, hệ thống có thể để lại trạng thái một phần.

### 1.2. ACK không đồng nghĩa với tác dụng phụ đã bền vững

ACK chỉ có ý nghĩa theo giao thức của broker. Nó không tự chứng minh database đã commit hoặc API ngoài đã hoàn tất. Ngược lại, tác dụng phụ có thể đã commit trong khi ACK chưa được ghi nhận. Đây là cửa sổ gây duplicate phổ biến khi broker redeliver message.

Hợp đồng xử lý cần nêu rõ:

- Thời điểm nào được xem là side effect đã hoàn tất?
- ACK được gửi trước hay sau điểm commit?
- Broker xác nhận ACK theo mức durability nào?
- Khi ACK response bị mất, client có biết broker đã ghi nhận không?
- Consumer retry cùng message có thể lặp side effect không?
- Hệ thống có cách tra cứu kết quả operation đã thực hiện không?

## 2. Các cửa sổ crash quan trọng

Vị trí crash so với side effect và ACK quyết định rủi ro. Một bài kiểm thử nên chia luồng thành các điểm có thể quan sát và chủ động dừng consumer ở từng điểm.

| Cửa sổ | Trạng thái khi crash | Rủi ro chính khi khởi động lại |
|---|---|---|
| Trước khi nhận message | Broker vẫn giữ message chưa giao | Message sẽ được giao theo cơ chế bình thường |
| Sau khi nhận, trước khi xử lý | Message đang in-flight/unacked | Broker có thể redeliver sau timeout hoặc consumer mất kết nối |
| Trong khi thực hiện side effect | Tác dụng phụ có thể chưa ghi, ghi một phần hoặc đã commit | Kết quả không rõ; retry có thể mất hoặc lặp tác dụng phụ |
| Sau side effect, trước ACK | Tác dụng phụ đã hoàn tất nhưng broker chưa biết | Redelivery có thể tạo duplicate |
| Trong lúc gửi ACK | ACK có thể chưa đến broker hoặc đã được ghi nhận nhưng response mất | Consumer không biết chắc message sẽ được giao lại hay không |
| Sau ACK, trước khi side effect bền vững | Broker nghĩ message đã xử lý nhưng tác dụng phụ chưa hoàn tất | Message có thể bị mất khỏi luồng xử lý |
| Sau ACK và side effect commit | Cả hai bước đã hoàn tất theo contract | Thường là trạng thái thành công, vẫn cần kiểm tra durability |

Hai cửa sổ thường bị đánh giá thiếu là crash sau side effect nhưng trước ACK và crash sau ACK nhưng trước side effect. Cửa sổ đầu dễ tạo duplicate; cửa sổ sau dễ làm mất công việc nếu ACK đã bền vững nhưng tác dụng phụ chưa được ghi.

### 2.1. Crash trước side effect

Consumer nhận message rồi crash trước khi thay đổi dữ liệu. Nếu message chưa ACK/commit, broker có thể giao lại cho consumer khác. Đây là trường hợp tương đối dễ phục hồi, nhưng vẫn cần kiểm tra visibility timeout, redelivery delay, consumer group rebalance và retry budget.

Tiêu chí cần xác minh:

- Message không bị đánh dấu hoàn tất khi side effect chưa xảy ra.
- Message được giao lại trong giới hạn thời gian đã định.
- Consumer mới có thể xử lý message bình thường.
- Không có ACK/offset commit sớm từ auto-commit hoặc batch commit.
- Queue không đưa message vào trạng thái mất hoặc bị bỏ qua.

### 2.2. Crash trong khi side effect đang diễn ra

Một thao tác database có thể bị rollback nếu connection mất trước commit. Nhưng một tác dụng phụ gồm nhiều resource có thể đã hoàn thành một phần. Ví dụ database đã cập nhật order nhưng gọi API đối tác chưa thành công; hoặc API ngoài đã thực hiện giao dịch nhưng consumer mất response.

Không được giả định crash đồng nghĩa rollback. Hãy kiểm tra trạng thái thực tế bằng operation ID, idempotency key, transaction marker hoặc API tra cứu kết quả. Nếu không thể xác định ngay, giữ operation ở trạng thái `UNKNOWN/UNRESOLVED` để reconciliation xử lý.

### 2.3. Crash sau side effect, trước ACK

Đây là cửa sổ duplicate điển hình:

1. Consumer nhận message `M-42`.
2. Consumer ghi tác dụng phụ thành công.
3. Process crash trước khi ACK được broker ghi nhận.
4. Broker hết visibility timeout hoặc phát hiện consumer mất kết nối.
5. Message `M-42` được giao lại.
6. Consumer khác thực hiện lại tác dụng phụ.

Nếu side effect không idempotent, hệ thống có thể trừ tồn kho hai lần, tạo hai đơn, gửi hai email hoặc ghi hai ledger entry. Một test chỉ xác nhận message cuối cùng đã ACK sẽ bỏ sót duplicate side effect.

### 2.4. Crash sau ACK, trước side effect

Nếu consumer ACK trước rồi mới ghi tác dụng phụ, broker có thể loại message khỏi luồng giao nhận. Nếu process crash ngay sau ACK, tác dụng phụ không xảy ra và message không được giao lại. Đây là đường dẫn có thể gây mất dữ liệu nghiệp vụ.

Một số hệ thống dùng auto-commit offset theo chu kỳ hoặc commit offset trước khi xử lý batch. Khi process crash, các message đã được commit nhưng chưa xử lý xong có thể bị bỏ qua. Kiểm thử phải bao gồm cấu hình thực tế của auto-commit, batch size, commit interval và thứ tự xử lý.

### 2.5. ACK gửi đi nhưng kết quả ACK không rõ

Consumer gửi ACK, nhưng connection bị reset trước khi nhận response. Broker có thể đã ghi nhận ACK hoặc chưa. Consumer không nên tự suy luận kết quả từ việc mất response. Hệ thống cần chịu được cả hai khả năng: message không redeliver hoặc message redeliver.

Nếu message được redeliver, idempotency/deduplication phải ngăn side effect trùng. Nếu message không redeliver, side effect phải đã được hoàn tất trước ACK theo contract. Đây là lý do thứ tự xử lý và idempotency phải được thiết kế cùng nhau.

## 3. Delivery semantics: at-most-once, at-least-once và effectively-once

Delivery semantics mô tả cách message được giao và xử lý trong điều kiện lỗi. Chúng không tự động đảm bảo side effect nghiệp vụ xảy ra đúng một lần.

| Semantics | Hành vi khái quát | Rủi ro/đánh đổi |
|---|---|---|
| At-most-once | Message có thể được giao tối đa một lần; có thể mất khi lỗi | Tránh redelivery duplicate nhưng có thể mất công việc |
| At-least-once | Message được giao lại cho đến khi ACK/commit theo policy | Có thể xử lý nhiều lần; cần idempotency |
| Exactly-once trong phạm vi broker | Broker/transaction đảm bảo một số thao tác consume/produce theo semantics riêng | Không tự bao trùm database hoặc API bên ngoài |
| Effectively-once ở nghiệp vụ | Nhiều lần giao/attempt nhưng tác dụng phụ quan sát được chỉ xảy ra một lần theo operation identity | Cần deduplication, idempotency hoặc transaction phù hợp |

At-least-once thường được chọn khi không muốn mất message, nhưng chấp nhận redelivery. Consumer cần được thiết kế để xử lý lặp an toàn. At-most-once có thể phù hợp với telemetry hoặc sự kiện có thể mất theo policy, nhưng không phù hợp cho giao dịch cần bảo toàn nếu không có cơ chế bổ sung.

### 3.1. Exactly-once cần giới hạn phạm vi

Một broker có thể hỗ trợ transaction để atomically commit consumed offset và produced message trong cùng broker. Điều đó không tự động làm một lần ghi database hoặc gọi payment provider trở thành exactly-once.

Để bảo vệ tác dụng phụ ngoài broker, cần phối hợp transaction boundary, idempotency key, inbox/deduplication, outbox hoặc protocol của hệ thống đích. Khi nói “exactly-once”, phải chỉ rõ resource, operation và failure boundary được bảo vệ.

### 3.2. Logical operation và delivery attempt

Một logical operation có thể được giao nhiều lần. Cần phân biệt:

- `message_id`: định danh message trong broker.
- `delivery_attempt`: lần broker giao message cho consumer.
- `operation_id`: định danh tác vụ nghiệp vụ xuyên suốt retry/redelivery.
- `idempotency_key`: khóa chống thực hiện side effect trùng.
- `consumer_instance_id`: process xử lý attempt.
- `trace_id/correlation_id`: liên kết log/trace giữa các thành phần.

Không dùng delivery attempt làm idempotency key vì mỗi lần redelivery có thể mang attempt khác nhau. Key phải ổn định cho cùng logical operation.

## 4. Idempotency: xử lý lặp mà không nhân đôi tác dụng phụ

Một thao tác idempotent có thể được thực hiện nhiều lần nhưng trạng thái quan sát cuối cùng tương đương với một lần thực hiện, theo hợp đồng xác định. Idempotency là cơ chế quan trọng để consumer chịu được at-least-once delivery.

### 4.1. Idempotency key

Mỗi logical operation có một key ổn định. Hệ thống đích lưu key cùng kết quả thực hiện. Khi nhận lại cùng key:

1. Nếu operation đã hoàn tất, trả kết quả đã lưu.
2. Nếu operation đang xử lý, trả trạng thái pending hoặc chờ theo contract.
3. Nếu chưa tồn tại, thực hiện thao tác và ghi key/kết quả một cách atomic.
4. Nếu payload khác nhưng dùng lại key, từ chối hoặc báo conflict.

Ví dụ schema:

```sql
CREATE TABLE processed_operations (
    operation_id TEXT PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    result_json TEXT,
    completed_at TIMESTAMP
);
```

Pseudocode xử lý trong một transaction database:

```text
BEGIN

insert operation_id and payload_hash
    if operation_id does not exist

if inserted:
    apply business side effect
    store result
    mark operation completed
    COMMIT
    return result
else:
    load existing operation
    verify payload_hash matches
    COMMIT
    return stored result or pending state
```

Đây là mô hình khái quát. Cần dùng unique constraint/transaction hoặc primitive atomic tương ứng của database. Không thực hiện check-then-insert ở hai transaction tách rời mà không có ràng buộc uniqueness, vì hai consumer có thể cùng thấy key chưa tồn tại.

### 4.2. Idempotency phải nằm cùng transaction với side effect

Nếu ghi idempotency key rồi commit, sau đó mới thực hiện side effect ở transaction khác, crash giữa hai bước có thể làm operation bị đánh dấu hoàn tất nhưng tác dụng phụ chưa xảy ra. Nếu side effect commit trước rồi mới ghi key, crash giữa hai bước có thể làm retry thực hiện side effect lần nữa.

Với side effect nằm trong cùng database, cách an toàn thường là ghi dedupe record và thay đổi nghiệp vụ trong cùng một transaction. Nếu side effect ở hệ thống ngoài, cần API idempotency của đích, inbox/outbox hoặc quy trình reconciliation.

### 4.3. TTL của idempotency record

Xóa key quá sớm có thể cho phép redelivery cũ tạo side effect lại. TTL cần lớn hơn thời gian message có thể redeliver, retry, replay hoặc được khôi phục từ backup theo policy. Với nghiệp vụ tài chính hoặc ledger, có thể cần lưu dedupe key lâu dài hoặc giữ operation identity trong bản ghi nghiệp vụ.

### 4.4. Idempotency không chỉ là “bỏ qua message trùng”

Nếu duplicate message có payload khác, version khác hoặc cùng operation ID nhưng khác nội dung, bỏ qua mù có thể che lỗi producer. Lưu payload hash/version và kiểm tra conflict. Nếu side effect có nhiều phần, cần biết phần nào đã hoàn thành để tiếp tục hoặc reconcile đúng.

## 5. Inbox pattern và deduplication tại consumer

Inbox pattern lưu message/operation đã nhận vào database của consumer. Bảng inbox thường có unique key cho message ID hoặc operation ID. Consumer có thể dùng transaction để ghi inbox record và tác dụng phụ nghiệp vụ cùng lúc.

Luồng khái quát:

1. Nhận message từ broker.
2. Mở transaction database.
3. Insert inbox record với message/operation ID.
4. Nếu key đã tồn tại, không lặp side effect; trả kết quả đã biết.
5. Nếu key mới, thực hiện thay đổi nghiệp vụ trong cùng transaction.
6. Commit transaction.
7. ACK message.

Nếu crash trước commit, cả inbox record và side effect rollback; broker có thể redeliver. Nếu crash sau commit nhưng trước ACK, broker redeliver nhưng inbox unique key phát hiện duplicate. Consumer có thể ACK lần giao lại mà không lặp tác dụng phụ.

### 5.1. Inbox schema minh họa

```sql
CREATE TABLE inbox_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    processed_at TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
```

Khóa chính có thể là `(consumer_name, message_id)` nếu mỗi consumer xử lý độc lập, hoặc operation ID nếu semantics yêu cầu dedupe xuyên message. Chọn key theo hợp đồng nghiệp vụ, không chỉ theo broker delivery ID.

### 5.2. Inbox và ACK không cùng transaction

Inbox database commit và broker ACK thường không nằm trong cùng transaction phân tán. Điều đó không nhất thiết là vấn đề nếu inbox dedupe bền vững:

- Commit inbox + side effect, rồi crash trước ACK: redelivery bị dedupe.
- ACK sau khi database commit: message được loại khỏi broker.
- Crash trước database commit: không có inbox/side effect; message được giao lại.

Ngược lại, ACK trước khi inbox/side effect commit tạo cửa sổ mất message. Thứ tự commit database rồi ACK broker là lựa chọn phổ biến với at-least-once + inbox, nhưng vẫn cần đảm bảo database durability và broker redelivery semantics.

## 6. Outbox pattern và phát sự kiện tiếp theo

Một consumer có thể cập nhật database rồi phát event sang broker khác. Nếu database commit nhưng publish event thất bại, trạng thái nghiệp vụ và event stream không nhất quán. Nếu publish trước rồi database rollback, downstream nhận một event cho thay đổi chưa commit.

Outbox pattern giải quyết bằng cách ghi thay đổi nghiệp vụ và outbox record trong cùng transaction database. Một publisher riêng đọc outbox và gửi event; sau khi gửi thành công, đánh dấu record đã publish. Publisher có thể crash sau publish nhưng trước khi đánh dấu, nên event có thể được gửi lại. Consumer downstream vẫn cần idempotency/inbox.

### 6.1. Transactional outbox

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 'order-42';

INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    event_type,
    payload,
    created_at
) VALUES (
    'event-42',
    'order-42',
    'OrderConfirmed',
    '{"order_id":"order-42"}',
    CURRENT_TIMESTAMP
);

COMMIT;
```

Publisher đọc outbox theo trạng thái/chốt lease, gửi event rồi cập nhật delivery state. Việc gửi và đánh dấu publish không thể mặc nhiên coi là một transaction nguyên tử nếu broker và database độc lập. Vì vậy, event ID phải ổn định và consumer cần dedupe.

### 6.2. Crash window của outbox publisher

| Thời điểm crash | Trạng thái | Hành vi cần có |
|---|---|---|
| Trước khi đọc outbox | Event còn pending | Publisher đọc ở lần chạy sau |
| Sau khi claim, trước publish | Event có thể đang leased | Lease hết hạn hoặc claim được phục hồi |
| Sau publish, trước mark delivered | Broker có event nhưng DB chưa đánh dấu | Publisher có thể gửi lại; consumer dedupe |
| Sau mark delivered | Event đã được publish theo contract | Không gửi lại ngoài policy replay |

Outbox cần claim/lease an toàn, retry có giới hạn và cơ chế giải phóng claim khi worker chết. Nếu event bị kẹt ở trạng thái processing vô hạn, cần timeout/lease expiry và reconciliation.

## 7. Tác dụng phụ ở hệ thống ngoài database

Gọi API thanh toán, gửi email hoặc webhook không thể được bao trùm bởi transaction database cục bộ. Consumer có thể gửi request, phía đối tác thực hiện thành công nhưng response bị mất. Retry không có idempotency có thể tạo tác dụng phụ trùng.

### 7.1. Idempotency phía API đích

Nếu API ngoài hỗ trợ idempotency key, dùng key ổn định theo logical operation. Gửi cùng key và payload trong các lần retry để đích trả cùng kết quả hoặc trạng thái đã biết. Kiểm tra semantics: key được lưu trong bao lâu, scope theo account/resource nào và xử lý payload khác ra sao.

### 7.2. Query trạng thái trước khi retry

Nếu request timeout và API đích không cung cấp idempotency, có thể cần endpoint tra cứu theo merchant reference/operation ID. Trước khi gửi lại, kiểm tra liệu tác dụng phụ đã được thực hiện. Tuy nhiên, query-then-act cũng có race nếu hai retry đồng thời; cần lock, unique reference hoặc cơ chế đồng bộ ở đích.

### 7.3. Saga và compensation

Một nghiệp vụ nhiều bước qua nhiều service có thể dùng saga. Mỗi bước có action và compensation tương ứng khi bước sau thất bại. Compensation không phải rollback tức thời và có thể thất bại hoặc cần retry. Test phải kiểm tra cả crash giữa các bước, duplicate command, compensation lặp và trạng thái cuối.

Ví dụ đặt hàng:

1. Reserve inventory.
2. Authorize payment.
3. Confirm order.
4. Publish order event.

Nếu payment thành công nhưng confirm order lỗi, saga có thể void/refund payment và release inventory. Mỗi bước cần operation ID và idempotency. Kiểm thử crash tại từng boundary và xác minh không để lại reservation/payment ở trạng thái không rõ vô hạn.

## 8. Transaction boundary và thứ tự ACK

Để thiết kế an toàn, phải quyết định transaction nào bao trùm các thay đổi và bước nào có thể được lặp.

### 8.1. Database side effect cùng database

Nếu side effect và inbox/dedupe record cùng nằm trong một database, có thể dùng một transaction ACID:

```text
BEGIN DATABASE TRANSACTION
    insert inbox/message key if absent
    if new:
        apply business update
        write result/marker
COMMIT DATABASE TRANSACTION
ACK BROKER MESSAGE
```

Crash trước commit: transaction rollback, broker redeliver. Crash sau commit trước ACK: broker redeliver, inbox key ngăn duplicate. Đây là mô hình phổ biến để đạt effectively-once cho side effect trong cùng database, với điều kiện unique constraint, transaction isolation và durability đúng.

### 8.2. ACK trước database commit

```text
RECEIVE
ACK BROKER
BEGIN DATABASE TRANSACTION
    apply business update
COMMIT
```

Nếu crash sau ACK trước commit, broker có thể không giao lại message. Công việc bị mất. Chỉ dùng thứ tự này nếu có một cơ chế khác đảm bảo công việc không bị mất hoặc semantics cho phép bỏ qua.

### 8.3. Side effect ngoài transaction

Nếu side effect là API ngoài, email hoặc file/object, không thể giả định transaction database sẽ rollback nó. Cần idempotency key ở đích, outbox/inbox, saga hoặc reconciliation. Ghi rõ mức đảm bảo thực tế và cửa sổ còn rủi ro.

### 8.4. Batch processing và offset commit

Với broker dùng partition offset, commit offset N có thể xác nhận tất cả message đến N đã xử lý. Nếu xử lý song song không theo thứ tự, commit offset cao hơn khi message thấp hơn chưa hoàn tất có thể làm message chưa xử lý bị bỏ qua sau crash.

Ví dụ partition có offset 100, 101, 102. Worker xử lý 100 chậm nhưng 101 và 102 xong trước. Nếu commit 102 trong khi 100 chưa hoàn tất, restart có thể tiếp tục từ 103 tùy semantics và làm mất 100. Cần commit offset theo contiguous completed range hoặc dùng cơ chế client/broker bảo đảm thứ tự phù hợp.

## 9. Thiết kế fault injection cho consumer crash

Không chỉ kill process ngẫu nhiên. Để kiểm tra từng cửa sổ, cần test hook hoặc fault controller tại các boundary có tên ổn định.

Các điểm gợi ý:

- `after_receive_before_process`
- `during_side_effect_before_commit`
- `after_database_commit_before_ack`
- `before_ack_send`
- `after_ack_send_before_ack_result`
- `after_ack_before_followup_effect` (chỉ khi thiết kế có thứ tự này)
- `after_external_effect_before_local_record`
- `during_outbox_publish_before_mark`
- `after_offset_commit_before_batch_complete`

Mỗi hook chỉ nên hoạt động trong môi trường thử nghiệm hoặc khi có run ID rõ ràng. Dùng kill switch, timeout tự giải phóng và cleanup để không giữ consumer ở trạng thái pause ngoài dự kiến.

### 9.1. Baseline trước khi fault

Ghi lại:

- Broker/topic/queue/partition và delivery semantics.
- Consumer group, instance ID, concurrency và ACK/commit config.
- Visibility timeout/session timeout/heartbeat nếu áp dụng.
- Retry policy, DLQ policy và max delivery count.
- Database/API đích, transaction boundary và idempotency support.
- Queue depth, oldest message age, consumer lag và processing rate.
- Manifest message/operation ID và trạng thái dữ liệu ban đầu.
- Request success/error, side effect count và latency baseline.

Không chạy nếu có message unresolved hoặc backlog từ lần test trước chưa được đối soát. Nếu không biết baseline, không thể phân biệt duplicate do test mới với dữ liệu tồn dư.

### 9.2. Tiêm crash theo từng cửa sổ

Với mỗi run:

1. Tạo message có run ID, message ID và operation ID riêng.
2. Chờ consumer xác nhận đã tới synchronization point.
3. Controller kích hoạt crash/kill/pause đúng điểm.
4. Chờ broker phát hiện consumer mất hoặc visibility timeout hết.
5. Quan sát redelivery và consumer mới nhận message.
6. Đối chiếu side effect theo operation ID.
7. Xác minh message được ACK/commit cuối cùng hoặc chuyển DLQ theo policy.
8. Thu metric recovery, duplicate, missing và unresolved.

Không gộp nhiều crash window vào cùng một run ban đầu. Nếu test fail, cần biết process dừng trước hay sau commit/ACK. Sau khi từng cửa sổ đã rõ, có thể kết hợp crash với network partition, database restart hoặc broker rebalance.

### 9.3. Crash trong side effect database

Đặt hook trước commit và sau commit. Nếu transaction rollback, message phải được giao lại và side effect được thực hiện một lần khi retry. Nếu transaction đã commit nhưng ACK chưa ghi nhận, redelivery phải được dedupe bằng inbox/idempotency.

### 9.4. Crash khi gọi API ngoài

Mô phỏng response bị drop sau khi API đích đã ghi nhận request. Consumer không thể biết chắc tác dụng phụ đã xảy ra. Test xác minh idempotency key hoặc status lookup ngăn giao dịch trùng, và unresolved operation được reconcile.

### 9.5. Crash sau ACK

Nếu implementation ACK trước khi side effect hoàn tất, tiêm crash ngay sau ACK để xác minh failure mode. Nếu đây là thiết kế có chủ đích, phải có cơ chế durable handoff khác và test cơ chế đó. Nếu không, bài test phải phát hiện message đã biến mất trong khi side effect chưa xảy ra.

## 10. Oracle và đối soát kết quả

Test phải dùng nguồn sự thật độc lập với log của consumer. Một consumer có thể log “processed” trước commit hoặc ACK; log đó không chứng minh tác dụng phụ đã bền vững.

### 10.1. Message manifest

Tạo manifest trước khi phát message:

| Field | Ý nghĩa |
|---|---|
| `run_id` | Lần chạy kiểm thử |
| `message_id` | Định danh message trong queue |
| `operation_id` | Logical operation xuyên redelivery |
| `idempotency_key` | Khóa chống side effect trùng |
| `payload_hash` | Xác minh payload không đổi |
| `expected_effect` | Tác dụng phụ mong đợi |
| `expected_count` | Số lần tác dụng phụ hợp lệ, thường là một |
| `published_at` | Thời điểm publish |
| `ack_state` | Trạng thái ACK/offset nếu quan sát được |

Manifest cần được lưu bền vững ngoài queue và consumer instance có thể bị crash. Sau test, đối chiếu toàn bộ manifest với trạng thái broker và hệ thống đích.

### 10.2. Phân loại kết quả

| Trạng thái | Diễn giải | Hành động |
|---|---|---|
| Effect đúng một lần, message ACK | Thành công theo contract | PASS |
| Effect không có, message còn hoặc redeliver | Chưa hoàn tất, có thể phục hồi | Theo dõi retry đến deadline |
| Effect trùng, message redeliver | Idempotency/dedupe không bảo vệ | REGRESSION |
| Message ACK nhưng effect không có | Công việc bị mất hoặc ACK quá sớm | REGRESSION |
| Effect có nhưng ACK chưa rõ | Có thể redeliver | Đối soát idempotency và broker state |
| Effect không rõ vì API timeout | Unknown outcome | UNRESOLVED, query/reconcile |
| Message vào DLQ | Đã vượt retry policy | Kiểm tra lý do, payload và recovery path |
| Effect sai payload/version | Message/schema/processing contract lỗi | REGRESSION |

Không tự động xem DLQ là xử lý thành công. DLQ là cơ chế cô lập message lỗi; cần có alert, owner, retention và quy trình replay có kiểm soát.

### 10.3. Reconciliation

Reconciliation so sánh message manifest với side effect thực tế:

- Message đã publish nhưng không có effect và không còn trong queue/DLQ.
- Message được giao nhiều lần nhưng effect phải chỉ xuất hiện một lần.
- Effect đã commit nhưng broker chưa ghi nhận ACK.
- Message vào DLQ nhưng operation đã được thực hiện trước đó.
- Nhiều event cùng operation ID nhưng payload hash khác nhau.
- Operation đang pending quá thời hạn.

Kết quả reconciliation cần phân loại missing, duplicate, mismatch và unresolved; không chỉ đếm số row trong database.

## 11. Retry, backoff, visibility timeout và DLQ

Retry là một phần của recovery, nhưng policy sai có thể khuếch đại tải hoặc làm message bị kẹt.

### 11.1. Visibility timeout và lease giao message

Với queue dùng visibility timeout, message sau khi giao sẽ tạm ẩn khỏi consumer khác trong khoảng thời gian định trước. Nếu consumer không ACK trước khi timeout, message có thể được giao lại. Nếu timeout ngắn hơn thời gian side effect hợp lệ, hai consumer có thể cùng xử lý một message.

Với broker dùng session/heartbeat/partition ownership, redelivery có thể xảy ra khi consumer mất heartbeat, session timeout hoặc rebalance. Semantics khác nhau; test cần ghi đúng trigger khiến message được giao lại.

### 11.2. Timeout không nên nhỏ hơn workload hợp lệ một cách tùy tiện

Visibility/session timeout cần xét đến tail processing time, retry, GC pause và network delay. Quá ngắn làm duplicate đồng thời; quá dài làm recovery chậm khi consumer crash. Nếu xử lý có thể kéo dài, dùng heartbeat/lease extension theo cơ chế được broker hỗ trợ, nhưng vẫn cần idempotency vì consumer có thể mất quyền đột ngột.

### 11.3. Backoff và retry budget

Dùng exponential backoff và jitter để tránh nhiều consumer retry đồng thời. Đặt max attempt, tổng deadline và giới hạn concurrency. Lỗi cấu hình hoặc payload không hợp lệ thường không nên retry liên tục; đưa vào DLQ hoặc quarantine theo policy.

### 11.4. Dead-letter queue

DLQ giữ message vượt chính sách retry. Cần lưu original message ID, operation ID, lỗi cuối, attempt count, thời điểm và consumer version. Replay DLQ phải có kiểm tra idempotency và trạng thái side effect trước đó; nếu side effect đã xảy ra nhưng ACK bị mất, replay mù có thể tạo duplicate.

## 12. Queue ordering, partition và concurrent consumer

Nhiều consumer có thể xử lý message đồng thời. Điều này tăng throughput nhưng có thể làm thứ tự hoàn tất khác thứ tự nhận.

Ví dụ cùng aggregate `order-42` có event version 5 và 6. Consumer A nhận version 5 nhưng chậm; consumer B xử lý version 6 trước. Nếu side effect không kiểm tra version, version 5 có thể ghi đè trạng thái mới hơn.

Biện pháp:

- Partition theo aggregate key khi cần thứ tự trong phạm vi aggregate.
- Kiểm tra version/sequence ở database trước khi cập nhật.
- Dùng optimistic concurrency hoặc conditional update.
- Chỉ commit contiguous offset khi các message trước đó đã hoàn tất.
- Dedupe theo event/operation ID.
- Xử lý redelivery và out-of-order như trường hợp bình thường.

Kiểm thử crash cần bao gồm rebalance hoặc worker thay thế trong lúc message đang in-flight, không chỉ kill một consumer đơn lẻ.

## 13. SLI/SLO và chỉ số reliability cho consumer

Consumer có thể đang chạy và nhận message nhưng không xử lý được backlog. Readiness đơn thuần không thể hiện chất lượng xử lý.

Các SLI hữu ích:

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Delivery | Published, delivered, redelivered, ACKed, DLQ count | Message đang đi qua pipeline thế nào? |
| Processing | Processing success/error, duration p95/p99 | Consumer hoàn tất xử lý đúng và nhanh không? |
| Duplicate | Delivery attempt per message, duplicate side effect count | Redelivery có gây tác dụng phụ trùng không? |
| Loss | Published/eligible message không có effect hoặc terminal state | Có message bị mất không? |
| Backlog | Queue depth, oldest message age, consumer lag | Công việc đang chờ bao lâu? |
| Retry | Retry count, backoff duration, max attempt | Retry có bị storm hoặc kẹt không? |
| Recovery | Time to redelivery, first successful processing, backlog drain | Sau crash dịch vụ phục hồi khi nào? |
| Correctness | Missing/duplicate/mismatch/unresolved operation | Tác dụng phụ có đúng không? |

### 13.1. Processing success rate

Một cách tính:

\[
Processing\ Success\ Rate = \frac{Successful\ Logical\ Operations}{Eligible\ Logical\ Operations} \times 100\%
\]

Không dùng số delivery attempt làm mẫu số nếu mục tiêu là kết quả nghiệp vụ, vì một logical operation có thể được giao nhiều lần. Có thể báo thêm delivery attempt success/failure để chẩn đoán transport.

### 13.2. Duplicate rate

\[
Duplicate\ Rate = \frac{Operations\ with\ duplicate\ side\ effects}{Completed\ Logical\ Operations} \times 100\%
\]

Với nghiệp vụ có hard invariant như payment/ledger, duplicate có thể phải bằng 0 trong phạm vi được kiểm tra; không nên chỉ dựa vào tỷ lệ trung bình.

### 13.3. Message age và recovery

Queue depth có thể giảm nhưng message cũ nhất vẫn bị kẹt. Theo dõi oldest message age và age percentile. Sau consumer crash, đo thời gian từ first impact đến khi consumer mới xử lý thành công, rồi đo thời gian backlog drain về ngưỡng ổn định.

### 13.4. RTO và RPO trong xử lý sự kiện

RTO có thể là thời gian từ consumer failure đến khi processing capability phục hồi và backlog được xử lý trong ngưỡng. RPO liên quan đến message/event hoặc tác dụng phụ có thể mất sau recovery. Cần định nghĩa rõ message đã publish, đã broker-ack, đã consumer-ack và effect đã commit là các mốc khác nhau.

## 14. Ma trận kiểm thử crash window

| Kịch bản | Fault point | Assertion chính |
|---|---|---|
| Crash sau receive | Trước side effect | Message redeliver; effect cuối cùng đúng một lần |
| Crash trong DB transaction | Trước commit | Transaction rollback; retry thực hiện thành công |
| Crash sau DB commit | Trước broker ACK | Redelivery bị inbox/idempotency dedupe |
| Crash trước ACK send | Side effect đã commit | Không tạo duplicate khi redelivery |
| ACK response bị drop | Sau gửi ACK | Hệ thống chịu được cả ACK đã/ chưa được broker ghi nhận |
| ACK trước effect | Sau ACK, trước side effect | Test phát hiện message loss nếu không có durable handoff |
| External API response bị drop | Đích đã thực hiện effect | Retry cùng idempotency key không tạo duplicate |
| Outbox publish xong rồi crash | Trước mark delivered | Event có thể gửi lại nhưng downstream dedupe |
| Consumer crash khi batch | Offset commit không theo contiguous completion | Không bỏ sót message chưa hoàn tất |
| Rebalance khi message in-flight | Consumer mất partition ownership | Worker cũ không ACK/commit sai; message được xử lý an toàn |
| Retry vượt giới hạn | Nhiều lần xử lý thất bại | DLQ có metadata và alert đúng |
| Duplicate delivery đồng thời | Hai consumer cùng nhận operation | Unique key/lock/transaction bảo vệ invariant |

## 15. Ví dụ thực hành: consumer ghi đơn hàng vào database

Một topic chứa event `OrderPaid`. Consumer cần cập nhật order sang `PAID` và ghi ledger entry. Cả hai thay đổi nằm trong cùng database.

### 15.1. Contract

- Một `operation_id` chỉ tạo một ledger entry.
- Order chỉ chuyển sang `PAID` theo version hợp lệ.
- Inbox record và business side effect commit trong cùng transaction.
- Broker ACK chỉ được gửi sau database commit.
- Nếu crash sau commit trước ACK, redelivery không tạo ledger entry mới.

### 15.2. Test schedule

1. Publish `OrderPaid` với message ID và operation ID riêng.
2. Consumer nhận message và mở transaction.
3. Consumer insert inbox record.
4. Consumer cập nhật order và insert ledger entry.
5. Test hook dừng consumer ngay trước commit; xác minh transaction chưa tạo side effect bền vững.
6. Restart consumer; broker redeliver; consumer xử lý thành công.
7. Chạy một lần khác, dừng consumer ngay sau commit nhưng trước ACK.
8. Restart; broker redeliver; inbox unique key nhận diện duplicate.
9. Xác minh chỉ một ledger entry và order version đúng.

### 15.3. Oracle

- Một inbox record cho operation theo key đã chọn.
- Một ledger entry đúng amount/currency/reference.
- Order state là `PAID` và version không lùi.
- Broker message được ACK/offset commit cuối cùng.
- Không có unresolved operation sau reconciliation.
- Queue age và processing latency trở lại baseline.

## 16. Ví dụ thực hành: consumer gọi API thanh toán

Consumer nhận `CapturePayment` và gọi payment provider. Provider có thể xử lý thành công nhưng response bị mất do consumer crash hoặc network interruption.

### 16.1. Kịch bản

1. Tạo payment operation với idempotency key ổn định.
2. Consumer gửi request đến provider.
3. Test proxy ghi nhận provider đã trả kết quả thành công nhưng drop response về consumer.
4. Consumer không ACK message và process bị restart.
5. Broker redeliver message cho consumer mới.
6. Consumer gửi lại cùng idempotency key.
7. Provider trả lại kết quả đã có hoặc status lookup xác nhận giao dịch trước đó.
8. Consumer lưu kết quả và ACK message.

### 16.2. Assertion

- Chỉ một payment capture được ghi nhận ở provider.
- Cùng idempotency key được dùng cho retry.
- Payload hash không thay đổi giữa các attempt.
- Local payment state hội tụ về kết quả provider.
- Không có message bị ACK khi payment state còn unresolved.
- Nếu provider không hỗ trợ idempotency/status lookup, workflow phải giữ unresolved và dùng reconciliation/manual review thay vì retry mù.

## 17. Những sai lầm thường gặp

- **ACK trước side effect:** có thể làm mất công việc sau crash.
- **Side effect rồi ACK nhưng không idempotent:** crash giữa hai bước tạo duplicate.
- **Coi timeout là rollback:** hệ thống đích có thể đã commit nhưng response bị mất.
- **Dùng message delivery ID thay operation ID:** redelivery có thể tạo key khác và không dedupe được.
- **Ghi dedupe key tách transaction với side effect:** crash giữa hai bước tạo missing effect hoặc duplicate.
- **Tin vào exactly-once của broker cho API ngoài:** broker transaction không bao trùm hệ thống độc lập.
- **Auto-commit offset khi batch chưa hoàn tất:** crash có thể bỏ qua message đang xử lý.
- **Visibility timeout quá ngắn:** message được giao lại khi consumer cũ vẫn đang làm việc.
- **Visibility timeout quá dài:** recovery sau crash bị chậm.
- **Không kiểm tra duplicate side effect:** chỉ đếm message ACK nên bỏ sót lỗi nghiệp vụ.
- **DLQ được coi là thành công:** message bị cô lập nhưng công việc chưa hoàn tất.
- **Replay DLQ không đối soát:** có thể thực hiện lại side effect đã xảy ra.
- **Không test response bị mất:** bỏ sót trạng thái unknown outcome ở external API.
- **Không test crash sau commit:** chỉ kiểm tra rollback path mà bỏ qua redelivery duplicate.
- **Không lưu manifest độc lập:** không biết message nào bị thiếu hoặc tác dụng phụ nào bị lặp.
- **Không dọn test hook/consumer:** lần chạy sau có thể bị giữ hoặc xử lý message cũ.

## 18. Quy trình kiểm thử consumer crash

1. **Xác định delivery semantics:** broker, ACK/offset, auto-commit, visibility/session timeout và redelivery policy.
2. **Mô tả side effect:** resource đích, transaction boundary, operation identity và idempotency support.
3. **Định nghĩa crash windows:** trước receive, trước/during/after effect, trước/sau ACK và response unknown.
4. **Tạo manifest:** run ID, message ID, operation ID, payload hash và expected effect.
5. **Đo baseline:** queue depth/age, consumer lag, processing latency, side effect count và SLI.
6. **Đặt fault hooks:** synchronization point có tên, timeout và kill switch.
7. **Tiêm crash từng cửa sổ:** dừng/pause process đúng điểm, không gộp nhiều fault lúc đầu.
8. **Quan sát redelivery:** consumer mới nhận message, attempt count và partition/visibility state.
9. **Đối soát side effect:** kiểm tra missing, duplicate, mismatch và unresolved bằng oracle độc lập.
10. **Kiểm tra recovery:** ACK/commit cuối, DLQ, backlog drain, RTO/RPO và stable window.
11. **Cleanup:** gỡ hook, dừng worker, xóa fixture, release lock và xác minh queue sạch.
12. **Báo cáo:** timeline, delivery semantics, assertion, evidence và giới hạn kết luận.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Publish message và lưu manifest] --> B[Consumer nhận message]
    B --> C[Tiến tới crash window đã chọn]
    C --> D[Tiêm crash/pause/drop response]
    D --> E[Broker redelivery hoặc giữ ACK state]
    E --> F[Consumer mới xử lý/reconcile]
    F --> G[Đối soát side effect theo operation ID]
    G --> H{Missing, duplicate hoặc mismatch?}
    H -->|Có| I[Regression và điều tra]
    H -->|Không| J[Kiểm tra ACK, DLQ và backlog]
    J --> K[Đo recovery và cleanup]
```

## 19. Bằng chứng và báo cáo kết quả

Một báo cáo có thể được review lại cần lưu:

- Broker/queue/topic/partition và delivery semantics.
- Consumer/client version, consumer group, concurrency và ACK/commit configuration.
- Message ID, operation ID, idempotency key, payload hash và run ID.
- Crash point, fault ID, thời điểm nhận message, side effect, commit, ACK và restart.
- Redelivery count, visibility/session timeout và consumer assignment/rebalance.
- Database transaction/inbox/outbox state hoặc external API idempotency/status result.
- Số side effect expected/observed, missing, duplicate, mismatch và unresolved.
- Queue depth, oldest message age, lag, retry, DLQ và processing latency.
- RTO/recovery time, backlog drain và SLI/SLO trước/sau fault.
- Log, trace, metric, manifest, reconciliation output và cleanup report.
- Clock source, timestamp uncertainty, test hook version và giới hạn telemetry.

Phân biệt `observed`, `derived` và `estimated`. Ví dụ, thời điểm consumer process exit là observed; thời gian đến redelivery là derived từ hai mốc; thời điểm external API thực hiện side effect có thể chỉ là estimated nếu provider không cung cấp event/operation record đáng tin cậy.

Không lưu secret, payment credential hoặc payload nhạy cảm trong artifact. Dùng dữ liệu thử nghiệm, redact log và giữ correlation ID đủ để liên kết message với side effect.

## 20. Tiêu chí hoàn tất

Một bài kiểm thử consumer crash đạt khi:

- Các crash window quan trọng được xác định và thử riêng.
- Message chưa hoàn tất không bị mất ngoài contract.
- Side effect đã commit trước crash không bị lặp khi redelivery.
- ACK/offset chỉ được ghi sau khi tác dụng phụ bền vững hoặc có durable handoff tương đương.
- Unknown outcome được giữ và reconciliation xử lý, không retry mù.
- Idempotency/inbox/outbox được kiểm tra tại đúng transaction boundary.
- External API retry dùng idempotency hoặc status lookup theo contract.
- Batch/partition commit không bỏ qua message chưa hoàn tất.
- Retry, visibility timeout, DLQ và backoff đáp ứng recovery policy.
- Queue age, processing success, duplicate rate và user-facing SLI trở lại mục tiêu.
- RTO/backlog drain đạt ngưỡng; missing/duplicate operation được đối soát.
- Fault hook, consumer và fixture được cleanup; không còn message/test state mồ côi.
- Evidence đủ để tái hiện crash window và chứng minh kết quả.

Không kết luận consumer an toàn chỉ vì message cuối cùng đã ACK. Cần xác minh tác dụng phụ đúng và đúng số lần. Không kết luận message bị mất chỉ vì client timeout; side effect có thể đã commit. Không kết luận exactly-once chỉ từ broker semantics nếu tác dụng phụ nằm ngoài broker. Khi trạng thái chưa rõ, giữ operation unresolved và đối soát bằng operation ID thay vì đưa ra kết luận thiếu bằng chứng.

Consumer crash trước hoặc sau khi ghi tác dụng phụ là failure mode cốt lõi của hệ thống xử lý sự kiện. Khi phân chia rõ crash window, hiểu delivery/ACK semantics, đặt idempotency cùng transaction boundary và kiểm tra bằng fault injection có kiểm soát, nhóm có thể chứng minh message được phục hồi mà không mất công việc hoặc nhân đôi tác dụng phụ. Kết hợp queue metrics, data reconciliation và user-facing SLI/SLO giúp đánh giá recovery thực tế thay vì chỉ dựa vào trạng thái process hoặc số message đã ACK.
