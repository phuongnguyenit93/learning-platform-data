# Phát lại sự kiện mà không tạo tác dụng phụ trùng

Trong hệ thống xử lý sự kiện, phát lại (replay) là thao tác đọc và xử lý lại một sự kiện đã từng được nhận hoặc xử lý. Replay hữu ích khi cần dựng lại projection, khôi phục consumer sau sự cố, chạy lại một khoảng dữ liệu, chuyển phiên bản handler hoặc phục hồi từ dead-letter queue (DLQ). Tuy nhiên, nếu handler tạo tác dụng phụ như trừ tồn kho, ghi nhận thanh toán, gửi email hoặc phát lệnh sang hệ thống khác, replay có thể thực hiện cùng một nghiệp vụ nhiều lần.

Mục tiêu reliability không phải là ngăn mọi lần giao message lặp. Broker có thể giao lại sau timeout, consumer có thể crash sau khi commit database nhưng trước khi xác nhận offset, operator có thể chạy lại một partition, và hai worker có thể xử lý đồng thời cùng event. Mục tiêu là làm cho việc xử lý lặp an toàn theo nghiệp vụ: cùng một logical event không tạo thêm side effect ngoài contract, dữ liệu có thể đối soát, và quá trình replay có thể dừng, tiếp tục hoặc rollback trong giới hạn đã định.

Bài học này trình bày cách xác định danh tính sự kiện, thiết kế idempotent handler, dùng inbox/deduplication store và transactional outbox, xử lý offset và thứ tự, kiểm soát replay, tích hợp Java, kiểm thử crash window, quan sát SLI/SLO và chứng minh phục hồi. Các ví dụ dùng thuật ngữ phổ biến; chi tiết API và semantics của broker phải được xác minh theo phiên bản đang triển khai.

## 1. Replay là gì và vì sao cần nó?

Replay là đưa lại một hoặc nhiều event đã tồn tại vào luồng xử lý để handler chạy lại. Nguồn replay có thể là:
- Broker retention hoặc log lưu trữ cho phép consumer đọc lại offset cũ.
- DLQ sau khi lỗi dữ liệu hoặc dependency đã được xử lý.
- Event store của kiến trúc event sourcing.
- Archive/object storage chứa bản sao event.
- Snapshot hoặc export được tạo cho migration, backfill và rebuild projection.
- Công cụ vận hành phát lại theo event ID, partition, thời gian hoặc business key.

Các mục tiêu hợp lệ:
- Dựng lại read model sau khi projection code được sửa.
- Khôi phục consumer group sau khi offset bị mất hoặc sai.
- Chạy lại event đã thất bại do dependency tạm thời.
- Chuyển dữ liệu sang schema hoặc projection version mới.
- Đối chiếu kết quả sau sự cố và bù những event chưa được xử lý.
- Kiểm tra khả năng phục hồi từ bản lưu trữ.

Replay cần có phạm vi và mục đích rõ ràng. Một lệnh replay không giới hạn có thể làm tăng tải broker, database và dependency, đồng thời kích hoạt lại side effect không mong muốn. Trước khi chạy, phải biết event nào sẽ được đọc, handler nào sẽ thực thi, side effect nào có thể phát sinh và cách dừng an toàn.

## 2. Phân biệt redelivery, retry và replay

Các thuật ngữ này liên quan nhưng không hoàn toàn giống nhau:

| Cơ chế | Ý nghĩa | Ví dụ |
|---|---|---|
| Redelivery | Broker giao lại message chưa được acknowledge/commit | Consumer xử lý chậm rồi mất kết nối |
| Retry | Ứng dụng thử lại một lần xử lý thất bại | Gọi dependency bị timeout |
| Replay | Chủ động đọc lại event đã có trong lịch sử | Rebuild projection từ offset đầu |
| Reprocess | Chạy handler mới trên event cũ | Backfill một trường dữ liệu |
| Compensation | Tạo hành động nghiệp vụ bù cho side effect đã xảy ra | Hoàn tiền sau giao dịch bị hủy |

Redelivery thường do delivery semantics của broker. Retry thường nằm trong handler hoặc middleware. Replay thường do consumer configuration hoặc công cụ vận hành điều khiển. Compensation không phải replay: nó tạo một nghiệp vụ mới để xử lý hậu quả của nghiệp vụ trước.

Không dùng từ replay để che giấu một lần retry thông thường. Ghi rõ loại thao tác trong log và audit record để operator biết một event đang được giao lại tự nhiên hay được phát lại có chủ đích.

## 3. Vì sao message có thể được xử lý nhiều lần?

Trong distributed system, broker và consumer thường không thể commit nguyên tử một thao tác database bên ngoài broker nếu không dùng cơ chế phối hợp phù hợp. Một cửa sổ lỗi phổ biến:

~~~text
Consumer nhận event E
        |
        v
Handler ghi DB thành công
        |
        | process crash tại đây
        v
Offset chưa commit / message chưa ACK
        |
        v
Broker giao lại event E
        |
        v
Handler chạy lần hai
~~~

Database đã ghi thay đổi ở lần đầu, nhưng broker chưa nhận được xác nhận. Broker không biết transaction database đã thành công. Vì vậy, event có thể được giao lại.

Cửa sổ ngược lại cũng nguy hiểm: nếu consumer commit offset trước khi ghi DB, process có thể crash sau commit và event bị bỏ qua vĩnh viễn. Thứ tự thao tác ảnh hưởng trade-off giữa duplicate và loss.

Thiết kế phổ biến là xử lý idempotent và chỉ commit offset sau khi kết quả bền vững đã được ghi nhận. Điều này thường hướng tới at-least-once delivery cộng với idempotent effects. Không nên tuyên bố exactly-once chỉ vì broker có tính năng transaction; phải xác định chính xác phạm vi transaction và các hệ thống nằm ngoài phạm vi đó.

## 4. Delivery semantics và giới hạn của exactly-once

Ba cách mô tả thường gặp:

- **At-most-once:** event có thể bị bỏ qua nhưng không được xử lý lại theo cơ chế giao nhận. Có thể phù hợp telemetry không quan trọng, nhưng nguy hiểm với nghiệp vụ cần bảo toàn.
- **At-least-once:** event không bị mất theo contract của broker nhưng có thể được giao nhiều lần. Handler phải chịu được duplicate.
- **Exactly-once:** một hiệu ứng được áp dụng đúng một lần trong một phạm vi được định nghĩa. Phạm vi có thể chỉ bao gồm transaction của broker hoặc một pipeline cụ thể.

Exactly-once processing không tự mở rộng qua mọi side effect. Ví dụ, broker transaction có thể phối hợp đọc offset và ghi output topic trong cùng transaction của broker, nhưng không tự làm một HTTP call tới payment provider trở thành nguyên tử với offset commit.

Cần mô tả rõ:
- Event nào được bảo đảm không mất?
- Duplicate được loại bỏ ở đâu?
- Database transaction nào bao gồm dedup record và business update?
- Output event được phát hành theo cách nào?
- External API có hỗ trợ idempotency key không?
- Điều gì xảy ra nếu process crash giữa các bước?
- Thời gian lưu dedup record bao lâu?

Nếu không trả lời được những câu hỏi này, tuyên bố exactly-once không có ý nghĩa vận hành.

## 5. Định danh một logical event

Idempotency phụ thuộc vào việc nhận diện các lần giao lại của cùng một event. Event ID nên ổn định qua retry, redelivery, archive và replay.

Một event envelope có thể chứa:

~~~json
{
  "eventId": "evt-7f2a",
  "eventType": "InventoryReserved",
  "schemaVersion": 2,
  "aggregateId": "order-1042",
  "aggregateVersion": 18,
  "occurredAt": "2026-12-10T03:15:00Z",
  "producer": "order-service",
  "correlationId": "req-91b",
  "causationId": "cmd-88c",
  "payload": {
    "orderId": "order-1042",
    "sku": "SKU-17",
    "quantity": 2
  }
}
~~~

Ý nghĩa:
- eventId: danh tính duy nhất của logical event; không tạo ID mới khi retry cùng event.
- eventType: tên loại event.
- schemaVersion: phiên bản schema để consumer giải mã.
- aggregateId: thực thể nghiệp vụ liên quan.
- aggregateVersion: thứ tự event trong aggregate nếu domain có version.
- occurredAt: thời điểm nghiệp vụ xảy ra, không nhất thiết là thời điểm broker nhận.
- producer: nguồn tạo event.
- correlationId: nhóm các thao tác thuộc một hành trình.
- causationId: command hoặc event gây ra event hiện tại.
- payload: dữ liệu nghiệp vụ.

Không dùng broker delivery tag, offset hay message handle làm event ID toàn cục. Offset thường chỉ có ý nghĩa trong một topic-partition và có thể thay đổi khi copy sang topic khác hoặc replay qua pipeline mới.

Nếu producer tạo một event mới cho mỗi lần gửi lại cùng command, dedup theo event ID sẽ không nhận ra hai event có cùng ý nghĩa. Khi cần chống lặp ở cấp command, dùng thêm command ID hoặc business idempotency key được định nghĩa rõ.

## 6. Chọn khóa idempotency phù hợp

Một khóa idempotency phải đại diện cho đơn vị nghiệp vụ mà hệ thống cam kết chỉ thực hiện một lần. Tùy domain, khóa có thể là:
- Event ID nếu cần loại duplicate delivery của cùng event.
- Command ID nếu một command có thể tạo nhiều event nhưng chỉ được áp dụng một lần.
- Payment operation ID cho một lần charge/refund.
- Order ID + operation type + version cho một chuyển trạng thái cụ thể.
- Aggregate ID + aggregate version nếu event stream có version đơn điệu.
- External idempotency key được gửi tới provider.

Không chọn khóa chỉ vì trường đó dễ truy cập. Ví dụ, dùng orderId đơn lẻ có thể làm mất các lần cập nhật hợp lệ của cùng order; dùng timestamp có thể tạo khóa khác nhau cho hai lần phát lại cùng event.

Quy tắc:
1. Khóa ổn định qua retry và replay.
2. Khóa không đụng nhau giữa tenant, producer hoặc loại nghiệp vụ khác nhau.
3. Khóa thể hiện đúng phạm vi side effect.
4. Có thể tra cứu và đối soát.
5. Không chứa secret hoặc dữ liệu cá nhân không cần thiết.
6. Được lưu bền vững trong thời gian cần chống duplicate.

Nếu một command tạo hai event hợp lệ khác nhau, event ID riêng có thể khác nhưng command ID chung giúp hệ thống phát hiện command đã hoàn tất. Hãy xác định rõ dedup ở cấp event hay command, và tránh vô tình loại bỏ event thứ hai hợp lệ.

## 7. Idempotent handler

Một handler idempotent cho kết quả nghiệp vụ tương đương khi cùng logical event được áp dụng một hoặc nhiều lần. Điều đó không có nghĩa handler không chạy lại; nó có nghĩa lần sau nhận diện event đã được xử lý và không tạo side effect trùng.

Mẫu xử lý:

~~~text
receive event
    |
    v
validate envelope and event identity
    |
    v
begin database transaction
    |
    v
insert eventId into inbox/dedup table
    |
    +---- duplicate key? ---- yes ---> return prior outcome
    |
    no
    |
    v
apply business state transition
    |
    v
record output event / outbox row
    |
    v
commit database transaction
    |
    v
acknowledge / commit broker offset
~~~

Điểm quan trọng là inbox record và business state transition phải nằm trong cùng một transaction database nếu cùng database. Nếu insert dedup record commit riêng trước business update, crash có thể làm event bị đánh dấu đã xử lý dù nghiệp vụ chưa được áp dụng. Nếu business update commit trước dedup record, redelivery có thể lặp side effect.

Với side effect ngoài database, cần một protocol bổ sung như outbox, provider idempotency key hoặc saga/compensation. Một transaction database không thể tự rollback email đã gửi hoặc HTTP request mà provider đã thực hiện.

## 8. Inbox pattern và bảng deduplication

Inbox pattern lưu danh tính event đã nhận/xử lý trong cùng database với thay đổi nghiệp vụ. Unique constraint là hàng rào cuối cùng chống hai worker cùng áp dụng event.

Ví dụ schema:

~~~sql
CREATE TABLE processed_event (
    consumer_name   VARCHAR(120) NOT NULL,
    event_id        VARCHAR(200) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    outcome_code    VARCHAR(40),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Khóa gồm consumer name và event ID vì hai consumer/projection độc lập có thể cần xử lý cùng một event một lần cho mỗi mục đích. Nếu dedup chỉ theo event ID toàn hệ thống, consumer B có thể bị ngăn xử lý event mà consumer A đã xử lý.

Một transaction xử lý:
1. Insert (consumer_name, event_id).
2. Nếu unique conflict, event đã được ghi nhận cho consumer này.
3. Nếu insert thành công, áp dụng business update.
4. Ghi output vào outbox nếu cần phát event tiếp.
5. Commit tất cả trong một transaction.

Khi duplicate key xuất hiện, không coi mọi unique violation là duplicate event. Phải kiểm tra constraint cụ thể; lỗi vi phạm constraint khác cần được báo như lỗi thật.

## 9. Transactional inbox với Java và SQL

Ví dụ service minh họa:

~~~java
@Transactional
public HandleResult handle(InventoryReserved event) {
    int inserted = inboxRepository.insertIfAbsent(
        "inventory-projection",
        event.eventId());

    if (inserted == 0) {
        return HandleResult.duplicate(event.eventId());
    }

    inventoryProjection.apply(event);
    outboxRepository.append(
        InventoryProjectionUpdated.from(event));

    return HandleResult.applied(event.eventId());
}
~~~

insertIfAbsent cần được thực hiện bằng unique constraint và câu lệnh phù hợp với database, chẳng hạn INSERT ... ON CONFLICT DO NOTHING trên PostgreSQL hoặc cơ chế tương đương. Không triển khai bằng cách SELECT rồi INSERT mà không có unique constraint: hai worker có thể cùng đọc “chưa tồn tại” và cùng ghi.

Transaction annotation chỉ có hiệu lực nếu framework thật sự mở transaction quanh cả inbox, business update và outbox; kiểm tra proxy/self-invocation, propagation, datasource và transaction manager. Không bắt exception unique violation rồi tiếp tục transaction nếu database đã đánh dấu transaction rollback-only.

## 10. Transactional outbox để không phát output trùng hoặc mất

Khi handler cập nhật database và cần publish event tiếp theo, hai thao tác độc lập tạo một cửa sổ lỗi:
- Commit DB xong nhưng publish broker thất bại: state đã đổi nhưng event tiếp theo không được phát.
- Publish broker xong nhưng DB rollback: consumer downstream nhận event cho một thay đổi chưa commit.
- Publish thành công nhưng process crash trước khi đánh dấu sent: publisher gửi lại.

Transactional outbox ghi business state và outbox row trong cùng transaction database. Một publisher riêng đọc row chưa gửi và phát ra broker. Nếu publisher gửi thành công rồi crash trước khi đánh dấu sent, nó có thể publish lại; consumer downstream vẫn cần idempotency.

~~~text
BEGIN DB TRANSACTION
  insert inbox(eventId)
  update business state
  insert outbox(outputEventId, payload)
COMMIT

Outbox publisher
  read pending row
  publish to broker
  mark row sent
~~~

Outbox giải quyết tính nhất quán giữa database commit và ý định publish. Nó không làm publish broker và cập nhật cột sent thành một transaction nguyên tử chung nếu không có distributed transaction. Vì vậy, publisher và downstream phải chịu được duplicate.

## 11. External side effects và idempotency key

Gửi email, gọi payment gateway, tạo ticket hoặc gọi API đối tác là side effect ngoài transaction database. Không thể đảm bảo exactly-once chỉ bằng inbox table trong database của mình.

Các lựa chọn:
- Provider hỗ trợ idempotency key: gửi cùng key cho mọi lần thử của cùng operation.
- Provider có API tra cứu theo external reference: trước khi retry, kiểm tra trạng thái đã hoàn tất chưa.
- Dùng outbox để lưu ý định gọi provider bền vững, worker gửi và ghi kết quả.
- Dùng saga/compensation cho workflow nhiều bước.
- Đưa side effect vào một hệ thống đích do mình kiểm soát và cung cấp endpoint idempotent.

Ví dụ payment:
- paymentOperationId là khóa idempotency.
- Event replay giữ nguyên operation ID.
- Provider nhận cùng key trong mọi retry.
- Nếu response timeout, truy vấn trạng thái theo key trước khi tạo operation mới.
- Ghi provider reference và outcome vào database.
- Chỉ phát PaymentCompleted sau khi kết quả được xác minh.

Không tạo idempotency key mới mỗi lần retry. Không giả định provider giữ key vô thời hạn; phải biết retention window và chính sách xử lý request trùng của provider.

## 12. Atomicity và các cửa sổ crash

Xem xét từng điểm crash:

| Điểm crash | Trạng thái có thể còn lại | Thiết kế bảo vệ |
|---|---|---|
| Trước khi bắt đầu transaction | Không có thay đổi | Broker redelivery |
| Sau inbox insert, trước business update | Transaction rollback nếu cùng transaction | Retry event |
| Sau business update, trước outbox insert | Cùng transaction rollback | Không để tách transaction |
| Sau commit DB, trước offset commit | DB đã áp dụng; broker giao lại | Inbox unique key |
| Sau publish outbox, trước mark sent | Output có thể được publish lại | Output event ID và consumer dedup |
| Sau external API thành công, trước ghi outcome | Provider đã thực hiện; local state chưa rõ | Provider idempotency key/lookup |
| Sau offset commit, trước DB commit | Event có thể bị mất khỏi consumer | Không commit offset sớm |

Mỗi crash test nên xác định trạng thái bền vững ở broker, database và provider. Chỉ assert handler ném exception là chưa đủ; phải đọc lại state sau restart và replay.

## 13. Commit offset và acknowledge đúng thời điểm

Với broker log như Kafka, offset thể hiện vị trí consumer group đã xử lý. Với broker queue, ACK có thể xác nhận từng message. Cách điều khiển khác nhau nhưng nguyên tắc chung là chỉ xác nhận sau khi kết quả cần bảo toàn đã được ghi bền vững.

Kafka:
- Tắt auto commit nếu handler cần kiểm soát commit sau DB transaction.
- Commit offset của record đã xử lý theo semantics của consumer API.
- Khi xử lý song song, không commit vượt qua record chưa hoàn tất trong partition.
- Nếu commit thất bại sau DB commit, redelivery là bình thường và inbox loại duplicate.
- Khi replay, dùng consumer group riêng hoặc quy trình offset được kiểm soát để tránh làm thay đổi vị trí của consumer production.

Queue có ACK:
- ACK sau khi business transaction commit.
- Nếu ACK bị mất, broker có thể redeliver.
- Visibility timeout phải đủ cho thời gian xử lý hoặc được gia hạn có kiểm soát.
- Không ACK message trước khi lưu trạng thái xử lý bền vững.

Không áp dụng cùng một đoạn code commit/ACK cho mọi broker. Kiểm tra semantics của client library, batch processing, partition assignment và rebalance.

## 14. Thứ tự sự kiện và version của aggregate

Dedup ngăn cùng event được áp dụng nhiều lần, nhưng không tự giải quyết event đến sai thứ tự. Ví dụ:
- OrderCreated version 1.
- OrderPaid version 2.
- OrderCancelled version 3.

Nếu version 3 được áp dụng trước version 2, projection có thể bỏ qua hoặc ghi sai chuyển trạng thái tùy domain. Replay từ nhiều partition hoặc nhiều worker có thể làm thứ tự toàn cục không được đảm bảo.

Cách xử lý:
- Dùng aggregate ID và aggregate version.
- Kiểm tra expected version trước khi apply.
- Buffer hoặc retry event đến sớm nếu event trước còn thiếu.
- Bỏ qua event cũ chỉ khi domain xác nhận version đã được áp dụng.
- Dùng partition key theo aggregate khi cần thứ tự trong partition.
- Tạo reconciliation job để phát hiện gap.

Không sắp xếp event chỉ theo timestamp nếu đồng hồ producer có thể lệch hoặc nhiều event có cùng thời gian. Aggregate version hoặc sequence do nguồn authoritative cấp thường đáng tin cậy hơn.

## 15. Replay một projection mà không kích hoạt side effect nghiệp vụ

Rebuild read model khác với phát lại command. Projection thường chỉ tạo dữ liệu đọc từ event history. Nếu cùng handler vừa cập nhật projection vừa gửi email/charge payment, replay projection có thể thực hiện lại side effect.

Tách rõ:
- Projection handler: cập nhật read model, search index hoặc cache.
- Domain command handler: thực hiện command mới.
- Integration handler: gửi thông báo hoặc gọi external system.
- Audit/reconciliation handler: kiểm tra dữ liệu và tạo báo cáo.

Khi rebuild:
1. Tạo projection version hoặc bảng đích mới.
2. Dùng consumer group/replay cursor riêng.
3. Tắt side effect không thuộc mục tiêu rebuild.
4. Giữ schema mapping và event version compatibility.
5. Đo backlog và tốc độ replay.
6. So sánh count/checksum/business invariants với projection hiện tại.
7. Chuyển traffic đọc sang projection mới khi đạt.
8. Giữ khả năng rollback về projection cũ trong thời gian đã định.

Không tắt kiểm soát bảo mật hoặc dedup chỉ vì đang chạy backfill. Nếu projection mới cần nhận event đang phát trực tiếp, phải có cơ chế catch-up hoặc dual-read/compare để tránh khoảng trống giữa snapshot và live stream.

## 16. Replay có phạm vi và quyền kiểm soát

Một công cụ replay cần giới hạn:
- Source topic/queue/event store.
- Consumer hoặc handler đích.
- Partition, offset range, event ID hoặc thời gian.
- Tenant và aggregate scope.
- Event type và schema version.
- Tốc độ phát lại và concurrency.
- Side effect được phép.
- Replay run ID và operator.
- Thời hạn chạy, pause, resume và abort.
- Nơi lưu audit record.

Mặc định replay nên chạy ở chế độ dry-run hoặc validation nếu công cụ hỗ trợ: đếm event, kiểm tra schema, ước tính throughput và liệt kê side effect dự kiến trước khi chạy thật.

Yêu cầu xác nhận trước khi replay có side effect không idempotent. Có thể dùng allowlist event type, denylist operation hoặc handler mode chỉ đọc. Công cụ cần hiển thị rõ target và phạm vi trước khi bắt đầu để tránh replay nhầm toàn bộ retention.

## 17. Replay theo batch, checkpoint và resume

Replay lớn cần checkpoint để tiếp tục sau lỗi mà không phải bắt đầu lại từ đầu. Checkpoint có thể là:
- Partition + offset đã xử lý bền vững.
- Event sequence trong event store.
- Cursor theo event ID có thứ tự.
- Batch ID và trạng thái từng item.

Một checkpoint phải phản ánh kết quả đã commit, không chỉ là record đã được đọc. Nếu checkpoint được lưu trước khi business transaction commit, crash có thể làm bỏ sót event. Nếu checkpoint lưu sau commit, replay có thể lặp một đoạn nhỏ khi crash giữa hai thao tác; dedup bảo vệ đoạn lặp đó.

Mỗi batch nên:
1. Có batch ID và run ID.
2. Ghi start/end cursor.
3. Có giới hạn số event và thời gian.
4. Được xử lý idempotent.
5. Ghi checkpoint sau khi batch state commit.
6. Lưu số success, duplicate, skipped, failed và unknown.
7. Cho phép pause/resume từ checkpoint đã xác minh.

Tránh một checkpoint toàn cục cho nhiều partition xử lý song song nếu nó có thể vượt qua partition chậm. Dùng checkpoint riêng theo partition hoặc một mô hình watermark an toàn.

## 18. Backpressure và giới hạn tốc độ replay

Replay có thể tạo tải lớn hơn traffic bình thường vì event cũ được đọc nhanh trong khi dependency hiện tại vẫn phục vụ live traffic.

Điều khiển:
- Maximum events per second.
- Maximum concurrent handlers.
- Batch size.
- Database connection pool budget.
- Broker fetch/publish rate.
- External API quota.
- Queue lag và oldest event age.
- CPU, memory, disk IO và network.
- Error rate và retry budget.

Tăng tốc từ từ:
1. Đo baseline khi chỉ có live traffic.
2. Bắt đầu replay ở tốc độ thấp.
3. Theo dõi p95/p99, saturation và backlog.
4. Tăng theo từng bước có giới hạn.
5. Tự động pause khi vượt guardrail.
6. Resume sau khi SLI trở về vùng an toàn.

Không dùng retry đồng bộ dồn dập khi dependency đang quá tải. Backoff có jitter và retry budget giúp tránh retry storm. Replay phải nhường capacity cho traffic live nếu live traffic có ưu tiên cao hơn.

## 19. DLQ và phát lại message lỗi

DLQ chứa message đã vượt retry policy hoặc không thể xử lý theo luồng chính. Trước khi replay DLQ:
- Phân loại lỗi poison message, schema incompatibility, dependency outage hay bug handler.
- Xác định nguyên nhân đã được khắc phục chưa.
- Kiểm tra payload và event identity.
- Giữ nguyên event ID và business idempotency key.
- Xác định message có side effect một phần trước khi bị đưa vào DLQ không.
- Kiểm tra thứ tự phụ thuộc và event đứng trước/sau.
- Chọn batch nhỏ và theo dõi kết quả.

Không tự động replay toàn bộ DLQ theo lịch nếu lỗi nguyên nhân vẫn tồn tại. Message độc hại hoặc schema sai có thể tạo vòng lặp lỗi. Nếu cần chỉnh payload, phải tạo audit trail thể hiện bản gốc, bản sửa, lý do, operator và event identity. Không âm thầm sửa event lịch sử.

## 20. Event sourcing và projection rebuild

Trong event sourcing, event log là nguồn dữ liệu lịch sử; aggregate state được dựng bằng cách fold event theo thứ tự. Replay là thao tác cốt lõi, nhưng vẫn cần giữ invariant.

Ví dụ aggregate Order:
- OrderCreated mở aggregate.
- ItemAdded cập nhật danh sách hàng.
- PaymentAuthorized ghi trạng thái thanh toán.
- OrderShipped chuyển sang trạng thái giao hàng.

Khi replay:
- Áp dụng event theo sequence/version.
- Dùng handler deterministic nếu có thể.
- Không gọi external API trong projection rebuild.
- Tách side effect từ domain event sang integration process có idempotency.
- Giữ event schema compatibility hoặc có upcaster rõ ràng.
- So sánh aggregate state cuối với snapshot/checksum đã biết.

Một projection có thể được rebuild nhiều lần từ cùng event log. Output phải tương đương theo business invariants, dù internal timestamps hoặc metadata rebuild khác nhau.

## 21. Schema evolution và event cũ

Replay có thể đọc event được tạo bởi phiên bản producer từ nhiều tháng trước. Schema mới có thể đổi field, enum, default hoặc semantics.

Quy tắc:
- Có schema version rõ.
- Giữ backward/forward compatibility theo contract.
- Dùng upcaster hoặc adapter khi cần.
- Không diễn giải lại field cũ theo nghĩa mới mà không migration.
- Kiểm tra event thiếu field optional và giá trị enum không còn được biết.
- Lưu original payload để audit khi transform.
- Kiểm tra serializer/deserializer đúng schema registry subject và compatibility mode.

Nếu event không thể giải mã, không bỏ qua im lặng. Ghi event ID, schema version, source cursor và reason; chuyển sang quarantine/DLQ theo policy để operator có thể xử lý.

## 22. Java: mô hình event và kết quả handler

Ví dụ record Java:

~~~java
public record DomainEvent(
    String eventId,
    String eventType,
    int schemaVersion,
    String aggregateId,
    long aggregateVersion,
    String correlationId,
    String causationId,
    Instant occurredAt,
    JsonNode payload
) {}
~~~

Handler có thể trả kết quả phân biệt:

~~~java
public enum HandleStatus {
    APPLIED,
    DUPLICATE,
    SKIPPED_BY_POLICY,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE
}

public record HandleResult(
    HandleStatus status,
    String eventId,
    String reason
) {}
~~~

Không dùng một boolean success để gộp applied, duplicate và skipped. Các trạng thái khác nhau có ý nghĩa vận hành khác nhau; ví dụ duplicate là xử lý an toàn nếu dedup đã xác minh, còn skipped có thể cần audit hoặc approval.

## 23. Java: transaction inbox và business update

Ví dụ service:

~~~java
@Service
public class InventoryEventHandler {
    private final InboxRepository inbox;
    private final InventoryRepository inventory;
    private final OutboxRepository outbox;

    public InventoryEventHandler(
            InboxRepository inbox,
            InventoryRepository inventory,
            OutboxRepository outbox) {
        this.inbox = inbox;
        this.inventory = inventory;
        this.outbox = outbox;
    }

    @Transactional
    public HandleResult handle(DomainEvent event) {
        boolean firstDelivery = inbox.insertIfAbsent(
            "inventory-handler", event.eventId());

        if (!firstDelivery) {
            return new HandleResult(
                HandleStatus.DUPLICATE,
                event.eventId(),
                "event already committed");
        }

        inventory.applyReservation(event);
        outbox.append(
            InventoryUpdated.from(event));

        return new HandleResult(
            HandleStatus.APPLIED,
            event.eventId(),
            "committed");
    }
}
~~~

Đây là mã minh họa; insertIfAbsent phải dựa trên unique constraint trong database. Inbox, inventory update và outbox append phải dùng cùng transaction manager/database transaction. Nếu một repository dùng datasource khác, annotation đơn lẻ không tạo atomicity xuyên các datasource.

Nếu insertIfAbsent ném lỗi database, không ACK message. Nếu duplicate được xác nhận bằng unique key, có thể ACK sau khi transaction xác nhận record đã commit trước đó. Nếu database unavailable, không giả định event là duplicate.

## 24. Java: commit offset sau transaction

Với Kafka consumer, cấu hình auto commit cần phù hợp với cách handler kiểm soát offset. Pseudocode:

~~~java
consumer.subscribe(List.of("inventory-events"));

while (running) {
    ConsumerRecords<String, DomainEvent> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, DomainEvent> record : records) {
        HandleResult result = handler.handle(record.value());

        if (result.status() == HandleStatus.RETRYABLE_FAILURE) {
            // Không commit vượt qua record chưa xử lý.
            pausePartition(record.partition());
            scheduleRetry(record);
            break;
        }

        if (result.status() == HandleStatus.PERMANENT_FAILURE) {
            publishToDlq(record, result.reason());
            // Chỉ commit sau khi DLQ publish được xác nhận bền vững.
        }
    }

    commitOnlyContiguousCompletedOffsets();
}
~~~

pausePartition, scheduleRetry, publishToDlq và commitOnlyContiguousCompletedOffsets là pseudocode minh họa, không phải API Kafka có sẵn. Với xử lý song song, phải theo dõi completion theo partition và chỉ commit offset liên tục đã hoàn tất; không commit offset cao hơn một record đang xử lý dở.

Đối với Kafka, transaction producer có thể atomically ghi output records và consumer offsets trong phạm vi Kafka transaction. Nó không tự bao gồm database hoặc HTTP provider. Nếu dùng broker transaction, kiểm tra isolation level, fencing, transaction timeout, rebalance và error handling theo client version.

## 25. Xử lý duplicate đồng thời

Hai consumer instance có thể cùng nhận cùng logical event do rebalance, visibility timeout hoặc replay trùng phạm vi. Cơ chế dedup cần chịu được race:
- Unique constraint là điểm phân xử cuối.
- Transaction phải bao gồm dedup và business state.
- Worker thua race đọc kết quả đã commit hoặc xác nhận duplicate.
- Lock timeout/deadlock cần được phân loại retryable.
- Không dùng in-memory set làm nguồn chân lý vì restart hoặc scale-out sẽ mất trạng thái.
- Nếu dùng distributed lock, vẫn cần idempotency ở database/provider vì lock có thể hết lease trong khi worker cũ còn chạy.

Kiểm thử concurrency bằng barrier để hai worker cùng bắt đầu xử lý một event. Xác minh chỉ một transaction áp dụng business mutation và kết quả cuối đúng. Đừng chỉ assert một handler trả DUPLICATE; đọc database và outbox để xác minh side effect không trùng.

## 26. Retention của dedup record

Nếu xóa dedup record quá sớm, một replay cũ có thể được xem là event mới. Thời gian giữ phải tương thích với:
- Broker retention.
- Thời gian event có thể nằm trong DLQ.
- Archive/replay window.
- Khoảng thời gian backup có thể được restore.
- Thời gian operator được phép chạy backfill.
- Quy định audit và domain.

Nếu replay có thể chạy từ event store nhiều năm, retention vài ngày trong inbox không đủ. Một số hệ thống giữ dedup lâu dài; một số dùng aggregate version hoặc idempotency ledger có retention theo domain. Có thể tách compact tombstone khỏi payload đầy đủ để giảm dung lượng.

Đặt policy cleanup:
- Xác định earliest replayable timestamp.
- Xác định event nào còn có thể được giao lại.
- Không xóa record cho operation đang unresolved.
- Xóa theo batch có giới hạn và quan sát lock/IO.
- Lưu metric số record bị cleanup và retention watermark.
- Kiểm thử replay một event cũ hơn retention để xác định behavior.

## 27. Compensation khi side effect đã xảy ra

Có trường hợp không thể undo bằng cách chạy lại hoặc rollback database. Ví dụ email đã gửi, hàng đã giao, tiền đã charge hoặc thông báo đã gửi cho người dùng.

Compensation là một nghiệp vụ mới:
- Payment đã charge hai lần: tạo refund theo payment operation cần hoàn.
- Reservation trùng: hủy reservation thừa.
- Email gửi lặp: không thể thu hồi; có thể gửi thông báo sửa sai theo policy.
- Event downstream đã phát sai: phát correction/compensation event có reference tới event gốc.

Mỗi compensation cần:
- Reference tới event/operation gốc.
- Idempotency key riêng nhưng ổn định cho compensation.
- Quy tắc điều kiện để không bù hai lần.
- Audit trail và trạng thái pending/completed/failed.
- Reconciliation với hệ thống authoritative.

Không tự động compensation chỉ vì consumer nhận duplicate; trước hết xác định side effect thực tế. Một event duplicate được dedup thành công không cần bù.

## 28. Kiểm thử crash window và redelivery

Bộ test reliability cần tạo crash ở các ranh giới quan trọng:
1. Trước inbox insert.
2. Sau inbox insert nhưng trước business update.
3. Sau business update nhưng trước commit.
4. Sau DB commit nhưng trước offset commit/ACK.
5. Sau publish outbox nhưng trước mark sent.
6. Sau external provider thành công nhưng trước ghi outcome.
7. Trong khi replay batch đang chạy.
8. Sau checkpoint nhưng trước khi worker phát hành trạng thái hoàn tất.

Với mỗi điểm:
- Dừng process hoặc inject exception tại fault point xác định.
- Restart consumer.
- Cho broker redeliver hoặc resume replay.
- Đọc inbox, business state, outbox và provider state.
- Xác nhận duplicate được nhận diện.
- Xác nhận không mất event hoặc tạo side effect trùng.
- Kiểm tra offset/checkpoint không vượt qua event chưa commit.

Một test chỉ kiểm tra retry count không đủ. Cần kiểm tra trạng thái cuối và lịch sử side effect.

## 29. Kịch bản replay DLQ an toàn

Ví dụ một batch 100 event lỗi do dependency timeout đã được khắc phục:

1. Đọc DLQ metadata và phân loại lỗi.
2. Chọn một event đại diện để dry-run.
3. Xác minh event ID, schema, tenant và idempotency key.
4. Tra cứu inbox và business state để xác định side effect đã xảy ra một phần chưa.
5. Replay một event với run ID mới nhưng giữ nguyên event ID.
6. Xác minh handler trả APPLIED hoặc DUPLICATE phù hợp.
7. Đối soát business state và outbox.
8. Tăng batch size từ từ, đặt rate limit.
9. Pause nếu dependency latency/error vượt guardrail.
10. Hoàn tất batch, lưu checkpoint và audit summary.

Không đổi event ID chỉ để vượt qua dedup. Nếu cần sửa event, tạo một correction event mới có liên kết tới event gốc và ghi audit về lý do sửa.

## 30. Kịch bản rebuild projection

Giả sử projection OrderSummary cần dựng lại sau khi sửa logic tính trạng thái:
- Tạo bảng projection version mới.
- Tạo consumer group riêng đọc từ offset hoặc event sequence được xác định.
- Handler chỉ cập nhật projection và không gửi email/payment.
- Giữ event ID, aggregate ID và version để phát hiện duplicate/out-of-order.
- Replay theo batch với checkpoint riêng từng partition.
- Đo throughput và lag.
- So sánh số aggregate, checksum và invariant với nguồn authoritative.
- Bắt kịp live events sau mốc snapshot.
- Chuyển read traffic khi validation đạt.
- Giữ projection cũ cho rollback trong thời hạn đã định.

Nếu projection mới nhận event live song song với replay, cần thiết kế cutover tránh ghi đè trạng thái mới bằng event cũ. Có thể replay tới watermark rồi bắt đầu consume live từ offset sau watermark, hoặc dùng version guard để từ chối event cũ. Ghi rõ cơ chế được chọn và test race ở ranh giới cutover.

## 31. Đo SLI/SLO cho replay và duplicate protection

Các SLI hữu ích:
- Số logical event nhận và số event được apply.
- Số duplicate detected theo consumer và event type.
- Duplicate side effect được xác nhận.
- Event loss hoặc gap theo sequence/version.
- Handler success/failure và retry rate.
- DLQ inflow/outflow và oldest message age.
- Replay throughput và remaining backlog.
- Checkpoint age và checkpoint lag.
- Outbox pending count/oldest age.
- External provider idempotency conflict.
- Database lock/deadlock và transaction latency.
- Business reconciliation mismatch.
- Thời gian phục hồi sau replay hoặc consumer restart.

Duplicate detection cao không tự có nghĩa lỗi; redelivery có thể bình thường. Điều cần giữ bằng không hoặc trong ngưỡng đã định là duplicate side effect ngoài contract. Định nghĩa SLO theo business invariant, không chỉ theo số lần message giao.

Ví dụ hệ số giao lại:

[
D = rac{	ext{Số delivery của event}}{	ext{Số logical event duy nhất}}
]

Hệ số này giúp đo overhead của redelivery/replay, nhưng không thay thế chỉ số side effect. Đếm trên cùng phạm vi consumer, event type và cửa sổ thời gian.

## 32. RTO/RPO và bằng chứng phục hồi

RTO cho replay workflow là thời gian từ khi consumer/projection bị gián đoạn đến khi xử lý lại đạt trạng thái phục vụ được theo tiêu chí đã thống nhất. RPO phụ thuộc nguồn event và business state:
- Event nào đã được lưu bền vững?
- Event nào chưa được apply?
- Có event nào bị mất khỏi nguồn replay không?
- Có side effect đã xảy ra nhưng chưa ghi outcome không?
- Có duplicate hoặc transaction UNKNOWN cần reconciliation không?

Bằng chứng:
- Source range, partition/offset hoặc event sequence.
- Replay run ID, batch ID và checkpoint.
- Event count trước/sau, duplicate count và failure count.
- Inbox/outbox state.
- Business state và aggregate version.
- External provider reference và reconciliation result.
- Consumer lag và projection freshness.
- Timestamp bắt đầu, phục hồi và hoàn tất.

Không coi backlog bằng 0 là đủ. Consumer có thể đã đọc hết event nhưng projection sai hoặc external side effect bị lặp. Cần kiểm tra business invariants và trạng thái đích.

## 33. Bảo vệ dữ liệu và audit replay

Replay có thể xử lý lại dữ liệu cá nhân, dữ liệu thanh toán hoặc thông tin đã bị xóa theo chính sách. Cần xác định:
- Event payload nào được phép lưu trong archive.
- Retention và legal hold.
- Quyền ai được replay tenant hoặc event type nào.
- Có cần masking/tokenization trước replay không.
- Audit log ghi ai, lúc nào, lý do, phạm vi và kết quả.
- Secret/credential có thể đã hết hạn hoặc bị thu hồi.
- Replay có làm sống lại dữ liệu đã bị xóa theo yêu cầu privacy không.

Không ghi toàn bộ payload nhạy cảm vào log replay. Dùng event ID, checksum, schema version và metadata tối thiểu. Nếu domain yêu cầu tombstone hoặc delete event, projection rebuild phải áp dụng các event đó đúng thứ tự và không phục hồi dữ liệu đã bị xóa trái policy.

## 34. Quy trình vận hành một replay

Trước khi chạy:
1. Nêu mục tiêu và owner.
2. Xác định source, target handler, event range và tenant scope.
3. Kiểm tra schema compatibility và handler version.
4. Kiểm tra inbox/dedup retention.
5. Xác định side effect được phép và idempotency mechanism.
6. Kiểm tra dependency capacity và live traffic.
7. Đặt rate limit, concurrency, pause/abort guardrail.
8. Lưu baseline metrics và audit metadata.

Trong khi chạy:
1. Bắt đầu với batch nhỏ.
2. Xác minh event ID và kết quả APPLIED/DUPLICATE.
3. Theo dõi lag, p95/p99, database pool, outbox và DLQ.
4. Kiểm tra business invariants theo sample.
5. Tăng tốc theo từng bước có kiểm soát.
6. Pause khi vượt guardrail.
7. Checkpoint sau khi kết quả đã commit.
8. Ghi lại mọi thay đổi phạm vi và thao tác operator.

Sau khi chạy:
1. Xác nhận source range đã hoàn tất.
2. Đối soát event count và aggregate version.
3. Kiểm tra duplicate side effect, missing event và unknown outcome.
4. Kiểm tra outbox đã drain hoặc còn pending có lý do.
5. Xác minh projection freshness và business journey.
6. Dừng replay worker, release resource và lưu audit report.
7. Giữ checkpoint và artifact đủ để điều tra hoặc resume.

## 35. PASS, FAIL, INCONCLUSIVE và ABORTED

**PASS** khi:
- Mọi event trong phạm vi có kết quả đã xác định.
- Redelivery/replay không tạo duplicate side effect ngoài contract.
- Inbox/dedup và business update được commit nguyên tử trong database scope.
- Offset/checkpoint chỉ tiến sau kết quả bền vững.
- Output event được bảo vệ bằng outbox và downstream idempotency.
- Thứ tự/version và schema được xử lý đúng.
- Replay đạt throughput và recovery objective.
- Reconciliation không phát hiện event mất hoặc side effect trùng.
- Audit và cleanup đầy đủ.

**FAIL** khi:
- Một event tạo side effect trùng.
- Event bị bỏ qua do checkpoint/offset tiến quá sớm.
- Dedup key không ổn định hoặc retention ngắn hơn replay window.
- Handler áp dụng event sai thứ tự làm sai aggregate state.
- Replay kích hoạt lại payment/email/operation không được phép.
- Retry/replay làm quá tải dependency hoặc vi phạm SLO.
- Không thể đối soát transaction đã xảy ra.

**INCONCLUSIVE** khi:
- Không xác định được event ID hoặc logical operation key.
- Không có bằng chứng state trước/sau.
- Provider ngoài không cung cấp idempotency hoặc lookup đủ để xác định outcome.
- Source replay thiếu event hoặc schema không giải mã được.
- Telemetry không phân biệt duplicate delivery với duplicate side effect.

**ABORTED** khi operator hoặc safety guard dừng replay, target scope sai hoặc tải vượt giới hạn. Ghi checkpoint cuối, event range đã commit và side effect còn UNKNOWN.

## 36. Checklist trước khi merge

- [ ] Event ID ổn định qua retry, redelivery và replay.
- [ ] Business idempotency key đúng phạm vi operation.
- [ ] Inbox/dedup có unique constraint.
- [ ] Inbox, business update và outbox dùng cùng transaction khi cùng database.
- [ ] Offset/ACK chỉ commit sau khi kết quả bền vững.
- [ ] Parallel processing không commit vượt record chưa hoàn tất.
- [ ] External provider dùng idempotency key hoặc reconciliation.
- [ ] Replay projection không gọi lại side effect nghiệp vụ.
- [ ] Aggregate version/order được kiểm tra.
- [ ] Schema cũ có compatibility/upcaster hoặc quarantine rõ ràng.
- [ ] Dedup retention bao phủ replay window.
- [ ] Replay có scope, rate limit, checkpoint, pause và abort.
- [ ] DLQ replay giữ event identity và có audit.
- [ ] Crash-window tests đọc lại database, broker và provider state.
- [ ] Concurrent duplicate test chứng minh chỉ một business mutation.
- [ ] SLI đo duplicate side effect, backlog, lag và reconciliation.
- [ ] RTO/RPO có evidence từ source range, checkpoint và business state.
- [ ] Không log payload/secret nhạy cảm không cần thiết.

Phát lại sự kiện là năng lực phục hồi quan trọng của hệ thống event-driven, nhưng chỉ an toàn khi danh tính event ổn định, handler idempotent và side effect được bảo vệ trong đúng transaction boundary. Inbox/unique constraint bảo vệ thay đổi database; outbox bảo vệ ý định phát event; idempotency key và reconciliation bảo vệ hệ thống bên ngoài; checkpoint, offset và rate limit làm replay có thể kiểm soát. Khi test cố ý tạo redelivery, crash ở từng cửa sổ, chạy duplicate đồng thời và đối soát trạng thái cuối, nhóm có thể chứng minh rằng replay khôi phục được dữ liệu mà không nhân đôi tác dụng nghiệp vụ.