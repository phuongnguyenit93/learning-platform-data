# Che dữ liệu nhạy cảm trong log và dấu vết

Log và distributed trace giúp đội vận hành hiểu điều gì đã xảy ra trong một dịch vụ: request đi qua những thành phần nào, lỗi xuất hiện ở đâu, thời gian chờ nằm ở bước nào và hệ thống đã phản ứng ra sao. Tuy nhiên, cùng những tín hiệu đó có thể vô tình lưu password, access token, cookie, dữ liệu cá nhân, thông tin thanh toán, nội dung request hoặc bí mật nghiệp vụ. Khi telemetry được gửi tới nhiều collector, nền tảng quan sát và nhóm hỗ trợ, một lỗi ghi log có thể mở rộng phạm vi lộ dữ liệu vượt xa ứng dụng ban đầu.

Che dữ liệu nhạy cảm trong log và dấu vết là yêu cầu vận hành của dịch vụ production. Mục tiêu không phải loại bỏ mọi thông tin hữu ích cho điều tra, mà là chỉ thu thập dữ liệu cần thiết, ngăn trường nhạy cảm đi vào telemetry, loại bỏ hoặc biến đổi dữ liệu trước khi lưu và giới hạn ai có thể xem phần còn lại. Đội ngũ cần chứng minh các kiểm soát này hoạt động ở cả ứng dụng, thư viện, agent, collector, exporter và nền tảng lưu trữ.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đây là một phần của đánh giá khả năng quan sát an toàn trước khi bàn giao production. Một dashboard hoặc trace đầy đủ không có giá trị nếu nó chứa credential hoặc dữ liệu khách hàng không cần thiết. Ngược lại, che toàn bộ thông tin khiến người trực không thể tương quan lỗi cũng làm giảm khả năng ứng phó. Cần thiết kế có chủ đích: giữ lại mã lỗi, loại thao tác, thời gian, service identity và định danh đã được bảo vệ; loại bỏ nội dung bí mật, payload không cần thiết và thông tin xác thực.

## 1. Nhận diện dữ liệu nhạy cảm trong telemetry

### 1.1. Dữ liệu có thể xuất hiện ở đâu?

Dữ liệu nhạy cảm có thể xuất hiện trong nhiều thành phần tưởng như chỉ chứa thông tin kỹ thuật:

- Message log do ứng dụng tạo, kể cả log debug và log exception.
- HTTP access log, reverse proxy, API gateway, ingress và load balancer.
- Distributed trace gồm span name, attributes, events, status và baggage.
- SQL/database logs, query parameters, audit logs và slow query samples.
- Message broker logs, dead-letter queue, retry metadata và payload lỗi.
- Crash dump, heap dump, profiler output và diagnostic bundle.
- CI/CD log, deployment output, command history và script debug.
- Metrics label, exemplars, alert annotation và dashboard variable.
- Log do SDK, framework, thư viện HTTP hoặc client bên thứ ba tự ghi.

Không chỉ xem các lệnh `logger.info()` do nhóm ứng dụng viết. Một proxy có thể tự ghi URL đầy đủ; thư viện HTTP có thể ghi request header; exception có thể chứa câu SQL và tham số; tracing instrumentation có thể tự thu thập header hoặc query string.

### 1.2. Nhóm dữ liệu cần bảo vệ

| Nhóm | Ví dụ | Rủi ro nếu bị lộ |
|---|---|---|
| Bí mật xác thực | Password, API key, access/refresh token, client secret | Kẻ khác có thể truy cập dịch vụ hoặc giả mạo workload |
| Session và cookie | Session ID, cookie đăng nhập, CSRF token | Chiếm phiên hoặc thực hiện hành động dưới danh tính người dùng |
| Khóa mật mã | Private key, signing key, encryption key, recovery key | Giả mạo chữ ký, giải mã hoặc truy cập dữ liệu được bảo vệ |
| Dữ liệu cá nhân | Họ tên, email, số điện thoại, địa chỉ, định danh cá nhân | Xâm phạm quyền riêng tư và nghĩa vụ bảo vệ dữ liệu |
| Dữ liệu thanh toán | Số thẻ, mã bảo mật, tài khoản ngân hàng, thông tin giao dịch nhạy cảm | Gian lận, tổn thất tài chính và vi phạm yêu cầu ngành |
| Dữ liệu sức khỏe hoặc đặc biệt | Hồ sơ sức khỏe, thông tin sinh trắc học và dữ liệu nhạy cảm khác | Tác động nghiêm trọng tới cá nhân và nghĩa vụ pháp lý |
| Nội dung nghiệp vụ | Nội dung đơn hàng, tài liệu, tin nhắn, hợp đồng | Lộ bí mật kinh doanh hoặc thông tin khách hàng |
| Dữ liệu hạ tầng nhạy cảm | Internal hostname, IP quản trị, topology, đường dẫn secret | Hỗ trợ dò tìm mục tiêu và mở rộng phạm vi tấn công |
| Dữ liệu định vị và hành vi | Vị trí chính xác, lịch sử truy cập, hành vi người dùng | Theo dõi hoặc suy luận thông tin cá nhân |

Phân loại cụ thể phải theo chính sách dữ liệu của tổ chức và yêu cầu áp dụng cho dịch vụ. Một trường không phải password vẫn có thể là dữ liệu nhạy cảm nếu kết hợp với trường khác để nhận diện cá nhân hoặc tiết lộ hoạt động nghiệp vụ.

### 1.3. Phân biệt dữ liệu nhận dạng trực tiếp và gián tiếp

Tên, email và số điện thoại có thể nhận dạng trực tiếp. Một mã khách hàng, địa chỉ IP, session ID hoặc device ID có thể là định danh gián tiếp nếu có thể liên kết với hồ sơ khác. Việc thay tên bằng customer ID không tự động biến dữ liệu thành vô danh.

Khi đánh giá log và trace, hãy xem cả tổ hợp thuộc tính. Timestamp chính xác, khu vực nhỏ, endpoint hiếm và một mã giao dịch có thể đủ để suy ra một cá nhân hoặc hoạt động cụ thể. Cần giảm độ chi tiết hoặc hạn chế quyền truy cập nếu không cần độ chính xác đó cho vận hành.

### 1.4. Dữ liệu không nên ghi theo mặc định

Trừ khi có mục đích được phê duyệt và kiểm soát riêng, không ghi:

- Header `Authorization`, `Proxy-Authorization`, `Cookie` hoặc `Set-Cookie`.
- Password, token, API key, private key và secret manager value.
- Toàn bộ request/response body của endpoint nghiệp vụ.
- Mã bảo mật thẻ thanh toán hoặc dữ liệu xác thực đầy đủ.
- Nội dung email, tin nhắn, tài liệu hoặc file người dùng gửi.
- Connection string chứa username/password hoặc query parameter bí mật.
- Session identifier có thể dùng lại để truy cập.
- Payload chứa dữ liệu cá nhân không cần thiết để chẩn đoán.

Không dùng chế độ debug toàn bộ request trong production như một giải pháp điều tra mặc định. Nếu cần thu thập bổ sung cho một sự cố, phải xác định phạm vi, thời hạn, người phê duyệt, biện pháp che dữ liệu và cách xóa sau điều tra.

## 2. Nguyên tắc thiết kế log và trace an toàn

### 2.1. Data minimization – chỉ thu thập điều cần thiết

Trước khi thêm một trường vào log hoặc span, hỏi:

1. Trường này giúp trả lời câu hỏi vận hành cụ thể nào?
2. Có thể dùng mã lỗi, trạng thái, loại thao tác hoặc định danh giả thay cho giá trị gốc không?
3. Trường có thể chứa dữ liệu do người dùng kiểm soát hoặc secret không?
4. Ai cần xem, trong bao lâu và ở hệ thống nào?
5. Nếu trường bị lộ, tác động và khả năng liên kết với nguồn khác là gì?

Nếu không có nhu cầu rõ ràng, không thu thập. Dữ liệu không được tạo ra sẽ không cần lọc, lưu giữ, phân quyền hoặc xóa sau này.

### 2.2. Ưu tiên structured logging và schema rõ ràng

Log có cấu trúc giúp xác định trường nào được phép, trường nào nhạy cảm và cách kiểm tra tự động. Ví dụ, thay vì nối mọi giá trị vào một chuỗi, ghi các trường được định nghĩa:

```json
{
  "timestamp": "2026-12-01T10:15:30Z",
  "level": "WARN",
  "service.name": "order-api",
  "event.name": "payment.request_failed",
  "trace_id": "<trace-id>",
  "request_id": "<request-id>",
  "payment_provider": "provider-a",
  "error.code": "UPSTREAM_TIMEOUT",
  "retry.attempt": 2,
  "duration_ms": 1800
}
```

Ví dụ giữ lại ngữ cảnh kỹ thuật cần cho điều tra mà không đưa token, email, số thẻ hoặc payload vào log. Schema nên có tên trường, kiểu dữ liệu, phân loại, nguồn, mục đích, quy tắc redaction và thời hạn lưu.

### 2.3. Allowlist tốt hơn denylist

Allowlist chỉ cho phép các trường đã được xem xét đi vào telemetry. Denylist cố gắng loại bỏ các trường bị cấm nhưng dễ bỏ sót tên biến mới, nested field hoặc dữ liệu nhúng trong chuỗi tự do.

Ví dụ, một HTTP log nên ghi method, route template, status code, duration và service identity. Không nên ghi toàn bộ header hoặc URL đầy đủ rồi cố xóa vài header đã biết. Nếu cần một header cụ thể, khai báo rõ tên và kiểm tra nội dung trước khi ghi.

Allowlist cần được áp dụng ở nhiều lớp vì log có thể đến từ framework, proxy hoặc thư viện không dùng chung schema với ứng dụng.

### 2.4. Redact tại nguồn và phòng thủ nhiều lớp

Che dữ liệu càng gần nơi dữ liệu được tạo càng giảm nguy cơ lộ qua buffer, local file, sidecar hoặc exporter. Ứng dụng nên tránh ghi secret ngay từ đầu; instrumentation nên giới hạn attribute; collector có thể áp dụng lớp lọc bổ sung; nền tảng lưu trữ vẫn cần phân quyền và retention.

Không chỉ dựa vào một bộ lọc tại log backend. Trước khi đến backend, dữ liệu có thể đã đi qua agent, queue, retry buffer, bản sao lưu hoặc hệ thống trung gian. Redaction ở collector là lớp phòng thủ hữu ích nhưng không thay thế việc ngăn ứng dụng phát dữ liệu nhạy cảm.

### 2.5. Giữ giá trị chẩn đoán mà không lộ dữ liệu

Thường có thể giữ lại:

- Error code, exception class và category đã chuẩn hóa.
- HTTP method, route template và status code.
- Tên service, phiên bản, môi trường và deployment revision.
- Trace ID, span ID và request ID không chứa thông tin xác thực.
- Thời lượng, số lần retry, kích thước payload theo bucket và trạng thái xử lý.
- Định danh giả hoặc HMAC ổn định nếu cần tương quan có kiểm soát.

Ví dụ, thay vì ghi `customer.email=alice@example.test`, có thể ghi `customer_ref=<pseudonymous-id>` nếu đội hỗ trợ chỉ cần liên kết các sự kiện của cùng hồ sơ. Nếu cần tra cứu ngược, phép ánh xạ phải nằm trong hệ thống riêng có quyền hạn và audit phù hợp.

## 3. Thiết kế schema và phân loại trường

### 3.1. Tạo data inventory cho telemetry

Với từng log event hoặc span attribute quan trọng, ghi nhận:

| Thuộc tính | Nội dung cần mô tả |
|---|---|
| Field name | Tên trường ổn định, có namespace nếu cần |
| Source | Ứng dụng, framework, proxy, agent hoặc collector |
| Purpose | Câu hỏi vận hành mà trường giúp trả lời |
| Data class | Public, internal, confidential, personal hoặc secret theo phân loại nội bộ |
| Collection rule | Always, sampled, conditional hoặc không thu thập |
| Redaction | Drop, mask, tokenize, HMAC hoặc biến đổi khác |
| Access | Nhóm/vai trò được xem và điều kiện truy cập |
| Retention | Thời hạn lưu và quy tắc xóa |
| Owner | Nhóm chịu trách nhiệm về schema và dữ liệu |

Inventory giúp review một thay đổi instrumentation trước khi phát hành và hỗ trợ điều tra khi phát hiện dữ liệu nhạy cảm xuất hiện ngoài dự kiến.

### 3.2. Phân loại theo trường, không chỉ theo event

Một event có thể chứa trường ít nhạy cảm và trường rất nhạy cảm. Không nên gắn nhãn toàn bộ event là “internal” rồi bỏ qua password hoặc payload bên trong. Phân loại từng trường, kể cả nested object và trường do thư viện tự thêm.

Các trường tự do như `message`, `exception.message`, `url.full`, `db.statement` và `http.request.header.*` cần xem xét đặc biệt vì có thể chứa dữ liệu không giới hạn. Nên chuẩn hóa lỗi thành mã và category, đồng thời lưu stack trace đã kiểm tra nếu cần.

### 3.3. Route template thay cho URL đầy đủ

URL có thể chứa dữ liệu nhạy cảm trong path hoặc query string, ví dụ mã xác thực, email, số tài khoản hoặc token tạm. Ghi route template như `/customers/{customerId}/orders/{orderId}` thay vì URL đầy đủ giúp giữ ngữ cảnh endpoint mà không sao chép giá trị cụ thể.

Query parameter cần allowlist rõ. Các tham số như `token`, `code`, `email`, `phone`, `session` hoặc thông tin tìm kiếm tự do không nên tự động đưa vào log. Không giả định mọi query string đều vô hại.

### 3.4. Header và metadata

HTTP header có thể chứa Authorization, Cookie, proxy credential, API key hoặc thông tin định danh. Chỉ ghi những header đã được phê duyệt như content type, user agent đã giảm chi tiết hoặc một request correlation ID do hệ thống tạo.

Header có tên tùy biến cũng có thể chứa secret. Không dùng quy tắc “chỉ loại Authorization và Cookie” nếu hệ thống có nhiều header xác thực riêng. Tạo allowlist theo API contract và kiểm tra khi thêm header mới.

### 3.5. SQL và database statement

SQL statement có thể chứa literal hoặc parameter đã được nội suy. Log câu lệnh đầy đủ có nguy cơ lộ dữ liệu và làm tăng dung lượng. Ưu tiên query fingerprint, operation name, bảng/loại thao tác, duration, rows affected và error code. Nếu cần câu SQL để điều tra, dùng cơ chế parameterized logging hoặc lưu bản đã loại literal theo công cụ được kiểm chứng.

Không ghi connection string, bind parameter hoặc result row đầy đủ vào log production. Slow query log cũng cần đánh giá vì công cụ database có thể ghi giá trị literal dù ứng dụng không làm vậy.

## 4. Che dữ liệu trong application logs

### 4.1. Không log object tùy ý

Gọi logger với toàn bộ request, user object, entity hoặc exception context có thể tuần tự hóa nhiều trường ngoài dự kiến. Tạo DTO/log event riêng chỉ gồm trường cần thiết. Tránh `toString()` mặc định của object chứa password, token hoặc payload.

Một pattern an toàn hơn:

```java
log.warn(
    "Payment request failed: provider={}, errorCode={}, traceId={}",
    providerName,
    errorCode,
    traceId
);
```

Tránh ghi trực tiếp:

```java
// Không dùng trong production nếu request có thể chứa dữ liệu nhạy cảm.
log.debug("Incoming request: {}", request);
```

Định dạng ví dụ cần được điều chỉnh theo logger và coding standard của ứng dụng. Điểm quan trọng là chỉ truyền trường đã được chọn, không serialize toàn bộ object.

### 4.2. Exception và stack trace

Stack trace thường hữu ích để xác định vị trí lỗi, nhưng exception message có thể chứa URL, SQL parameter, input hoặc response body từ hệ thống bên ngoài. Cần kiểm tra thư viện có đưa dữ liệu đầu vào vào message hay không.

Có thể ghi exception class, error code, stack trace đã đánh giá và một correlation ID. Nếu message chứa dữ liệu nhạy cảm, thay bằng mã lỗi chuẩn hoặc message đã redact. Không log cả request và exception đầy đủ chỉ để tránh bỏ sót thông tin.

### 4.3. Log level và debug mode

Debug level không phải vùng miễn kiểm soát. Log debug thường chứa payload, header, SQL và trạng thái nội bộ chi tiết hơn log bình thường. Không bật debug toàn cục trong production khi chưa đánh giá dữ liệu và dung lượng.

Nếu cần tăng log level để điều tra, giới hạn theo service/instance/route và thời gian; ưu tiên event đã redact; ghi lại người thay đổi; theo dõi log volume; và tự động đưa cấu hình về mức chuẩn sau cửa sổ đã phê duyệt.

### 4.4. Kiểm soát log injection

Giá trị người dùng có thể chứa newline, ký tự điều khiển hoặc nội dung giả mạo log. Nếu ghi trực tiếp, kẻ tấn công có thể chèn dòng log giả hoặc làm hỏng parser. Dùng structured logging, serializer an toàn và escaping phù hợp. Không nối chuỗi log bằng input thô.

Tránh đưa nội dung người dùng vào tên event hoặc label. Giới hạn độ dài trường và loại bỏ ký tự điều khiển theo quy tắc phù hợp. Việc escape ngăn log injection nhưng không thay thế redaction dữ liệu nhạy cảm.

## 5. Che dữ liệu trong distributed traces

### 5.1. Thành phần của trace

Trace thường gồm nhiều span đại diện cho các bước xử lý của một request. Mỗi span có thể chứa:

- Tên span và loại hoạt động.
- Trace ID, span ID, parent span ID.
- Timestamp bắt đầu, thời lượng và status.
- Attributes về service, route, peer, database, messaging hoặc runtime.
- Events và exception events.
- Baggage hoặc metadata được truyền giữa các service.

Dữ liệu nhạy cảm có thể xuất hiện ở bất kỳ trường nào. Tên span động như `GET /customers/alice@example.test` cũng có thể lộ dữ liệu ngay cả khi attributes đã được lọc.

### 5.2. Dùng span name có giới hạn

Tên span nên mô tả thao tác hoặc route template, không chứa ID cá nhân, email, query hoặc nội dung request. Ví dụ dùng `GET /customers/{customerId}` thay cho `GET /customers/12345678`.

Tên span có cardinality cao còn làm khó truy vấn và tăng chi phí. Giữ tên ổn định theo operation, thêm mã tương quan đã bảo vệ ở attribute riêng khi thật sự cần.

### 5.3. Attributes và exception events

Chỉ thêm attributes cần cho chẩn đoán. Các thuộc tính như `enduser.id`, `url.full`, `http.request.header.*`, `db.statement`, `messaging.message.body` hoặc custom attribute có thể chứa dữ liệu nhạy cảm tùy instrumentation. Không bật capture toàn bộ header hoặc body theo mặc định.

Exception event cần kiểm tra cả exception type, message và stack trace. Một số instrumentation tự thêm request URL, database statement hoặc peer metadata; review cấu hình thư viện và phiên bản khi nâng cấp.

### 5.4. Baggage và propagation

Baggage cho phép truyền metadata xuyên nhiều service. Vì nó được propagate, một giá trị nhạy cảm có thể xuất hiện trong nhiều span, log hoặc hệ thống trung gian. Chỉ đưa vào baggage các thuộc tính đã được phê duyệt, giới hạn kích thước và thời hạn, không truyền token, email hoặc payload người dùng.

Không sao chép mọi HTTP header vào baggage. Nếu cần correlation, dùng một ID không mang quyền truy cập và không thể suy ra dữ liệu cá nhân nếu thiếu hệ thống ánh xạ được bảo vệ.

### 5.5. Kiểm tra trace end-to-end

Một service có thể redact đúng nhưng service downstream lại ghi nguyên header hoặc baggage. Kiểm tra toàn trace qua gateway, API, worker, database instrumentation và consumer. Xác định ranh giới nào tạo attribute, ranh giới nào truyền tiếp và nơi cuối cùng dữ liệu được export.

Trace ID và span ID thường phù hợp để tương quan kỹ thuật. Tuy nhiên, không nhúng dữ liệu cá nhân vào chính ID. Dùng ID ngẫu nhiên/được sinh bởi hệ thống và không tái sử dụng làm credential.

## 6. Chọn kỹ thuật che hoặc loại bỏ dữ liệu

### 6.1. Drop – loại bỏ hoàn toàn

Drop phù hợp khi trường không cần thiết hoặc giá trị luôn nhạy cảm, ví dụ Authorization header, cookie hoặc request body không được phép lưu. Đây thường là lựa chọn an toàn nhất vì dữ liệu không tiếp tục đi vào collector và backend.

### 6.2. Mask – che một phần

Mask thay một phần giá trị bằng ký tự thay thế, ví dụ chỉ giữ vài ký tự cuối của mã tham chiếu nếu chính sách cho phép. Cần tránh giữ quá nhiều phần có thể tái nhận diện hoặc kết hợp để suy ra giá trị gốc.

Masking không phù hợp với password, token hoặc private key nếu vẫn giữ một phần có thể hỗ trợ đoán hoặc khôi phục. Với secret xác thực, nên drop toàn bộ.

### 6.3. Tokenization và pseudonymization

Tokenization thay giá trị bằng token được ánh xạ trong hệ thống riêng. Pseudonymization thay định danh trực tiếp bằng một định danh giả có thể liên kết qua nhiều sự kiện. Các cách này hỗ trợ tương quan nhưng dữ liệu vẫn có thể là dữ liệu cá nhân nếu có khả năng tái liên kết.

Kho ánh xạ cần quyền truy cập riêng, audit và bảo vệ. Không lưu bảng ánh xạ cạnh log hoặc trong cùng workspace mà mọi người xem telemetry đều có quyền truy cập.

### 6.4. Hash và HMAC

Hash thông thường không tự động ẩn danh dữ liệu có miền giá trị nhỏ hoặc dễ đoán. Ví dụ, hash email hoặc số điện thoại có thể bị dò bằng danh sách ứng viên. Nếu cần định danh ổn định để tương quan, cân nhắc HMAC với khóa bí mật được quản lý riêng, giới hạn mục đích và luân chuyển theo kế hoạch.

Ngay cả HMAC vẫn tạo một định danh có thể liên kết các sự kiện và có thể được xem là dữ liệu giả danh. Không dùng khóa HMAC chung cho nhiều mục đích nếu điều đó làm tăng khả năng liên kết không mong muốn.

### 6.5. Generalization và giảm độ chính xác

Có thể giảm độ chi tiết thay vì giữ giá trị chính xác: làm tròn timestamp, nhóm tuổi, nhóm kích thước payload, khu vực địa lý rộng hoặc bucket latency. Cách này hữu ích cho phân tích xu hướng mà không cần dữ liệu chi tiết.

Chọn mức generalization dựa trên nhu cầu vận hành. Không giảm độ chính xác tới mức không thể phân tích sự cố; cũng không giữ chi tiết cao nếu không có mục đích rõ ràng.

### 6.6. Không dựa vào regex đơn lẻ

Regex có thể phát hiện một số mẫu như email, số thẻ hoặc token có định dạng xác định, nhưng dễ bỏ sót encoding, biến thể, dữ liệu lồng nhau hoặc secret tùy chỉnh. Regex cũng có thể làm hỏng giá trị hợp lệ nếu match quá rộng.

Ưu tiên ngăn thu thập và dùng schema/allowlist. Dùng pattern detection như lớp bổ sung, có test với dữ liệu đại diện và false positive/false negative được đánh giá. Không coi một bộ lọc regex là bằng chứng duy nhất rằng log đã an toàn.

## 7. Redaction trong OpenTelemetry và collector

### 7.1. Các lớp xử lý

Trong hệ thống dùng OpenTelemetry, dữ liệu có thể đi qua SDK/instrumentation, OTLP exporter, Collector processor, exporter và backend. Kiểm soát nên được đặt tại nguồn và bổ sung tại collector.

Ở SDK, chỉ bật instrumentation cần thiết, giới hạn attribute và không capture header/body nhạy cảm. Ở Collector, có thể xóa hoặc biến đổi attribute, lọc span/log không cần thiết và chuẩn hóa metadata trước khi export. Backend tiếp tục áp dụng RBAC, retention và audit.

### 7.2. Ví dụ Collector processor

Ví dụ cấu hình minh họa dưới đây cho thấy ý tưởng xóa các attribute đã biết trước khi export. Tên processor, cú pháp và khả năng xử lý phụ thuộc phiên bản OpenTelemetry Collector và distribution đang sử dụng; cần validate với schema của phiên bản triển khai.

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.statement
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
```

Đây không phải cấu hình đầy đủ cho mọi collector. Cần kiểm tra tên attribute thực tế do instrumentation tạo, các nested attribute, log pipeline riêng và mọi exporter. Nếu trường nhạy cảm đã được serialize vào `message` hoặc exception string, xóa một attribute riêng sẽ không loại được nội dung đó.

### 7.3. Filter và transform có thứ tự

Thứ tự processor quan trọng. Redaction phải xảy ra trước exporter hoặc processor khác có thể sao chép giá trị nhạy cảm sang trường mới. Nếu transform tạo một attribute dẫn xuất từ trường nhạy cảm, cần đảm bảo giá trị nguồn được loại bỏ và không còn bản sao trong event, resource hoặc baggage.

Kiểm tra cả pipeline traces, logs và metrics nếu chúng dùng các processor khác nhau. Không giả định cấu hình traces tự động áp dụng cho logs.

### 7.4. Collector không phải ranh giới tin cậy duy nhất

Collector có thể buffer dữ liệu, retry khi exporter lỗi hoặc ghi file tạm. Nếu ứng dụng gửi secret lên collector rồi collector mới xóa, secret đã tồn tại trong mạng nội bộ và bộ nhớ trung gian. Vì vậy, ngăn ở SDK/application là lớp chính; collector là lớp phòng thủ bổ sung.

Kiểm tra network security giữa agent và collector, quyền đọc buffer, file storage, queue và cấu hình debug. Không bật logging debug của collector trong production nếu nó có thể dump toàn bộ telemetry chưa redact.

## 8. Che dữ liệu trong metrics và alert

Metrics thường được xem là dữ liệu tổng hợp, nhưng label có thể chứa email, user ID, URL đầy đủ hoặc token nếu được tạo từ input động. Điều này vừa tạo rủi ro riêng tư vừa gây cardinality bùng nổ.

Tránh dùng định danh cá nhân hoặc request-specific value làm metric label. Ưu tiên label có tập giá trị giới hạn như service, environment, region, route template, status class và error category. Dùng histogram/bucket để mô tả phân bố latency hoặc kích thước.

Alert annotation và dashboard variable cũng có thể chứa dữ liệu từ log hoặc label. Kiểm tra nội dung được render, quyền xem và cách chia sẻ dashboard. Không đưa raw payload vào thông báo Slack/email/ticket tự động nếu kênh đó không được phép nhận dữ liệu.

## 9. Quyền truy cập, lưu giữ và vòng đời telemetry

### 9.1. Phân quyền theo vai trò và nhu cầu

Không phải mọi người xem dashboard đều cần truy cập raw logs hoặc trace payload. Tách quyền xem tổng quan, truy vấn chi tiết, tải dữ liệu, quản trị pipeline và thay đổi retention. Dùng SSO, MFA, role theo nhóm và quyền tạm thời cho điều tra đặc biệt.

Các nhóm hỗ trợ bên ngoài hoặc nhà cung cấp chỉ nên xem tập dữ liệu tối thiểu cần cho yêu cầu. Nếu cần chia sẻ trace, tạo bản đã lọc hoặc export có kiểm soát, không gửi link raw trace công khai.

### 9.2. Retention và xóa

Thời hạn lưu cần cân bằng giữa nhu cầu điều tra, chi phí và nghĩa vụ dữ liệu. Log bảo mật, audit và telemetry hiệu năng có thể có yêu cầu retention khác nhau. Không giữ mọi payload vô thời hạn chỉ vì dung lượng lưu trữ còn.

Xác định retention theo loại dữ liệu, tier lưu trữ, bản sao, snapshot và backup. Khi phát hiện dữ liệu nhạy cảm đã được lưu, quy trình xóa cần xét cả index, replica, archive, export và bản sao lưu theo chính sách áp dụng. Xóa một dashboard hoặc một document không đồng nghĩa mọi bản sao đã biến mất.

### 9.3. Mã hóa và audit

Telemetry cần được bảo vệ khi truyền và khi lưu bằng cơ chế phù hợp của nền tảng. Quản lý khóa, quyền truy cập, audit query và export. Theo dõi truy cập bất thường, tải lượng lớn hoặc truy vấn dữ liệu nhạy cảm ngoài mục đích.

### 9.4. Tách tenant và môi trường

Không để log staging hoặc development chứa secret production do cấu hình sai. Tách index, project, tenant hoặc access scope theo môi trường và dịch vụ. Các hệ thống tập trung cần có mapping owner để không làm dữ liệu của nhiều dịch vụ hiển thị rộng hơn dự kiến.

## 10. Kiểm thử kiểm soát redaction

### 10.1. Test với dữ liệu canary

Tạo giá trị giả lập có định dạng giống dữ liệu nhạy cảm, nhưng không phải credential hoặc dữ liệu cá nhân thật. Đưa chúng qua các luồng log/trace trong môi trường test và xác minh:

- Giá trị bị drop hoặc mask theo policy.
- Không xuất hiện trong log message, exception, span name hoặc attribute khác.
- Không xuất hiện trong baggage, event hoặc resource attribute.
- Không xuất hiện trong collector buffer, exporter output hoặc backend.
- Trường kỹ thuật cần cho điều tra vẫn còn và đúng định dạng.

Canary phải là dữ liệu không có quyền truy cập thật. Không dùng token production thật làm giá trị thử nghiệm.

### 10.2. Kiểm thử âm và dương

Kiểm thử âm xác nhận dữ liệu nhạy cảm không xuất hiện. Kiểm thử dương xác nhận thông tin vận hành hữu ích vẫn còn, ví dụ error code, trace ID, service name, route template và duration. Nếu chỉ kiểm thử âm, policy có thể xóa quá nhiều và làm mất khả năng chẩn đoán.

### 10.3. Kiểm thử các đường đi khác nhau

Kiểm tra các loại log và trace được tạo bởi:

- Request thành công, validation failure và exception.
- Timeout, retry, circuit breaker và lỗi dependency.
- Background job, consumer, dead-letter và batch.
- Reverse proxy, gateway, database driver và framework instrumentation.
- Crash/restart, startup log và shutdown hook.
- Debug mode hoặc diagnostic mode được bật có kiểm soát.

Đặc biệt kiểm tra đường lỗi vì exception thường chứa nhiều ngữ cảnh hơn đường thành công.

### 10.4. Secret scanning và phát hiện dữ liệu nhạy cảm

Có thể dùng secret scanner, DLP hoặc pattern detector trên telemetry sample để tìm token, key, email hoặc định dạng nhạy cảm. Scanner là lớp phát hiện bổ sung, không phải bằng chứng duy nhất. Đánh giá false positive, false negative, encoding và giới hạn truy cập của chính scanner.

Đặt kiểm tra trong CI cho schema/instrumentation mới, trong staging cho dữ liệu canary và định kỳ trên sample production đã được cấp quyền. Không xuất kết quả scanner kèm nguyên văn secret vào ticket hoặc báo cáo.

## 11. Xử lý khi phát hiện dữ liệu nhạy cảm trong log hoặc trace

### Bước 1: Ngăn phát sinh thêm

Xác định nguồn tạo trường dữ liệu và áp dụng thay đổi khẩn cấp để drop/redact hoặc tắt instrumentation liên quan. Nếu có thể, giới hạn exporter hoặc tạm dừng pipeline có nguy cơ phát tán. Không xóa dữ liệu trước khi bảo toàn bằng chứng cần thiết theo quy trình ứng phó.

### Bước 2: Xác định loại và phạm vi dữ liệu

Xác định trường, loại dữ liệu, dịch vụ, môi trường, khoảng thời gian, index, tenant, collector và backend bị ảnh hưởng. Kiểm tra dữ liệu có chứa credential có thể dùng được, dữ liệu cá nhân hay chỉ metadata kỹ thuật.

### Bước 3: Đánh giá khả năng truy cập

Xem ai có quyền đọc, export hoặc chia sẻ; audit query; liên kết dashboard; tích hợp ticket/chat; bản sao và retention. Xác định dữ liệu đã được truy cập hoặc tải xuống hay chưa theo bằng chứng có sẵn.

### Bước 4: Thu hồi hoặc rotate credential nếu cần

Nếu log chứa token, password, private key hoặc credential có thể sử dụng, xử lý như một khả năng lộ secret: revoke/rotate theo quy trình, kiểm tra hoạt động bất thường và cập nhật secret reference. Xóa log không làm credential cũ mất hiệu lực.

### Bước 5: Hạn chế và xử lý dữ liệu đã lưu

Giới hạn quyền truy cập, cô lập index hoặc dataset khi phù hợp, rồi thực hiện purge/redaction theo khả năng nền tảng và chính sách. Xét cả replica, archive, export và backup. Ghi rõ những bản sao không thể xóa ngay và thời điểm hết retention.

### Bước 6: Xác minh và phòng ngừa tái diễn

Dùng canary test để xác nhận redaction đã hoạt động ở mọi pipeline. Cập nhật schema, instrumentation, collector, secret scanning và runbook. Ghi incident, owner, thời hạn và bằng chứng hoàn tất.

Không tự kết luận một sự kiện là vi phạm dữ liệu hoặc không phải vi phạm chỉ dựa vào tên trường. Chuyển tới owner bảo mật/quyền riêng tư theo quy trình để phân loại và quyết định nghĩa vụ tiếp theo.

## 12. Ví dụ: che dữ liệu trong trace của Order API

Giả sử Order API nhận request có `Authorization` header, cookie phiên, email khách hàng và order ID. Request đi qua API gateway, service, database và message broker. Tracing instrumentation tự động tạo span cho HTTP client và database query.

**Thiết kế dữ liệu cần giữ:** service name, environment, route template, HTTP method, status code, duration, error category, trace ID, span ID, database operation name và retry count. Những trường này giúp xác định thành phần chậm hoặc lỗi.

**Dữ liệu cần loại bỏ:** Authorization, Cookie, session ID, request/response body, email và SQL bind parameters. Nếu cần tương quan khách hàng qua nhiều log, dùng một pseudonymous reference được tạo bằng cơ chế có khóa và có mục đích rõ ràng; không đưa email gốc vào baggage.

**Ở ứng dụng:** logger ghi event có cấu trúc và không serialize request object. Exception được chuẩn hóa thành `PAYMENT_PROVIDER_TIMEOUT`; stack trace được giữ sau khi xác minh message không chứa payload.

**Ở tracing SDK:** đặt span name theo route template, không capture toàn bộ header/body, chỉ thêm attributes đã allowlist. Baggage chỉ chứa correlation metadata không nhạy cảm.

**Ở Collector:** processor xóa các attribute nhạy cảm đã biết như authorization, cookie và database statement trước export. Log pipeline có rule riêng; không giả định trace processor lọc được log. Backend giới hạn quyền raw trace và áp dụng retention phù hợp.

**Kiểm thử:** gửi request test với canary token và email giả lập; kiểm tra span gateway, API, database và broker. Xác nhận canary không xuất hiện ở bất kỳ span, log, event hoặc exporter nào; trace ID, error code và duration vẫn có thể truy vấn. Lưu báo cáo test và phiên bản cấu hình làm bằng chứng ORR.

## 13. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Data inventory | Schema log/span, data classification, owner và purpose | Review từng trường và xác định trường không cần thiết |
| Application logging | Logger pattern, event schema, code review và test | Gửi canary qua success/error path và kiểm tra output |
| HTTP/proxy | Access log format, header allowlist và route template | Kiểm tra gateway, ingress và proxy logs |
| Tracing | SDK config, instrumentation, span attributes, baggage policy | Kiểm tra trace end-to-end qua mọi service |
| Collector | Processor config, pipeline order và version | Validate config và kiểm tra dữ liệu trước/sau processor |
| Metrics/alerts | Label schema, alert annotation và dashboard access | Kiểm tra label không chứa định danh hoặc payload động |
| Access/retention | RBAC, audit, encryption và retention policy | Xác minh vai trò, export permission và quy trình xóa |
| Testing | Canary test, secret scan/DLP result và regression test | Chạy lại sau thay đổi SDK, framework hoặc collector |
| Incident response | Runbook lộ secret/dữ liệu, rotate và purge procedure | Tabletop hoặc diễn tập trên dữ liệu giả lập |

### 13.1. Tiêu chí sẵn sàng

Kiểm soát log và trace có thể được xem là sẵn sàng khi:

- Có inventory và phân loại các trường telemetry quan trọng.
- Dữ liệu nhạy cảm không được thu thập nếu không có mục đích được phê duyệt.
- Ứng dụng và instrumentation dùng allowlist hoặc schema có kiểm soát.
- Header, URL, body, exception và SQL statement đã được xem xét.
- Trace attributes, span name và baggage không mang secret hoặc dữ liệu cá nhân không cần thiết.
- Collector có lớp redaction bổ sung và đã được kiểm tra đúng pipeline.
- Backend có quyền truy cập, audit, encryption và retention phù hợp.
- Canary test chứng minh dữ liệu nhạy cảm bị loại bỏ nhưng ngữ cảnh vận hành cần thiết còn lại.
- Có runbook khi phát hiện lộ secret hoặc dữ liệu trong telemetry.

Nếu chưa biết một thư viện hoặc proxy đang tự thu thập trường nào, đó là khoảng trống cần kiểm tra trước khi production. Không nên kết luận an toàn chỉ từ code logger của ứng dụng.

## 14. Checklist che dữ liệu trước production

### Thu thập và schema

- [ ] Có inventory các nguồn log, trace, metric và diagnostic output.
- [ ] Trường được phân loại theo mục đích và độ nhạy cảm.
- [ ] Chỉ thu thập dữ liệu tối thiểu cần cho vận hành.
- [ ] Dùng structured logging và allowlist cho event quan trọng.
- [ ] Không serialize toàn bộ request, user object hoặc payload tùy ý.
- [ ] URL dùng route template; query/header chỉ ghi theo allowlist.

### Logs và traces

- [ ] Authorization, Cookie, token, password và private key bị loại bỏ.
- [ ] Request/response body và dữ liệu thanh toán không được log tùy tiện.
- [ ] Exception message và stack trace đã được kiểm tra.
- [ ] SQL statement và bind parameter được giới hạn hoặc loại bỏ.
- [ ] Span name, attributes, events và baggage không chứa dữ liệu nhạy cảm.
- [ ] Log injection được hạn chế bằng structured logging và escaping.
- [ ] Framework, proxy, SDK và agent đã được kiểm tra cấu hình riêng.

### Pipeline và quản trị

- [ ] Redaction được thực hiện tại nguồn và có lớp collector bổ sung.
- [ ] Log, trace và metric pipeline được kiểm tra riêng.
- [ ] Collector buffer/exporter không lưu dữ liệu chưa redact ngoài kiểm soát.
- [ ] Backend có RBAC, audit, encryption và retention.
- [ ] Dashboard, alert và ticket integration không phát tán raw payload.
- [ ] Có quy trình hạn chế, purge và xử lý bản sao khi phát hiện lộ dữ liệu.

### Kiểm thử và ứng phó

- [ ] Có canary test cho dữ liệu giả lập nhạy cảm.
- [ ] Có kiểm thử âm và dương để tránh xóa mất tín hiệu vận hành.
- [ ] Kiểm tra success, exception, retry, background job và proxy path.
- [ ] Có secret scanning/DLP hoặc kiểm tra định kỳ phù hợp.
- [ ] Runbook nêu cách ngăn phát sinh, rotate credential, purge và xác minh.
- [ ] Có owner và thời hạn xử lý cho phát hiện còn mở.

## 15. Những sai lầm thường gặp

**Chỉ che trong dashboard.** Dữ liệu gốc vẫn nằm trong index, export hoặc API. Redact trước khi lưu và giới hạn quyền ở backend.

**Chỉ lọc ở Collector.** Secret đã đi qua network, buffer hoặc agent trước khi bị xóa. Ngăn thu thập ở ứng dụng/SDK và dùng Collector như lớp bổ sung.

**Dùng denylist ngắn.** Trường tùy biến hoặc nested field có thể lọt qua. Ưu tiên allowlist và schema.

**Log toàn bộ request khi debug.** Payload và header có thể chứa credential hoặc dữ liệu cá nhân. Dùng event chẩn đoán tối thiểu và cửa sổ debug có kiểm soát.

**Cho rằng hash là ẩn danh.** Giá trị dễ đoán có thể bị dò; định danh ổn định vẫn liên kết các sự kiện. Đánh giá pseudonymization, dùng HMAC có khóa khi cần và bảo vệ mapping.

**Chỉ kiểm tra log ứng dụng.** Proxy, framework, database driver và tracing SDK có thể tự tạo telemetry. Kiểm tra toàn bộ đường đi.

**Xóa quá nhiều dữ liệu.** Redaction quá rộng có thể loại bỏ trace ID, error code hoặc route cần thiết. Có kiểm thử dương để giữ tín hiệu vận hành.

**Bỏ qua baggage và span name.** Metadata được propagate có thể nhân bản dữ liệu nhạy cảm qua nhiều dịch vụ. Giới hạn propagation và dùng route template.

**Không xử lý credential sau khi lộ.** Xóa log không thu hồi token đã ghi. Rotate/revoke credential và điều tra truy cập.

**Không tính tới bản sao và retention.** Xóa một document không xóa archive hoặc backup. Lập kế hoạch xử lý toàn bộ bản sao theo chính sách.

## 16. Duy trì kiểm soát trong vòng đời dịch vụ

Schema telemetry thay đổi khi thêm endpoint, SDK, framework, proxy, database driver hoặc service mới. Mỗi thay đổi instrumentation cần review trường được thu thập và chạy lại kiểm thử redaction. Nâng cấp thư viện có thể thay tên attribute hoặc bật thêm auto-instrumentation; không nên giả định policy cũ vẫn bao phủ.

Định kỳ rà soát sample log/trace theo quyền được cấp, data inventory, RBAC, retention, dashboard sharing và kết quả secret scanning. Theo dõi các trường tự do có kích thước lớn, label cardinality cao hoặc giá trị mới chưa có phân loại. Khi phát hiện dữ liệu nhạy cảm, xử lý theo runbook và cập nhật guardrail để ngăn tái diễn.

Service owner chịu trách nhiệm về mục đích quan sát và dữ liệu nghiệp vụ; đội phát triển chịu trách nhiệm schema và log tại nguồn; platform/observability owner quản lý collector, backend, access và retention; security/privacy owner hướng dẫn phân loại và xử lý sự cố dữ liệu. Người nhận bàn giao cần biết dashboard nào an toàn để chia sẻ, nơi nào chứa raw telemetry và cách yêu cầu truy cập có kiểm soát.

Một hệ thống quan sát sẵn sàng cho production phải vừa giúp người trực hiểu lỗi, vừa hạn chế dữ liệu mà họ không cần biết. Khi thu thập tối thiểu, redact đúng lớp, kiểm thử end-to-end và quản trị quyền/lưu giữ, log và trace có thể hỗ trợ điều tra mà không trở thành nơi tập trung bí mật hoặc dữ liệu cá nhân ngoài mục đích.
