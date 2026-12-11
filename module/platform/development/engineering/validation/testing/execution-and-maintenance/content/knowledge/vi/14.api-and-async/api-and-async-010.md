# Dọn message, subscription và dữ liệu tồn dư giữa các test

Test bất đồng bộ thường tạo ra nhiều trạng thái tồn tại lâu hơn một test method: message trong queue hoặc topic, consumer offset, subscription tới event stream, callback webhook, bản ghi database, cache key, file tạm và resource được tạo qua API. Nếu lần chạy sau nhìn thấy những trạng thái này, test có thể đọc nhầm message, nhận event cũ, kiểm tra sai dữ liệu hoặc bị ảnh hưởng bởi thao tác cleanup của test khác.

Muốn test có thể chạy lặp lại và song song, mỗi lần chạy cần xác định rõ tài nguyên nào thuộc về nó, subscription nào đang hoạt động và trạng thái nào cần được dọn. Cleanup phải có phạm vi cụ thể, có giới hạn thời gian và có thể chạy an toàn nhiều lần. Khi test thất bại, nhóm cần lưu message, offset, event và trạng thái dữ liệu liên quan trước khi xóa chúng.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, quản lý message, subscription và dữ liệu tồn dư là một phần của vận hành test suite. Bài học này trình bày cách cô lập dữ liệu bất đồng bộ, đóng consumer/subscription, xóa dữ liệu do test sở hữu và điều tra khi cleanup không hoàn tất.

## 1. Vì sao trạng thái tồn dư làm test không ổn định?

Một test có thể gửi command, nhận HTTP 202, rồi chờ worker xử lý message. Sau khi assertion hoàn tất, message hoặc dữ liệu liên quan vẫn có thể tồn tại trong hệ thống. Nếu test tiếp theo dùng cùng queue, topic, subscription hoặc account, nó có thể quan sát trạng thái do test trước tạo ra.

Các triệu chứng thường gặp:

- Test nhận một message cũ và cho rằng đó là kết quả của request hiện tại.
- Consumer group dùng chung làm các test cạnh tranh partition hoặc chia sẻ offset.
- Subscription cũ tiếp tục nhận event và ghi vào bộ nhớ hoặc file của test đã kết thúc.
- Message được xử lý hai lần vì broker giao lại sau khi consumer chưa xác nhận.
- Cache còn key từ lần chạy trước khiến API trả về dữ liệu cũ.
- Database record hoặc object storage file còn sót làm external reference bị trùng.
- Cleanup xóa queue hoặc dữ liệu dùng chung, ảnh hưởng test đang chạy ở worker khác.

Một lần test xanh không chứng minh môi trường đã sạch. Cần xác minh cleanup và lưu lại tài nguyên còn sót nếu có.

## 2. Phân loại trạng thái cần quản lý

Trước khi thiết kế cleanup, hãy xác định từng loại trạng thái và cách hệ thống lưu nó.

| Loại trạng thái | Ví dụ | Cần quản lý |
|---|---|---|
| Message | Kafka record, RabbitMQ message, JMS message | Topic/queue, message ID, correlation ID, retention |
| Consumer progress | Offset, acknowledgement, delivery tag | Consumer group, partition, commit/ack state |
| Subscription | Durable topic subscription, webhook, SSE/WebSocket | Subscription ID, callback, owner, expiry |
| Database data | Order, customer, audit/test row | Primary key, namespace, quan hệ dữ liệu |
| Cache | Redis key, cache entry | Key prefix, TTL, namespace |
| File/object | Upload, report, object storage key | Path/key, owner, retention |
| Async operation | Job, workflow, operation ID | Trạng thái terminal, retry, resource liên quan |
| External resource | Test account, tenant, sandbox object | Resource ID, quyền sở hữu, cleanup API |

Mỗi trạng thái cần có định danh để liên kết với test run. Không dựa vào tên hiển thị hoặc timestamp đơn lẻ để quyết định dữ liệu nào được phép xóa.

## 3. Xác định owner và namespace cho mỗi test run

Mỗi test run cần một run ID duy nhất. Khi chạy song song, thêm worker ID, test ID và attempt để tạo namespace chi tiết.

Ví dụ:

~~~text
run_id       = RUN-2026-120
worker_id    = worker-03
test_id      = TC-PAYMENT-021
attempt      = 01
correlation  = RUN-2026-120-TC-PAYMENT-021-A01
queue_name   = qa.RUN-2026-120.worker-03
cache_prefix = qa:RUN-2026-120:worker-03:
data_prefix  = qa-RUN-2026-120-worker-03
~~~

Namespace cần được tạo theo giới hạn mà hệ thống cho phép. Một số broker giới hạn ký tự hoặc độ dài tên queue/topic; có thể rút gọn ID hoặc dùng hash ổn định, nhưng phải giữ mapping trong metadata của run.

Với mỗi tài nguyên, ghi lại:

- Owner: run, worker hay test.
- Resource ID hoặc tên đã tạo.
- Thời điểm tạo và TTL nếu có.
- Cách thu thập diagnostics.
- Cách đóng hoặc xóa.
- Trạng thái cleanup và lỗi nếu có.

Test chỉ được xóa tài nguyên thuộc namespace nó sở hữu. Một queue hoặc cache dùng chung của nhiều nhóm cần owner ở cấp môi trường; fixture của test không được tự ý purge toàn bộ.

## 4. Chọn chiến lược cô lập message

Có ba chiến lược thường dùng. Chọn theo khả năng tạo tài nguyên và đặc tính broker.

| Chiến lược | Cách làm | Phù hợp khi |
|---|---|---|
| Resource riêng theo run | Tạo topic/queue riêng cho mỗi run hoặc worker | Broker cho phép tạo và xóa tài nguyên động |
| Namespace theo routing key | Dùng exchange/routing key hoặc partition convention riêng | Broker hỗ trợ routing và quyền quản lý phù hợp |
| Broker/topic dùng chung với correlation filter | Mỗi run có consumer identity riêng và chỉ nhận message đúng correlation ID | Không thể tạo topic/queue riêng |

Tài nguyên riêng giúp cleanup có phạm vi rõ và giảm nguy cơ đọc nhầm message. Với broker dùng chung, test cần lọc message theo correlation ID hoặc business key. Không nên dựa vào payload gần giống hoặc thời gian nhận để nhận diện message.

Một chiến lược cô lập cần được áp dụng thống nhất ở producer, consumer, test data và diagnostics. Nếu producer không truyền correlation ID, consumer khó phân biệt message của run hiện tại với message tồn dư.

## 5. Kafka: consumer group riêng không cô lập topic data

Trong Kafka, consumer group quản lý tiến độ đọc bằng offset. Mỗi group có offset riêng cho partition, nhưng các group vẫn đọc cùng các record trong topic. Vì vậy, group ID riêng không có nghĩa topic đã được cô lập.

Có hai cách tổ chức phổ biến:

- Tạo topic riêng theo run/worker nếu quyền và chi phí vận hành cho phép. Khi đó record và offset đều nằm trong phạm vi tài nguyên test.
- Dùng topic chung nhưng tạo consumer group riêng cho run, gắn correlation ID vào record và lọc message theo ID đó.

Khi dùng topic chung, cần chú ý:

1. Group ID phải đủ duy nhất để không chia sẻ offset ngoài ý muốn.
2. Consumer cần được assign partition và thiết lập vị trí đọc trước khi test phát command nếu dùng chế độ đọc message mới.
3. Nếu dùng offset reset về earliest, consumer có thể đọc lại record còn retention; phải lọc correlation ID và không coi record cũ là kết quả của test.
4. Không commit offset hoặc xác nhận message trước khi test đã lưu bằng chứng cần thiết, nếu mục tiêu là có thể điều tra delivery lại.
5. Không tạo vô hạn consumer group mà không có chính sách retention/cleanup cho metadata offset.

Ví dụ cấu hình consumer minh họa:

~~~java
Properties properties = new Properties();
properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
properties.put(ConsumerConfig.GROUP_ID_CONFIG, "it-" + runId + "-" + workerId);
properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "latest");
~~~

Với auto.offset.reset là latest, test phải hoàn tất subscription và xác nhận partition assignment trước khi producer gửi command. Nếu command được gửi trước khi consumer sẵn sàng, consumer có thể bắt đầu đọc sau vị trí record vừa được tạo và bỏ lỡ event. Một lựa chọn dễ kiểm soát hơn là topic riêng theo run, nếu môi trường hỗ trợ.

Không xóa hoặc truncate topic dùng chung để làm sạch một test. Điều đó ảnh hưởng consumer và test khác, đồng thời phá hủy bằng chứng.

## 6. RabbitMQ: queue riêng và binding có phạm vi

Với RabbitMQ, một test có thể tạo queue riêng cho run hoặc worker rồi bind vào exchange bằng routing key dành cho test. Khi test hoàn tất, consumer được đóng trước, sau đó queue và binding do test tạo mới được xóa.

Có thể dùng queue exclusive hoặc auto-delete khi vòng đời kết nối phù hợp. Tuy nhiên, cần hiểu rõ semantics của broker: exclusive queue gắn với connection tạo nó; auto-delete thường phụ thuộc việc consumer đã từng đăng ký rồi hủy. Không dùng các cờ này thay cho việc ghi nhận resource owner và xác minh cleanup.

Nếu dùng queue dùng chung:

- Không purge queue nếu queue còn chứa message của hệ thống hoặc test khác.
- Dùng routing key hoặc correlation ID theo run.
- Consumer lọc message theo định danh đã biết.
- Xác minh consumer chỉ ack message thuộc phạm vi xử lý của nó.
- Không xóa binding dùng chung.

Purge chỉ phù hợp với queue riêng do test sở hữu, sau khi đã thu thập message và trạng thái cần thiết. Nếu cần giữ message thất bại, lưu payload đã làm sạch và metadata trước khi purge hoặc delete.

## 7. Subscription có vòng đời riêng

Subscription là đăng ký nhận event từ một nguồn. Nó có thể tồn tại độc lập với test method, connection hoặc process tùy công nghệ.

Ví dụ:

- Durable subscription của JMS hoặc broker hỗ trợ topic subscription.
- Webhook subscription được tạo qua API.
- SSE hoặc WebSocket connection.
- Event stream subscription trong hệ thống cloud.
- Listener hoặc callback được đăng ký trong test harness.

Khi tạo subscription, lưu subscription ID, owner, filter, endpoint callback, thời điểm tạo và cách unsubscribe. Không chỉ lưu object connection trong bộ nhớ; nếu runner chết, subscription từ xa có thể vẫn tồn tại.

Với subscription bền vững, cần xác định chính sách xóa hoặc tái sử dụng. Một durable subscription cũ có thể giữ message chưa đọc và giao lại ở lần chạy sau. Tên client/subscription cố định giữa các test dễ làm state cũ bị tái sử dụng ngoài ý muốn.

## 8. Đăng ký consumer trước khi phát command

Một race condition thường gặp là test gửi command trước, rồi mới khởi động consumer chờ kết quả. Nếu worker xử lý nhanh, event có thể được phát trước khi consumer subscribe.

Trình tự an toàn:

1. Tạo queue/subscription hoặc consumer.
2. Đợi broker xác nhận consumer đã sẵn sàng hoặc partition assignment hoàn tất.
3. Ghi subscription ID và correlation ID vào execution metadata.
4. Gửi command với correlation ID tương ứng.
5. Chờ message/event trong timeout đã cấu hình.
6. Xác minh payload và trạng thái nghiệp vụ.
7. Thu thập bằng chứng nếu test thất bại.
8. Đóng consumer/subscription và cleanup tài nguyên sở hữu.

Không chỉ kiểm tra constructor consumer đã trả về. Một số client hoàn tất subscribe bất đồng bộ; cần chờ callback hoặc trạng thái assignment thực tế trước khi phát command.

## 9. Lọc message bằng correlation ID và business key

Correlation ID liên kết request với message và log. Business key liên kết message với thực thể nghiệp vụ, ví dụ order ID hoặc payment ID. Hai giá trị này có mục đích khác nhau và có thể cùng xuất hiện trong metadata.

Một bộ lọc test nên xác minh:

- Correlation ID đúng execution hiện tại.
- Event type đúng với hành động test.
- Resource ID khớp record được tạo.
- Event version/schema tương thích.
- Message chưa được dùng làm kết quả của một assertion khác, trừ khi test đang kiểm tra fan-out.
- Duplicate được xử lý theo hợp đồng nghiệp vụ.

Không chỉ kiểm tra correlation ID nếu nhiều event trong cùng một luồng có cùng ID. Ví dụ một order có thể phát OrderCreated, InventoryReserved và OrderConfirmed. Test cần xác định loại event và trạng thái mong đợi.

Nếu dùng topic chung, consumer có thể đọc qua record không thuộc run. Hãy phân biệt rõ hành động bỏ qua message ngoài phạm vi với hành động ack/commit offset. Chỉ commit offset theo chính sách consumer group của test; không làm thay đổi tiến độ của group dùng chung.

## 10. Acknowledgement và offset commit ảnh hưởng bằng chứng

Broker có thể giao lại message khi consumer chưa xác nhận, hoặc đánh dấu message đã xử lý trước khi assertion hoàn tất nếu dùng auto-ack/auto-commit. Điều này ảnh hưởng khả năng điều tra khi test fail.

- **Manual acknowledgement:** test xác nhận message sau khi đã kiểm tra hoặc lưu bằng chứng theo mục tiêu.
- **Auto acknowledgement:** đơn giản nhưng có thể làm message biến mất khỏi luồng xử lý trước khi test hoàn thành assertion.
- **Offset commit:** ghi nhận vị trí đọc của consumer group; commit sớm có thể làm lần chạy điều tra sau không đọc lại được record qua group đó.
- **At-least-once delivery:** có thể nhận duplicate; test cần deduplicate theo event ID hoặc business key.
- **Exactly-once processing:** là bảo đảm ở phạm vi cụ thể của broker/transaction, không nên suy ra rằng test chỉ nhìn thấy một message duy nhất.

Không giữ message chưa ack vô thời hạn khi test treo. Đặt timeout cho consumer, đóng connection đúng cách và lưu delivery metadata. Nếu test thất bại, gói diagnostics cần có message ID, partition/offset hoặc delivery tag và trạng thái ack/commit đã quan sát.

## 11. Chờ message với deadline hữu hạn

Test không nên dùng sleep cố định rồi giả định message đã đến. Dùng poll hoặc await có deadline, khoảng chờ hợp lý và lưu trạng thái cuối khi timeout.

Ví dụ Java mang tính khái niệm:

~~~java
Instant deadline = Instant.now().plus(timeout);
long delayMs = 100;

while (Instant.now().isBefore(deadline)) {
    long remainingMs = Duration.between(Instant.now(), deadline).toMillis();
    if (remainingMs <= 0) {
        break;
    }

    Message message = consumer.poll(Duration.ofMillis(
        Math.min(remainingMs, 1000)
    ));

    if (message != null
            && expectedCorrelationId.equals(message.correlationId())
            && expectedEventType.equals(message.type())) {
        return message;
    }

    long waitRemainingMs = Duration.between(Instant.now(), deadline).toMillis();
    if (waitRemainingMs > 0) {
        Thread.sleep(Math.min(delayMs, waitRemainingMs));
    }
    delayMs = Math.min(delayMs * 2, 1000);
}

throw new AssertionError("Expected event was not received before deadline");
~~~

Đây là pseudocode; API poll, timeout và thread-safety phụ thuộc thư viện broker. Với Kafka, poll thường là thao tác cần gọi định kỳ để duy trì consumer membership; không chặn thread quá lâu giữa các lần poll nếu max.poll.interval.ms có thể bị vượt. Cấu hình timeout của poll và giới hạn tổng phải được phối hợp.

Khi timeout, lưu correlation ID, topic/queue, subscription state, consumer assignment, offset hoặc delivery state, thời gian bắt đầu/kết thúc và số message đã đọc. Điều đó giúp phân biệt message không được phát với message bị filter nhầm hoặc consumer chưa sẵn sàng.

## 12. Xử lý duplicate và event đến sai thứ tự

Hệ thống bất đồng bộ thường có thể giao message trùng hoặc event đến theo thứ tự khác với kỳ vọng của test. Không giả định thứ tự xử lý bằng thứ tự gửi, trừ khi broker và hợp đồng hệ thống bảo đảm điều đó trong đúng phạm vi partition hoặc key.

Để assertion ổn định:

- Dùng event ID để nhận diện duplicate.
- Dùng aggregate/resource ID để nhóm event của cùng đối tượng.
- Kiểm tra version hoặc sequence number nếu domain cung cấp.
- Chờ trạng thái terminal thay vì yêu cầu một khoảng sleep cố định.
- Xác định rõ event nào là kết quả cuối cùng.
- Không coi duplicate là lỗi nếu hợp đồng consumer yêu cầu idempotent processing.

Nếu test cần xác minh thứ tự, tạo điều kiện rõ ràng trong fixture và chỉ kiểm tra thứ tự mà hệ thống cam kết. Ví dụ Kafka bảo toàn thứ tự trong một partition, nhưng không đảm bảo thứ tự toàn cục giữa nhiều partition.

## 13. Đóng consumer và subscription đúng cách

Teardown cần dừng việc nhận message trước khi xóa queue, topic, subscription hoặc dữ liệu mà consumer còn sử dụng.

Một trình tự thường dùng:

1. Ngừng gửi command mới từ test.
2. Chờ operation đang chạy đạt trạng thái terminal hoặc hết thời gian chờ.
3. Thu thập diagnostics nếu test thất bại.
4. Dừng poll/listener và chờ callback đang xử lý kết thúc.
5. Commit/ack theo semantics đã chọn.
6. Unsubscribe hoặc xóa durable subscription do test sở hữu.
7. Đóng consumer, session và connection.
8. Xóa queue/binding/topic riêng nếu chính sách cho phép.
9. Xác minh tài nguyên đã được giải phóng.

Thứ tự cụ thể phụ thuộc broker. Với queue riêng, cần đảm bảo consumer không còn giữ delivery trước khi xóa queue. Với subscription từ xa, gọi API unsubscribe và xác minh trạng thái đã chuyển sang inactive/deleted nếu API cung cấp.

Không chỉ gọi close trên client rồi giả định server đã xóa durable subscription. Connection đóng có thể chỉ giải phóng kết nối, còn subscription bền vững tiếp tục tồn tại.

## 14. Dùng fixture để sở hữu vòng đời message resource

Đưa setup và cleanup vào fixture hoặc resource scope dùng chung giúp mọi test tuân thủ cùng quy tắc. Fixture cần ghi nhận resource ID ngay sau khi tạo thành công và đăng ký cleanup từng bước.

Ví dụ cấu trúc Java khái niệm:

~~~java
final class MessageTestScope implements AutoCloseable {
    private final MessageAdmin admin;
    private final MessageConsumer consumer;
    private final String queueName;
    private boolean closed;

    MessageTestScope(
            MessageAdmin admin,
            MessageConsumer consumer,
            String queueName) {
        this.admin = admin;
        this.consumer = consumer;
        this.queueName = queueName;
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }
        RuntimeException firstFailure = null;
        try {
            consumer.stopReceiving();
        } catch (RuntimeException failure) {
            firstFailure = failure;
        }

        try {
            consumer.close();
        } catch (RuntimeException failure) {
            if (firstFailure == null) {
                firstFailure = failure;
            } else {
                firstFailure.addSuppressed(failure);
            }
        }

        try {
            admin.deleteQueueIfOwned(queueName);
        } catch (RuntimeException failure) {
            if (firstFailure == null) {
                firstFailure = failure;
            } else {
                firstFailure.addSuppressed(failure);
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
        closed = true;
    }
}
~~~

Các interface MessageAdmin và MessageConsumer đại diện cho adapter của dự án. Ví dụ minh họa cleanup idempotent và tiếp tục đóng các tài nguyên sau khi một bước thất bại. Trong triển khai thật, cần thêm timeout cho stop/close/delete và lưu resource ID còn sót để janitor xử lý.

Nếu test đã thất bại, framework cần giữ assertion/test failure làm lỗi chính và ghi teardown failure như lỗi phụ. Nếu test thành công nhưng cleanup thất bại, run cần được đánh dấu có lỗi vận hành thay vì báo xanh hoàn toàn.

## 15. Dọn message tồn dư mà không phá dữ liệu dùng chung

Cách dọn message phụ thuộc owner và kiến trúc broker:

- Với queue riêng của run: thu thập message cần giữ, dừng consumer, rồi purge hoặc delete queue theo chính sách.
- Với topic riêng của run: lưu diagnostics cần thiết, đóng consumer, sau đó xóa topic nếu broker và quyền cho phép.
- Với topic dùng chung: không truncate hoặc delete topic; lọc theo correlation ID và để retention của broker quản lý record.
- Với queue dùng chung: không purge toàn queue; chỉ ack message thuộc consumer và luồng xử lý được phép.
- Với dead-letter queue dùng chung: không xóa message chỉ để làm test sạch; phân loại và giữ lại bằng chứng theo owner.

Purge queue thường xóa toàn bộ message đang chờ trong queue, không chọn riêng message của một test. Chỉ purge queue test riêng mà run sở hữu. Nếu một test thất bại và message là bằng chứng, hãy lưu payload đã redact, header, ID và metadata trước khi purge.

Không dùng thao tác reset broker toàn cục trong teardown của test. Reset toàn cục chỉ phù hợp với môi trường ephemeral được tạo riêng cho run và có owner chịu trách nhiệm.

## 16. Durable subscription và subscription cũ

Durable subscription được thiết kế để tiếp tục nhận message khi subscriber tạm thời offline. Đây là hành vi hữu ích trong ứng dụng thật nhưng có thể gây nhiễm giữa test nếu tên subscription được tái sử dụng.

Các nguyên tắc:

1. Dùng client ID và subscription name có namespace theo run/test nếu broker yêu cầu.
2. Ghi nhận subscription ID từ lúc tạo.
3. Xác định rõ subscription là durable hay non-durable.
4. Unsubscribe durable subscription bằng thao tác quản trị đúng của broker.
5. Kiểm tra message backlog trước khi tái sử dụng subscription.
6. Không xóa subscription do ứng dụng hoặc nhóm khác sở hữu.

Với webhook subscription, cần xóa đăng ký ở server và xác nhận callback không còn được gọi. Đóng HTTP server cục bộ không nhất thiết xóa subscription phía dịch vụ gửi webhook.

## 17. Dọn database record theo namespace

Message thường tạo ra hoặc cập nhật dữ liệu nghiệp vụ. Sau khi test hoàn tất, database có thể còn record customer, order, payment hoặc event outbox.

Các cách dọn phổ biến:

| Phương pháp | Phạm vi | Lưu ý |
|---|---|---|
| Transaction rollback | Một transaction | Chỉ phù hợp khi mọi thao tác nằm trong cùng transaction |
| Delete theo resource ID | Một hoặc vài record | Lưu ID server trả về |
| Delete theo run namespace | Toàn bộ dữ liệu do run tạo | Namespace phải không trùng |
| Drop schema riêng | Một schema test | Chỉ khi schema thuộc run |
| Database instance riêng | Cả instance | Có thể xóa sau khi giữ diagnostics |

Với hệ thống bất đồng bộ, producer và worker có thể dùng transaction khác nhau. Rollback transaction của test client không xóa được side effect đã commit ở worker. Vì vậy, cần xóa theo resource ID hoặc namespace thông qua API/fixture quản lý dữ liệu.

Không chạy câu lệnh xóa rộng trên database dùng chung. Luôn xác định owner, giới hạn điều kiện và ghi số lượng record bị xóa để audit.

## 18. Dọn cache key và state tạm

Cache thường giữ dữ liệu lâu hơn test. Dùng key prefix riêng cho run hoặc worker giúp xóa đúng phạm vi.

Ví dụ:

~~~text
qa:RUN-2026-120:worker-03:order:ord-8841
qa:RUN-2026-120:worker-03:session:sess-901
qa:RUN-2026-120:worker-03:lock:payment-441
~~~

Cleanup nên xóa các key thuộc prefix của run và xác minh không còn key liên quan. Nếu cache hỗ trợ TTL, đặt TTL làm lớp bảo vệ bổ sung. TTL không thay thế cleanup khi test cần đảm bảo trạng thái sạch ngay cho lần chạy kế tiếp.

Không dùng FLUSHDB hoặc FLUSHALL trên cache dùng chung. Những lệnh này có thể xóa dữ liệu của dịch vụ hoặc test khác. Nếu test cần cache trống hoàn toàn, hãy cấp instance/database riêng và xác minh phạm vi trước khi reset.

Với distributed lock, cần giải phóng đúng lock token/owner. Không xóa lock chỉ theo tên nếu lock có thể thuộc process khác.

## 19. Dọn file và object storage

Test upload/download có thể tạo file trong thư mục tạm, bucket hoặc object storage. Dùng prefix riêng và ghi object key vào execution record.

Ví dụ namespace:

~~~text
test-artifacts/RUN-2026-120/worker-03/TC-UPLOAD-008/input.json
test-artifacts/RUN-2026-120/worker-03/TC-UPLOAD-008/result.bin
~~~

Trước khi xóa:

- Lưu file hoặc metadata cần làm bằng chứng.
- Xác minh object thuộc run hiện tại.
- Dùng delete theo key/prefix có giới hạn.
- Chờ trạng thái xóa hoàn tất nếu storage xử lý bất đồng bộ.
- Ghi lại object còn sót nếu quyền xóa bị từ chối.

Không xóa bucket dùng chung. Dùng lifecycle policy hoặc TTL cho object tạm nếu storage hỗ trợ; đặt owner và retention rõ ràng.

## 20. Tránh race condition trong teardown

Một test có thể gọi cleanup trong khi worker vẫn đang xử lý message hoặc phát event tiếp theo. Nếu queue bị xóa quá sớm, lỗi cleanup có thể che khuất lỗi gốc hoặc làm worker retry vô hạn.

Trước khi teardown:

1. Ngừng tạo command mới.
2. Theo dõi operation đang chạy.
3. Chờ trạng thái terminal hoặc deadline.
4. Thu thập message và log còn cần thiết.
5. Dừng consumer/listener.
6. Xóa dữ liệu theo dependency graph.
7. Xác minh không còn callback hoặc worker đang thao tác trên resource.

Nếu không thể chờ worker hoàn tất, đánh dấu run incomplete và giữ resource ID cho job phục hồi. Không xóa dữ liệu trong khi service vẫn có thể ghi lại dữ liệu đó.

## 21. Cleanup phải idempotent, bounded và tiếp tục khi có lỗi

Cleanup idempotent có thể chạy nhiều lần mà không gây hỏng trạng thái. Ví dụ xóa queue đã không tồn tại có thể được coi là hoàn tất nếu broker trả về kết quả xác định; unsubscribe đã bị xóa có thể được xử lý như trạng thái đã đóng.

Mỗi thao tác cần timeout và số lần retry hữu hạn. Lỗi tạm thời có thể được retry với backoff ngắn; lỗi quyền hoặc resource ownership cần được ghi nhận để người có thẩm quyền xử lý.

Một cleanup failure không nên ngăn các tài nguyên khác được giải phóng. Ghi lỗi đầu tiên, gắn các lỗi tiếp theo dưới dạng suppressed hoặc secondary error, rồi tiếp tục. Nếu test đã fail, giữ nguyên lỗi test làm primary failure.

Không bỏ qua exception bằng cách catch rồi không log. Điều đó khiến pipeline báo thành công trong khi resource vẫn tồn tại.

## 22. Xử lý khi runner bị kill hoặc teardown không chạy

Hook teardown không chạy trong mọi trường hợp. Runner có thể mất kết nối, process bị kill cưỡng bức hoặc job bị hủy. Tài nguyên nằm ngoài runner cần cơ chế tự phục hồi:

- Gắn label owner, run ID và created-at vào queue/topic/resource nếu hỗ trợ.
- Đặt TTL hoặc expiration cho subscription và dữ liệu tạm.
- Ghi resource ID vào metadata ngay khi tạo.
- Dùng lease có thời hạn cho tài nguyên độc quyền.
- Có janitor quét tài nguyên hết hạn hoặc không còn run owner.
- Chỉ xóa resource đã xác minh thuộc namespace được quản lý.
- Ghi audit event cho mỗi lần janitor xóa tài nguyên.
- Cảnh báo khi số resource mồ côi hoặc cleanup duration vượt ngưỡng.

Janitor không được xóa resource chỉ dựa trên tên có tiền tố test. Cần kiểm tra label, owner, tuổi, lease và trạng thái run. Nếu run vẫn active, janitor phải bỏ qua.

## 23. Thu thập diagnostics trước khi cleanup

Khi test thất bại, message và subscription có thể là bằng chứng quan trọng. Thu thập trước khi purge, unsubscribe hoặc delete:

- Run ID, test ID, attempt và worker ID.
- Broker, topic/queue, partition, offset hoặc delivery tag.
- Message ID, correlation ID, event type và timestamp.
- Consumer group, subscription ID và assignment state.
- Ack/commit state và số lần redelivery nếu có.
- Payload đã làm sạch hoặc bản tóm tắt payload.
- Queue depth, consumer count, lag hoặc pending message count.
- Database resource ID và trạng thái nghiệp vụ.
- Cleanup action, thời gian, kết quả và resource còn sót.

Không log token, cookie, thông tin cá nhân hoặc payload nhạy cảm nguyên bản. Nếu cần giữ raw message để điều tra, lưu trong vùng hạn chế quyền và theo retention được phê duyệt.

## 24. Phân biệt lỗi test với lỗi cleanup

Một run có thể có nhiều kết quả cùng lúc:

| Test result | Cleanup result | Cách báo cáo |
|---|---|---|
| Pass | Pass | Run hoàn tất |
| Fail | Pass | Giữ test failure và bằng chứng |
| Pass | Fail | Teardown/operations failure; không báo xanh hoàn toàn |
| Fail | Fail | Giữ test failure làm lỗi chính, cleanup failure là lỗi phụ |

Đừng gộp mọi trường hợp thành một trạng thái failed chung mà không ghi nguyên nhân. Test failure cho biết hành vi sản phẩm hoặc môi trường không đạt kỳ vọng; cleanup failure cho biết tài nguyên chưa được giải phóng. Hai vấn đề có thể cần owner khác nhau.

Khi cleanup fail, lưu resource ID và bước thất bại để janitor hoặc operator tiếp tục xử lý. Khi test fail nhưng cleanup pass, giữ nguyên report và artifact để điều tra nguyên nhân ban đầu.

## 25. Kiểm tra môi trường sạch trước khi bắt đầu test

Preflight có thể phát hiện residue từ run cũ trước khi nó ảnh hưởng kết quả:

- Xác minh queue/topic riêng chưa tồn tại hoặc ở trạng thái mong đợi.
- Kiểm tra subscription ID chưa bị tái sử dụng.
- Xác minh namespace database không chứa record từ run khác.
- Kiểm tra cache prefix của run mới chưa được dùng.
- Xác nhận object storage prefix không chứa artifact cũ.
- Kiểm tra operation cũ đã terminal hoặc hết TTL.
- Ghi nhận broker/topic version và cấu hình liên quan.

Nếu phát hiện resource cũ, xác định owner trước khi xóa. Không tự động xóa dữ liệu chỉ vì nó có tên giống test. Có thể resource thuộc một run đang hoạt động hoặc cần giữ làm bằng chứng.

## 26. Theo dõi chỉ số cleanup và residue

Các chỉ số vận hành giúp phát hiện test suite đang để lại trạng thái không sạch:

| Chỉ số | Ý nghĩa |
|---|---|
| Orphan message/resource count | Message hoặc tài nguyên hết hạn không còn owner |
| Subscription leak count | Subscription còn hoạt động sau teardown |
| Queue depth after run | Số message còn lại trong queue test |
| Consumer group residue | Group/offset metadata tồn tại ngoài retention dự kiến |
| Cleanup success rate | Tỷ lệ tài nguyên được đóng hoặc xóa thành công |
| Cleanup duration | Thời gian hoàn tất teardown |
| Redelivery count | Số lần message được giao lại |
| Stale data count | Record/cache/object tồn dư ngoài namespace hợp lệ |

Cần định nghĩa rõ mẫu số và phạm vi. Ví dụ queue depth sau run chỉ có ý nghĩa với queue riêng; với topic dùng chung, record tồn tại là bình thường do retention. Không coi mọi record còn trong topic là residue.

Theo dõi xu hướng theo broker, test suite, worker và build để tìm ra thay đổi gây tăng subscription leak hoặc cleanup timeout.

## 27. Quy trình điều tra khi test nhận message cũ

Khi test nhận message không mong đợi, kiểm tra theo thứ tự:

1. Xác định run ID, test ID, worker ID và correlation ID hiện tại.
2. Xem message ID, event type, business key và timestamp.
3. Kiểm tra consumer group/subscription có bị tái sử dụng không.
4. Với Kafka, kiểm tra topic, partition, offset, group assignment và auto.offset.reset.
5. Với RabbitMQ/JMS, kiểm tra queue binding, durable subscription và acknowledgement state.
6. Xác định message có thuộc run khác hay là duplicate của cùng event.
7. Kiểm tra consumer filter và cách commit/ack.
8. Đối chiếu log producer, broker và consumer.
9. Kiểm tra cleanup của run trước và resource owner.
10. Chỉ xóa hoặc purge sau khi đã lưu bằng chứng và xác định phạm vi sở hữu.

Nếu message không có correlation ID hoặc business key, ghi nhận đó là thiếu sót trong khả năng truy vết. Không suy luận message thuộc test hiện tại chỉ vì nó được nhận gần thời điểm gửi request.

## 28. Những lỗi thường gặp

**Dùng chung queue cho mọi test rồi purge sau mỗi test:** có thể xóa message của worker khác. Tạo queue riêng hoặc lọc theo namespace.

**Nghĩ consumer group riêng nghĩa là topic riêng:** group chỉ tách offset. Dữ liệu record vẫn nằm trong topic chung.

**Tạo consumer sau khi gửi command:** event có thể đến trước subscription. Khởi tạo consumer và xác nhận readiness trước.

**Dùng durable subscription với tên cố định:** backlog từ lần chạy cũ được giao lại. Namespace subscription theo run và unsubscribe đúng cách.

**Bật auto-ack/auto-commit mà không cân nhắc:** message có thể bị xác nhận trước khi assertion hoặc diagnostics hoàn tất. Chọn semantics phù hợp với mục tiêu test.

**Xóa topic dùng chung:** ảnh hưởng consumer khác và mất dữ liệu. Chỉ xóa topic do run sở hữu.

**Chỉ gọi close trên connection:** durable subscription hoặc webhook phía server vẫn còn. Gọi unsubscribe/delete theo API quản trị.

**Dùng FLUSHDB/FLUSHALL trên cache dùng chung:** xóa dữ liệu của dịch vụ khác. Dùng key prefix hoặc cache instance riêng.

**Rollback database rồi nghĩ worker side effect cũng bị rollback:** worker đã commit trong transaction khác. Cleanup theo resource ID hoặc namespace.

**Cleanup ngay khi operation còn pending:** worker tiếp tục ghi lại dữ liệu hoặc phát event. Chờ terminal state hoặc đánh dấu run incomplete.

**Nuốt cleanup exception:** pipeline báo xanh trong khi resource vẫn còn. Ghi lỗi, giữ resource ID và tiếp tục các bước cleanup khác.

**Không có TTL/janitor:** runner bị kill để lại resource tồn tại vô thời hạn. Dùng expiration và job phục hồi có kiểm soát.

**Log toàn bộ payload:** lộ token hoặc dữ liệu nhạy cảm. Redact và giới hạn quyền artifact.

## 29. Checklist dọn message, subscription và dữ liệu tồn dư

**Trước khi chạy**

- [ ] Có run ID, worker ID, test ID và correlation ID.
- [ ] Xác định owner và namespace của từng queue/topic/subscription.
- [ ] Chọn chiến lược resource riêng hoặc filter trên broker dùng chung.
- [ ] Xác minh consumer group và subscription không bị tái sử dụng ngoài ý muốn.
- [ ] Khởi tạo consumer và chờ readiness trước khi phát command.
- [ ] Đặt timeout, retention và TTL phù hợp.
- [ ] Xác định dữ liệu database, cache, file và object do run tạo.
- [ ] Đăng ký cleanup ngay sau mỗi lần cấp phát thành công.

**Trong khi chạy**

- [ ] Lưu message ID, correlation ID, event type và resource ID.
- [ ] Lọc event theo correlation ID và business key.
- [ ] Xử lý duplicate và thứ tự event theo hợp đồng hệ thống.
- [ ] Chọn ack/commit semantics phù hợp với mục tiêu test.
- [ ] Polling/chờ event có deadline hữu hạn.
- [ ] Không purge queue/topic/cache dùng chung.
- [ ] Ghi diagnostics đã làm sạch khi test thất bại.

**Khi teardown**

- [ ] Ngừng command mới và chờ operation đang chạy.
- [ ] Thu thập message, offset, subscription state và log cần giữ.
- [ ] Dừng consumer/listener và chờ callback kết thúc.
- [ ] Unsubscribe durable subscription hoặc webhook do run sở hữu.
- [ ] Xóa queue/binding/topic riêng theo đúng quyền.
- [ ] Xóa database/cache/object theo namespace hoặc resource ID.
- [ ] Cleanup có timeout, idempotent và tiếp tục khi một bước lỗi.
- [ ] Giữ test failure làm lỗi chính, teardown failure làm lỗi phụ.

**Sau khi chạy**

- [ ] Xác minh consumer, subscription và connection đã đóng.
- [ ] Kiểm tra queue depth hoặc resource còn lại theo phạm vi phù hợp.
- [ ] Lưu cleanup summary và resource ID chưa xử lý.
- [ ] Publish test report và diagnostics đã redact.
- [ ] Đặt TTL hoặc giao janitor xử lý tài nguyên mồ côi.
- [ ] Theo dõi subscription leak, orphan resource và cleanup duration.

## 30. Nguyên tắc vận hành

Dọn message, subscription và dữ liệu tồn dư giữa các test cần tuân thủ các nguyên tắc sau:

1. **Mỗi tài nguyên có owner:** run, worker hoặc test phải chịu trách nhiệm cho resource đã tạo.
2. **Namespace rõ ràng:** run ID, worker ID, test ID và correlation ID giúp phân biệt dữ liệu.
3. **Hiểu semantics broker:** consumer group, offset, acknowledgement và subscription có vòng đời khác nhau.
4. **Consumer sẵn sàng trước command:** tránh bỏ lỡ event do race condition.
5. **Không phá dữ liệu dùng chung:** chỉ purge hoặc delete tài nguyên thuộc run sở hữu.
6. **Chờ xử lý bất đồng bộ:** không xóa dữ liệu khi worker còn có thể ghi hoặc phát event.
7. **Cleanup có giới hạn:** idempotent, timeout hữu hạn và tiếp tục khi có lỗi.
8. **Giữ bằng chứng trước khi xóa:** message, offset, log và trạng thái cần được lưu khi test fail.
9. **Có phục hồi ngoài runner:** TTL, lease và janitor xử lý tài nguyên còn sót.
10. **Xác minh sau teardown:** kiểm tra subscription, queue, cache và dữ liệu theo đúng phạm vi.

Khi message, subscription và dữ liệu được cô lập theo từng lần chạy, test có thể chạy song song mà ít ảnh hưởng lẫn nhau. Cleanup có thể xác định chính xác tài nguyên cần đóng, còn diagnostics giữ được bằng chứng để điều tra khi event đến sai, message bị giao lại hoặc trạng thái cũ làm sai kết quả kiểm thử.
