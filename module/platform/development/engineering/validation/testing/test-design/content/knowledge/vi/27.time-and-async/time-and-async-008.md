# Sự kiện đến muộn, sai thứ tự hoặc được phát lại

Trong **VALIDATION_TESTING_TEST_DESIGN**, một hệ thống bất đồng bộ có thể nhận cùng một sự kiện nhiều lần, nhận sự kiện sau khi trạng thái đã thay đổi, hoặc nhận các sự kiện theo thứ tự khác với thứ tự nghiệp vụ. Một consumer xử lý đúng từng message riêng lẻ vẫn có thể tạo ra trạng thái cuối sai nếu không xét thời gian, phiên bản và lịch sử đã xử lý.

Kiểm thử loại tình huống này cần mô hình hóa cách hệ thống phản ứng với sự kiện đến muộn (late event), sai thứ tự (out-of-order event) và phát lại (replay/redelivery). Test phải xác định sự kiện nào còn được áp dụng, sự kiện nào bị bỏ qua hoặc đưa vào hàng chờ, cách sửa trạng thái đã tính trước đó, và điều kiện bảo đảm một tác dụng phụ không bị thực hiện hai lần.

Bài học này trình bày cách thiết kế test cho event-driven và asynchronous workflow: phân biệt event time với processing time, hiểu delivery semantics, xử lý duplicate và sequence gap, dùng idempotency/versioning, xác định watermark và allowed lateness, kiểm tra retry/dead-letter queue, và xây dựng test xác định bằng clock, barrier cùng event recorder.

## 1. Vì sao sự kiện không luôn đến theo thứ tự?

Trong hệ thống đồng bộ đơn giản, một lời gọi thường hoàn tất trước khi lời gọi tiếp theo bắt đầu. Trong hệ thống bất đồng bộ, producer, broker, network và consumer hoạt động độc lập. Một sự kiện được tạo trước có thể đến sau một sự kiện được tạo sau.

Các nguyên nhân phổ biến:

- Network delay hoặc retry khiến message cũ đến muộn.
- Consumer xử lý song song nhiều partition hoặc nhiều message.
- Một message được gửi lại sau khi consumer đã xử lý nhưng chưa ACK.
- Broker redeliver message sau khi consumer restart.
- Producer retry sau timeout dù lần publish đầu có thể đã thành công.
- Nhiều producer phát sự kiện liên quan tới cùng một aggregate.
- Batch, buffer hoặc stream processor gom dữ liệu theo cửa sổ.
- Replay lịch sử được chạy cùng lúc với luồng sự kiện mới.
- Clock của các máy lệch nhau hoặc timestamp được tạo ở các bước khác nhau.

Vì vậy, không nên giả định thứ tự nhận message luôn bằng thứ tự xảy ra trong nghiệp vụ. Hợp đồng cần chỉ rõ thứ tự nào được bảo đảm, phạm vi bảo đảm và cách consumer xử lý khi thứ tự bị phá vỡ.

## 2. Phân biệt event time, processing time và ingestion time

Ba mốc thời gian thường được dùng trong xử lý sự kiện:

| Mốc thời gian | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| Event time | Thời điểm sự kiện xảy ra theo nguồn nghiệp vụ | Khi nào điều đó thực sự xảy ra? |
| Processing time | Thời điểm consumer xử lý sự kiện | Khi nào hệ thống xử lý message? |
| Ingestion time | Thời điểm hệ thống/broker tiếp nhận sự kiện | Khi nào sự kiện đi vào pipeline? |

Ví dụ, cảm biến ghi nhận nhiệt độ lúc 10:00 nhưng mất kết nối và gửi dữ liệu lúc 10:07. Event time là 10:00, ingestion time có thể là 10:07, processing time có thể là 10:08.

Nếu báo cáo tính nhiệt độ theo thời điểm consumer nhận, dữ liệu sẽ bị xếp vào khoảng thời gian sai. Nếu hệ thống dùng event time, nó cần có chính sách cho dữ liệu đến trễ và có thể phải cập nhật kết quả của cửa sổ đã tính.

### Không lấy timestamp làm thứ tự tuyệt đối

Timestamp có thể:
- Có độ chính xác chỉ đến giây hoặc mili giây.
- Trùng nhau ở nhiều sự kiện.
- Được tạo từ các clock lệch nhau.
- Được sửa khi đồng bộ clock.
- Là thời điểm client gửi request, không phải thời điểm transaction commit.

Nếu thứ tự nghiệp vụ quan trọng, nên dùng sequence number, aggregate version, offset hoặc một cơ chế thứ tự có định nghĩa rõ. Timestamp hữu ích để phân tích thời gian nhưng không phải lúc nào cũng là bằng chứng đủ để quyết định sự kiện nào mới hơn.

## 3. Phân biệt late event, out-of-order event và duplicate event

Ba trường hợp có thể xuất hiện cùng nhau nhưng cần test riêng:

| Loại | Định nghĩa | Ví dụ |
|---|---|---|
| Late event | Sự kiện đến sau thời điểm hệ thống kỳ vọng hoặc sau khi cửa sổ đã được xử lý | Dữ liệu 10:00 đến lúc 10:07 |
| Out-of-order event | Sự kiện đến trước một sự kiện có thứ tự nghiệp vụ đứng trước nó | Version 8 đến trước version 7 |
| Duplicate/replayed event | Cùng một sự kiện được giao hoặc xử lý lại | Event ID E42 được nhận hai lần |

Một event đến muộn không nhất thiết là duplicate. Một event out-of-order không nhất thiết đến muộn theo thời gian tuyệt đối. Duplicate có thể đến ngay lập tức hoặc sau nhiều ngày do replay.

Test case cần nêu rõ:
- Event ID.
- Aggregate hoặc entity liên quan.
- Event time.
- Sequence/version nếu có.
- Trạng thái trước khi nhận.
- Lịch sử sự kiện đã áp dụng.
- Thứ tự nhận thực tế.
- Expected state và side effect.

## 4. Xác định delivery semantics

Broker và producer có thể cung cấp các đảm bảo giao nhận khác nhau. Test cần hiểu semantics thực tế của hệ thống.

### At-most-once

Message được giao tối đa một lần. Có thể mất message nếu lỗi xảy ra ở thời điểm không phù hợp. Test cần kiểm tra hệ thống chấp nhận khả năng mất hoặc có cơ chế bổ sung để phát hiện và khôi phục.

### At-least-once

Message được giao lại cho đến khi được xác nhận hoặc hết chính sách retry. Duplicate là khả năng bình thường. Consumer phải chịu được việc nhận cùng event nhiều lần.

### Exactly-once

Một số nền tảng cung cấp cơ chế exactly-once trong một phạm vi nhất định, ví dụ trong một transaction hoặc pipeline cụ thể. Điều đó không tự động bảo đảm mọi tác dụng phụ bên ngoài chỉ xảy ra một lần. Gọi HTTP provider, gửi email hoặc cập nhật một hệ thống khác vẫn có thể tạo duplicate nếu không có idempotency ở ranh giới đó.

Không chỉ dựa vào nhãn exactly-once của broker. Hãy xác định phạm vi được bảo vệ, trạng thái commit/offset và các tác dụng phụ nằm ngoài transaction.

## 5. Xây dựng hợp đồng cho consumer

Trước khi viết test, xác định consumer phải làm gì với mỗi loại sự kiện:

- Sự kiện mới và hợp lệ: áp dụng.
- Duplicate đã xử lý: bỏ qua hoặc trả kết quả đã có.
- Sự kiện cũ hơn version hiện tại: bỏ qua, lưu audit hoặc xử lý theo quy tắc bù trừ.
- Sự kiện có sequence gap: chờ, retry, yêu cầu đồng bộ hoặc đưa vào vùng cách ly.
- Sự kiện đến sau watermark: cập nhật kết quả, tạo correction hoặc từ chối theo chính sách.
- Sự kiện không hợp lệ: từ chối có kiểm soát hoặc chuyển DLQ.
- Sự kiện không thể xử lý tạm thời: retry theo chính sách.

Một hợp đồng tốt mô tả cả trạng thái dữ liệu và tác dụng phụ. Ví dụ, duplicate payment event có thể không làm thay đổi payment record, không phát thêm OrderPaid event và không gửi thêm receipt.

## 6. Dùng event ID để phát hiện duplicate

Event ID là định danh ổn định của một sự kiện logic. Nếu producer retry cùng một sự kiện, ID nên được giữ nguyên. Consumer có thể lưu ID đã xử lý hoặc dùng một bảng inbox/deduplication.

Ví dụ cấu trúc:

~~~json
{
  "eventId": "evt-1042",
  "eventType": "PaymentCaptured",
  "aggregateId": "order-73",
  "aggregateVersion": 8,
  "occurredAt": "2026-12-10T10:00:00Z",
  "payload": {
    "paymentId": "pay-18",
    "amountMinor": 125000
  }
}
~~~

Đây là ví dụ minh họa. Hợp đồng thực tế cần xác định format, uniqueness scope và cách tạo event ID.

### Test duplicate cơ bản

Given:
- Order ở trạng thái PENDING_PAYMENT.
- Event evt-1042 chưa được xử lý.

When:
- Consumer nhận evt-1042 lần đầu.
- Consumer nhận lại đúng evt-1042 lần thứ hai.

Then:
- Payment được ghi nhận đúng một lần.
- Order chuyển trạng thái đúng một lần về mặt nghiệp vụ.
- Chỉ có một tác dụng phụ cần duy nhất, ví dụ một receipt request.
- Event được đánh dấu đã xử lý theo hợp đồng.

Không chỉ kiểm tra consumer trả success cho lần thứ hai. Cần đọc lại trạng thái và đếm các tác dụng phụ có thể quan sát.

## 7. Phân biệt event identity với business idempotency key

Event ID định danh một message logic. Business idempotency key định danh một thao tác nghiệp vụ cần chống lặp. Hai giá trị có thể khác nhau.

Ví dụ, hai event ID khác nhau có thể cùng biểu diễn một yêu cầu thanh toán do producer phát lại với ID mới. Nếu chỉ deduplicate theo event ID, hệ thống vẫn có thể charge hai lần. Consumer cần biết khóa nghiệp vụ nào định danh thao tác thanh toán, chẳng hạn paymentIntentId hoặc idempotency key từ request ban đầu.

Test cần bao gồm:
- Cùng event ID, cùng payload.
- Cùng event ID nhưng payload khác.
- Event ID khác nhưng cùng business operation ID.
- Cùng business key nhưng aggregate hoặc tenant khác nếu phạm vi cho phép.
- Cùng key sau thời hạn deduplication nếu hệ thống có TTL.

Expected result phải theo hợp đồng. Ví dụ, cùng event ID nhưng payload khác có thể bị coi là dữ liệu xung đột và chuyển DLQ thay vì âm thầm bỏ qua.

## 8. Lưu dấu vết đã xử lý một cách nguyên tử

Một consumer thường cần vừa cập nhật trạng thái nghiệp vụ vừa lưu event ID đã xử lý. Nếu hai thao tác không nguyên tử, có thể xảy ra:

- Cập nhật order thành công nhưng chưa lưu event ID; broker redeliver và consumer áp dụng lần nữa.
- Lưu event ID thành công nhưng cập nhật order thất bại; lần redelivery bị bỏ qua dù nghiệp vụ chưa hoàn tất.

Khi cả dữ liệu nghiệp vụ và inbox/dedup record nằm trong cùng database, có thể ghi chúng trong một transaction:

~~~text
BEGIN
  check whether eventId already exists
  apply business state change
  insert processed-event record
COMMIT
ACK message
~~~

Nếu transaction rollback, cả state change và processed-event record đều không được commit. Nếu commit thành công nhưng ACK thất bại, message có thể được giao lại và consumer nhận ra duplicate.

Test nên chèn lỗi ở các điểm giữa transaction:
- Trước khi cập nhật business state.
- Sau khi cập nhật state nhưng trước khi ghi inbox.
- Sau khi ghi inbox nhưng trước commit.
- Sau commit nhưng trước ACK.

Với mỗi điểm, đọc lại dữ liệu bằng connection mới và xác minh state cùng processed-event record nhất quán.

## 9. Xử lý sự kiện sai thứ tự bằng sequence hoặc version

Nếu một aggregate phát sự kiện có thứ tự, sequence/version cho phép consumer nhận biết quan hệ trước-sau.

Ví dụ:

| Event | Aggregate version | Ý nghĩa |
|---|---:|---|
| OrderCreated | 1 | Đơn được tạo |
| ItemAdded | 2 | Thêm mặt hàng |
| PaymentCaptured | 3 | Thanh toán được ghi nhận |
| OrderShipped | 4 | Đơn được gửi |

Nếu consumer đã áp dụng version 4 rồi nhận version 2, nó có thể biết event cũ. Nhưng quyết định bỏ qua phụ thuộc mô hình:
- Nếu event là snapshot đầy đủ trạng thái, version cũ thường có thể bỏ qua.
- Nếu event là delta cần cộng dồn, bỏ qua version cũ có thể làm mất dữ liệu nếu version 2 chưa từng được áp dụng.
- Nếu version có gap, consumer cần xác định thiếu event nào.

Không áp dụng một quy tắc “version thấp hơn thì bỏ qua” cho mọi loại event. Phải biết payload là snapshot hay delta và contract quy định gì.

## 10. Phân biệt snapshot event và delta event

Snapshot mô tả trạng thái đầy đủ tại một version. Delta mô tả thay đổi cần áp dụng lên trạng thái trước đó.

| Đặc điểm | Snapshot | Delta |
|---|---|---|
| Nội dung | Trạng thái đầy đủ hoặc đủ để thay thế | Một thay đổi so với trạng thái trước |
| Nhận event version cũ | Thường có thể bỏ qua nếu đã có snapshot mới hơn | Có thể mất thay đổi nếu bỏ qua mà chưa áp dụng |
| Nhận event version mới bị thiếu version giữa | Có thể thay thế state nếu snapshot đủ | Cần gap recovery hoặc replay |
| Ví dụ | OrderStateUpdated với toàn bộ trạng thái đơn | InventoryDecremented với lượng giảm |

Test cần mô tả loại event và expected state. Ví dụ, nếu version 5 là snapshot đầy đủ, consumer có thể áp dụng version 5 dù chưa thấy version 4 nếu hợp đồng cho phép. Nếu version 5 là delta, cần biết delta 4 có cần thiết để tính đúng state hay không.

## 11. Xử lý sequence gap

Sequence gap xảy ra khi consumer nhận version 12 trong khi version hiện tại là 10 và version 11 chưa được áp dụng.

Các chiến lược thường gặp:
- Buffer version 12 và chờ version 11.
- Retry hoặc yêu cầu broker giao lại.
- Đọc snapshot mới nhất từ source of truth.
- Yêu cầu producer phát lại dải sự kiện bị thiếu.
- Chuyển aggregate vào trạng thái cần reconciliation.
- Từ chối và đưa message vào DLQ sau ngưỡng nếu không thể phục hồi.

Chọn chiến lược theo yêu cầu độ trễ, tính đầy đủ và khả năng truy xuất lịch sử. Không chờ vô hạn vì một event có thể đã mất vĩnh viễn.

### Test sequence gap

Initial state:
- Aggregate version hiện tại là 10.

Input:
- Event version 12 đến trước version 11.

Expected có thể là:
- Version 12 được buffer, state vẫn ở version 10.
- Khi version 11 đến, consumer áp dụng 11 rồi 12.
- State cuối có version 12 và các thay đổi đúng.

Nếu contract chọn snapshot recovery:
- Consumer lấy snapshot version 12.
- State được thay thế theo snapshot.
- Event version 11 đến sau được xử lý như stale event.

Test phải phân biệt hai chính sách thay vì chỉ assert version cuối.

## 12. Late event trong xử lý stream và window

Stream processor thường gom sự kiện theo cửa sổ thời gian:
- Tumbling window: các cửa sổ cố định, không chồng lấn.
- Sliding window: cửa sổ trượt và có thể chồng lấn.
- Session window: cửa sổ được xác định bởi khoảng không có hoạt động.

Một event có event time thuộc cửa sổ đã đóng có thể đến sau khi kết quả cửa sổ đã được phát ra. Hệ thống cần chính sách allowed lateness.

Ví dụ, cửa sổ 10:00–10:05 có tổng số lần giao dịch là 20. Một giao dịch xảy ra lúc 10:03 đến lúc 10:08. Hệ thống có thể:
- Cập nhật lại kết quả cửa sổ.
- Phát correction/retraction event.
- Ghi nhận late event riêng để reconciliation.
- Bỏ qua sau giới hạn lateness đã công bố.

Test cần xác định kết quả đầu tiên, kết quả sau late event và có phát correction hay không.

## 13. Watermark và allowed lateness

Watermark là ước lượng tiến độ event time: hệ thống tin rằng phần lớn sự kiện có thời gian nhỏ hơn mốc đó đã đến. Watermark không nhất thiết chứng minh sẽ không còn sự kiện cũ.

Allowed lateness xác định hệ thống tiếp tục chấp nhận sự kiện đến trễ trong khoảng nào sau khi watermark đi qua cửa sổ.

Ví dụ:
- Window: 10:00–10:05.
- Watermark: 10:07.
- Allowed lateness: 3 phút.
- Event time 10:04 đến lúc processing time 10:08: có thể được chấp nhận.
- Event time 10:04 đến lúc processing time 10:12: có thể bị loại hoặc chuyển reconciliation theo chính sách.

Các mốc cụ thể phải được định nghĩa rõ: lateness được tính từ end-of-window, watermark hay thời điểm phát kết quả đầu tiên. Framework stream processing có semantics riêng; test cần dùng đúng định nghĩa của hệ thống.

### Ma trận test cho lateness

| Trường hợp | Event time | Processing arrival | Expected |
|---|---|---|---|
| Đúng thứ tự | Trong window | Trước khi window đóng | Được tính |
| Trễ nhưng trong allowed lateness | Trong window cũ | Trong hạn | Cập nhật/correction theo contract |
| Đúng biên lateness | Trong window cũ | Đúng deadline | Theo quy tắc inclusive/exclusive |
| Quá hạn | Trong window cũ | Sau deadline | Bỏ qua hoặc reconciliation |
| Timestamp tương lai | Sau watermark hiện tại | Đến sớm | Xử lý theo chính sách future skew |

Không dùng wall-clock thực để test các mốc này. Dùng test clock hoặc virtual time để đẩy watermark và processing time một cách xác định.

## 14. Sự kiện đến muộn trong state machine

Với một aggregate có trạng thái, event cũ có thể đến sau một chuyển trạng thái mới hơn.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Paid
    Pending --> Cancelled
    Paid --> Shipped
    Paid --> Refunded
    Shipped --> Delivered
~~~

Giả sử OrderShipped đã được áp dụng nhưng PaymentCaptured đến muộn. Consumer không được tự động quay trạng thái từ SHIPPED về PAID nếu điều đó phá invariant. Nó cần kiểm tra version, trạng thái hiện tại và semantics của event.

Test nên bao gồm:
- Event hợp lệ theo trạng thái hiện tại.
- Event cũ đến sau chuyển trạng thái mới.
- Event không hợp lệ trong mọi trạng thái.
- Event đến sau cancellation hoặc refund.
- Hai event cạnh tranh chuyển cùng aggregate.

Expected có thể là bỏ qua event cũ, ghi audit, tạo cảnh báo hoặc chạy reconciliation. Không nên biến mọi event không hợp lệ thành retry vô hạn.

## 15. Phân biệt stale event với event bất hợp lệ

Stale event là sự kiện có thể từng hợp lệ nhưng không còn mới so với trạng thái hiện tại. Event bất hợp lệ vi phạm contract hoặc không thể áp dụng trong bất kỳ trạng thái phù hợp nào.

Ví dụ:
- Version 6 đến sau khi version 8 đã áp dụng: có thể là stale.
- PaymentCaptured tham chiếu order không tồn tại: có thể là dữ liệu không hợp lệ hoặc thiếu event tạo order.
- OrderShipped trước khi có payment: có thể là out-of-order hoặc vi phạm quy tắc nghiệp vụ.

Consumer cần phân loại:
- Stale nhưng đã superseded: có thể bỏ qua và ghi metric.
- Thiếu predecessor: chờ hoặc yêu cầu recovery.
- Invalid payload/schema: từ chối hoặc DLQ.
- Vi phạm nghiệp vụ: xử lý theo chính sách, có thể cần điều tra.

Test phải assert đúng loại xử lý và không chỉ kiểm tra message đã biến mất khỏi queue.

## 16. Retry và redelivery

Retry phù hợp với lỗi tạm thời như network unavailable, database deadlock hoặc provider timeout. Nhưng retry không tự giải quyết duplicate, sai thứ tự hoặc lỗi dữ liệu vĩnh viễn.

Chính sách retry nên định nghĩa:
- Lỗi nào retry được.
- Số lần tối đa.
- Backoff cố định hay exponential.
- Có jitter hay không.
- Giới hạn tổng thời gian retry.
- ACK/NACK hoặc visibility timeout.
- Điều kiện chuyển sang DLQ.
- Cách bảo đảm tác dụng phụ không lặp.

### Exponential backoff

Một lịch retry minh họa:

~~~text
delay(attempt) = min(maxDelay, baseDelay * 2^attempt)
~~~

Có thể thêm jitter để tránh nhiều consumer retry đồng thời. Test không nên chờ thời gian thật; inject scheduler hoặc clock để xác minh lịch retry và số lần gọi.

### Retry không được biến lỗi vĩnh viễn thành vòng lặp

Lỗi schema, payload thiếu trường bắt buộc hoặc event không thể hợp lệ thường không tự sửa bằng retry. Test nên xác minh những lỗi này được phân loại và chuyển DLQ hoặc quarantine theo hợp đồng.

## 17. Dead-letter queue và quarantine

DLQ lưu message không thể xử lý sau các lần thử hoặc do lỗi không retry được. Quarantine có thể dùng để cô lập event cần kiểm tra thủ công hoặc reconciliation.

Test DLQ cần xác minh:
- Message được chuyển đúng sau ngưỡng retry.
- Payload gốc và metadata cần thiết được giữ.
- Có nguyên nhân, exception class hoặc error code.
- Event ID, correlation ID, aggregate ID và version được giữ.
- Message không bị xử lý vô hạn.
- Reprocess từ DLQ có quy trình và quyền kiểm soát rõ.

Không chỉ assert message đã rời queue chính. Đọc DLQ hoặc kiểm tra API quản lý để chứng minh artifact có thể điều tra và khôi phục.

## 18. Replay lịch sử và rebuild projection

Replay chạy lại các event cũ để tái tạo projection hoặc sửa dữ liệu. Đây là hoạt động khác với redelivery tự nhiên, dù cả hai có thể đưa event đã thấy trước đó đến consumer.

Replay cần xác định:
- Điểm bắt đầu và kết thúc (offset, timestamp hoặc event ID).
- Projection nào được reset trước khi replay.
- Có chạy đồng thời với luồng live không.
- Event ID và business idempotency được xử lý ra sao.
- Side effect bên ngoài có bị tắt hoặc deduplicate không.
- Cách chuyển từ replay sang live mà không bỏ sót hoặc xử lý trùng.

Một projection rebuild có thể xóa state projection và dựng lại từ event log. Khi đó, deduplication store cũng cần được reset hoặc tái tạo tương ứng. Nếu giữ inbox cũ trong khi xóa projection, consumer có thể bỏ qua tất cả event cần replay.

### Test replay

1. Tạo một chuỗi event xác định.
2. Chạy consumer để tạo projection ban đầu.
3. Reset projection và các dấu vết xử lý theo chính sách rebuild.
4. Replay cùng chuỗi event.
5. So sánh projection mới với projection kỳ vọng.
6. Xác minh không phát email, charge hoặc side effect bên ngoài lần nữa nếu replay chỉ nhằm dựng lại read model.

Nếu replay có chủ đích phát lại side effect, cần contract và kiểm soát riêng; không mặc định replay là thao tác vô hại.

## 19. Reconciliation khi event bị thiếu hoặc không thể sắp thứ tự

Khi consumer không thể khôi phục thứ tự từ sequence, có thể cần đối chiếu với source of truth:
- Đọc snapshot aggregate hiện tại.
- So sánh version/sequence.
- Tính lại projection.
- Ghi nhận chênh lệch.
- Phát correction hoặc yêu cầu replay phần thiếu.

Test reconciliation nên tạo state sai có kiểm soát, chạy quy trình đối chiếu và xác minh:
- State cuối khớp nguồn chuẩn.
- Không nhân đôi tác dụng phụ.
- Chênh lệch được ghi nhận.
- Quy trình có thể chạy lại mà không làm hỏng state.

Reconciliation có thể chạy định kỳ, không nên dùng thay cho kiểm soát event thường ngày. Cần test cả phát hiện lỗi lẫn khả năng sửa.

## 20. Thiết kế test case với Given–When–Then

Một test event nên nêu:

- Given: aggregate state, version, event đã xử lý, clock và watermark ban đầu.
- When: thứ tự event được gửi/nhận, thời điểm giao và retry/replay.
- Then: state cuối, event được ACK/DLQ, side effect và metric.

Mẫu:

~~~text
Test ID: EVT-ORDER-OUT-OF-ORDER-003

Given:
  Order version = 5, status = PAID.
  Event version 7 is not yet processed.

When:
  Consumer receives version 7 before version 6.
  Consumer later receives version 6.

Then:
  Behavior follows the declared gap policy.
  Final projection has version 7.
  Each business transition is applied at most once.
  No duplicate notification is emitted.
~~~

Mẫu này cần được cụ thể hóa theo snapshot/delta và chính sách gap của hệ thống. Nếu event version 7 là delta, không thể mặc định áp dụng ngay.

## 21. Ma trận test thứ tự và phát lại

Với một aggregate, tạo các chuỗi nhận khác nhau:

| Case | Thứ tự nhận | Mục tiêu |
|---|---|---|
| O1 | 1, 2, 3 | Luồng chuẩn |
| O2 | 2, 1, 3 | Event cũ đến sau |
| O3 | 1, 3, 2 | Sequence gap rồi lấp gap |
| O4 | 1, 2, 2, 3 | Duplicate liên tiếp |
| O5 | 1, 2, 1, 3 | Replay event cũ |
| O6 | 3, 2, 1 | Đảo thứ tự hoàn toàn |
| O7 | 1, 3, 3, 2, 2 | Gap kèm duplicate |
| O8 | 1, 2, restart, 2, 3 | Redelivery sau restart |

Với mỗi chuỗi, expected phụ thuộc event là snapshot hay delta, delivery guarantee và policy. Không dùng cùng một expected cho mọi loại aggregate.

Ngoài state cuối, cần kiểm tra:
- Event nào được đánh dấu processed.
- Event nào còn pending/buffered.
- Số lần gọi external side effect.
- Retry count và DLQ.
- Version/offset đã commit.
- Metric late/duplicate/out-of-order nếu là yêu cầu vận hành.

## 22. Kiểm thử bất đồng bộ xác định bằng virtual time

Test không nên phụ thuộc vào thời gian chạy thực của máy. Dùng:
- Fake clock hoặc virtual scheduler.
- Controlled executor để quyết định thứ tự task.
- Barrier/latch để đồng bộ consumer và producer.
- In-memory broker hoặc test broker có thể điều khiển delivery.
- Event recorder để quan sát output.
- Timeout của test runner làm giới hạn an toàn, không dùng sleep làm đồng bộ.

Ví dụ pseudocode:

~~~ts
test("late event updates the open window within allowed lateness", async () => {
  const clock = new VirtualClock("2026-12-10T10:00:00Z");
  const sink = new RecordingSink();
  const processor = createProcessor({ clock, sink, allowedLatenessMs: 180000 });

  await processor.accept(eventAt("10:02:00", "reading-1"));
  clock.advanceTo("2026-12-10T10:08:00Z");
  await processor.accept(eventAt("10:03:00", "reading-2"));

  expect(sink.latestWindowTotal()).toBe(expectedTotal);
  expect(sink.corrections()).toHaveLength(1);
});
~~~

Đây là pseudocode minh họa. API của clock, processor và sink phải theo framework thực tế. Điểm quan trọng là test chủ động điều khiển thời gian và quan sát correction.

### Vì sao sleep làm test yếu?

Sleep chỉ yêu cầu thread chờ một khoảng thời gian. Nó không bảo đảm message đã tới broker, consumer đã xử lý hoặc transaction đã commit. CI chậm có thể làm test fail; CI nhanh có thể làm test chạy qua race mà không tái hiện được.

Thay sleep bằng tín hiệu có ý nghĩa:
- Await acknowledgement.
- Await consumer checkpoint.
- Await event recorder nhận đúng event.
- Await barrier đạt đủ participant.
- Advance virtual time.

## 23. Kiểm tra offset và ACK boundary

Consumer thường ACK hoặc commit offset sau khi xử lý. Thứ tự giữa business commit và ACK quyết định khả năng redelivery:

### ACK trước khi ghi dữ liệu

Nếu consumer ACK rồi crash trước khi commit business state, message có thể mất khỏi luồng xử lý dù nghiệp vụ chưa được lưu.

### Ghi dữ liệu trước, ACK sau

Nếu business commit thành công nhưng ACK thất bại, broker có thể giao lại message. Consumer phải deduplicate hoặc idempotent.

### Transactional consume

Một số broker/database integration có thể gắn offset và state update trong một transaction hoặc dùng outbox/inbox pattern. Test cần xác minh đúng phạm vi transaction thực tế, không giả định hai hệ thống khác nhau cùng atomic nếu không có cơ chế hỗ trợ.

Test nên mô phỏng crash tại các điểm:
1. Trước khi xử lý.
2. Sau xử lý nhưng trước business commit.
3. Sau business commit nhưng trước ACK.
4. Sau ACK.

Expected:
- Không mất nghiệp vụ đã được xác nhận.
- Không áp dụng side effect hai lần khi redelivery.
- Offset/ACK phản ánh đúng trạng thái xử lý theo contract.

## 24. Kiểm thử partition ordering và nhiều consumer

Một số broker chỉ bảo đảm thứ tự trong một partition. Nếu hai event của cùng aggregate đi vào hai partition khác nhau, consumer có thể xử lý song song và sai thứ tự.

Test cần kiểm tra:
- Partition key có được tạo từ aggregate ID không.
- Các event của cùng aggregate đi vào cùng partition nếu contract yêu cầu.
- Các aggregate khác nhau vẫn có thể xử lý song song.
- Consumer restart/rebalance không làm mất hoặc nhân đôi state.
- Commit offset có đúng theo thứ tự xử lý trong partition không.

Không giả định thứ tự toàn cục trên nhiều partition. Nếu nghiệp vụ cần thứ tự theo aggregate, thiết kế partition key và sequence phải phản ánh phạm vi đó.

Với consumer xử lý song song trong cùng partition, cần bảo đảm commit offset không vượt qua message chưa xử lý nếu hệ thống yêu cầu xử lý tuần tự. Test nên cố ý làm message đầu chậm hơn message sau và kiểm tra state cùng checkpoint.

## 25. Clock skew và timestamp không đáng tin cậy

Producer khác nhau có thể có clock lệch. Một event được phát sau vẫn có timestamp nhỏ hơn event trước. Nếu consumer sắp xếp chỉ theo occurredAt, thứ tự có thể sai.

Các chiến lược:
- Dùng sequence do nguồn chuẩn cấp.
- Dùng aggregate version.
- Dùng broker offset trong phạm vi partition.
- Dùng hybrid logical clock nếu hệ thống cần ordering phân tán.
- Ghi cả occurredAt và receivedAt để điều tra.
- Đặt giới hạn future skew và late arrival.

Test cần tạo:
- Timestamp trùng.
- Timestamp lùi.
- Timestamp tương lai vượt ngưỡng.
- Event time cũ nhưng version mới.
- Event time mới nhưng version cũ.

Expected phải dựa trên nguồn ordering được định nghĩa. Nếu sequence là thẩm quyền, timestamp lệch không được làm đảo thứ tự nghiệp vụ.

## 26. Schema evolution và replay tương thích

Replay có thể chạy event cũ qua consumer mới. Schema có thể đã thay đổi:
- Field mới có default.
- Field cũ bị deprecated.
- Enum mới chưa được consumer cũ hiểu.
- Kiểu dữ liệu thay đổi.
- Ý nghĩa field được mở rộng.

Test nên có fixture event từ các phiên bản schema được hỗ trợ:
- Consumer mới đọc event cũ.
- Consumer xử lý field không biết theo chính sách.
- Default được áp dụng đúng.
- Event không tương thích bị từ chối hoặc DLQ rõ ràng.
- Replay không thay đổi semantics nghiệp vụ ngoài dự kiến.

Không xóa fixture lịch sử chỉ vì schema mới đã phát hành. Chúng là bằng chứng cho khả năng tương thích khi replay.

## 27. Quan sát vận hành: metric và trace

Late, duplicate và out-of-order event cần được quan sát để phân biệt tình trạng bình thường với lỗi hệ thống. Metric có thể gồm:
- Số late event theo độ trễ.
- Số duplicate/replay.
- Số sequence gap và thời gian chờ gap.
- Retry count và DLQ count.
- Consumer lag và processing latency.
- Số correction/retraction được phát.
- Số reconciliation cần thực hiện.

Trace/log nên giữ event ID, aggregate ID, version, partition/offset, correlation ID và processing attempt. Không log toàn bộ payload nếu chứa dữ liệu nhạy cảm.

Test có thể kiểm tra metric tăng trong kịch bản cụ thể, nhưng tránh assert các chi tiết không thuộc contract như thứ tự log hoặc nội dung stack trace. Metric quan trọng nên được kiểm tra qua recorder hoặc test registry.

## 28. Ví dụ hoàn chỉnh: PaymentCaptured đến sau OrderCancelled

Giả sử đơn hàng ở PENDING_PAYMENT. Người dùng hủy đơn, hệ thống chuyển sang CANCELLED và phát OrderCancelled version 5. Một PaymentCaptured event version 4 đến muộn sau đó.

Trước khi viết test, xác định semantics:
- PaymentCaptured có sequence/version theo cùng aggregate hay payment aggregate riêng?
- Nếu thanh toán đã thực sự capture trước khi hủy nhưng event đến muộn, cần refund hay reconciliation?
- Nếu payment xảy ra sau khi hủy, có phải lỗi nghiệp vụ?
- Có cần phát PaymentRefundRequested không?

Không thể quyết định chỉ từ thứ tự message. Event time, provider transaction time, aggregate version và trạng thái thanh toán thật đều có thể cần xem xét.

### Test case minh họa

Given:
- Order order-73 ở trạng thái CANCELLED, version 5.
- Chưa có payment capture được ghi nhận.
- Event PaymentCaptured có payment ID pay-18 và thời điểm capture trước khi hủy, nhưng đến consumer sau.

When:
- Consumer nhận PaymentCaptured.

Then theo chính sách ví dụ:
- Không chuyển Order về PAID hoặc PENDING.
- Ghi nhận payment capture thực tế.
- Tạo một refund/reconciliation command theo hợp đồng.
- Không phát receipt như một đơn hàng mới được thanh toán bình thường.
- Duplicate PaymentCaptured không tạo refund thứ hai.

Test này cần tách hai khái niệm: event đến muộn về delivery và giao dịch thanh toán xảy ra lúc nào. Không được tự động bỏ qua payment chỉ vì order đã CANCELLED nếu provider đã capture tiền thật.

## 29. Ví dụ hoàn chỉnh: cập nhật projection từ event sai thứ tự

Một read model nhận:
- AccountOpened version 1.
- MoneyDeposited version 2.
- MoneyWithdrawn version 3.

Consumer nhận version 1, 3, rồi 2.

Nếu event là delta:
- Version 3 có thể không được áp dụng ngay vì thiếu version 2.
- Consumer buffer version 3.
- Khi version 2 đến, áp dụng 2 rồi 3.
- Số dư cuối phải bằng số dư mở tài khoản cộng tiền nạp trừ tiền rút.

Nếu version 3 là snapshot đầy đủ:
- Có thể áp dụng snapshot version 3 nếu contract cho phép.
- Version 2 đến sau được coi là stale.
- Số dư cuối lấy từ snapshot version 3.

Test cần chứng minh kết quả theo đúng event model, không chỉ assert version cuối là 3.

## 30. Test property và invariant qua nhiều thứ tự nhận

Ngoài test một chuỗi cụ thể, có thể kiểm tra thuộc tính:
- Xử lý duplicate không thay đổi kết quả nghiệp vụ.
- Replay cùng tập event theo chính sách không tạo thêm side effect.
- Khi mọi event bắt buộc cuối cùng đều đến, projection hội tụ về kết quả chuẩn.
- Với delta có sequence, áp dụng theo thứ tự hợp lệ cho kết quả giống chuỗi chuẩn.
- Stale event không làm version/state lùi.
- Số dư hoặc số lượng không vi phạm invariant sau bất kỳ transaction commit nào.

Một cách kiểm tra là tạo một chuỗi chuẩn, tính expected state, rồi sinh nhiều permutation nhận event. Chỉ so sánh các permutation mà policy cho phép hội tụ; không yêu cầu hệ thống hội tụ nếu event bị thiếu vĩnh viễn hoặc contract không bảo đảm ordering.

Với mỗi permutation, ghi seed và chuỗi nhận khi dùng generator để có thể tái hiện thất bại.

## 31. Những lỗi thường gặp khi kiểm thử event bất đồng bộ

1. **Giả định message luôn đến theo thứ tự phát.** Bỏ sót out-of-order delivery.
2. **Dùng timestamp làm thứ tự duy nhất.** Không xử lý clock skew và timestamp trùng.
3. **Không deduplicate.** Redelivery tạo tác dụng phụ lặp.
4. **Deduplicate chỉ bằng event ID.** Hai event ID khác nhau vẫn có thể biểu diễn cùng business operation.
5. **Đánh dấu processed trước business commit.** Có thể mất nghiệp vụ khi crash.
6. **Commit state nhưng không lưu inbox atomically.** Redelivery có thể áp dụng lần nữa.
7. **Bỏ qua mọi version thấp hơn.** Có thể mất delta chưa từng được áp dụng.
8. **Buffer sequence gap vô hạn.** Aggregate có thể bị kẹt.
9. **Đóng window mà không có allowed lateness policy.** Late event bị mất hoặc kết quả không được sửa.
10. **Dùng sleep để đồng bộ test.** Test flaky và không chứng minh consumer đã xử lý.
11. **Retry mọi lỗi.** Lỗi dữ liệu vĩnh viễn lặp vô hạn.
12. **Không kiểm tra DLQ.** Message biến mất khỏi queue chính nhưng không thể điều tra.
13. **Replay làm phát lại email/charge.** Side effect ngoài bị lặp.
14. **Reset projection nhưng giữ dedup state cũ.** Replay bỏ qua event cần dựng lại.
15. **Giả định exactly-once bao phủ external API.** Tác dụng phụ vẫn có thể trùng.
16. **Commit offset trước khi business state an toàn.** Message có thể bị mất.
17. **Không test restart/rebalance.** Redelivery sau lỗi không được kiểm soát.
18. **Không lưu event ID/version/offset trong trace.** Khó truy nguyên thứ tự và duplicate.
19. **Không giữ fixture schema lịch sử.** Replay event cũ có thể thất bại sau nâng cấp.
20. **Chỉ assert queue rỗng.** Không chứng minh state cuối và side effect đúng.

## 32. Checklist thiết kế test cho late, out-of-order và replay

- [ ] Hợp đồng phân biệt event time, ingestion time và processing time.
- [ ] Nguồn ordering được xác định: sequence, version, offset hay timestamp.
- [ ] Xác định snapshot hay delta event.
- [ ] Delivery semantics và phạm vi exactly-once được ghi rõ.
- [ ] Duplicate cùng event ID được kiểm tra.
- [ ] Cùng business key nhưng event ID khác được kiểm tra nếu có thể.
- [ ] Inbox/dedup record và business state có tính nguyên tử phù hợp.
- [ ] Event stale, sequence gap và event invalid được phân loại riêng.
- [ ] Late event trong/ngoài allowed lateness có expected rõ.
- [ ] Watermark/window boundary được kiểm tra bằng virtual time.
- [ ] Retry, backoff, ACK/NACK và DLQ có test.
- [ ] Replay không lặp external side effect ngoài chính sách.
- [ ] Restart/rebalance và crash tại ACK boundary được kiểm tra.
- [ ] Partition ordering và concurrency cùng aggregate được xác minh.
- [ ] Clock skew, timestamp trùng và timestamp tương lai có test.
- [ ] Schema event lịch sử được dùng trong replay compatibility test.
- [ ] Assertion kiểm tra projection/state, processed marker và side effect.
- [ ] Test dùng barrier/virtual clock thay sleep.
- [ ] Metric/trace cần thiết giữ event ID, aggregate ID và version.

## 33. Bài tập áp dụng

Một hệ thống theo dõi giao hàng nhận các event:
- ShipmentCreated version 1.
- PackageScanned version 2.
- ShipmentDeparted version 3.
- ShipmentDelivered version 4.

Consumer có thể nhận message nhiều lần, sai thứ tự hoặc sau khi broker restart.

Hãy thiết kế test:

1. Luồng chuẩn 1, 2, 3, 4.
2. Event 3 đến trước event 2.
3. Event 4 đến trước event 3.
4. Event 2 được phát lại ba lần.
5. Event ID mới nhưng cùng package scan operation ID.
6. Consumer commit trạng thái nhưng ACK thất bại.
7. Consumer crash trước khi commit trạng thái.
8. Version 4 đến khi version 2 còn thiếu.
9. Replay toàn bộ event để dựng lại read model.
10. Event Delivered cũ đến sau khi shipment đã bị hủy theo một luồng nghiệp vụ hợp lệ.

Với mỗi test, ghi:
- State ban đầu và event history đã áp dụng.
- Event ID, aggregate version, event time và thứ tự delivery.
- Expected state và version cuối.
- Event nào ACK, retry, buffer hoặc DLQ.
- Số lần notification hoặc tác dụng phụ được phép.
- Cách điều khiển thời gian và concurrency xác định.

**Tiêu chí tự đánh giá:** Test phân biệt delivery order với business order; duplicate không nhân tác dụng phụ; sequence gap không làm mất delta; late event theo đúng watermark/policy; replay tái tạo projection đúng; crash và ACK failure không làm mất hoặc áp dụng lặp nghiệp vụ.

Hệ thống bất đồng bộ cần được kiểm tra theo cả nội dung sự kiện lẫn lịch sử giao nhận. Khi test điều khiển được event time, thứ tự, duplicate, version, retry và thời điểm commit/ACK, nó có thể phát hiện những lỗi chỉ xuất hiện khi message đến muộn, đảo thứ tự hoặc được phát lại trong môi trường thực tế.
