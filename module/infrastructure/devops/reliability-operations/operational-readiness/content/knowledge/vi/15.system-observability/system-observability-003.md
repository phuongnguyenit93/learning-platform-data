# Chuẩn hóa log có cấu trúc và ngữ cảnh chẩn đoán

Khi một request đi qua API gateway, Order Service, Payment Service, database và message broker, mỗi thành phần có thể ghi log theo một định dạng khác nhau. Một nơi ghi thời gian theo giờ địa phương, nơi khác dùng UTC; một nơi ghi mã request, nơi khác chỉ có message tự do; lỗi được ghi ở nhiều tầng nhưng không có định danh chung. Khi xảy ra sự cố, người trực phải tìm kiếm thủ công và khó xác định các log nào thuộc cùng một giao dịch.

**Structured logging (ghi log có cấu trúc)** là cách ghi sự kiện dưới dạng các trường dữ liệu có tên và kiểu rõ ràng, thay vì chỉ tạo một chuỗi văn bản tự do. **Diagnostic context (ngữ cảnh chẩn đoán)** là tập thông tin giúp đặt sự kiện vào đúng dịch vụ, phiên bản, request, trace, dependency và trạng thái xử lý.

Trong Operational Readiness, chuẩn hóa log giúp nhóm điều tra sự cố nhanh, liên kết được hoạt động giữa nhiều thành phần, phân biệt lỗi ứng dụng với lỗi dependency và cung cấp bằng chứng có thể tìm kiếm. Log cần đủ ngữ cảnh để chẩn đoán, đồng thời phải kiểm soát dữ liệu nhạy cảm, dung lượng, quyền truy cập và thời hạn lưu giữ.

## 1. Log là sự kiện có thể truy vấn

Log ghi lại điều đã xảy ra tại một thời điểm: request được tiếp nhận, quyền truy cập bị từ chối, transaction commit, message được xử lý, dependency timeout hoặc cấu hình được tải lại.

Một dòng log dạng văn bản như:

~~~text
Payment failed for order 123 after 2000 ms
~~~

có thể đọc được, nhưng khó truy vấn nhất quán nếu các service dùng cách diễn đạt khác nhau. Log có cấu trúc biểu diễn cùng thông tin thành các trường:

~~~json
{
  "timestamp": "2026-12-01T09:15:30.245Z",
  "severity": "ERROR",
  "event_name": "payment.authorize",
  "message": "Payment authorization failed",
  "service": {
    "name": "order-api",
    "version": "2.4.1"
  },
  "deployment": {
    "environment": "production"
  },
  "order_ref": "ord-7f31",
  "duration_ms": 2000,
  "outcome": "timeout"
}
~~~

Ví dụ này cho phép truy vấn theo service, version, event, outcome hoặc khoảng thời gian mà không cần phân tích chuỗi message. Các trường và tên thuộc tính trong hệ thống thực tế cần tuân theo một schema chung đã chọn.

Log có cấu trúc không bắt buộc phải lưu dưới JSON. Có thể dùng protobuf, binary format hoặc định dạng log event của nền tảng. Điều quan trọng là trường có tên, kiểu dữ liệu ổn định và semantics được thống nhất.

## 2. Phân biệt message với các trường dữ liệu

Message giải thích sự kiện bằng ngôn ngữ dễ đọc. Các field cung cấp dữ liệu ổn định để máy có thể lọc, nhóm và đối chiếu.

Ví dụ, message “Database connection timed out” nên đi kèm:

- service và phiên bản phát sinh.
- môi trường, region và workload.
- tên dependency hoặc database pool.
- loại thao tác.
- thời gian chờ thực tế và timeout được cấu hình.
- error type hoặc mã lỗi đã chuẩn hóa.
- trace ID, span ID hoặc request ID nếu có.
- outcome và trạng thái retry.

Không nhúng mọi thông tin vào message rồi kỳ vọng hệ thống log có thể trích xuất chính xác bằng regex. Message có thể thay đổi để dễ đọc; field machine-readable nên giữ tên và kiểu ổn định.

## 3. Thiết kế schema log dùng chung

Một schema chung giúp nhiều service ghi log theo cùng quy ước. Nên chia field thành các nhóm để người phát triển biết thông tin nào bắt buộc, thông tin nào chỉ xuất hiện ở một số sự kiện.

| Nhóm | Trường thường dùng | Mục đích |
|---|---|---|
| Thời gian | timestamp, observed_timestamp | Thời điểm sự kiện xảy ra và thời điểm collector quan sát |
| Mức độ | severity, severity_text | Mức nghiêm trọng và cách hiển thị |
| Nguồn phát | service.name, service.version, service.instance.id | Xác định service và instance |
| Môi trường | deployment.environment, region, cluster, namespace | Khoanh vùng phạm vi |
| Sự kiện | event.name, event.domain, event.action | Phân loại sự kiện ổn định |
| Kết quả | outcome, status, error.type | Thành công, thất bại, bị từ chối hoặc timeout |
| Request | request.id, http.request.method, http.route, http.response.status_code | Tìm hoạt động của request |
| Tracing | trace_id, span_id, trace_flags | Liên kết log với trace phân tán |
| Dependency | dependency.name, peer.service, db.system, messaging.system | Xác định hệ thống liên quan |
| Thời lượng | duration_ms, queue_wait_ms, retry_count | Phân tích độ trễ và số lần thử |
| Lỗi | exception.type, exception.message, exception.stacktrace | Điều tra nguyên nhân kỹ thuật |
| Phiên bản cấu hình | config.revision, schema.version | Xác định trạng thái cấu hình và contract |

Đây là bộ trường tham khảo. Không phải mọi log đều cần mọi field. Nên định nghĩa required fields theo loại sự kiện, ví dụ log request completion cần service, timestamp, route, outcome và duration; log khởi động cần service, version, instance và config revision.

### Chọn một quy ước đặt tên

Tên field cần:

- Có nghĩa rõ và không phụ thuộc vào cách viết riêng của một ngôn ngữ.
- Dùng nhất quán giữa service và pipeline.
- Có kiểu dữ liệu ổn định, ví dụ duration là số millisecond chứ không lúc là chuỗi “2s”, lúc là số 2000.
- Tránh nhiều alias cho cùng một ý nghĩa như reqId, requestId và request_id.
- Có tài liệu mô tả nguồn, semantics, đơn vị và điều kiện xuất hiện.

Có thể áp dụng OpenTelemetry semantic conventions hoặc một schema nội bộ tương thích với chuẩn đó. Nếu chọn schema nội bộ, cần quy định cách ánh xạ tới nền tảng logging, tracing và SIEM để tránh mỗi hệ thống phải đoán tên field.

## 4. Thời gian và đồng bộ clock

Timestamp cần có timezone rõ ràng. Với hệ thống phân tán, nên ghi thời gian theo UTC ở định dạng chuẩn như RFC 3339:

~~~text
2026-12-01T09:15:30.245Z
~~~

Một log record có thể cần phân biệt:

- **Event timestamp:** thời điểm ứng dụng ghi nhận sự kiện xảy ra.
- **Observed timestamp:** thời điểm collector hoặc backend nhận được record.

Hai thời điểm khác nhau giúp phát hiện log đến trễ, queue bị nghẽn hoặc clock của node bị lệch. Không nên thay event timestamp bằng thời điểm ingest vì sẽ làm sai thứ tự điều tra.

Để đối chiếu sự kiện giữa nhiều node, cần đồng bộ thời gian bằng cơ chế như NTP hoặc dịch vụ time synchronization của nền tảng. Clock skew có thể làm log trông như xảy ra sai thứ tự dù request thực tế có trình tự khác. Với quan hệ nhân quả, trace/span và sequence number thường đáng tin hơn việc chỉ sắp xếp theo timestamp.

## 5. Ngữ cảnh dịch vụ và runtime

Mỗi log nên xác định được nơi phát sinh. Các trường nguồn phát thường gồm:

- service.name: tên ổn định của dịch vụ.
- service.version: version hoặc release đang chạy.
- service.instance.id: định danh instance nếu cần điều tra ở mức instance.
- deployment.environment: production, staging hoặc môi trường tương ứng.
- region, availability zone, cluster, namespace hoặc workload.
- host.name, container.id hoặc pod.name khi nền tảng cần phân tích tới node.

Không nên dùng hostname hoặc pod name làm thay thế service identity. Instance có thể thay đổi liên tục trong autoscaling; service name và version cần ổn định để tổng hợp xu hướng.

Version metadata đặc biệt hữu ích khi một lỗi chỉ xuất hiện ở canary hoặc một region. Nếu log không có version/release context, nhóm khó so sánh hành vi giữa bản mới và bản trước.

## 6. Liên kết log với request và distributed trace

Một request có thể đi qua nhiều service. Để ghép các log thuộc cùng hành trình, cần truyền ngữ cảnh tương quan xuyên suốt các ranh giới mạng và xử lý bất đồng bộ.

Ba loại định danh thường gặp:

- **Request ID:** định danh một request ở một ranh giới hoặc service. Một request đi qua nhiều service có thể được tạo lại nếu không có quy ước truyền tiếp.
- **Correlation ID:** định danh một hành trình nghiệp vụ hoặc chuỗi thao tác liên quan. Phạm vi có thể rộng hơn một HTTP request.
- **Trace ID:** định danh một distributed trace gồm nhiều span qua các service.

Không nên dùng ba loại ID này thay thế lẫn nhau nếu semantics khác nhau. Hãy xác định nguồn tạo, phạm vi, cách truyền và thời hạn sử dụng của từng ID.

### Trace ID và Span ID

Trace ID giúp liên kết log với toàn bộ trace; span ID xác định thao tác cụ thể trong trace. Khi ứng dụng nhận context tracing, log trong phạm vi span nên mang trace ID và span ID tương ứng.

Với W3C Trace Context, header traceparent truyền trace context qua HTTP. Các thư viện instrumentation thường tự động trích xuất và inject context. Nếu tự triển khai, cần tuân thủ định dạng và kiểm tra dữ liệu đầu vào; không tin một trace header bên ngoài như danh tính đã xác thực.

Khi request chuyển sang message queue, trace context cần được đưa vào message metadata để consumer tiếp tục trace. Nếu context bị mất ở ranh giới queue, log producer và consumer khó nối lại thành cùng một hành trình.

### Không đưa ID có cardinality cao vào mọi metric

Trace ID, request ID và user ID phù hợp với log hoặc trace để điều tra từng giao dịch. Không nên dùng chúng làm metric label vì mỗi giá trị tạo một time series riêng, làm tăng cardinality và chi phí monitoring.

## 7. Ghi event name ổn định

Event name mô tả loại sự kiện, không phải câu văn tự do. Tên nên ổn định qua các phiên bản để có thể truy vấn lịch sử.

Ví dụ:

- order.created
- order.payment_requested
- payment.authorization_failed
- database.connection_acquired
- config.reload_failed
- consumer.message_processed
- authentication.access_denied

Một event record nên phân biệt:

- event.name: loại sự kiện.
- event.action: hành động cụ thể.
- outcome: kết quả.
- reason hoặc error.type: lý do nếu thất bại.
- entity reference: đối tượng nghiệp vụ liên quan ở dạng không nhạy cảm.

Không nên đưa giá trị động như order ID vào event name. Hãy để order reference ở field riêng để truy vấn theo event type vẫn hiệu quả.

## 8. Severity và cách dùng log level

Log level giúp người vận hành ưu tiên điều tra. Mỗi service cần quy định cùng một semantics để tránh nơi ghi INFO cho lỗi nghiêm trọng, nơi khác ghi ERROR cho sự kiện bình thường.

| Mức | Khi nào dùng | Ví dụ |
|---|---|---|
| TRACE | Chi tiết rất sâu, thường chỉ bật có kiểm soát | Bước nội bộ của thuật toán |
| DEBUG | Thông tin phục vụ phát triển hoặc điều tra có mục tiêu | Quyết định chọn nhánh xử lý |
| INFO | Sự kiện vận hành bình thường đáng ghi nhận | Service started, deployment revision loaded |
| WARN | Bất thường có thể tự phục hồi hoặc chưa gây lỗi trực tiếp | Retry thành công sau một timeout |
| ERROR | Một thao tác hoặc request thất bại cần điều tra | Database operation thất bại sau retry |
| FATAL | Tiến trình không thể tiếp tục hoạt động an toàn | Không tải được cấu hình bắt buộc khi startup |

Không log mọi request thành ERROR chỉ vì status code thuộc nhóm 4xx. Một request bị từ chối do validation hoặc authorization có thể là hành vi dự kiến. Ngược lại, một HTTP 200 có thể che giấu lỗi nghiệp vụ nếu response báo xử lý không thành công.

Severity cần phản ánh mức độ của sự kiện tại thành phần phát log. Alerting nên được thiết kế dựa trên SLI, tỷ lệ, thời gian và tác động người dùng; không nên gửi page cho mọi dòng ERROR.

## 9. Ghi lỗi và exception có thể điều tra

Khi ghi lỗi, nên có:

- error.type hoặc exception.type ổn định.
- error.code nếu ứng dụng có mã lỗi chuẩn.
- message đã làm sạch, không chứa secret hoặc payload nhạy cảm.
- stack trace ở nơi có giá trị chẩn đoán.
- dependency và operation liên quan.
- retry_count, timeout_ms hoặc trạng thái circuit breaker khi phù hợp.
- trace ID, span ID, request ID.
- outcome và bước xử lý cuối cùng.

Tránh ghi cùng một exception và stack trace ở mọi tầng rồi tạo hàng chục log ERROR cho một lỗi duy nhất. Nên chọn tầng chịu trách nhiệm xử lý hoặc kết thúc thao tác để ghi lỗi đầy đủ; các tầng khác có thể bổ sung context ở mức phù hợp mà không nhân bản stack trace.

Nếu exception được bắt rồi xử lý thành công bằng retry hoặc fallback, log có thể ở WARN hoặc INFO tùy tác động. Cần ghi rõ lần thử và kết quả cuối để phân biệt lỗi tạm thời với request thất bại.

Không nuốt exception mà không có log hoặc metric. Nếu lỗi được chuyển lên tầng trên, cần tránh log rồi throw lại nhiều lần nếu không có thêm thông tin hữu ích.

## 10. Message template và dữ liệu có kiểu

Nên dùng message template với placeholder và argument có cấu trúc thay vì nối chuỗi thủ công.

Ví dụ:

~~~text
Payment authorization failed for order {order_ref} after {duration_ms} ms
~~~

Logger có thể lưu message template và arguments riêng để backend truy vấn theo duration hoặc order reference. Tránh tạo template khác nhau cho từng giá trị động, vì điều đó làm tăng số message pattern và khó tổng hợp.

Các field số nên lưu dưới dạng number; boolean dưới dạng boolean; danh sách có cấu trúc dưới dạng array khi schema cho phép. Không lưu mọi giá trị thành chuỗi nếu sau này cần tính toán hoặc lọc theo range.

Không dùng raw SQL query chứa literal data làm field log. Nếu cần điều tra database, ghi operation, bảng hoặc query fingerprint đã được kiểm soát, thời lượng, rows affected và error code; tránh ghi parameter nhạy cảm.

## 11. Ngữ cảnh trong xử lý bất đồng bộ

Context dễ bị mất khi công việc rời khỏi request thread:

- Executor hoặc thread pool.
- Message broker và consumer.
- Scheduled job.
- Callback hoặc future/promise.
- Workflow engine.
- Batch processing.

Nếu trace ID, correlation ID hoặc tenant context chỉ nằm trong thread-local storage, nó có thể không được truyền sang worker khác. Cần dùng cơ chế context propagation của framework hoặc truyền metadata tường minh qua task/message.

Với message, metadata có thể gồm:

- traceparent/tracestate nếu dùng W3C Trace Context.
- correlation_id hoặc business operation ID.
- message_id và causation_id.
- event_name và schema_version.
- producer service/version.

Không đưa toàn bộ context từ request vào message một cách máy móc. Chỉ truyền field cần thiết, có giới hạn kích thước và phân loại dữ liệu. Baggage có thể đi qua nhiều service; không đưa token, email, số điện thoại hoặc thông tin bí mật vào baggage.

Khi worker xử lý message, log cần phân biệt thời điểm nhận, bắt đầu xử lý, retry, hoàn tất hoặc dead-letter. Điều này giúp phân tích queue wait time và processing time riêng biệt.

## 12. Context nghiệp vụ có giới hạn

Ngữ cảnh nghiệp vụ giúp xác định giao dịch nào bị ảnh hưởng, nhưng cần giảm thiểu dữ liệu nhạy cảm.

Có thể dùng:

- order_ref hoặc payment_operation_id dạng opaque.
- tenant_ref đã được chuẩn hóa hoặc pseudonymized.
- workflow_id, job_id hoặc message_id.
- loại giao dịch và trạng thái.
- currency và amount bucket nếu thật sự cần cho điều tra và được policy cho phép.

Tránh ghi:

- Password, API key, access token, refresh token hoặc session cookie.
- Private key, secret value hoặc connection string có credential.
- Số thẻ thanh toán đầy đủ, CVV hoặc dữ liệu xác thực nhạy cảm.
- Nội dung request/response đầy đủ nếu có thông tin cá nhân.
- Email, số điện thoại, địa chỉ hoặc định danh cá nhân khi không cần thiết.
- SQL parameter hoặc payload chứa dữ liệu nhạy cảm.

Nếu cần liên kết tới bản ghi người dùng, ưu tiên ID nội bộ không trực tiếp nhận diện và áp dụng quyền truy cập log phù hợp. Hash không tự động làm dữ liệu vô danh nếu không gian giá trị nhỏ hoặc có thể dò ngược.

## 13. Bảo vệ dữ liệu nhạy cảm trong log

Log thường được tập trung về một hệ thống có nhiều người dùng và thời hạn lưu dài. Vì vậy, log có thể trở thành nơi rò rỉ dữ liệu nếu ứng dụng ghi quá nhiều.

Các nguyên tắc:

1. **Data minimization:** chỉ ghi dữ liệu cần cho vận hành và điều tra.
2. **Classification:** xác định field nào public, internal, confidential hoặc restricted.
3. **Redaction at source:** làm sạch trước khi ghi, không chỉ dựa vào filter ở pipeline.
4. **Access control:** phân quyền theo team, môi trường và mục đích.
5. **Encryption:** bảo vệ log khi truyền và khi lưu.
6. **Retention:** lưu đủ thời gian cần thiết, sau đó xóa theo policy.
7. **Audit:** ghi nhận truy cập, export và thay đổi quyền trên hệ thống log.
8. **Incident handling:** có quy trình xử lý khi phát hiện secret hoặc dữ liệu nhạy cảm đã bị ghi.

Redaction ở pipeline là lớp phòng vệ bổ sung. Nếu secret đã được gửi qua collector hoặc nằm trong buffer, dữ liệu có thể đã đi qua nhiều nơi. Tốt nhất là không ghi secret từ đầu.

Khi phát hiện credential bị log, cần coi đó là khả năng lộ credential: đánh giá phạm vi, thu hồi/rotate nếu cần, giới hạn quyền truy cập log và xử lý bản sao theo quy trình security incident. Xóa một dòng trong dashboard không đồng nghĩa mọi bản sao đã bị loại bỏ.

## 14. Cardinality, kích thước và chi phí log

Log có cấu trúc giúp truy vấn tốt hơn nhưng cũng có thể tạo chi phí lớn nếu field không được kiểm soát.

Các nguyên nhân làm log phình to:

- Ghi toàn bộ request/response body.
- Lặp stack trace ở nhiều tầng.
- Ghi mỗi lần retry ở ERROR dù request cuối cùng thành công.
- Dùng ID duy nhất làm tên event hoặc message template.
- Ghi DEBUG liên tục trong production.
- Không lọc health check hoặc traffic không có giá trị điều tra.
- Lưu log trùng lặp từ sidecar và application.

Cardinality thường là vấn đề trực tiếp với metric label; với log, số lượng field/value khác nhau vẫn ảnh hưởng index, dung lượng và chi phí tìm kiếm. Nên tránh tạo field động không giới hạn như tên file đầy đủ chứa UUID hoặc raw URL có query parameter.

Có thể dùng:

- Log level theo môi trường và chính sách.
- Sampling cho log thành công có tần suất cao.
- Giữ đầy đủ log lỗi quan trọng hoặc sự kiện bảo mật theo policy.
- Rate limit hoặc aggregation cho thông điệp lặp.
- Giới hạn kích thước record và payload.
- Retention theo loại log và yêu cầu pháp lý.
- Pipeline loại bỏ field không cần thiết sau khi kiểm tra.

Sampling phải có chủ đích. Không nên lấy mẫu ngẫu nhiên khiến toàn bộ log của một trace bị mất ngữ cảnh. Có thể dùng trace-based sampling hoặc giữ log của request lỗi theo chính sách, đồng thời ghi rõ tỷ lệ lấy mẫu để người điều tra hiểu độ bao phủ.

## 15. Phân biệt application log, audit log và security event

Ba loại log có mục tiêu và yêu cầu khác nhau:

| Loại | Mục đích | Ví dụ | Yêu cầu đặc biệt |
|---|---|---|---|
| Application log | Chẩn đoán hành vi và lỗi ứng dụng | Request timeout, cache miss, job completed | Tìm kiếm, correlation, retention vận hành |
| Audit log | Ghi nhận hành động có ý nghĩa kiểm toán | Ai thay đổi quyền, ai xóa tài nguyên | Toàn vẹn, actor, action, target, timestamp, truy cập hạn chế |
| Security event | Phát hiện và điều tra hoạt động đáng ngờ | Login thất bại bất thường, privilege escalation | Phân loại rủi ro, chuyển SIEM, bảo toàn bằng chứng |

Không nên dùng application log thay thế audit log cho hành động quản trị quan trọng. Log ứng dụng có thể bị thay đổi hoặc mất theo vòng đời workload; audit trail cần cơ chế bảo vệ và lưu giữ phù hợp hơn.

Một sự kiện có thể cần được ghi ở nhiều hệ thống với mục đích khác nhau, nhưng cần tránh tạo bản sao không kiểm soát và bảo đảm dữ liệu nhạy cảm được xử lý thống nhất.

## 16. Chuẩn hóa log pipeline

Pipeline thu thập log cần giữ nguyên semantics của field và cung cấp metadata về quá trình ingest.

Một luồng điển hình:

~~~mermaid
flowchart LR
    A[Application / Runtime] --> B[Structured log record]
    B --> C[Local collector / agent]
    C --> D[Parse and validate]
    D --> E[Redact and enrich]
    E --> F[Buffer / transport]
    F --> G[Central log platform]
    G --> H[Search / dashboard / alert / archive]
~~~

Các bước cần kiểm soát:

- Parser nhận diện đúng format và schema version.
- Timestamp giữ đúng event time và timezone.
- Severity và field type không bị chuyển đổi sai.
- Enrichment thêm service/environment metadata từ nguồn tin cậy.
- Redaction không làm hỏng field cần điều tra.
- Buffer xử lý được khi backend tạm thời không sẵn sàng.
- Retry và backpressure không làm ứng dụng bị treo vì logging.
- Record lỗi định dạng được đưa vào quarantine hoặc dead-letter để điều tra.
- Pipeline không âm thầm loại bỏ log quan trọng khi vượt quota.

Logging nên có khả năng fail safely. Nếu backend log ngừng hoạt động, ứng dụng production không nên block request vô hạn chỉ để chờ ghi log. Cần giới hạn buffer, thời gian chờ và chính sách drop theo mức độ; audit/security log có thể cần một cơ chế bảo đảm khác với debug log thông thường.

## 17. Schema evolution cho log

Schema log có thể thay đổi khi service thêm field hoặc đổi cách biểu diễn. Cần quản lý thay đổi để dashboard, alert và query cũ không bị hỏng.

Nguyên tắc:

- Thêm field optional trước khi consumer phụ thuộc vào field đó.
- Không đổi kiểu hoặc semantics của field đang được truy vấn nếu chưa có migration plan.
- Dùng schema version hoặc pipeline mapping khi cần chuyển đổi.
- Giữ khả năng đọc log lịch sử trong retention period.
- Cập nhật dashboard, alert, parser và data export cùng release.
- Kiểm tra cả producer mới với consumer/pipeline cũ trong thời gian rollout.

Ví dụ, đổi duration_ms từ number sang chuỗi “250ms” có thể làm truy vấn percentile và alert so sánh số thất bại. Nếu cần đổi định dạng, có thể thêm field mới, dual-write trong thời gian chuyển tiếp rồi ngừng field cũ sau khi consumer đã cập nhật.

Không nên tái sử dụng tên field cũ với ý nghĩa khác. Tên field ổn định nhưng semantics thay đổi là nguồn gây sai lệch khó phát hiện.

## 18. Kiểm tra chất lượng log

Log schema cần được kiểm tra tự động giống API contract. Có thể áp dụng:

- Unit test cho logger wrapper và redaction.
- Schema validation cho required fields, type, format và enum.
- Contract test giữa producer và pipeline parser.
- Test context propagation qua HTTP và message queue.
- Test exception logging để không lộ secret.
- Test timestamp UTC và event/observed time.
- Test sampling, rate limiting và buffer behavior.
- Test dashboard/query sau khi schema thay đổi.

Một số tiêu chí có thể theo dõi:

- Tỷ lệ log record hợp lệ theo schema.
- Tỷ lệ record thiếu service/version/environment.
- Tỷ lệ request có trace context hợp lệ.
- Tỷ lệ lỗi parser và record bị quarantine.
- Log delivery lag và drop count.
- Buffer utilization và retry count.
- Tỷ lệ field nhạy cảm bị phát hiện trong scan.

Không nên đánh giá chất lượng log chỉ bằng số lượng dòng. Log nhiều có thể vẫn thiếu correlation hoặc không có event name ổn định.

## 19. Ví dụ: log có ngữ cảnh cho một request thất bại

Giả sử Order API nhận request tạo đơn, gọi Payment Service và nhận timeout. Một log hoàn chỉnh có thể trông như sau:

~~~json
{
  "timestamp": "2026-12-01T09:15:30.245Z",
  "severity": "ERROR",
  "event_name": "payment.authorization",
  "message": "Payment authorization did not complete before deadline",
  "service": {
    "name": "order-api",
    "version": "2.4.1",
    "instance_id": "order-api-7d9c8"
  },
  "deployment": {
    "environment": "production",
    "region": "ap-southeast-1"
  },
  "request": {
    "id": "req-81d2",
    "method": "POST",
    "route": "/orders",
    "duration_ms": 2150
  },
  "trace": {
    "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
    "span_id": "00f067aa0ba902b7"
  },
  "dependency": {
    "name": "payment-service",
    "operation": "authorize",
    "timeout_ms": 2000
  },
  "business": {
    "order_ref": "ord-7f31"
  },
  "error": {
    "type": "DependencyTimeout",
    "code": "PAYMENT_TIMEOUT"
  },
  "outcome": "unknown",
  "retry_count": 0,
  "config_revision": "order-prod-r42"
}
~~~

Log này cung cấp service/version, region, route, thời gian, dependency, trace và business reference để người trực tìm đúng giao dịch. Outcome là unknown vì timeout không chứng minh provider chưa xử lý thanh toán. Không có password, token, thông tin thẻ hoặc payload đầy đủ.

Các tên field trong ví dụ là schema minh họa. Hệ thống thực tế cần chọn một chuẩn và giữ nhất quán khi export sang OpenTelemetry, log platform hoặc SIEM.

## 20. Những lỗi thường gặp

- **Chỉ ghi message tự do:** khó truy vấn và tổng hợp giữa nhiều service.
- **Tên field không thống nhất:** cùng một ý nghĩa có nhiều alias và kiểu dữ liệu khác nhau.
- **Không ghi service version:** khó xác định lỗi bắt đầu từ release nào.
- **Timestamp không có timezone:** thứ tự sự kiện giữa các node khó xác minh.
- **Mất trace context ở queue hoặc worker:** không liên kết được producer với consumer.
- **Dùng request ID thay trace ID:** không theo dõi được span qua nhiều service.
- **Đưa ID duy nhất vào metric label:** tạo cardinality quá cao.
- **Ghi toàn bộ request/response:** tăng chi phí và có thể lộ dữ liệu nhạy cảm.
- **Log stack trace ở mọi tầng:** tạo nhiễu và tăng dung lượng.
- **Severity không nhất quán:** alert khó phân loại và người trực bị quá tải.
- **Chỉ redaction ở pipeline:** secret đã rời ứng dụng trước khi bị che.
- **Logger block request khi backend lỗi:** sự cố logging lan sang availability của ứng dụng.
- **Không kiểm tra schema evolution:** dashboard và alert bị hỏng sau release.
- **Không theo dõi log drop/lag:** nhóm tưởng có đủ dữ liệu nhưng pipeline đã mất record.

## 21. Đưa chuẩn hóa log vào Operational Readiness Review

ORR cần xác nhận log có đủ trường để chẩn đoán các luồng quan trọng, liên kết được hoạt động giữa các service và không làm lộ dữ liệu nhạy cảm.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Schema | Các service có schema và naming convention chung không? | Logging standard, schema definition và sample record |
| Required context | Log có service, version, environment và timestamp không? | Schema validation và log sample từ production-like test |
| Correlation | Request/trace context có đi qua HTTP, queue và worker không? | Trace-linked log sample và propagation test |
| Event semantics | Event name, outcome và severity có nhất quán không? | Event catalog, severity policy và query examples |
| Error diagnosis | Lỗi có type, code, dependency và stack context phù hợp không? | Failure scenario log và runbook |
| Privacy | Secret/PII được ngăn ghi và redaction thế nào? | Redaction test, secret scan và data classification |
| Pipeline | Parser, buffer, retry, quarantine và drop được giám sát không? | Pipeline health dashboard và delivery metrics |
| Retention/access | Ai được đọc/export log và giữ trong bao lâu? | RBAC, retention policy, audit record |
| Cost/cardinality | Log volume và field động có được kiểm soát không? | Volume dashboard, sampling/rate policy và cost estimate |
| Ownership | Ai sở hữu schema, pipeline và cảnh báo log loss? | Service profile, platform owner và escalation route |

Trước buổi review, Technical Owner nên chuẩn bị sample log cho request thành công, lỗi dependency, message consumer và startup; schema; kết quả kiểm tra redaction; ví dụ truy vấn từ trace ID; dashboard log delivery; và runbook điều tra.

Nếu một dependency hoặc worker chưa truyền được trace context, ORR cần ghi rõ phạm vi, biện pháp tương quan thay thế và owner khắc phục. Nếu pipeline có thể drop log khi quá tải, cần nêu giới hạn, alert và tác động tới khả năng điều tra.

## 22. Checklist chuẩn hóa log trước production

1. Có schema log chung và tài liệu naming convention.
2. Required fields được xác định theo từng loại event.
3. Timestamp theo UTC, có timezone và phân biệt event time với observed time khi cần.
4. Log xác định service, version, environment, region và workload.
5. Event name, outcome và severity có semantics thống nhất.
6. Request ID, correlation ID, trace ID và span ID được dùng đúng phạm vi.
7. Context được truyền qua HTTP, queue, worker và scheduled job.
8. Error log có error type/code, dependency, duration và stack context phù hợp.
9. Field có kiểu dữ liệu và đơn vị ổn định.
10. Không ghi secret, token, credential hoặc payload nhạy cảm không cần thiết.
11. Redaction, access control, encryption, retention và audit được cấu hình.
12. Log volume, record size, cardinality, sampling và rate limiting có giới hạn.
13. Pipeline theo dõi parse failure, delivery lag, buffer, retry và dropped records.
14. Schema evolution được kiểm tra với parser, dashboard và alert hiện tại.
15. Có sample log và query để điều tra một request xuyên nhiều service.
16. Owner của schema, pipeline và runbook đã được xác nhận trong service profile.

Log có cấu trúc chỉ thực sự hữu ích khi các trường mang ý nghĩa thống nhất, ngữ cảnh được truyền xuyên suốt và người vận hành có thể nối sự kiện với đúng phiên bản, request và dependency. Khi schema, bảo vệ dữ liệu và pipeline đều được kiểm chứng, log trở thành bằng chứng chẩn đoán đáng tin cậy trong vận hành production.
