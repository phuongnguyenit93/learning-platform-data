# Log, stack trace và báo cáo giúp tái hiện hoặc định vị vấn đề

Một test tự động báo FAIL ở bước xác nhận trạng thái thanh toán. Báo cáo chỉ ghi “expected SUCCESS, actual PENDING”. Developer mở log và thấy nhiều dòng “request received”, “processing” và “operation failed”, nhưng không biết dòng nào thuộc request gây lỗi. API gateway, payment service và worker chạy trên các máy khác nhau; mỗi nơi ghi timestamp theo một định dạng. Stack trace chỉ xuất hiện ở worker, còn test report không lưu request ID hoặc build của worker. Nhóm phải chạy lại nhiều lần mới tìm được lần lỗi tương tự, và lần chạy lại có thể không tái hiện được điều kiện ban đầu.

Kiểm thử chỉ tạo ra giá trị khi kết quả có thể được hiểu và điều tra. Khi test thất bại, nhóm cần nối được **test case → test run → request/operation → log/trace → exception hoặc trạng thái sai → evidence**. Log cho biết sự kiện đã xảy ra; stack trace cho biết đường gọi dẫn đến exception; test report ghi mục tiêu, điều kiện, expected/actual và kết quả thực thi. Khi các nguồn này có cấu trúc và được liên kết, nhóm có thể tái hiện hoặc định vị vấn đề nhanh hơn.

**Observability evidence** là thông tin có thể thu thập để hiểu hành vi và trạng thái hệ thống. Trong bài này, trọng tâm là log có cấu trúc, stack trace, correlation ID, timestamp, metadata build/môi trường và test report. Những dữ liệu này cần đủ ngữ cảnh để điều tra, nhưng phải được thu thập có chọn lọc, bảo vệ dữ liệu nhạy cảm và tránh tạo quá nhiều nhiễu.

Bài học thuộc chương **Công cụ và tích hợp** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này hướng dẫn sử dụng log, stack trace và test report để tái hiện và định vị failure dựa trên bằng chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò của log, stack trace, distributed trace và test report.
2. Giải thích vì sao một dòng log đơn lẻ thường không đủ để tái hiện failure.
3. Thiết kế structured log với event name, severity, timestamp và context phù hợp.
4. Dùng correlation ID, request ID, trace ID và span ID để nối sự kiện qua nhiều thành phần.
5. Ghi timestamp nhất quán, hiểu timezone, clock skew và thứ tự sự kiện.
6. Thu thập build, version, environment, configuration và test data metadata.
7. Đọc exception chain và stack trace để tìm điểm phát sinh, điểm bắt và nguyên nhân liên quan.
8. Xác định các trường cần có trong test report để hỗ trợ triage.
9. Redact secret và dữ liệu cá nhân trước khi lưu hoặc chia sẻ evidence.
10. Phân biệt log hữu ích với noise, overlogging và các lỗi quan sát thường gặp.
11. Thực hiện quy trình điều tra từ test failure đến component có khả năng gây lỗi.
12. Viết một báo cáo có thể tái hiện, kiểm chứng và chuyển giao cho nhóm phát triển.

## 1. Ba nguồn evidence chính và vai trò của chúng

Log, stack trace và test report có liên quan nhưng không thay thế nhau.

| Nguồn | Trả lời câu hỏi | Nội dung điển hình | Giới hạn |
| --- | --- | --- | --- |
| Log | Hệ thống đã ghi nhận sự kiện gì, ở đâu và trong điều kiện nào? | Event, severity, timestamp, context, IDs | Có thể thiếu event, sampling hoặc không liên kết được request |
| Stack trace | Exception đi qua những hàm/vị trí nào? | Exception type, message, frames, cause chain | Chỉ phản ánh đường thực thi liên quan exception; không mô tả toàn bộ workflow |
| Test report | Test nào chạy, với mục tiêu và dữ liệu nào, kết quả ra sao? | Test ID, run, expected/actual, status, build, artifacts | Không tự giải thích nguyên nhân nếu thiếu log/trace hoặc môi trường |

### 1.1. Log

Log là bản ghi sự kiện do ứng dụng, runtime, nền tảng hoặc công cụ tạo ra. Một log hữu ích thường trả lời:

- Sự kiện gì đã xảy ra?
- Thành phần nào ghi nhận?
- Khi nào sự kiện xảy ra?
- Sự kiện thuộc request, operation hoặc test run nào?
- Kết quả hoặc trạng thái liên quan là gì?
- Có thông tin nào giúp điều tra tiếp?

Ví dụ: một log event tên payment.authorization_declined với payment_id, request_id, reason_code và service_version có ích hơn dòng text chung chung “Payment failed”.

### 1.2. Stack trace

Stack trace là chuỗi stack frame mô tả đường gọi hàm tại thời điểm exception được tạo hoặc ghi nhận. Nó có thể cho biết:

- Exception type và message.
- Hàm/method liên quan.
- File và dòng code nếu có symbol/source mapping.
- Chuỗi nguyên nhân (cause) hoặc exception được bọc lại.
- Ranh giới nơi exception được ném, bắt hoặc chuyển đổi.

Stack trace không tự chứng minh dòng đầu tiên nhìn thấy là root cause. Exception có thể được ném ở một tầng thấp, được wrap ở tầng cao, hoặc là hậu quả của một lỗi trước đó.

### 1.3. Test report

Test report là bản ghi kết quả của một test case hoặc test run. Nó cần cho biết:

- Test nào đã chạy và đang xác minh điều gì?
- Build và environment nào được dùng?
- Input, fixture và precondition nào?
- Expected và actual khác nhau ra sao?
- Test PASS, FAIL, SKIP, BLOCKED hay flaky?
- Artifact, log, trace hoặc defect report nằm ở đâu?

Một test report tốt giúp người nhận tái tạo điều kiện trước khi đọc hàng nghìn dòng log.

### 1.4. Distributed trace bổ sung điều gì?

Distributed trace biểu diễn một operation đi qua nhiều service bằng các span có quan hệ cha/con. Trace có thể cho biết request đi từ gateway sang API, database, message broker và worker theo nhánh nào, thời gian ở từng đoạn và span nào thất bại.

Log ghi sự kiện chi tiết; trace mô tả luồng xuyên thành phần; stack trace mô tả call stack tại một thời điểm; test report mô tả phép kiểm tra và kết quả. Khi được liên kết, chúng tạo thành một bức tranh điều tra đầy đủ hơn.

## 2. Chuỗi liên kết từ test failure đến evidence

Một test run có thể tạo nhiều request, background job và event. Muốn nối evidence, cần một tập ID và metadata nhất quán.

~~~text
Test suite
   |
   v
Test run ID ---- Test case ID
   |
   v
Request / operation ID
   |
   +---- Correlation ID / Trace ID
              |
              +---- Gateway span + log
              |
              +---- API service span + log
              |
              +---- Database / broker span
              |
              +---- Worker span + exception
   |
   v
Test report: expected vs actual + artifact references
~~~

### 2.1. Các loại ID thường gặp

| ID | Phạm vi | Mục đích |
| --- | --- | --- |
| Test run ID | Một lần chạy suite hoặc pipeline | Gom tất cả kết quả và artifact của lần chạy |
| Test case ID | Một mục kiểm thử | Liên kết report với test basis |
| Request ID | Một request qua một boundary | Tra cứu log của request cụ thể |
| Operation ID | Một thao tác nghiệp vụ có thể kéo dài hoặc retry | Theo dõi operation qua nhiều request |
| Correlation ID | Một luồng công việc liên quan | Gom các sự kiện liên quan qua service |
| Trace ID | Một distributed trace | Liên kết các span trong trace |
| Span ID | Một đoạn xử lý trong trace | Xác định component/operation con |
| Entity ID | Một đối tượng nghiệp vụ | Tìm state của order, submission, payment... |

Tên và semantics có thể khác theo nền tảng. Không mặc định request ID, correlation ID và trace ID là cùng một giá trị. Hãy định nghĩa rõ cách tạo, truyền, lưu và sử dụng từng ID.

### 2.2. Truyền context qua ranh giới

Khi service A gọi service B, context cần được truyền qua header hoặc metadata được chuẩn hóa. Với message bất đồng bộ, producer nên đưa correlation/trace context vào message metadata để consumer có thể nối trace.

Nếu một worker tạo trace mới không có liên kết với operation ban đầu, điều tra sẽ mất dấu tại ranh giới queue. Nếu workflow bắt đầu từ scheduler, cần một operation ID hoặc execution ID để gắn log của job.

### 2.3. Không dùng ID thay cho dữ liệu nhạy cảm

ID giúp tìm evidence nhưng không nên mã hóa trực tiếp email, số điện thoại, token hoặc dữ liệu cá nhân. Dùng ID ngẫu nhiên hoặc định danh nội bộ không tiết lộ thông tin. Nếu ID có thể liên kết tới cá nhân, áp dụng quyền truy cập và retention phù hợp.

## 3. Structured logging: log có cấu trúc

### 3.1. Log text tự do và structured log

Log text:

~~~text
Payment failed for user 104. Request took too long.
~~~

Structured log:

~~~json
{
  "timestamp": "2026-12-14T14:37:21.438Z",
  "severity": "ERROR",
  "event_name": "payment.authorization_timeout",
  "service": "payment-api",
  "service_version": "2.8.4",
  "environment": "integration-qa",
  "request_id": "req-7f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "operation_id": "op-pay-104",
  "payment_id": "pay-test-104",
  "duration_ms": 3000,
  "error_code": "GATEWAY_TIMEOUT"
}
~~~

Structured log lưu dữ liệu dưới dạng field có tên và kiểu rõ. Hệ thống log có thể lọc, nhóm, đếm hoặc truy vấn theo field mà không phải phân tích câu văn.

### 3.2. Các trường nên cân nhắc

Một event log thường có:

- timestamp: thời điểm event theo chuẩn thống nhất, thường UTC.
- severity hoặc level: DEBUG, INFO, WARN, ERROR, FATAL theo policy.
- event_name: tên event ổn định, có quy ước.
- service/component: thành phần ghi log.
- service_version/build_id: phiên bản đang chạy.
- environment: môi trường và namespace.
- request_id, trace_id, span_id, operation_id: context liên kết.
- entity_id: đối tượng nghiệp vụ liên quan nếu cần.
- duration_ms: thời lượng nếu event phản ánh một operation.
- result hoặc reason_code: kết quả có cấu trúc.
- error.type, error.code, error.message: thông tin lỗi đã được kiểm soát.

Không phải event nào cũng cần mọi field. Hãy chọn field theo mục đích và tránh ghi dữ liệu không liên quan.

### 3.3. Event name ổn định

Tên event nên mô tả sự kiện, không phụ thuộc câu message:

- submission.created
- submission.validation_rejected
- payment.authorization_started
- payment.authorization_failed
- registration.duplicate_detected
- report.export_completed

Tránh dùng tên chung như error, failed, something_wrong. Tên ổn định giúp dashboard và alert không gãy khi câu message được chỉnh sửa.

### 3.4. Severity levels

| Level | Khi dùng | Ví dụ |
| --- | --- | --- |
| DEBUG | Chi tiết phục vụ phát triển/điều tra có kiểm soát | Giá trị nhánh xử lý không nhạy cảm |
| INFO | Sự kiện vận hành bình thường cần theo dõi | Job bắt đầu/kết thúc |
| WARN | Bất thường có thể phục hồi hoặc cần chú ý | Retry lần đầu do timeout tạm thời |
| ERROR | Một operation thất bại hoặc cần can thiệp | Không thể ghi transaction |
| FATAL/CRITICAL | Thành phần không thể tiếp tục hoặc sự cố nghiêm trọng | Startup thất bại do cấu hình bắt buộc thiếu |

Severity cần theo quy ước nhóm. Không ghi mọi validation rejection của người dùng thành ERROR nếu đó là hành vi nghiệp vụ dự kiến; điều này làm alert mất ý nghĩa.

### 3.5. Log event ở đúng ranh giới

Ghi event khi nó giúp trả lời câu hỏi vận hành hoặc điều tra:

- Khi một operation bắt đầu/kết thúc.
- Khi trạng thái quan trọng thay đổi.
- Khi dependency được gọi và trả kết quả bất thường.
- Khi retry, fallback hoặc dead-letter xảy ra.
- Khi invariant hoặc policy từ chối một hành động.

Không nhất thiết log mọi function entry/exit. Log quá dày làm tăng chi phí và che mất sự kiện quan trọng.

## 4. Correlation ID, request ID và distributed tracing

### 4.1. Correlation ID

Correlation ID liên kết nhiều sự kiện thuộc cùng một workflow. Ví dụ một lần nộp bài có thể đi qua API, object storage, scanner worker và notification service. Mỗi thành phần ghi cùng operation/correlation context để người điều tra tìm được toàn bộ chuỗi.

### 4.2. Request ID

Request ID thường xác định một request cụ thể ở boundary. Khi client retry, request thứ hai có thể có request ID khác nhưng cùng operation ID hoặc idempotency key. Vì vậy, cần phân biệt:

- Hai request riêng biệt.
- Một operation nghiệp vụ được retry.
- Một entity được tạo hoặc cập nhật.

### 4.3. Trace ID và span ID

Trace ID định danh trace tổng thể. Span ID định danh một đoạn xử lý trong trace. Span có thể ghi:

- Tên operation.
- Service/resource.
- Start/end time.
- Parent span.
- Status.
- Attributes có kiểm soát.
- Events hoặc exception event.

Ví dụ:

~~~text
Trace: op-pay-104
  gateway.receive
    payment-api.authorize
      payment-provider.request
      payment-provider.timeout
    payment-api.map-error
~~~

Sơ đồ cho biết thứ tự và quan hệ xử lý. Nó không thay thế log chi tiết hoặc stack trace.

### 4.4. Truyền context qua HTTP và message

Với HTTP, dùng chuẩn propagation được nền tảng hỗ trợ, chẳng hạn W3C Trace Context. Với message broker, truyền trace context trong metadata/header theo thư viện instrumentation.

Khi consumer nhận message:

- Tiếp tục trace theo quan hệ parent hoặc link phù hợp.
- Ghi message ID và operation ID.
- Ghi consumer group/subscription.
- Ghi attempt/retry count nếu có.
- Ghi trạng thái ack/nack/dead-letter.

Nếu một batch xử lý nhiều message, một span có thể liên kết nhiều message context; không ép một trace ID duy nhất nếu semantics không phù hợp.

### 4.5. Không tin cậy correlation ID từ client một cách mù quáng

Client có thể gửi ID trùng, quá dài hoặc chứa nội dung không an toàn. Gateway nên xác thực định dạng, giới hạn độ dài và tạo ID mới khi cần. Không dùng correlation ID làm cơ chế xác thực hoặc phân quyền.

## 5. Timestamp, timezone và thứ tự sự kiện

### 5.1. Dùng timestamp chuẩn

Để ghép log từ nhiều service:

- Ghi timestamp theo format máy đọc được.
- Ưu tiên UTC hoặc format có offset rõ.
- Giữ độ chính xác đủ cho mục tiêu.
- Ghi nguồn timestamp và timezone nếu không phải UTC.
- Không trộn local time không offset với UTC.

Ví dụ ISO 8601:

~~~text
2026-12-14T14:37:21.438Z
2026-12-14T21:37:21.438+07:00
~~~

Hai giá trị trên biểu diễn cùng instant. Timestamp chỉ ghi 21:37:21 không đủ để so sánh giữa máy hoặc môi trường.

### 5.2. Clock skew

Các máy có thể lệch đồng hồ. Khi ghép log, event ở service B có timestamp sớm hơn service A không nhất thiết có nghĩa B chạy trước A. Có thể do clock skew, queue delay hoặc timestamp được ghi ở các điểm khác nhau.

Kết hợp:

- Trace parent/child và span timing.
- Request/message IDs.
- Sequence number hoặc entity version.
- Server receive time và processing time.
- Thông tin đồng bộ clock khi điều tra phân tán.

Không kết luận thứ tự nhân quả chỉ từ timestamp nếu hệ thống không đảm bảo đồng bộ tuyệt đối.

### 5.3. Wall clock và monotonic clock

Wall clock dùng để ghi thời điểm lịch. Monotonic clock phù hợp đo elapsed duration vì không bị điều chỉnh lùi/tiến như wall clock. Log duration nên được đo bằng monotonic source nếu runtime cung cấp; timestamp event vẫn có thể ghi wall clock UTC.

### 5.4. Timestamp của test report

Test report nên ghi:

- Run started_at và finished_at.
- Timestamp của từng failure nếu có.
- Timezone hoặc quy ước UTC.
- Thời gian thực thi từng test.
- Timestamp/ID của artifact và trace.

Với test deadline hoặc scheduler, cần ghi instant mà test clock đang mô phỏng, tách khỏi thời gian thực của runner.

## 6. Build và environment metadata

Một failure chỉ xuất hiện trên một build hoặc một môi trường có thể không tái hiện ở nơi khác. Log/report cần lưu context đủ để nhận diện chính xác.

### 6.1. Build metadata

Thông tin có thể gồm:

- Product/service name.
- Semantic version.
- Build ID hoặc pipeline run ID.
- Commit SHA.
- Artifact/container image digest.
- Release/deployment ID.
- Database schema/migration version.
- Dependency/runtime version.
- Test suite revision.

Tag mutable như latest hoặc staging không đủ để tái hiện nếu tag có thể trỏ sang artifact khác. Ưu tiên immutable build ID/digest.

### 6.2. Environment metadata

Ghi theo mức liên quan:

- Environment ID: local, CI, integration, staging, UAT.
- Region, cluster, namespace.
- OS/runtime/architecture.
- Browser/device/app version.
- Database, broker, cache và storage version.
- Locale/timezone.
- Feature flags và config snapshot/version.
- Network profile hoặc proxy khi liên quan.

Không ghi secret hoặc toàn bộ config chứa credential. Dùng config version/reference và field đã allowlist.

### 6.3. Test data metadata

Test report nên có:

- Fixture name/version.
- Namespace/tenant.
- Entity IDs.
- Seed cho random test.
- Dataset snapshot/reference.
- Precondition state.
- Cleanup status.

Không cần đính kèm toàn bộ dataset nếu reference có kiểm soát đủ để lấy đúng fixture.

### 6.4. Metadata phải phản ánh component thực sự chạy

Trong hệ thống nhiều service, ghi build của API không chứng minh worker đang dùng cùng build. Trace hoặc log cần chỉ ra service version tại mỗi span/component. Nếu một deployment rollout dở dang, các replica có thể chạy nhiều version; cần giữ instance/pod hoặc deployment identity khi điều tra.

## 7. Đọc exception chain và stack trace

### 7.1. Exception type và message

Exception type giúp phân loại nhóm lỗi:

- Validation exception.
- Timeout exception.
- Connection exception.
- Serialization exception.
- Permission exception.
- Database constraint exception.

Message cung cấp chi tiết nhưng có thể thay đổi theo thư viện hoặc chứa dữ liệu nhạy cảm. Dùng error code ổn định cho contract và log có cấu trúc; message là ngữ cảnh bổ sung.

### 7.2. Stack frame

Một stack frame thường cho biết:

- Module/package.
- Class và method/function.
- File và dòng.
- Call site.

Đọc từ frame gần nơi exception được ném rồi lần ngược lên caller để hiểu đường gọi. Tuy nhiên, thứ tự hiển thị và cách runtime trình bày có thể khác nhau.

### 7.3. Exception cause và wrapping

Một tầng có thể bắt exception thấp hơn và wrap thành exception nghiệp vụ:

~~~text
PaymentProcessingError: Authorization could not be completed
  caused by: HttpTimeoutError: provider did not respond within deadline
    caused by: SocketTimeout: read timed out
~~~

Exception ngoài cùng mô tả lỗi ở boundary của ứng dụng; cause chain giải thích nguyên nhân kỹ thuật sâu hơn. Khi wrap exception, giữ cause gốc nếu ngôn ngữ/runtime hỗ trợ. Nếu bỏ cause, điều tra mất bằng chứng quan trọng.

### 7.4. Exception caught và rethrown

Code có thể bắt exception để:

- Chuyển đổi thành error response.
- Retry.
- Ghi log.
- Rollback transaction.
- Đưa message vào dead-letter.

Nếu bắt rồi bỏ qua, test có thể chỉ thấy timeout hoặc trạng thái sai ở phía sau mà không có log nguyên nhân. Khi rethrow, giữ stack/cause phù hợp; không tạo log trùng ở mọi tầng nếu cùng exception đã được ghi một lần với đủ context.

### 7.5. Stack trace trong async code

Trong async/event-driven code, stack trace tại worker không nhất thiết chứa call stack của request ban đầu. Context được truyền qua trace/correlation metadata giúp nối hai execution context. Cần giữ message ID, operation ID và parent/trace relationship.

### 7.6. Source mapping và symbol

Production build có thể minify, strip symbols hoặc không kèm source. Để stack trace hữu ích:

- Lưu symbol/source map phù hợp với build.
- Giữ artifact version.
- Bảo vệ source map nếu chứa source nội bộ.
- Không dùng source map của build khác để giải mã.

Nếu file/line không khớp source, kiểm tra đúng commit và artifact trước khi kết luận vị trí code.

## 8. Thiết kế test report hữu ích

### 8.1. Trường cơ bản

| Trường | Mục đích |
| --- | --- |
| Test run ID | Xác định lần chạy |
| Suite/test case ID | Biết test nào và test basis nào |
| Test objective | Hành vi/risk được xác minh |
| Status | PASS, FAIL, SKIP, BLOCKED, FLAKY theo định nghĩa |
| Started/finished/duration | Xác định thời điểm và thời lượng |
| Build/deployment | Tái hiện đúng phiên bản |
| Environment | Tái hiện đúng cấu hình |
| Preconditions/test data | Tái hiện đúng trạng thái đầu |
| Expected/actual | Hiểu sai lệch |
| Failure location | Assertion, step, request hoặc component |
| Request/operation/trace IDs | Tra cứu log và trace |
| Retry/attempt | Hiểu test có fail rồi pass lại không |
| Artifacts | Screenshot, video, log, trace, dump đã redacted |
| Owner/defect link | Chuyển giao điều tra |

### 8.2. Expected và actual phải cụ thể

Tránh report chỉ ghi Assertion failed. Nên ghi:

~~~text
Expected: registration_count = 1
Actual:   registration_count = 2
Entity:   student=STU-104, class=CLS-21
Operation: op-reg-104
Trace:     4bf92f3577b34da6a3ce929d0e0e4736
~~~

Nếu actual là response, ghi status, error code và các field liên quan đã mask. Nếu actual là state bất đồng bộ, ghi nguồn quan sát và thời điểm truy vấn.

### 8.3. Retry và flaky status

Nếu test fail ở attempt đầu rồi PASS ở retry, không nên báo PASS đơn giản. Ghi:

- Attempt count.
- Kết quả từng attempt.
- Failure artifact của attempt đầu.
- Retry reason.
- Chính sách retry.
- Trạng thái cuối và flaky classification.

Retry có thể che defect race, timeout hoặc data contamination. Không xóa evidence của attempt fail.

### 8.4. Artifact reference

Report nên tham chiếu artifact bằng ID/path có quyền truy cập và retention rõ. Không copy toàn bộ log vào trường description nếu log dài. Có thể lưu summary, key lines và reference tới artifact gốc.

### 8.5. Report tự động và report thủ công

Automation có thể tự điền run ID, build, environment, duration, status và artifact links. Người kiểm thử bổ sung objective, preconditions, expected/actual, impact và điều kiện tái hiện. Cần review report tự động để tránh metadata thiếu hoặc sai.

## 9. Redaction và bảo vệ dữ liệu trong evidence

Log và stack trace có thể chứa:

- Access token, refresh token, cookie.
- Password hoặc API key.
- Email, số điện thoại, địa chỉ.
- Nội dung bài nộp hoặc file người dùng.
- Query chứa dữ liệu cá nhân.
- Connection string hoặc secret cấu hình.

### 9.1. Nguyên tắc thu thập tối thiểu

Chỉ ghi field cần thiết để chẩn đoán. Thay dữ liệu thật bằng test ID hoặc giá trị giả nếu có thể. Tránh ghi toàn bộ request/response body theo mặc định.

### 9.2. Mask, redact và hash

- **Mask:** che một phần giá trị khi vẫn cần nhận diện.
- **Redact:** loại bỏ hoàn toàn phần nhạy cảm.
- **Hash/tokenize:** dùng giá trị thay thế ổn định khi cần liên kết bản ghi mà không lộ dữ liệu gốc.

Không hash password/token rồi đưa vào log như một giải pháp mặc định; hash vẫn có thể tạo rủi ro liên kết hoặc dò đoán. Tuân thủ chính sách bảo mật và dữ liệu của tổ chức.

### 9.3. Redact trước khi lưu và chia sẻ

Tốt nhất là ngăn secret đi vào log ở nguồn. Bộ lọc redaction ở pipeline là lớp bảo vệ bổ sung, không phải lý do để log mọi payload. Kiểm tra cả:

- Log message.
- Structured fields.
- Exception message.
- Stack trace.
- HTTP headers.
- Test attachments.
- Browser console/network capture.

### 9.4. Access control và retention

Evidence có thể chứa dữ liệu nội bộ hoặc production context. Cần:

- Quyền truy cập theo vai trò và mục đích.
- Retention phù hợp.
- Audit truy cập nếu dữ liệu nhạy cảm.
- Xóa hoặc ẩn danh khi hết mục đích lưu giữ.
- Không gửi log/trace lên dịch vụ ngoài chưa được phê duyệt.

## 10. Noise, overlogging và lỗi quan sát thường gặp

### 10.1. Log quá nhiều

Overlogging làm tăng chi phí lưu trữ, ingestion và truy vấn; đồng thời che event quan trọng. Ví dụ log mọi vòng lặp, mọi payload hoặc mọi method entry ở INFO tạo hàng triệu dòng không giúp điều tra.

Giải pháp:

- Chọn event có ý nghĩa.
- Dùng DEBUG cho chi tiết cần bật có kiểm soát.
- Đặt sampling cho trace/log phù hợp.
- Giữ ERROR/WARN có ngữ cảnh.
- Loại bỏ log trùng lặp.

### 10.2. Log quá ít context

Dòng operation failed không có service, ID, error code hoặc timestamp khó sử dụng. Cần thêm context vừa đủ để xác định request và component.

### 10.3. Log cùng một exception ở mọi tầng

Nếu exception được ghi ở service, controller, middleware và global handler, cùng một failure có thể tạo bốn bản log ERROR. Điều này làm tăng noise và khiến alert đếm sai.

Chọn một tầng chịu trách nhiệm ghi exception đầy đủ. Các tầng khác có thể bổ sung context hoặc rethrow, nhưng tránh log lại cùng stack trace mà không thêm thông tin.

### 10.4. Dùng log message làm API contract

Test phụ thuộc câu chữ log dễ gãy khi message được chỉnh sửa hoặc dịch. Assert error code, state hoặc public response contract khi đó mới là contract. Log hỗ trợ điều tra, không phải mặc định là interface cho test.

### 10.5. Timestamp không nhất quán

Log local time không timezone, timestamp với precision khác nhau hoặc clock skew có thể tạo thứ tự giả. Chuẩn hóa timestamp và dùng trace/IDs để nối sự kiện.

### 10.6. Correlation ID không được truyền tiếp

Nếu gateway có request ID nhưng worker không ghi ID liên quan, trace bị đứt. Kiểm tra propagation qua HTTP, queue, scheduler và callback.

### 10.7. Stack trace bị mất hoặc bị wrap sai

Bắt exception rồi tạo exception mới mà không giữ cause có thể xóa nguyên nhân gốc. Ngược lại, log stack trace rồi rethrow và log lại ở mọi tầng tạo duplicate. Giữ cause và chọn điểm ghi log có trách nhiệm.

### 10.8. Report thiếu build/environment

Không có build ID, config version hoặc fixture reference khiến kết quả không tái hiện được. Đưa metadata vào test harness để tự động thu thập.

### 10.9. False confidence từ dashboard

Dashboard xanh có thể chỉ phản ánh test retry đã PASS, không cho biết attempt đầu fail; hoặc log ingestion đang trễ. Luôn kiểm tra nguồn dữ liệu, freshness và semantics của metric.

## 11. Quy trình điều tra từ test failure

Một quy trình có thể áp dụng:

1. **Đọc test report:** xác định test ID, objective, expected/actual, run, build và environment.
2. **Kiểm tra tính hợp lệ của run:** xác nhận fixture, preconditions, config và dependency.
3. **Lấy correlation/request/operation ID:** chọn đúng lần thực thi gây failure.
4. **Tìm log theo ID và time window:** bắt đầu từ component nhận request rồi theo luồng.
5. **Mở distributed trace:** xác định span chậm, lỗi hoặc mất liên kết.
6. **Đọc exception chain/stack trace:** xác định nơi exception phát sinh, nơi bị wrap/bắt và cause gốc.
7. **So sánh expected/actual với state:** kiểm tra response, database/read model hoặc event evidence theo quyền.
8. **Tái hiện có kiểm soát:** giữ nguyên build, data, config và trigger condition.
9. **Thu hẹp phạm vi:** thay đổi từng yếu tố có chủ đích và ghi kết quả.
10. **Tạo defect report:** steps, evidence, impact, reproducibility và giả thuyết được gắn nhãn.

Không bắt đầu bằng cách tìm từ khóa ERROR chung trên toàn bộ hệ thống. Hãy dùng ID và khoảng thời gian để giới hạn dữ liệu trước, rồi mở rộng khi cần.

## 12. Worked debugging trace: nộp bài tạo hai bản ghi

### 12.1. Symptom trong test report

Test case SUB-IDEMP-07 xác minh retry cùng operation key không tạo submission trùng.

~~~text
Run ID: run-ci-20261214-0842
Test: SUB-IDEMP-07
Build: submission-api 3.6.1 / worker 2.9.0
Environment: integration-qa-02
Fixture: submission-retry-v4
Expected: exactly 1 submission for operation op-sub-104
Actual:   2 submissions, IDs sub-501 and sub-502
Status: FAIL
Request IDs: req-1001, req-1002
Operation ID: op-sub-104
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
~~~

Report cho biết đây là cùng một operation nhưng có hai request riêng. Build của API và worker được ghi tách biệt.

### 12.2. Log theo request

~~~json
{
  "timestamp": "2026-12-14T08:42:10.100Z",
  "severity": "INFO",
  "event_name": "submission.create_started",
  "service": "submission-api",
  "service_version": "3.6.1",
  "request_id": "req-1001",
  "operation_id": "op-sub-104",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "fixture_id": "submission-retry-v4"
}
~~~

~~~json
{
  "timestamp": "2026-12-14T08:42:10.145Z",
  "severity": "INFO",
  "event_name": "submission.persisted",
  "service": "submission-api",
  "service_version": "3.6.1",
  "request_id": "req-1001",
  "operation_id": "op-sub-104",
  "submission_id": "sub-501"
}
~~~

~~~json
{
  "timestamp": "2026-12-14T08:42:10.180Z",
  "severity": "WARN",
  "event_name": "submission.response_write_failed",
  "service": "gateway",
  "request_id": "req-1001",
  "operation_id": "op-sub-104",
  "reason_code": "CLIENT_CONNECTION_CLOSED"
}
~~~

~~~json
{
  "timestamp": "2026-12-14T08:42:10.420Z",
  "severity": "INFO",
  "event_name": "submission.create_started",
  "service": "submission-api",
  "service_version": "3.6.1",
  "request_id": "req-1002",
  "operation_id": "op-sub-104",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "retry_attempt": 2
}
~~~

Hai request có cùng operation ID và trace context nhưng request ID khác. Log đầu cho thấy bản ghi đầu đã persist trước khi response bị mất. Request thứ hai bắt đầu sau đó.

### 12.3. Trace và stack trace

Trace cho thấy:

~~~text
gateway.receive req-1001
  submission-api.create
    database.insert sub-501
  gateway.response_write_failed

gateway.receive req-1002
  submission-api.create
    database.insert sub-502
~~~

Stack trace của request thứ hai:

~~~text
DuplicateSubmissionDetected: operation already has a persisted submission
  at SubmissionRepository.insert(SubmissionRepository.java:142)
  at SubmissionService.create(SubmissionService.java:88)
  at SubmissionController.post(SubmissionController.java:51)
~~~

Trong ví dụ này, exception được ném ở repository, đi qua service và controller. Cần kiểm tra thêm cause chain và log trước đó để biết vì sao service không trả lại kết quả của operation cũ. Stack trace cho biết vị trí exception, còn log/trace cho biết trình tự request và persistence.

### 12.4. Điều tra có kiểm soát

Nhóm kiểm tra:

1. Build và config của hai request giống nhau.
2. Cả hai request dùng cùng operation ID/idempotency key.
3. Fixture ban đầu không có submission.
4. Request đầu đã commit record trước khi response bị đóng.
5. Request thứ hai không tra cứu operation đã tồn tại trước khi insert.
6. Database không có unique constraint tương ứng với operation key.

Evidence gợi ý một defect ở xử lý idempotency/persistence. Đây là kết luận dựa trên log, trace, stack trace và database state trong test environment; cần xác minh code và contract trước khi ghi root cause chính thức.

### 12.5. Bằng chứng bổ sung cần lưu

- Test report đầy đủ và artifact run.
- Request/response đã redacted của cả hai lần.
- Trace ID, request ID, operation ID.
- Hai submission ID và query reference có quyền.
- Build/deployment/schema versions.
- Fixture và cấu hình fault injection.
- Stack trace cùng exception cause.

Không cần đính kèm toàn bộ database dump hoặc token thật. Chỉ lưu dữ liệu tối thiểu chứng minh điều kiện và hậu quả.

## 13. Ví dụ cấu hình log và test report

### 13.1. Ví dụ log event trong code

~~~python
def create_submission(command, repository, logger):
    logger.info(
        "submission.create_started",
        extra={
            "event_name": "submission.create_started",
            "operation_id": command.operation_id,
            "assignment_id": command.assignment_id,
            "student_ref": command.student_ref,
        },
    )

    try:
        result = repository.create(command)
        logger.info(
            "submission.created",
            extra={
                "event_name": "submission.created",
                "operation_id": command.operation_id,
                "submission_id": result.id,
            },
        )
        return result
    except RepositoryError:
        logger.exception(
            "submission.create_failed",
            extra={
                "event_name": "submission.create_failed",
                "operation_id": command.operation_id,
                "error_code": "SUBMISSION_PERSISTENCE_FAILED",
            },
        )
        raise
~~~

Đây là mã minh họa; cách truyền extra và định dạng structured log phụ thuộc logging framework. Cần bảo đảm formatter không ghi toàn bộ command, payload hoặc dữ liệu nhạy cảm. logger.exception thường gắn stack trace tại điểm bắt exception; chỉ dùng khi tầng này chịu trách nhiệm ghi failure.

### 13.2. Ví dụ test report dạng JSON

~~~json
{
  "run_id": "run-ci-20261214-0842",
  "test_case_id": "SUB-IDEMP-07",
  "objective": "Retry cùng operation key không tạo submission trùng",
  "status": "FAIL",
  "started_at": "2026-12-14T08:42:09.900Z",
  "finished_at": "2026-12-14T08:42:11.010Z",
  "build": {
    "submission_api": "3.6.1",
    "worker": "2.9.0",
    "commit": "4f2a9c1"
  },
  "environment": {
    "id": "integration-qa-02",
    "namespace": "run-ci-20261214-0842",
    "timezone": "UTC"
  },
  "fixture": "submission-retry-v4",
  "expected": "1 submission for operation op-sub-104",
  "actual": "2 submissions: sub-501 and sub-502",
  "operation_id": "op-sub-104",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_ids": ["req-1001", "req-1002"],
  "artifacts": [
    "artifact://run-ci-20261214-0842/logs",
    "artifact://run-ci-20261214-0842/trace",
    "artifact://run-ci-20261214-0842/stacktrace"
  ]
}
~~~

Artifact URI ở đây chỉ minh họa cách tham chiếu. Report thực tế phải dùng link hoặc ID do hệ thống lưu trữ artifact của tổ chức cấp.

## 14. Bài tập thực hành: định vị lỗi qua log và stack trace

Một test tự động xác minh khi giảng viên chấm bài, điểm phải được lưu và dashboard cập nhật trong thời gian theo contract.

Test report:

~~~text
Run: run-qa-2207
Test: GRADE-ASYNC-03
Build: grading-api 5.2.0, grade-worker 5.1.4
Environment: staging-qa
Expected: grade_status = PUBLISHED within 30 seconds
Actual: grade_status = PENDING after 30 seconds
Status: FAIL
Operation ID: op-grade-88
Trace ID: 8a1f0b2c3d4e5f60718293a4b5c6d7e8
~~~

Log trích đoạn:

~~~text
14:00:00.010Z INFO grading-api grade.publish_requested operation=op-grade-88
14:00:00.040Z INFO grading-api outbox.recorded event=evt-880
14:00:00.100Z INFO outbox-publisher event.sent event=evt-880
14:00:00.180Z INFO grade-worker message.received event=evt-880
14:00:00.210Z ERROR grade-worker grade.persist_failed event=evt-880
~~~

Stack trace:

~~~text
GradePersistenceException: could not save published grade
  caused by: DatabaseTimeoutException: statement deadline exceeded
    at GradeRepository.updateStatus(GradeRepository.java:91)
    at GradeHandler.handle(GradeHandler.java:57)
    at MessageListener.onMessage(MessageListener.java:34)
~~~

### Câu hỏi

1. Test report đã cho biết những thông tin quan trọng nào?
2. Log cho biết event đã đi tới đâu?
3. Stack trace chỉ ra vị trí nào và cause nào?
4. Cần lấy thêm evidence nào để phân biệt database timeout với worker version incompatibility?
5. Có thể kết luận event bị mất không?
6. Những thông tin nào cần redaction trước khi chia sẻ?

### Lời giải định hướng

**1. Test report:** có test/run ID, objective, expected/actual, build của API và worker, environment, operation ID và trace ID. Nó cho thấy API build và worker build khác version, đây là một điểm cần kiểm tra chứ chưa phải kết luận.

**2. Log:** API nhận yêu cầu, ghi outbox, publisher gửi event, worker nhận event rồi ghi lỗi khi persist. Vì vậy evidence hiện có cho thấy event đã được publish và worker đã nhận; vấn đề có vẻ nằm ở xử lý/persistence sau khi nhận.

**3. Stack trace:** exception xuất hiện ở GradeRepository.updateStatus, được gọi từ GradeHandler và MessageListener. Cause là DatabaseTimeoutException, statement deadline exceeded. Cần xem SQL/transaction và database telemetry.

**4. Evidence bổ sung:** span timing và status của database call; database logs/metrics; query duration/lock wait; worker deployment ID và schema version; event schema version; retry count; consumer offset/ack state; trace đầy đủ; migration status. So sánh build/version với contract tương thích.

**5. Chưa thể kết luận event mất:** log cho thấy worker đã nhận event. Có thể event được retry hoặc chưa ack; cần kiểm tra broker acknowledgment và dead-letter state để biết trạng thái delivery cuối.

**6. Redaction:** access token, cookie, connection string, database credential, nội dung bài làm, email hoặc thông tin cá nhân. Giữ IDs test và error code đủ để nối evidence.

## 15. Những lỗi thường gặp khi sử dụng log, trace và report

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ log câu failed | Không biết event, component hay nguyên nhân | Dùng event name, error code và context |
| Không có request/operation ID | Không nối được các dòng log | Truyền context qua boundary |
| Timestamp local không offset | Ghép log sai thứ tự | UTC hoặc timestamp có offset |
| Ghi toàn bộ payload | Rò rỉ dữ liệu và tăng chi phí | Allowlist field, redact tại nguồn |
| Log exception ở mọi tầng | Duplicate stack trace và alert noise | Chọn tầng ghi log có trách nhiệm |
| Bắt exception rồi bỏ cause | Mất root cause | Giữ exception chain |
| Test report thiếu build | Không tái hiện đúng phiên bản | Thu build/deployment metadata tự động |
| Retry làm mất failure đầu | Che flaky/race condition | Giữ artifact từng attempt |
| Trace không truyền qua queue | Đứt workflow async | Propagate trace context trong message |
| Dùng log message làm assertion contract | Test gãy khi sửa câu chữ | Assert public state/error code |
| Log quá nhiều ở INFO | Event quan trọng bị chìm | Chọn level, sampling và event có ý nghĩa |
| Dashboard dữ liệu trễ | Kết luận sai từ số liệu cũ | Hiển thị freshness và nguồn |
| ID do client gửi không kiểm tra | Log injection hoặc ID gây nhầm | Validate, giới hạn và tạo ID mới khi cần |
| Stack trace không khớp source | Định vị sai dòng code | Dùng đúng build và symbol/source map |

## 16. Checklist trước khi kết luận từ evidence

### Test report

- [ ] Có run ID, test case ID và objective?
- [ ] Có expected/actual cụ thể?
- [ ] Có status và từng retry attempt?
- [ ] Có build, deployment và environment?
- [ ] Có fixture, precondition và test data reference?
- [ ] Có request/operation/trace ID và artifact reference?

### Log và trace

- [ ] Log có event name, severity và component?
- [ ] Timestamp có format và timezone rõ?
- [ ] Context được truyền qua HTTP, queue và worker?
- [ ] Trace/span cho thấy boundary và thời lượng?
- [ ] Có thể phân biệt request ID với operation ID?
- [ ] Log không trùng lặp hoặc quá nhiều noise?

### Exception và stack trace

- [ ] Exception type/message được ghi?
- [ ] Cause chain được giữ?
- [ ] Đã xác định nơi ném, nơi bắt và nơi chuyển đổi?
- [ ] Stack trace khớp đúng build/source?
- [ ] Async context được nối bằng trace/correlation metadata?

### Bảo mật và chất lượng evidence

- [ ] Secret và dữ liệu cá nhân đã được redacted?
- [ ] Artifact có quyền truy cập và retention phù hợp?
- [ ] Evidence được liên kết với đúng run và attempt?
- [ ] Metadata phản ánh đúng version của từng component?
- [ ] Giả thuyết được tách khỏi sự kiện đã xác minh?

**Ghi nhớ:** test report cho biết phép kiểm tra và điều kiện; log cho biết sự kiện; stack trace cho biết đường gọi của exception; distributed trace nối các thành phần trong một operation. Hãy liên kết chúng bằng run, request, operation, correlation và trace IDs; dùng timestamp chuẩn cùng build/environment metadata; giữ exception cause; ghi expected/actual cụ thể; và redaction dữ liệu nhạy cảm trước khi lưu hoặc chia sẻ. Log có cấu trúc và vừa đủ giúp định vị failure; overlogging, thiếu context hoặc retry làm mất evidence sẽ khiến điều tra khó hơn. Chỉ kết luận nguyên nhân khi nhiều nguồn evidence nhất quán hỗ trợ kết luận đó.
