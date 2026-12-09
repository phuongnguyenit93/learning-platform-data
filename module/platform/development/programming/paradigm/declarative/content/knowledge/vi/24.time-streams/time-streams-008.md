# Đặc tả luồng không tự bảo đảm tính bền vững hoặc chuyển giao đúng một lần

Một pipeline khai báo mô tả dữ liệu đi qua những phép biến đổi nào và kết quả mong muốn là gì. Ví dụ, một luồng đơn hàng có thể lọc sự kiện đã thanh toán, nhóm theo khách hàng, tính tổng tiền trong cửa sổ thời gian rồi ghi kết quả vào một kho dữ liệu. Đặc tả này nói về **ngữ nghĩa xử lý dữ liệu**. Nó chưa tự nói dữ liệu có được lưu bền sau sự cố hay một sự kiện có thể được giao và xử lý bao nhiêu lần.

Một luồng có thể cho kết quả đúng khi chạy bình thường nhưng mất dữ liệu khi tiến trình dừng đột ngột. Nó cũng có thể xử lý lại một sự kiện sau khi consumer khởi động lại, khiến cùng một phép cộng được áp dụng hai lần. Ngay cả khi broker bảo đảm một giao dịch đọc và ghi trong phạm vi broker, thao tác cập nhật database hoặc gọi dịch vụ thanh toán bên ngoài vẫn có thể bị lặp nếu không có cơ chế phối hợp phù hợp.

Vì vậy, khi thiết kế hệ thống dựa trên stream, cần tách ít nhất năm câu hỏi:

1. **Durability:** dữ liệu đã được ghi có còn tồn tại sau crash hoặc mất node không?
2. **Delivery:** một bản ghi có thể không được giao, được giao lại hoặc xuất hiện nhiều lần không?
3. **Processing:** runtime có thể chạy lại phép biến đổi trên cùng bản ghi không?
4. **State consistency:** kết quả xử lý và vị trí đọc (offset/checkpoint) có được lưu nhất quán không?
5. **External effects:** email, thanh toán, API call hoặc thay đổi ở hệ thống khác có thể bị lặp hay thất lạc không?

Một đặc tả khai báo thường tập trung vào source, transformation và sink. Các bảo đảm về lưu bền, retry, checkpoint, transaction và idempotency đến từ broker, runtime, storage, giao thức và cách tích hợp các thành phần đó.

## 1. Đặc tả luồng mô tả điều gì?

Một stream specification thường mô tả:

- Nguồn dữ liệu và schema của sự kiện.
- Các phép lọc, biến đổi, join, aggregate hoặc window.
- Quy tắc xử lý event time hoặc processing time.
- Trạng thái cần duy trì giữa các sự kiện.
- Sink hoặc dạng kết quả cần tạo.
- Một số thuộc tính vận hành như parallelism, partitioning hoặc retention.

Ví dụ pipeline khái niệm:

~~~text
Order events
    |
    v
Filter status = PAID
    |
    v
Extract customerId and amount
    |
    v
Aggregate by customer in a time window
    |
    v
Write customer totals
~~~

Đặc tả có thể diễn đạt bằng SQL streaming, Java Stream, một DSL pipeline hoặc cấu hình của một stream processor.

Điều đặc tả này chưa nói rõ:

- Source có lưu sự kiện trên đĩa hay chỉ giữ trong bộ nhớ.
- Producer nhận xác nhận sau khi dữ liệu đã được replicate hay chưa.
- Consumer commit offset trước hay sau khi ghi kết quả.
- State của aggregate được checkpoint cùng vị trí source hay không.
- Retry có thể đưa cùng event đến consumer nhiều lần không.
- Sink có transaction hoặc idempotency key không.
- Việc gửi notification có được phối hợp với việc ghi kết quả không.

Nếu các thuộc tính này không được chỉ định ở tầng triển khai, không thể suy ra chúng từ việc pipeline viết theo phong cách khai báo.

### 1.1. Declarative transformation không đồng nghĩa với durable execution

Ví dụ Java Stream:

~~~java
List<LedgerEntry> entries = events.stream()
    .filter(event -> event.type().equals("PAYMENT"))
    .map(this::toLedgerEntry)
    .toList();
~~~

Biểu thức mô tả một pipeline trên nguồn dữ liệu mà chương trình đang có. Nó không tự tạo durable log, checkpoint, retry hay transaction.

Một distributed stream runtime có thể thực hiện cùng phép biến đổi trên nguồn bền vững và lưu state theo checkpoint. Đó là khả năng của runtime cùng cấu hình và sink, không phải hệ quả tự động của cú pháp filter hoặc map.

### 1.2. Phân biệt plan với guarantee

Execution plan mô tả engine sẽ thực hiện công việc thế nào. Guarantee mô tả những điều hệ thống cam kết trong các tình huống lỗi được xác định.

| Mô tả | Loại thông tin |
|---|---|
| Filter trước aggregate | Logical transformation |
| Có 12 source partitions | Topology/parallelism |
| Đọc lại từ offset đã commit | Recovery policy |
| Replicate log sang nhiều node | Durability mechanism |
| Commit output và offset trong một transaction | Atomicity mechanism |
| Dùng event ID để bỏ qua bản ghi đã xử lý | Deduplication strategy |

Một pipeline có physical plan tối ưu vẫn có thể mất dữ liệu nếu commit/ack sai thời điểm. Ngược lại, pipeline có bảo đảm giao nhận tốt vẫn có thể xử lý chậm hoặc tốn tài nguyên.

## 2. Durability: dữ liệu có tồn tại sau sự cố không?

Durability là thuộc tính cho biết dữ liệu đã được xác nhận ghi có còn tồn tại sau các lỗi nằm trong threat model hay không.

Với stream, durability có thể liên quan tới:

- Event log hoặc message broker.
- Database sink.
- State store của stream processor.
- Checkpoint và snapshot.
- Outbox table.
- Replicated storage.
- Backup và retention policy.

### 2.1. In-memory stream

Một collection hoặc stream trong bộ nhớ chỉ tồn tại trong vòng đời tiến trình hoặc object liên quan. Nếu process crash trước khi kết quả được lưu ở nơi bền vững, dữ liệu có thể mất.

Ví dụ:

~~~java
List<Event> pending = new ArrayList<>();
pending.add(event);

process(pending);
~~~

Danh sách pending không phải durable queue. Việc process chạy thành công không chứng minh dữ liệu được lưu sau khi máy tắt.

### 2.2. Durable log

Một broker hoặc log-based system có thể append event vào log và giữ chúng trong một khoảng retention. Consumer đọc theo offset.

Một log bền vững thường dựa vào một hoặc nhiều cơ chế:

- Ghi xuống persistent storage.
- Replication sang node khác.
- Xác nhận ghi theo policy.
- Recovery metadata.
- Kiểm tra checksum hoặc cơ chế phát hiện corruption.
- Retention và compaction được cấu hình.

Durability thực tế phụ thuộc cấu hình và loại lỗi cần chịu được. Replication factor cao nhưng producer chỉ chờ leader ack có thể có semantics khác với việc chờ nhiều replica xác nhận. Một lần ghi vào page cache cũng khác với một cam kết đã được flush xuống thiết bị lưu trữ, tùy broker và storage.

### 2.3. Acknowledgement của producer

Producer thường gửi record và chờ acknowledgement. Nhưng cần biết acknowledgement có nghĩa gì:

- Broker leader đã nhận record?
- Record đã được append vào log?
- Đã replicate tới đủ replica?
- Đã được flush bền vững?
- Record có thể bị mất khi failover trong một cấu hình cụ thể không?

Không nên diễn giải một API call thành “đã lưu an toàn” nếu tài liệu của broker không cam kết điều đó.

Ví dụ trong một broker phân tán, policy có thể yêu cầu acknowledgement từ tất cả replica đang ở trạng thái in-sync. Nếu số replica sẵn sàng giảm dưới ngưỡng, broker có thể từ chối ghi thay vì xác nhận với độ bền thấp hơn. Đó là trade-off giữa availability và durability theo policy.

### 2.4. Retention không giống durability vô hạn

Log có thể bền trong một khoảng thời gian hoặc đến khi đạt giới hạn dung lượng. Khi retention xóa record cũ, consumer chưa đọc có thể không còn khả năng replay.

Cần xác định:

- Retention theo thời gian hay dung lượng.
- Consumer chậm hơn retention được xử lý thế nào.
- Có compaction theo key không.
- Có backup/snapshot cho dữ liệu cần lưu lâu dài không.
- Có chính sách khôi phục sau khi xóa nhầm không.

Một stream broker thường không thay thế hệ thống lưu trữ lịch sử lâu dài nếu retention không được thiết kế cho mục đích đó.

## 3. Delivery semantics: một sự kiện có thể được giao bao nhiêu lần?

Delivery semantics mô tả cách hệ thống giao bản ghi từ producer/source tới consumer trong điều kiện lỗi và retry. Ba thuật ngữ thường gặp là at-most-once, at-least-once và exactly-once.

Cần cẩn thận với từ “once”: một hệ thống có thể giao message nhiều lần nhưng vẫn bảo đảm hiệu ứng cuối cùng chỉ được áp dụng một lần nhờ idempotency hoặc transaction. Vì vậy, phải nói rõ đang mô tả delivery, processing hay effect.

### 3.1. At-most-once

At-most-once nghĩa là một bản ghi được giao/xử lý không quá một lần theo phạm vi semantics được công bố. Hệ thống tránh retry hoặc ghi nhận vị trí đọc trước khi xử lý xong.

Ưu điểm:

- Không phải xử lý duplicate do retry trong phạm vi bảo đảm.
- Có thể giảm độ trễ và trạng thái phối hợp.
- Phù hợp với dữ liệu có thể chấp nhận mất.

Nhược điểm:

- Nếu consumer crash sau khi commit offset nhưng trước khi xử lý, sự kiện có thể bị bỏ qua.
- Nếu sink tạm thời unavailable, dữ liệu có thể không được áp dụng lại.

Ví dụ failure window:

~~~text
1. Consumer đọc event E.
2. Commit offset của E.
3. Process crash trước khi ghi kết quả.
4. Khi khởi động lại, consumer bắt đầu sau E.
5. E không được xử lý lại.
~~~

At-most-once không có nghĩa hệ thống không bao giờ gặp duplicate từ mọi nguồn. Nó chỉ mô tả cách giao nhận trong phạm vi giao thức và cấu hình cụ thể.

### 3.2. At-least-once

At-least-once nghĩa là hệ thống tiếp tục retry hoặc giao lại cho đến khi nhận được acknowledgement theo contract. Bản ghi không bị bỏ qua trong các điều kiện lỗi mà guarantee bao phủ, nhưng có thể xuất hiện nhiều lần.

Ví dụ:

~~~text
1. Consumer đọc event E.
2. Ghi kết quả vào database.
3. Process crash trước khi commit offset/ack.
4. Consumer khởi động lại và đọc lại E.
5. Ghi kết quả lần thứ hai.
~~~

Ưu điểm:

- Hạn chế mất message do crash giữa xử lý và ack.
- Hợp với các hệ thống cần ưu tiên không bỏ sót sự kiện.
- Có thể triển khai bằng retry và acknowledgement tương đối đơn giản.

Nhược điểm:

- Consumer phải chịu duplicate.
- Sink cần idempotency hoặc deduplication.
- Retry có thể làm thay đổi thứ tự quan sát.
- Poison message có thể bị retry liên tục nếu không có chính sách xử lý.

At-least-once thường là lựa chọn thực tế khi muốn bảo đảm xử lý cuối cùng và có thể thiết kế consumer idempotent.

### 3.3. Exactly-once

Exactly-once là thuật ngữ dễ gây hiểu nhầm nếu không nêu rõ ranh giới.

Có thể có các guarantee khác nhau:

- Một message được commit đúng một lần trong log.
- Một input record đóng góp đúng một lần vào state của stream processor.
- Output record và source offset được commit nguyên tử trong cùng broker transaction.
- Một thay đổi trong database được áp dụng đúng một lần theo event ID.
- Một hành động bên ngoài như charge card hoặc gửi email xảy ra đúng một lần.

Những điều này không tương đương nhau. Broker có thể hỗ trợ transactional processing trong broker, nhưng không tự kiểm soát database hoặc API bên ngoài.

Câu hỏi đúng không phải chỉ là “hệ thống có exactly-once không?”, mà là:

**Exactly-once đối với thao tác nào, trong transaction boundary nào, và khi gặp loại sự cố nào?**

### 3.4. So sánh ba semantics

| Semantics | Duplicate | Có thể mất do failure window | Gánh nặng ở consumer |
|---|---|---|---|
| At-most-once | Không retry trong phạm vi giao thức | Có | Thấp hơn |
| At-least-once | Có thể | Hạn chế trong điều kiện guarantee bao phủ | Phải idempotent/deduplicate |
| Exactly-once scoped | Phụ thuộc phạm vi transaction | Không mất/không lặp trong phạm vi được bảo vệ | Cần transaction, checkpoint hoặc dedup |

Không có semantics nào tự động bảo đảm toàn bộ hệ thống từ đầu đến cuối nếu các ranh giới chưa được phối hợp.

## 4. Failure windows: duplicate và loss xuất hiện ở đâu?

Để hiểu delivery semantics, hãy xét các thời điểm process có thể crash.

### 4.1. Commit offset trước khi ghi sink

~~~text
Read E
  |
Commit offset
  |
Crash
  |
Write sink never happens
~~~

Nếu offset đã được commit bền vững, consumer sẽ không đọc lại E theo vị trí đó. Kết quả có thể mất.

### 4.2. Ghi sink trước khi commit offset

~~~text
Read E
  |
Write sink
  |
Crash
  |
Offset not committed
  |
Read E again
  |
Write sink again
~~~

Kết quả có thể được ghi hai lần. Đây là failure window điển hình của at-least-once.

### 4.3. Commit offset và sink độc lập không tạo atomicity

Nếu offset nằm trong broker còn kết quả nằm trong database khác, hai lần commit riêng biệt có thể không cùng thành công.

Có thể xảy ra:

- Offset commit thành công, DB commit thất bại.
- DB commit thành công, offset commit thất bại.
- Client timeout và không biết transaction đã commit ở phía server hay chưa.
- Network partition làm trạng thái quan sát khác với trạng thái thực tế.

Muốn tránh khoảng trống này cần transaction chung, giao thức phối hợp hoặc idempotency ở sink.

### 4.4. Timeout không chứng minh thao tác thất bại

Khi gọi API bên ngoài, client có thể timeout sau khi server đã thực hiện hành động nhưng trước khi response đến. Nếu retry bằng request mới, hành động có thể lặp.

Đây là lý do idempotency key quan trọng. Client cần gửi cùng một logical operation ID khi retry để server có thể nhận ra request trùng nếu API hỗ trợ contract đó.

## 5. Consumer offset và acknowledgement

Offset là vị trí trong log hoặc stream mà consumer đã đọc/đã xử lý. Ý nghĩa của offset phụ thuộc hệ thống.

Một số hệ thống dùng acknowledgement riêng cho từng message; một số dùng committed offset đại diện vị trí tiếp theo cần đọc; một số runtime checkpoint nhiều partition và operator state cùng nhau.

### 5.1. Auto-commit

Auto-commit có thể commit vị trí đọc theo chu kỳ hoặc theo cơ chế client. Nếu commit xảy ra trước khi sink hoàn tất, crash có thể tạo loss. Nếu commit sau xử lý, crash ở khoảng giữa có thể tạo duplicate.

Không nên bật auto-commit rồi giả định nó đồng nghĩa với exactly-once. Cần hiểu commit cadence và semantics của client/broker.

### 5.2. Manual acknowledgement

Manual ack cho phép consumer quyết định thời điểm xác nhận message. Một chiến lược at-least-once thường ack sau khi sink xác nhận thành công.

Tuy nhiên, nếu consumer xử lý nhiều message song song, ack theo thứ tự hoàn tất có thể không tương thích với offset tuần tự hoặc cumulative acknowledgement. Cần quản lý contiguous completed offset hoặc dùng cơ chế ack của runtime.

### 5.3. Offset là một phần của state xử lý

Với stateful stream, chỉ lưu offset mà không lưu state aggregate tương ứng có thể làm recovery sai. Ngược lại, lưu state mới nhưng offset cũ có thể khiến event được áp dụng lại.

State và vị trí source phải đại diện cho cùng một điểm nhất quán (consistent cut).

## 6. Checkpoint: khôi phục cả vị trí đọc lẫn trạng thái tính toán

Một stream processor có stateful operators như window aggregate, join hoặc keyed state. Khi restart, nó cần khôi phục cả state và vị trí source để tiếp tục đúng.

Checkpoint thường ghi nhận:

- Offset/position của mỗi source partition.
- State của operator.
- Timer hoặc window metadata.
- Một số metadata của topology.
- Version/schema cần cho restore.

### 6.1. Consistent checkpoint

Một checkpoint hợp lệ phải đại diện một snapshot nhất quán giữa input positions và operator state.

Ví dụ, nếu aggregate state đã bao gồm event E nhưng source offset trong checkpoint vẫn đứng trước E, recovery có thể replay E và cộng lần nữa. Nếu offset đã đi qua E nhưng state chưa chứa E, event có thể bị bỏ sót.

Checkpoint barrier hoặc cơ chế snapshot tương đương giúp runtime xác định điểm nhất quán qua các operator và channel.

### 6.2. Checkpoint và savepoint

Tên gọi khác nhau theo framework. Thông thường checkpoint phục vụ recovery tự động và có thể được runtime quản lý theo retention; savepoint hoặc snapshot có thể được tạo chủ động để nâng cấp, di chuyển hoặc rollback.

Không nên mặc định mọi framework có cùng semantics, format hoặc compatibility.

### 6.3. Checkpoint phải được lưu bền vững

Nếu checkpoint chỉ nằm trên local disk của worker bị mất, khả năng recovery có thể mất theo. Cần cấu hình durable checkpoint storage, retention và quyền truy cập.

Ngoài ra, state backend có thể dùng local state kết hợp changelog hoặc remote object storage. Cần hiểu chính sách recovery của backend thực tế.

### 6.4. Checkpoint không tự làm external side effect exactly-once

Runtime có thể khôi phục state và source position nhất quán, nhưng nếu operator gọi API bên ngoài trong lúc xử lý, API đó có thể đã nhận request trước crash. Khi replay, request có thể được gửi lại.

External effects cần idempotency hoặc một transaction protocol riêng.

## 7. Exactly-once trong phạm vi broker transaction

Một số broker hỗ trợ producer transaction và cơ chế gắn việc đọc/commit offset với việc ghi output trong cùng transaction.

Mô hình khái niệm:

~~~text
Begin broker transaction
    |
Read input records
    |
Transform records
    |
Write output records
    |
Include consumed offsets
    |
Commit transaction
~~~

Nếu transaction abort, output và offset trong phạm vi transaction không được xem là đã commit. Khi retry, input có thể được đọc lại nhưng output transaction trước không xuất hiện như một kết quả đã commit.

Điều này có thể tạo exactly-once processing giữa input và output topic trong broker hỗ trợ semantics đó.

### 7.1. Phạm vi guarantee phải được nêu rõ

Broker transaction không tự bao gồm:

- Ghi vào database độc lập.
- Gửi email.
- Gọi payment gateway.
- Ghi file trên filesystem khác.
- Gọi HTTP service.
- Cập nhật cache không transactional.

Nếu một transaction vừa commit output topic vừa gọi API bên ngoài, API call vẫn có failure window riêng.

### 7.2. Transactional producer không đồng nghĩa toàn hệ thống exactly-once

Producer idempotence có thể ngăn duplicate do retry ở một số đường gửi tới broker. Transaction có thể atomically commit nhiều output records và offsets trong broker.

Nhưng consumer đọc output vẫn cần cấu hình isolation phù hợp và sink ngoài vẫn cần chiến lược riêng. Cần đọc guarantee của broker cụ thể thay vì suy rộng từ tên tính năng.

## 8. Atomic state update và offset trong cùng database

Nếu consumer ghi kết quả và lưu processed offset trong cùng một database hỗ trợ transaction, có thể tạo một ranh giới atomic.

Ví dụ:

~~~sql
BEGIN;

INSERT INTO processed_events(event_id)
VALUES (:event_id);

UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;

UPDATE consumer_offsets
SET next_offset = :next_offset
WHERE consumer_name = :consumer_name
  AND partition_id = :partition_id;

COMMIT;
~~~

Đây mới chỉ là khung minh họa. Cần bảo đảm event_id có unique constraint và duplicate được xử lý theo nhánh phù hợp, ví dụ insert conflict thì bỏ qua phần cập nhật business state.

### 8.1. Tại sao cùng transaction quan trọng?

Nếu transaction commit, cả business update và offset đều commit. Nếu rollback, cả hai cùng không commit. Khi consumer đọc lại event, database có thể xác định event đã được xử lý hoặc chưa.

### 8.2. Cần kiểm soát concurrency

Nhiều consumer không được cập nhật cùng một partition offset tùy tiện. Cần ownership/lease hoặc optimistic concurrency bằng version. Nếu consumer cũ vẫn chạy sau khi partition đã được giao cho consumer mới, fencing token hoặc cơ chế tương đương có thể ngăn stale writer.

### 8.3. Không phải lúc nào broker offset cũng lưu trong database sink

Nếu offset được commit ở broker riêng, transaction DB ở trên không tự atomic với broker offset. Có thể dùng inbox/dedup để chịu được redelivery, hoặc framework có transaction coordinator phù hợp.

## 9. Idempotency: xử lý lặp mà không nhân đôi hiệu ứng

Một thao tác idempotent là thao tác mà thực hiện lặp lại với cùng logical request không làm thay đổi kết quả cuối sau lần đầu.

Ví dụ gán trạng thái:

~~~sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;
~~~

Có thể idempotent về trạng thái nếu lặp lại vẫn cho status PAID. Nhưng trigger, audit row hoặc notification có thể vẫn phát sinh nhiều lần. Phải xét toàn bộ observable effects.

Ngược lại, phép cộng:

~~~sql
UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;
~~~

không idempotent nếu cùng event được áp dụng hai lần.

### 9.1. Idempotency key

Mỗi logical event hoặc command nên có một ID ổn định:

~~~text
event_id = "payment-evt-8f21"
~~~

Consumer có thể lưu ID này trong bảng đã xử lý:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Trong transaction:

1. Thử insert event_id.
2. Nếu đã tồn tại, xem đây là duplicate và bỏ qua business mutation.
3. Nếu insert mới, áp dụng business mutation.
4. Commit cả hai cùng lúc.

Unique constraint giúp bảo vệ trước hai consumer xử lý cùng event đồng thời.

### 9.2. Deduplication window và retention

Nếu xóa processed event ID sau 24 giờ nhưng broker có thể replay dữ liệu 7 ngày, event cũ có thể được áp dụng lại sau khi dedup record đã biến mất.

Retention của dedup store cần tương thích với:

- Broker retention.
- Replay/backfill policy.
- Thời gian retry tối đa.
- Disaster recovery window.
- Idempotency guarantee của business operation.

Không có một thời gian dedup phù hợp cho mọi hệ thống.

### 9.3. Idempotency key phải đại diện logical operation

Nếu retry tạo một UUID mới cho mỗi lần gửi, server không thể nhận ra đó là cùng một request. Key cần được tạo trước lần retry đầu và giữ nguyên cho mọi retry của cùng logical action.

Không nên dùng chỉ payload hash nếu hai giao dịch hợp lệ có payload giống hệt nhau. Cần một business operation ID hoặc event ID có uniqueness rõ ràng.

### 9.4. Idempotency không đồng nghĩa dedup theo payload

Hai sự kiện có nội dung giống nhau vẫn có thể là hai giao dịch hợp lệ khác nhau. Dedup phải dựa trên identity theo contract, không dựa đơn thuần vào equality của payload.

## 10. Inbox pattern cho consumer

Inbox pattern lưu event đã nhận/xử lý cùng với business update trong database consumer.

Mô hình:

~~~text
Broker message
      |
      v
Consumer transaction
      |
      +--> Insert inbox(event_id)
      |
      +--> Apply business state change
      |
      +--> Commit database transaction
      |
      v
Acknowledge / commit broker offset
~~~

Nếu process crash sau database commit nhưng trước broker ack, event được giao lại. Consumer thấy event_id đã có trong inbox và không áp dụng business change lần nữa; sau đó có thể ack.

### 10.1. Inbox cần unique key

event_id nên có unique constraint. Nếu không, hai consumer đồng thời có thể insert hai bản ghi và cùng áp dụng hiệu ứng.

### 10.2. Inbox record và business update phải atomic

Nếu insert inbox commit riêng rồi business update thất bại, lần retry sau sẽ thấy event đã tồn tại và bỏ qua, khiến business effect bị mất.

Nếu business update commit trước rồi inbox insert thất bại, retry có thể áp dụng business effect lần nữa.

Vì vậy, inbox insert và business state mutation phải nằm trong cùng transaction database.

### 10.3. Acknowledge broker sau khi commit DB

Nếu ack trước transaction DB, crash có thể làm mất event. Nếu ack sau DB commit, duplicate có thể xảy ra nhưng inbox sẽ bảo vệ business effect.

Đây là cách triển khai hiệu ứng effectively-once ở ranh giới database, với điều kiện transaction và unique constraint hoạt động đúng.

## 11. Outbox pattern cho producer

Một service thường cần vừa cập nhật database vừa phát event. Nếu làm hai thao tác độc lập:

~~~text
Commit database
Publish message
~~~

có thể xảy ra:

- DB commit thành công, publish thất bại: state đã đổi nhưng event không được phát.
- Publish thành công, DB rollback: event nói về thay đổi chưa xảy ra.
- Publish thành công nhưng client timeout: retry có thể phát duplicate.

Đây là dual-write problem.

### 11.1. Outbox lưu event cùng business state

Trong cùng transaction database:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = :order_id;

INSERT INTO outbox_events(
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, :order_id, 'OrderPaid', :payload, CURRENT_TIMESTAMP
);

COMMIT;
~~~

Nếu transaction commit, business state và outbox event cùng tồn tại. Nếu rollback, cả hai cùng không tồn tại.

Ứng dụng cần kiểm tra UPDATE đã chuyển đúng đơn hàng sang trạng thái mong muốn trước khi insert outbox row; nếu không có hàng nào được cập nhật hoặc version không khớp, transaction phải theo nhánh nghiệp vụ tương ứng thay vì phát một event không có thay đổi nền.

### 11.2. Relay publish outbox

Một relay hoặc CDC process đọc outbox và publish tới broker. Sau khi publish, nó đánh dấu hoặc ghi nhận vị trí đã phát.

Nếu relay publish thành công nhưng crash trước khi đánh dấu row đã gửi, event có thể được publish lại. Vì vậy, outbox giải quyết dual-write giữa DB state và event creation, nhưng bản thân relay thường vẫn có thể tạo duplicate delivery.

Consumer vẫn nên dùng event_id và inbox/idempotency.

### 11.3. Outbox cần quản lý ordering

Nếu nhiều event của cùng aggregate cần đúng thứ tự, outbox có thể lưu aggregate version hoặc sequence number. Relay cần giữ thứ tự phù hợp khi publish và broker cần route cùng key vào partition tương ứng.

Nếu nhiều relay xử lý song song, cần partition/lease hoặc cơ chế ordering để tránh event version sau được phát trước version trước.

### 11.4. Dọn outbox an toàn

Không xóa row ngay khi gửi request publish nếu chưa có acknowledgement theo contract. Cần retention, retry, dead-letter hoặc archive policy. Với CDC, vị trí log đã được capture cũng là một phần của recovery.

## 12. Exactly-once end-to-end là một bài toán nhiều ranh giới

Một luồng thực tế có thể đi qua:

~~~text
Producer application
      |
      v
Database transaction
      |
      v
Outbox relay
      |
      v
Message broker
      |
      v
Stream processor
      |
      v
Consumer database
      |
      v
External payment / email API
~~~

Mỗi mũi tên có failure mode riêng. Một transaction chỉ bảo vệ các thao tác nằm trong cùng transaction boundary.

Muốn nói end-to-end exactly-once, phải chứng minh từng boundary:

- Business state và outbox event được ghi atomic.
- Relay retry không làm mất event; duplicate có thể được nhận diện.
- Broker lưu và giao event theo durability/retention contract.
- Stream processor checkpoint state và input position nhất quán.
- Consumer DB mutation và inbox/dedup record atomic.
- External API có idempotency key hoặc protocol xử lý request chưa rõ kết quả.
- Retention của event ID đủ dài cho mọi replay được hỗ trợ.

Trong nhiều hệ thống, cách diễn đạt chính xác hơn là **at-least-once delivery kết hợp idempotent effects**, tạo hiệu ứng effectively-once ở một ranh giới nghiệp vụ được xác định.

## 13. Exactly-once và external API

Gọi API bên ngoài là nơi nhiều guarantee nội bộ không còn đủ.

Ví dụ consumer xử lý PaymentRequested:

1. Gọi payment gateway.
2. Gateway charge thẻ thành công.
3. Network timeout trước khi response về.
4. Consumer không biết charge đã thành công hay chưa.
5. Consumer retry.

Nếu gateway không hỗ trợ idempotency key hoặc tra cứu operation status, có thể charge hai lần hoặc phải xử lý trạng thái không chắc chắn.

### 13.1. Idempotency key ở API provider

Dùng một key ổn định cho logical payment:

~~~http
POST /charges
Idempotency-Key: payment-command-1024
~~~

Nếu provider cam kết cùng key trả về cùng logical result và không thực hiện charge lần hai, retry có thể an toàn trong thời hạn provider giữ key.

Cần đọc rõ:

- Key scope.
- Retention period.
- Payload mismatch behavior.
- Concurrent request behavior.
- Kết quả khi request đầu timeout.
- Cách tra cứu trạng thái.

### 13.2. Reconciliation khi kết quả không rõ

Nếu provider không cho exactly-once idempotency, cần reconciliation:

- Lưu operation ID nội bộ.
- Query provider theo reference.
- Đối chiếu trạng thái.
- Retry chỉ khi xác nhận chưa thực hiện.
- Đưa trường hợp mơ hồ vào manual review nếu cần.

Không nên biến timeout thành thất bại chắc chắn.

### 13.3. Email và notification

Email thường không có transaction chung với database. Gửi email xong rồi crash trước khi đánh dấu sent có thể gửi lại. Đánh dấu sent trước khi gửi có thể làm mất email.

Có thể dùng notification outbox và provider idempotency nếu hỗ trợ. Nếu provider không hỗ trợ, cần chấp nhận hoặc giảm thiểu duplicate và thiết kế nội dung/UX chịu được gửi lặp.

## 14. Ordering là guarantee riêng

Exactly-once không tự bảo đảm thứ tự. Một hệ thống có thể không lặp event nhưng vẫn xử lý event version 2 trước version 1.

### 14.1. Ordering trong partition

Nhiều log-based broker bảo đảm thứ tự trong một partition, không bảo đảm total order trên tất cả partition.

Nếu cần thứ tự cho từng account/order, dùng key partitioning sao cho cùng aggregate key đi vào cùng partition, đồng thời consumer xử lý theo semantics của partition đó.

Thứ tự append/đọc trong partition vẫn có thể bị phá ở tầng ứng dụng nếu consumer dispatch nhiều record bất đồng bộ rồi để chúng hoàn tất không theo thứ tự. Khi thứ tự nghiệp vụ quan trọng, cần tuần tự hóa xử lý theo partition/key hoặc dùng version check ở sink; chỉ partitioning đúng chưa đủ.

### 14.2. Parallelism và ordering

Tăng số partition hoặc xử lý song song có thể tăng throughput nhưng làm mất thứ tự toàn cục. Cần quyết định thứ tự cần bảo vệ ở phạm vi nào:

- Toàn bộ stream.
- Một partition.
- Một customer/account/order.
- Một loại event.
- Một aggregate version.

### 14.3. Retry và dead-letter có thể làm đảo thứ tự

Nếu event E1 thất bại và được đưa sang retry queue trong khi E2 tiếp tục, E2 có thể được xử lý trước E1.

Nếu thứ tự là invariant nghiệp vụ, cần giữ partition blocked, dùng sequence number/version check hoặc thiết kế state transition từ chối event đến sai thứ tự.

### 14.4. Version và stale event

Mỗi aggregate có thể mang version tăng dần:

~~~text
Order O-1:
  version 7 -> OrderPaid
  version 8 -> OrderShipped
~~~

Consumer chỉ áp dụng event nếu version phù hợp với state hiện tại. Event đến muộn có thể được phát hiện là stale hoặc gap. Cần policy cho gap: retry, buffer, fetch snapshot hoặc gửi vào reconciliation.

## 15. Replay, backfill và retention

Một lợi ích của durable event log là có thể replay để khôi phục state hoặc xây materialized view mới. Nhưng replay làm nổi bật vấn đề duplicate và side effects.

### 15.1. Replay để dựng lại state

Nếu consumer tạo một read model từ event log, có thể reset offset và chạy lại transformation để dựng view. Điều này an toàn hơn khi sink được xây lại từ đầu hoặc có namespace/version riêng.

### 15.2. Replay không nên lặp external effects

Nếu cùng pipeline vừa cập nhật read model vừa gửi email, replay có thể gửi lại toàn bộ email lịch sử.

Nên tách:

- Pure transformation và materialized state.
- External actions có side effect.
- Backfill mode hoặc replay mode với policy rõ.
- Sink idempotency/dedup.

### 15.3. Retention phải khớp recovery objective

Cần chọn retention theo:

- Thời gian outage tối đa dự kiến.
- Thời gian cần để consumer catch up.
- Replay/backfill requirements.
- Thời gian phát hiện và sửa bug.
- Compliance hoặc audit requirements.
- Dung lượng và chi phí lưu trữ.

Nếu retention ngắn hơn outage hoặc thời gian xử lý backlog, consumer có thể mất khả năng đọc phần dữ liệu đã hết hạn.

### 15.4. Compaction khác retention thông thường

Log compaction có thể giữ bản ghi mới nhất theo key thay vì toàn bộ lịch sử. Điều này hữu ích cho state snapshot theo key nhưng không thay thế event history nếu cần replay mọi chuyển đổi.

Không nên dùng compacted topic như audit log đầy đủ nếu contract không bảo đảm giữ tất cả event.

## 16. Event time, processing time và recovery

Time stream thường phân biệt:

- **Event time:** thời điểm sự kiện xảy ra theo dữ liệu nguồn.
- **Processing time:** thời điểm runtime xử lý sự kiện.
- **Ingestion time:** thời điểm hệ thống nhận sự kiện.

Sau restart hoặc replay, processing time thay đổi dù event time giữ nguyên. Nếu logic dùng processing time để tính cửa sổ hoặc deadline, kết quả replay có thể khác lần chạy đầu.

### 16.1. Watermark và late events

Watermark là ước lượng tiến độ event time mà runtime dùng để quyết định khi nào một cửa sổ có thể được xem là đủ hoàn chỉnh theo policy.

Late event có thể đến sau watermark. Runtime cần quy định:

- Bỏ qua.
- Gửi vào side output.
- Cập nhật kết quả đã phát.
- Cho phép allowed lateness.
- Trigger correction/retraction.

Exactly-once processing trong runtime không tự quyết định late event có được chấp nhận hay không. Đây là semantics của window và event-time policy.

### 16.2. Replay với event time ổn định

Dùng timestamp sự kiện và logic thuần giúp kết quả replay dễ tái lập hơn. Nhưng vẫn cần cố định:

- Timezone.
- Schema/version.
- Reference data snapshot.
- Function implementation.
- Window definition.
- Watermark/late-event policy.

Nếu lookup bảng tỷ giá hiện tại trong lúc replay, kết quả có thể khác so với thời điểm event ban đầu. Muốn tái lập cần lưu version hoặc snapshot dữ liệu tham chiếu.

## 17. Schema evolution và event identity

Event log có thể được lưu lâu và replay sau nhiều phiên bản ứng dụng. Vì vậy, schema evolution ảnh hưởng trực tiếp tới khả năng recovery.

Cần xác định:

- Event ID có ổn định và unique không.
- Event type và schema version.
- Backward/forward compatibility.
- Default cho field mới.
- Semantics của field bị bỏ hoặc đổi kiểu.
- Consumer cũ đọc event mới ra sao.
- Migration/backfill có thể thực hiện thế nào.

Không nên dùng payload hash thay cho event identity nếu hai event hợp lệ có thể có payload giống nhau.

### 17.1. Event ID và aggregate version giải quyết hai câu hỏi khác nhau

- Event ID nhận diện một logical event để deduplicate.
- Aggregate version/sequence giúp kiểm tra thứ tự và phát hiện gap/stale event.

Một event có thể có ID duy nhất nhưng vẫn đến sai thứ tự. Một sequence number có thể chỉ ra vị trí nhưng không nhất thiết là idempotency key toàn cục.

## 18. Thiết kế stream consumer an toàn

Một consumer thực tế nên có flow rõ:

~~~text
Receive record
    |
Validate schema and identity
    |
Begin sink transaction
    |
Check inbox / idempotency key
    |
Apply business state change if new
    |
Store processed marker
    |
Commit sink transaction
    |
Acknowledge / commit source position
~~~

Nếu source position và sink transaction không cùng hệ thống, duplicate sau sink commit vẫn có thể xảy ra. Inbox giúp biến duplicate thành no-op.

### 18.1. Xử lý poison message

Một message luôn gây lỗi có thể bị retry vô hạn. Cần phân loại:

- Lỗi tạm thời: retry với backoff.
- Lỗi dữ liệu vĩnh viễn: reject hoặc dead-letter.
- Lỗi dependency: retry/circuit breaker.
- Lỗi code: alert và dừng/rollback deployment khi phù hợp.
- Lỗi version/schema: route sang compatibility handling.

Dead-letter queue cần lưu event ID, source position, error class, attempt count và thông tin replay. Không được làm lộ secrets hoặc dữ liệu nhạy cảm trong diagnostics.

### 18.2. Retry cần giới hạn và có jitter

Retry quá nhanh có thể làm quá tải dependency. Dùng exponential backoff, jitter, maximum attempts hoặc retry window. Nhưng khi đưa event sang retry topic, phải xem xét ordering và duplicate.

### 18.3. Ack sau durable effect

Với consumer at-least-once, chỉ ack sau khi sink xác nhận commit. Nếu ack thất bại hoặc timeout, chấp nhận event có thể được giao lại và bảo vệ bằng idempotency.

## 19. Kiểm thử durability và delivery semantics

Không thể chứng minh guarantee chỉ bằng unit test cho hàm map/filter. Cần kiểm thử failure window ở các boundary.

### 19.1. Test crash ở các thời điểm quan trọng

Mô phỏng crash:

1. Sau khi producer gửi nhưng trước ack.
2. Sau khi broker nhận nhưng trước response về producer.
3. Sau khi consumer đọc nhưng trước sink write.
4. Sau sink write nhưng trước offset commit.
5. Sau offset commit nhưng trước khi sink xác nhận (nếu thiết kế sai thứ tự).
6. Sau DB commit nhưng trước broker ack.
7. Sau external API thành công nhưng trước khi lưu kết quả.
8. Trong lúc checkpoint đang được tạo.

Với mỗi trường hợp, xác nhận event có mất, duplicate hay được phục hồi đúng theo contract.

### 19.2. Test duplicate

Gửi cùng event_id nhiều lần và đồng thời. Xác nhận:

- Chỉ một business mutation được commit.
- Inbox có một record theo unique key.
- Các retry nhận kết quả nhất quán.
- Không phát notification trùng ngoài contract.

### 19.3. Test replay và backfill

Reset consumer position hoặc tạo consumer mới, chạy lại lịch sử. Xác nhận state cuối đúng và external side effect không lặp ngoài ý muốn.

### 19.4. Test ordering

Gửi event version 1, 2, 3 nhưng cố tình delay hoặc retry version 1. Xác nhận consumer phát hiện gap hoặc giữ thứ tự theo yêu cầu.

### 19.5. Test durability và failover

Dừng broker node, storage node hoặc consumer trong môi trường kiểm thử. Kiểm tra producer acknowledgement, replication, leader failover, committed offsets và recovery.

Không nên dùng một lần kill process đơn lẻ để khẳng định khả năng chịu mọi dạng mất điện, mất disk hoặc network partition. Threat model và test matrix phải tương ứng guarantee cần công bố.

### 19.6. Test time semantics

Replay event cũ, late event, duplicate timestamp và event đến sai thứ tự. Xác nhận watermark, allowed lateness, window state và correction output theo contract.

## 20. Ví dụ end-to-end: cập nhật số dư từ payment events

Giả sử service nhận các event:

~~~json
{
  "eventId": "evt-1001",
  "accountId": "acct-9",
  "type": "PaymentCaptured",
  "amount": "250.00",
  "currency": "VND",
  "aggregateVersion": 12
}
~~~

Consumer cần cộng amount vào ledger hoặc balance view.

### 20.1. Nếu chỉ cộng rồi ack

~~~sql
UPDATE account_balance
SET balance = balance + 250.00
WHERE account_id = 'acct-9';
~~~

Nếu database commit xong nhưng consumer crash trước ack, event được giao lại và balance tăng thêm lần nữa.

### 20.2. Dùng inbox và transaction

Ví dụ sau dùng cú pháp PostgreSQL. CTE chỉ cập nhật số dư khi insert inbox tạo được một hàng mới:

~~~sql
BEGIN;

WITH inserted AS (
    INSERT INTO inbox(event_id, received_at)
    VALUES ('evt-1001', CURRENT_TIMESTAMP)
    ON CONFLICT (event_id) DO NOTHING
    RETURNING event_id
)
UPDATE account_balance
SET balance = balance + 250.00
WHERE account_id = 'acct-9'
  AND EXISTS (SELECT 1 FROM inserted);

COMMIT;
~~~

Nếu event đã có trong inbox, CTE trả về rỗng nên UPDATE không chạy. Trong ứng dụng thực tế, cần kiểm tra số hàng được cập nhật; nếu account không tồn tại hoặc invariant khác không thỏa, rollback transaction thay vì commit marker inbox mà không có business effect. Sau khi DB commit thành công mới ack broker.

### 20.3. Xử lý version

Consumer cũng kiểm tra aggregateVersion. Nếu version 12 đến khi state đang ở version 10, có thể version 11 bị thiếu. Tùy contract, consumer có thể buffer, retry, fetch snapshot hoặc đưa event vào reconciliation.

Idempotency theo eventId ngăn áp dụng cùng event hai lần; version kiểm soát thứ tự và tính liên tục. Hai cơ chế bổ sung cho nhau.

### 20.4. Kết quả được bảo đảm ở đâu?

Thiết kế trên có thể bảo vệ business mutation trong database khỏi duplicate delivery nếu:

- Inbox có unique constraint.
- Inbox insert và balance update atomic.
- Consumer ack sau DB commit.
- Event ID ổn định qua retry.
- Dedup record còn tồn tại trong toàn bộ replay window cần hỗ trợ.

Nó chưa tự bảo đảm email hoặc API bên ngoài được gọi đúng một lần. Những action đó cần outbox/idempotency riêng.

## 21. Bảng chọn cơ chế theo yêu cầu

| Yêu cầu | Cơ chế cần xem xét | Giới hạn cần công bố |
|---|---|---|
| Không mất event sau producer ack | Durable broker log, replication và ack policy | Chỉ trong failure model/cấu hình được hỗ trợ |
| Không xử lý lại event | At-most-once commit strategy | Có thể mất effect khi crash |
| Không bỏ sót event | At-least-once retry và ack sau xử lý | Consumer phải chịu duplicate |
| State processor recovery nhất quán | Checkpoint state và source positions | Phụ thuộc storage/runtime/sink |
| Read-process-write trong broker | Broker transaction và offset coordination | Chỉ trong broker transaction boundary |
| DB effect không bị nhân đôi | Inbox/dedup cùng transaction DB | Dedup retention và event identity phải đúng |
| DB state và event publish không lệch | Transactional outbox | Relay có thể publish duplicate |
| External API retry an toàn | Idempotency key phía provider | Phụ thuộc contract/retention của provider |
| Giữ thứ tự theo entity | Partition key, sequence/version và consumer ordering | Không tạo total order toàn stream |
| Replay lịch sử | Durable retention, schema compatibility và replay mode | Side effects cần tách/deduplicate |

## 22. Quy trình thiết kế guarantee cho một stream

1. **Liệt kê dữ liệu và effects.** Xác định event, state mutation, notification và API call.
2. **Vẽ transaction boundaries.** Xác định thao tác nào cùng database transaction, broker transaction hoặc không có transaction chung.
3. **Chọn durability objective.** Nêu rõ cần chịu crash process, mất node, mất zone hay lỗi storage.
4. **Chọn delivery semantics.** At-most-once, at-least-once hoặc exactly-once trong phạm vi cụ thể.
5. **Xác định event identity.** Tạo event ID ổn định và aggregate version nếu cần ordering.
6. **Thiết kế offset/checkpoint.** Đảm bảo state và source position đại diện cùng một điểm nhất quán.
7. **Bảo vệ sink.** Dùng transaction, inbox, unique key hoặc idempotency key.
8. **Giải quyết dual write.** Dùng outbox hoặc transaction protocol được hỗ trợ.
9. **Tách external effects.** Không giả định checkpoint bảo vệ email, payment hoặc HTTP request.
10. **Định nghĩa ordering.** Theo partition, key hoặc aggregate; xử lý retry và gap.
11. **Định nghĩa replay/retention.** Giữ log, dedup record và schema đủ lâu.
12. **Phân loại lỗi và retry.** Backoff, dead-letter, poison message và manual reconciliation.
13. **Kiểm thử failure windows.** Crash, timeout, duplicate, reorder, replay và failover.
14. **Viết guarantee thành contract.** Ghi rõ phạm vi, giả định, thời gian retention và hành vi khi không thể kết luận.

## 23. Nguyên tắc ghi nhớ

Đặc tả luồng cho biết dữ liệu được lọc, biến đổi, nhóm và đưa đến đâu. Nó không tự tạo durable storage, không quyết định thời điểm commit offset, không phối hợp transaction giữa broker và database, và không làm external API idempotent.

At-most-once có thể bỏ sót effect; at-least-once có thể tạo duplicate; exactly-once chỉ có ý nghĩa trong một transaction boundary được xác định. Checkpoint giúp khôi phục state và source position nhất quán, inbox/outbox giúp xử lý các ranh giới database-broker, còn idempotency key bảo vệ logical operation khi retry.

**Hãy mô tả guarantee theo từng ranh giới: dữ liệu được lưu bền ở đâu, offset được commit khi nào, state được checkpoint cùng lúc nào và external effect được bảo vệ bằng gì.** Khi không thể tạo một transaction end-to-end, hãy thiết kế retry, deduplication, reconciliation và replay để hệ thống đạt hiệu ứng nghiệp vụ đúng theo contract.
