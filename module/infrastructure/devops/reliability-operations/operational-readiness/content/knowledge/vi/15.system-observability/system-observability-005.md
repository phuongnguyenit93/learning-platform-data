# Duy trì mã tương quan qua các bước đồng bộ và bất đồng bộ

Một request của người dùng hiếm khi chỉ đi qua một hàm hoặc một service. Nó có thể đi qua API gateway, service xác thực, service nghiệp vụ, database, message broker, worker, hệ thống thanh toán và tác vụ đối soát. Một số bước hoàn tất ngay trong chuỗi request-response; một số được xử lý sau đó qua queue, scheduler hoặc batch job. Khi sự cố xảy ra, người vận hành cần nối các dấu vết này để trả lời: request bắt đầu ở đâu, đã đi qua những thành phần nào, message nào được tạo ra, worker nào xử lý và kết quả cuối cùng thuộc giao dịch nào.

Mã tương quan (correlation identifier) và trace context giúp duy trì mối liên hệ đó. Tuy nhiên, một mã duy nhất không thể thay thế mọi loại định danh. Trace ID mô tả một trace phân tán; span ID định danh một operation trong trace; request ID nhận diện một lần gọi ở ranh giới API; business correlation ID nối các bước của cùng một quy trình nghiệp vụ; message ID nhận diện một message; job ID nhận diện một công việc dài hạn. Thiết kế đúng cần xác định từng mã dùng để làm gì, được tạo ở đâu, truyền qua ranh giới nào, lưu ở đâu và có thể tin cậy đến mức nào.

## 1. Mục tiêu của correlation và context propagation

Correlation là khả năng liên kết các sự kiện, request, log, span và công việc có liên quan để điều tra một hành trình. Context propagation là việc truyền thông tin ngữ cảnh cần thiết từ thành phần này sang thành phần khác, qua cả lời gọi đồng bộ lẫn bất đồng bộ.

Một thiết kế tốt cần giúp người vận hành:

- Tìm toàn bộ hoạt động thuộc một request hoặc business operation.
- Nối log với trace và metric exemplar khi nền tảng hỗ trợ.
- Theo dõi một message từ lúc producer phát đến lúc consumer xử lý.
- Nối các lần retry, redelivery và dead-letter với công việc ban đầu.
- Xác định bước nào tạo lỗi, bước nào timeout và bước nào hoàn tất.
- Phân biệt các request độc lập cùng gọi một service với nhiều bước thuộc cùng một quy trình.
- Điều tra được sau khi process restart hoặc công việc được xử lý bởi worker khác.
- Truy vết mà không làm lộ dữ liệu nhạy cảm hoặc cho phép người gửi giả mạo danh tính.

Correlation không tự bảo đảm tính đúng đắn nghiệp vụ, idempotency hay quyền truy cập. Một message mang đúng trace ID vẫn có thể được xử lý hai lần; một correlation ID hợp lệ không chứng minh caller được phép thực hiện thao tác. Các cơ chế này cần được thiết kế riêng và liên kết với telemetry.

## 2. Phân biệt các loại định danh

Không nên dùng một trường tên id cho mọi mục đích. Mỗi định danh có vòng đời và phạm vi riêng.

| Định danh | Mục đích | Phạm vi điển hình |
|---|---|---|
| Trace ID | Nhóm các span thuộc một distributed trace | Một trace hoặc một hành trình quan sát |
| Span ID | Định danh một operation/span cụ thể | Một span trong trace |
| Request ID | Nhận diện một lần request tại boundary | Một lần gọi HTTP/RPC |
| Correlation ID | Liên kết các hoạt động thuộc cùng một business flow hoặc workflow | Có thể kéo dài qua nhiều request và job |
| Message ID | Nhận diện một message cụ thể | Một message qua broker và các lần giao lại |
| Job/Task ID | Nhận diện công việc dài hạn | Từ lúc tạo job đến khi hoàn tất/hủy |
| Idempotency key | Ngăn một thao tác logic tạo side effect trùng | Một thao tác nghiệp vụ trong thời hạn quy định |
| Session ID | Liên kết hoạt động trong một phiên | Một session, theo chính sách bảo mật |

Các mã này có thể cùng xuất hiện trong log hoặc trace nhưng không nên gán cùng một giá trị chỉ để thuận tiện.

### Trace ID và span ID

Trace ID nhóm các span mô tả một trace. Span ID nhận diện một operation như xử lý HTTP request, gọi database hoặc publish message. Mỗi span thường có parent span hoặc quan hệ link với span khác. Trace ID không phải business transaction ID và không nên được dùng làm khóa nghiệp vụ.

Theo W3C Trace Context, header traceparent truyền version, trace ID, parent ID và trace flags. Dạng minh họa:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Đây là context quan sát, không phải credential. Không dùng trace ID hoặc trace flags để quyết định quyền truy cập, tenant ownership hay kết quả nghiệp vụ.

### Request ID

Request ID thường được tạo hoặc chuẩn hóa tại API gateway/edge để nhận diện một lần gọi. Nếu client gửi một ID, gateway cần áp dụng policy về độ dài, ký tự và trust. Với request không có ID hợp lệ, gateway có thể tạo ID mới. Request ID hữu ích khi tìm log của một lần gọi cụ thể, nhưng một workflow có thể phát sinh nhiều request độc lập và mỗi request có request ID khác nhau.

### Business correlation ID

Business correlation ID nối nhiều bước của một quy trình nghiệp vụ, ví dụ tạo đơn, xác nhận thanh toán, cập nhật giao hàng và gửi thông báo. Nó có thể tồn tại lâu hơn một trace và đi qua nhiều trace riêng biệt. Giá trị này nên được tạo tại nơi bắt đầu business operation hoặc lấy từ định danh nghiệp vụ đã được chuẩn hóa, tùy policy.

Không nên dùng email, số điện thoại, số thẻ, access token hoặc dữ liệu cá nhân làm correlation ID. Ưu tiên mã ngẫu nhiên hoặc định danh nội bộ không mang ý nghĩa nhạy cảm.

### Message ID và idempotency key

Message ID định danh một bản message cụ thể. Nếu broker redeliver message, message ID thường được giữ nguyên để consumer nhận diện lần giao lại, tùy semantics của broker. Idempotency key lại định danh một thao tác logic có thể được gửi lại qua nhiều request hoặc message. Hai message khác ID có thể cùng đại diện cho một thao tác nghiệp vụ nếu producer tạo lại message; vì vậy không thể dùng message ID thay cho idempotency key trong mọi trường hợp.

## 3. Chọn nơi tạo và quy tắc sở hữu ID

Mỗi loại ID cần có owner và quy tắc tạo rõ ràng. Nếu mọi service tự tạo một correlation ID mới, chuỗi liên kết sẽ bị đứt. Nếu mọi service tin tưởng ID từ bên ngoài mà không kiểm tra, người gửi có thể tạo collision, gây nhiễu điều tra hoặc đưa dữ liệu không phù hợp vào log.

Một quy tắc tham khảo:

- Edge/gateway tạo request ID nội bộ nếu chưa có hoặc ID bên ngoài không đạt policy.
- Instrumentation tạo trace ID và span ID theo tracing SDK.
- Business service tạo business correlation ID khi bắt đầu một workflow mới nếu caller chưa cung cấp ID nghiệp vụ đáng tin cậy.
- Producer tạo message ID cho từng message logic và gắn business correlation ID cùng trace context.
- Job scheduler tạo job ID cho mỗi lần chạy; các bước con giữ job ID đó.
- Consumer giữ message ID và correlation metadata nhận được, đồng thời tạo span mới cho lần xử lý.
- Idempotency key được tạo theo hợp đồng của thao tác và giữ ổn định qua retry.

### Giữ nguyên hay tạo mới?

Không phải mọi ranh giới đều phải giữ nguyên tất cả ID. Ví dụ:

- Request mới của người dùng có request ID mới.
- Một request có thể mở một trace mới hoặc tiếp tục trace được truyền từ caller đáng tin cậy.
- Khi một business flow phát sinh message, correlation ID nghiệp vụ được giữ, message ID mới được tạo và trace context được truyền theo messaging instrumentation.
- Khi một scheduled retry chạy vào ngày hôm sau, job attempt có thể có span/trace mới nhưng vẫn tham chiếu business correlation ID và job ID gốc.
- Một batch xử lý nhiều message có thể có một trace cho batch và liên kết đến context của từng message bằng span links, thay vì giả định tất cả message có cùng một parent.

Quy tắc phải được tài liệu hóa để operator hiểu tại sao các ID giống hoặc khác nhau giữa các bước.

## 4. Truyền trace context qua lời gọi đồng bộ

Với HTTP/RPC đồng bộ, context thường được truyền qua protocol metadata hoặc header. Instrumentation tự động của framework có thể tạo client/server span và inject/extract context. Nếu tự triển khai, cần dùng thư viện tracing chuẩn thay vì tự nối chuỗi header theo cách riêng.

### HTTP

Một luồng HTTP điển hình:

1. Gateway nhận request, xác thực hoặc tạo request ID theo policy.
2. Tracing instrumentation tạo server span hoặc tiếp tục context hợp lệ từ caller.
3. Service xử lý request và ghi log với trace ID, span ID và request ID.
4. Khi gọi service downstream, client instrumentation tạo child span và inject trace context vào request.
5. Service downstream extract context, tạo server span và tiếp tục trace.
6. Response/error được ghi nhận vào span; request ID và business correlation ID được giữ theo quy ước.

Các header traceparent và tracestate thuộc W3C Trace Context. Header correlation nội bộ như X-Request-ID hoặc X-Correlation-ID là quy ước của tổ chức, không có một tên bắt buộc chung. Cần tránh gửi nhiều header có cùng ý nghĩa nhưng giá trị khác nhau.

### RPC

Với gRPC hoặc RPC framework khác, trace context thường được truyền qua metadata/interceptor. Cần kiểm tra cả client interceptor và server interceptor được bật cho mọi service quan trọng. Với streaming RPC, context của kết nối và context của từng message có thể cần quy tắc riêng nếu nhiều operation độc lập chạy trong cùng stream.

### Gọi nội bộ trong cùng process

Khi code chuyển qua thread pool, executor hoặc callback, context có thể bị mất nếu framework không tự truyền context. Cần dùng context propagation mechanism của tracing library hoặc wrapper cho executor. Tránh lưu context vào biến global hoặc static mutable vì request đồng thời có thể ghi đè ngữ cảnh của nhau.

### Kiểm tra trace continuity

Một trace đồng bộ có thể được xem là liên tục khi các span liên quan có cùng trace ID và quan hệ parent-child hợp lý. Không chỉ kiểm tra trace ID: span ID phải duy nhất trong trace, timestamp phải hợp lý và lỗi/latency phải gắn với đúng span. Nếu một service tạo trace mới ngoài ý muốn, cần xác định nguyên nhân: context chưa được extract, instrumentation bị tắt, hoặc ranh giới trust chủ động bắt đầu trace mới.

## 5. Truyền context qua message broker

Bất đồng bộ làm thay đổi vòng đời của context. Producer có thể hoàn tất request trước khi consumer bắt đầu xử lý message. Consumer có thể chạy trên máy khác, process khác hoặc nhiều giờ sau đó. Vì vậy, metadata tương quan phải được lưu cùng message hoặc message envelope để không phụ thuộc bộ nhớ của producer.

### Đặt metadata trong message header/envelope

Một message có thể mang các trường metadata như:

~~~json
{
  "message_id": "msg-7f3a",
  "correlation_id": "flow-91c2",
  "causation_id": "msg-6a10",
  "job_id": null,
  "schema_version": 2,
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
}
~~~

Đây là ví dụ khái niệm. Tên trường và vị trí header/body phụ thuộc broker, serializer và contract của tổ chức. Trace context thường được truyền trong message headers theo messaging instrumentation; metadata nghiệp vụ như correlation ID, message ID và causation ID cần có contract ổn định. Không đưa secret, access token hoặc payload nhạy cảm vào header.

### Producer

Producer nên:

- Tạo message ID ổn định cho message logic.
- Gắn business correlation ID của workflow.
- Gắn causation ID để chỉ ra message hoặc command trực tiếp gây ra message mới nếu nghiệp vụ cần.
- Inject trace context theo chuẩn instrumentation.
- Ghi log publish result, topic/queue, partition/key và message ID.
- Ghi nhận lỗi publish và trạng thái retry mà không tạo message logic trùng ngoài ý muốn.

### Consumer

Consumer nên:

- Extract trace context từ metadata của message.
- Tạo consumer/process span theo semantics của broker và tracing library.
- Ghi log với trace ID, span ID, message ID, correlation ID và consumer name.
- Giữ correlation metadata khi tạo event hoặc message tiếp theo.
- Áp dụng idempotency/deduplication riêng cho side effect.
- Ghi nhận ack/nack, retry, dead-letter và kết quả xử lý.
- Không tin tưởng payload/header tùy ý để cấp quyền hoặc xác định tenant.

### Producer/consumer span và khoảng cách thời gian

Không phải mọi message cần một trace duy nhất kéo dài từ producer đến consumer. Nếu message nằm trong queue nhiều giờ, giữ một trace mở trong suốt thời gian đó có thể làm trace rất dài, khó lưu trữ và khó truy vấn. Tùy tracing semantic convention, có thể tạo producer span ở trace của request phát message và consumer span ở trace xử lý, dùng span link để liên kết hai hoạt động. Với message xử lý ngay, parent-child có thể phù hợp. Với batch/fan-in nhiều message, span links thường biểu đạt quan hệ nhiều nguồn tốt hơn một parent duy nhất.

Điều quan trọng là giữ correlation ID nghiệp vụ và message ID bền vững, đồng thời chọn cách biểu diễn trace phù hợp với thời gian và quan hệ xử lý.

## 6. Duy trì correlation qua retry, redelivery và dead-letter

Retry và redelivery là các tình huống dễ làm đứt hoặc làm sai correlation.

### Retry giữ và thay đổi những gì?

Khi cùng một message được giao lại:

- Message ID thường giữ nguyên.
- Business correlation ID giữ nguyên.
- Idempotency key giữ nguyên cho cùng thao tác logic.
- Delivery attempt hoặc retry count tăng.
- Mỗi attempt có thể tạo span mới; trace context có thể được liên kết với lần xử lý trước theo policy.
- Timestamp của lần nhận và kết quả attempt được ghi riêng.

Nếu retry tạo một message mới, cần phân biệt message ID mới với ID của message gốc, đồng thời dùng causation ID hoặc original message ID để nối quan hệ. Không tạo correlation ID nghiệp vụ mới chỉ vì một attempt thất bại.

### Dead-letter queue

Khi message được chuyển vào DLQ, giữ metadata cần thiết để điều tra: message ID gốc, correlation ID, causation ID, topic nguồn, consumer, số lần thử, lỗi cuối, thời điểm và trace context tham chiếu. Tránh sao chép secret hoặc payload nhạy cảm vào DLQ nếu policy không cho phép.

Quy trình replay cần xác định:

- Replay giữ nguyên message ID hay tạo ID mới theo contract?
- Idempotency store còn retention đủ để chống side effect trùng không?
- Correlation ID và original message ID có được giữ không?
- Trace của lần replay có tạo mới và link về trace ban đầu không?
- Consumer version và schema version nào được dùng?
- Ai phê duyệt replay và cách đối soát kết quả?

Replay là một hành động vận hành có thể tạo side effect. Correlation metadata giúp truy vết nhưng không thay thế kiểm soát quyền và idempotency.

## 7. Duy trì context qua job, scheduler và batch

Các job dài hạn thường không có một request HTTP mở xuyên suốt. Context cần được lưu bền vững khi job được tạo, sau đó được nạp lại khi worker chạy.

### Job metadata

Một job record có thể lưu:

- Job ID ổn định.
- Business correlation ID.
- Parent request ID hoặc source event ID nếu cần truy ngược.
- Trace context được serialize theo contract, nếu có lý do duy trì liên kết trace.
- Tenant/business scope theo dữ liệu định danh đã xác thực.
- Created time, scheduled time, deadline và expiry.
- Job type, schema/version và owner.
- Attempt count, last error và trạng thái.

Không lưu toàn bộ baggage hoặc context không cần thiết vào job store. Chỉ lưu các trường có mục đích, thời hạn và quyền truy cập rõ ràng. Trace context cũ có thể hết ý nghĩa sau thời gian dài; khi worker chạy, có thể tạo trace mới và liên kết bằng correlation ID/job ID hoặc span link.

### Scheduled job và cron

Mỗi lần chạy lịch có thể có execution ID riêng, trong khi job definition ID được giữ ổn định. Ví dụ, cùng một báo cáo chạy mỗi ngày có một job type cố định nhưng mỗi ngày có execution ID mới. Correlation ID có thể đại diện cho một kỳ báo cáo hoặc một yêu cầu nghiệp vụ, tùy phạm vi.

Cần ghi timezone, scheduled time, actual start time và retry attempt để điều tra job chạy trễ hoặc chạy trùng. Không dùng một ID cố định cho mọi lần chạy nếu điều đó làm các execution không phân biệt được.

### Batch và fan-out/fan-in

Một job có thể chia thành hàng nghìn task con. Có thể giữ job ID/correlation ID chung, tạo task ID riêng và trace/span riêng cho mỗi nhóm xử lý. Khi tổng hợp kết quả, ghi nhận các task con thất bại hoặc thiếu.

Nếu batch gom nhiều message có trace context khác nhau, không ép tất cả vào một trace parent. Dùng span links hoặc metadata tham chiếu đến từng nguồn theo khả năng của tracing system. Giữ giới hạn số link và metadata để tránh trace quá lớn.

## 8. Context trong thread pool, reactive flow và process boundary

Context thường bị mất ở nơi code chuyển execution context. Một request có thể bắt đầu trên HTTP thread, tiếp tục qua executor, reactive pipeline, callback và worker. Nếu trace context hoặc correlation fields không được truyền đúng, log sẽ không nối được dù header ban đầu hợp lệ.

### Thread pool và executor

Khi submit task, context cần được capture tại thời điểm submit và restore trong lúc task chạy. Sau khi task hoàn tất, context phải được clear/restore để không rò sang task tiếp theo trên cùng thread. Không đặt correlation ID vào ThreadLocal mà không có cơ chế cleanup đáng tin cậy.

### Reactive programming

Reactive pipeline có thể chuyển thread và thực thi lazy. Cần dùng context mechanism của framework thay vì giả định ThreadLocal luôn tồn tại. Kiểm tra context có còn khi qua operator, scheduler boundary, retry và callback không.

### Process và container boundary

Mọi thông tin cần tồn tại sau restart phải được truyền qua protocol hoặc lưu bền vững. Không dựa vào in-memory map trong producer để worker khác tìm correlation ID. Khi process khởi động lại, log và message metadata vẫn cần đủ để liên kết công việc.

### Context propagation trong ngôn ngữ/runtime

Dùng instrumentation và thư viện chuẩn được hỗ trợ bởi runtime. Tự triển khai propagation cần có test concurrency, nested context, cancellation, exception và cleanup. Một lỗi context leakage có thể khiến log của request A mang ID của request B, gây sai kết luận điều tra và rủi ro riêng tư.

## 9. Causation ID và quan hệ giữa các bước nghiệp vụ

Correlation ID cho biết các hoạt động thuộc cùng một workflow. Causation ID cho biết sự kiện hoặc message nào trực tiếp gây ra bước hiện tại. Hai khái niệm này hữu ích khi một workflow tạo nhiều nhánh.

Ví dụ:

1. Request CreateOrder bắt đầu business flow flow-91c2.
2. Order Service phát OrderCreated với message ID msg-100.
3. Inventory consumer xử lý msg-100 và phát InventoryReserved với message ID msg-101, causation ID là msg-100.
4. Payment consumer xử lý msg-100 và phát PaymentRequested với message ID msg-102, causation ID là msg-100.
5. Khi cả hai nhánh hoàn tất, workflow tiếp tục dựa trên trạng thái của cùng flow-91c2.

Correlation ID nối toàn workflow; causation ID tạo quan hệ nguyên nhân trực tiếp; message ID định danh từng event. Nhờ đó, operator có thể tìm mọi bước của flow và dựng lại thứ tự phát sinh.

Nếu cần biểu diễn đồ thị nghiệp vụ, có thể lưu event lineage hoặc workflow state riêng. Trace không phải event store và không nên được dùng làm nguồn sự thật cho trạng thái nghiệp vụ.

## 10. Trust boundary, validation và bảo vệ dữ liệu

Correlation metadata thường đi qua ranh giới giữa client, gateway, service, broker và đối tác. Không phải mọi nguồn đều đáng tin như nhau.

### Xử lý ID do client cung cấp

Client có thể gửi X-Request-ID hoặc business reference. Gateway cần:

- Kiểm tra độ dài và tập ký tự cho phép.
- Loại bỏ ký tự điều khiển hoặc giá trị có thể gây log injection.
- Giới hạn kích thước để tránh header quá lớn.
- Tạo ID nội bộ nếu thiếu hoặc không hợp lệ.
- Lưu riêng external reference và internal request ID khi cần giữ liên kết.
- Không dùng ID client gửi để xác thực hoặc phân quyền.

Nếu cần chống giả mạo hoặc collision, dùng ID ngẫu nhiên do hệ thống tạo và giữ external correlation reference như metadata đã được chuẩn hóa. Không phản chiếu nguyên văn header không tin cậy vào log hoặc response.

### Baggage và metadata nhạy cảm

W3C Baggage có thể truyền key/value qua nhiều service, nhưng nó làm tăng nguy cơ lộ dữ liệu và tăng kích thước header. Chỉ đưa thuộc tính không nhạy cảm, có cardinality và kích thước được kiểm soát. Không truyền password, token, private key, email, số điện thoại, dữ liệu thanh toán hoặc thông tin cá nhân qua baggage.

Không đưa tenant ID vào baggage rồi coi đó là bằng chứng tenant identity. Tenant authorization phải dựa trên identity đã xác thực và policy của service. Correlation metadata chỉ hỗ trợ quan sát.

### Log injection và cardinality

Escape hoặc sanitize giá trị trước khi ghi log. Giới hạn độ dài và tập ký tự. Không dùng correlation ID hoặc request ID làm metric label nếu mỗi request có giá trị riêng, vì cardinality sẽ tăng theo traffic và làm backend metrics quá tải. Đặt ID trong log/trace; dùng exemplar hoặc liên kết phù hợp để chuyển từ metric sang trace.

## 11. Chuẩn hóa schema log và trace attributes

Mỗi service nên ghi các trường tương quan theo tên chuẩn và kiểu dữ liệu nhất quán. Ví dụ một log event:

~~~json
{
  "timestamp": "2026-12-01T10:15:30.123Z",
  "severity": "INFO",
  "service.name": "order-api",
  "deployment.environment": "production",
  "service.version": "2026.12.01.3",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-71b2",
  "correlation_id": "flow-91c2",
  "message_id": "msg-100",
  "operation": "create-order",
  "event": "order.created"
}
~~~

Các trường trong ví dụ là minh họa. Dùng semantic conventions của OpenTelemetry hoặc quy ước nội bộ đã được tài liệu hóa. Tránh có service ghi traceId, service khác ghi trace_id, service thứ ba ghi traceID mà backend không chuẩn hóa được.

### Trường nên nhất quán

- Service name, environment, version và region.
- Trace ID và span ID theo định dạng chuẩn.
- Request ID và business correlation ID theo quy ước.
- Message ID, job ID, causation/original ID khi áp dụng.
- Operation/event name và outcome.
- Timestamp sự kiện và timestamp ingest nếu cần phân tích freshness.
- Error type/code và retry attempt.

Không phải log nào cũng cần tất cả trường. Chọn tập trường tối thiểu cho mỗi loại sự kiện và bảo đảm trường bắt buộc có mặt ở các boundary quan trọng.

## 12. Correlation trong các tình huống khó

### Fan-out và fan-in

Một request có thể gọi nhiều service song song. Các nhánh thường là child span của operation điều phối. Khi kết quả hội tụ, span join cần ghi rõ nhánh nào thành công, nhánh nào timeout. Nếu nhiều message độc lập tạo ra một kết quả tổng hợp, span links có thể biểu đạt nhiều nguồn.

### Long-running workflow

Một workflow kéo dài nhiều giờ/ngày không nên giữ một span mở liên tục nếu tracing backend không phù hợp với vòng đời đó. Dùng business correlation ID/workflow ID bền vững, tạo trace cho từng execution/step và liên kết chúng bằng ID hoặc span links. Lưu state và transition trong workflow engine hoặc database, không phụ thuộc trace retention.

### External provider

Khi gọi đối tác không hỗ trợ trace context, service vẫn có thể ghi span client-side với provider name, operation và mã tham chiếu được phép. Không giả định provider sẽ trả lại trace ID. Lưu external request reference nếu hợp đồng cho phép và liên kết với correlation ID nội bộ.

### Webhook

Webhook đến có thể không mang trace context gốc hoặc có thể mang metadata không đáng tin cậy. Xác minh chữ ký webhook trước khi tin payload. Tạo request/trace nội bộ mới, giữ provider event ID và business correlation reference sau khi xác thực. Dedupe webhook bằng event ID/idempotency theo hợp đồng.

### Replay và backfill

Replay dữ liệu lịch sử có thể tạo rất nhiều trace và log. Ghi rõ replay run ID, source event ID, original correlation ID và replay attempt. Có thể tạo trace mới cho replay, liên kết về nguồn, đồng thời tách metric replay khỏi traffic người dùng để không làm sai SLI vận hành thông thường.

## 13. Kiểm thử context propagation

Không nên chỉ kiểm tra một request HTTP đơn giản. Cần test qua các ranh giới mà hệ thống thực sự sử dụng.

| Kịch bản | Điều cần xác minh |
|---|---|
| HTTP A gọi HTTP B | Trace ID được truyền; server span có parent hợp lệ; request/correlation ID đúng |
| RPC qua interceptor | Metadata được inject/extract ở client và server |
| Thread pool/executor | Context được capture, restore và cleanup; không rò giữa hai request |
| Reactive scheduler | Context tồn tại qua scheduler/operator boundary |
| Publish/consume message | Trace context và business correlation metadata tồn tại trong message |
| Redelivery/retry | Message ID/correlation ID giữ đúng; attempt tăng; idempotency ngăn side effect trùng |
| DLQ/replay | Original ID và lineage được giữ; replay có run ID/trace mới phù hợp |
| Scheduled job | Job ID/correlation ID tồn tại sau restart và lần chạy lại |
| Batch/fan-in | Nhiều nguồn được liên kết mà không ép sai parent |
| External webhook | Chỉ tin metadata sau xác thực; tạo trace nội bộ đúng |
| Context không hợp lệ | ID quá dài/sai format bị xử lý an toàn; hệ thống tạo ID mới khi cần |
| Concurrent requests | Không có context leakage hoặc ID của request khác trong log |

### Test với canary flow

Tạo một workflow test có ID duy nhất, đi qua API, publish message, consumer, retry có chủ đích và callback. Sau đó truy vấn log/trace theo correlation ID và xác nhận từng bước có mặt, đúng thứ tự logic, đúng outcome. Có thể cố tình làm một consumer chậm hoặc restart worker trong môi trường test để xác minh metadata được lưu bền vững.

### Tiêu chí pass/fail

Định nghĩa trước các điều kiện như:

- Tỷ lệ request quan trọng có trace context hợp lệ.
- Tỷ lệ message/job giữ đủ correlation metadata.
- Tỷ lệ log có trace ID/span ID khi có active context.
- Không có context leakage giữa request đồng thời.
- Retry/replay giữ được lineage và không nhân side effect.
- Không có secret/PII trong baggage hoặc correlation fields.
- Query theo business correlation ID tìm được đầy đủ các bước trong thời gian mục tiêu.

Một số luồng external có thể không hỗ trợ trace context; ghi rõ ngoại lệ và dùng provider event ID hoặc internal correlation mapping.

## 14. Quan sát và truy vấn theo correlation

Correlation chỉ có ích khi operator biết tìm ở đâu và kết quả đủ đầy. Cần tạo saved query hoặc dashboard theo các trường chính:

- Tra cứu trace ID để xem span tree hoặc span links.
- Tra cứu request ID để xem một lần gọi và response.
- Tra cứu business correlation ID để xem toàn bộ workflow.
- Tra cứu message ID/original message ID để theo dõi publish, consume, retry và DLQ.
- Tra cứu job ID/execution ID để xem lịch sử task dài hạn.
- Lọc theo service, environment, version, region và time range.
- Nối deployment marker và incident timeline với hoạt động liên quan.

### Log và trace correlation

Log record nên mang trace ID/span ID khi có context. Tracing backend nên cho phép mở log liên quan từ span hoặc tìm span từ log nếu nền tảng hỗ trợ. Nếu log được gửi bất đồng bộ, giữ event timestamp và ingest timestamp để phân biệt sự kiện xảy ra lúc nào với lúc backend nhận được.

### Sampling và retention

Sampling có thể làm mất một phần trace nhưng không nên làm mất business correlation metadata trong log hoặc workflow store. Nếu trace bị sample out, operator vẫn cần tìm được trạng thái nghiệp vụ qua correlation ID và message/job record. Retention của trace thường ngắn hơn retention của dữ liệu nghiệp vụ; không dựa vào trace để truy vết vô thời hạn.

### Query và cardinality

Correlation ID phù hợp làm điều kiện tìm kiếm log/trace nhưng không phù hợp làm metric label có giá trị duy nhất cho từng request. Đặt giới hạn time range, result size và quyền truy vấn; không tạo dashboard group-by theo mọi correlation ID.

## 15. Các lỗi thiết kế thường gặp

- Dùng trace ID làm business transaction ID: trace có thể bị chia theo thời gian hoặc sampling; workflow vẫn cần ID nghiệp vụ bền vững.
- Tạo correlation ID mới ở mỗi service: các bước không còn nối được với nhau.
- Dùng một ID cho request, message và job: khó phân biệt lần gọi, message logic và execution.
- Chỉ truyền context trong HTTP header: message queue, scheduler và worker không tự nhận được context từ request ban đầu.
- Giữ span mở qua job nhiều ngày: trace quá dài, tốn tài nguyên và khó truy vấn; dùng workflow ID cùng trace cho từng execution.
- Không tăng attempt khi retry: operator không biết một message đã được thử bao nhiêu lần.
- Tạo message ID mới cho redelivery: có thể làm deduplication không nhận ra lần giao lại; tuân theo semantics broker.
- Tin correlation ID client gửi: có thể bị giả mạo, gây log injection hoặc collision.
- Đưa PII/secret vào baggage: dữ liệu lan qua nhiều service và telemetry backend.
- Dùng ID duy nhất làm metric label: cardinality tăng nhanh và làm giảm khả năng quan sát.
- Không cleanup ThreadLocal/context: log của request sau có thể mang ID của request trước.
- Ép batch nhiều nguồn vào một parent span: quan hệ nhân quả bị biểu diễn sai; dùng links khi phù hợp.
- Dựa vào trace để chống xử lý trùng: tracing không thay thế idempotency hoặc transaction.
- Không kiểm thử DLQ/replay: metadata có thể mất đúng lúc cần điều tra nhất.

## 16. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận correlation metadata được duy trì qua các ranh giới quan trọng và có thể dùng trong điều tra thực tế.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| ID contract | Định nghĩa trace/request/correlation/message/job/idempotency ID và owner | Mỗi ID có mục đích và vòng đời rõ không? |
| Propagation map | HTTP, RPC, thread, queue, worker, scheduler, webhook và external boundary | Context đi qua mọi bước quan trọng bằng cách nào? |
| Instrumentation | SDK, interceptor, middleware, producer/consumer instrumentation | Trace context có được inject/extract tự động và nhất quán không? |
| Message/job metadata | Header/envelope, durable job record, retry/DLQ lineage | Metadata có tồn tại sau restart và redelivery không? |
| Log schema | Trace/span/request/correlation/message/job fields | Operator có thể truy vấn và nối tín hiệu không? |
| Trust/privacy | Validation, baggage policy, redaction, length/cardinality limits | Metadata không tin cậy hoặc nhạy cảm có bị loại bỏ/bảo vệ không? |
| Async semantics | Producer/consumer spans, links, causation và fan-in | Quan hệ bất đồng bộ có được biểu diễn đúng không? |
| Test evidence | Canary flow, concurrency, retry, replay, context-loss test | Có chứng minh context không bị mất hoặc rò giữa request không? |
| Queryability | Saved query, dashboard, retention và correlation search | Operator có tìm được toàn workflow trong thời gian mục tiêu không? |
| Operations | Runbook, owner, alert và incident example | Người trực biết bắt đầu điều tra từ ID nào không? |

Bằng chứng nên gồm propagation diagram, schema log, cấu hình instrumentation, message contract, test report, truy vấn mẫu, dashboard và ví dụ canary flow đã hoàn tất. Ghi rõ môi trường, phiên bản SDK/collector, loại transport và các external boundary không hỗ trợ propagation.

### Câu hỏi review trước go-live

- Mỗi loại ID có định nghĩa, owner, nơi tạo và vòng đời rõ ràng chưa?
- Gateway có chuẩn hóa request ID và xử lý external ID không tin cậy không?
- Trace context có được truyền qua HTTP/RPC và middleware không?
- Context có bị mất khi qua thread pool, reactive scheduler hoặc callback không?
- Producer có lưu trace context và business correlation metadata trong message không?
- Consumer có giữ message ID, correlation ID, causation ID và attempt metadata không?
- Retry, redelivery, DLQ và replay có giữ lineage và idempotency đúng không?
- Job/scheduler/batch có lưu metadata bền vững sau restart không?
- Fan-out/fan-in và long-running workflow có dùng span links hoặc trace mới phù hợp không?
- Baggage và correlation fields có tránh secret, PII và cardinality cao không?
- Log, trace và query backend có thể nối các bước bằng correlation ID không?
- Đã kiểm thử concurrent request, context leakage, context invalid và async replay chưa?

## 17. Checklist duy trì mã tương quan trước go-live

1. Đã phân biệt trace ID, span ID, request ID, business correlation ID, message ID, job ID và idempotency key chưa?
2. Mỗi ID có owner, quy tắc tạo, định dạng, phạm vi và retention chưa?
3. Gateway có validate/normalize external request ID và tạo internal ID khi cần không?
4. HTTP/RPC instrumentation có inject/extract trace context xuyên suốt không?
5. Thread pool, executor, reactive flow và callback có capture/restore/cleanup context không?
6. Message envelope/header có trace context và business metadata cần thiết không?
7. Consumer có ghi nhận message ID, attempt, causation và kết quả xử lý không?
8. Retry, redelivery, DLQ và replay có giữ lineage và chống side effect trùng không?
9. Job, scheduler và batch có lưu metadata bền vững qua restart không?
10. Long-running workflow và fan-in có mô hình trace phù hợp, không giữ span mở quá lâu không?
11. Trust boundary, baggage, log injection, PII/secret và cardinality có được kiểm soát không?
12. Log/trace schema và saved query có hỗ trợ tìm theo các ID quan trọng không?
13. Đã chạy canary flow qua sync và async, xác minh đầy đủ từng bước chưa?
14. Đã kiểm thử context leakage, retry, restart, replay và external boundary chưa?
15. Runbook nêu cách bắt đầu điều tra theo request/correlation/message/job ID chưa?
16. Các ngoại lệ và giới hạn propagation có owner và bằng chứng chấp nhận phù hợp không?

Duy trì mã tương quan qua các bước đồng bộ và bất đồng bộ giúp người vận hành nối được một hành trình từ request đầu tiên đến message, worker và kết quả cuối. Khi từng ID có mục đích rõ, context được truyền và lưu bền vững, trust boundary được kiểm soát và canary flow chứng minh khả năng truy vấn đầu cuối, ORR có thể xác nhận observability đủ hỗ trợ điều tra sự cố production.

