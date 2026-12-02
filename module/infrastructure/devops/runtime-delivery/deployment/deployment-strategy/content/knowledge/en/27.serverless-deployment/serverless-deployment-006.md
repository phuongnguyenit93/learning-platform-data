# Xử lý retry, trùng lặp và thông điệp đang chờ khi đổi phiên bản

Khi triển khai phiên bản mới cho một hàm serverless, request đang chạy có thể vẫn thuộc phiên bản cũ, trong khi invocation mới đã được gửi tới phiên bản mới. Với queue hoặc event source, message có thể đang được xử lý, đang chờ retry, đã được nhận nhưng chưa xác nhận, hoặc nằm trong dead-letter queue. Nếu chỉ đổi alias/traffic route mà không quản lý các trạng thái này, cùng một nghiệp vụ có thể bị xử lý hai lần, message có thể đi qua hai logic khác nhau hoặc event cũ bị phiên bản mới từ chối.

Bài học này thuộc chương **Triển khai Serverless** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ hiểu vòng đời invocation và message khi đổi phiên bản, thiết kế retry và idempotency, xử lý batch partial failure, bảo toàn thứ tự với FIFO/stream, quản lý DLQ và replay, duy trì tương thích schema, cùng lập runbook để chuyển phiên bản serverless an toàn.

## 1. Vì sao đổi phiên bản serverless có thể tạo retry và duplicate?

Serverless thường tách thời điểm nhận event khỏi thời điểm xử lý hoàn tất. Nền tảng có thể nhận event, đưa vào queue, gọi function, chờ kết quả rồi mới xác nhận message hoặc checkpoint. Deploy phiên bản mới không nhất thiết dừng ngay các invocation đã bắt đầu.

Một message có thể ở một trong các trạng thái:

- Đang nằm trong queue và chưa được consumer nhận.
- Đã được poll/receive và đang chạy trong invocation.
- Đã xử lý xong nghiệp vụ nhưng acknowledgement chưa được ghi nhận.
- Invocation timeout/crash nên nền tảng không biết chắc side effect đã xảy ra chưa.
- Đã được retry sau lỗi tạm thời.
- Đã bị chuyển vào dead-letter queue (DLQ) sau khi hết số lần thử.
- Đang nằm trong stream partition và chờ consumer checkpoint.

Một tình huống điển hình:

1. Function v1 nhận message tạo đơn hàng.
2. v1 ghi đơn vào database và gọi payment provider.
3. Invocation timeout trước khi acknowledgement được ghi nhận.
4. Queue xem message chưa hoàn tất và gửi lại.
5. Trong lúc đó alias đã chuyển sang v2.
6. v2 nhận lại cùng message và có thể tạo đơn hoặc charge lần nữa nếu không có idempotency.

Vấn đề không nằm ở việc phiên bản mới nhận message cũ; vấn đề là hệ thống không xác định được event đã tạo side effect hay chưa và không bảo vệ nghiệp vụ trước lần xử lý lặp.

## 2. Phân biệt invocation, message delivery và business completion

Ba khái niệm này cần được theo dõi riêng:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Invocation | Một lần nền tảng gọi function | Function v2 được gọi với event E123 |
| Delivery/receipt | Queue hoặc event source giao message cho consumer | Message E123 được receive và có receipt/visibility lease |
| Business completion | Nghiệp vụ đã hoàn tất và trạng thái được lưu bền vững | Order O123 đã tạo và payment authorization đã được ghi nhận |

Invocation trả về success không tự động chứng minh toàn bộ side effect ngoài function đã nhất quán. Ngược lại, invocation timeout không chứng minh side effect chưa xảy ra. Cần một business state bền vững và idempotency key để xác định kết quả.

### At-least-once là giả định an toàn phổ biến

Nhiều queue/event source cung cấp giao nhận at-least-once: message có thể được giao lại nếu consumer không xác nhận, timeout, mất kết nối hoặc checkpoint chưa được commit. Đây là lựa chọn giúp tránh mất message nhưng cho phép duplicate.

Một số nền tảng có chế độ hoặc tính năng xử lý gần exactly-once trong phạm vi cụ thể, nhưng không nên suy rộng thành exactly-once cho mọi side effect. Database, payment provider, email, webhook và nhiều hệ thống ngoài queue không tự tham gia cùng một transaction. Thiết kế consumer nên chịu được việc một event được giao nhiều lần.

## 3. Vòng đời message khi deploy phiên bản mới

Đối với queue-triggered function, một chu kỳ tổng quát:

~~~text
Producer publishes event
          |
          v
      Queue / Stream
          |
          v
Event source receives message
          |
          v
Function version selected
          |
          v
   Execute handler
          |
     +----+----+
     |         |
     v         v
  Success    Failure / timeout
     |         |
     v         v
 Ack /       Retry / visibility
 checkpoint  timeout / redelivery
     |         |
     v         v
 Complete    Max attempts reached?
               |
          +----+----+
          |         |
          v         v
         No        Yes
          |         |
          v         v
        Retry      DLQ / failure destination
~~~

Khi phiên bản thay đổi, function version được chọn tại thời điểm nào phụ thuộc nền tảng và cách cấu hình trigger/alias. Một số invocation đã bắt đầu tiếp tục chạy trên code cũ; invocation mới có thể đi tới code mới sau khi route thay đổi. Message đã được receive có thể retry vào thời điểm sau, khi alias đã trỏ sang phiên bản khác.

Vì vậy, trong một khoảng chuyển tiếp, cả v1 và v2 có thể cùng xử lý message của cùng loại event. Phải thiết kế tương thích trong khoảng này.

## 4. Xác định message nào đang chờ, đang chạy và đang retry

Trước khi deploy, cần có inventory theo queue/stream:

- Message count và oldest message age.
- Số message đang visible và invisible/in-flight.
- Approximate receive count hoặc delivery attempt.
- Consumer concurrency và invocation duration.
- Retry rate, timeout và failure rate.
- DLQ depth và tuổi message cũ nhất.
- Stream consumer lag, partition/offset hoặc checkpoint.
- Version/alias đang xử lý invocation.
- Batch size và partial batch failure.

Không phải mọi nền tảng đều cung cấp cùng metric hoặc trạng thái message chính xác. Ví dụ queue có thể chỉ cung cấp số lượng ước tính; stream có thể hiển thị consumer lag và checkpoint thay vì trạng thái từng message. Dùng telemetry của provider cùng application logs/traces để nối event ID với invocation và business record.

### Bảng trạng thái cần theo dõi

| Trạng thái | Rủi ro khi đổi phiên bản | Kiểm soát |
| --- | --- | --- |
| Pending/visible | Message mới có thể được gửi tới v2 | V2 phải hiểu schema hiện tại |
| In-flight | Invocation v1 có thể vẫn chạy khi alias đổi | Cho phép drain/finish hoặc xử lý overlap |
| Retry pending | Lần thử tiếp theo có thể chạy trên v2 | V2 phải tương thích event cũ và idempotency |
| Ack pending | Side effect đã xảy ra nhưng message chưa được xác nhận | Deduplicate theo event/business key |
| DLQ | Message lỗi lâu ngày có thể được replay bằng version khác | Ghi schema/version và replay policy |
| Stream lag | Event cũ được xử lý sau event mới nếu partition/checkpoint sai | Giữ ordering và consumer compatibility |

## 5. Retry policy: phân biệt lỗi tạm thời và lỗi vĩnh viễn

Retry hữu ích khi lỗi có khả năng tự phục hồi:

- Network timeout ngắn.
- Rate limit hoặc throttling.
- Database failover.
- Dependency tạm thời unavailable.
- Cold start hoặc capacity thiếu trong thời gian ngắn.

Retry không giải quyết lỗi vĩnh viễn:

- Payload sai schema.
- Thiếu trường bắt buộc.
- Business invariant bị vi phạm.
- Credential hết hạn hoặc permission sai kéo dài.
- Code bug khiến mọi lần xử lý đều thất bại.
- Event version không được consumer hỗ trợ.

Nếu retry vô hạn với lỗi vĩnh viễn, queue sẽ bị poison message làm chậm các message khác, tăng chi phí và tạo tải lên dependency.

### Exponential backoff và jitter

Một chiến lược phổ biến tăng thời gian chờ theo số lần retry:

$$
delay_n = min(delay_{max}, delay_{base} \times 2^n)
$$

Có thể thêm jitter ngẫu nhiên để nhiều invocation không retry cùng một thời điểm sau outage. Công thức cụ thể tùy nền tảng; nhiều dịch vụ có retry policy được quản lý sẵn.

### Phân loại lỗi

| Loại lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| Transient | 503, connection reset, throttling | Retry có backoff và giới hạn |
| Rate limited | HTTP 429 hoặc quota exceeded | Tôn trọng Retry-After/quota và giảm concurrency |
| Permanent payload | Schema invalid, required field missing | Không retry mù; quarantine/DLQ và điều tra |
| Business rejection | Order đã bị hủy hoặc không đủ điều kiện | Ghi kết quả nghiệp vụ có chủ đích, không coi mọi rejection là lỗi hạ tầng |
| Dependency/config | Credential sai, endpoint sai | Alert và sửa cấu hình; giới hạn retry |
| Unknown | Timeout sau side effect chưa rõ | Retry an toàn nhờ idempotency/reconciliation |

Không nuốt exception rồi trả success chỉ để ngăn retry. Nếu handler không xác định được kết quả nghiệp vụ, phải ghi trạng thái có thể reconcile hoặc để message retry theo policy an toàn.

## 6. Visibility timeout, function timeout và message lease

Với queue có visibility timeout/lease, khi consumer nhận message, queue tạm ẩn message khỏi consumer khác. Nếu thời gian xử lý vượt lease và lease không được gia hạn, message có thể xuất hiện lại trong khi invocation đầu tiên vẫn đang chạy. Khi đó hai consumer có thể xử lý cùng event đồng thời.

Đối với queue kiểu visibility timeout, cần đặt quan hệ:

$$
T_{visibility} > T_{function} + T_{margin}
$$

Trong đó:

- T_visibility là thời gian message được ẩn sau khi receive.
- T_function là timeout tối đa của invocation.
- T_margin là khoảng dự phòng cho scheduling, acknowledgement và network.

Đây là quy tắc cấu hình thường dùng, không phải thay thế idempotency. Với function xử lý lâu, cần gia hạn visibility/lease theo khả năng của provider hoặc chia nhỏ công việc.

### Ví dụ

Nếu function timeout tối đa 120 giây, visibility timeout 60 giây là quá ngắn: message có thể được giao lại khi invocation đầu vẫn còn chạy. Có thể đặt visibility lớn hơn timeout cùng margin theo khuyến nghị của queue provider, rồi đo thời gian xử lý thực tế và cân nhắc recovery khi worker bị treo.

### Lease renewal

Với job dài, consumer có thể gia hạn lease/visibility khi còn xử lý. Việc gia hạn phải có giới hạn và heartbeat. Nếu process chết, lease cuối cùng hết hạn để message được xử lý lại. Vì thế, duplicate vẫn có thể xảy ra sau crash; idempotency vẫn cần thiết.

## 7. Idempotency: xử lý một event nhiều lần nhưng chỉ tạo một kết quả nghiệp vụ

Idempotency nghĩa là thực hiện lại cùng một yêu cầu không làm phát sinh thêm side effect nghiệp vụ. Cần định nghĩa key ổn định đại diện cho operation, không dùng invocation ID vì mỗi lần retry thường có invocation ID khác nhau.

Ví dụ key:

- event_id nếu producer tạo ID duy nhất và giữ nguyên khi retry.
- order_id + operation_type cho một thao tác cụ thể.
- payment_intent_id cho payment authorization.
- tenant_id + external_request_id cho request từ đối tác.

### Quy trình idempotency tổng quát

1. Nhận event và xác định idempotency key.
2. Kiểm tra key đã được xử lý hay đang được xử lý.
3. Nếu đã hoàn tất, trả kết quả trước đó và không chạy side effect lần nữa.
4. Nếu chưa, claim key bằng thao tác atomic/unique constraint.
5. Thực hiện nghiệp vụ và lưu kết quả.
6. Ghi trạng thái completed cùng kết quả bền vững.
7. Chỉ xác nhận message sau khi trạng thái nghiệp vụ đã được lưu an toàn.

### Ví dụ bảng idempotency

~~~sql
CREATE TABLE processed_events (
    event_id        VARCHAR(128) PRIMARY KEY,
    operation       VARCHAR(80) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    result_ref      VARCHAR(128),
    created_at      TIMESTAMP NOT NULL,
    completed_at    TIMESTAMP
);
~~~

Unique key trên event_id giúp hai invocation cạnh tranh không cùng tạo hai record xử lý. Ứng dụng cần xử lý duplicate-key conflict bằng cách đọc trạng thái hiện có thay vì coi đó là lỗi retry vô hạn.

### Cẩn thận với trạng thái InProgress

Nếu invocation claim key rồi crash trước khi hoàn tất, record có thể bị kẹt InProgress. Cần lưu lease/owner/heartbeat hoặc thời điểm bắt đầu để quy trình recovery có thể xác định operation còn chạy hay đã stale. Không tự động xóa record InProgress quá sớm vì invocation cũ có thể vẫn đang thực hiện side effect.

### Transaction boundary

Nếu database hỗ trợ, ghi business record và idempotency completion trong cùng transaction. Điều này giúp tránh trường hợp order đã commit nhưng idempotency record chưa cập nhật, hoặc ngược lại. Với side effect tới hệ thống ngoài, cần cơ chế bổ sung như provider idempotency key, transactional outbox hoặc reconciliation.

## 8. Idempotency với side effect bên ngoài

Một transaction database không thể tự bao trùm email provider, payment gateway, shipping API hoặc webhook receiver. Ví dụ:

1. Function gửi yêu cầu capture payment.
2. Payment provider đã capture thành công.
3. Network timeout khiến function không nhận response.
4. Function retry và gửi capture lần nữa.

Nếu provider hỗ trợ idempotency key, gửi cùng key cho mọi retry của cùng operation. Nếu không, cần lưu request reference, tra cứu trạng thái provider trước khi thử lại và có quy trình reconciliation.

| Side effect | Cách chống lặp |
| --- | --- |
| Payment authorization/capture | Provider idempotency key, payment intent ID và reconciliation |
| Tạo shipment | External operation ID, kiểm tra shipment hiện hữu trước khi tạo lại |
| Gửi email/SMS | Outbox với unique event ID; provider dedup nếu hỗ trợ |
| Webhook | Stable delivery ID, receiver dedup và retry signature |
| Ghi object/file | Deterministic object key và conditional write |
| Publish event | Transactional outbox và event ID duy nhất |

Nếu không thể bảo đảm side effect idempotent, thiết kế operation thành state machine có bước xác minh trạng thái trước khi retry. Không coi timeout là thất bại chắc chắn.

## 9. Xử lý duplicate đồng thời và race condition

Hai invocation có thể chạy cùng một event cùng lúc nếu visibility timeout hết hạn, queue redelivery hoặc producer gửi duplicate. Kiểm tra idempotency rồi mới ghi kết quả bằng hai thao tác riêng vẫn có race:

~~~text
Invocation A: SELECT event_id -> not found
Invocation B: SELECT event_id -> not found
Invocation A: create order
Invocation B: create order
~~~

Dùng unique constraint, conditional write, compare-and-swap, transaction hoặc lock có lease để claim operation atomic. Chỉ một invocation được quyền chuyển trạng thái từ New sang InProgress.

Ví dụ state transition:

~~~text
NEW
 |
 | atomic claim
 v
IN_PROGRESS
 |
 +-------> COMPLETED
 |
 +-------> RETRYABLE_FAILURE
 |
 +-------> PERMANENT_FAILURE
~~~

Không giữ distributed lock vô thời hạn. Lock cần lease, owner ID và recovery khi owner chết. Với workload có thứ tự, partition/aggregate key có thể giúp serialize operation theo entity.

## 10. Batch processing và partial batch failure

Nhiều serverless event source gửi một batch message trong một invocation để giảm overhead. Nếu một message lỗi, cách nền tảng xử lý batch phụ thuộc trigger và cấu hình:

- Có thể retry toàn bộ batch.
- Có thể xác nhận toàn batch nếu handler trả success.
- Có thể hỗ trợ báo các item thất bại để chỉ retry phần lỗi.
- Với stream, có thể dừng ở record lỗi và retry từ checkpoint/sequence đó.

Nếu handler xử lý 9/10 message thành công rồi một message lỗi, retry toàn batch có thể làm 9 message đầu chạy lại. Idempotency theo từng item là cần thiết ngay cả khi nền tảng hỗ trợ partial batch response.

### Quy trình xử lý batch

1. Parse batch và validate từng record.
2. Xử lý từng record với idempotency key riêng.
3. Ghi kết quả bền vững cho record thành công.
4. Thu thập ID/sequence của record thất bại.
5. Trả response theo đúng contract partial failure của event source.
6. Đảm bảo record thành công không tạo side effect lần nữa nếu batch được retry.

### Ví dụ response khái niệm

~~~json
{
  "batchItemFailures": [
    { "itemIdentifier": "message-008" }
  ]
}
~~~

Tên field và định dạng chính xác phụ thuộc runtime/provider. Chỉ trả các item thật sự cần retry. Nếu trả nhầm toàn bộ batch, chi phí và duplicate tăng; nếu bỏ sót item lỗi, message có thể bị mất khỏi luồng retry.

### Giới hạn batch size và thời gian

Batch lớn có thể tăng throughput nhưng:

- Tăng thời gian invocation.
- Tăng memory và payload size.
- Làm retry tốn kém hơn nếu không có partial failure.
- Tăng số operation đồng thời tới dependency.
- Tăng blast radius khi schema hoặc code lỗi.

Chọn batch size theo p95 processing time, function timeout, payload limit, downstream capacity và semantics ordering.

## 11. FIFO queue, ordering và message group

Với queue có ordering như FIFO, thứ tự thường được bảo đảm trong phạm vi message group hoặc partition, không nhất thiết trên toàn queue. Retry và poison message có thể chặn các message tiếp theo trong cùng group.

Khi đổi phiên bản:

- V2 phải hiểu message cũ còn trong queue.
- Không đổi semantics của partition/group key ngoài kế hoạch.
- Không để v1 và v2 xử lý cùng một group đồng thời nếu ordering yêu cầu single consumer.
- Không xác nhận message sau khi side effect chưa bền vững.
- Giữ idempotency khi redelivery.
- Kiểm tra deduplication window của provider và không dựa hoàn toàn vào nó.

### Poison message trong FIFO

Một message lỗi liên tục có thể giữ các message sau trong cùng group. Cần có policy quarantine/DLQ và quyết định có cho phép bỏ qua, sửa payload hay replay sau khi fix. Bỏ message có thể làm mất một bước nghiệp vụ; phải ghi nhận business decision.

## 12. Stream processing và checkpoint khi deploy

Với stream/event log, consumer thường theo dõi offset/sequence hoặc checkpoint. Khi deploy, cần quản lý:

- Consumer group và partition assignment.
- Checkpoint cuối cùng đã commit.
- Record đang xử lý khi process dừng.
- Rebalance và handoff giữa consumer instance.
- Retry của record lỗi.
- Ordering trong partition.
- Schema version của event.

Nếu consumer commit checkpoint trước khi side effect hoàn tất, crash có thể làm mất xử lý. Nếu commit sau side effect nhưng trước khi ghi checkpoint, crash có thể khiến record được xử lý lại. Đây là lý do cần idempotency và transaction/outbox hoặc checkpoint protocol phù hợp.

### Quy tắc checkpoint

Chỉ tiến checkpoint qua record khi mọi record trước đó trong phạm vi ordering đã được xử lý bền vững theo semantics của hệ thống. Không bỏ qua record lỗi chỉ để consumer lag giảm nếu điều đó vi phạm nghiệp vụ.

### Rebalance trong lúc deploy

Khi consumer instance kết thúc hoặc scale thay đổi, partition có thể được gán lại. Consumer cũ có thể đã bắt đầu xử lý record nhưng chưa commit checkpoint. Consumer mới có thể nhận lại record đó. Dùng graceful shutdown để ngừng nhận batch mới, hoàn tất hoặc bỏ dở an toàn, commit checkpoint đúng thời điểm và để idempotency xử lý redelivery.

## 13. DLQ: nơi giữ message không thể xử lý sau các lần thử

Dead-letter queue tách message lỗi kéo dài khỏi luồng chính để không chặn toàn bộ workload. DLQ không phải thùng rác; đây là hàng đợi cần owner, dashboard, retention và quy trình xử lý.

Mỗi message DLQ nên có thể truy vết:

- Original event/message ID.
- Source queue/topic/stream và partition/sequence nếu có.
- First received time và last attempt time.
- Receive count/attempt count.
- Error category và sanitized error summary.
- Producer version và schema version nếu có.
- Consumer/function version đã thử xử lý.
- Correlation/trace ID.
- Business key và operation state.

Không lưu secret, token hoặc payload nhạy cảm trong error log. Nếu payload chứa dữ liệu cá nhân, áp dụng retention, encryption và access control.

### Khi nào đưa vào DLQ?

- Hết số lần retry theo policy.
- Payload không hợp lệ hoặc schema không hỗ trợ.
- Lỗi nghiệp vụ cần con người xử lý.
- Message vượt tuổi xử lý cho phép.
- Dependency/config lỗi kéo dài và cần tách khỏi luồng chính.

Không chuyển tất cả lỗi vào DLQ ngay lập tức nếu đó là outage tạm thời có thể phục hồi. Ngược lại, không retry vô hạn message poison.

## 14. Replay DLQ sau khi đổi phiên bản

Replay message DLQ có thể đưa event rất cũ vào phiên bản hiện tại. Consumer mới phải xử lý được schema lịch sử hoặc có bước transform/version adapter.

Trước replay:

1. Xác định nguyên nhân message vào DLQ.
2. Xác nhận lỗi đã được sửa và dependency khỏe.
3. Xác định schema version và producer version của message.
4. Kiểm tra consumer version đích hỗ trợ payload.
5. Kiểm tra operation đã hoàn tất một phần hay chưa.
6. Xác minh idempotency key và business state.
7. Chọn replay toàn bộ hay theo batch nhỏ.
8. Theo dõi rate, error, duplicate và downstream capacity.

### Không replay mù quáng

Nếu payment đã capture nhưng message lỗi ở bước ghi order status, replay toàn event có thể capture lần nữa. Trước khi replay, cần query provider hoặc reconciliation để xác định trạng thái giao dịch và chỉ thực hiện bước còn thiếu.

### Replay theo phiên bản

Có thể chọn một trong các cách:

- Replay qua consumer version hiện tại nếu backward compatibility đã được kiểm thử.
- Route vào phiên bản consumer cố định chuyên xử lý schema cũ.
- Transform event cũ sang canonical schema mới bằng adapter có version.
- Re-drive từng nhóm message sau khi business owner xác nhận.

Ghi rõ replay batch ID, người thực hiện, số message, source DLQ, target version và kết quả. Replay phải có khả năng dừng và tiếp tục mà không tạo duplicate.

## 15. Tương thích event schema khi đổi phiên bản function

Message đã tồn tại trong queue có thể được tạo bởi producer từ nhiều ngày hoặc nhiều release trước. Không được giả định mọi payload đều theo schema mới nhất.

Các nguyên tắc:

- Version hóa event schema.
- Ưu tiên thay đổi additive.
- Consumer chấp nhận field tùy chọn và giá trị chưa biết theo policy.
- Không đổi nghĩa field cũ mà không đổi version.
- Duy trì reader cho schema cũ trong thời gian queue/DLQ còn chứa event cũ.
- Dùng schema registry/contract test khi phù hợp.
- Có adapter hoặc upcaster cho event lịch sử.
- Định nghĩa thời hạn hỗ trợ và cách xử lý event hết hạn.

### Ví dụ event có version

~~~json
{
  "event_id": "evt-9021",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "occurred_at": "2026-11-30T08:00:00Z",
  "data": {
    "order_id": "ord-102",
    "currency": "VND",
    "total_minor_units": 1250000
  }
}
~~~

Consumer nên dispatch theo schema_version hoặc parse vào canonical model. Không dùng application version làm event schema version; producer và consumer có thể được deploy độc lập.

### Expand–migrate–contract cho event

1. Deploy consumer đọc được schema cũ và mới.
2. Xác minh consumer mới xử lý được message tồn đọng.
3. Deploy producer phát schema mới.
4. Theo dõi consumer lag, DLQ và parse errors.
5. Chờ queue/stream/DLQ cũ được drain hoặc có kế hoạch replay.
6. Chỉ ngừng hỗ trợ schema cũ khi không còn event cần xử lý.

## 16. Chuyển traffic giữa các function version

Nhiều nền tảng serverless hỗ trợ version bất biến và alias/stage trỏ tới version. Một alias có thể được chuyển từ v1 sang v2 hoặc phân phối một tỷ lệ invocation tới mỗi version nếu provider hỗ trợ weighted routing.

Các khái niệm:

- **Unqualified/latest function:** phiên bản có thể thay đổi theo lần deploy.
- **Published version:** snapshot code/config được định danh.
- **Alias/stage:** tên ổn định trỏ tới version hoặc routing configuration.
- **Event source mapping/trigger:** kết nối queue/stream với function.
- **Concurrency/reserved capacity:** giới hạn số invocation đồng thời.

### Cutover alias

Trước khi chuyển:

- V2 đã được publish và có immutable version ID.
- Config/secret revision đúng.
- Event schema tương thích.
- V2 đã được smoke test và kiểm tra dependency.
- Idempotency store dùng chung hoặc có semantics nhất quán giữa v1/v2.
- Concurrency và downstream capacity đủ.
- Có thể xác định version thực tế của từng invocation.

Sau khi đổi alias, message pending hoặc retry có thể được xử lý bởi version mới. Invocation đang chạy có thể tiếp tục trên version cũ theo semantics của nền tảng. Hãy kiểm tra provider cụ thể để biết alias được resolve tại thời điểm invoke, event source polling hay từng batch; không giả định cutover sẽ di chuyển invocation đang chạy.

### Weighted routing và Canary

Nếu nền tảng hỗ trợ weighted alias, có thể gửi một tỷ lệ invocation nhỏ tới v2. Tuy nhiên, với queue trigger, tỷ lệ invocation không nhất thiết tương đương tỷ lệ message nghiệp vụ:

- Batch có kích thước khác nhau.
- Retry tập trung ở một số message.
- Một function version có thời gian xử lý khác.
- Event source mapping có concurrency/pollers riêng.
- Message group/partition có ordering.

Để canary event processing, cần quan sát message count, business operation count và retry theo version; không chỉ nhìn tỷ lệ invocation.

## 17. Xử lý invocation đang chạy khi đổi phiên bản

Không phải nền tảng serverless nào cũng cung cấp thao tác drain giống một VM service. Với function managed, nền tảng có thể tiếp tục invocation đã bắt đầu tới khi hoàn tất hoặc timeout, trong khi invocation mới được route theo version hiện tại.

Thiết kế handler:

- Mỗi invocation xử lý trong giới hạn timeout rõ ràng.
- Không lưu trạng thái nghiệp vụ chỉ trong memory của execution environment.
- Ghi checkpoint/state bền vững trước acknowledgement.
- Dùng idempotency cho retry và overlap.
- Đặt timeout của dependency thấp hơn timeout function đủ để cleanup.
- Có cancellation/deadline propagation nếu runtime hỗ trợ.
- Không bắt đầu side effect mới khi đã hết thời gian xử lý an toàn.

### Deployment window

Khi chuyển alias:

1. Ghi lại alias/version trước cutover.
2. Publish version mới.
3. Chạy validation trên version mới bằng test event.
4. Chuyển một tỷ lệ nhỏ hoặc đổi alias theo kế hoạch.
5. Theo dõi invocation theo version, retry và message lag.
6. Chờ invocation cũ hoàn tất hoặc timeout theo giới hạn.
7. Xác minh không còn execution cũ ngoài rollback/compatibility window nếu nền tảng cung cấp dữ liệu.
8. Tiếp tục promote hoặc chuyển lại alias.

Không thể kết luận v1 đã ngừng xử lý chỉ vì alias hiện tại trỏ tới v2. Invocation đã được gọi trước đó, trigger riêng hoặc consumer khác có thể vẫn dùng v1.

## 18. Kiểm soát concurrency và backpressure

Sau cutover, v2 có thể nhận traffic nhanh hơn khả năng của database hoặc API downstream. Retry còn làm tải tăng thêm.

Các cơ chế cần xem:

- Reserved/provisioned concurrency hoặc giới hạn concurrency tương đương.
- Queue maximum concurrency hoặc event source scaling.
- Batch size và batching window.
- Rate limit tới dependency.
- Circuit breaker và timeout.
- Backpressure, pause trigger hoặc giảm poll rate.
- Retry backoff và maximum attempts.

### Retry storm

Nếu dependency lỗi, nhiều invocation có thể thất bại gần cùng lúc rồi retry đồng loạt. Điều này tạo retry storm, làm dependency quá tải lâu hơn.

Giảm nguy cơ bằng:

- Exponential backoff với jitter.
- Giới hạn retry và concurrency.
- Circuit breaker/admission control.
- Queue buffering và DLQ.
- Giới hạn batch size.
- Không retry lỗi payload/permanent.
- Theo dõi retry rate và dependency saturation cùng lúc.

Không tăng concurrency chỉ để giảm queue lag nếu database hoặc downstream đã bão hòa. Điều đó có thể làm sự cố lan rộng.

## 19. Rollback function version nhưng giữ an toàn cho message

Rollback alias về v1 không đưa message đã xử lý về trạng thái trước đó. Nó chỉ ảnh hưởng invocation được route sau khi đổi alias. Các message in-flight, retry và DLQ cần được theo dõi riêng.

### Trình tự rollback

1. Pause promotion và ghi lại version/alias hiện tại.
2. Xác định lỗi có phải từ code v2, config, schema hay dependency.
3. Kiểm tra v1 có hiểu message/event đã được v2 tạo hoặc cập nhật không.
4. Kiểm tra side effect của invocation v2 đã hoàn tất tới đâu.
5. Nếu tương thích, chuyển alias/traffic về v1.
6. Giữ idempotency store và business state dùng chung.
7. Theo dõi retry, in-flight, queue lag và DLQ.
8. Đối soát các operation đang ở trạng thái không xác định.
9. Ghi version nào xử lý event nào và mở incident/follow-up nếu có data issue.

### Khi không nên rollback

- V2 đã ghi state mà v1 không đọc được.
- Event schema mới đã phát và v1 không parse được.
- Migration phá hủy đã hoàn tất.
- Side effect bên ngoài đã xảy ra nhưng không có cách xác định trạng thái.
- V1 có bug hoặc lỗ hổng khiến rollback không an toàn.

Trong các trường hợp này, ưu tiên tạm dừng trigger/giảm concurrency, giữ message, sửa v2 hoặc phát hành version tương thích. Có thể cần adapter hoặc roll-forward thay vì đổi alias về v1.

## 20. Thực hành: đổi phiên bản Order Processor khi queue còn message

**Bối cảnh:** Order Processor v1 xử lý message từ queue. Nhóm chuẩn bị v2 để bổ sung trường delivery window và thay đổi bước gọi Notification Service. Queue có message pending, một số message in-flight và một số event cũ trong DLQ. Function có timeout 90 giây, queue sử dụng visibility timeout. Database dùng bảng processed_events để chống xử lý lặp.

### Phần A — Đánh giá trước deploy

1. Ghi số message visible, in-flight, oldest age và receive count.
2. Ghi queue retry policy, visibility timeout, DLQ và retention.
3. Xác định schema version của message pending và DLQ.
4. Xác nhận v2 đọc được event cũ và v1 không bị ảnh hưởng bởi dữ liệu v2 ghi.
5. Kiểm tra idempotency key dùng chung giữa v1/v2.
6. Kiểm tra provider Notification có hỗ trợ idempotency hoặc tra cứu delivery status.

### Phần B — Chuẩn bị v2

1. Publish v2 thành version bất biến.
2. Chạy test event cho schema cũ và mới.
3. Kiểm tra duplicate event được trả về kết quả cũ, không gửi notification lần nữa.
4. Kiểm tra timeout, batch size, concurrency và dependency limits.
5. Xác minh visibility timeout lớn hơn thời gian function tối đa cộng margin theo policy của queue.
6. Xác nhận metric/log có event ID, function version và attempt count.

### Phần C — Chuyển phiên bản

1. Chuyển một tỷ lệ nhỏ invocation hoặc một consumer cohort sang v2.
2. Theo dõi success/error/retry theo version.
3. Kiểm tra message age, in-flight count, queue lag và DLQ.
4. So sánh business operation count với message delivery count.
5. Tăng traffic khi đủ mẫu và không có duplicate/ordering regression.
6. Chờ invocation v1 đang chạy hoàn tất theo giới hạn trước khi kết thúc release watch.

### Phần D — Xử lý lỗi và replay

1. Nếu một event schema cũ bị lỗi, giữ message trong DLQ và xác định nguyên nhân.
2. Kiểm tra order/payment/notification state trước khi replay.
3. Chọn consumer version tương thích hoặc transform event qua adapter.
4. Replay theo batch nhỏ với idempotency key gốc.
5. Xác minh không tạo order/payment/notification duplicate.
6. Ghi replay batch ID, version xử lý và kết quả đối soát.

### Phần E — Rollback thử nghiệm

1. Mô phỏng lỗi v2 bằng test flag trong môi trường thực hành.
2. Xác nhận v1 có tương thích với state và event do v2 tạo.
3. Chuyển alias về v1 nếu compatibility gate đạt.
4. Theo dõi invocation đang chạy, retry và message pending.
5. Đối soát business state và xác minh queue tiếp tục tiến triển.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Versions | Function version, alias, config revision và thời điểm cutover |
| Queue state | Visible, in-flight, oldest age, receive count và lag |
| Retry | Attempts, backoff, timeout và failure category |
| Idempotency | Key, state transition, duplicate detected và result reference |
| Batch/ordering | Batch size, partial failure, partition/group và checkpoint |
| DLQ | Message ID, schema version, error, attempts và replay status |
| Compatibility | V1/v2 đọc event cũ/mới và shared data state |
| Side effects | Payment/notification/provider operation và reconciliation |
| Observability | Invocation version, errors, duration, concurrency và downstream saturation |
| Recovery | Alias rollback/roll-forward, pause trigger và message handling |

## 21. Runbook khi đổi phiên bản có queue hoặc stream

### Trước deploy

1. Xác định queue/topic/stream và owner.
2. Ghi baseline queue depth, oldest age, in-flight, retry và DLQ.
3. Xác định event schema versions còn tồn tại.
4. Kiểm tra idempotency và side effect ngoài.
5. Xác minh timeout, visibility/lease, batch và retry policy.
6. Xác nhận version cũ/mới tương thích với message đang chờ.
7. Xác định cách pause trigger hoặc giới hạn concurrency nếu có sự cố.

### Trong deploy

1. Publish immutable function version.
2. Chạy contract/smoke test với event cũ và mới.
3. Chuyển alias hoặc event source theo batch/cohort.
4. Theo dõi invocation theo version và message processing.
5. Không promote khi retry, duplicate, DLQ hoặc lag vượt gate.
6. Giữ khả năng route lại hoặc pause consumer theo runbook.

### Sau deploy

1. Xác minh queue/stream vẫn tiến triển.
2. So sánh delivery count với business completion count.
3. Theo dõi DLQ và oldest message age.
4. Đối soát side effect và trạng thái InProgress.
5. Xác nhận không còn invocation/version cũ ngoài giới hạn dự kiến.
6. Cập nhật runbook, event schema support window và release record.

## 22. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi invocation timeout là side effect chưa xảy ra | Retry có thể tạo payment/order duplicate | Tra cứu state và dùng idempotency |
| Dùng invocation ID làm idempotency key | Mỗi lần retry có key mới | Dùng event ID/business operation ID ổn định |
| Visibility timeout ngắn hơn thời gian xử lý | Hai invocation có thể cùng xử lý một message | Điều chỉnh lease/timeout và vẫn giữ idempotency |
| Retry vô hạn poison message | Queue bị nghẽn và chi phí tăng | Giới hạn attempts, phân loại lỗi và DLQ |
| Retry toàn batch khi một record lỗi | Record thành công bị chạy lại | Partial batch failure và idempotency theo item |
| Commit checkpoint trước side effect | Có thể mất nghiệp vụ khi crash | Commit theo transaction/semantics an toàn |
| Replay DLQ không đối soát | Side effect đã hoàn tất có thể lặp | Query business/provider state trước replay |
| V2 không đọc event cũ | Message tồn đọng thất bại hàng loạt | Schema compatibility và versioned adapter |
| Đổi alias rồi xóa v1 ngay | Invocation cũ hoặc rollback không còn đường phục hồi | Giữ version theo rollback window |
| Tăng concurrency trong outage | Retry storm làm dependency quá tải | Backpressure, jitter, circuit breaker |
| Hai version dùng idempotency store khác nhau | Cùng event được coi là mới ở mỗi version | Dùng keyspace/store chung hoặc migration có kiểm soát |
| Nuốt exception và trả success | Message bị xác nhận dù nghiệp vụ chưa xong | Ghi state rõ, retry hoặc quarantine |

## 23. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Mô tả vòng đời invocation, delivery, acknowledgement và business completion.
2. Giải thích at-least-once delivery và lý do duplicate xuất hiện.
3. Thiết kế retry policy phân biệt lỗi tạm thời và lỗi vĩnh viễn.
4. Cấu hình timeout, visibility/lease và heartbeat phù hợp với thời gian xử lý.
5. Xây idempotency key ổn định và lưu trạng thái bằng thao tác atomic.
6. Chống duplicate đồng thời và side effect ngoài.
7. Xử lý batch partial failure, FIFO ordering và stream checkpoint.
8. Quản lý DLQ, replay theo version và đối soát trước replay.
9. Duy trì event schema compatibility trong thời gian v1/v2 cùng hoạt động.
10. Chuyển alias/traffic có theo dõi invocation đang chạy và message retry.
11. Kiểm soát concurrency/backpressure và phát hiện retry storm.
12. Lập runbook rollback/roll-forward cho function version và queue state.

Đổi phiên bản serverless không làm biến mất message đang chờ, invocation đang chạy hay side effect đã phát sinh. Một release an toàn phải xử lý được event cũ và mới, retry cùng duplicate, giữ ordering/checkpoint phù hợp và biết trạng thái nghiệp vụ trước khi replay. Khi idempotency, schema compatibility, DLQ và quan sát theo function version được chuẩn bị trước, nhóm có thể chuyển traffic giữa các phiên bản mà không biến một lần retry bình thường thành giao dịch trùng hoặc mất message.
