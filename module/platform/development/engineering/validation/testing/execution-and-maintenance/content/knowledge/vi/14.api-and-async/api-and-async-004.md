# Kiểm tra sự kiện, message queue và xử lý nền

Nhiều API không hoàn tất toàn bộ công việc trong một request. Khi người dùng đặt hàng, hệ thống có thể lưu đơn, phát một sự kiện, rồi để worker gửi email, trừ tồn kho hoặc tạo hóa đơn ở phía sau. Request ban đầu có thể trả `202 Accepted` hoặc trả kết quả nghiệp vụ trước khi các tác vụ nền hoàn tất. Vì vậy, kiểm thử chỉ kiểm tra HTTP response thường chưa đủ để xác nhận toàn bộ luồng đã hoạt động đúng.

**Kiểm thử sự kiện và xử lý bất đồng bộ** xác minh rằng sự kiện/message được tạo đúng, được chuyển tới đúng nơi, được consumer xử lý theo hợp đồng và tạo ra trạng thái cuối mong đợi trong thời hạn xác định. Việc kiểm thử cần tính tới message có thể đến trễ, bị giao lại, trùng lặp, sai thứ tự hoặc bị chuyển sang dead-letter queue. Một test đáng tin cậy phải kiểm soát dữ liệu, định danh message, thời gian chờ, trạng thái broker và bằng chứng của từng bước.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, đây là phần vận hành test từ chuẩn bị môi trường và dữ liệu đến thực thi, thu thập bằng chứng, phân tích thất bại và bảo trì suite CI/CD. Các test cần có khả năng tái lập khi worker xử lý chậm hoặc khi broker giao lại message; không dựa vào một khoảng chờ cố định rồi suy đoán rằng công việc nền đã hoàn tất.

## 1. Phân biệt request đồng bộ, event, command và message

Các khái niệm này thường cùng xuất hiện trong một hệ thống nhưng không đồng nghĩa:

- **Request đồng bộ:** caller gửi yêu cầu và chờ response trong cùng luồng giao tiếp, ví dụ HTTP request/response.
- **Event:** thông tin cho biết một sự việc đã xảy ra, thường được diễn đạt ở thì quá khứ, ví dụ `OrderPlaced` hoặc `PaymentAuthorized`. Event mô tả sự kiện, không nhất thiết yêu cầu consumer thực hiện một hành động cụ thể.
- **Command:** yêu cầu một thành phần thực hiện công việc, ví dụ `ReserveInventory` hoặc `SendReceipt`. Command thường có một consumer chịu trách nhiệm xử lý.
- **Message:** đơn vị dữ liệu được truyền qua broker hoặc kênh giao tiếp. Message có thể mang event, command hoặc một dạng thông tin khác.
- **Background job/task:** công việc được thực thi ngoài request ban đầu, thường bởi worker, scheduler hoặc job runner.

Ví dụ luồng đặt hàng:

```mermaid
flowchart TD
    A[Client gửi POST /orders] --> B[Order API xác thực và lưu đơn]
    B --> C[Trả response 202 hoặc 201 theo hợp đồng]
    B --> D[Phát OrderPlaced]
    D --> E[Message broker]
    E --> F[Inventory consumer]
    E --> G[Notification consumer]
    F --> H[Cập nhật reservation]
    G --> I[Gửi email qua email sink]
    H --> J[Trạng thái cuối có thể quan sát]
    I --> J
```

Trong thực tế, mỗi consumer có thể chạy độc lập và hoàn tất ở thời điểm khác nhau. Test phải xác định chính xác response ban đầu cam kết điều gì và phần nào chỉ hoàn tất sau khi consumer xử lý.

## 2. Xác định hợp đồng của luồng bất đồng bộ

Trước khi viết test, làm rõ các thành phần của hợp đồng:

1. **Điều kiện phát sinh:** hành động hoặc trạng thái nào tạo event/command?
2. **Định danh:** message có `message_id`, `event_id`, `correlation_id` hoặc `causation_id` nào?
3. **Destination:** topic, queue, routing key, subscription hoặc consumer group nào nhận message?
4. **Schema:** field bắt buộc, kiểu dữ liệu, version, timestamp và quy tắc tương thích là gì?
5. **Delivery behavior:** hệ thống có thể giao lại không, consumer có thể nhận trùng không, thứ tự được bảo đảm trong phạm vi nào?
6. **Processing result:** consumer phải tạo trạng thái, bản ghi hoặc side effect nào?
7. **Time expectation:** kết quả phải xuất hiện trong thời hạn nào và đo từ mốc nào?
8. **Failure behavior:** lỗi được retry, chuyển DLQ, bỏ qua hay cần can thiệp?
9. **Observability:** log, trace, metric và trạng thái nào giúp liên kết producer với consumer?
10. **Cleanup:** message, subscription, queue, dữ liệu và tài nguyên test được thu hồi ra sao?

Nếu yêu cầu chỉ nói “gửi email sau khi tạo đơn” mà không quy định thời hạn, điều kiện retry hoặc trạng thái cuối có thể quan sát, cần làm rõ phần ảnh hưởng đến kết luận. Không tự chọn một timeout hay số lần retry rồi coi đó là yêu cầu sản phẩm.

## 3. Kiểm tra event được phát ra đúng

Producer là thành phần tạo và gửi event/message. Test producer thường xác minh rằng hành động nghiệp vụ tạo ra đúng message với nội dung và metadata cần thiết.

Các điểm cần kiểm tra:

- Đúng event type hoặc command type.
- Đúng entity ID và business key liên quan.
- Payload chứa đủ field bắt buộc, kiểu dữ liệu và giá trị chính xác.
- `event_id` hoặc `message_id` duy nhất theo hợp đồng.
- `correlation_id` liên kết được với request/run; `causation_id` có ý nghĩa nếu chuỗi event sử dụng nó.
- Event version/schema version được gắn đúng.
- Timestamp có timezone/định dạng rõ ràng và không được dùng thay cho định danh duy nhất.
- Routing key, topic, queue hoặc partition key đúng.
- Event chỉ được phát khi điều kiện nghiệp vụ đã thỏa.
- Không phát event khi transaction nghiệp vụ thất bại, nếu hợp đồng yêu cầu tính nguyên tử.

Không chỉ kiểm tra rằng “có một message trong queue”. Queue có thể chứa message từ test run trước hoặc từ consumer khác. Hãy lọc theo `correlation_id`, entity ID hoặc một định danh test duy nhất, đồng thời xác minh nội dung message.

## 4. Transactional outbox và tính nhất quán giữa database với broker

Một lỗi phổ biến xảy ra khi ứng dụng ghi database thành công nhưng publish event thất bại, hoặc publish event thành công rồi transaction database rollback. Khi đó trạng thái nghiệp vụ và thông điệp phát ra không nhất quán.

**Transactional outbox** là một mẫu thiết kế thường dùng: trong cùng transaction database, ứng dụng ghi thay đổi nghiệp vụ và một bản ghi outbox. Một publisher riêng đọc outbox rồi gửi message tới broker, sau đó cập nhật trạng thái đã publish. Điều này giúp việc lưu thay đổi nghiệp vụ và ghi nhận ý định phát event cùng được commit.

Test nên kiểm tra các điểm:

- Khi transaction nghiệp vụ commit, bản ghi outbox tương ứng tồn tại.
- Khi transaction rollback, không có outbox record cho thay đổi chưa commit.
- Publisher đọc và phát đúng payload, routing key và metadata.
- Nếu publisher gửi thành công nhưng không kịp đánh dấu outbox đã publish, lần chạy lại có thể gửi trùng; consumer phải xử lý an toàn theo chính sách idempotency.
- Bản ghi outbox được đánh dấu, retry hoặc giữ lại theo chính sách lưu trữ.

Không mặc định outbox bảo đảm broker chỉ nhận đúng một lần. Publisher có thể gửi lại trong một số tình huống lỗi; outbox giải quyết tính nhất quán giữa transaction dữ liệu và ý định phát message, còn xử lý trùng vẫn cần được thiết kế.

## 5. Kiểm tra consumer xử lý đúng message

Consumer nhận message và thực hiện hành vi nghiệp vụ. Test consumer cần xác minh cả kết quả và quy tắc xác nhận message (acknowledgement/offset commit) phù hợp với broker.

Ví dụ với `OrderPlaced`, inventory consumer có thể:

1. Đọc `order_id` và danh sách item.
2. Kiểm tra dữ liệu và quyền xử lý.
3. Tạo reservation cho từng item.
4. Lưu trạng thái xử lý gắn với `event_id`.
5. Acknowledge message hoặc commit offset sau khi xử lý theo chính sách.

Expected result nên chỉ rõ điều kiện cuối: reservation tồn tại, số lượng được giữ đúng, trạng thái order/reservation phù hợp và message được xác nhận đúng thời điểm. Chỉ kiểm tra consumer không ném exception là chưa đủ nếu dữ liệu nghiệp vụ chưa được lưu.

Với consumer có side effect, test nên xác minh cả khi xử lý thành công và khi xử lý thất bại. Nếu side effect nằm ở hệ thống khác, có thể dùng fake/mock server cho test logic và một tập integration test với dependency thật để kiểm tra giao tiếp.

## 6. Delivery semantics: at-most-once, at-least-once và exactly-once

Message broker và consumer có thể cung cấp các mức bảo đảm giao nhận khác nhau. Cần hiểu mức bảo đảm trong phạm vi cụ thể của broker, producer, consumer và transaction.

| Semantics | Ý nghĩa khái quát | Rủi ro cần test |
|---|---|---|
| At-most-once | Message được giao/xử lý không quá một lần theo cơ chế được cấu hình; có thể mất nếu lỗi xảy ra ở thời điểm không thuận lợi. | Xác minh mất message có được chấp nhận không và hệ thống xử lý thiếu event ra sao. |
| At-least-once | Message được giao lại cho tới khi broker ghi nhận xác nhận theo chính sách; consumer có thể nhận trùng. | Xác minh consumer idempotent và side effect không bị nhân đôi. |
| Exactly-once | Một số broker hỗ trợ semantics exactly-once trong phạm vi transaction/processing nhất định. | Xác minh đúng phạm vi bảo đảm; không suy rộng thành exactly-once end-to-end qua mọi hệ thống ngoài. |

“Exactly once” thường có giới hạn. Ví dụ, broker có thể bảo đảm một số thao tác đọc/ghi trong transaction của chính nó, nhưng nếu consumer gọi payment provider hoặc gửi email ngoài transaction đó, side effect bên ngoài vẫn có thể lặp lại. Hãy đọc semantics của công nghệ cụ thể và thiết kế idempotency cho side effect.

Trong nhiều hệ thống phân tán, at-least-once kết hợp consumer idempotent là lựa chọn thực tế. Test cần chủ động giao cùng message nhiều lần và xác minh trạng thái cuối không bị nhân đôi.

## 7. Idempotency và xử lý message trùng

Một consumer idempotent có thể xử lý cùng một message nhiều lần mà không tạo thêm tác động nghiệp vụ ngoài mong muốn. Có thể dùng `event_id`, `message_id`, idempotency key hoặc business key phù hợp để nhận diện lần xử lý đã hoàn tất.

Các tình huống nên kiểm tra:

- Cùng một message được giao hai lần tuần tự.
- Cùng một message được hai consumer instance xử lý đồng thời.
- Consumer đã lưu dữ liệu nhưng bị dừng trước khi ack; message được giao lại.
- Retry của publisher tạo message mới với cùng business intent nhưng ID khác.
- Hai event khác nhau cùng tác động tới một business entity.

Không phải mọi message có payload giống nhau đều là duplicate. Cần xác định khóa idempotency theo hợp đồng. Dùng `message_id` nếu publisher giữ ổn định ID khi retry; dùng business key khi cần chống lặp một nghiệp vụ cụ thể; hoặc lưu cả ID đã xử lý và trạng thái nghiệp vụ.

Ví dụ bảng deduplication:

```sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

Khóa chính ngăn một consumer ghi nhận cùng `message_id` hai lần. Trong thực tế, việc ghi dấu đã xử lý và cập nhật nghiệp vụ cần nằm trong cùng transaction nếu cả hai cùng database; nếu không, vẫn có cửa sổ lỗi giữa hai thao tác. Test nên mô phỏng crash/retry tại ranh giới này.

## 8. Ordering, partition và cạnh tranh consumer

Không phải broker nào cũng bảo đảm thứ tự toàn cục. Một số hệ thống chỉ giữ thứ tự trong một partition, queue hoặc routing key; nhiều consumer hoặc partition có thể xử lý song song.

Ví dụ một order phát ba event:

```text
OrderCreated -> PaymentAuthorized -> OrderConfirmed
```

Nếu `OrderConfirmed` đến trước `PaymentAuthorized`, consumer có thể từ chối, giữ lại, retry hoặc xử lý theo version/state. Test phải xác minh chính sách đã thiết kế.

Các trường hợp cần kiểm tra:

- Hai event của cùng entity có sequence/version tăng đúng.
- Message cùng partition/key được xử lý theo thứ tự broker cam kết.
- Message khác partition có thể xử lý song song mà không phá invariant nghiệp vụ.
- Consumer nhận event cũ sau event mới và không ghi đè state mới hơn.
- Hai worker cùng cập nhật một entity có cơ chế optimistic locking, version check hoặc serialization phù hợp.
- Rebalance/reconnect không làm mất hoặc xử lý sai message theo semantics broker.

Không giả định thứ tự giữa các queue/topic khác nhau hoặc giữa hai consumer độc lập. Nếu thứ tự là yêu cầu nghiệp vụ, cần có sequence number, aggregate version hoặc một cơ chế sắp xếp được định nghĩa.

## 9. Retry, backoff và dead-letter queue

Consumer có thể retry khi gặp lỗi tạm thời như timeout, rate limit hoặc dependency chưa sẵn sàng. Sau số lần retry hoặc thời gian cho phép, message có thể được chuyển vào **dead-letter queue (DLQ)** để điều tra hoặc xử lý thủ công.

Test cần phân biệt:

- **Transient failure:** lỗi tạm thời có khả năng hồi phục, thường được retry.
- **Permanent/business failure:** dữ liệu không hợp lệ hoặc vi phạm quy tắc; retry lặp lại có thể không giúp ích.
- **Poison message:** message luôn làm consumer lỗi do payload/schema/điều kiện bất thường.
- **Retry exhausted:** đã hết số lần hoặc thời hạn retry được cấu hình.
- **DLQ routing:** message được chuyển tới đúng DLQ cùng metadata nguyên nhân và nguồn.

Các thuộc tính nên xác minh:

- Số lần retry và backoff theo cấu hình.
- Có jitter nếu chính sách yêu cầu tránh nhiều consumer retry đồng thời.
- Lỗi nào được retry và lỗi nào được chuyển thẳng DLQ.
- Message gốc, headers và correlation ID có được giữ hoặc liên kết không.
- Consumer có ack/nack/reject đúng thời điểm không.
- DLQ có thể quan sát, replay và cleanup theo chính sách không.
- Replay không tạo side effect trùng; idempotency vẫn được áp dụng.

Không dùng một test với `sleep` dài để đo backoff. Dùng clock giả/fake scheduler ở unit test khi phù hợp, hoặc cấu hình thời gian retry ngắn trong broker test environment để kiểm tra integration.

## 10. Eventual consistency và thời gian chờ kết quả

Trong hệ thống bất đồng bộ, request ban đầu có thể hoàn tất trước khi consumer cập nhật trạng thái cuối. Đây là **eventual consistency**: các thành phần có thể tạm thời quan sát trạng thái khác nhau, nhưng theo hợp đồng hệ thống sẽ hội tụ khi xử lý hoàn tất.

Test cần định nghĩa:

- Mốc bắt đầu đo: khi API response thành công, khi outbox commit hay khi broker nhận message?
- Điều kiện hoàn tất: trạng thái DB, record reservation, event downstream hay callback?
- Timeout: bao lâu được xem là quá thời hạn?
- Poll interval/backoff: kiểm tra lại với tần suất nào?
- Kết quả khi hết timeout: fail, blocked hay inconclusive theo loại test và trạng thái hạ tầng?

Không yêu cầu trạng thái cuối xuất hiện ngay sau HTTP response nếu hợp đồng cho phép xử lý nền. Ngược lại, không dùng eventual consistency để biện minh cho việc chờ vô hạn. Timeout phải hữu hạn và có căn cứ từ SLO, acceptance criteria hoặc cấu hình test đã thống nhất.

## 11. Polling có điều kiện thay cho sleep cố định

Một cách phổ biến nhưng dễ gây flaky là:

```java
Thread.sleep(5000);
assertEquals("CONFIRMED", orderRepository.findStatus(orderId));
```

Nếu worker hoàn tất sau 500 ms, test lãng phí thời gian. Nếu worker mất 6 giây, test fail dù hệ thống cuối cùng xử lý thành công. Sleep cố định không xác minh điều kiện hoàn tất.

Thay vào đó, polling lặp lại điều kiện với timeout hữu hạn:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertEquals("CONFIRMED", orderRepository.findStatus(orderId))
    );
```

Ví dụ dùng Awaitility trong Java; cần khai báo dependency test tương ứng. Timeout 10 giây và interval 200 ms chỉ là giá trị minh họa, phải điều chỉnh theo hợp đồng và môi trường. Khi timeout, lưu trạng thái cuối, số lần poll và correlation ID để điều tra.

Polling nên đọc một nguồn trạng thái có thẩm quyền. Nếu đọc replica có độ trễ hoặc cache, cần tính tới consistency của chính nguồn quan sát. Không polling bằng truy vấn rộng có thể trả nhầm kết quả từ test run khác.

## 12. Kiểm thử consumer theo kiểu deterministic

Để test có thể tái lập, hãy kiểm soát message input và trạng thái ban đầu:

1. Tạo queue/topic hoặc namespace dành riêng cho test.
2. Khởi tạo consumer với cấu hình đã biết.
3. Seed database và dependency cần thiết.
4. Gửi message với ID, correlation ID và payload xác định.
5. Chờ điều kiện xử lý cuối bằng polling có timeout.
6. Kiểm tra dữ liệu, side effect và acknowledgement theo hợp đồng.
7. Thu log/trace và message metadata.
8. Dừng consumer, drain/cleanup queue và xóa dữ liệu thuộc test.

Nếu test cần kiểm tra concurrency, tạo nhiều message có business key riêng và dùng barrier/latch để đồng bộ thời điểm bắt đầu. Không dùng `sleep` để hy vọng hai consumer chạy cùng lúc; đồng bộ hóa bằng tín hiệu có thể quan sát giúp test ổn định hơn.

## 13. Test double, mock broker và broker thật

Không phải mọi test đều cần khởi động broker thật. Chọn công cụ theo mục tiêu:

| Cách kiểm thử | Phù hợp để xác minh | Không đủ để chứng minh |
|---|---|---|
| Stub/mock publisher trong unit test | Service tạo đúng event object và gọi publisher với metadata đúng | Broker nhận, lưu hoặc giao message thực tế |
| Fake queue/in-memory channel | Logic consumer với message đã biết và trạng thái đơn giản | Delivery semantics, persistence, partition, ack và network của broker |
| Mock broker/service virtualization | Client protocol, mapping, error handling và scenario được mô hình hóa | Toàn bộ behavior của broker thật nếu không được mô phỏng |
| Broker thật trong container/test environment | Serialization, publish/consume, ack, routing, persistence và một phần concurrency behavior | Hành vi production ở quy mô lớn hoặc cấu hình hạ tầng khác |
| Broker/provider ở môi trường tích hợp | Kết nối, auth, policy, quota và phối hợp với hệ thống thật | Mọi failure mode hoặc toàn bộ khả năng chịu tải production |

Một suite thường dùng mock/fake cho logic và broker thật cho integration test. Nếu broker là thành phần cốt lõi hoặc test cần xác minh ack, redelivery, partition hay transaction, phải có test với broker implementation phù hợp.

## 14. Kiểm thử với broker thật trong môi trường test

Broker có thể được khởi chạy bằng container hoặc môi trường integration dùng chung đã cô lập. Test cần kiểm soát version, cấu hình và lifecycle của broker.

Các điểm chuẩn bị:

- Broker version và protocol compatibility được cố định.
- Topic/queue, exchange, binding, subscription hoặc consumer group được tạo riêng.
- Credential và quyền chỉ cho phép thao tác trong namespace test.
- Consumer readiness được xác nhận trước khi gửi message.
- Offset/ack state bắt đầu ở vị trí xác định.
- Retention, visibility timeout, prefetch và retry policy được cấu hình theo mục tiêu test.
- Clock, timezone và timestamp behavior được hiểu rõ.
- Cleanup dừng consumer và xóa topic/queue hoặc resource thuộc run.

Không nên để nhiều test dùng chung một queue với cùng consumer group nếu chúng cần nhận cùng một message độc lập. Trong một consumer group, message thường được phân phối giữa các consumer; mỗi test có thể chỉ nhận một phần message. Dùng group/queue riêng cho test hoặc thiết kế rõ test nào đang kiểm tra phân phối tải.

## 15. Kiểm tra acknowledgement và commit

Acknowledgement là tín hiệu cho broker biết message đã được xử lý theo cơ chế tương ứng. Cách xác nhận khác nhau giữa broker:

- Một số queue broker dùng ack/nack/reject cho từng delivery.
- Một số log broker dùng offset commit theo partition.
- Một số hệ thống hỗ trợ transaction giữa consume và produce trong phạm vi broker.

Test cần xác định thời điểm xác nhận:

- Ack trước khi xử lý xong có thể làm mất message nếu consumer crash sau đó.
- Ack sau khi side effect hoàn tất có thể dẫn tới giao lại nếu consumer crash trước khi ack; consumer cần idempotent.
- Commit offset quá sớm có thể bỏ qua message chưa xử lý.
- Commit theo batch có thể làm các message trước đó được xem là hoàn tất cùng lúc, tùy broker và client.

Không áp dụng cùng một giả định ack cho mọi công nghệ. Test phải dựa trên client library và broker semantics đang dùng, đồng thời mô phỏng crash ở ranh giới xử lý/ack nếu rủi ro đáng kể.

## 16. Kiểm thử lỗi và poison message

Message không hợp lệ có thể làm consumer crash liên tục hoặc giữ partition/queue không tiến triển. Cần xác định chính sách đối với schema không hỗ trợ, field thiếu, dữ liệu quá lớn hoặc business rule không thỏa.

Các test hữu ích:

- Thiếu field bắt buộc hoặc sai kiểu dữ liệu.
- Schema version mới hơn consumer hỗ trợ.
- Payload không parse được hoặc encoding sai.
- Message vượt giới hạn kích thước.
- Reference tới entity không tồn tại.
- Business state không cho phép chuyển đổi.
- Dependency ngoài trả lỗi tạm thời và sau đó hồi phục.

Expected result có thể là reject, chuyển DLQ, log lỗi có correlation ID hoặc ghi trạng thái xử lý thất bại. Không nên chỉ kiểm tra consumer không crash; cần xác minh message không bị xử lý vô hạn và các message hợp lệ khác vẫn tiếp tục được xử lý theo semantics broker.

## 17. Schema evolution và tương thích event

Event thường được lưu hoặc truyền lâu hơn vòng đời một phiên bản service. Producer và consumer có thể được deploy ở thời điểm khác nhau, nên schema cần có quy tắc tương thích.

Test nên kiểm tra:

- Field mới có default hoặc optional theo quy tắc không?
- Consumer cũ có bỏ qua field chưa biết một cách an toàn không?
- Field bị xóa/đổi kiểu có phá consumer đang triển khai không?
- Schema version được gắn và validate như thế nào?
- Event replay từ dữ liệu cũ có còn được consumer mới xử lý không?
- Consumer xử lý event version không hỗ trợ theo cách nào?

Không dùng một fixture event duy nhất làm đại diện cho mọi version. Lưu payload mẫu theo version, gắn schema/contract version và chạy compatibility test khi producer hoặc consumer thay đổi.

## 18. Correlation ID, trace và bằng chứng xuyên suốt

Một luồng bất đồng bộ có thể đi qua nhiều process và mất vài giây hoặc lâu hơn. Bằng chứng phải liên kết được request ban đầu với message và consumer result.

Metadata hữu ích:

- `run_id`: test run hoặc pipeline job.
- `test_id`: test case tạo message.
- `correlation_id`: liên kết các message/operation cùng một luồng nghiệp vụ.
- `message_id`/`event_id`: định danh message cụ thể.
- `causation_id`: message hoặc command gây ra event hiện tại nếu mô hình có hỗ trợ.
- `aggregate_id` và `aggregate_version`: entity và version của trạng thái nghiệp vụ.
- `trace_id`/span context: liên kết trace giữa producer, broker và consumer.
- `consumer_name`, attempt/retry count, partition/offset hoặc delivery tag tùy broker.

Khi một test timeout, cần có đủ metadata để tìm message đã publish chưa, consumer đã nhận chưa, xử lý fail ở đâu và ack/commit đã xảy ra chưa. Không log payload nhạy cảm, credential, token hoặc dữ liệu cá nhân thật. Có thể lưu payload đã redact hoặc hash các trường không cần hiển thị.

## 19. Phân tích test bất đồng bộ thất bại

Khi test không đạt expected result, phân loại theo giai đoạn thay vì kết luận ngay consumer lỗi:

| Quan sát | Hướng điều tra |
|---|---|
| API trả lỗi trước khi event được tạo | Request validation, transaction, producer hoặc outbox setup. |
| API trả thành công nhưng không có outbox record | Transaction boundary, event condition hoặc lỗi ghi outbox. |
| Outbox có record nhưng broker không nhận message | Publisher, connection, routing, credential hoặc retry. |
| Broker có message nhưng consumer không nhận | Subscription/binding, consumer group, offset, filter hoặc readiness. |
| Consumer nhận nhưng không tạo trạng thái cuối | Payload/schema, business validation, dependency hoặc exception. |
| Message bị giao lại nhiều lần | Ack/commit timing, crash, timeout, retry hoặc consumer chưa idempotent. |
| Message vào DLQ | Retry policy, poison message, schema incompatibility hoặc lỗi vĩnh viễn. |
| Trạng thái cuối đúng nhưng test vẫn timeout | Polling query, replica lag, sai correlation ID hoặc điều kiện assertion quá chặt. |
| Test chỉ fail khi chạy song song | Queue/group dùng chung, dữ liệu trùng, consumer cạnh tranh hoặc cleanup chéo. |

Thu thập timestamp ở các mốc: request, outbox commit, publish, broker receive, consumer start, processing complete và ack/commit. So sánh độ trễ từng đoạn giúp xác định bottleneck và tránh tăng timeout một cách mù quáng.

## 20. Thiết kế timeout và retry trong test

Timeout của test và retry của ứng dụng là hai khái niệm khác nhau:

- **Application retry** là hành vi sản phẩm khi dependency hoặc xử lý nền gặp lỗi.
- **Test polling timeout** là giới hạn chờ để test quan sát điều kiện cuối.
- **Test retry/rerun** là việc framework chạy lại test sau khi test thất bại; không nên dùng để che lỗi bất đồng bộ.

Đặt timeout theo hợp đồng và môi trường. Nếu hệ thống có SLO xử lý event trong một khoảng thời gian, test có thể kiểm tra percentile hoặc ngưỡng phù hợp với mục tiêu. Nếu test integration trên CI chậm hơn local, hãy đo phân phối thời gian thực tế và phân biệt môi trường quá tải với lỗi chức năng.

Không retry assertion fail ngay lập tức nhiều lần nếu điều đó tạo side effect mới. Với test gửi command, dùng idempotency key hoặc tạo dữ liệu mới theo attempt. Khi test timeout, ghi trạng thái cuối và giữ bằng chứng trước khi cleanup.

## 21. Cleanup queue, consumer và dữ liệu test

Queue/topic dùng chung có thể giữ message của run cũ và làm test sau nhận nhầm. Cleanup phải dựa trên namespace và owner, không xóa toàn bộ queue dùng chung nếu còn worker khác hoạt động.

Trình tự gợi ý:

1. Ngừng phát message mới cho test.
2. Chờ consumer hoàn tất hoặc dừng theo timeout được quy định.
3. Thu log, trace, offset/delivery metadata và trạng thái DLQ.
4. Xác nhận không còn consumer instance thuộc run.
5. Drain hoặc xóa queue/topic/subscription riêng của run nếu được phép.
6. Xóa dữ liệu database/outbox và side effect thuộc test.
7. Xác minh resource inventory và ghi trạng thái cleanup.

Với broker dùng topic/partition chung, có thể không xóa topic sau mỗi test. Khi đó dùng consumer group, offset, correlation ID và retention/cleanup policy riêng để cô lập. Không reset offset của group dùng chung đang phục vụ test khác.

## 22. Ví dụ xuyên suốt: kiểm tra OrderPlaced và inventory reservation

Giả sử API tạo đơn ghi dữ liệu và phát `OrderPlaced`; inventory consumer tạo reservation bất đồng bộ.

**Precondition**

- Có tenant và database namespace riêng cho test.
- Topic/queue hoặc consumer group test đã sẵn sàng.
- Consumer đang chạy với version đã biết.
- Có correlation ID duy nhất cho test.
- Sản phẩm có tồn kho đủ theo fixture.

**Thực thi**

1. Gửi `POST /orders` với correlation ID và dữ liệu sản phẩm xác định.
2. Xác minh response theo API contract; không giả định reservation đã hoàn tất nếu response chỉ xác nhận nhận request.
3. Xác minh outbox record hoặc message được publish có `order_id`, `event_id`, version và correlation ID đúng.
4. Poll trạng thái reservation theo `order_id` và correlation ID với timeout hữu hạn.
5. Xác minh số lượng reserved đúng, available stock được cập nhật theo quy tắc và không có reservation trùng.
6. Gửi lại cùng message ID trong test idempotency riêng; xác minh side effect không nhân đôi.
7. Thu log/trace và message metadata.
8. Dừng consumer, cleanup queue/group và dữ liệu của test.

**Các biến thể cần có**

- Consumer xử lý thành công.
- Message bị giao lại sau khi consumer xử lý nhưng trước ack.
- Dependency tồn kho timeout rồi hồi phục.
- Payload sai schema được chuyển DLQ theo chính sách.
- Event cũ đến sau event mới và không ghi đè trạng thái mới hơn.
- Consumer không sẵn sàng khi producer publish; hệ thống xử lý theo durability/retry contract.

Ví dụ này kiểm tra cả producer, broker và consumer. Nếu chỉ dùng mock publisher, test có thể xác minh OrderService tạo event đúng nhưng không xác minh consumer hoặc broker. Cần chia thành các test có phạm vi rõ và có ít nhất một integration test với broker phù hợp.

## 23. Những anti-pattern cần tránh

- **Dùng sleep cố định để chờ consumer:** tạo test chậm và flaky khi thời gian xử lý biến động.
- **Chỉ kiểm tra HTTP response:** bỏ sót event không được publish hoặc consumer không hoàn tất.
- **Đọc message không lọc correlation ID:** có thể nhận message của test run khác.
- **Giả định message chỉ giao một lần:** consumer có thể nhận lại theo delivery semantics.
- **Không kiểm tra idempotency:** duplicate message tạo bản ghi hoặc side effect trùng.
- **Cho rằng broker exactly-once bảo đảm side effect ngoài broker:** email/payment/API call vẫn có thể lặp.
- **Không kiểm tra ack/offset:** message có thể mất hoặc bị giao lại ngoài ý muốn.
- **Giả định thứ tự toàn cục:** các partition/queue/consumer khác nhau có thể xử lý song song.
- **Retry mọi exception:** lỗi nghiệp vụ hoặc poison message có thể bị retry vô hạn.
- **Không kiểm tra DLQ:** message lỗi bị giữ lại mà không có bằng chứng hoặc quy trình xử lý.
- **Dùng chung queue/group giữa test độc lập:** test cạnh tranh message và ảnh hưởng offset của nhau.
- **Cleanup trước khi thu bằng chứng:** mất message hoặc log cần cho điều tra.
- **Rerun test để che lỗi bất đồng bộ:** có thể tạo thêm request/message và làm dữ liệu sai lệch.
- **Không version hóa event fixture:** test cũ không còn đại diện cho schema hiện hành.

## 24. Checklist kiểm thử event và xử lý nền

**Hợp đồng và dữ liệu**

- [ ] Xác định event/command, producer, broker, destination và consumer.
- [ ] Expected result, schema version và delivery semantics đã rõ.
- [ ] Message có ID, correlation ID và business key phù hợp.
- [ ] Test data và namespace riêng theo run/worker.

**Producer và broker**

- [ ] Producer phát đúng loại message, payload, routing key và metadata.
- [ ] Transaction/outbox behavior được kiểm tra nếu có.
- [ ] Broker version, topic/queue, subscription và quyền đã sẵn sàng.
- [ ] Ack/offset, retention, partition và ordering được hiểu theo broker thực tế.

**Consumer và tính nhất quán**

- [ ] Consumer tạo đúng trạng thái và side effect.
- [ ] Duplicate message được xử lý idempotent.
- [ ] Retry/backoff và phân loại transient/permanent error đúng.
- [ ] Poison message được xử lý; DLQ có bằng chứng và chính sách replay.
- [ ] Eventual consistency được kiểm tra bằng polling có timeout hữu hạn.
- [ ] Ordering và concurrency được kiểm tra ở đúng phạm vi bảo đảm.

**Bằng chứng và cleanup**

- [ ] Lưu run/test/correlation/message/trace ID và timestamp các mốc.
- [ ] Report phân biệt producer failure, broker failure, consumer failure và timeout quan sát.
- [ ] Log/payload được redact secret và dữ liệu nhạy cảm.
- [ ] Thu bằng chứng trước cleanup.
- [ ] Consumer, subscription, queue và dữ liệu test được dọn theo owner.
- [ ] Có test chạy lặp và song song để phát hiện state leakage/flakiness.

Kiểm thử sự kiện và xử lý nền phải xác minh toàn bộ hợp đồng từ lúc phát message đến trạng thái cuối, đồng thời tính tới delivery lại, duplicate, ordering, retry và eventual consistency. Dùng test double để kiểm tra logic nhanh, broker thật để xác minh semantics cần thiết, polling có timeout để chờ kết quả và correlation metadata để truy vết. Khi test data, consumer và queue được cô lập theo run, kết quả sẽ ổn định và có thể phân tích khi chạy trong CI/CD.
