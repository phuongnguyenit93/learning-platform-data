# Message trùng, đến muộn hoặc sai thứ tự

Hệ thống xử lý sự kiện thường nhận message qua mạng và broker theo mô hình có retry, redelivery, partition và consumer chạy song song. Vì vậy, message có thể được giao nhiều lần, đến sau message được tạo muộn hơn, hoặc được xử lý theo thứ tự khác với thứ tự nghiệp vụ. Đây là những tình huống bình thường trong hệ thống phân tán, nhất là khi consumer restart, network timeout, rebalance, retry hoặc replay dữ liệu.

Một consumer chỉ xử lý đúng khi bảo vệ được invariant nghiệp vụ trước các tình huống đó. Nếu message trùng làm cộng tiền hai lần, event cũ ghi đè trạng thái mới, hoặc message đến muộn làm workflow quay ngược trạng thái, hệ thống có thể vẫn báo xử lý thành công nhưng dữ liệu đã sai. Kiểm thử độ tin cậy cần tạo có chủ đích các tình huống duplicate, late và out-of-order, sau đó đối soát side effect, trạng thái cuối, backlog và khả năng phục hồi.

Bài học này trình bày cách phân biệt ba loại bất thường, thiết kế idempotent consumer, deduplication, sequence/version check, event-time và watermark, reorder buffer, retry/DLQ/replay, cùng các kịch bản kiểm thử có thể tái lập. Nội dung tập trung vào message processing reliability, tính nhất quán dữ liệu, quan sát SLI và bằng chứng cho thấy việc giao message nhiều lần hoặc sai thứ tự không phá vỡ quy tắc nghiệp vụ.

## 1. Phân biệt message trùng, đến muộn và sai thứ tự

Ba tình huống có liên quan nhưng không đồng nghĩa:

| Tình huống | Định nghĩa | Ví dụ |
|---|---|---|
| Message trùng (duplicate) | Cùng một sự kiện logic được giao hoặc xử lý nhiều lần | Consumer đã commit nhưng mất ACK nên broker redeliver |
| Message đến muộn (late) | Message đến sau thời điểm hoặc watermark mà hệ thống thường kỳ vọng | Event phát sinh lúc 10:00 nhưng consumer nhận lúc 10:05 |
| Message sai thứ tự (out-of-order) | Các event cùng một luồng nghiệp vụ được xử lý khác thứ tự logic | OrderShipped được xử lý trước OrderPaid |

Một message có thể vừa đến muộn vừa sai thứ tự. Một lần redelivery có thể tạo duplicate nhưng không nhất thiết làm thay đổi thứ tự. Cần phân loại chính xác để chọn cách bảo vệ phù hợp.

### 1.1. Duplicate không phải lúc nào cũng có payload giống hệt

Broker có thể giao lại cùng event ID và payload. Tuy nhiên, lỗi producer hoặc retry ở tầng ứng dụng cũng có thể tạo hai event ID khác nhau cho cùng một thao tác nghiệp vụ. Dedup chỉ theo event ID không phát hiện được trường hợp thứ hai. Cần phân biệt:

- Transport duplicate: cùng message/event ID được giao lại.
- Producer duplicate: cùng operation logic được publish nhiều lần.
- Semantic duplicate: hai event khác ID nhưng biểu diễn cùng một hành động nghiệp vụ.

### 1.2. Late không luôn là invalid

Một event đến sau deadline có thể vẫn hợp lệ và cần được xử lý để cập nhật báo cáo, trạng thái hoặc sổ cái. Chính sách phải xác định event nào được chấp nhận, event nào cần điều chỉnh lại kết quả, và event nào quá cũ hoặc không còn hợp lệ.

### 1.3. Out-of-order phụ thuộc phạm vi thứ tự

Thứ tự có thể được yêu cầu theo toàn hệ thống, theo aggregate, theo account, theo partition hoặc chỉ theo một loại operation. Không nên áp đặt thứ tự toàn cục nếu nghiệp vụ chỉ cần thứ tự trong một aggregate; nhưng cũng không được giả định broker giữ thứ tự giữa nhiều partition hoặc nhiều consumer.

## 2. Vì sao message có thể bị giao trùng?

Một số nguyên nhân thường gặp:

- Consumer xử lý xong nhưng ACK/offset commit bị timeout.
- Consumer restart sau side effect nhưng trước khi xác nhận message.
- Broker redeliver message chưa được xác nhận.
- Producer retry publish sau khi response publish bị mất.
- Outbox dispatcher gửi lại event sau crash.
- Network partition làm trạng thái publish/ack không xác định.
- Retry queue đưa message trở lại luồng chính.
- Operator replay một khoảng dữ liệu để khôi phục.
- Consumer group rebalance khi message đang in-flight.

Trong nhiều hệ thống, delivery guarantee là at-least-once: message có thể được giao lại để tránh mất dữ liệu. Consumer phải giả định duplicate có thể xảy ra, kể cả khi xác suất thấp trong vận hành bình thường.

### 2.1. Side effect và ACK là hai bước khác nhau

Nếu consumer cập nhật database rồi mới ACK, process có thể dừng giữa hai bước. Database đã commit nhưng broker chưa nhận ACK, nên message được giao lại. Nếu consumer cập nhật database lần nữa mà không có idempotency, side effect bị nhân đôi.

Nếu ACK trước khi commit database, process có thể dừng sau ACK nhưng trước commit; message đã bị broker xem là hoàn tất trong khi side effect bị mất. Thứ tự commit và ACK phải được thiết kế cùng transaction, outbox/inbox hoặc reconciliation.

### 2.2. Producer retry cũng có thể tạo duplicate

Producer gửi event nhưng timeout trước khi nhận confirmation. Producer không biết broker đã nhận hay chưa và gửi lại. Nếu lần gửi đầu đã được lưu, consumer có thể nhận hai bản. Dùng event ID ổn định qua các lần retry và transactional outbox khi phù hợp giúp nhận diện cùng một sự kiện logic.

## 3. Bảo vệ bằng idempotent consumer

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả nghiệp vụ cuối không thay đổi sau lần đầu. Với consumer, cùng một message logic được xử lý lại không được tạo thêm side effect ngoài hợp đồng.

Các mẫu phổ biến:

- Lưu event ID đã xử lý trong cùng transaction với business update.
- Dùng operation ID/idempotency key ổn định.
- Dùng unique constraint để chặn xử lý trùng.
- Dùng conditional update theo version.
- Thiết kế handler theo phép gán trạng thái thay vì cộng/trừ không kiểm soát.
- Lưu kết quả xử lý để lần redelivery trả lại trạng thái đã có.

Ví dụ, thao tác SetOrderStatus(Shipped) có thể idempotent nếu kiểm tra transition hợp lệ và không gửi notification lặp. Thao tác IncreaseBalance(100) không idempotent nếu mỗi lần chạy đều cộng thêm 100.

### 3.1. Idempotency key phải ổn định

Key cần được tạo ở nơi xác định operation logic và giữ nguyên qua producer retry, broker redelivery và consumer retry. Không tạo key mới cho mỗi attempt vì khi đó mỗi lần thử được xem như operation khác.

### 3.2. Phạm vi và thời hạn lưu dedup

Dedup record cần tồn tại ít nhất trong cửa sổ broker retention, retry, replay và khả năng gửi lại theo nghiệp vụ. Nếu record hết TTL trước khi message cũ được replay, duplicate có thể tạo side effect lại.

Không đặt TTL chỉ dựa trên thời gian xử lý trung bình. Cần tính thời gian tối đa message có thể tồn tại, retry delay, thời gian outage và khoảng replay được hỗ trợ.

### 3.3. Idempotency ở cấp business operation

Nếu hai message khác event ID cùng yêu cầu thanh toán một invoice, event-level dedup chưa đủ. Cần ràng buộc ở cấp invoice/payment operation, chẳng hạn unique key trên business reference hoặc state transition có điều kiện.

## 4. Inbox pattern và transaction boundary

Inbox pattern lưu message đã nhận vào một bảng hoặc store bền vững, thường cùng transaction với thay đổi nghiệp vụ. Unique constraint trên message ID ngăn cùng message được áp dụng nhiều lần.

Một luồng khái niệm:

~~~sql
BEGIN;

INSERT INTO processed_messages(message_id, received_at)
VALUES (:message_id, CURRENT_TIMESTAMP)
ON CONFLICT (message_id) DO NOTHING;

-- Chỉ áp dụng business update nếu message mới được ghi nhận.
-- Business update và inbox record commit trong cùng transaction.

COMMIT;
~~~

Cú pháp cụ thể phụ thuộc database. Phần quan trọng là kết quả insert phải được kiểm tra và business update chỉ chạy khi message chưa được xử lý. Nếu hai consumer cùng nhận duplicate đồng thời, unique constraint hoặc transaction isolation phải bảo vệ khỏi race.

### 4.1. Vì sao lưu inbox riêng transaction là chưa đủ?

Nếu ghi inbox rồi crash trước business update, message có thể bị đánh dấu đã xử lý dù side effect chưa xảy ra. Nếu cập nhật business trước rồi ghi inbox trong transaction khác, crash có thể tạo side effect lặp. Cần cùng transaction hoặc một state machine có recovery/reconciliation rõ ràng.

### 4.2. Inbox retention

Inbox record cần được giữ theo thời gian message có thể replay và theo yêu cầu audit. Cleanup inbox quá sớm có thể mở lại cửa sổ duplicate. Có thể partition hoặc archive record, nhưng phải bảo toàn unique protection trong phạm vi cần thiết.

## 5. Sequence number và version để phát hiện sai thứ tự

Với event thuộc cùng một aggregate, producer hoặc source of truth có thể gắn sequence tăng đơn điệu:

~~~json
{
  "eventId": "evt-7f31",
  "aggregateId": "order-2048",
  "sequence": 12,
  "eventType": "OrderShipped",
  "occurredAt": "2026-12-10T04:12:00Z"
}
~~~

Consumer lưu version cuối đã áp dụng. Khi nhận event:

- Sequence bằng version hiện tại cộng một: có thể áp dụng nếu transition hợp lệ.
- Sequence nhỏ hơn hoặc bằng version hiện tại: có thể là duplicate hoặc event cũ; kiểm tra event identity và policy.
- Sequence lớn hơn version hiện tại cộng một: có thể thiếu event trước đó; giữ lại, retry hoặc yêu cầu replay tùy hợp đồng.

Không nên chỉ so timestamp để xác định thứ tự nếu clock của producer có thể lệch. Sequence do nguồn có thẩm quyền cấp thường đáng tin hơn cho thứ tự trong một aggregate.

### 5.1. Version check bằng conditional update

Một update có thể yêu cầu version hiện tại khớp version mà consumer kỳ vọng:

~~~sql
UPDATE orders
SET status = :new_status,
    version = :next_version
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

Nếu không có dòng được cập nhật, consumer phải đọc lại trạng thái và quyết định duplicate, stale event hoặc gap. Không tự động retry cùng một update vô hạn.

### 5.2. Sequence scope

Sequence toàn cục có thể trở thành điểm nghẽn và không cần thiết. Thường sequence theo aggregate hoặc partition đủ để bảo vệ thứ tự nghiệp vụ. Cần ghi rõ sequence được cấp ở đâu, có thể reset không và cách xử lý khi producer failover.

## 6. Xử lý message đến muộn

Late event thường xuất hiện do producer offline, network delay, retry, broker backlog, partition imbalance hoặc consumer downtime. Chính sách cần phân biệt:

- Event vẫn còn trong cửa sổ chấp nhận.
- Event đến sau deadline nhưng có thể điều chỉnh kết quả.
- Event đến quá cũ và cần quarantine hoặc manual review.
- Event đến sau khi aggregate đã chuyển sang trạng thái không thể đảo ngược.

Ví dụ, một hệ thống thống kê có thể chấp nhận click event đến muộn và cập nhật lại bucket của giờ trước. Một hệ thống thanh toán có thể phải đưa event đến muộn vào reconciliation thay vì áp dụng trực tiếp vào trạng thái giao dịch đã hoàn tất.

### 6.1. Event time và processing time

- Event time: thời điểm sự kiện xảy ra tại nguồn.
- Processing time: thời điểm consumer xử lý sự kiện.
- Ingestion time: thời điểm broker hoặc pipeline tiếp nhận sự kiện.

Chênh lệch giữa các mốc giúp đo event lateness và thời gian xử lý. Không dùng processing time thay cho event time khi tính cửa sổ nghiệp vụ nếu hợp đồng dựa trên thời điểm sự kiện xảy ra.

### 6.2. Watermark

Watermark là ước lượng rằng hệ thống đã quan sát dữ liệu đến một mốc event time. Nó giúp xác định khi nào một cửa sổ có thể được xem là gần hoàn tất. Watermark không bảo đảm tuyệt đối sẽ không có event cũ hơn xuất hiện; chính sách late-event vẫn cần quy định.

### 6.3. Allowed lateness

Allowed lateness xác định khoảng thời gian hệ thống tiếp tục chấp nhận event đến sau watermark hoặc window close. Khi vượt giới hạn, event có thể bị đưa vào side output, DLQ hoặc reconciliation. Cần đo số event vượt allowed lateness và tác động của chúng.

## 7. Xử lý message sai thứ tự

Có nhiều chiến lược:

1. Partition theo aggregate key để các event của cùng aggregate đi cùng partition.
2. Sequence/version check để từ chối hoặc giữ event có sequence không phù hợp.
3. Reorder buffer để tạm giữ event đến trước khi event còn thiếu xuất hiện.
4. State machine để chỉ cho phép transition hợp lệ.
5. Đọc current state từ nguồn để quyết định event còn áp dụng được không.
6. Compensation để sửa trạng thái nếu event đến muộn làm thay đổi kết quả đã tính.

Không có một chiến lược phù hợp cho mọi loại event. Event độc lập có thể xử lý song song; event thay đổi cùng một aggregate cần thứ tự hoặc version check.

### 7.1. Partition key

Nếu broker bảo đảm thứ tự trong một partition, producer cần dùng key nhất quán để event của cùng aggregate đi cùng partition. Tuy nhiên, thứ tự chỉ được bảo đảm trong phạm vi semantics của broker và một partition; không tự mở rộng thành thứ tự toàn cục.

### 7.2. Reorder buffer

Reorder buffer giữ event có sequence cao hơn version mong đợi trong thời gian giới hạn. Khi event thiếu xuất hiện, consumer áp dụng lần lượt. Buffer cần có:

- Giới hạn số event và dung lượng.
- Timeout chờ gap.
- Quy tắc xử lý gap không được lấp đầy.
- Persistence nếu restart không được làm mất event.
- Metric tuổi event chờ và số gap.

Buffer không được chờ vô hạn. Khi gap quá lâu, chuyển sang retry/replay hoặc DLQ có quy trình phục hồi.

### 7.3. State machine bảo vệ transition

Ví dụ trạng thái đơn hàng có thể chuyển:

~~~text
Created -> Paid -> Packed -> Shipped -> Delivered
~~~

Nếu Shipped đến trước Paid, consumer không nên âm thầm bỏ qua hoặc ghi đè trạng thái. Có thể giữ event chờ, truy vấn source of truth hoặc đưa vào exception workflow. Quyết định cần theo nghiệp vụ và được kiểm thử.

## 8. Event sourcing và projection

Trong event-sourced system, event log là nguồn sự thật và projection được dựng bằng cách áp dụng event theo thứ tự. Duplicate hoặc out-of-order có thể làm projection sai nếu handler không kiểm tra sequence và event identity.

Kiểm thử cần:

- Replay cùng event log nhiều lần.
- Xác minh projection cuối giống nhau.
- Chèn duplicate event vào giữa stream.
- Đảo thứ tự event trong phạm vi được phép thử.
- Dừng projection sau một event rồi restart.
- So sánh projection với aggregate/source of truth.
- Kiểm tra snapshot và replay từ snapshot.

Projection có thể eventual consistent. Cần xác định độ trễ tối đa chấp nhận và cách phát hiện projection đã bắt kịp sequence hiện tại.

## 9. Exactly-once và giới hạn thực tế

Thuật ngữ exactly-once có thể chỉ semantics trong một phạm vi cụ thể, chẳng hạn producer transaction và consumer offset trong cùng broker ecosystem. Nó không tự bảo đảm một side effect bên ngoài như gửi email, gọi payment provider hoặc ghi database khác chỉ xảy ra một lần.

Để bảo vệ side effect xuyên hệ thống, thường cần idempotency key ở đích, inbox/outbox hoặc transaction boundary phù hợp, operation state có thể truy vấn, unique constraint hoặc conditional update, và reconciliation cho trạng thái unknown.

Khi đánh giá một guarantee, ghi rõ phạm vi: broker delivery, offset commit, database transaction hay external side effect. Không dùng cụm exactly-once chung chung làm tiêu chí đạt nếu chưa định nghĩa ranh giới.

## 10. Retry, backoff và thứ tự message

Retry có thể làm message cũ đến sau message mới. Ví dụ, event sequence 5 thất bại và được retry sau 30 giây, trong khi sequence 6 đã được xử lý. Nếu consumer không có version check, event 5 có thể ghi đè trạng thái sequence 6.

Thiết kế retry cần:

- Retry cùng event ID và operation identity.
- Backoff và jitter để tránh retry storm.
- Giới hạn attempt và tổng thời gian.
- Phân loại lỗi transient và permanent.
- Quy định retry có giữ partition ordering hay chuyển sang retry topic.
- Kiểm tra version khi message quay lại.
- Không ACK message trước khi trạng thái durable phù hợp được xác nhận.

### 10.1. Retry topic có thể phá thứ tự

Đưa một message lỗi sang retry topic giúp partition chính tiếp tục xử lý, nhưng event sau có thể vượt lên trước. Nếu thứ tự quan trọng, cần pause partition/aggregate, lưu gap state hoặc dùng sequence guard để không áp dụng event sau quá sớm.

### 10.2. Retry không làm mất deadline nghiệp vụ

Một message retry nhiều lần có thể đã quá hạn. Khi quay lại, consumer phải kiểm tra event age và business deadline. Không xử lý một event cũ như mới chỉ vì broker vừa giao lại.

## 11. Dead-letter queue và quarantine

DLQ giữ message không thể xử lý sau chính sách retry hoặc do payload/schema không hợp lệ. DLQ giúp cô lập lỗi nhưng không tự giải quyết dữ liệu.

Một chính sách DLQ cần quy định điều kiện đưa message vào DLQ, metadata giữ lại, retention và quyền truy cập, cách điều tra và sửa payload/schema, cách replay có kiểm soát, cách đối soát side effect trước replay và điều kiện đóng incident.

Không replay toàn bộ DLQ vào production chỉ để giảm queue depth. Replay có thể tạo duplicate hoặc đưa event cũ vào sai thứ tự.

## 12. Replay an toàn

Replay là một thao tác có side effect và cần được kiểm soát như một recovery procedure.

Trước replay:

1. Xác định event range, partition, aggregate và thời gian.
2. Lưu bản sao hoặc manifest của tập message.
3. Xác định consumer version và schema compatibility.
4. Kiểm tra operation ID, inbox/dedup retention.
5. Xác định event nào đã tạo side effect.
6. Chọn dry-run hoặc target cô lập nếu có thể.
7. Đặt rate limit, checkpoint và stop condition.

Trong replay, giữ event ID gốc, ghi replay run ID riêng, không thay đổi event time hoặc sequence, theo dõi duplicate/gap/lag/side effect và dừng nếu invariant bị vi phạm hoặc error rate vượt gate.

Sau replay, đối soát số message đọc, áp dụng, bỏ qua do duplicate, quarantine và side effect. Không xem số message được publish lại là số message được áp dụng thành công.

## 13. Ordering và concurrency của consumer

Consumer concurrency có thể cải thiện throughput nhưng làm tăng nguy cơ hoàn tất khác thứ tự. Nếu message cùng aggregate được xử lý song song, sequence check hoặc serialization theo key cần bảo vệ trạng thái.

Các lựa chọn:

- Một consumer thread cho mỗi partition.
- Key-based worker lane.
- Per-aggregate lock hoặc actor.
- Optimistic concurrency bằng version.
- Database transaction với conditional update.

Khóa hoặc serialization có thể làm giảm throughput. Cần đo contention, queue wait và fairness. Không khóa toàn bộ consumer nếu chỉ một aggregate cần thứ tự.

### 13.1. Completion order khác delivery order

Ngay cả khi broker giao theo thứ tự, handler bất đồng bộ có thể hoàn tất khác thứ tự. Ví dụ message 10 bắt đầu trước nhưng gọi dependency chậm hơn message 11. Nếu side effect được commit khi handler hoàn tất, trạng thái cuối có thể đảo thứ tự.

Test cần ghi cả receive time, handler start, commit time và acknowledgement time.

### 13.2. Partition rebalance

Khi consumer group rebalance, message in-flight có thể được redeliver hoặc consumer cũ còn xử lý trong thời gian handoff. Cần xác minh ownership, fencing và idempotency để tránh hai consumer cùng ghi một aggregate.

## 14. Bảo vệ invariant nghiệp vụ

Định nghĩa invariant trước khi tạo message lỗi:

| Nghiệp vụ | Invariant ví dụ |
|---|---|
| Thanh toán | Một payment operation không bị capture hai lần |
| Số dư | Mỗi ledger entry chỉ được ghi một lần; tổng debit/credit cân bằng |
| Tồn kho | Reservation không vượt số lượng khả dụng |
| Đơn hàng | State không lùi từ Shipped về Paid hoặc Created |
| Notification | Một event logic không gửi thông báo lặp ngoài policy |
| Projection | Version projection không thấp hơn version đã xác nhận |
| Workflow | Mỗi transition tuân theo state machine |

Kiểm tra invariant ở source of truth hoặc một phép đối soát đáng tin cậy. Không chỉ xác minh response của consumer vì response có thể thành công trong khi side effect sai.

## 15. Kịch bản kiểm thử duplicate

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Redelivery sau commit | Cho consumer commit rồi làm mất ACK | Side effect chỉ một lần |
| Producer retry | Làm mất publish confirmation rồi gửi lại cùng event ID | Consumer dedup đúng |
| Concurrent duplicate | Hai consumer nhận cùng operation gần đồng thời | Unique/inbox/conditional update chặn race |
| Replay duplicate | Phát lại event đã xử lý | Kết quả không đổi |
| Semantic duplicate | Hai event ID khác nhau cùng business operation | Business idempotency bảo vệ invariant |
| Dedup expiry | Replay sau TTL dedup | Policy vẫn bảo vệ hoặc giới hạn replay |
| Restart giữa commit và ACK | Dừng process tại boundary | Redelivery an toàn |

### 15.1. Tiêu chí đạt cho duplicate

- Event/operation identity được giữ ổn định.
- Duplicate được nhận diện theo đúng phạm vi.
- Side effect không lặp ngoài hợp đồng.
- ACK chỉ xảy ra khi trạng thái durable phù hợp.
- Dedup retention bao phủ retry/replay window.
- Metric duplicate và dedup hit được ghi nhận.

## 16. Kịch bản kiểm thử late event

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Event đến sau watermark | Giữ event trong producer hoặc broker rồi phát muộn | Allowed lateness được áp dụng |
| Backlog sau outage | Dừng consumer rồi khôi phục | Event age và drain time được đo |
| Producer clock lệch | Thay đổi timestamp trong giới hạn test | Event time không bị nhầm với processing time |
| Event sau business deadline | Phát event đã quá hạn | Reconciliation/quarantine theo policy |
| Late correction | Gửi correction cho bucket đã đóng | Kết quả được cập nhật hoặc từ chối đúng |
| Late event sau terminal state | Gửi event cũ cho aggregate đã hoàn tất | State machine không bị đảo |

Đo event lateness bằng chênh lệch giữa ingestion/processing time và event time, nhưng phải ghi nguồn clock và sai số. Nếu producer clock không đáng tin, sequence hoặc source timestamp có thẩm quyền có thể cần được dùng thay thế.

## 17. Kịch bản kiểm thử out-of-order

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Đảo hai event cùng aggregate | Phát sequence 8 trước 7 | Version/gap policy ngăn ghi sai |
| Bỏ thiếu sequence | Phát 10 rồi 12, không có 11 | Gap được phát hiện và xử lý |
| Handler hoàn tất đảo thứ tự | Làm event trước chậm hơn event sau | Commit order giữ invariant |
| Retry event cũ | Retry sequence 4 sau khi sequence 5 đã áp dụng | Event cũ không ghi lùi state |
| Rebalance khi in-flight | Restart consumer giữa xử lý | Ownership và idempotency đúng |
| Nhiều partition | Gửi event liên quan qua partition khác nhau | Không giả định global ordering |
| Snapshot/replay | Khôi phục projection từ snapshot và log | Version cuối nhất quán |

## 18. Đo SLI và metric cho event processing

Ngoài throughput và error rate, message system cần metric phản ánh tuổi và thứ tự:

- Publish rate và publish confirmation latency.
- Delivery rate và redelivery count.
- Duplicate detection count.
- Consumer processing latency.
- Event age/lateness histogram.
- Partition lag và oldest message age.
- Sequence gap và stale/out-of-order event count.
- Retry attempt và retry queue depth.
- DLQ ingress, age và replay rate.
- In-flight message và unacked count.
- Handler success/failure theo event type.
- Business side effect count và reconciliation mismatch.

### 18.1. Đo lag và age khác nhau

Consumer lag thường biểu diễn khoảng cách offset hoặc số message chưa xử lý; oldest message age biểu diễn thời gian message cũ nhất đã chờ. Lag thấp không nhất thiết đồng nghĩa message mới: một message duy nhất có thể đã chờ lâu. Dùng cả count/offset và age.

### 18.2. Đo duplicate rate

Theo dõi tỷ lệ duplicate trên tổng message, nhưng cần phân biệt transport duplicate và semantic duplicate nếu có thể. Dedup hit tăng có thể là hành vi bình thường khi retry; cần xem cùng với consumer restart, ACK failure và producer retry.

### 18.3. Cardinality và correlation

Không đưa event ID hoặc aggregate ID không giới hạn vào metric label. Dùng metric theo event type, partition hoặc consumer group; lưu ID cụ thể trong log/trace có kiểm soát để điều tra.

## 19. Recovery sau duplicate, late và out-of-order

Khi phát hiện dữ liệu đã bị áp dụng sai, recovery có thể cần:

- Dừng consumer hoặc giới hạn partition liên quan.
- Xác định event range và aggregate bị ảnh hưởng.
- Đối chiếu inbox, event log và business store.
- Xác định side effect đã xảy ra và có thể đảo ngược không.
- Chạy compensating transaction nếu nghiệp vụ cho phép.
- Rebuild projection từ event log hoặc snapshot.
- Replay event theo sequence đúng.
- Kiểm tra invariant sau reconciliation.
- Mở lại consumer theo batch và theo dõi backlog.

Không xóa message lỗi chỉ để giảm lag. Giữ evidence và trạng thái xử lý để xác định liệu event đã tạo side effect trước đó chưa.

### 19.1. Compensation không phải rollback lịch sử

Một side effect bên ngoài như email hoặc payment capture có thể không thể rollback. Compensation là một hành động nghiệp vụ mới để đưa hệ thống về trạng thái được chấp nhận. Cần ghi rõ operation ID, lý do và liên kết với event gốc.

### 19.2. Rebuild projection

Projection có thể được dựng lại nếu event log là nguồn sự thật đầy đủ. Rebuild phải dùng version/sequence, có checkpoint, rate limit và so sánh kết quả cuối với invariant. Không cho projection cũ và mới cùng ghi vào cùng bảng nếu chưa có cơ chế fencing hoặc cutover.

## 20. Ví dụ: đơn hàng nhận event sai thứ tự

Một order có các event:

1. OrderCreated, sequence 1.
2. OrderPaid, sequence 2.
3. OrderPacked, sequence 3.
4. OrderShipped, sequence 4.

Do retry và consumer concurrency, sequence 4 đến trước sequence 2 và 3.

### 20.1. Hành vi không an toàn

Nếu handler gán trạng thái theo event đến cuối cùng, order có thể chuyển sang Shipped rồi bị event Paid đến muộn ghi lùi thành Paid. Nếu handler gửi notification mỗi lần, duplicate event có thể tạo thông báo lặp.

### 20.2. Hành vi được bảo vệ

- Consumer kiểm tra aggregate version.
- Sequence 4 được giữ chờ hoặc đưa vào exception path vì thiếu sequence 2 và 3.
- Khi sequence 2 và 3 đến, handler áp dụng theo thứ tự.
- Sequence 4 được xử lý sau khi gap được lấp đầy.
- Duplicate sequence 3 bị nhận diện và không lặp side effect.
- Notification có idempotency key riêng theo transition.

### 20.3. Tiêu chí đạt

- State cuối là Shipped, version 4.
- Không có transition lùi.
- Không có notification hoặc side effect trùng.
- Gap và late event được ghi metric.
- Nếu gap không được lấp đầy trong thời hạn, order chuyển sang reconciliation thay vì chờ vô hạn.

## 21. Ví dụ: ledger nhận duplicate payment event

Một payment provider phát PaymentCaptured nhưng confirmation bị timeout. Producer retry và broker giao hai message có cùng operation identity. Consumer cập nhật ledger.

Kiểm thử:

1. Phát event đầu và cho database commit ledger entry.
2. Làm mất ACK để broker redeliver.
3. Phát lại event với cùng event ID.
4. Phát thêm một event khác ID nhưng cùng payment operation để kiểm tra semantic dedup.
5. Đối soát ledger, payment operation và provider reference.

Tiêu chí đạt:

- Chỉ có một capture effect cho operation.
- Ledger debit/credit cân bằng.
- Duplicate được ghi nhận nhưng không tạo thêm entry.
- Operation status có thể truy vấn sau consumer restart.
- Evidence liên kết event ID, operation ID và transaction ID.

## 22. Thiết kế test có thể tái lập

Một test duplicate/late/order cần ghi:

- Experiment ID và dataset version.
- Event ID, operation ID, aggregate ID.
- Sequence/version và event time.
- Publish, broker receive, handler start, commit và ACK timestamps.
- Partition/key và consumer identity.
- Retry count, delivery attempt và replay run ID.
- Expected state transition và invariant.
- Fault timing: consumer kill, ACK loss, delay hoặc reorder.

Dùng barrier hoặc test hook để tạo đúng thứ tự:

1. Consumer nhận event.
2. Dừng tại điểm trước/sau commit.
3. Inject restart hoặc network fault.
4. Cho broker redeliver hoặc phát event kế tiếp.
5. Tiếp tục consumer.
6. Đối soát state, side effect và offset.

Sleep ngẫu nhiên có thể dùng trong stress test để khám phá race, nhưng không đủ để chứng minh một interleaving cụ thể. Với race có chủ đích, dùng latch, barrier hoặc fault proxy.

## 23. Tiêu chí đạt

Một bài reliability test có thể đặt các điều kiện:

- Duplicate transport và semantic duplicate được phân biệt.
- Consumer idempotent trong phạm vi operation đã định nghĩa.
- Inbox/dedup và business update có transaction boundary an toàn.
- Dedup retention bao phủ retry và replay window.
- Sequence/version ngăn event cũ ghi lùi trạng thái.
- Gap được phát hiện và có policy chờ, retry, replay hoặc quarantine.
- Late event được xử lý theo allowed lateness và business deadline.
- Retry không phá ordering requirement hoặc làm rõ khi nó có thể phá.
- DLQ và replay có kiểm soát, giữ event identity và evidence.
- Consumer restart/rebalance không tạo side effect trùng.
- Business invariant đạt sau xử lý và recovery.
- Lag, oldest age, retry, DLQ và SLI nằm trong mục tiêu.
- Evidence đủ tái dựng timeline và kết quả cuối.

Không yêu cầu mọi message luôn được xử lý đúng một lần ở tầng transport. Điều cần bảo đảm là semantics nghiệp vụ được giữ đúng dù delivery có thể lặp, đến muộn hoặc không theo thứ tự.

## 24. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Giả định broker không giao duplicate | Side effect lặp khi redelivery | Idempotent consumer và durable dedup |
| Dedup chỉ bằng payload hash | Hai operation hợp lệ giống payload bị gộp | Dùng event/operation identity phù hợp |
| Tạo idempotency key mới mỗi retry | Retry bị xem như operation mới | Giữ key ổn định qua mọi attempt |
| ACK trước khi commit | Message mất khi process crash | Commit bền vững trước ACK hoặc transaction phù hợp |
| Ghi business update và inbox ở hai transaction rời | Duplicate hoặc mất side effect | Cùng transaction hoặc recovery state machine |
| Dùng timestamp làm thứ tự duy nhất | Clock skew làm đảo thứ tự | Sequence/version có thẩm quyền |
| Giả định thứ tự toàn cục từ partition | Event liên partition vẫn có thể đảo | Định nghĩa ordering scope |
| Retry topic mà không xét ordering | Event sau vượt event lỗi | Gap tracking và sequence guard |
| Reorder buffer không giới hạn | Memory/backlog tăng vô hạn | Capacity, timeout và overflow policy |
| Xóa DLQ để giảm lag | Mất event và evidence | Quarantine, điều tra và replay có kiểm soát |
| Replay không giữ event ID | Dedup không nhận ra event cũ | Giữ identity và gắn replay run ID riêng |
| Chỉ kiểm tra consumer success | Business state có thể sai | Reconciliation và invariant check |

## 25. Checklist trước khi kết luận

- [ ] Ordering scope được xác định theo aggregate, partition hoặc nghiệp vụ.
- [ ] Duplicate transport, producer và semantic được phân biệt.
- [ ] Event ID và operation ID ổn định qua retry/replay.
- [ ] Consumer idempotency được bảo vệ bằng durable store/constraint.
- [ ] Inbox và business update có transaction boundary an toàn.
- [ ] Dedup retention bao phủ thời gian retry, outage và replay.
- [ ] Sequence/version check ngăn state regression.
- [ ] Gap có timeout và chính sách xử lý.
- [ ] Event time, processing time, ingestion time và watermark được phân biệt.
- [ ] Allowed lateness và business deadline được định nghĩa.
- [ ] Retry có backoff, jitter, budget và không phá invariant.
- [ ] DLQ có retention, owner và replay procedure.
- [ ] Consumer concurrency/rebalance được kiểm thử.
- [ ] Side effect, ledger, order hoặc projection được đối soát.
- [ ] Lag, oldest age, duplicate, gap, retry và DLQ được đo.
- [ ] Recovery và replay có operation ID, checkpoint và stop condition.
- [ ] Evidence đủ tái dựng receive, process, commit, ACK và state transition.

Message trùng, đến muộn và sai thứ tự là các điều kiện thực tế của hệ thống xử lý sự kiện. Reliability không đến từ giả định rằng broker luôn giao đúng một lần và đúng thứ tự, mà từ việc consumer bảo vệ operation identity, invariant và version trong mọi lần giao. Chính sách late event, gap, retry, DLQ và replay phải có giới hạn rõ; dữ liệu cuối cùng cần được đối soát độc lập với số message đã nhận. Khi timeline từ publish đến commit/ACK được ghi lại và các tình huống lỗi được tái hiện có kiểm soát, nhóm có thể chứng minh hệ thống giữ đúng nghiệp vụ ngay cả khi message bị lặp, trễ hoặc đảo thứ tự.
