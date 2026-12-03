# Dữ liệu ngữ cảnh, nguyên nhân gốc và chuỗi lỗi

Một thông báo như “không thể tải dữ liệu” cho biết điều người dùng nhìn thấy, nhưng chưa giải thích vì sao thao tác thất bại. Nguyên nhân có thể nằm ở DNS, kết nối mạng, xác thực, dịch vụ phụ thuộc, dữ liệu đầu vào hoặc một lỗi trong runtime. Khi lỗi đi qua nhiều lớp, mỗi lớp có thể bổ sung thông tin, chuyển đổi loại lỗi hoặc tạo một lỗi mới. Nếu ngữ cảnh ban đầu bị mất, người vận hành chỉ còn một thông báo chung và khó lần theo nơi sự cố thực sự bắt đầu.

Bài thuộc chương **Lỗi và phục hồi** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ lập trình. Bài tập trung vào cách lưu giữ và truyền ngữ cảnh lỗi qua các tầng chương trình, phân biệt triệu chứng với nguyên nhân gốc, biểu diễn quan hệ nguyên nhân, và kết hợp log, trace cùng metadata để truy nguyên một lỗi từ điểm người dùng quan sát về nguồn phát sinh.

Sau bài học, bạn có thể:

- Phân biệt lỗi quan sát được, triệu chứng, nguyên nhân trực tiếp, yếu tố góp phần và nguyên nhân gốc.
- Xác định loại ngữ cảnh cần giữ khi một thao tác thất bại.
- Phân biệt call stack, exception chain, causal chain và distributed trace.
- Bọc hoặc chuyển đổi lỗi mà vẫn giữ nguyên nguyên nhân và thông tin chẩn đoán.
- Truyền correlation ID, trace/span context và operation metadata qua ranh giới bất đồng bộ.
- Thiết kế log có cấu trúc, error code và error boundary.
- Tổng hợp nhiều lỗi mà không làm mất lỗi gốc hoặc lỗi thứ cấp.
- Bảo vệ dữ liệu nhạy cảm trong thông tin lỗi.
- Dùng chuỗi bằng chứng để tìm nguyên nhân gốc và chọn hành động phục hồi.

## 1. Vì sao một thông báo lỗi thường chưa đủ?

Một lỗi thường được quan sát ở một lớp khác với lớp phát sinh nó. Ví dụ:

- Người dùng thấy yêu cầu tải báo cáo thất bại.
- API trả về trạng thái không thành công.
- Runtime ghi nhận một thao tác gọi dịch vụ đã timeout.
- HTTP client báo không kết nối được tới host.
- Resolver không phân giải được tên dịch vụ.
- Cấu hình DNS của môi trường triển khai trỏ sai địa chỉ.

Thông báo ở tầng API là triệu chứng gần người dùng. Nó hữu ích để mô tả kết quả, nhưng không đủ để xác định nơi cần sửa.

### 1.1. Bốn câu hỏi cần trả lời

Khi điều tra lỗi, hãy tách:

1. **Điều gì đã thất bại?** Operation, request, task hoặc tài nguyên nào không đạt kết quả mong muốn?
2. **Lỗi được phát hiện ở đâu?** Thành phần nào trực tiếp nhận hoặc ghi nhận lỗi đầu tiên mà chương trình quan sát được?
3. **Điều gì gây ra nó?** Điều kiện kỹ thuật hoặc nghiệp vụ nào dẫn tới thất bại?
4. **Vì sao điều kiện đó tồn tại?** Cấu hình, thiết kế, thay đổi, giới hạn tài nguyên hoặc quy trình nào là nguyên nhân gốc?

Không phải mọi sự cố đều có một nguyên nhân gốc đơn lẻ. Nhiều yếu tố có thể kết hợp; cần ghi nhận mức độ chắc chắn thay vì ép mọi sự cố thành một câu trả lời đơn giản.

### 1.2. Ngữ cảnh biến lỗi thành bằng chứng

Một thông báo “connection failed” có giá trị thấp nếu thiếu:

- Dịch vụ đích hoặc loại phụ thuộc.
- Operation đang thực hiện.
- Thời điểm và thời lượng.
- Timeout được cấu hình.
- Số lần thử và lần thử hiện tại.
- Môi trường, phiên bản và cấu hình liên quan.
- Trace/correlation ID để tìm các log khác.

Ngữ cảnh giúp nối một lỗi đơn lẻ với hành trình thực thi đã dẫn tới nó.

## 2. Phân biệt triệu chứng, lỗi trực tiếp và nguyên nhân gốc

Các khái niệm này mô tả những vị trí khác nhau trong quan hệ nhân quả.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Triệu chứng (symptom)** | Biểu hiện có thể quan sát được | Người dùng không tải được báo cáo |
| **Lỗi được phát hiện (observed error)** | Lỗi mà một thành phần trực tiếp nhận hoặc ghi nhận | API nhận timeout từ client gọi dịch vụ |
| **Nguyên nhân trực tiếp (proximate cause)** | Điều kiện gần nhất làm thao tác thất bại | Kết nối TCP không được thiết lập trong thời hạn |
| **Yếu tố góp phần (contributing factor)** | Điều kiện làm sự cố dễ xảy ra hoặc nghiêm trọng hơn | Retry đồng thời làm cạn connection pool |
| **Nguyên nhân gốc (root cause)** | Điều kiện nền tảng có thể được xử lý để ngăn sự cố tái diễn | Cấu hình service discovery sai sau một lần triển khai |

### 2.1. Root cause không nhất thiết là lỗi sâu nhất trong stack

Một stack trace có thể kết thúc ở hàm `read`, `connect` hoặc một driver. Đó là vị trí lỗi được phát hiện trong đường gọi, không nhất thiết là nguyên nhân gốc.

Ví dụ, `connect` thất bại có thể do:

- Hostname không hợp lệ.
- DNS trả địa chỉ cũ.
- Firewall chặn kết nối.
- Dịch vụ đích chưa khởi động.
- Hết ephemeral port hoặc tài nguyên mạng.
- Timeout quá ngắn so với tải hiện tại.

Stack trace cho biết đường gọi trong chương trình; nó không tự giải thích cấu hình mạng hoặc trạng thái dịch vụ bên ngoài.

### 2.2. Root cause có thể nằm ngoài process

Một lỗi runtime có thể bắt nguồn từ:

- Cấu hình môi trường.
- Hệ điều hành hoặc driver.
- Thiết bị hoặc filesystem.
- Dịch vụ mạng/cơ sở dữ liệu.
- Danh tính và quyền truy cập.
- Thay đổi dữ liệu hoặc schema.
- Hành vi của client hoặc hệ thống upstream.

Vì vậy, điều tra lỗi cần kết hợp bằng chứng từ các hệ thống liên quan, không chỉ đọc exception của process đang gặp sự cố.

## 3. Ngữ cảnh lỗi gồm những gì?

Ngữ cảnh lỗi là tập thông tin giúp hiểu một operation thất bại trong điều kiện nào. Không phải lỗi nào cũng cần tất cả trường; nên chọn thông tin có khả năng hỗ trợ chẩn đoán và phục hồi.

| Nhóm ngữ cảnh | Ví dụ trường thông tin | Câu hỏi được trả lời |
|---|---|---|
| **Operation** | operation name, component, resource type | Điều gì đang được thực hiện? |
| **Input/reference** | request ID, record key, file path đã chuẩn hóa | Đối tượng nào liên quan? |
| **Execution** | process, worker, task, thread, runtime version | Thực thi ở đâu? |
| **Environment** | host, region, container, deployment version | Trong môi trường nào? |
| **Time** | timestamp, duration, deadline, timeout | Xảy ra khi nào và kéo dài bao lâu? |
| **Dependency** | service name, endpoint class, dependency version | Phụ thuộc nào liên quan? |
| **Retry** | attempt, retry policy, backoff | Đây là lần thử thứ mấy? |
| **Causality** | correlation ID, trace ID, span ID, parent operation | Lỗi nối với hoạt động nào? |
| **Outcome** | error code, category, retryable, partial result | Kết quả và cách xử lý là gì? |

### 3.1. Giữ ngữ cảnh có ý nghĩa, không thu thập mọi thứ

Ghi toàn bộ request body, token, thông tin cá nhân hoặc buffer có thể gây rò rỉ dữ liệu, tăng chi phí và làm log khó sử dụng. Nên ghi:

- ID tham chiếu thay vì payload đầy đủ.
- Loại dữ liệu và kích thước thay vì nội dung nhạy cảm.
- Endpoint/service alias thay vì URL chứa credential.
- Trạng thái xác thực thay vì access token.
- Một số trường đã được cho phép rõ ràng theo chính sách dữ liệu.

### 3.2. Ngữ cảnh phải đúng với thời điểm lỗi

Nếu task được retry, chuyển worker hoặc chạy sau khi cấu hình thay đổi, cần biết lỗi xảy ra trong attempt nào và với phiên bản cấu hình nào. Không nên chỉ ghi trạng thái hiện tại nếu nó không phản ánh điều kiện tại thời điểm sự cố.

## 4. Error chain và causal chain

Một thao tác có thể đi qua nhiều lớp, mỗi lớp nhận lỗi từ lớp dưới rồi bổ sung ngữ cảnh hoặc chuyển đổi cách biểu diễn.

Ví dụ:

~~~text
Report API
  └─ LoadReport operation failed
       └─ DataRepository could not fetch record
            └─ HTTP client request failed
                 └─ Connection attempt timed out
                      └─ Network path unavailable
~~~

Chuỗi trên là **error chain** theo góc nhìn phần mềm: lỗi được truyền qua các lớp. **Causal chain** mô tả quan hệ nhân quả rộng hơn, có thể bao gồm cấu hình, tải, thay đổi triển khai hoặc trạng thái hệ thống ngoài stack.

### 4.1. Không phải mọi lớp đều tạo ra một lỗi mới

Một lớp có thể:

- Truyền nguyên lỗi lên.
- Bọc lỗi bằng một loại lỗi giàu ngữ cảnh hơn.
- Chuyển lỗi cấp thấp thành mã lỗi nghiệp vụ.
- Tổng hợp nhiều lỗi.
- Ghi log rồi tiếp tục với fallback.
- Che lỗi bằng một kết quả mặc định.

Mỗi lựa chọn có tác động tới khả năng truy nguyên. Nếu chuyển đổi lỗi, nên giữ quan hệ với lỗi trước đó.

### 4.2. Lỗi cấp cao nên bổ sung ngữ cảnh

Ví dụ, lỗi cấp thấp nói “connection refused”. Repository có thể bổ sung tên dependency và operation; service có thể bổ sung report ID; API boundary có thể bổ sung request ID và phân loại lỗi cho client.

Lớp trên nên thêm thông tin mà chỉ nó biết, không cần lặp lại toàn bộ stack hoặc tạo nhiều log giống nhau.

## 5. Call stack, exception chain và distributed trace

Ba cấu trúc này trả lời ba câu hỏi khác nhau.

| Cấu trúc | Mô tả | Giúp trả lời |
|---|---|---|
| **Call stack** | Các frame gọi hàm tại một thời điểm | Mã nào đã dẫn tới điểm này? |
| **Exception/cause chain** | Quan hệ giữa lỗi hiện tại và lỗi gây ra nó | Lớp nào bọc/chuyển lỗi từ lớp nào? |
| **Distributed trace** | Các span liên kết hoạt động qua process/service | Request đã đi qua hệ thống nào và chờ ở đâu? |

### 5.1. Call stack

Call stack thường cho biết chuỗi lời gọi trong một thread/task tại thời điểm lỗi được ghi nhận. Nó có thể bị cắt cụt, tối ưu hóa hoặc thiếu frame ở ranh giới native/async. Một callback chạy sau khi continuation được khôi phục có thể không còn call stack giống đường gọi ban đầu.

### 5.2. Exception chain

Exception chain lưu lỗi hiện tại cùng nguyên nhân trước đó, thường thông qua trường `cause`, `inner exception` hoặc trường tương tự. Nó giúp giữ lỗi gốc khi tầng trên tạo thông báo phù hợp hơn với abstraction của mình.

### 5.3. Distributed trace

Trace theo dõi một operation xuyên nhiều thành phần. Mỗi span có thể ghi thời gian bắt đầu/kết thúc, service, operation, parent relationship và status. Trace giúp thấy request đã mất thời gian ở DNS, kết nối, database hay queue.

Trace không thay thế error chain: một span có thể thất bại mà không có exception được truyền qua process khác; một exception chain có thể tồn tại hoàn toàn trong một process mà không cần distributed trace.

## 6. Bọc lỗi và giữ nguyên nguyên nhân

Khi một lớp chuyển lỗi cấp thấp thành lỗi có ý nghĩa ở tầng của nó, nên **wrap** lỗi và lưu nguyên nhân trước đó.

Mã giả:

~~~text
function load_report(report_id):
    try:
        return repository.fetch(report_id)
    catch error:
        raise ReportLoadError(
            report_id = report_id,
            cause = error
        )
~~~

Lỗi mới cung cấp ngữ cảnh `report_id` và operation; trường `cause` giữ lỗi từ repository.

### 6.1. Khi nào nên wrap?

Nên wrap khi lớp hiện tại có thể bổ sung thông tin hữu ích hoặc chuyển lỗi sang abstraction phù hợp. Ví dụ:

- Lỗi driver thành lỗi lưu trữ.
- Lỗi HTTP client thành lỗi dependency.
- Lỗi repository thành lỗi nghiệp vụ.
- Lỗi thao tác thành lỗi request ở API boundary.

### 6.2. Khi nào nên truyền nguyên lỗi?

Nếu lớp hiện tại không thêm được thông tin hoặc không có lý do đổi abstraction, truyền nguyên lỗi có thể tốt hơn. Wrap mọi lỗi ở mọi hàm tạo ra chuỗi dài, lặp thông báo và làm nhiễu log.

### 6.3. Không được làm mất cause

Một lỗi cấp cao chỉ giữ message mới mà bỏ nguyên lỗi sẽ làm mất:

- Error code cấp thấp.
- Stack trace ban đầu.
- Thông tin protocol/driver.
- Loại lỗi để quyết định retry.
- Ngữ cảnh nơi lỗi được phát hiện.

Nếu nền tảng không hỗ trợ cause chain, có thể lưu một cấu trúc lỗi lồng nhau hoặc trường tham chiếu tương đương.

### 6.4. Không thay stack trace bằng stack của nơi wrap

Stack trace của nơi tạo lỗi wrapper có giá trị, nhưng cần giữ stack/cause ban đầu. Nếu chỉ ghi stack mới, người điều tra có thể thấy nơi lỗi được chuyển đổi mà không thấy điểm phát sinh.

## 7. Error taxonomy và error code

Một hệ thống nên phân loại lỗi theo ý nghĩa và cách xử lý, thay vì chỉ dựa vào message.

Ví dụ nhóm lỗi:

- **Validation/input:** dữ liệu đầu vào không hợp lệ.
- **Not found:** tài nguyên không tồn tại hoặc không nhìn thấy theo quyền hiện tại.
- **Permission/authentication:** danh tính hoặc quyền không đáp ứng.
- **Conflict/state:** trạng thái hiện tại không cho phép thao tác.
- **Transient dependency:** lỗi phụ thuộc có thể tạm thời.
- **Timeout:** không hoàn thành trong thời hạn.
- **Resource exhaustion:** hết bộ nhớ, handle, connection hoặc quota.
- **Internal defect:** vi phạm invariant hoặc lỗi không dự kiến trong chương trình.
- **Cancelled:** operation kết thúc do yêu cầu hủy.

### 7.1. Error code ổn định hơn message

Message phục vụ người đọc và có thể thay đổi theo phiên bản/ngôn ngữ. Error code hoặc category có thể dùng cho:

- Quyết định retry.
- Ánh xạ HTTP/API response.
- Dashboard và alert.
- Phân tích xu hướng.
- Tự động phân luồng tới nhóm phụ trách.

Không nên buộc logic điều khiển vào việc so sánh chuỗi message.

### 7.2. Giữ mã lỗi của tầng gốc

Khi wrap lỗi, có thể giữ cả:

- Error category ở tầng hiện tại.
- Error code ở tầng nguồn.
- Cause chain.
- Retryability theo operation hiện tại.

Một lỗi cấp thấp có thể retry được nhưng operation cấp cao không an toàn để retry vì đã tạo side effect. Retryability phải xét cả ngữ cảnh nghiệp vụ, không chỉ error code.

## 8. Truyền ngữ cảnh qua ranh giới bất đồng bộ

Khi công việc chuyển từ thread này sang worker khác, hoặc được tiếp tục sau một I/O completion, thread-local state có thể không còn đúng. Nếu trace ID, tenant, deadline hoặc identity chỉ được lưu trong thread-local, ngữ cảnh có thể bị mất.

### 8.1. Context propagation

Runtime hoặc ứng dụng có thể truyền một context gắn với task:

- Correlation ID hoặc trace context.
- Deadline/cancellation context.
- Tenant/request identity đã được xác thực.
- Locale hoặc cấu hình xử lý phù hợp.
- Metadata cần thiết để log và chẩn đoán.

Context nên được truyền tường minh hoặc qua cơ chế context-local có semantics rõ, thay vì giả định task luôn chạy trên cùng OS thread.

### 8.2. Ví dụ luồng bất đồng bộ

~~~mermaid
flowchart TD
    A["Nhận request"] --> B["Tạo trace/request context"]
    B --> C["Task A"]
    B --> D["Task B"]
    C --> E["Submit I/O"]
    D --> F["Worker pool"]
    E --> G["Completion callback"]
    F --> H["Task tiếp tục"]
    G --> I["Ghi log/trace với context"]
    H --> I
~~~

Mọi nhánh cần giữ cùng trace/correlation context hoặc tạo child span đúng quan hệ. Nếu mỗi worker tự tạo ID mới không liên kết, việc truy vấn toàn bộ request sẽ khó.

### 8.3. Context không phải nơi chứa mọi dữ liệu

Không nên nhét toàn bộ request object, payload lớn hoặc credential vào context. Context nên gọn, có vòng đời rõ và chỉ chứa metadata cần truyền. Dữ liệu nghiệp vụ nên được truyền qua tham số hoặc message có schema.

## 9. Correlation ID, trace ID và span ID

Các ID này thường bị dùng thay thế nhau, nhưng có vai trò khác nhau.

| ID | Phạm vi | Mục đích |
|---|---|---|
| **Request ID** | Một request/API operation | Tra cứu log và phản hồi của một request |
| **Correlation ID** | Một luồng công việc liên quan | Liên kết log/event giữa nhiều thành phần |
| **Trace ID** | Một distributed trace | Liên kết các span thuộc cùng trace |
| **Span ID** | Một operation con trong trace | Nhận diện một đoạn xử lý cụ thể |
| **Operation/Job ID** | Một công việc nền hoặc tác vụ nghiệp vụ | Theo dõi công việc qua nhiều lần chạy |

Một request có thể có request ID và trace ID riêng; một trace có thể chứa nhiều span. Một job nền có thể tồn tại lâu hơn request đã tạo nó và cần job ID riêng cùng liên kết tới trace khởi tạo.

### 9.1. Không dùng ID thay cho thông tin nhân quả

ID giúp tìm các bản ghi liên quan nhưng không tự mô tả quan hệ nguyên nhân. Trace parent-child, event causation ID hoặc metadata tương đương mới giúp thể hiện operation nào đã tạo operation nào.

### 9.2. Tạo ID tại ranh giới phù hợp

Khi nhận request mới không có context tin cậy, hệ thống có thể tạo ID mới. Khi nhận context từ một thành phần đã được tin cậy, cần xác thực/kiểm tra định dạng và áp dụng chính sách để tránh client tự ý giả mạo ID hoặc gây nhiễu tracing.

## 10. Structured logging cho lỗi

Log có cấu trúc lưu thông tin thành các trường riêng thay vì chỉ nối thành một câu văn. Điều này giúp lọc theo error code, service, operation, trace ID hoặc phiên bản triển khai.

Ví dụ dạng JSON khái niệm:

~~~json
{
  "timestamp": "2026-12-03T10:15:30Z",
  "level": "ERROR",
  "service": "report-api",
  "operation": "load_report",
  "error_code": "DEPENDENCY_TIMEOUT",
  "dependency": "report-store",
  "attempt": 2,
  "duration_ms": 3000,
  "request_id": "req-example",
  "trace_id": "trace-example",
  "cause_type": "ConnectionTimeout"
}
~~~

Các giá trị trên chỉ minh họa schema, không phải dữ liệu thật.

### 10.1. Trường nên có

- Timestamp với múi giờ hoặc chuẩn thời gian thống nhất.
- Severity/level.
- Service/component và version.
- Operation và resource category.
- Error code/category.
- Request/trace/correlation ID.
- Attempt, timeout và duration nếu có.
- Cause type và stack reference.
- Environment/host/region khi cần.

### 10.2. Message và fields có vai trò khác nhau

Message có thể mô tả ngắn gọn cho người đọc. Fields cung cấp dữ liệu máy có thể lọc và tổng hợp. Tránh đưa mọi metadata vào một chuỗi message khó truy vấn.

### 10.3. Tránh log trùng ở mọi tầng

Nếu mỗi lớp đều log cùng một exception rồi ném tiếp, một lỗi đơn lẻ có thể tạo hàng chục bản ghi giống nhau. Thường nên:

- Bổ sung context ở các lớp khi wrap.
- Log đầy đủ tại error boundary chịu trách nhiệm xử lý cuối.
- Ghi log ở tầng thấp khi có hành động độc lập cần quan sát.
- Dùng trace/span event để ghi nhận các bước trung gian.

Quy tắc cụ thể phụ thuộc kiến trúc; mục tiêu là giữ đủ bằng chứng mà không tạo nhiễu.

## 11. Trace và causal graph trong hệ thống nhiều dịch vụ

Trong một request phân tán, các thành phần có thể gọi nhau tuần tự hoặc song song. Distributed trace giúp biểu diễn các operation dưới dạng span có quan hệ cha-con hoặc liên kết.

~~~mermaid
flowchart TD
    A["API request / root span"] --> B["Authentication span"]
    A --> C["Report service span"]
    C --> D["Database query span"]
    C --> E["Storage read span"]
    D --> F["Database error"]
    E --> G["Storage success"]
    F --> H["Report operation fails"]
    G --> H
    H --> I["API response error"]
~~~

Sơ đồ thể hiện một ví dụ có hai nhánh song song. Lỗi database là một nguyên nhân gần; storage thành công không loại bỏ lỗi ở nhánh kia.

### 11.1. Trace giúp định vị, không tự chứng minh root cause

Trace có thể cho thấy database span timeout và chiếm phần lớn latency. Nhưng nguyên nhân sâu hơn có thể là:

- Query plan thay đổi.
- Connection pool cạn.
- Lock contention ở database.
- Network congestion.
- Một đợt triển khai làm tăng số query.

Trace thu hẹp phạm vi điều tra; cần đối chiếu metrics, logs, database diagnostics và thay đổi hệ thống.

### 11.2. Parent-child và causal links

Không phải mọi công việc liên quan đều là child đồng bộ của request hiện tại. Job nền được enqueue rồi chạy sau có thể cần một causal link tới request tạo nó thay vì giữ span cha mở trong thời gian dài.

Khi một message được tiêu thụ lại hoặc xử lý nhiều lần, mỗi lần có thể có span riêng nhưng cùng message/job ID và liên kết tới nguồn phát.

### 11.3. Sampling có thể làm thiếu trace

Hệ thống tracing có thể chỉ lưu một phần trace theo sampling policy. Không tìm thấy trace không chứng minh operation không xảy ra. Cần dùng log/metrics và kiểm tra sampling, propagation hoặc exporter khi điều tra.

## 12. Ngữ cảnh trong retry và nhiều lần thất bại

Retry tạo ra nhiều attempt cho cùng một operation logic. Cần giữ liên hệ giữa các attempt nhưng phân biệt lỗi từng lần.

### 12.1. Một operation, nhiều attempt

~~~text
Operation: fetch_customer
  Attempt 1: connection timeout
  Attempt 2: server busy
  Attempt 3: success
~~~

Nếu chỉ log lỗi cuối cùng, có thể bỏ qua dấu hiệu dịch vụ đang suy giảm. Nếu log mọi attempt mà không có operation ID, khó biết chúng thuộc cùng một request.

### 12.2. Giữ cả lỗi đầu tiên và lỗi cuối

Thông tin hữu ích có thể gồm:

- Operation ID.
- Attempt number.
- Error category từng attempt.
- Backoff duration.
- Tổng thời gian.
- Kết quả cuối.
- Deadline còn lại.

Lỗi cuối không nhất thiết là nguyên nhân đầu tiên. Ví dụ, attempt đầu thất bại do DNS, các attempt sau timeout do endpoint không đúng.

### 12.3. Retry thành công không xóa dấu vết lỗi

Nếu request cuối cùng thành công sau retry, hệ thống vẫn có thể cần ghi nhận retry count hoặc metric để phát hiện dependency đang bất ổn. Không nhất thiết phải log mỗi lần retry ở mức ERROR; có thể dùng event/metric phù hợp để tránh alert noise.

## 13. Nhiều lỗi đồng thời và lỗi tổng hợp

Một operation có thể chạy nhiều task song song. Khi nhiều task thất bại, runtime hoặc ứng dụng có thể chỉ trả lỗi đầu tiên, hoặc gom nhiều lỗi vào một cấu trúc tổng hợp.

### 13.1. Không làm mất lỗi thứ cấp

Ví dụ, một báo cáo cần đọc ba nguồn. Nguồn A timeout, nguồn B trả permission denied, nguồn C thành công. Nếu chỉ giữ lỗi A, nhóm vận hành có thể không phát hiện cấu hình quyền ở B cũng đang sai.

Một error aggregate có thể chứa:

- Operation/group ID.
- Danh sách child operation.
- Outcome của từng child.
- Lỗi gốc và cause chain của từng lỗi.
- Lỗi nào kích hoạt fail-fast/cancellation.
- Task nào bị hủy do lỗi khác.

### 13.2. Lỗi gốc và lỗi phát sinh do hủy

Khi task A thất bại và scope hủy B/C, trạng thái cancelled của B/C là hậu quả của lỗi A, không nhất thiết là lỗi độc lập. Cần phân biệt:

- Primary failure.
- Secondary failure xảy ra độc lập.
- Cancellation induced by sibling failure.
- Cleanup failure trong quá trình dừng.

### 13.3. Cleanup cũng có thể thất bại

Nếu thao tác chính thất bại rồi cleanup cũng lỗi, không nên âm thầm ghi đè lỗi chính bằng lỗi cleanup. Có thể giữ lỗi chính làm primary cause và đính kèm cleanup error như suppressed/secondary error.

## 14. Error boundary và chuyển đổi lỗi theo tầng

**Error boundary** là nơi một thành phần nhận lỗi và quyết định cách xử lý, chuyển đổi hoặc công bố nó ra bên ngoài.

Các boundary thường gặp:

- Driver/runtime boundary: chuyển mã lỗi OS/driver thành lỗi runtime.
- I/O adapter: chuyển lỗi protocol thành lỗi của adapter.
- Repository/service boundary: bổ sung resource và operation context.
- API boundary: ánh xạ sang response phù hợp với client.
- Process boundary: ghi nhận lỗi không xử lý được và quyết định shutdown/restart.

### 14.1. Mỗi boundary cần có hợp đồng

Hợp đồng nên nói rõ:

- Lỗi nào được truyền nguyên.
- Lỗi nào được wrap hoặc ánh xạ.
- Cause/stack nào được giữ.
- Trường nào được log.
- Lỗi nào có thể retry.
- Lỗi nào được trả ra client và mức chi tiết được phép.
- Ai chịu trách nhiệm cleanup hoặc rollback.

### 14.2. Không để abstraction che mất bản chất

Một repository có thể trả **StorageUnavailable** thay vì để tầng trên phụ thuộc trực tiếp vào mã lỗi filesystem. Nhưng lỗi mới vẫn cần giữ cause như network timeout, permission denied hoặc stale handle để đội vận hành biết hướng điều tra.

### 14.3. Không trả chi tiết nội bộ cho client không tin cậy

Client thường chỉ cần mã lỗi ổn định, thông điệp an toàn và request ID. Stack trace, đường dẫn nội bộ, hostname, query, token hoặc dữ liệu nhạy cảm nên ở kênh quan sát nội bộ có kiểm soát.

## 15. Bảo mật và quyền riêng tư trong ngữ cảnh lỗi

Ngữ cảnh phong phú giúp điều tra nhưng cũng có thể chứa bí mật.

Không nên ghi trực tiếp:

- Password, access token, API key hoặc cookie.
- Private key hoặc credential trong URL.
- Dữ liệu cá nhân không cần thiết.
- Nội dung tệp hoặc payload nhạy cảm.
- Query chứa giá trị bí mật.
- Header xác thực hoặc thông tin phiên.

### 15.1. Redaction và allowlist

Nên ưu tiên allowlist trường được phép ghi. Nếu cần ghi payload để chẩn đoán, hãy che hoặc loại bỏ trường nhạy cảm theo schema, giới hạn kích thước và quyền truy cập.

### 15.2. Correlation ID không phải bí mật xác thực

ID dùng để liên kết log không nên được dùng như bearer token hoặc bằng chứng quyền truy cập. Biết request ID không được phép giúp người dùng đọc log hoặc truy cập tài nguyên.

### 15.3. Log cũng là dữ liệu cần bảo vệ

Log cần chính sách:

- Quyền truy cập theo vai trò.
- Thời hạn lưu giữ.
- Mã hóa khi truyền/lưu nếu phù hợp.
- Audit truy cập.
- Xóa hoặc ẩn dữ liệu theo yêu cầu pháp lý/chính sách.

## 16. Quy trình truy nguyên nguyên nhân gốc

Một quy trình điều tra có thể thực hiện theo các bước:

1. **Xác định phạm vi:** người dùng, request, operation, thời điểm, môi trường và phiên bản.
2. **Tìm bằng chứng ban đầu:** error code, message, request ID, trace ID và timestamp.
3. **Lập chuỗi lỗi:** lần theo cause chain, call stack và trace qua các boundary.
4. **Xác định điểm phát sinh đầu tiên:** phân biệt lỗi gốc với lỗi do wrap, retry hoặc cancellation.
5. **Đối chiếu điều kiện hệ thống:** metrics, cấu hình, dependency health, resource limits và deployment changes.
6. **Đưa ra giả thuyết:** mô tả quan hệ nhân quả và bằng chứng ủng hộ/phản bác.
7. **Kiểm chứng:** tái hiện an toàn, so sánh trước/sau hoặc thử thay đổi có kiểm soát.
8. **Xác định hành động:** sửa nguyên nhân, giảm khả năng tái diễn và cải thiện khả năng phát hiện.

### 16.1. Không kết luận chỉ từ một log

Một log “database timeout” chỉ chứng minh caller đã timeout khi chờ database. Nó chưa chứng minh database là nguyên nhân gốc. Cần kiểm tra pool wait, DNS, network, server queue, query execution và deadline.

### 16.2. Phân biệt bằng chứng và giả thuyết

Trong incident report, nên ghi:

- **Observed:** điều đã được đo hoặc ghi nhận.
- **Hypothesis:** giải thích đang được kiểm tra.
- **Confirmed cause:** nguyên nhân có bằng chứng đủ mạnh.
- **Contributing factors:** yếu tố làm tăng xác suất hoặc mức độ tác động.
- **Unknowns:** điều chưa thể xác định.

Điều này tránh biến phỏng đoán ban đầu thành kết luận chính thức.

## 17. Ví dụ tổng hợp: request báo cáo thất bại

Một request tạo báo cáo cần đọc dữ liệu từ database và object storage. API trả lỗi sau 5 giây.

### 17.1. Chỉ có thông báo bề mặt

~~~text
500 Internal Error
Could not generate report
~~~

Thông báo này không cho biết nguồn lỗi, operation nào timeout hay đã có side effect nào xảy ra.

### 17.2. Ngữ cảnh tốt hơn

~~~text
request_id: req-7f...
trace_id: trace-2a...
operation: generate_report
report_id: rpt-42
deadline_ms: 5000
attempt: 1
database_span: 4800 ms, timeout
storage_span: 120 ms, success
result: failed
~~~

Trace cho thấy database span gần chạm deadline, còn storage hoàn tất bình thường.

### 17.3. Lần theo cause chain

~~~text
ReportGenerationError
  cause: RepositoryQueryError
    cause: DatabaseOperationTimeout
      context: connection pool wait exceeded 4.5 s
~~~

Điều tra thêm cho thấy connection pool có 40 connection, tất cả đang bị giữ bởi transaction dài. Query của báo cáo chỉ là nơi biểu hiện sự cố; yếu tố trực tiếp là pool không còn connection sẵn sàng.

### 17.4. Tìm nguyên nhân gốc và yếu tố góp phần

Giả thuyết có thể là một thay đổi gần đây khiến transaction giữ connection trong lúc gọi dịch vụ bên ngoài. Bằng chứng cần kiểm tra:

- Thời gian giữ connection trước/sau triển khai.
- Số connection active/idle và pool wait.
- Trace của các transaction dài.
- Thay đổi code hoặc cấu hình.

Nếu xác nhận, nguyên nhân gốc có thể là ranh giới transaction không phù hợp; yếu tố góp phần là pool size và deadline không phản ánh thời gian chờ thực tế. Chỉ tăng pool size có thể giảm triệu chứng tạm thời nhưng không xử lý việc giữ connection quá lâu.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Message lỗi cho biết nguyên nhân gốc.” | Message thường mô tả điều được phát hiện; cần ngữ cảnh và bằng chứng nhân quả. |
| “Frame cuối stack trace luôn là root cause.” | Stack trace cho biết đường gọi, không mô tả toàn bộ trạng thái hệ thống. |
| “Wrap lỗi là đủ, không cần giữ lỗi cũ.” | Wrapper phải giữ cause/stack hoặc cấu trúc tương đương. |
| “Mọi tầng đều nên log exception.” | Log lặp gây nhiễu; nên chọn error boundary và dùng trace/span cho các bước trung gian. |
| “Correlation ID và trace ID giống nhau.” | Chúng có thể liên kết nhưng có phạm vi và mục đích khác nhau. |
| “Thread-local context tự đi theo task.” | Task có thể chuyển worker; cần context propagation rõ ràng. |
| “Retry thành công nghĩa không cần ghi nhận lỗi trước.” | Retry count và lỗi tạm thời có thể là tín hiệu dependency suy giảm. |
| “Lỗi đầu tiên là lỗi duy nhất.” | Các task song song có thể phát sinh nhiều lỗi độc lập hoặc lỗi cleanup. |
| “Cancellation của task khác là root cause.” | Nó có thể chỉ là hậu quả của lỗi gốc ở một sibling. |
| “Timeout chứng minh server chưa thực hiện thao tác.” | Response có thể mất sau khi side effect đã xảy ra. |
| “Log càng nhiều dữ liệu càng dễ debug.” | Payload/credential làm tăng rủi ro bảo mật và nhiễu; cần chọn lọc/redact. |
| “Root cause luôn là một dòng code.” | Có thể là cấu hình, giới hạn tài nguyên, thiết kế, quy trình hoặc tương tác nhiều yếu tố. |

## 19. Ghi nhớ và áp dụng

Khi một operation thất bại, hãy kiểm tra:

1. **Triệu chứng là gì?** Người dùng hoặc hệ thống quan sát được điều gì?
2. **Lỗi đầu tiên được phát hiện ở đâu?** Runtime, driver, thư viện, service hay dependency?
3. **Ngữ cảnh có đủ không?** Operation, resource, timestamp, duration, version, attempt và environment đã được ghi nhận chưa?
4. **Chuỗi lỗi được giữ không?** Cause, error code và stack gốc có còn sau khi wrap/translate không?
5. **Có liên kết qua các thành phần không?** Request/correlation ID, trace ID, span và causal relationship có được truyền đúng không?
6. **Có nhiều lỗi hoặc retry không?** Primary failure, secondary failure, cancellation và cleanup error có được phân biệt không?
7. **Bằng chứng nào xác nhận root cause?** Log, trace, metric, cấu hình, thay đổi triển khai và trạng thái dependency có nhất quán không?
8. **Ngữ cảnh có an toàn không?** Credential, payload và dữ liệu cá nhân đã được loại bỏ hoặc che chưa?

**Ngữ cảnh lỗi** cho biết thao tác thất bại trong điều kiện nào. **Error chain** giữ quan hệ giữa các lỗi qua từng lớp. **Causal chain** mở rộng sang các điều kiện hệ thống dẫn tới sự cố. Call stack, exception cause và distributed trace bổ sung các góc nhìn khác nhau; không cấu trúc nào một mình luôn đủ để chứng minh nguyên nhân gốc.

Trong **RUNTIME_FUNDAMENTALS**, khả năng truy nguyên lỗi phụ thuộc vào việc runtime và các thành phần giữ được ngữ cảnh qua lời gọi đồng bộ, task bất đồng bộ và ranh giới dịch vụ. Bọc lỗi đúng cách, truyền context, ghi log có cấu trúc và liên kết trace giúp chuyển một thông báo thất bại thành chuỗi bằng chứng có thể kiểm chứng — độc lập với ngôn ngữ lập trình.
