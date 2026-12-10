# Consumer deduplication và xử lý ít nhất một lần

## Mục tiêu

Trong hệ thống phân tán, một message có thể được giao lại dù consumer đã xử lý xong. Consumer có thể commit dữ liệu nhưng mất kết nối trước khi ACK; broker không nhận được xác nhận nên gửi lại message. Worker có thể xử lý xong side effect rồi crash trước khi lưu trạng thái hoàn tất. Consumer group có thể rebalance, lease có thể hết hạn hoặc một request xác nhận bị thất lạc. Những tình huống này khiến cùng một logical event xuất hiện nhiều lần ở phía consumer.

Cơ chế giao ít nhất một lần (at-least-once delivery) ưu tiên tránh mất message bằng cách tiếp tục giao lại cho tới khi broker nhận được xác nhận theo semantics đã cấu hình. Đổi lại, consumer phải chấp nhận khả năng nhận trùng. Deduplication giúp nhận diện lần giao lại của cùng một event; idempotent processing bảo đảm xử lý lặp không tạo thêm tác dụng nghiệp vụ. Hai cơ chế cần phối hợp với transaction, ACK/offset, lưu trạng thái bền vững và quy trình xử lý lỗi.

Bài học này thuộc chương **Nhất quán phân tán** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung giải thích at-least-once delivery, nguồn gốc duplicate, định danh event, inbox/dedup store, transaction boundary, ACK ordering, concurrency, partition ordering, retry và dead-letter. Người học sẽ biết cách thiết kế consumer có thể chịu redelivery, xác minh không tạo tác dụng phụ trùng và xây dựng kịch bản fault injection quanh các điểm crash quan trọng.

## 1. Hiểu semantics giao ít nhất một lần

At-least-once delivery có nghĩa là broker hoặc hệ thống truyền message cố gắng giao một message một hay nhiều lần cho tới khi điều kiện xác nhận hoàn tất được đáp ứng hoặc chính sách retry/retention kết thúc. Một message có thể được giao nhiều lần nếu hệ thống không thể xác định chắc chắn lần xử lý trước đã hoàn tất hay chưa.

Các semantics phổ biến:

| Semantics | Hành vi | Đánh đổi chính |
|---|---|---|
| At-most-once | Message được giao tối đa một lần; có thể mất nếu lỗi xảy ra trước khi xử lý | Tránh duplicate nhưng có nguy cơ mất công việc |
| At-least-once | Message được giao lại cho tới khi được xác nhận theo policy | Giảm nguy cơ mất message nhưng consumer phải xử lý duplicate |
| Exactly-once trong phạm vi xác định | Hệ thống phối hợp transaction hoặc dedup để tạo hiệu quả một lần trong một ranh giới cụ thể | Phụ thuộc vào phạm vi transaction, broker và hệ thống đích |

At-least-once không bảo đảm mỗi message chỉ được xử lý một lần. Nó bảo đảm semantics giao lại theo hợp đồng của broker, trong giới hạn retention, retry và lỗi được hỗ trợ. Consumer cần được thiết kế để cùng một event có thể đến nhiều lần mà trạng thái nghiệp vụ cuối vẫn đúng.

### Vì sao broker giao lại?

- Consumer xử lý xong nhưng ACK bị mất trên đường truyền.
- Consumer commit offset không thành công hoặc chưa được xác nhận.
- Process crash sau khi ghi dữ liệu nhưng trước khi ACK.
- Lease hoặc visibility timeout hết hạn trong khi worker vẫn đang chạy.
- Consumer group rebalance làm message được giao cho worker khác.
- Broker không nhận được heartbeat hoặc kết nối bị ngắt.
- Consumer chủ động retry vì dependency tạm thời lỗi.
- Người vận hành replay message từ offset hoặc dead-letter queue.

Một lần giao lại không nhất thiết có nghĩa lần xử lý trước thất bại. Consumer phải tra cứu trạng thái bền vững để phân biệt event chưa xử lý, đang xử lý, đã commit hoặc có kết quả chưa rõ.

## 2. Phân biệt message delivery, event processing và business effect

Một message có thể được giao nhiều lần; mỗi lần giao là một delivery attempt. Các lần attempt có thể cùng đại diện cho một logical event. Việc xử lý event có thể tạo một hoặc nhiều business effect.

Cần phân biệt:

- **Message:** đơn vị dữ liệu được broker lưu và giao.
- **Delivery attempt:** một lần broker chuyển message tới consumer.
- **Logical event:** sự kiện nghiệp vụ duy nhất mà message đại diện.
- **Processing attempt:** một lần consumer thực hiện logic xử lý.
- **Business effect:** thay đổi thực tế như tạo đơn, trừ tồn kho, ghi ledger hoặc gửi thông báo.
- **Acknowledgement:** xác nhận với broker rằng message đã được xử lý theo semantics đã thỏa thuận.

Ví dụ, một event OrderPlaced có thể được giao ba lần. Ba delivery attempt không có nghĩa cần tạo ba đơn hàng. Consumer phải nhận diện cả ba lần đều thuộc cùng một event và chỉ tạo business effect một lần.

### Một message có thể tạo nhiều effect

Một consumer xử lý event đơn hàng có thể:
1. Cập nhật trạng thái đơn.
2. Giữ tồn kho.
3. Ghi một ledger entry.
4. Phát event tiếp theo.
5. Gửi thông báo.

Deduplication ở đầu consumer chỉ ngăn xử lý lặp trong phạm vi mà nó kiểm soát. Nếu các effect nằm ở nhiều hệ thống không cùng transaction, cần idempotency ở từng boundary, outbox/inbox hoặc reconciliation. Không thể suy ra rằng một event được đánh dấu processed thì mọi side effect ngoài hệ thống cũng chắc chắn chỉ xảy ra một lần.

## 3. Xác định event ID ổn định

Deduplication cần một định danh đại diện cho logical event. Producer nên tạo event ID ổn định trước khi gửi và giữ nguyên ID đó khi retry cùng một event.

Một event envelope thường có:

~~~json
{
  "event_id": "evt-7d2c",
  "event_type": "OrderPlaced",
  "event_version": 3,
  "aggregate_id": "order-4821",
  "aggregate_version": 12,
  "occurred_at": "2026-12-10T03:15:22Z",
  "producer": "order-service",
  "correlation_id": "checkout-91a",
  "causation_id": "command-55f",
  "payload": {
    "order_id": "order-4821"
  }
}
~~~

Đây là cấu trúc minh họa. Tên trường và schema thực tế phụ thuộc hệ thống.

### Thuộc tính của event ID

Event ID nên:
- Duy nhất trong phạm vi namespace được xác định.
- Không thay đổi khi producer gửi lại cùng logical event.
- Được lưu trong message và mọi log cần correlation.
- Không chứa dữ liệu cá nhân hoặc secret.
- Không phụ thuộc vào thứ tự field hoặc serialization không ổn định.
- Có thể truy nguyên tới command hoặc transaction tạo event.

Nếu nhiều producer có thể tạo cùng một ID, dùng namespace producer hoặc tenant trong khóa dedup. Khóa có thể là cặp producer ID và event ID, hoặc một ID toàn cục nếu hệ thống bảo đảm tính duy nhất.

### Không dùng payload hash làm event identity một cách tùy tiện

Hai event khác nhau có thể có payload giống hệt nhau nhưng đại diện cho hai hành động hợp lệ riêng biệt. Ngược lại, cùng một event có thể được serialize khác thứ tự field hoặc có timestamp truyền tải khác nhau. Vì vậy, hash payload không tự động là định danh logical event.

Nếu dùng hash để hỗ trợ dedup, cần định nghĩa canonicalization, trường nào được bỏ qua và phạm vi nghiệp vụ. Event ID ổn định do producer phát hành thường rõ ràng hơn.

## 4. Thiết kế idempotent consumer

Một consumer idempotent có thể nhận cùng một logical event nhiều lần mà kết quả nghiệp vụ cuối không thay đổi sau lần xử lý hợp lệ đầu tiên.

Có hai lớp bảo vệ thường phối hợp:

1. **Deduplication:** phát hiện event ID đã được xử lý trong phạm vi lưu trạng thái.
2. **Idempotent business operation:** bảo đảm thao tác nghiệp vụ lặp không tạo thêm tác dụng phụ.

Deduplication thường dựa trên bảng inbox hoặc processed-event store. Business idempotency có thể dựa trên unique constraint, idempotency key, version check hoặc thao tác đặt trạng thái theo điều kiện.

### Ví dụ

Consumer nhận event InventoryReserved với event ID evt-100:
- Lần đầu: event chưa có trong inbox; consumer ghi nhận event và cập nhật reservation trong cùng transaction.
- Lần hai: event ID đã tồn tại; consumer không lặp lại reservation và có thể ACK lần giao lại.
- Nếu cùng event ID nhưng payload khác: consumer phát hiện xung đột và đưa vào xử lý lỗi thay vì im lặng bỏ qua.

Việc kiểm tra payload/version khi ID đã tồn tại giúp phát hiện producer tái sử dụng event ID sai cách. Không phải mọi duplicate đều có thể bỏ qua mà không kiểm tra nội dung.

## 5. Inbox pattern và dedup store bền vững

Inbox pattern lưu trạng thái event đã nhận hoặc đã xử lý trong cùng datastore với business effect khi có thể. Một bảng đơn giản có thể gồm:

| Field | Ý nghĩa |
|---|---|
| consumer_name | Consumer hoặc logical handler |
| producer_id | Namespace của producer |
| event_id | Định danh logical event |
| event_type | Loại event |
| payload_hash | Hash payload đã chuẩn hóa nếu cần phát hiện ID reuse |
| status | Trạng thái xử lý |
| received_at | Thời điểm nhận |
| processed_at | Thời điểm hoàn tất |
| result_ref | Tham chiếu kết quả hoặc business record |
| schema_version | Phiên bản schema event |

Một unique constraint trên consumer scope, producer ID và event ID giúp nhiều worker không thể đồng thời tạo hai bản ghi dedup cho cùng event.

### Tại sao cần lưu bền vững?

Nếu dedup state chỉ nằm trong memory:
- Restart process làm mất lịch sử.
- Scale-out tạo nhiều bản dedup cục bộ không chia sẻ.
- Redelivery sang instance khác không nhìn thấy event đã xử lý.
- Replay sau thời gian dài có thể tạo business effect lần nữa.

Dedup state cần tồn tại ít nhất trong khoảng thời gian broker có thể giao lại hoặc người vận hành có thể replay event. Với event có tác dụng tài chính hoặc dữ liệu quan trọng, retention có thể cần dài hơn nhiều so với thời gian retry thông thường.

### Dedup key cần scope theo consumer

Cùng một event có thể được nhiều consumer độc lập xử lý hợp lệ. Ví dụ OrderPlaced được gửi tới inventory consumer, billing consumer và analytics consumer. Mỗi consumer cần trạng thái dedup riêng. Nếu dùng một bảng toàn cục đánh dấu event đã xử lý, consumer thứ hai có thể bị bỏ qua nhầm.

Khóa dedup thường bao gồm consumer identity và event identity. Consumer version hoặc handler migration cần được thiết kế rõ nếu thay đổi logic xử lý và cần replay có chủ đích.

## 6. Đặt dedup marker và business effect trong cùng transaction

Đây là ranh giới quan trọng nhất của idempotent consumer. Nếu đánh dấu event đã xử lý và ghi business effect ở hai transaction độc lập, crash có thể tạo một trong hai lỗi:

- Marker được commit trước, business effect chưa commit: lần giao lại bị bỏ qua, dữ liệu nghiệp vụ bị mất.
- Business effect được commit trước, marker chưa commit: lần giao lại tạo duplicate effect.

Khi inbox và business data nằm trong cùng database, có thể thực hiện trong một transaction:

~~~text
BEGIN TRANSACTION

INSERT inbox(consumer, producer, event_id)
  -- unique constraint bảo vệ duplicate

Nếu insert mới:
    áp dụng business update
    ghi trạng thái processed/result
Nếu key đã tồn tại:
    đọc trạng thái đã lưu
    không lặp business effect

COMMIT

ACK message với broker
~~~

Nếu insert bị vi phạm unique constraint, consumer cần xác định đây là duplicate đã hoàn tất, event đang được xử lý hay xung đột dữ liệu. Không nên coi mọi unique violation là thành công mà không kiểm tra trạng thái.

### Pseudocode minh họa

~~~text
begin transaction

insert inbox_key(consumer_id, producer_id, event_id)
  on conflict do nothing

if inserted:
    apply_business_change(event)
    mark_inbox_processed(event_id)
else:
    verify_existing_event_identity(event)

commit transaction

acknowledge_message()
~~~

Pseudocode cần được điều chỉnh theo database và transaction isolation thực tế. Việc insert, business update và trạng thái processed phải cùng transaction nếu mục tiêu là atomicity trong một database.

### ACK sau commit

ACK sau khi transaction commit. Nếu process crash sau commit nhưng trước ACK, broker có thể giao lại. Consumer thấy inbox record đã commit, không lặp business effect và ACK lần giao lại.

Nếu ACK trước commit rồi process crash, broker có thể coi message hoàn tất trong khi business update chưa được lưu. Đây là đường gây mất dữ liệu và cần được kiểm thử rõ.

## 7. Xử lý duplicate đến đồng thời

Hai delivery attempt của cùng event có thể được xử lý đồng thời trên hai worker hoặc hai instance. Kiểm tra dedup ở memory rồi mới ghi database không đủ vì cả hai worker có thể cùng thấy event chưa tồn tại.

### Race condition thường gặp

~~~text
Worker A: SELECT event_id -> chưa có
Worker B: SELECT event_id -> chưa có
Worker A: ghi business effect
Worker B: ghi business effect
Worker A: INSERT dedup marker
Worker B: INSERT dedup marker
~~~

Nếu không có ràng buộc nguyên tử, cả hai có thể tạo tác dụng phụ.

### Cơ chế bảo vệ

- Unique constraint trên dedup key.
- Transaction bao quanh marker và business effect.
- Lock hoặc insert-first strategy theo semantics database.
- Conditional update với version.
- Lease có owner/token khi xử lý dài và cần trạng thái in-progress.
- Idempotency key ở downstream effect.

Không dựa vào mutex trong process khi consumer chạy nhiều instance. Lock cục bộ chỉ bảo vệ một process.

### Event đang xử lý

Nếu dedup store có trạng thái PROCESSING, cần định nghĩa:
- Lease owner hoặc processing token.
- Lease expiry.
- Heartbeat/renewal cho tác vụ dài.
- Cách takeover khi worker chết.
- Cách phân biệt worker cũ vẫn chạy với worker mới nhận lease.
- Fencing token hoặc version để worker cũ không commit sau khi mất quyền.

Nếu dùng transaction database ngắn, có thể giữ transaction tới khi effect nội bộ hoàn tất. Với tác vụ dài hoặc gọi external service, không giữ transaction mở quá lâu; dùng workflow state, lease và idempotency ở từng bước.

## 8. Quan hệ giữa commit, ACK và offset

Consumer phải phối hợp trạng thái xử lý với cơ chế xác nhận của broker. Quy tắc chung là chỉ xác nhận message sau khi kết quả cần bảo đảm đã được lưu bền vững.

### Queue dùng ACK riêng từng message

Với broker có ACK từng message:
- Commit business transaction.
- Gửi ACK.
- Nếu ACK mất, message có thể redeliver và dedup sẽ bỏ qua effect lặp.
- Nếu commit thất bại, không ACK; để broker giao lại hoặc đưa vào retry policy.

### Log/stream dùng offset

Với broker quản lý offset theo partition:
- Offset thường biểu thị vị trí consumer đã xử lý tới.
- Commit offset quá sớm có thể bỏ qua message chưa được xử lý.
- Commit offset muộn có thể làm message được xử lý lại sau restart.
- Nếu xử lý song song trong một partition, cần chỉ commit tới offset liên tục đã hoàn tất theo semantics của client; không bỏ qua một offset thấp hơn còn pending.

Chi tiết phụ thuộc broker/client. Phải đọc semantics commit và rebalance của implementation cụ thể, sau đó kiểm thử crash ở các ranh giới.

### Tránh xác nhận trước khi bền vững

ACK hoặc offset commit không phải bằng chứng rằng business effect đã commit trừ khi kiến trúc thực sự gắn hai hành động trong một transaction được hỗ trợ. Với consumer ghi database ngoài broker, thường tồn tại một cửa sổ giữa database commit và broker ACK. Inbox/dedup xử lý cửa sổ này bằng cách làm cho redelivery an toàn.

## 9. At-least-once không tự tạo exactly-once end-to-end

Nhiều hệ thống quảng bá exactly-once trong một phạm vi cụ thể, chẳng hạn transaction giữa broker và state store hoặc trong một stream processing engine. Điều đó không tự động bao phủ mọi side effect bên ngoài.

Ví dụ:
- Consumer commit database rồi gọi payment provider.
- Payment provider thực hiện giao dịch.
- Consumer crash trước khi lưu kết quả.
- Message được giao lại.
- Consumer không biết payment đã thực hiện hay chưa.

Inbox trong database không thể tự hoàn tác hoặc xác nhận một side effect đã xảy ra ở provider bên ngoài.

### Phạm vi bảo đảm cần được nêu rõ

| Phạm vi | Có thể bảo đảm bằng cách nào? | Giới hạn |
|---|---|---|
| Dedup event trong một database | Unique key và transaction | Chỉ bảo vệ effect trong transaction đó |
| Broker consume và offset | Transaction/semantics của broker | Phụ thuộc broker và cấu hình |
| Database và broker | Inbox/outbox, ACK sau commit | Có thể redeliver; cần idempotency |
| External API | Idempotency key do provider hỗ trợ | Phụ thuộc retention và semantics provider |
| Nhiều hệ thống nghiệp vụ | Saga, outbox/inbox, compensation, reconciliation | Không phải một transaction nguyên tử toàn cục |

Nên diễn đạt bảo đảm là “effectively-once trong phạm vi consumer database và dedup retention” nếu đó là điều thực sự được triển khai. Tránh tuyên bố exactly-once end-to-end khi có external side effect không nằm trong cùng transaction.

## 10. Outbox ở producer và inbox ở consumer

Outbox pattern giải quyết tình huống producer cập nhật database nhưng không phát được event, hoặc phát event nhưng transaction nghiệp vụ thất bại.

### Producer outbox

Trong cùng transaction:
1. Cập nhật business data.
2. Ghi event vào outbox.
3. Commit.

Publisher đọc outbox và gửi message. Nếu gửi thành công nhưng crash trước khi đánh dấu published, publisher có thể gửi lại. Vì vậy consumer vẫn cần dedup.

### Consumer inbox

Consumer nhận event:
1. Ghi event identity vào inbox.
2. Áp dụng business effect trong cùng transaction.
3. Commit.
4. ACK broker.

Chuỗi này giảm cửa sổ mất event và làm redelivery an toàn hơn. Outbox không loại bỏ duplicate delivery; inbox xử lý duplicate ở phía consumer.

~~~text
Producer transaction
  business update + outbox row
              |
              v
        Outbox publisher
              |
        at-least-once send
              |
              v
            Broker
              |
        at-least-once delivery
              |
              v
        Consumer inbox
  dedup marker + business effect
       in one transaction
              |
              v
            Commit
              |
              v
             ACK
~~~

Outbox publisher cần theo dõi backlog, retry, ordering và trạng thái publish. Consumer cần retention inbox phù hợp với khả năng replay của broker và chính sách vận hành.

## 11. Retention của dedup record và replay

Deduplication chỉ hiệu quả khi record vẫn còn tồn tại lúc duplicate đến. Nếu dedup record bị xóa quá sớm, replay hoặc redelivery có thể tạo business effect lần nữa.

Retention nên xét:
- Broker message retention.
- Retry horizon và visibility timeout.
- Thời gian outage tối đa có thể xảy ra.
- Dead-letter retention.
- Khả năng manual replay.
- Backup restore và disaster recovery.
- Độ trễ của publisher/outbox.
- Quy định lưu giữ dữ liệu nghiệp vụ.

### TTL và cleanup

TTL có thể giúp giới hạn kích thước inbox, nhưng không được đặt ngắn hơn thời gian event có thể được giao lại hoặc replay. Nếu người vận hành có thể replay event từ archive sau nhiều tháng, dedup state cũng cần tồn tại hoặc có một cơ chế replay riêng an toàn.

Có thể dùng:
- Lưu marker lâu dài cho event tài chính hoặc effect không thể lặp.
- Partition inbox theo thời gian và chỉ xóa sau khi replay horizon đã kết thúc.
- Snapshot/compaction của dedup key nếu semantics cho phép.
- Archive các key quan trọng.
- Replay mode có namespace riêng nếu mục tiêu là tái tạo projection thay vì lặp side effect production.

Không xóa marker chỉ vì message đã rời queue. Queue retention và dedup retention là hai chính sách khác nhau.

## 12. Ordering, partition và deduplication

Deduplication ngăn cùng event tạo effect lặp; nó không tự bảo đảm event được xử lý đúng thứ tự.

Ví dụ:
- Event version 11 được xử lý trước version 10.
- Consumer nhận version 10 sau đó và ghi đè trạng thái mới.
- Cả hai event ID đều khác nhau nên dedup không phát hiện.

### Cơ chế kiểm soát thứ tự

- Partition theo aggregate key để giữ thứ tự trong phạm vi cần thiết.
- Aggregate version hoặc sequence number.
- Conditional update chỉ nhận version mới hơn.
- State machine kiểm tra transition hợp lệ.
- Buffer hoặc retry event đến sớm/muộn nếu nghiệp vụ yêu cầu.
- Dead-letter hoặc quarantine event vi phạm thứ tự.

Không yêu cầu thứ tự toàn cục nếu nghiệp vụ chỉ cần thứ tự theo aggregate. Xác định rõ ordering key và phạm vi. Nếu consumer xử lý song song trong một partition, cần bảo đảm semantics ordering của client vẫn được duy trì.

### Dedup và version là hai kiểm tra khác nhau

- Event ID phát hiện cùng logical event được giao lại.
- Aggregate version phát hiện event cũ, trùng version hoặc sai thứ tự.
- Business invariant phát hiện trạng thái cuối không hợp lệ.

Cần cả ba lớp khi dữ liệu có thứ tự và state transition quan trọng.

## 13. Retry, poison message và dead-letter queue

Không phải mọi lỗi xử lý đều nên retry vô hạn. Lỗi tạm thời như dependency timeout có thể retry; lỗi schema, dữ liệu không hợp lệ hoặc vi phạm invariant có thể cần quarantine.

### Phân loại lỗi

| Loại lỗi | Hành vi gợi ý |
|---|---|
| Dependency transient timeout | Retry có backoff và giới hạn |
| Rate limit/throttling | Tôn trọng retry delay và giảm tốc |
| Database unavailable | Không ACK; retry theo policy |
| Schema không hỗ trợ | Quarantine hoặc dead-letter để điều tra |
| Payload invalid | Dead-letter, giữ nguyên bằng chứng |
| Invariant violation | Dừng xử lý tự động hoặc chuyển reconciliation |
| Duplicate đã verified | Không lặp business effect; ACK theo policy |
| Event ID reused với payload khác | Báo xung đột, không âm thầm bỏ qua |

### Poison message

Poison message liên tục làm consumer thất bại. Nếu retry không giới hạn, một message có thể chiếm worker, tăng queue age và chặn các message khác.

Cần:
- Retry count hoặc delivery attempt.
- Backoff và jitter.
- Giới hạn thời gian xử lý.
- Dead-letter policy.
- Lưu original event ID, payload reference và lỗi.
- Owner và quy trình replay.
- Metric cho DLQ depth và oldest age.

Khi replay một event đã sửa lỗi vận hành, giữ nguyên event identity nếu đó vẫn là cùng logical event và dedup state cho phép xử lý lại theo quy trình được kiểm soát. Nếu nội dung đã được sửa thành một event nghiệp vụ mới, cần event ID mới cùng causation/reference rõ ràng. Không tái sử dụng ID với payload khác mà không có contract.

## 14. Schema evolution và consumer version

Event có thể được phát bởi producer version mới và tiêu thụ bởi consumer version cũ hoặc ngược lại. Deduplication phải ổn định qua quá trình rollout.

Cần xác định:
- Event ID có giữ nguyên qua schema transformation không?
- Consumer identity có thay đổi khi deploy version mới không?
- Replay event cũ vào consumer mới có tạo side effect lại không?
- Dedup store có được dùng chung qua các phiên bản không?
- Schema migration có thay đổi cách tính payload hash không?
- Consumer có xử lý unknown field hoặc event version mới an toàn không?

Nếu consumer name thay đổi theo build ID, cùng event có thể được xem là mới bởi consumer version mới và xử lý lại. Nếu cần giữ một logical consumer identity qua deployment, dùng identity ổn định; nếu cố ý tạo projection mới, dùng namespace riêng và tách side effect.

Không dùng payload hash phụ thuộc serialization làm khóa dedup xuyên các phiên bản nếu serialization có thể thay đổi. Event ID và contract identity nên độc lập với định dạng trình bày của payload.

## 15. Quan sát và đo hiệu quả deduplication

Cần quan sát cả delivery attempts và logical outcomes. Một tỷ lệ duplicate cao có thể phản ánh retry/ACK behavior bình thường hoặc lỗi vận hành; cần xem cùng consumer lag và processing result.

### Metrics gợi ý

- Delivery attempts.
- Unique event IDs received.
- Dedup hits.
- Duplicate rate.
- New inbox records.
- Processing success/failure.
- In-progress age.
- ACK/offset commit latency.
- Retry count và backoff duration.
- Dead-letter count và oldest age.
- Inbox storage size và cleanup lag.
- Event-to-business-effect latency.
- Unresolved operation count.

Không dùng event ID hoặc transaction ID làm metric label nếu mỗi giá trị gần như duy nhất. Dùng log/trace để truy vấn chi tiết; metric chỉ dùng dimension có cardinality được kiểm soát như consumer, event type, partition hoặc environment.

### Log và trace

Log nên ghi:
- Event ID và producer namespace.
- Consumer identity và instance.
- Delivery attempt.
- Inbox result: inserted, duplicate, conflict, in-progress.
- Transaction outcome.
- ACK/offset result.
- Correlation/trace ID.
- Error class và retry decision.

Không ghi toàn bộ payload nhạy cảm. Giữ payload reference hoặc hash phù hợp để điều tra.

### Đánh giá goodput

Đếm unique event được xử lý hợp lệ, không đếm delivery attempt. Có thể so sánh:
- Total delivery attempts.
- Unique logical events.
- Business effects committed.
- Duplicate effects detected.
- Unresolved events.

Nếu attempt throughput tăng nhưng unique verified completions không tăng, hệ thống có thể đang tiêu tốn capacity cho duplicate hoặc retry.

## 16. Ma trận kiểm thử consumer deduplication

Mỗi test case cần xác định event ID, trạng thái trước, điểm fault, số lần delivery và business invariant sau cùng.

| Kịch bản | Cách tạo điều kiện | Kết quả mong đợi |
|---|---|---|
| Giao lần đầu | Gửi event mới | Một inbox record và một business effect |
| Redelivery sau commit | Crash trước ACK | Lần sau nhận duplicate, không lặp effect |
| ACK bị mất | Làm mất phản hồi ACK | Broker giao lại; dedup nhận diện |
| Crash trước commit | Dừng process khi transaction chưa commit | Không có marker/effect dở dang; event được retry |
| Crash giữa transaction | Kill connection hoặc process trước commit | Transaction rollback hoặc trạng thái xác định |
| Duplicate đồng thời | Hai worker nhận cùng event | Unique constraint/transaction ngăn effect kép |
| Event ID cùng payload khác | Gửi lại ID với payload đã đổi | Phát hiện conflict và quarantine |
| Dedup store unavailable | Làm datastore lỗi | Không bỏ qua kiểm tra rồi tạo effect không an toàn |
| Lease hết hạn | Giữ worker lâu hơn lease | Worker cũ không commit sau khi mất quyền |
| Rebalance | Chuyển partition trong lúc xử lý | Redelivery an toàn và offset đúng |
| Replay từ DLQ | Gửi lại event đã quarantine | Quy trình replay rõ, không duplicate side effect |
| Retention expiry | Replay sau TTL | Hành vi được xác định và bảo vệ theo policy |
| Out-of-order | Gửi version mới trước version cũ | Version/state guard ngăn ghi lùi |
| Schema upgrade | Replay event cũ vào consumer mới | Dedup identity ổn định và tương thích |
| External side effect | Crash sau khi provider thực hiện nhưng trước khi lưu kết quả | Downstream idempotency hoặc reconciliation ngăn lặp |

### Test case mẫu: commit thành công nhưng ACK thất bại

**ID:** CONS-DEDUPE-ACK-01

**Mục tiêu:** xác minh consumer xử lý an toàn khi business transaction đã commit nhưng broker không nhận được ACK.

**Tiền điều kiện:**
- Có event ID ổn định.
- Inbox và business effect dùng cùng database transaction.
- Có thể gây lỗi ở đường ACK.
- Có truy vấn kiểm tra business record và inbox.
- Có log/metric cho delivery attempt và dedup result.

**Thực hiện:**
1. Gửi một event mới.
2. Consumer insert inbox key và thực hiện business update.
3. Cho transaction commit thành công.
4. Làm mất ACK hoặc ngắt kết nối trước khi broker xác nhận.
5. Chờ broker redeliver cùng event.
6. Consumer kiểm tra inbox và nhận diện duplicate đã commit.
7. Consumer không lặp business update và ACK lần giao lại.
8. Đối soát business record, inbox record và event ID.

**Tiêu chí đạt:**
- Một logical event chỉ tạo một business effect.
- Inbox marker và business update cùng tồn tại sau commit.
- Redelivery được ghi nhận là duplicate.
- ACK lần sau hoàn tất theo broker semantics.
- Không có unresolved state hoặc dữ liệu sai invariant.
- Bằng chứng thể hiện rõ hai delivery attempt nhưng một effect hợp lệ.

## 17. Tiêu chí đạt/rớt

Consumer at-least-once có thể được xem là đạt khi:
- Cùng event ID được giao nhiều lần không tạo thêm business effect.
- Dedup marker bền vững qua restart và scale-out.
- Marker và business update có transaction boundary phù hợp.
- ACK/offset chỉ được xác nhận sau khi kết quả cần bảo đảm đã bền vững.
- Duplicate đến đồng thời được xử lý an toàn.
- Event ID tái sử dụng với payload khác được phát hiện.
- Retention đáp ứng retry và replay horizon.
- Ordering/version guard bảo vệ state transition.
- External side effect có idempotency hoặc reconciliation.
- Retry, poison message và DLQ có policy rõ.
- Metrics phân biệt delivery attempt với unique verified event.
- Không có missing, duplicate hoặc unresolved business effect ngoài tiêu chí.

Một duplicate delivery không tự động là lỗi nếu nó được nhận diện và không tạo effect lặp. Một message bị từ chối theo policy cũng không tự động là data loss nếu trạng thái từ chối và trách nhiệm xử lý được lưu rõ. Lỗi nghiêm trọng là message được ACK nhưng business effect chưa bền vững, hoặc duplicate tạo ra tác dụng phụ không được phép.

## 18. Những sai lầm thường gặp

**Cho rằng broker at-least-once sẽ không mất message nên consumer không cần dedup.** Broker chỉ bảo đảm semantics giao trong phạm vi của nó; consumer vẫn có thể tạo duplicate business effect.

**Dedup chỉ bằng cache trong memory.** Restart hoặc scale-out làm mất trạng thái. Dùng store bền vững và khóa có scope rõ.

**Đánh dấu processed trước business commit.** Crash giữa hai bước làm mất effect khi message được giao lại. Đặt marker và effect trong cùng transaction khi có thể.

**ACK trước commit.** Broker có thể loại message trong khi dữ liệu chưa được lưu. ACK sau khi kết quả cần bảo đảm đã commit.

**Commit trước ACK nhưng không idempotent.** ACK có thể mất và message được giao lại. Inbox/dedup phải xử lý cửa sổ này.

**Kiểm tra tồn tại rồi mới insert mà không có atomicity.** Hai worker đồng thời có thể cùng thấy chưa có record. Dùng unique constraint và transaction.

**Dùng event ID làm business ID trong mọi trường hợp.** Một business operation có thể phát nhiều event; một event có thể tạo nhiều effect. Phân biệt các identity.

**Xóa dedup record quá sớm.** Replay sau TTL có thể tạo side effect lần nữa. Retention phải bao phủ retry/replay horizon.

**Coi dedup bảo đảm exactly-once end-to-end.** External API hoặc nhiều datastore có thể nằm ngoài transaction. Dùng idempotency, outbox/inbox, saga và reconciliation.

**Bỏ qua ordering.** Event khác ID vẫn có thể đến sai thứ tự và ghi đè state mới. Kiểm tra aggregate version và state transition.

**Nuốt mọi duplicate mà không so payload.** Producer có thể tái sử dụng ID sai. Kiểm tra hash/version và đưa conflict vào điều tra.

**Replay DLQ mà không có quy trình.** Replay có thể tạo side effect lặp hoặc dùng schema không tương thích. Giữ identity, kiểm tra trạng thái và có owner.

## 19. Checklist triển khai và kiểm thử

### Thiết kế

- [ ] Semantics at-least-once và phạm vi bảo đảm được mô tả.
- [ ] Event ID ổn định được producer tạo trước khi publish.
- [ ] Event identity và business identity được phân biệt.
- [ ] Dedup key có consumer/producer scope rõ.
- [ ] Inbox/dedup store bền vững và có unique constraint.
- [ ] Inbox marker và business effect cùng transaction khi có thể.
- [ ] ACK/offset commit chỉ sau khi trạng thái cần bảo đảm đã bền vững.
- [ ] External side effect có idempotency hoặc reconciliation.
- [ ] Dedup retention bao phủ retry, broker retention và replay horizon.
- [ ] Ordering/version và schema evolution được xử lý.
- [ ] Retry, poison message và DLQ có policy cùng owner.

### Kiểm thử

- [ ] Redelivery sau commit nhưng trước ACK.
- [ ] Crash trước, trong và sau transaction.
- [ ] ACK bị mất hoặc offset commit thất bại.
- [ ] Duplicate đồng thời trên nhiều worker/instance.
- [ ] Broker rebalance và lease/visibility timeout.
- [ ] Dedup store lỗi hoặc không khả dụng.
- [ ] Event ID trùng với payload khác.
- [ ] Replay từ DLQ và replay sau retention window.
- [ ] Event out-of-order và version regression.
- [ ] Consumer rolling upgrade và schema evolution.
- [ ] External side effect timeout sau khi provider đã thực hiện.
- [ ] Reconciliation xác nhận không mất, trùng hoặc sai trạng thái.

### Bằng chứng

- [ ] Experiment ID, Run ID, event ID và correlation ID có thể truy nguyên.
- [ ] Delivery attempt và unique logical event được đo riêng.
- [ ] Inbox record và business record được đối chiếu.
- [ ] Số business effect khớp invariant.
- [ ] ACK/offset timeline được lưu.
- [ ] Retry, DLQ và unresolved state được báo cáo.
- [ ] Dedup hit, conflict và storage health có metric.
- [ ] Giới hạn của exactly-once scope được nêu rõ.
- [ ] Kết quả được kiểm tra sau restart và replay.

Consumer deduplication là điều kiện quan trọng để xử lý an toàn khi broker giao message ít nhất một lần. Khi event identity ổn định, inbox marker và business effect được bảo vệ bằng transaction, ACK chỉ diễn ra sau commit, đồng thời retry, replay, concurrency và external side effect được kiểm thử, hệ thống có thể chịu redelivery mà vẫn giữ một kết quả nghiệp vụ nhất quán trong phạm vi bảo đảm đã xác định.
