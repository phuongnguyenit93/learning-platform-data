# Tương quan request ID với downstream output

Một request thường đi qua nhiều thành phần: API gateway, web service, worker, message broker, database, dịch vụ bên thứ ba và hệ thống tạo file hoặc báo cáo. Khi một output sai, thiếu hoặc đến muộn, đội vận hành cần lần ngược từ output đó về request đã khởi tạo, các bước xử lý trung gian và lỗi phát sinh. Request ID và correlation metadata giúp nối các dấu vết này thành một luồng có thể điều tra.

Tương quan chỉ hữu ích khi ID được tạo, truyền, lưu và xuất ra nhất quán. Ứng dụng cần phân biệt request ID với correlation ID và distributed trace context; truyền context qua cả HTTP lẫn message/job bất đồng bộ; gắn ID vào structured log, response header và metadata của output; đồng thời coi ID nhận từ client và mọi nội dung downstream là dữ liệu không tin cậy. ID hỗ trợ quan sát và điều tra, không phải credential, bằng chứng authorization hay khóa chống replay.

## 1. Vì sao cần tương quan request với downstream output?

Một request đồng bộ có thể tạo ra nhiều hoạt động downstream. Ví dụ API nhận yêu cầu xuất hóa đơn, ghi database, phát message, worker tạo PDF, object storage lưu file và notification service gửi email. Nếu chỉ log ở API, đội vận hành có thể biết request đã được nhận nhưng không biết worker nào tạo file, file nằm ở đâu hoặc bước nào thất bại.

Tương quan tốt cho phép:

- Tìm tất cả log liên quan đến một request hoặc workflow.
- Nối response API với các HTTP call, message, job và output được tạo sau đó.
- Phân biệt lỗi ở gateway, service chính, worker hay hệ thống bên ngoài.
- Điều tra output sai mà không phải tìm thủ công theo timestamp hoặc dữ liệu cá nhân.
- Theo dõi retry, timeout, redelivery và kết quả cuối cùng của một tác vụ bất đồng bộ.
- Hỗ trợ audit bằng các ID ổn định, có phạm vi và thời gian rõ ràng.

Không nên cố tương quan chỉ bằng timestamp, user ID hoặc payload. Timestamp có thể trùng, đồng hồ giữa máy lệch nhau, user có nhiều request đồng thời và payload có thể chứa dữ liệu nhạy cảm. ID chuyên dụng tạo khóa tra cứu ổn định hơn.

## 2. Phân biệt request ID, correlation ID và trace context

Các ID này liên quan nhưng phục vụ mục đích khác nhau:

| Khái niệm | Phạm vi | Cách dùng |
|---|---|---|
| Request ID | Một lần nhận/xử lý request tại một service hoặc ingress | Tra cứu log và response của request đó |
| Correlation ID | Một workflow hoặc business operation có thể kéo dài qua nhiều request/job | Nối các bước đồng bộ và bất đồng bộ của cùng một công việc |
| Trace ID | Một distributed trace gồm nhiều span | Gom các span của nhiều service trong tracing backend |
| Span ID | Một operation cụ thể bên trong trace | Xác định từng HTTP call, query, consumer operation hoặc bước xử lý |
| Message ID | Một message cụ thể trong broker | Nhận diện message qua delivery/retry |
| Causation ID | Event hoặc command trực tiếp gây ra event hiện tại | Lần theo quan hệ nhân quả giữa các message |

Một request ID không nhất thiết bằng trace ID. Một trace có thể bao gồm nhiều request riêng biệt; một workflow có thể tạo nhiều trace theo từng lần chạy hoặc từng giai đoạn. Correlation ID thường tồn tại lâu hơn một HTTP request và có thể được lưu trong message/job metadata.

Ví dụ: người dùng gửi request `POST /reports`. API tạo request ID `req-...`, gán correlation ID `report-job-...` cho workflow, rồi enqueue job. Worker xử lý message với request ID riêng của lần consume, nhưng giữ nguyên correlation ID để liên kết với request khởi tạo. OpenTelemetry tạo trace/span context cho từng operation và truyền qua các service theo W3C Trace Context.

Không dùng một trường `id` mơ hồ cho mọi mục đích. Đặt tên rõ như `request_id`, `correlation_id`, `trace_id`, `span_id`, `message_id` và `causation_id` để người đọc log không nhầm phạm vi.

## 3. Sinh request ID tại ranh giới tin cậy

Ứng dụng cần có một ID nội bộ cho mỗi request được chấp nhận. Có thể tạo bằng UUID ngẫu nhiên hoặc ID ngẫu nhiên đủ mạnh từ thư viện mật mã. ID nên có định dạng và độ dài cố định để dễ truyền qua header, log và hệ thống lưu trữ.

Không mặc định tin `X-Request-ID` do client gửi. Client có thể đặt giá trị chứa CR/LF, chuỗi cực dài, dữ liệu cá nhân hoặc cùng một ID cho nhiều request để gây nhầm lẫn trong log. Một lựa chọn an toàn là tạo request ID nội bộ ở ingress; nếu cần giữ ID bên ngoài để hỗ trợ đối tác, lưu nó ở trường riêng sau khi kiểm tra cú pháp và giới hạn.

Ví dụ Node.js:

~~~js
import { randomUUID } from 'node:crypto';
import { AsyncLocalStorage } from 'node:async_hooks';

export const requestContext = new AsyncLocalStorage();

app.use((req, res, next) => {
  const requestId = randomUUID();
  const context = { requestId };

  res.setHeader('X-Request-ID', requestId);
  requestContext.run(context, () => next());
});
~~~

Ví dụ tạo ID mới ở server thay vì phản chiếu header tùy ý từ client. Nếu hệ thống có gateway tin cậy đã tạo ID, có thể chấp nhận ID từ gateway sau khi xác thực đường kết nối, kiểm tra định dạng/độ dài và xác định rõ gateway là nguồn duy nhất; vẫn nên phân biệt external request ID với ID nội bộ nếu nhiều client có thể chọn ID.

Không đưa thông tin cá nhân, email, account number, token hoặc nội dung request vào ID. ID nên không mang ý nghĩa nghiệp vụ và không thể dùng để suy đoán quyền truy cập.

## 4. Kiểm tra ID đến từ client hoặc gateway

Nếu cần nhận một correlation ID từ client để nối log của hai hệ thống, hãy coi nó là input không tin cậy:

- Chỉ đọc từ header được quy định, không nhận cùng lúc nhiều alias có semantics khác nhau.
- Giới hạn chiều dài, ví dụ tối đa 64 hoặc 128 ký tự theo hợp đồng.
- Chỉ chấp nhận alphabet hẹp đã định nghĩa, chẳng hạn chữ ASCII, số, dấu gạch ngang và dấu gạch dưới.
- Từ chối CR, LF, control character, whitespace không cần thiết và giá trị rỗng.
- Không dùng giá trị này làm tên file, SQL identifier, shell argument có ý nghĩa lệnh hoặc path.
- Không cho client chọn trace/span ID tùy ý nếu hệ thống không có chính sách trust/trace-context rõ ràng.

Ví dụ validator:

~~~js
function readExternalCorrelationId(value) {
  if (typeof value !== 'string') return undefined;
  if (value.length < 1 || value.length > 64) return undefined;
  if (!/^[A-Za-z0-9_-]+$/.test(value)) return undefined;
  return value;
}
~~~

Nếu giá trị không hợp lệ, bỏ qua và tạo correlation ID nội bộ mới hoặc từ chối request theo hợp đồng API. Không nối trực tiếp raw header vào log; structured logging và validation phải được dùng cùng nhau.

## 5. Truyền context qua HTTP downstream

Khi service gọi service khác, cần truyền context có chọn lọc. Có thể truyền `X-Request-ID` để downstream log biết request gốc, nhưng mỗi service vẫn nên có request ID riêng cho inbound request của chính nó. Correlation ID giữ nguyên trong toàn workflow; trace context được inject theo chuẩn tracing.

Ví dụ dùng fetch:

~~~js
async function callInventoryService(url, options = {}) {
  const context = requestContext.getStore();
  const headers = new Headers(options.headers);

  if (context?.requestId) {
    headers.set('X-Correlation-ID', context.correlationId ?? context.requestId);
    headers.set('X-Origin-Request-ID', context.requestId);
  }

  return fetch(url, { ...options, headers });
}
~~~

Đây là ví dụ truyền correlation metadata nội bộ. Không gửi ID nội bộ tới mọi host bên ngoài một cách mặc định; chỉ truyền cho downstream đã được phê duyệt. Không ghi đè `Authorization`, cookie hoặc header bảo mật khác bằng dữ liệu context. Khi dùng OpenTelemetry, ưu tiên instrumentation/propagator chuẩn để inject `traceparent` và `tracestate` thay vì tự tạo trace header.

Một service nhận request nên ghi cả request ID local và correlation ID đã được xác thực/chuẩn hóa. Khi gọi service tiếp theo, nó có thể tạo span con trong trace hiện tại và giữ correlation ID của workflow.

## 6. Truyền context qua queue, event và background job

HTTP response có thể được trả về trước khi công việc hoàn tất. Khi API enqueue job, context phải được lưu cùng message hoặc job metadata; không thể dựa vào AsyncLocalStorage hoặc thread-local context sau khi request kết thúc.

Ví dụ message envelope:

~~~json
{
  "messageId": "msg-7c9...",
  "type": "GenerateReport",
  "correlationId": "corr-31a...",
  "causationId": "evt-8b2...",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "data": {
    "reportId": "rpt-2048"
  }
}
~~~

Đây là envelope minh họa; schema thực tế cần định nghĩa version, kích thước, quyền và metadata bắt buộc. Không đặt correlation ID trong business payload nếu broker hỗ trợ message headers/attributes riêng và hệ thống muốn tách metadata vận hành khỏi dữ liệu nghiệp vụ.

Khi consumer nhận message:

1. Validate envelope và giới hạn độ dài/format của metadata.
2. Giữ nguyên correlation ID đã được chấp nhận để liên kết workflow.
3. Tạo request/processing ID riêng cho lần consume hoặc attempt.
4. Extract trace context theo propagator đã cấu hình.
5. Ghi log bắt đầu/kết thúc, message ID, attempt và kết quả.
6. Khi phát event tiếp theo, truyền correlation ID và đặt causation ID là message/event đã gây ra bước mới.

Khi retry, correlation ID và message ID của cùng message nên giữ ổn định theo hợp đồng; attempt ID hoặc span ID mới phản ánh mỗi lần thử. Không thay correlation ID mỗi lần retry vì sẽ làm đứt mối liên hệ với request gốc.

## 7. Gắn ID vào downstream output

Output không chỉ là HTTP response. Một workflow có thể tạo file PDF/CSV, object storage object, email, webhook, event, notification hoặc bản ghi database. Chọn nơi gắn correlation metadata theo nhu cầu tra cứu và rủi ro lộ thông tin:

| Loại output | Cách tương quan phù hợp |
|---|---|
| HTTP response | Header `X-Request-ID` hoặc `X-Correlation-ID`; error body có thể chứa request ID hỗ trợ |
| Structured log | Trường riêng `request_id`, `correlation_id`, `trace_id`, `span_id` |
| Message/event | Message headers hoặc metadata envelope có schema |
| Background job | Job record lưu correlation ID và originating request ID |
| File/report | Metadata trong database/object metadata hoặc manifest nội bộ |
| Email/webhook | Correlation metadata trong hệ thống gửi; chỉ đưa ra ngoài nếu hợp đồng cho phép |
| Audit record | Actor, action, object, timestamp và correlation ID theo schema audit |

Không nhất thiết nhúng ID vào nội dung file hoặc email mà người nhận nhìn thấy. Thường tốt hơn là lưu ID trong metadata hoặc manifest để nhân viên hỗ trợ tra cứu. Nếu đưa vào response header, kiểm tra header value theo quy tắc HTTP và không phản chiếu ID chưa validate.

Ví dụ response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
X-Request-ID: 9b6f7c8d-...
X-Correlation-ID: 2d51a9e0-...

{
  "jobId": "job-2048",
  "status": "accepted",
  "correlationId": "2d51a9e0-..."
}
~~~

Chỉ trả correlation ID cho client khi nó có giá trị hỗ trợ vận hành và không tiết lộ cấu trúc nội bộ. ID không được dùng như secret để tải file hoặc xem job; endpoint tra cứu vẫn phải xác thực và kiểm tra quyền sở hữu.

## 8. Structured logging và context propagation

Log có cấu trúc giúp truy vấn theo ID mà không phải phân tích chuỗi tự do. Mỗi record nên có các trường thống nhất, ví dụ:

~~~json
{
  "timestamp": "2026-12-12T10:15:30.125Z",
  "level": "info",
  "service": "report-api",
  "event": "report.job.enqueued",
  "request_id": "req-...",
  "correlation_id": "corr-...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "job_id": "job-2048",
  "outcome": "accepted"
}
~~~

Giữ tên field và format nhất quán giữa service. Tránh một service ghi `requestId`, service khác ghi `req_id` và service khác lại nhúng ID vào message text. Chuẩn hóa schema log ở logger wrapper hoặc instrumentation chung.

Trong Node.js, AsyncLocalStorage có thể giữ request context qua các callback/Promise trong cùng process khi được dùng đúng cách. Với Java, có thể dùng context propagation của framework/MicroProfile/OpenTelemetry; với .NET dùng `Activity`/`AsyncLocal`; với Go truyền `context.Context` rõ qua call chain. Không giả định context tự truyền qua queue, process boundary hoặc remote call; phải inject/extract metadata tại ranh giới đó.

Tạo logger child/bound logger từ context để mọi log trong request tự có các trường ID. Tránh phải truyền ID bằng tay ở hàng chục hàm vì dễ thiếu một nhánh lỗi hoặc callback.

## 9. Distributed tracing và W3C Trace Context

Distributed tracing mô hình hóa một request/workflow thành trace gồm nhiều span. W3C Trace Context định nghĩa các header như `traceparent` và `tracestate` để truyền thông tin trace giữa các thành phần tương thích.

`traceparent` chứa version, trace ID, parent span ID và trace flags theo định dạng chuẩn. Nó không phải request ID, user identity hoặc authorization token. `tracestate` có thể chứa thông tin vendor-specific; chỉ giữ và truyền theo policy, không đưa dữ liệu cá nhân hoặc secret vào đó.

Ưu tiên OpenTelemetry SDK/auto-instrumentation và propagator chuẩn để tạo span, inject và extract context. Tự nối chuỗi `traceparent` dễ sai format, parent relationship, sampling flags hoặc xử lý version tương lai.

Không tin trace context từ Internet như bằng chứng về nguồn gốc. Caller có thể gửi trace ID tùy ý hoặc tạo lượng lớn trace ID duy nhất gây tăng cardinality. Tùy trust boundary, gateway có thể bắt đầu trace mới, tạo link tới remote context hoặc chỉ chấp nhận context từ upstream đã xác thực. Dù chọn cách nào, trace context không được dùng để cấp quyền.

Một correlation ID nghiệp vụ có thể sống lâu hơn một trace. Ví dụ report job được tạo trong request trace đầu tiên, chạy worker trong trace thứ hai và gửi email trong trace thứ ba; cả ba trace có thể cùng correlation ID của report job.

## 10. Tương quan lỗi, retry và output đến muộn

Khi downstream thất bại, log nên ghi ID ở mỗi ranh giới:

- Request được nhận và xác thực.
- Downstream call bắt đầu, timeout hoặc trả lỗi.
- Message được publish, consume, retry hoặc đưa vào DLQ.
- Job bắt đầu, tiến độ, kết quả và thời điểm hoàn tất.
- Output được lưu, publish, gửi hoặc bị từ chối.

Ghi outcome rõ ràng như `accepted`, `started`, `succeeded`, `failed`, `retried`, `cancelled` hoặc `expired`. Dùng event name ổn định và timestamp UTC. Nếu output đến muộn sau khi HTTP request đã kết thúc, correlation ID giúp tìm request gốc và job state mà không cần giữ request mở.

Không ghi cùng một exception đầy đủ ở mọi tầng nếu sẽ nhân bản dữ liệu nhạy cảm và làm nhiễu. Ghi lỗi có owner rõ ràng, thêm cause/reference và giữ stack trace ở nơi có quyền truy cập phù hợp. Khi một service wrap lỗi, giữ correlation/trace context để điều tra xuyên tầng.

## 11. Correlation ID không phải idempotency key

Correlation ID nhóm các hoạt động liên quan; nó không tự ngăn thực thi trùng. Nếu một message được giao lại, consumer cần message ID/idempotency key và durable deduplication. Không dùng correlation ID làm khóa unique cho mọi thao tác trong workflow vì một workflow hợp lệ có thể tạo nhiều event và nhiều output.

Tương tự, request ID không phải CSRF token, session ID, bearer token hay capability URL. Biết request ID không được phép mở rộng quyền truy cập. Mọi endpoint tra cứu job, report hoặc output phải kiểm tra authentication và authorization độc lập.

## 12. Tránh log injection và rò rỉ dữ liệu qua ID

ID do client hoặc downstream cung cấp vẫn là input. Nếu đưa raw ID vào log text, attacker có thể chèn newline hoặc ký tự điều khiển để giả mạo dòng log, làm hỏng parser hoặc gây nhầm lẫn khi điều tra.

Các kiểm soát cần có:

- Validate định dạng và độ dài ở ingress.
- Dùng structured logging thay cho nối chuỗi tự do.
- Encode/escape theo format log nếu buộc phải ghi text.
- Không ghi token, cookie, email, số điện thoại hoặc payload để tạo correlation ID.
- Không đưa raw query string hoặc URL có secret vào log; redaction trước khi lưu.
- Hạn chế quyền đọc log và đặt retention theo mục đích.
- Không hiển thị log/output trong dashboard bằng raw HTML; render như text.

Không dùng ID có thể dự đoán để làm bằng chứng quyền. Ngay cả UUID ngẫu nhiên cũng chỉ là identifier; không cấp quyền truy cập dựa vào tính khó đoán của nó. Nếu cần link tải file, dùng authorization hoặc signed URL có thời hạn và scope rõ ràng.

## 13. Cardinality, metrics và chi phí quan sát

Request ID, correlation ID, trace ID và user ID thường có cardinality rất cao. Chúng phù hợp làm field trong log và trace, nhưng không nên dùng làm label/tag của metric time series.

Metric nên dùng dimension giới hạn như service, route template, status class, operation type và outcome. Nếu gắn mỗi request ID thành label, hệ thống metrics có thể tạo hàng triệu time series, tăng chi phí và làm chậm truy vấn.

Tracing cũng cần sampling và retention hợp lý. Có thể giữ trace đầy đủ cho lỗi hoặc workflow quan trọng theo tail sampling, nhưng không thu thập dữ liệu nhạy cảm trong span attribute. Không dùng correlation ID làm metric label.

## 14. Ví dụ luồng end-to-end

Một API nhận yêu cầu tạo báo cáo và enqueue công việc:

~~~text
Client
  | POST /reports
  v
API ingress
  | tạo request_id; gán correlation_id
  | ghi log request.accepted
  v
Report service
  | ghi job + outbox trong transaction
  | publish message kèm correlation_id + trace context
  v
Message broker
  | giữ metadata khi redelivery
  v
Report worker
  | tạo processing request_id/span mới
  | giữ correlation_id của workflow
  | tạo PDF và lưu object metadata
  v
Object storage / notification
  | lưu job_id + correlation metadata
  v
Client polling / support dashboard
  | xác thực + authorization
  | tra cứu job/output bằng ID
~~~

Ở mỗi bước, log nên có `service`, `event`, `request_id` local, `correlation_id`, `trace_id`/`span_id` nếu có, `job_id` hoặc `message_id` liên quan và `outcome`. Khi worker tạo file, metadata của object hoặc record database lưu correlation ID để support tra cứu; không cần chèn ID vào nội dung PDF.

## 15. Kiểm thử context propagation

Kiểm thử không chỉ xác nhận header xuất hiện. Cần chứng minh ID giữ đúng quan hệ và không bị dùng sai:

- Request mới nhận request ID mới; ID từ client không thể ép ghi đè ID nội bộ.
- Correlation ID giữ ổn định qua HTTP call, queue, retry và job continuation.
- Mỗi service có thể ghi request ID local riêng nhưng vẫn liên kết về workflow gốc.
- Trace ID/span ID được inject/extract đúng qua HTTP và broker theo propagator.
- Hai request đồng thời không trộn context hoặc log field của nhau.
- Callback bất đồng bộ, timer và worker thread không làm mất hoặc dùng nhầm context.
- Message redelivery giữ message/correlation identity theo hợp đồng nhưng có attempt/span mới.
- Output file, event hoặc notification có metadata để tra cứu về job/request gốc.
- ID sai định dạng, quá dài, có CR/LF hoặc control characters bị từ chối/loại bỏ.
- Client biết request ID không thể truy cập job hoặc file của người khác.
- Log redaction loại bỏ token, cookie, payload và query string nhạy cảm.
- Metrics không có request ID/correlation ID làm label.

Dùng integration test với nhiều service/worker hoặc test harness mô phỏng broker. Có thể tạo một correlation ID cố định trong test fixture để truy vấn log, nhưng không dùng ID test đó làm cấu hình production.

## 16. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Tin `X-Request-ID` từ client | Log spoofing, ID dài hoặc chứa control character | Tạo ID nội bộ; validate external ID riêng |
| Dùng một ID cho request, trace và workflow | Mất ngữ nghĩa và khó lần theo quan hệ | Tách request/correlation/trace/span/message IDs |
| Chỉ truyền ID qua HTTP | Mất liên kết khi chuyển sang queue hoặc job | Lưu metadata trong message/job/outbox |
| Tạo correlation ID mới ở mỗi retry | Đứt liên kết với request gốc | Giữ correlation key; tạo attempt/span mới |
| Dùng correlation ID làm idempotency key | Chặn nhầm nhiều thao tác hợp lệ trong cùng workflow | Dùng message/business idempotency key riêng |
| Ghi ID bằng nối chuỗi log | Log injection và format không nhất quán | Structured logging và validation |
| Dùng ID làm quyền tải output | ID bị lộ có thể dẫn tới truy cập trái phép | Authorization hoặc signed URL có scope/expiry |
| Đưa ID vào metric label | Cardinality bùng nổ | Giữ ID trong log/trace; metric dùng dimension giới hạn |
| Tin traceparent từ mọi caller | Caller ngoài có thể gây trace spoofing hoặc cardinality cao | Chính sách trust boundary và propagator chuẩn |
| Ghi raw URL/payload để dễ tìm | Lộ token, PII và dữ liệu nghiệp vụ | Redaction và metadata tối thiểu |

## 17. Checklist triển khai

- [ ] Sinh request ID nội bộ tại ingress bằng nguồn ngẫu nhiên phù hợp.
- [ ] Tách request ID, correlation ID, trace ID, span ID, message ID và causation ID.
- [ ] Validate external correlation/request ID theo alphabet và length limit.
- [ ] Không dùng ID làm credential, authorization proof, CSRF token hoặc idempotency key.
- [ ] Truyền correlation metadata qua HTTP, message headers, job/outbox và output metadata.
- [ ] Dùng OpenTelemetry/W3C Trace Context propagator thay vì tự dựng traceparent.
- [ ] Tạo request/processing ID local cho mỗi service/consumer operation khi cần.
- [ ] Dùng AsyncLocalStorage/context propagation đúng phạm vi process; inject/extract tại ranh giới remote.
- [ ] Ghi structured logs với field name nhất quán và outcome rõ ràng.
- [ ] Gắn correlation metadata vào output record/object metadata, không nhúng vào nội dung người dùng nếu không cần.
- [ ] Redact token, cookie, PII, query string và payload nhạy cảm.
- [ ] Render ID/report trong dashboard như text và giới hạn độ dài.
- [ ] Không dùng ID cardinality cao làm metric label.
- [ ] Kiểm tra authorization độc lập khi tra cứu job, file hoặc report theo ID.
- [ ] Kiểm thử retry, redelivery, concurrent requests, context loss và log injection.

Tương quan request ID với downstream output đòi hỏi một hợp đồng ID rõ ràng và context propagation xuyên qua cả ranh giới đồng bộ lẫn bất đồng bộ. Hãy tạo request ID nội bộ, giữ correlation ID cho workflow, dùng trace context chuẩn cho distributed tracing và lưu metadata cùng job/output. Structured logging, validation và redaction giúp ID hữu ích cho điều tra mà không biến nó thành nguồn log injection, rò rỉ dữ liệu hoặc cơ chế cấp quyền.
