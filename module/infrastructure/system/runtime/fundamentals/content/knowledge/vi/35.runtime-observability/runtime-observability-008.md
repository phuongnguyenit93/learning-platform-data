# Gắn ngữ cảnh quan sát với tiến trình, luồng, tác vụ và yêu cầu

Khi một hệ thống gặp lỗi, một dòng log đơn lẻ thường không đủ để giải thích chuyện gì đã xảy ra. Một process có thể phục vụ nhiều request; một request có thể đi qua nhiều thread, task và service; một background job có thể tiếp tục sau khi request ban đầu đã kết thúc. Nếu log chỉ ghi thông báo mà không gắn định danh và ngữ cảnh phù hợp, người vận hành khó biết các sự kiện thuộc cùng một công việc hay thuộc những công việc khác nhau.

Quan sát runtime cần gắn dữ liệu với đúng phạm vi thực thi. **Process** cho biết sự kiện xảy ra trong instance thực thi nào; **thread** cho biết luồng thực thi hệ điều hành nào đang thực hiện; **task** mô tả một đơn vị công việc do runtime hoặc scheduler quản lý; **request** mô tả một yêu cầu nghiệp vụ hoặc giao tiếp được xử lý. Các phạm vi này có quan hệ nhưng không đồng nhất: một request có thể đi qua nhiều thread, một thread có thể xử lý nhiều request theo thời gian, và một task có thể tiếp tục chạy sau khi request gốc đã trả kết quả.

Trong module **RUNTIME_FUNDAMENTALS**, bài này xem runtime là môi trường thực thi của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các runtime khác nhau có thể đặt tên hoặc cung cấp API context khác nhau, nhưng nguyên tắc chung là tạo định danh rõ ràng, truyền ngữ cảnh đúng qua các ranh giới thực thi, giới hạn vòng đời và kết nối log, metric, trace với cùng một mô hình quan sát.

## 1. Vì sao cần gắn ngữ cảnh quan sát?

### 1.1. Sự kiện riêng lẻ thiếu mối liên hệ

Giả sử log ghi:

~~~text
Database timeout
Retrying operation
Request completed
~~~

Nếu không có context, ta không biết:

- Ba sự kiện có thuộc cùng một request không?
- Chúng xảy ra trong cùng process hay ở nhiều service?
- Retry được thực hiện bởi thread nào hoặc task nào?
- Request nào đã gọi database?
- Request có thành công sau retry hay chỉ một bước con hoàn tất?
- Lỗi có ảnh hưởng đến một tenant hay nhiều tenant?

Context biến các dòng log riêng lẻ thành một chuỗi sự kiện có thể truy vết.

### 1.2. Runtime có nhiều đơn vị thực thi đồng thời

Một process server có thể chứa nhiều thread. Thread pool tái sử dụng thread cho nhiều request. Runtime bất đồng bộ có thể chạy nhiều task trên cùng một thread hoặc chuyển một task giữa các thread. Một request có thể tạo child task, gọi service khác rồi nhận callback sau đó.

Vì vậy, không thể dùng một định danh duy nhất như thread ID để đại diện cho toàn bộ request hoặc công việc.

### 1.3. Context giúp nối các tín hiệu observability

Ba tín hiệu quan sát thường gặp:

- **Logs:** sự kiện rời rạc có thời điểm, mức độ và nội dung.
- **Metrics:** phép đo được tổng hợp theo thời gian, ví dụ request count, latency hoặc error rate.
- **Traces:** chuỗi span biểu diễn đường đi của một operation qua các thành phần.

Context chung giúp nối một log với trace, một request với metric tổng hợp và một lỗi ở service downstream với request ở service upstream.

### 1.4. Context phục vụ điều tra và vận hành

Khi có định danh và quan hệ rõ, người vận hành có thể:

- Tìm toàn bộ sự kiện của một request.
- Xác định process/container đã xử lý request.
- Phân biệt thread đang chạy với task logic.
- Theo dõi child task hoặc background job.
- Đo latency theo từng đoạn.
- Phát hiện retry, timeout và cancellation.
- So sánh hành vi giữa các instance hoặc phiên bản.

## 2. Mô hình process, thread, task và request

### 2.1. Process

**Process** là một instance chương trình được hệ điều hành quản lý, thường có address space, process identity, tài nguyên và vòng đời riêng.

Thông tin quan sát ở cấp process có thể gồm:

- Process ID (PID) hoặc process handle.
- Process start time.
- Executable/image identity.
- Host, node hoặc container identity.
- Runtime version và application version.
- Process role hoặc service instance.
- Exit code và termination reason.

PID chỉ có ý nghĩa trong phạm vi host và một khoảng thời gian. Hệ điều hành có thể tái sử dụng PID sau khi process kết thúc. Khi lưu dữ liệu lâu dài, nên kết hợp PID với host/container identity và process start time hoặc một process instance ID riêng.

### 2.2. Thread

**Thread** là một luồng thực thi được OS hoặc runtime quản lý. Thread có execution state và có thể được scheduler chuyển giữa các CPU core.

Thông tin quan sát có thể gồm:

- Thread ID.
- Thread name nếu có.
- Process ID chứa thread.
- Trạng thái runnable, running, blocked hoặc waiting nếu runtime/OS cung cấp.
- CPU time hoặc stack snapshot.
- Thread role như worker, I/O, GC hoặc runtime service.

Thread ID thường không phải định danh nghiệp vụ. Thread pool có thể tái sử dụng cùng thread cho nhiều request; thread ID vì thế không thể thay request ID.

### 2.3. Task

**Task** là một đơn vị công việc do runtime, scheduler hoặc application quản lý. Task có thể là:

- Một operation bất đồng bộ.
- Một job trong queue.
- Một coroutine hoặc fiber.
- Một callback.
- Một công việc được scheduler lập lịch.
- Một bước con của request.

Task không nhất thiết gắn cố định với một OS thread. Nó có thể tạm dừng, chờ I/O rồi tiếp tục trên thread khác. Một số runtime cung cấp task ID; một số không có ID ổn định và ứng dụng cần tạo operation ID.

### 2.4. Request

**Request** là một đơn vị yêu cầu được nhận từ client hoặc thành phần khác. Request có thể là HTTP request, RPC call, message delivery, command hoặc operation nghiệp vụ.

Request thường có:

- Request ID hoặc correlation ID.
- Trace ID và span ID nếu có tracing.
- Caller/client identity đã được xác thực.
- Operation/route hoặc message type.
- Tenant hoặc partition context nếu được phép ghi nhận.
- Deadline, timeout và cancellation state.
- Kết quả và error classification.

Một request có thể tạo nhiều task và chạm nhiều process/service. Một request ID chỉ duy nhất trong phạm vi được thiết kế; nếu đi qua hệ thống phân tán, cần quy tắc tạo và truyền ID rõ ràng.

### 2.5. Các phạm vi không thay thế nhau

| Phạm vi | Trả lời câu hỏi | Không thể đại diện cho |
|---|---|---|
| Process | Instance chương trình nào? | Request hoặc task cụ thể |
| Thread | Luồng thực thi OS nào? | Công việc logic xuyên thread |
| Task | Đơn vị công việc runtime nào? | Toàn bộ request phân tán |
| Request | Yêu cầu nào đang được xử lý? | Process/thread vật lý |
| Trace | Đường đi của operation qua nhiều span? | Danh tính người dùng hoặc quyền |
| Span | Đoạn công việc nào trong trace? | Toàn bộ vòng đời process |

## 3. Context là gì?

### 3.1. Execution context

**Execution context** là tập thông tin gắn với một đơn vị thực thi tại một thời điểm. Nó có thể gồm:

- Process hoặc service instance identity.
- Thread hoặc task identity.
- Request/correlation ID.
- Trace ID và span ID hiện tại.
- Operation name.
- Deadline và cancellation signal.
- Tenant hoặc caller context đã được xác minh.
- Các thuộc tính môi trường cần cho diagnostics.

Không phải mọi thông tin đều nên được đưa vào mọi log hoặc truyền qua mọi boundary. Context cần tối thiểu, có mục đích và tuân thủ chính sách dữ liệu.

### 3.2. Context tĩnh và context động

- **Context tĩnh** ít thay đổi trong vòng đời process, ví dụ service name, build version, host hoặc deployment region.
- **Context động** thay đổi theo request/task, ví dụ request ID, trace ID, operation, deadline hoặc tenant context.

Tách hai loại giúp tránh lặp metadata tĩnh trong mọi event nếu hệ thống log hỗ trợ resource attributes hoặc process-level metadata.

### 3.3. Context không đồng nghĩa với global state

Một biến global chứa request ID hiện tại sẽ sai khi nhiều request chạy đồng thời. Request A có thể ghi đè context của request B, khiến log bị gắn nhầm.

Context phải được gắn với execution flow phù hợp: thread-local khi execution thực sự gắn với thread; task-local hoặc async context khi task có thể chuyển thread; explicit parameter khi cần ranh giới rõ và dễ kiểm thử.

### 3.4. Context cần có nguồn tin cậy

Một số field đến từ hệ thống vận hành, một số do caller truyền, một số do ứng dụng tạo. Cần phân biệt:

- Metadata do platform/host cấp.
- Identity được authentication xác minh.
- ID correlation do ứng dụng tạo hoặc chấp nhận theo policy.
- Header hoặc baggage do client gửi.
- Attribute do runtime tự quan sát.

Không được xem mọi field trong context là sự thật đã xác minh.

## 4. Định danh quan sát

### 4.1. Process ID và process instance ID

PID hữu ích khi liên kết log ứng dụng với OS event, nhưng có thể tái sử dụng và chỉ có ý nghĩa trong phạm vi host. Một process instance ID ngẫu nhiên hoặc duy nhất trong mỗi lần khởi động giúp phân biệt các lần restart của cùng service.

Nên ghi kết hợp:

- Service name.
- Host/node hoặc container identity.
- PID.
- Process start time hoặc process instance ID.
- Application/runtime version.

### 4.2. Thread ID và thread name

Thread ID hỗ trợ điều tra stack, CPU usage và deadlock. Thread name giúp người đọc nhận biết vai trò. Tuy nhiên, thread name có thể trùng và thread ID có thể tái sử dụng; không dùng chúng làm khóa correlation xuyên thời gian.

### 4.3. Task ID

Task ID phân biệt các đơn vị công việc trong runtime hoặc application. Nếu runtime không cung cấp task ID ổn định, ứng dụng có thể tạo ID cho operation/task khi đưa nó vào scheduler.

Task ID nên được ghi cùng parent task hoặc request ID nếu task được sinh từ một công việc khác.

### 4.4. Request ID và correlation ID

Request ID nhận diện một request cụ thể. Correlation ID là định danh dùng để liên kết một nhóm sự kiện hoặc operation liên quan. Trong hệ thống đơn giản, hai ID có thể giống nhau; trong hệ thống phức tạp, một correlation ID có thể liên kết nhiều request hoặc job.

Tên gọi giữa các nền tảng không thống nhất. Điều quan trọng là định nghĩa scope, uniqueness, nguồn tạo và quy tắc truyền.

### 4.5. Trace ID và span ID

Trace ID nhận diện một trace gồm nhiều span. Span ID nhận diện một đoạn công việc trong trace. Một span có thể có parent span để thể hiện quan hệ gọi hoặc quan hệ nhân quả.

Trace ID giúp tìm toàn bộ đường đi; span ID giúp định vị đúng đoạn công việc. Request ID và trace ID có thể được liên kết nhưng không nhất thiết phải là cùng một giá trị.

### 4.6. Không dùng ID làm bí mật hoặc quyền

ID correlation thường có thể xuất hiện trong log, header hoặc trace backend. Không dùng ID đoán được như bằng chứng authorization. Biết request ID hoặc trace ID không được phép cấp quyền đọc dữ liệu hay điều khiển operation.

## 5. Mô hình quan hệ giữa các phạm vi

### 5.1. Một request có thể dùng nhiều task

~~~text
Process P
  |
  +-- Request R1
  |     |
  |     +-- Task T1: validate
  |     +-- Task T2: query database
  |     +-- Task T3: call remote service
  |
  +-- Request R2
        |
        +-- Task T4: process message
~~~

Một process có thể xử lý nhiều request đồng thời. Mỗi request có thể sinh nhiều task con.

### 5.2. Một thread có thể phục vụ nhiều request theo thời gian

~~~text
Worker thread W1
  time ---->
  [Request R1] [Request R7] [Request R9]

Worker thread W2
  time ---->
  [Request R2] [Request R3] [Request R8]
~~~

Thread pool tái sử dụng worker. Khi một request hoàn tất, thread có thể xử lý request khác. Context của request trước phải được xóa hoặc thay thế trước khi worker được tái sử dụng.

### 5.3. Một task có thể đổi thread

~~~text
Task T
  |
  +-- starts on Thread A
  |
  +-- awaits I/O
  |
  +-- resumes on Thread C
  |
  +-- completes
~~~

Task context cần theo task hoặc execution flow, không phụ thuộc vào thread ban đầu.

### 5.4. Một request có thể đi qua nhiều process

~~~text
Client
  |
  v
Gateway process
  |
  v
API process
  |
  +------> Database service
  |
  v
Worker process
  |
  v
Message broker
~~~

Mỗi process có process identity riêng. Request/trace context được truyền qua protocol hoặc message metadata để liên kết sự kiện giữa các process.

### 5.5. Quan hệ cha-con và quan hệ nhân quả

Không phải mọi task liên quan đều là child task theo nghĩa thực thi. Một job có thể được enqueue bởi request rồi chạy vài phút sau trên worker khác. Khi đó cần ghi quan hệ caused-by hoặc link đến trace/request nguồn thay vì giả định request cha vẫn còn sống.

## 6. Structured logging

### 6.1. Log có cấu trúc

Structured log ghi sự kiện dưới dạng field có tên và kiểu rõ ràng thay vì chỉ nối chuỗi tự do.

Ví dụ:

~~~json
{
  "timestamp": "2026-12-03T10:15:30.120Z",
  "severity": "ERROR",
  "message": "Database operation timed out",
  "service.name": "orders-api",
  "process.instance_id": "proc-7f2a",
  "process.pid": 4120,
  "thread.id": 18,
  "task.id": "task-91",
  "request.id": "req-a82",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span.id": "00f067aa0ba902b7",
  "operation": "load-order",
  "duration_ms": 1200
}
~~~

Tên field trong ví dụ chỉ mang tính minh họa. Nên dùng schema nhất quán trong toàn hệ thống và tuân thủ quy ước của logging platform.

### 6.2. Log event thay vì câu văn khó truy vấn

Một event nên có:

- Timestamp.
- Severity.
- Event name hoặc message.
- Service/process identity.
- Context ID phù hợp.
- Operation.
- Kết quả hoặc error classification.
- Duration nếu event đại diện operation đã hoàn tất.

Không cần lặp mọi field ở mọi dòng nếu log pipeline tự bổ sung process/resource metadata.

### 6.3. Correlation field

Các field thường hữu ích:

- process.instance_id
- process.pid
- thread.id
- task.id
- request.id
- correlation.id
- trace.id
- span.id
- parent.span_id

Chọn field theo khả năng truy vấn và schema của hệ thống. Không tạo quá nhiều tên field gần nghĩa nhưng không có định nghĩa rõ.

### 6.4. Error log cần giữ quan hệ

Khi một task con thất bại, log nên có task ID, parent/request context và trace/span nếu có. Nếu lỗi được wrap hoặc truyền lên nhiều tầng, giữ error cause và operation context để tránh chỉ thấy một thông báo chung ở tầng cuối.

### 6.5. Tránh log trùng lặp vô ích

Nếu mỗi tầng đều ghi cùng một stack trace cho một lỗi được truyền lên, log volume tăng và việc đếm lỗi bị sai. Có thể log đầy đủ tại boundary xử lý lỗi hoặc nơi quyết định retry/fail, còn tầng trung gian ghi event ngắn có correlation.

### 6.6. Context không thay nội dung event

Một log có trace ID nhưng message không nói thao tác gì vẫn khó hiểu. Context giúp nối sự kiện; event name, operation và error classification vẫn cần rõ ràng.

## 7. Metrics và nhãn context

### 7.1. Metrics đo hành vi tổng hợp

Metric thường được tổng hợp theo service, operation, status hoặc một số dimension ổn định. Ví dụ:

- Request count.
- Error count.
- Request duration histogram.
- Active task count.
- Queue depth.
- Worker utilization.
- Runtime pause duration.
- Process memory và CPU usage.

### 7.2. Không gắn ID duy nhất làm metric label

Request ID, trace ID, span ID, task ID hoặc user ID thường có cardinality rất cao. Nếu dùng chúng làm metric label, số time series có thể tăng theo lượng request và làm hệ thống metrics tốn bộ nhớ, CPU hoặc vượt quota.

Các ID chi tiết phù hợp hơn với log và trace. Metric nên dùng dimension có tập giá trị giới hạn như service, operation, status class, region hoặc workload type.

### 7.3. Context metric ở đúng scope

Metric process-level như RSS, CPU time hoặc thread count nên gắn process/service instance metadata. Metric request-level như latency nên được tổng hợp theo operation/status, không cần tạo một series cho từng request.

### 7.4. Histogram và percentile

Histogram latency cho phép tổng hợp phân phối và ước lượng percentile ở backend phù hợp. Cần chọn bucket/range phù hợp với SLO; metric trung bình đơn lẻ không phản ánh tail latency.

### 7.5. Metric không phải trace

Metric cho biết xu hướng hoặc mức tổng hợp; trace giúp điều tra một operation cụ thể. Không nên cố nhét toàn bộ đường đi của từng request vào metric labels.

## 8. Distributed tracing và span context

### 8.1. Trace và span

Trace là tập span liên quan đến một operation xuyên qua một hoặc nhiều thành phần. Span mô tả một đoạn công việc có thời điểm bắt đầu/kết thúc và metadata riêng.

~~~text
Trace R
  |
  +-- Span A: API request
        |
        +-- Span B: database query
        |
        +-- Span C: remote service call
              |
              +-- Span D: downstream processing
~~~

### 8.2. Parent-child relationship

Span con thường được tạo khi một operation gọi hoặc khởi phát operation khác. Parent span ID thể hiện quan hệ trong trace. Một số công việc bất đồng bộ có thể dùng span link thay vì parent-child nếu quan hệ không phải call stack trực tiếp.

### 8.3. Context propagation

Khi gọi service khác, client có thể truyền trace context qua header hoặc metadata của protocol. Service nhận tạo span mới và liên kết với context được truyền theo quy tắc tracing.

Không phải mọi protocol đều có cùng header; cần chọn chuẩn phù hợp và xử lý trường hợp context thiếu hoặc không hợp lệ.

### 8.4. Trace context không phải authorization context

Trace context chỉ phục vụ correlation và tracing. Nó không chứng minh caller đã được xác thực, không cấp quyền và không nên được dùng thay credential.

### 8.5. Sampling

Hệ thống có thể lấy mẫu trace để giảm chi phí lưu trữ và xử lý. Head sampling quyết định sớm; tail sampling có thể quyết định sau khi quan sát thêm thuộc tính hoặc kết quả trace.

Sampling có nghĩa không phải request nào cũng có trace đầy đủ. Vì vậy, request ID hoặc log/metric phù hợp vẫn hữu ích cho điều tra khi trace không được lưu.

### 8.6. Span không nên kéo dài tùy tiện

Một span nên đại diện cho một operation có thời gian và ý nghĩa rõ. Không mở span cho toàn bộ vòng đời process hoặc giữ span request mở hàng giờ chỉ vì background job được tạo từ request đó. Với công việc tiếp tục sau request, tạo trace/span riêng và link đến context nguồn.

## 9. Truyền context qua thread và task

### 9.1. Synchronous call

Trong lời gọi đồng bộ, context có thể được truyền qua call stack hoặc execution context của thread. Log trong các hàm con có thể nhìn thấy context hiện tại nếu runtime cung cấp cơ chế phù hợp.

### 9.2. Thread-local context

Thread-local storage gắn dữ liệu với thread. Nó hữu ích khi một operation chạy liên tục trên cùng thread, nhưng có rủi ro:

- Thread pool tái sử dụng thread cho request khác.
- Context cũ còn sót nếu không clear.
- Task bất đồng bộ tiếp tục trên thread khác.
- Callback có thể chạy trong context không mong đợi.

Thread-local chỉ nên dùng khi lifetime và scheduling semantics phù hợp.

### 9.3. Async/task-local context

Runtime có thể cung cấp async-local, task-local hoặc execution context được capture khi tạo continuation. Cơ chế này giúp context theo logical task khi task chuyển thread.

Tuy nhiên, context propagation có thể không tự động qua mọi boundary, đặc biệt khi dùng native callback, custom scheduler, detached thread hoặc queue ngoài process.

### 9.4. Explicit context parameter

Truyền context như tham số tường minh làm dependency dễ nhìn thấy và dễ kiểm thử:

~~~text
handleRequest(request, context)
  -> loadData(id, context)
  -> callService(data, context)
~~~

Cách này có thể tạo thêm tham số nhưng tránh phụ thuộc vào ambient global state và giúp xác định rõ context nào được truyền.

### 9.5. Capture và restore

Khi đưa công việc vào scheduler, runtime có thể capture context hiện tại và restore khi task chạy. Cần biết:

- Field nào được capture?
- Context có được copy hay chia sẻ reference?
- Field nào mutable?
- Khi task hoàn tất, context có được restore/clear?
- Child task có được context riêng không?

Nếu context là object mutable được chia sẻ giữa nhiều task, các task có thể ghi đè field của nhau.

### 9.6. Cleanup khi task kết thúc

Context cần có lifecycle rõ. Khi task kết thúc, cancel hoặc fail, runtime/application phải kết thúc span, xóa ambient context theo cơ chế phù hợp và không để worker tái sử dụng mang context của task cũ.

## 10. Context propagation qua queue và background job

### 10.1. Queue tạo ranh giới thời gian

Một request có thể enqueue job rồi trả response ngay. Worker xử lý job sau đó, có thể trên process và host khác.

~~~text
Request R
   |
   v
Producer process
   |
   +-- publish message + context metadata
             |
             v
          Queue
             |
             v
       Worker process
             |
             v
        Background job
~~~

### 10.2. Metadata nên truyền

Message có thể mang:

- Message/job ID.
- Correlation ID.
- Trace context hoặc span link.
- Operation type.
- Creation timestamp.
- Deadline/expiry nếu có.
- Tenant context đã được xác minh và cần cho job.

Không đưa toàn bộ request object, credential hoặc context nhạy cảm vào message chỉ để phục vụ tracing.

### 10.3. Job ID khác request ID

Một request có thể tạo nhiều job; một job có thể được retry nhiều lần. Job ID nhận diện công việc bền vững; attempt ID nhận diện một lần thực thi; request/correlation ID liên kết job với nguồn khởi tạo.

### 10.4. Retry và duplicate delivery

Message có thể được giao lại. Mỗi attempt nên có thông tin attempt hoặc delivery count nếu broker cung cấp. Giữ job ID/correlation để nối các lần thử, nhưng tạo span mới cho từng attempt để đo riêng latency và lỗi.

### 10.5. Context có thể hết hạn

Request ban đầu có thể đã kết thúc hoặc deadline đã hết khi worker nhận job. Background job cần deadline và policy riêng; không nên mặc định dùng nguyên timeout của request cũ nếu job được thiết kế chạy độc lập.

### 10.6. Detached work

Nếu ứng dụng khởi chạy background task không được quản lý bởi lifecycle của request, cần quyết định:

- Task có tiếp tục khi client disconnect không?
- Ai sở hữu cancellation?
- Task có được drain khi shutdown không?
- Trace nào liên kết task?
- Job có được durable queue quản lý không?

Một task detached không nên vô tình giữ request context mutable hoặc tài nguyên đã hết lifetime.

## 11. Context propagation qua IPC và network

### 11.1. Ranh giới process

Thread-local hoặc task-local context không tự đi qua process boundary. Muốn liên kết sự kiện giữa hai process, context cần được serialize vào protocol/header/message metadata.

### 11.2. Chọn field được phép truyền

Chỉ truyền field cần cho correlation và operation:

- Trace context.
- Request/correlation ID.
- Operation name hoặc message type.
- Deadline nếu protocol hỗ trợ.
- Caller/tenant context đã được xác minh khi nghiệp vụ cần.

Không truyền stack snapshot, toàn bộ environment hoặc credential trong context quan sát.

### 11.3. Validate incoming context

Context do remote caller gửi có thể thiếu, sai định dạng hoặc bị cố ý tạo giá trị gây quá tải. Receiver nên:

- Kiểm tra định dạng và độ dài.
- Giới hạn số field/baggage.
- Không tin field dùng cho authorization nếu chưa xác minh.
- Tạo context mới khi context đầu vào không hợp lệ theo policy.
- Tránh ghi raw unbounded value vào log.

### 11.4. Header propagation

HTTP/RPC middleware có thể trích xuất và inject trace context. Middleware cần chạy ở boundary rõ ràng, tránh nhiều lớp cùng tạo trace mới hoặc ghi đè parent context không đúng.

### 11.5. Context qua gateway

Gateway có thể nhận request từ bên ngoài và tạo trace mới, hoặc tiếp tục trace context từ upstream theo policy. Với public traffic, cần cân nhắc trust của incoming trace context và tránh cho caller điều khiển các field nội bộ tùy ý.

### 11.6. Message protocol riêng

Với protocol nội bộ, định nghĩa field context trong envelope/schema và versioning rõ. Không dựa vào header ngầm hoặc biến môi trường của process vì chúng không đi cùng message một cách tự nhiên.

## 12. Context propagation và cancellation/deadline

### 12.1. Deadline là một phần ngữ cảnh thực thi

Deadline cho biết thời điểm sau đó kết quả không còn hữu ích hoặc operation phải dừng theo contract. Nó khác timeout riêng của từng bước.

### 12.2. Propagate remaining budget

Nếu request có deadline tổng thể, mỗi dependency call nên nhận phần thời gian còn lại thay vì đặt timeout độc lập quá dài. Điều này giúp tránh một request đã hết hạn nhưng vẫn giữ thread, socket hoặc connection.

### 12.3. Cancellation context

Cancellation signal thông báo công việc không còn cần tiếp tục. Nó có thể xuất phát từ:

- Client disconnect.
- Deadline hết hạn.
- Parent task bị cancel.
- Service shutdown.
- Operator yêu cầu dừng job.

Không phải mọi task đều phải cancel ngay; một số operation cần hoàn tất transaction hoặc cleanup an toàn.

### 12.4. Observability của cancellation

Log/trace nên phân biệt:

- Timeout.
- Explicit cancellation.
- Client disconnect.
- Parent cancellation.
- Shutdown cancellation.
- Operation bị reject trước khi bắt đầu.

Đừng ghi mọi trường hợp thành generic error nếu hệ thống cần phân tích retry và SLO.

### 12.5. Deadline không phải thời gian bắt đầu

Timestamp tạo request, timestamp bắt đầu xử lý và deadline là ba khái niệm khác nhau. Nên lưu đúng semantics và dùng monotonic clock để đo elapsed duration trong process khi phù hợp.

## 13. Context và identity: những gì không được đánh đồng

### 13.1. Correlation ID không phải user identity

Request ID, trace ID hoặc task ID chỉ nhận diện công việc. Chúng không chứng minh ai gửi request hoặc ai có quyền thao tác.

### 13.2. Tenant ID cần nguồn tin cậy

Tenant ID có thể cần để phân nhóm metric/log hoặc routing. Nếu client tự gửi tenant ID, ứng dụng phải xác minh user/service có quyền với tenant đó trước khi coi field là context đã xác thực.

### 13.3. Service identity và end-user identity

Một service có thể gọi database bằng service account chung trong khi request đến từ nhiều end user. Cần giữ end-user context đã xác minh ở application layer nếu cần audit hoặc authorization; không nhầm service credential với user identity.

### 13.4. Không đưa credential vào baggage

Trace baggage hoặc metadata context có thể được truyền qua nhiều service và lưu trong tracing backend. Không chứa access token, password, private key hoặc dữ liệu nhạy cảm trong baggage.

### 13.5. Context không thay business audit

Trace cho biết operation đi qua đâu và mất bao lâu. Business audit cần ghi ai đã thực hiện hành động nghiệp vụ nào trên tài nguyên nào và kết quả ra sao. Hai mục tiêu có thể liên kết nhưng không thay thế nhau.

## 14. Context schema và naming convention

### 14.1. Schema thống nhất

Các service nên thống nhất tên và semantics của field. Ví dụ, request ID ở gateway và worker phải mang cùng ý nghĩa; task ID không nên được ghi vào field request ID chỉ vì hệ thống log có một cột ID duy nhất.

### 14.2. Field cơ bản

| Nhóm | Field ví dụ | Scope |
|---|---|---|
| Service | service.name, service.version | Service |
| Deployment | environment, region, deployment.id | Deployment |
| Process | process.instance_id, process.pid, process.start_time | Process |
| Thread | thread.id, thread.name | Thread |
| Task | task.id, task.parent_id, task.type | Task |
| Request | request.id, correlation.id, operation | Request |
| Trace | trace.id, span.id, parent.span_id | Trace/span |
| Timing | timestamp, duration, deadline | Event/operation |
| Result | status, error.type, outcome | Operation |

Tên field chỉ là ví dụ. Nếu dùng schema chuẩn của telemetry platform, ưu tiên convention chính thức của platform đó.

### 14.3. Cardinality

Một field có thể có nhiều giá trị khác nhau:

- Low cardinality: status class, operation type, region.
- Medium cardinality: service instance, deployment version.
- High cardinality: request ID, trace ID, user ID, raw URL.

High-cardinality field có thể phù hợp trong log/trace nhưng nguy hiểm khi dùng làm metric label hoặc index key không giới hạn.

### 14.4. Optional field và missing context

Không phải mọi event đều có request ID. Startup log, GC event, background maintenance hoặc process crash có thể chỉ có process context. Schema cần cho phép field vắng mặt và không gán giá trị giả như một ID chung cho mọi event.

### 14.5. Versioning schema

Khi đổi tên hoặc ý nghĩa field, cần version hoặc migration policy. Nếu một service dùng request.id cho inbound request còn service khác dùng cho job ID, correlation query có thể trả kết quả sai dù field name giống nhau.

## 15. Clock, timestamp và thứ tự sự kiện

### 15.1. Wall clock

Wall clock là thời gian lịch do hệ thống cung cấp. Nó hữu ích để hiển thị timestamp và so sánh sự kiện giữa các host, nhưng có thể bị điều chỉnh bởi đồng bộ thời gian hoặc thao tác quản trị.

### 15.2. Monotonic clock

Monotonic clock tăng theo thời gian và phù hợp để đo elapsed duration trong cùng một clock domain. Nó không nhất thiết ánh xạ trực tiếp sang thời gian lịch.

Đo latency nên dùng monotonic clock hoặc timer API phù hợp; timestamp log thường dùng wall clock.

### 15.3. Clock skew

Nhiều host có thể lệch clock. Trace phân tán có thể hiển thị timestamp không hoàn toàn theo thứ tự nhân quả dù parent-child relation đúng.

Cần đồng bộ clock ở mức phù hợp, nhưng không giả định timestamp tuyệt đối luôn xác định thứ tự chính xác giữa hai máy.

### 15.4. Causality và event order

Để hiểu thứ tự, kết hợp:

- Parent/child span relationship.
- Message ID và enqueue/dequeue event.
- Sequence number nếu có.
- Process-local monotonic duration.
- Wall-clock timestamp.

Timestamp đơn lẻ không đủ để chứng minh quan hệ nhân quả.

### 15.5. PID và thread ID reuse

PID và thread ID có thể được tái sử dụng. Khi phân tích log cũ, cần kết hợp host identity, process instance ID, start time và thời điểm sự kiện để tránh gộp hai process/thread khác nhau.

## 16. Context lifecycle và rò rỉ ngữ cảnh

### 16.1. Context được tạo ở boundary

Request context thường được tạo hoặc tiếp nhận ở ingress boundary. Process context được tạo khi startup. Task context được tạo khi schedule công việc. Span context được tạo khi bắt đầu operation được instrument.

### 16.2. Context phải kết thúc đúng lúc

Khi request/task/span hoàn tất, cần:

- Đánh dấu outcome.
- Ghi duration.
- Kết thúc span.
- Xóa ambient context theo cơ chế runtime.
- Release resource liên quan.
- Không để context cũ ảnh hưởng operation tiếp theo.

### 16.3. Context leakage trong thread pool

Nếu request A đặt request ID trong thread-local nhưng không clear, worker có thể xử lý request B và ghi log với ID của A. Đây là lỗi correlation nghiêm trọng vì log nhìn có vẻ hợp lệ nhưng liên kết sai.

Dùng scope/binding có cleanup trong finally hoặc API context propagation có lifecycle được runtime quản lý.

### 16.4. Context leakage giữa task

Một task có thể capture reference đến context mutable của parent. Nếu parent sửa field hoặc kết thúc, child task có thể quan sát trạng thái không mong muốn. Nên dùng immutable snapshot hoặc copy field được phép truyền.

### 16.5. Detached task và context retention

Task chạy nền có thể giữ reference đến request object, user data hoặc large payload lâu hơn cần thiết. Chỉ truyền field cần cho job; không capture toàn bộ request context một cách vô thức.

### 16.6. Shutdown

Khi process shutdown, runtime có thể drain task, cancel task hoặc terminate ngay. Context cần ghi nhận shutdown reason và job outcome để tránh nhầm với business failure bình thường.

## 17. Sampling, cardinality và chi phí observability

### 17.1. Observability có chi phí

Mỗi log, span, attribute và metric đều tiêu thụ CPU, memory, network và storage. Ghi mọi event ở mức chi tiết cao có thể làm hệ thống chậm hoặc tự gây resource exhaustion.

### 17.2. Sampling theo mục tiêu

Có thể:

- Sample một tỷ lệ trace thông thường.
- Giữ lại trace có error.
- Giữ trace latency cao theo tail sampling.
- Tăng sampling tạm thời khi điều tra.
- Giảm verbosity cho operation có volume rất lớn.

Policy cần cân bằng khả năng điều tra và chi phí.

### 17.3. Cardinality control

Không đưa raw user input, URL đầy đủ, request ID hoặc exception message biến thiên vào metric label. Chuẩn hóa operation name, route template và error type thành tập giá trị có giới hạn.

### 17.4. Log level

Debug/trace log có thể hữu ích trong điều tra nhưng không nên luôn bật ở mọi instance nếu volume quá lớn. Có thể dùng dynamic log level với quyền kiểm soát, thời hạn và audit.

### 17.5. Redaction và data minimization

Context có thể chứa email, account ID, IP, tenant hoặc dữ liệu nhạy cảm. Chỉ thu thập field cần thiết, mask/hash theo policy và giới hạn retention/access.

### 17.6. Sampling không được phá audit

Telemetry sampling có thể bỏ bớt trace, nhưng business/security audit bắt buộc theo policy không được tự động sample theo cùng quy tắc. Cần phân biệt telemetry tối ưu chi phí với audit record có yêu cầu lưu giữ.

## 18. Quan sát context theo process và runtime health

### 18.1. Process-level signals

Ở cấp process, nên quan sát:

- Uptime và restart count.
- CPU time và utilization.
- RSS/working set và native/managed memory nếu có.
- Thread count và runnable/blocked state.
- Open file descriptor/handle.
- Runtime version và application version.
- GC/JIT/runtime pause nếu runtime có.
- Exit code và termination reason.

### 18.2. Thread-level signals

Thread diagnostics có thể gồm:

- Thread count theo role.
- CPU time theo thread nếu OS hỗ trợ.
- Stack dump.
- Blocked/waiting duration.
- Lock contention.
- Thread creation failure.

Không nên thu stack dump liên tục ở production nếu overhead hoặc dữ liệu trong stack có thể nhạy cảm.

### 18.3. Task-level signals

Task metrics:

- Active/runnable/waiting task count.
- Queue wait time.
- Execution duration.
- Retry/attempt count.
- Cancellation count.
- Task failure type.
- Parent task hoặc originating request.

Task count cao có thể do queue backlog, task leak hoặc concurrency policy không phù hợp.

### 18.4. Request-level signals

Request telemetry:

- Request rate.
- Latency distribution.
- Error rate.
- Timeout/cancel rate.
- Operation/route.
- Request size class.
- Trace/correlation ID trong log/trace.

Không đưa mỗi request thành một metric time series riêng.

### 18.5. Nối process health với request symptom

Nếu P99 tăng, cần kiểm tra cùng thời điểm:

- CPU throttling hoặc run queue.
- GC pause hoặc memory pressure.
- Thread pool saturation.
- Task queue depth.
- Connection pool wait.
- Downstream span duration.
- Process restart hoặc deployment event.

Context và telemetry theo nhiều scope giúp xác định symptom request có bắt nguồn từ process, scheduler hay dependency.

## 19. Ví dụ tổng hợp: một request đi qua API và background worker

Một client gửi yêu cầu tạo báo cáo. API xác thực caller, lưu job vào queue và trả về job ID. Worker nhận message, tải dữ liệu từ database, gọi service tạo file rồi lưu kết quả.

### 19.1. Ingress

Gateway hoặc API tạo request ID và trace context. Process identity, service version và request operation được gắn vào log. User identity chỉ được thêm sau khi authentication thành công.

### 19.2. Xử lý API

API tạo span cho validate request và enqueue job. Các task con có task ID hoặc span ID phù hợp. Khi publish message, producer truyền job ID, correlation ID và trace context theo schema.

### 19.3. Worker nhận job

Worker process có process instance ID riêng. Khi nhận message, nó tạo attempt ID và span mới; trace có thể liên kết với producer qua parent context hoặc span link theo semantics của queue.

### 19.4. Downstream calls

Worker tạo span cho database query và report service call. Mỗi log error có trace ID, span ID, job ID và attempt ID. Metric chỉ tổng hợp theo operation, outcome và service, không tạo label cho từng job ID.

### 19.5. Retry

Nếu report service timeout, worker ghi attempt failure và retry theo policy. Job ID/correlation giữ nguyên để liên kết các lần thử; mỗi attempt có span riêng và số lần thử rõ ràng.

### 19.6. Hoàn tất

Worker ghi job outcome, duration và result reference. API có thể được poll bằng job ID. Trace của request ban đầu và trace của job được liên kết, nhưng job có lifecycle độc lập với HTTP request.

~~~text
Client request
    |
    v
API process / Request R
    |
    +-- Trace A: receive + validate
    |
    +-- publish Job J + context
                |
                v
              Queue
                |
                v
Worker process / Attempt 1
    |
    +-- Trace B: process job (linked to Trace A)
    |       |
    |       +-- Span: database
    |       +-- Span: report service
    |
    +-- retry if policy allows
    |
    v
Job outcome + result reference
~~~

## 20. Các lỗi context và observability thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Dùng thread ID làm request ID | Không theo được request qua thread khác | Tạo request/correlation ID riêng |
| Dùng PID làm process instance duy nhất | Gộp nhầm process sau PID reuse | Kết hợp host, start time hoặc instance ID |
| Lưu request ID trong global mutable variable | Request đồng thời ghi đè context | Dùng task/thread scope phù hợp hoặc truyền tường minh |
| Thread-local không được clear | Context request cũ rò sang request mới | Scope cleanup trên mọi đường thoát |
| Giả định task luôn chạy cùng thread | Mất context khi scheduler chuyển thread | Dùng async/task context hoặc explicit propagation |
| Không truyền context qua queue | Worker log không nối được request nguồn | Gửi correlation/trace metadata trong message |
| Dùng request ID thay job ID | Không phân biệt nhiều job và nhiều attempt | Tách request, job và attempt identity |
| Dùng trace ID làm authorization | Lộ hoặc giả mạo ID có thể thành quyền | Authorization dựa trên identity được xác minh |
| Đưa trace ID vào metric label | Cardinality tăng không giới hạn | Để ID trong log/trace, metric dùng dimension ổn định |
| Baggage chứa secret | Credential lan qua nhiều service và backend | Chỉ truyền metadata tối thiểu, không truyền secret |
| Span request giữ mở qua job dài | Trace dài, khó diễn giải và tốn tài nguyên | Trace job riêng, link đến request nguồn |
| Clock timestamp được coi là thứ tự tuyệt đối | Timeline phân tán sai do clock skew | Dùng parent/link, sequence và monotonic duration |
| Log chỉ có message tự do | Khó truy vấn và correlation | Structured logging với schema nhất quán |
| Ghi cùng stack trace ở mọi tầng | Log volume lớn, đếm lỗi sai | Chọn boundary ghi lỗi đầy đủ |
| Sampling telemetry áp dụng cho audit | Mất record bắt buộc | Tách telemetry sampling khỏi audit policy |
| Context chứa quá nhiều dữ liệu | Tăng chi phí và rủi ro privacy | Data minimization và schema giới hạn |

## 21. Quy trình thiết kế context propagation

1. **Liệt kê scope.** Process, thread, task, request, trace, job và attempt.
2. **Định nghĩa identity.** Mỗi ID nhận diện điều gì, ai tạo và tồn tại bao lâu?
3. **Thiết kế schema.** Tên field, kiểu dữ liệu, optionality và version.
4. **Xác định boundary.** Thread, scheduler, queue, IPC, network và process.
5. **Chọn cơ chế propagation.** Explicit parameter, task-local, middleware hoặc message metadata.
6. **Xác định trust.** Field nào do platform cấp, caller gửi hoặc ứng dụng xác minh?
7. **Quản lý lifecycle.** Capture, restore, finish, clear và cleanup.
8. **Liên kết telemetry.** Log, metric, trace và runtime health dùng đúng scope.
9. **Giới hạn cardinality.** Không dùng ID duy nhất làm metric label.
10. **Bảo vệ privacy.** Không truyền secret hoặc dữ liệu nhạy cảm không cần thiết.
11. **Xử lý async/job.** Tách request, job, attempt và trace lifecycle.
12. **Kiểm thử lỗi.** Context thiếu, malformed, cancellation, retry, thread reuse và process restart.
13. **Quan sát overhead.** Đo chi phí log, span, propagation và sampling.

## 22. Checklist triển khai

- Mỗi process có service identity và process instance identity?
- PID được kết hợp host/container và process start time?
- Thread ID chỉ dùng cho diagnostics thread-level?
- Task có ID hoặc operation context ổn định?
- Request ID, job ID và attempt ID có semantics riêng?
- Trace ID/span ID được tạo và truyền theo chuẩn thống nhất?
- Context được truyền qua thread pool và async continuation?
- Worker thread được cleanup context trước khi tái sử dụng?
- Queue message có metadata correlation cần thiết?
- Context qua IPC/network được validate và giới hạn?
- Deadline/cancellation có được truyền theo contract?
- Trace context có bị nhầm với authentication/authorization?
- Metric labels có cardinality được kiểm soát?
- Log/trace có redaction và retention phù hợp?
- Background job có lifecycle và trace riêng?
- Timestamp/clock semantics được hiểu đúng?
- Có correlation giữa runtime, OS, application và deployment events?

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao thread ID không thể thay request ID?

**Trả lời:** Một thread pool thread có thể xử lý nhiều request theo thời gian, và một request có thể chuyển qua nhiều thread. Thread ID chỉ nhận diện luồng thực thi OS.

**Câu 2.** Task khác thread thế nào?

**Trả lời:** Task là đơn vị công việc logic do runtime/scheduler quản lý; nó có thể tạm dừng và tiếp tục trên thread khác.

**Câu 3.** Process ID có thể gây nhầm lẫn gì?

**Trả lời:** PID có thể được tái sử dụng sau khi process kết thúc, nên cần kết hợp host identity và process start time hoặc instance ID.

**Câu 4.** Request ID và trace ID có bắt buộc giống nhau không?

**Trả lời:** Không. Request ID nhận diện request theo contract ứng dụng; trace ID nhận diện trace gồm các span. Chúng có thể được liên kết.

**Câu 5.** Structured logging giúp gì cho context?

**Trả lời:** Nó lưu context thành field có tên và kiểu rõ, giúp truy vấn và nối sự kiện đáng tin cậy hơn.

**Câu 6.** Vì sao không dùng trace ID làm metric label?

**Trả lời:** Mỗi trace ID thường là duy nhất, tạo cardinality rất cao và làm tăng chi phí lưu trữ/xử lý time series.

**Câu 7.** Thread-local có rủi ro gì trong thread pool?

**Trả lời:** Nếu không clear, context của request trước có thể rò sang request tiếp theo được xử lý bởi cùng worker.

**Câu 8.** Vì sao async task cần task-local hoặc explicit context?

**Trả lời:** Task có thể chuyển thread khi await/resume, nên thread-local đơn thuần không bảo đảm context đi theo logical task.

**Câu 9.** Khi một request tạo background job, có nên giữ nguyên span request mở đến khi job kết thúc không?

**Trả lời:** Thường không. Job có lifecycle riêng; nên tạo trace/span cho job và liên kết với request nguồn bằng context hoặc span link.

**Câu 10.** Trace context có thể dùng để cấp quyền không?

**Trả lời:** Không. Trace context chỉ hỗ trợ correlation; authentication và authorization phải dựa trên identity và policy được xác minh.

**Câu 11.** Vì sao cần validate context từ network hoặc queue?

**Trả lời:** Context có thể thiếu, malformed, quá lớn hoặc do caller không tin cậy tạo; cần giới hạn và không xem field chưa xác minh là sự thật.

**Câu 12.** Wall clock và monotonic clock dùng khác nhau thế nào?

**Trả lời:** Wall clock dùng timestamp lịch; monotonic clock phù hợp đo elapsed duration vì không bị điều chỉnh lùi/tiến như thời gian lịch.

**Câu 13.** Sampling trace có thể thay sampling audit không?

**Trả lời:** Không. Telemetry có thể sample để giảm chi phí; audit record bắt buộc phải tuân theo policy lưu giữ riêng.

**Câu 14.** Những thông tin nào cần liên kết khi điều tra P99 tăng?

**Trả lời:** Request trace/span, process identity, CPU/memory/GC, thread/task queue, connection pool, downstream latency và deployment events tại cùng thời điểm.

## 24. Tóm lược tư duy

Process, thread, task và request là các phạm vi thực thi khác nhau. Process nhận diện instance chương trình; thread nhận diện luồng thực thi OS; task nhận diện công việc logic do runtime/scheduler quản lý; request nhận diện yêu cầu từ caller. Trace và span mô tả đường đi của operation qua các thành phần. Các ID này cần có semantics riêng và không thể thay thế lẫn nhau.

Context phải theo đúng execution flow. Thread-local có thể phù hợp với xử lý đồng bộ nhưng không đủ cho task chuyển thread; async/task-local hoặc explicit propagation phù hợp hơn tùy runtime. Khi qua queue, IPC hoặc network, context cần được serialize, validate và giới hạn. Background job nên có identity và lifecycle riêng, được liên kết với request nguồn thay vì giữ request context vô thời hạn.

Structured logs và traces có thể dùng ID chi tiết để correlation; metrics nên dùng dimension có cardinality giới hạn. Context không phải identity bảo mật, trace không phải authorization, và correlation ID không phải credential. Hãy quản lý lifecycle, cleanup, clock semantics, privacy và sampling để telemetry vừa hữu ích vừa có chi phí kiểm soát được. Đây là nền tảng để gắn ngữ cảnh quan sát với tiến trình, luồng, tác vụ và yêu cầu trong runtime của chương trình và phần mềm nói chung.
