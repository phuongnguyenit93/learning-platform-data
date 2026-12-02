# Dead-letter queue

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích dead-letter queue (DLQ) và phân biệt DLQ với retry queue, parking lot và dead-letter topic.
- Mô tả luồng message từ producer, broker, consumer tới retry, dead-letter và redrive.
- Nhận diện rủi ro khi DLQ chứa message chưa xử lý, payload nhạy cảm hoặc dữ liệu độc hại.
- Thiết kế authentication, authorization, tenant isolation và quyền truy cập DLQ theo least privilege.
- Bảo vệ message payload, metadata, encryption key, retention và audit.
- Kiểm soát poison message, retry storm, redrive/replay, ordering và idempotency.
- Đánh giá cấu hình DLQ trong các hệ thống queue/broker khác nhau và tránh giả định semantics giống nhau.
- Giám sát backlog, access, redrive và xử lý sự cố trong phạm vi được phê duyệt.

## 1. Dead-letter queue là gì?

**Dead-letter queue (DLQ)** là nơi lưu các message không thể được xử lý thành công theo chính sách của hệ thống messaging. Message có thể được chuyển tới DLQ sau khi consumer lỗi nhiều lần, message hết hạn, không thể định tuyến, vi phạm điều kiện xử lý hoặc bị từ chối theo cấu hình broker/consumer.

DLQ giúp cô lập message lỗi để điều tra, sửa nguyên nhân và quyết định có thể xử lý lại hay cần loại bỏ. Nó thường được dùng với message queue, event broker, stream processing và hệ thống tích hợp bất đồng bộ.

DLQ không phải vùng lưu trữ vô hại. Message ở đây thường là message đã làm consumer thất bại, có thể chứa payload bất thường, dữ liệu nhạy cảm, thông tin tenant hoặc nội dung được tạo bởi nguồn không đáng tin. DLQ cũng có thể tồn tại lâu hơn queue chính, có ít người theo dõi hơn và được cấp quyền rộng cho nhóm vận hành.

**Dead-letter queue là một phần của message integration attack surface** vì nó tạo thêm đường lưu trữ, đọc, export, sửa, redrive và xóa message. Nếu kiểm soát không tốt, DLQ có thể trở thành nơi rò rỉ dữ liệu, điểm phát tán message độc hại hoặc đường bypass validation khi replay.

### 1.1. Vì sao message đi vào DLQ?

- Consumer không xử lý được sau số lần retry cho phép.
- Payload sai schema hoặc thiếu field bắt buộc.
- Message hết TTL hoặc quá hạn nghiệp vụ.
- Không có route/subscription phù hợp.
- Consumer từ chối message theo policy.
- Lỗi dependency kéo dài khiến message không thể xử lý.
- Message bị poison do dữ liệu lỗi hoặc kích hoạt bug lặp lại.

Không phải broker nào cũng tự động chuyển mọi lỗi vào DLQ. Một số hệ thống yêu cầu cấu hình dead-letter policy; một số dùng dead-letter exchange/topic hoặc cơ chế do consumer tự triển khai.

### 1.2. DLQ không tự sửa lỗi

Đưa message vào DLQ chỉ ngăn nó tiếp tục gây lỗi trên luồng chính theo một policy nhất định. Nó không chứng minh payload an toàn, không sửa schema, không bảo đảm dữ liệu đúng và không quyết định message có nên được phát lại.

Mọi thao tác đọc, sửa, replay hoặc xóa cần có owner, mục đích, authorization và audit.

## 2. DLQ, retry queue, parking lot và dead-letter topic

Các khái niệm này có liên quan nhưng không hoàn toàn giống nhau.

| Cơ chế | Mục đích | Đặc điểm bảo mật |
|---|---|---|
| Retry queue | Thử xử lý lại sau delay/backoff | Có thể tạo retry storm hoặc kéo dài vòng đời payload |
| Dead-letter queue | Cô lập message không xử lý được theo policy | Chứa message lỗi và dữ liệu có thể nhạy cảm |
| Parking lot | Giữ message cần con người điều tra hoặc xử lý thủ công | Quyền đọc/export thường rộng, cần audit chặt |
| Dead-letter topic (DLT) | Topic riêng nhận record không xử lý được trong stream/event pipeline | Có retention, partition, consumer group và ACL riêng |
| Quarantine store | Lưu message nghi ngờ hoặc bị policy chặn | Cần kiểm soát truy cập, retention và evidence integrity |

Tên gọi phụ thuộc nền tảng. Một dead-letter topic trong Kafka ecosystem có thể được triển khai bằng topic và consumer logic, trong khi một managed queue có native dead-letter subqueue. Cần hiểu semantics thực tế của sản phẩm.

## 3. Message lifecycle và trust boundary

Luồng khái quát:

~~~text
Producer
   |
   v
Queue / Topic / Broker
   |
   v
Consumer
   |
   +---- success ----> Ack / Commit
   |
   +---- failure ----> Retry / Backoff
                           |
                     Retry limit / TTL
                           |
                           v
                         DLQ
                           |
                  Inspect / Classify
                           |
                 +---------+---------+
                 |                   |
              Fix + Redrive       Reject / Purge
                 |                   |
                 v                   v
             Main queue          Retention expiry
~~~

### 3.1. Các ranh giới cần bảo vệ

- Producer tới broker.
- Broker tới consumer.
- Consumer tới dependency nghiệp vụ.
- Broker chuyển message sang DLQ.
- DLQ tới console, dashboard hoặc support tool.
- Operator đọc/export message.
- Redrive job đưa message trở lại queue/topic.
- DLQ tới archive, backup hoặc data lake.

Ở mỗi ranh giới cần xác định principal, quyền, encryption, validation và audit. Một service account có quyền consume queue chính không nhất thiết cần quyền đọc toàn bộ DLQ hoặc thực hiện redrive.

### 3.2. Nguồn gốc và độ tin cậy của message

Message có thể đến từ user-facing API, partner, internal service, batch import hoặc một hệ thống đã bị xâm nhập. Khi message vào DLQ, không được tự động xem nó là đáng tin chỉ vì broker đã nhận message.

Metadata như producer name, tenant ID, event type hoặc retry count có thể do producer cung cấp hoặc bị thay đổi trong pipeline. Xác minh nguồn và ý nghĩa của metadata theo contract, không dựa hoàn toàn vào field tự khai báo.

## 4. Inventory queue, topic và DLQ

Cần kiểm kê DLQ cùng với queue/topic nguồn và consumer liên quan.

### 4.1. Thành phần cần inventory

- Queue/topic nguồn và DLQ tương ứng.
- Dead-letter exchange, routing key hoặc subscription.
- Producer, consumer và service account.
- Retry policy, max delivery count và TTL.
- Retention, max size và quota.
- Broker namespace, account, project, region và cluster.
- Encryption key và network endpoint.
- Redrive tool, console, automation và operator group.
- Backup/export destination.
- Schema registry và message contract.

### 4.2. Inventory tối thiểu

Với mỗi DLQ, ghi:

- Resource ID, loại broker và môi trường.
- Queue/topic nguồn và owner.
- Message type, schema version và data classification.
- Principal được publish, consume, inspect, purge và redrive.
- Retry/dead-letter threshold.
- TTL, retention và quota.
- Encryption at rest/in transit.
- Tenant boundary và routing rule.
- Redrive destination và approval process.
- Monitoring, alert và last review.

### 4.3. Không bỏ quên DLQ tạm và tự tạo

Một số framework tạo queue/topic lỗi theo tên mặc định hoặc theo service. Các DLQ tạm, staging, integration test và connector có thể vẫn tồn tại trong production account. Inventory cần phát hiện resource không có owner, không có retention hoặc không còn consumer.

## 5. Poison message và message validation

**Poison message** là message khiến consumer liên tục thất bại hoặc không thể tiến triển. Nguyên nhân có thể là payload không hợp lệ, schema không tương thích, giá trị biên, lỗi parser hoặc bug trong consumer.

### 5.1. Rủi ro từ poison message

- Lặp retry và tiêu tốn CPU, memory hoặc connection.
- Làm tắc queue và tăng latency cho message hợp lệ.
- Kích hoạt parser bug hoặc deserialization flaw.
- Làm consumer crash/restart liên tục.
- Gây lỗi dây chuyền tới dependency.
- Khi redrive, lặp lại cùng lỗi và tái tạo backlog.

### 5.2. Validate trước khi xử lý

- Xác thực producer và quyền publish.
- Kiểm tra schema/version và content type.
- Giới hạn payload size và nested depth.
- Kiểm tra kiểu dữ liệu, enum, timestamp và range.
- Kiểm tra event type và routing key theo allowlist.
- Không deserialize kiểu tùy ý hoặc kích hoạt polymorphic type không kiểm soát.
- Xác minh tenant/resource context bằng nguồn đáng tin.
- Tách validation failure khỏi transient dependency failure.

### 5.3. Không tin nội dung DLQ

Message trong DLQ vẫn là input không tin cậy. Dashboard, admin console và công cụ export cần escape nội dung khi hiển thị; tránh render HTML hoặc tự động mở attachment/URL trong payload. Khi sửa message thủ công, giữ nguyên evidence và ghi lại ai thay đổi gì.

## 6. Retry policy, delivery count và retry storm

Retry là cơ chế phục hồi lỗi tạm thời, nhưng retry sai có thể làm sự cố nặng hơn.

### 6.1. Phân biệt lỗi tạm thời và lỗi vĩnh viễn

- Transient error: timeout, rate limit hoặc dependency tạm thời không khả dụng.
- Permanent error: schema sai, event type không hỗ trợ hoặc dữ liệu nghiệp vụ không hợp lệ.
- Security/policy rejection: producer không được phép hoặc message vi phạm contract.

Không retry vô hạn lỗi vĩnh viễn. Đưa message vào DLQ hoặc quarantine theo policy và phát cảnh báo phù hợp.

### 6.2. Backoff và jitter

Dùng exponential backoff và jitter để tránh nhiều consumer retry cùng lúc. Giới hạn tổng retry duration, số lần giao và thời gian xử lý. Không dùng delay quá ngắn khiến poison message tạo vòng lặp tải cao.

### 6.3. Max delivery count

Đặt ngưỡng phù hợp với tính chất workload. Ngưỡng quá cao làm message lỗi chiếm tài nguyên lâu; quá thấp có thể đưa lỗi tạm thời vào DLQ quá sớm.

Ghi nhận delivery count và failure category mà không làm lộ payload nhạy cảm. Kiểm tra semantics của broker: count có thể tăng khi delivery, visibility timeout hoặc redelivery theo cách riêng của nền tảng.

### 6.4. Retry budget và circuit breaker

Khi dependency đang lỗi diện rộng, giảm retry và áp dụng circuit breaker/backpressure. DLQ không nên trở thành nơi đẩy toàn bộ traffic trong lúc broker hoặc consumer quá tải mà không có capacity và retention phù hợp.

## 7. Access control và separation of duties

DLQ thường chứa dữ liệu khó xử lý, có thể có payload gốc cùng metadata. Quyền truy cập cần được phân tách.

### 7.1. Các quyền cần phân biệt

- Publish message.
- Consume message từ queue chính.
- Read/peek message trong DLQ.
- Export hoặc tải payload.
- Sửa message hoặc metadata.
- Redrive/replay.
- Purge/delete message.
- Thay đổi retention, policy hoặc routing.
- Quản trị broker/namespace.

Không cấp quyền quản trị broker chỉ để support xem một message lỗi. Dùng role riêng cho read-only inspection và redrive có phê duyệt.

### 7.2. Least privilege

- Consumer nghiệp vụ không mặc định có quyền đọc DLQ.
- Operator chỉ được truy cập DLQ thuộc service/tenant được giao.
- Redrive identity chỉ được publish về destination cụ thể.
- Purge quyền cao cần approval hoặc dual control với dữ liệu quan trọng.
- Tách quyền thay policy khỏi quyền xử lý message.
- Review group membership và credential định kỳ.

### 7.3. Human access

Truy cập thủ công cần MFA, session ngắn hạn, ticket/change reference và audit. Tránh tải payload về laptop hoặc gửi qua chat/email. Nếu cần phân tích, dùng công cụ nội bộ có redaction và workspace được kiểm soát.

## 8. Tenant isolation và message ownership

Hệ thống multi-tenant cần ngăn tenant hoặc operator của tenant này đọc message của tenant khác.

### 8.1. Tách DLQ

Có thể dùng DLQ riêng theo tenant, service hoặc data classification khi yêu cầu isolation cao. Nếu dùng chung DLQ, cần metadata đáng tin và policy lọc ở server-side; không chỉ dựa vào dashboard filter.

### 8.2. Tenant context

Tenant ID trong payload không phải bằng chứng duy nhất. Liên kết message với tenant dựa trên producer identity, broker permission hoặc context được ký/xác minh theo kiến trúc. Consumer và redrive job cần kiểm tra tenant scope trước khi xử lý.

### 8.3. Redrive đúng tenant

Redrive phải giữ nguyên tenant/resource scope hoặc ánh xạ theo policy được phê duyệt. Không cho operator chọn destination tùy ý. Kiểm tra message không bị chuyển sang queue của tenant khác hoặc môi trường khác.

## 9. Payload privacy, encryption và retention

DLQ có thể giữ message lâu hơn queue chính. Payload thường chứa dữ liệu nghiệp vụ và PII, vì vậy cần phân loại và giới hạn lưu trữ.

### 9.1. Data minimization

- Không đưa password, token hoặc private key vào message.
- Chỉ gửi field cần thiết cho consumer.
- Dùng reference ID để lấy dữ liệu nhạy cảm từ nguồn có authorization.
- Redact payload khi chuyển sang nơi phân tích nếu không cần dữ liệu đầy đủ.
- Không dùng DLQ làm kho lưu trữ nghiệp vụ lâu dài.

### 9.2. Encryption

- Dùng TLS cho kết nối producer/consumer tới broker.
- Bật encryption at rest theo khả năng broker.
- Quản lý KMS/key policy và rotation.
- Giới hạn principal có quyền decrypt/export.
- Bảo vệ backup và archive tương đương DLQ.
- Xác định encryption có áp dụng cho dead-letter subqueue/topic và bản export hay không.

Encryption không thay thế access control. Principal có quyền đọc message thường có thể nhận payload đã giải mã qua API broker.

### 9.3. Retention và deletion

Đặt TTL/retention theo nhu cầu điều tra và quy định dữ liệu. Retention vô hạn làm tăng lượng dữ liệu nhạy cảm và blast radius. Xác định purge policy, backup expiry và quy trình legal hold nếu có.

Xóa message khỏi DLQ không tự động xóa bản sao trong log, archive, backup, data lake hoặc export. Cần quản lý toàn bộ data lifecycle.

### 9.4. Metadata cũng có thể nhạy cảm

Header, correlation ID, tenant ID, routing key và exception detail có thể tiết lộ topology hoặc thông tin cá nhân. Giới hạn metadata và redaction tương ứng.

## 10. Redrive và replay an toàn

**Redrive** đưa message từ DLQ trở lại queue/topic xử lý; **replay** có thể phát lại message từ log hoặc archive. Đây là thao tác có rủi ro vì có thể tạo lại side effect nghiệp vụ.

### 10.1. Rủi ro redrive

- Message vẫn lỗi và quay lại DLQ liên tục.
- Tạo giao dịch trùng lặp hoặc gửi thông báo nhiều lần.
- Replay event cũ sau khi trạng thái nghiệp vụ đã thay đổi.
- Gửi message sang sai queue, tenant hoặc environment.
- Bỏ qua validation/authentication của luồng chính.
- Làm tăng đột biến traffic và quá tải downstream.
- Tái kích hoạt payload độc hại hoặc exploit chưa được vá.

### 10.2. Preflight trước redrive

- Xác định nguyên nhân lỗi và đã khắc phục.
- Xác minh message source, schema và version.
- Kiểm tra tenant, owner và destination.
- Kiểm tra thời điểm và trạng thái nghiệp vụ hiện tại.
- Xác định message đã được xử lý một phần chưa.
- Xác minh idempotency key và duplicate handling.
- Chọn batch size, rate và concurrency.
- Có approval và rollback/stop procedure.
- Lưu số lượng và phạm vi message được redrive.

### 10.3. Redrive theo batch

Không redrive toàn bộ DLQ cùng lúc nếu chưa đánh giá capacity. Dùng batch nhỏ, rate limit và quan sát kết quả. Dừng tự động nếu tỷ lệ lỗi, duplicate hoặc latency vượt ngưỡng.

### 10.4. Không sửa message tùy tiện

Nếu cần sửa payload, dùng transformation có version, review và audit. Lưu hash/reference của message gốc và ghi lại thay đổi. Không thay đổi tenant, amount, destination hoặc business identifier bằng thao tác thủ công không có xác minh.

## 11. Idempotency, ordering và duplicate delivery

Hầu hết hệ thống messaging có thể giao lại message trong một số tình huống. Redrive làm tăng khả năng duplicate.

### 11.1. Idempotency

Consumer nên xử lý duplicate an toàn bằng event ID, idempotency key hoặc inbox/deduplication table. Định nghĩa thời hạn deduplication đủ dài cho retry, retention và redrive window.

Không dùng timestamp hoặc payload hash đơn giản nếu nhiều event hợp lệ có nội dung giống nhau.

### 11.2. Side effect

Các side effect như thanh toán, gửi email, tạo user hoặc cập nhật tồn kho cần cơ chế chống lặp. Nếu consumer đã thực hiện side effect nhưng chưa ack trước khi crash, message có thể được giao lại.

### 11.3. Ordering

Một số queue/topic bảo đảm ordering trong phạm vi nhất định; redrive có thể phá thứ tự hoặc đặt message cũ sau event mới. Xác định partition/group/session key và business invariant. Nếu cần, replay theo sequence hoặc kiểm tra version trước khi áp dụng.

### 11.4. Event version và schema evolution

Message cũ có thể dùng schema không còn được hỗ trợ. Redrive cần compatibility check hoặc migration/transformation có kiểm soát. Không ép consumer mới đọc message cũ mà không xác minh semantics.

## 12. Broker-specific behavior và cấu hình

DLQ semantics khác nhau giữa nền tảng. Cần đọc tài liệu và xác minh cấu hình đang triển khai.

| Nền tảng/kiểu triển khai | Cơ chế thường gặp | Điểm cần rà soát |
|---|---|---|
| Amazon SQS | Redrive policy chuyển message sau max receive count sang DLQ | Source/DLQ ARN, redrive allow policy, retention và quyền redrive |
| RabbitMQ | Dead-letter exchange (DLX) và routing key | Exchange/binding, queue policy, permission và dead-letter cycle |
| Apache Kafka | Dead-letter topic do consumer/framework triển khai | Topic ACL, partition, offset, retention và replay logic |
| Azure Service Bus | Dead-letter subqueue và delivery count | Namespace/entity authorization, max delivery count, TTL và transfer |
| Google Cloud Pub/Sub | Dead-letter topic gắn subscription policy | IAM publisher/subscriber, delivery attempts và subscription config |
| Custom broker/worker | Queue lỗi hoặc parking lot do ứng dụng quản lý | Atomicity, concurrency, retention, audit và redrive code |

Không suy luận rằng cấu hình “DLQ enabled” tự động bảo đảm message được giữ, không mất hoặc chỉ có đúng một lần xử lý. Xác minh semantics về ack, visibility timeout, delivery count, TTL, ordering và redrive theo broker.

### 12.1. Queue policy và cross-account access

Kiểm tra ai có quyền publish vào DLQ, subscribe/consume, purge và thay đổi policy. Với cross-account hoặc cross-project, xác minh principal cụ thể và resource scope; không dùng wildcard chỉ để kết nối nhanh.

### 12.2. Dead-letter cycle

Một số broker có thể tạo vòng lặp nếu DLQ lại dead-letter về chính nó hoặc routing rule sai. Kiểm tra cycle detection, hop limit và policy. Không để message đi vòng qua nhiều queue gây tiêu tốn tài nguyên hoặc khó điều tra.

## 13. DLQ console, export và công cụ vận hành

Công cụ xem message có thể tạo một attack surface riêng. Payload có thể chứa HTML, URL, JSON sâu, file reference hoặc chuỗi gây lỗi UI.

### 13.1. Hiển thị an toàn

- Render payload như text đã escape, không thực thi HTML/script.
- Không tự động fetch URL hoặc mở attachment trong message.
- Giới hạn payload preview và nested depth.
- Redact token, password, PII và secret theo policy.
- Phân biệt metadata do broker tạo với metadata do producer gửi.
- Không cho browser tải toàn bộ DLQ mặc định.

### 13.2. Export

Export tạo bản sao dữ liệu ngoài broker. Kiểm soát format, encryption, destination, retention và quyền download. Ghi audit cho ai export, bao nhiêu message, phạm vi thời gian và nơi lưu.

Không gửi export qua email/chat công cộng hoặc thiết bị cá nhân. Với dữ liệu cần phân tích, ưu tiên workspace được kiểm soát và payload đã redacted.

### 13.3. Admin endpoint

Bảo vệ dashboard và management API bằng strong authentication, MFA, RBAC và network restriction. Không expose broker admin UI ra Internet. Tách quyền xem queue stats khỏi quyền đọc payload và purge.

## 14. Availability, capacity và retention pressure

DLQ có thể đầy nếu consumer lỗi diện rộng hoặc retry policy không hợp lý.

### 14.1. Capacity planning

- Đặt max size hoặc quota.
- Ước lượng message rate và payload size.
- Dự tính backlog trong sự cố downstream.
- Theo dõi storage, partition và throughput.
- Xác định hành vi khi DLQ đầy.
- Không để DLQ dùng chung quota với queue quan trọng nếu điều đó gây starvation.

### 14.2. Khi DLQ đầy

Broker có thể từ chối message, block producer, drop hoặc áp dụng behavior khác tùy nền tảng. Phải hiểu và test. Không giả định message luôn được bảo toàn nếu DLQ đạt quota.

### 14.3. Backpressure

Khi downstream lỗi, giảm consumer concurrency và retry rate. Có thể tạm dừng subscription hoặc áp dụng circuit breaker theo runbook. Tránh redrive khi hệ thống đích chưa phục hồi.

### 14.4. TTL và message expiry

Message cũ có thể không còn hợp lệ về nghiệp vụ. Đặt TTL và chính sách expiry rõ; kiểm tra redrive có giữ hay reset tuổi thọ message theo broker. Không xử lý event hết hạn chỉ vì nó còn nằm trong DLQ.

## 15. Logging, monitoring và audit

### 15.1. Sự kiện cần ghi

- Queue/topic/DLQ ID và source relationship.
- Message ID hoặc hash/reference, không nhất thiết lưu payload.
- Producer/consumer principal và tenant context đã xác minh.
- Delivery count, failure category và thời điểm dead-letter.
- Schema/event version.
- Redrive actor, approval, destination, batch size và result.
- Purge/export event.
- Policy, retention, ACL và encryption configuration changes.
- Backlog, age, storage và retry metrics.

Không log raw payload, token hoặc PII nếu không cần. Correlation ID cần được giới hạn và không dùng như secret.

### 15.2. Dấu hiệu cần cảnh báo

- DLQ depth hoặc oldest-message age tăng bất thường.
- Một producer tạo nhiều poison message.
- Một consumer liên tục fail cùng schema/event type.
- DLQ bị đọc/export bởi principal ngoài baseline.
- Redrive chạy ngoài change window hoặc batch lớn bất thường.
- Message bị purge hàng loạt.
- Queue policy, ACL hoặc retention thay đổi.
- DLQ storage gần quota.
- Message quay vòng giữa queue và DLQ.
- Duplicate side effect sau redrive.

### 15.3. Ứng phó sự cố

1. Xác định queue, DLQ, producer, consumer và thời gian.
2. Tạm dừng redrive hoặc consumer nếu có nguy cơ lặp side effect.
3. Giữ message ID/hash, metadata, audit và failure evidence.
4. Phân loại poison message, transient failure hay security event.
5. Kiểm tra payload có secret/PII hoặc exploit không.
6. Giới hạn quyền truy cập và thu hồi credential bị nghi lộ.
7. Vá consumer/parser hoặc sửa schema/policy.
8. Đối soát side effect, duplicate và ordering.
9. Redrive theo batch sau khi preflight và approval.
10. Xác minh DLQ backlog giảm đúng và không tái phát.
11. Purge/archive theo retention sau khi điều tra hoàn tất.

## 16. Kiểm thử DLQ có phạm vi

Kiểm thử cần xác định broker, queue/topic, DLQ, consumer, tenant, môi trường và giới hạn message. Dùng payload giả, không chứa credential hoặc PII thật. Không tạo backlog hoặc purge message production ngoài kế hoạch.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Routing | Message lỗi vượt delivery threshold | Được chuyển đúng DLQ |
| Retry | Transient và permanent error | Retry/backoff khác nhau theo policy |
| Poison message | Payload sai schema hoặc gây lỗi lặp | Được cô lập, không block queue chính |
| ACL | Principal không có quyền đọc DLQ | Bị từ chối |
| Redrive | Operator không có quyền redrive | Bị từ chối |
| Purge | Xóa message hàng loạt | Cần quyền/approval phù hợp và có audit |
| Tenant isolation | Operator/consumer tenant A đọc DLQ tenant B | Bị chặn |
| Payload privacy | Message có token/PII giả | Không lộ trong UI/log/export |
| UI safety | Payload chứa HTML hoặc URL | Hiển thị như dữ liệu, không thực thi/fetch |
| Retention | Message hết TTL hoặc DLQ đạt quota | Hành vi đúng policy và có alert |
| Encryption | Message lưu/truyền qua broker | Encryption và key policy đúng |
| Redrive destination | Chọn queue/topic ngoài allowlist | Bị từ chối |
| Idempotency | Phát lại cùng event | Không lặp side effect |
| Ordering | Replay message cũ | Không phá invariant nghiệp vụ |
| Schema evolution | Message version cũ | Được xử lý hoặc cách ly có kiểm soát |
| Concurrency | Redrive nhiều batch đồng thời | Không tạo overload hoặc duplicate ngoài dự kiến |
| Monitoring | Backlog, age và failure spike | Alert được kích hoạt |
| Audit | Read/export/redrive/purge | Actor, scope và thời điểm được ghi |

### 16.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm queue/topic hoặc DLQ mới.
- Thay retry count, backoff, TTL hoặc retention.
- Thay broker, namespace, exchange, subscription hoặc routing.
- Thay schema, serializer, consumer hoặc event type.
- Thay IAM/ACL, tenant boundary hoặc operator role.
- Thêm redrive automation, console hoặc export.
- Thay encryption key, backup hoặc storage quota.
- Thay idempotency, ordering hoặc deduplication logic.

Mỗi phát hiện cần gắn queue/DLQ ID, message type, producer/consumer, principal, tenant, policy, bằng chứng và kết quả xác minh lại.

## 17. Ví dụ: DLQ cho đơn hàng và thanh toán

Một nền tảng thương mại điện tử có queue nhận event `OrderPaymentRequested`. Consumer gọi payment service. Nếu dependency tạm thời lỗi, message được retry; sau ngưỡng, message vào DLQ.

### 17.1. Thiết kế có rủi ro

- DLQ dùng chung cho nhiều service và tenant.
- Mọi developer có quyền đọc/export payload.
- Message chứa payment token hoặc thông tin cá nhân đầy đủ.
- Retry count cao và không có backoff.
- Operator có thể redrive toàn bộ DLQ về queue production.
- Consumer không có idempotency key.
- Redrive không kiểm tra trạng thái giao dịch hiện tại.
- Payload được hiển thị dưới dạng HTML trong dashboard.

Những điểm này có thể gây lộ dữ liệu thanh toán, duplicate charge, tenant leakage hoặc tái kích hoạt message độc hại.

### 17.2. Thiết kế an toàn hơn

- Queue/DLQ tách theo domain và phạm vi tenant phù hợp.
- Message chỉ chứa order ID, event ID và reference cần thiết; không chứa payment secret.
- Consumer dùng workload identity và quyền gọi payment operation tối thiểu.
- Retry transient error với backoff/jitter; permanent error đi DLQ sớm.
- DLQ read-only inspection tách khỏi redrive/purge permission.
- Redrive yêu cầu approval, batch nhỏ và destination cố định.
- Consumer deduplicate bằng event/idempotency key và kiểm tra trạng thái order/payment.
- Dashboard escape payload và redacts dữ liệu nhạy cảm.
- Audit read/export/redrive/purge và alert khi backlog tăng.

### 17.3. Luồng xử lý tham khảo

~~~text
Order service
     |
     v
Payment request queue
     |
     v
Payment consumer
     |
     +---- success ----> Ack + record outcome
     |
     +---- transient --> Backoff / retry
     |
     +---- permanent or retry limit
                       |
                       v
                      DLQ
                       |
                Inspect + classify
                       |
                Fix + approve
                       |
                Batch redrive
                       |
                       v
              Payment consumer
                       |
             Idempotency + state check
~~~

### 17.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Producer | Authentication, schema và data minimization |
| Broker | ACL, encryption, retry/dead-letter policy |
| Consumer | Validation, timeout và idempotency |
| DLQ | Tenant isolation, retention và read-only access |
| Operator | MFA, approval, redrive/purge separation |
| Replay | Batch/rate limit, destination allowlist và state check |
| Observability | Redacted log, backlog alert và audit |

## 18. Sai lầm thường gặp

- **Coi DLQ là nơi lưu message vô thời hạn:** tăng lượng dữ liệu nhạy cảm và chi phí.
- **Cho mọi operator đọc payload:** mở rộng quyền xem dữ liệu ngoài nhu cầu.
- **Coi message đã vào DLQ là an toàn:** payload vẫn có thể độc hại hoặc không hợp lệ.
- **Retry vô hạn:** poison message có thể gây tải và tắc queue.
- **Redrive toàn bộ cùng lúc:** tạo overload và duplicate side effect.
- **Không kiểm tra trạng thái nghiệp vụ:** event cũ có thể thực hiện hành động không còn hợp lệ.
- **Không có idempotency:** replay có thể thanh toán/gửi thông báo nhiều lần.
- **Không kiểm soát tenant:** DLQ dùng chung có thể làm lộ message chéo tenant.
- **Để payload chứa credential:** tăng hậu quả khi DLQ bị export hoặc truy cập trái phép.
- **Tin dashboard chỉ hiển thị text:** HTML hoặc URL trong payload có thể gây nguy hiểm nếu render/fetch.
- **Không hiểu broker semantics:** delivery count, TTL, ordering và redrive khác nhau.
- **Purge không audit:** mất bằng chứng điều tra và trách nhiệm.
- **Không kiểm soát destination:** message có thể được redrive sang môi trường hoặc queue sai.
- **Không theo dõi backlog age:** message lỗi có thể nằm lâu hơn retention dự kiến.
- **Coi encryption thay authorization:** principal có quyền đọc vẫn nhận payload plaintext qua broker API.

## 19. Checklist rà soát Dead-letter queue

- [ ] Tất cả queue/topic, DLQ/DLT, retry queue và parking lot được inventory.
- [ ] Mỗi DLQ có owner, source queue, purpose và data classification.
- [ ] Producer/consumer identity và tenant scope được xác minh.
- [ ] Retry policy phân biệt transient và permanent failure.
- [ ] Max delivery count, backoff, jitter và TTL được cấu hình.
- [ ] Poison message được cô lập mà không block queue chính.
- [ ] Payload schema, size, type và nested depth được validate.
- [ ] DLQ read, export, redrive, purge và policy admin là các quyền tách biệt.
- [ ] Tenant isolation áp dụng cho inspect và redrive.
- [ ] Message không chứa credential hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Encryption in transit/at rest và KMS/key policy được kiểm tra.
- [ ] Retention, expiry, quota và deletion policy có owner.
- [ ] Dashboard escape payload, redacts field và không tự động fetch URL.
- [ ] Export có encryption, destination và retention kiểm soát.
- [ ] Redrive có preflight, approval, destination allowlist và batch/rate limit.
- [ ] Consumer có idempotency/deduplication và kiểm tra trạng thái nghiệp vụ.
- [ ] Ordering, schema version và replay compatibility được xác minh.
- [ ] Broker-specific dead-letter semantics và cycle behavior được kiểm tra.
- [ ] Có alert cho backlog, oldest-message age, retry spike, access và purge.
- [ ] Audit ghi actor, scope, message reference, redrive và delete event.
- [ ] Incident response có bước giữ evidence, revoke credential, reconcile và redrive.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Dead-letter queue cô lập message không xử lý được nhưng đồng thời lưu giữ payload có thể nhạy cảm, lỗi hoặc độc hại. Bảo vệ DLQ cần inventory rõ source và destination, retry policy hợp lý, access control tách biệt, tenant isolation, encryption, retention và audit. Redrive phải có preflight, approval, batch limit, idempotency và kiểm tra trạng thái nghiệp vụ để tránh lặp side effect hoặc tái kích hoạt lỗi. Khi DLQ được vận hành như một data store có kiểm soát và một điểm tích hợp đặc quyền, tổ chức có thể điều tra lỗi an toàn mà không tạo thêm đường rò rỉ dữ liệu hoặc gây gián đoạn hệ thống.

