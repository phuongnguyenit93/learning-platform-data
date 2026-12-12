# Không lộ stack trace, path và dependency version

Khi ứng dụng gặp lỗi, thông tin kỹ thuật giúp đội phát triển tìm nguyên nhân nhanh hơn. Stack trace, đường dẫn filesystem, tên package và phiên bản dependency thường rất hữu ích trong quá trình điều tra nội bộ. Nhưng nếu trả trực tiếp các chi tiết đó cho người dùng hoặc ghi chúng vào một kênh quan sát không được bảo vệ, ứng dụng có thể tiết lộ cấu trúc hệ thống, vị trí dữ liệu, công nghệ đang dùng và những thành phần có thể tồn tại lỗ hổng đã biết.

Error handling an toàn cần tách thông tin dành cho caller khỏi thông tin phục vụ vận hành. Response công khai chỉ nên chứa mã lỗi ổn định, thông điệp phù hợp và mã tương quan để hỗ trợ. Stack trace và chi tiết kỹ thuật được lưu ở hệ thống nội bộ có kiểm soát truy cập, retention và redaction. Đường dẫn và dependency version chỉ được cung cấp trong ngữ cảnh quản trị hoặc hỗ trợ đã được xác thực khi thực sự cần thiết.

Bài học này thuộc phạm vi kiểm soát dữ liệu đầu ra của ứng dụng. Trọng tâm là không để lộ stack trace, path và dependency version qua API, trang lỗi, header, log, source map, endpoint chẩn đoán hoặc message; đồng thời giữ đủ thông tin nội bộ để điều tra sự cố.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Phân biệt thông tin lỗi công khai với thông tin chẩn đoán nội bộ.
- Thiết kế error response ổn định, không chứa stack trace hoặc chi tiết môi trường.
- Ánh xạ exception nội bộ sang HTTP status và error code phù hợp.
- Bảo vệ đường dẫn filesystem, source path, storage path và query path.
- Giảm rò rỉ dependency version qua header, error page, metadata và endpoint chẩn đoán.
- Ghi stack trace vào log nội bộ với redaction và quyền truy cập phù hợp.
- Dùng correlation ID để nối response với log mà không gửi dữ liệu nhạy cảm.
- Xử lý lỗi trong REST, GraphQL, WebSocket, webhook và tác vụ nền nhất quán.
- Kiểm thử cả response, header, log và artifact production để phát hiện rò rỉ.

## 1. Vì sao stack trace, path và dependency version nhạy cảm?

Một lỗi không được xử lý đúng có thể làm lộ nhiều thông tin ngoài ý muốn.

### 1.1 Stack trace

Stack trace thường chứa:

- Tên class, method, function và module nội bộ.
- Đường dẫn source code và cấu trúc thư mục triển khai.
- Tên package và dependency.
- Framework, runtime hoặc phiên bản thư viện.
- Thứ tự gọi hàm và ranh giới giữa các service.
- Tên query, template hoặc thao tác nội bộ.
- Đôi khi cả giá trị đầu vào, token hoặc dữ liệu nằm trong exception message.

Thông tin này có thể giúp người ngoài hiểu kiến trúc, xác định framework, tìm endpoint hoặc nhận diện phiên bản có lỗ hổng. Stack trace cũng có thể chứa dữ liệu do request tác động nếu exception được tạo từ input.

### 1.2 Đường dẫn filesystem và source path

Các đường dẫn như:

~~~text
D:\apps\customer-portal\releases\2026-12\src\billing\invoice-service.ts
/opt/company/service/current/app/controllers/export.py
/home/build-agent/work/project/node_modules/some-library/index.js
~~~

có thể tiết lộ:

- Hệ điều hành và cách tổ chức filesystem.
- Tên sản phẩm, project, tenant hoặc môi trường.
- User account hoặc tên máy build.
- Vị trí mã nguồn, thư mục triển khai và dependency.
- Storage layout hoặc nơi chứa file người dùng.
- Đường dẫn nội bộ có thể xuất hiện trong cấu hình hoặc log.

Đường dẫn cũng có thể chứa tên người dùng, ID, tên file riêng tư hoặc segment do client cung cấp. Trả path ra response có thể tiết lộ nhiều hơn một thông báo lỗi đơn giản.

### 1.3 Dependency version

Phiên bản framework và thư viện có thể giúp attacker đối chiếu với advisory hoặc CVE công khai. Nguồn rò rỉ thường gặp:

- Header Server hoặc X-Powered-By.
- Trang lỗi mặc định của framework hoặc reverse proxy.
- Exception message có tên package và version.
- HTML comment, asset metadata hoặc debug banner.
- Source map và tên chunk.
- Endpoint health, diagnostics hoặc environment.
- API công khai trả build manifest, package metadata hoặc SBOM không giới hạn.
- Log hoặc trace được chia sẻ với bên ngoài.

Việc lộ một phiên bản không tự động chứng minh hệ thống có thể bị khai thác. Tuy vậy, nó giảm công sức nhận diện công nghệ và giúp attacker thu hẹp hướng tấn công. Mục tiêu là giảm thông tin không cần thiết ở bề mặt công khai, đồng thời giữ inventory đầy đủ trong hệ thống quản lý nội bộ.

## 2. Tách public error response khỏi internal diagnostics

Không dùng một object exception làm response trực tiếp. Exception được tạo cho mục đích kỹ thuật, không phải hợp đồng API.

Một response lỗi công khai nên có cấu trúc nhỏ, ổn định:

~~~json
{
  "error": {
    "code": "request_failed",
    "message": "Không thể hoàn tất yêu cầu.",
    "requestId": "req_01JEV8Q2H5M6"
  }
}
~~~

Các field có thể gồm:

- Code ổn định để client xử lý.
- Message ngắn, không chứa chi tiết nội bộ.
- Request ID hoặc correlation ID để hỗ trợ tra cứu.
- Field validation đã được lọc nếu lỗi là input không hợp lệ và hợp đồng cho phép.

Không đưa vào response mặc định:

- Stack trace.
- Exception class hoặc tên package.
- Absolute path hoặc source file path.
- SQL query, connection string hoặc hostname nội bộ.
- Dependency version hoặc runtime version.
- Environment variables.
- Token, cookie, API key hoặc secret.
- Nội dung request/response đầy đủ.
- Tên bảng, schema hoặc storage key nội bộ.

### 2.1 Public error code và message

Mã lỗi nên phản ánh loại lỗi ở mức hợp đồng, ví dụ:

| Tình huống | HTTP status thường dùng | Public error code |
|---|---:|---|
| Input không hợp lệ | 400 hoặc 422 | invalid_request |
| Chưa xác thực | 401 | authentication_required |
| Không đủ quyền | 403 hoặc 404 theo policy | access_denied |
| Không tìm thấy tài nguyên | 404 | resource_not_found |
| Xung đột trạng thái | 409 | state_conflict |
| Quá giới hạn request | 429 | rate_limited |
| Lỗi không dự kiến | 500 | internal_error |
| Dịch vụ phụ thuộc tạm thời không sẵn sàng | 502, 503 hoặc 504 | dependency_unavailable |

Chọn status theo ngữ nghĩa HTTP và hợp đồng API. Không trả 200 với error object cho lỗi server chỉ để tránh hiển thị lỗi ở client. Không trả 500 cho mọi trường hợp nếu caller cần biết input không hợp lệ hoặc quyền bị từ chối.

Message công khai nên giúp caller hiểu bước tiếp theo mà không tiết lộ nguyên nhân kỹ thuật nhạy cảm. Ví dụ, “Không thể hoàn tất yêu cầu. Vui lòng thử lại sau.” phù hợp với lỗi nội bộ không dự kiến; lỗi validation có thể chỉ ra field và quy tắc hợp lệ nếu điều đó không làm lộ policy nội bộ.

### 2.2 Không echo exception message

Exception message có thể chứa:

- Đường dẫn file không tồn tại.
- Tên bảng hoặc cột.
- Giá trị đầu vào.
- URL dịch vụ phụ thuộc.
- Tên host hoặc port.
- Phiên bản package.
- Nội dung từ hệ thống bên ngoài.

Không dùng trực tiếp err.message làm message response. Hãy ánh xạ loại exception đã biết sang thông điệp công khai do ứng dụng định nghĩa. Exception không được nhận diện phải đi vào lỗi nội bộ chung.

## 3. Centralized exception handler

Ứng dụng nên có một điểm xử lý lỗi tập trung cho từng transport. Handler thực hiện các nhiệm vụ:

1. Nhận exception từ route, middleware hoặc service.
2. Phân loại lỗi đã biết.
3. Xác định HTTP status và public error code.
4. Tạo hoặc lấy correlation ID.
5. Ghi diagnostics nội bộ theo policy.
6. Tạo response DTO công khai.
7. Không trả stack trace hoặc exception object.

Ví dụ Express-style:

~~~ts
app.use((err, req, res, next) => {
  const requestId = req.id ?? createRequestId();

  if (res.headersSent) {
    return next(err);
  }

  const publicError = mapToPublicError(err);

  logger.error({
    requestId,
    error: err,
    route: req.route?.path,
    method: req.method
  }, "Request failed");

  res.status(publicError.status).json({
    error: {
      code: publicError.code,
      message: publicError.message,
      requestId
    }
  });
});
~~~

Đây là ví dụ minh họa. Cần bảo đảm logger không tự serialize request, headers hoặc context chứa secret; error object nội bộ chỉ được ghi vào sink có kiểm soát. Nếu response đã bắt đầu gửi, không cố gửi thêm JSON lỗi vào cùng response; xử lý connection theo framework.

### 3.1 Xử lý lỗi đã biết và lỗi không dự kiến

Có thể định nghĩa các loại lỗi nghiệp vụ có mã ổn định:

- ValidationError.
- AuthenticationError.
- AuthorizationError.
- NotFoundError.
- ConflictError.
- RateLimitError.
- DependencyUnavailableError.

Handler ánh xạ các loại đã biết sang status và message công khai. Với exception bất ngờ, trả internal_error và ghi diagnostics nội bộ.

Không dựa vào việc so sánh chuỗi err.message để quyết định quyền hoặc status. Dùng kiểu lỗi, mã lỗi nội bộ hoặc kết quả rõ ràng từ service.

### 3.2 Không để exception đi qua fallback mặc định

Nhiều framework có trang lỗi development rất chi tiết. Nếu production vô tình bật debug mode hoặc thiếu exception handler, framework có thể trả stack trace, source snippet và environment metadata.

Cần kiểm tra:

- Debug mode tắt trong production.
- Error handler được đăng ký đúng thứ tự.
- Lỗi xảy ra trước router, trong router và sau response đều được xử lý.
- Reverse proxy và API gateway không thay response bằng trang debug.
- Static error page không chứa build path hoặc version.
- Fallback handler không serialize nguyên exception.

## 4. Không lộ đường dẫn filesystem

Đường dẫn thường xuất hiện trong exception từ file API, template engine, archive extractor, image processor, upload/download service và thư viện bên thứ ba.

Ví dụ response nguy hiểm:

~~~json
{
  "error": "ENOENT: no such file or directory, open '/srv/app/releases/42/private/tenant-a/invoice.pdf'"
}
~~~

Response này tiết lộ storage layout, release directory, tenant name và tên file. Thay bằng lỗi công khai:

~~~json
{
  "error": {
    "code": "resource_unavailable",
    "message": "Không thể truy cập tài liệu được yêu cầu.",
    "requestId": "req_01JEV8Q2H5M6"
  }
}
~~~

### 4.1 Không chỉ xóa prefix path bằng replace

Một cách sửa yếu là tìm và xóa một prefix như /srv/app rồi trả phần còn lại. Path có thể có nhiều dạng, separator, symlink, encoding hoặc thông tin nhạy cảm khác. Exception message còn chứa nhiều thành phần ngoài path.

Không cố biến exception kỹ thuật thành message công khai bằng regex. Tạo public message riêng theo error code và giữ nguyên diagnostics ở kênh nội bộ.

### 4.2 Đường dẫn do người dùng cung cấp

Nếu lỗi xảy ra khi xử lý filename hoặc path do client gửi, không echo raw input trong response. Tên file có thể chứa CR/LF, ký tự điều khiển, path traversal payload hoặc dữ liệu cá nhân.

Nếu cần chỉ ra field lỗi, trả tên field đã được cố định trong schema, ví dụ fileName, cùng mã invalid_value. Không trả raw path, absolute path hoặc chuỗi đã canonicalize của server.

### 4.3 Không để lộ path qua nhiều bề mặt

Rà soát các nơi có thể chứa path:

- API error body.
- HTML error page.
- Header hoặc redirect URL.
- Download response và Content-Disposition.
- GraphQL errors/extensions.
- WebSocket error frame.
- Webhook delivery failure.
- Log gửi tới SaaS hoặc đối tác.
- Trace attributes và exception telemetry.
- Admin dashboard, support export và audit record.

Một endpoint có thể an toàn trong response chính nhưng vẫn lộ path trong error detail hoặc telemetry được gửi sang bên ngoài.

## 5. Không lộ dependency version và runtime metadata

Dependency version có thể bị lộ ngoài ý muốn khi framework hoặc middleware tự thêm header, trang lỗi hoặc diagnostics.

### 5.1 HTTP headers

Kiểm tra các header phổ biến:

- Server.
- X-Powered-By.
- X-AspNet-Version hoặc header tương tự của nền tảng.
- Header tùy biến có chứa framework/build version.
- Header proxy hoặc gateway tiết lộ product/version.

Tắt hoặc giảm chi tiết không cần thiết ở cấu hình web server, framework và reverse proxy. Không chỉ sửa application code nếu proxy vẫn thêm header.

Không xóa mọi security header vì chúng không phải version disclosure. Giữ các header bảo vệ như Content-Security-Policy, Strict-Transport-Security, X-Content-Type-Options và Referrer-Policy theo chính sách.

### 5.2 Error page và debug endpoint

Kiểm tra trang lỗi mặc định của:

- Application framework.
- Reverse proxy.
- Web server.
- API gateway.
- Database adapter.
- Message broker dashboard.
- Object storage gateway.

Không để public truy cập các endpoint như environment dump, debug toolbar, runtime diagnostics, actuator environment, package listing hoặc dependency report nếu không có authentication và authorization thích hợp.

Health endpoint công khai chỉ nên trả trạng thái tối thiểu cần cho load balancer. Chi tiết version, build commit, dependency inventory và environment metadata nên ở endpoint vận hành được bảo vệ hoặc hệ thống inventory nội bộ.

### 5.3 Version disclosure không thay thế patch management

Ẩn version không làm dependency hết lỗ hổng. Nếu package có CVE, attacker có thể suy luận version qua hành vi, fingerprint hoặc lỗi dù header đã bị xóa.

Cần đồng thời:

- Duy trì dependency inventory/SBOM nội bộ.
- Theo dõi advisory và CVE.
- Cập nhật dependency theo quy trình.
- Scan artifact và lockfile.
- Loại bỏ package không dùng.
- Kiểm soát transitive dependency.
- Có kiểm thử regression sau khi nâng cấp.

Không dùng security through obscurity làm biện pháp chính. Giảm version disclosure là giảm reconnaissance; patching và cấu hình an toàn mới xử lý nguyên nhân.

## 6. Stack trace nên được lưu ở đâu?

Stack trace có giá trị lớn trong điều tra sự cố, nhưng cần nằm trong hệ thống observability nội bộ.

Các lựa chọn:

- Application log có kiểm soát truy cập.
- Error tracking service riêng.
- Distributed tracing backend.
- Incident management system.
- Secure support bundle được tạo có chủ đích.

Không gửi stack trace mặc định tới client, email thông báo công khai, analytics hoặc message consumer không cần thông tin đó.

### 6.1 Structured logging

Log theo field có cấu trúc giúp lọc và redaction:

~~~json
{
  "timestamp": "2026-12-12T12:00:00Z",
  "level": "error",
  "event": "request_failed",
  "requestId": "req_01JEV8Q2H5M6",
  "route": "/api/invoices/:invoiceId",
  "method": "GET",
  "errorCode": "STORAGE_READ_FAILED",
  "exceptionType": "StorageReadError"
}
~~~

Trong sink nội bộ có thể lưu stack trace đầy đủ theo policy. Ví dụ minh họa response log ở trên không có path hoặc parameter values. Nếu cần path để điều tra, lưu trong field được bảo vệ, redacted và có retention phù hợp.

### 6.2 Redaction trước khi gửi log

Redact các trường có thể chứa:

- Authorization header, cookie và bearer token.
- Password, API key, session ID và reset token.
- Query parameter nhạy cảm.
- Request body hoặc response body.
- Tên file, path hoặc dữ liệu cá nhân.
- Connection string và credential của dependency.

Redaction nên được thực hiện gần nơi tạo log hoặc ở collector có policy rõ. Không dựa vào người đọc log tự bỏ qua dữ liệu nhạy cảm.

### 6.3 Quyền truy cập và retention

Stack trace có thể tiết lộ source path, dependency version và business logic. Bảo vệ log bằng:

- SSO/MFA và role-based access.
- Quyền truy cập theo service/team.
- Audit việc xem hoặc export log.
- Retention phù hợp mục đích điều tra.
- Mã hóa khi truyền và khi lưu.
- Kiểm soát export và chia sẻ support bundle.
- Redaction trước khi gửi tới vendor.
- Quy trình xử lý log chứa secret ngoài ý muốn.

Không giữ diagnostics vô thời hạn chỉ vì storage rẻ. Thời gian lưu cần phù hợp chính sách dữ liệu và điều tra.

## 7. Correlation ID: hỗ trợ điều tra mà không tiết lộ chi tiết

Correlation ID hoặc request ID cho phép caller cung cấp mã tham chiếu khi báo lỗi. Người vận hành dùng mã đó tìm log nội bộ tương ứng.

Response:

~~~json
{
  "error": {
    "code": "internal_error",
    "message": "Đã xảy ra lỗi khi xử lý yêu cầu.",
    "requestId": "req_01JEV8Q2H5M6"
  }
}
~~~

Quy tắc:

- Tạo ID mới ở trusted edge nếu request không có ID hợp lệ.
- Nếu nhận ID từ bên ngoài, validate độ dài và character set.
- Không dùng ID do client gửi làm bằng chứng xác thực hoặc quyền truy cập.
- Propagate ID qua service và message metadata theo contract.
- Không nhúng path, email, token hoặc thông tin cá nhân vào ID.
- Không trả stack trace chỉ vì caller cung cấp request ID.

Correlation ID phải duy nhất đủ cho mục đích tra cứu nhưng không cần mang dữ liệu nghiệp vụ. Không cho phép CR/LF hoặc ký tự điều khiển để tránh log forging.

## 8. Error handling ở các transport khác nhau

Không chỉ REST API mới có thể lộ diagnostics.

### 8.1 HTML server-rendered page

Trang lỗi production nên hiển thị thông báo chung, mã hỗ trợ và đường dẫn điều hướng phù hợp. Không render exception message hoặc template debug page.

Không đưa stack trace vào HTML comment, hidden element hoặc JavaScript state. Người dùng có thể xem source và DOM.

### 8.2 GraphQL

GraphQL thường có trường errors và có thể có extensions. Không trả exception object, stacktrace hoặc debug extension trong production.

Public error có thể gồm message chung, code ổn định và request ID. Chi tiết resolver, SQL hoặc path chỉ nằm trong log nội bộ.

Kiểm tra cả partial data response: một field resolver thất bại có thể trả errors cùng data. Không để extension vô tình chứa dependency version hoặc stack trace.

### 8.3 WebSocket và server-sent events

Error frame cần có schema rõ và chỉ chứa code/message/request ID. Không gửi raw exception hoặc stack trace qua socket.

Không để client yêu cầu debug mode bằng query parameter hoặc message field. Debug channel, nếu cần, phải được xác thực và phân quyền riêng.

### 8.4 Webhook và message queue

Khi gửi lỗi cho consumer hoặc đối tác, chỉ đưa thông tin họ cần để retry hoặc xử lý. Không gửi stack trace, path nội bộ, connection string hoặc dependency version trong payload lỗi.

Với dead-letter queue, diagnostics có thể được giữ ở metadata nội bộ có quyền truy cập. Payload gốc có thể chứa dữ liệu nhạy cảm; áp dụng retention, encryption và redaction theo policy.

### 8.5 Background job

Job failure thường được hiển thị trên dashboard vận hành. Dashboard cần authentication, authorization và audit. Không đưa stack trace vào notification gửi tới end user hoặc email công khai.

Nếu user cần biết export thất bại, trả trạng thái chung và request/job ID. Người vận hành tra chi tiết trong hệ thống nội bộ.

## 9. Source map, debug artifact và build metadata

Source map giúp error monitoring ánh xạ stack trace minified về source code. Nếu công khai không kiểm soát, chúng có thể tiết lộ source path, tên file, code nội bộ và dependency structure.

- Không phát hành source map công khai nếu không cần.
- Upload source map tới error monitoring riêng với quyền truy cập hạn chế.
- Không để public URL truy cập file .map ngoài policy.
- Kiểm tra sourceMappingURL trong bundle.
- Loại bỏ sourceRoot hoặc metadata chứa đường dẫn build agent nếu không cần.
- Không đưa secret hoặc environment variable vào source map.
- Kiểm tra artifact production, không chỉ source repository.

Build metadata như commit hash, build timestamp hoặc release ID có thể hữu ích cho vận hành. Chỉ công khai phần cần thiết và không kèm package inventory hoặc path. Endpoint chi tiết phải được bảo vệ.

## 10. Dependency inventory và SBOM

Đội vận hành cần biết chính xác dependency nào đang chạy để đánh giá lỗ hổng. Việc giữ inventory nội bộ là cần thiết, nhưng không có nghĩa phải công khai toàn bộ danh sách.

Thực hành phù hợp:

- Tạo SBOM từ artifact hoặc build process.
- Lưu SBOM trong artifact repository có kiểm soát truy cập.
- Theo dõi dependency direct và transitive.
- Liên kết version với release/deployment.
- Quét advisory và CVE.
- Quản lý thời hạn hỗ trợ của runtime và framework.
- Không cung cấp public endpoint trả package list hoặc lockfile.
- Cấp quyền cho security/operations theo nhiệm vụ.

Nếu một khách hàng cần SBOM theo hợp đồng hoặc quy định, cung cấp qua kênh có xác thực và đúng phạm vi sản phẩm. Không biến việc giảm version disclosure thành cản trở minh bạch hoặc compliance.

## 11. Error detail có thể tạo information oracle

Ngay cả khi không trả stack trace, response khác nhau quá chi tiết cũng có thể giúp attacker suy luận trạng thái nội bộ.

Ví dụ:

- Một ID trả “file không tồn tại”, ID khác trả “file tồn tại nhưng không có quyền”.
- Một endpoint phân biệt rõ database timeout, table missing và connection refused.
- Message tiết lộ tên tenant, account hoặc service phụ thuộc.
- Response cho biết một package hoặc feature đang được cài đặt.

Không phải mọi khác biệt đều cần che giấu. Hãy đánh giá thông tin đó có cho phép enumeration, nhận diện tài nguyên hoặc suy luận trạng thái bảo mật không.

Với tài nguyên nhạy cảm, có thể trả 404 cho cả không tồn tại và không được phép để giảm khả năng dò ID. Với lỗi validation thông thường, message rõ ràng có thể cần thiết cho UX. Policy phải nhất quán và dựa trên threat model.

Không làm mọi lỗi thành “Internal Server Error”; hãy cung cấp đủ ngữ nghĩa công khai mà không tiết lộ chi tiết implementation.

## 12. Ví dụ thiết kế error mapping

Một lớp mapper có thể phân loại lỗi nội bộ:

~~~ts
type PublicError = {
  status: number;
  code: string;
  message: string;
};

function mapToPublicError(err: unknown): PublicError {
  if (err instanceof ValidationError) {
    return {
      status: 400,
      code: "invalid_request",
      message: "Dữ liệu yêu cầu không hợp lệ."
    };
  }

  if (err instanceof NotFoundError) {
    return {
      status: 404,
      code: "resource_not_found",
      message: "Không tìm thấy tài nguyên."
    };
  }

  if (err instanceof AuthorizationError) {
    return {
      status: 403,
      code: "access_denied",
      message: "Bạn không có quyền thực hiện thao tác này."
    };
  }

  if (err instanceof DependencyUnavailableError) {
    return {
      status: 503,
      code: "dependency_unavailable",
      message: "Dịch vụ tạm thời không sẵn sàng."
    };
  }

  return {
    status: 500,
    code: "internal_error",
    message: "Đã xảy ra lỗi khi xử lý yêu cầu."
  };
}
~~~

Mapper không đưa err.message vào response. Handler có thể log exception đầy đủ ở sink nội bộ sau redaction, rồi trả public error cùng request ID.

Nếu lỗi chứa dữ liệu nhạy cảm hoặc path, không đưa nguyên object sang log SaaS trước khi áp dụng policy. Tạo log event riêng với field được chọn, hoặc dùng serializer/logger có redaction đã kiểm thử.

## 13. Kiểm thử không rò rỉ diagnostics

Kiểm thử cần kiểm tra nhiều bề mặt, không chỉ JSON body.

### 13.1 Response body

Dùng fixture gây lỗi có stack trace giả, path giả và dependency version giả. Assert các chuỗi đó không xuất hiện trong:

- JSON response.
- HTML response.
- GraphQL errors/extensions.
- WebSocket error frame.
- Webhook failure payload.
- Job status API.

Ví dụ assertion:

~~~ts
expect(response.body.error).toMatchObject({
  code: "internal_error",
  requestId: expect.any(String)
});

const serialized = JSON.stringify(response.body);
expect(serialized).not.toContain("node_modules");
expect(serialized).not.toContain("C:\\");
expect(serialized).not.toContain("at Object.");
expect(serialized).not.toContain("version");
~~~

Các chuỗi kiểm thử nên là sentinel riêng, không dùng secret thật. Không chỉ tìm một cụm từ cố định; cần test nhiều dạng path và stack format.

### 13.2 HTTP headers và trang lỗi

Kiểm tra:

- Không có Server/X-Powered-By chứa version chi tiết ngoài policy.
- Error page không chứa framework debug banner.
- Không có stack trace trong HTML source hoặc comment.
- Header bảo mật cần thiết vẫn tồn tại.
- Proxy/gateway không thêm trang lỗi mặc định có version.
- Content-Type và status code đúng.

### 13.3 Internal logs

Kiểm tra ngược lại: diagnostics cần thiết phải được ghi ở sink nội bộ đã cấu hình, gắn request ID và có quyền truy cập.

- Stack trace được ghi cho lỗi nội bộ theo policy.
- Token/cookie/password không xuất hiện.
- Path nhạy cảm được redacted hoặc bảo vệ.
- Query parameter nhạy cảm không bị log.
- Log event có error code, service và timestamp.
- Correlation ID nối được response với trace.
- Không có CR/LF làm giả dòng log.

Không test bằng cách yêu cầu production trả stack trace. Dùng môi trường test và sentinel data.

### 13.4 Build và dependency disclosure

- Scan public asset để tìm source map.
- Kiểm tra sourceMappingURL và sourceRoot.
- Kiểm tra public endpoint không trả package.json, lockfile hoặc SBOM nội bộ.
- Kiểm tra header của application server và reverse proxy.
- Kiểm tra debug/diagnostic endpoint cần authentication.
- Xác nhận dependency inventory vẫn được lưu nội bộ.
- Kiểm tra lỗi từ dependency không làm lộ version trong response.

## 14. Các lỗi triển khai thường gặp

- **Trả err.message trực tiếp:** exception có thể chứa path, SQL, host hoặc version.
- **Trả stack trace chỉ trong môi trường staging:** staging vẫn có thể truy cập từ bên ngoài hoặc dùng dữ liệu thật.
- **Chỉ tắt debug banner:** handler khác vẫn có thể trả exception.
- **Xóa một path prefix bằng regex:** bỏ sót dạng path khác và thông tin nhạy cảm ngoài path.
- **Ẩn Server header nhưng giữ X-Powered-By:** version vẫn có thể lộ qua header khác.
- **Chỉ kiểm tra API JSON:** HTML, GraphQL, WebSocket và job status vẫn có thể lộ.
- **Log toàn bộ request/response:** token, cookie và dữ liệu cá nhân có thể xuất hiện.
- **Gửi stack trace tới error SaaS không redaction:** mở rộng người nhận diagnostics ngoài dự kiến.
- **Public source map:** lộ source path và mã nội bộ.
- **Công khai SBOM hoặc lockfile không kiểm soát:** giúp fingerprint dependency.
- **Xóa hết diagnostics:** làm sự cố khó điều tra và kéo dài thời gian khắc phục.
- **Dùng response chung cho mọi lỗi:** có thể che mất status và ngữ nghĩa cần thiết cho client.
- **Tin rằng ẩn version thay cho patching:** dependency vẫn có thể tồn tại lỗ hổng.
- **Cho client bật debug bằng query/header:** tạo cơ chế tự mở rộng disclosure.

## 15. Checklist trước khi phát hành

- [ ] Production debug mode đã tắt.
- [ ] Có centralized exception handler cho mọi request path.
- [ ] Public response dùng error DTO và code ổn định.
- [ ] Không trả stack trace, exception object hoặc raw exception message.
- [ ] Không trả absolute filesystem path, source path hoặc storage path.
- [ ] Không echo raw user path/filename trong error response.
- [ ] Không trả SQL, connection string, hostname hoặc environment variable.
- [ ] Không lộ dependency/runtime version qua header hoặc error page ngoài policy.
- [ ] Server, proxy và gateway đã được kiểm tra header disclosure.
- [ ] Debug, environment, diagnostics và package endpoint được bảo vệ.
- [ ] Source map và build metadata được quản lý theo access policy.
- [ ] SBOM/dependency inventory được giữ nội bộ và vẫn có thể truy cập cho security/operations.
- [ ] Internal logs có stack trace cần thiết nhưng áp dụng redaction.
- [ ] Log/trace không chứa token, cookie, password hoặc request body nhạy cảm.
- [ ] Correlation ID được validate và propagate an toàn.
- [ ] REST, GraphQL, WebSocket, webhook và background job dùng error policy phù hợp.
- [ ] Cache và error page không làm lộ response của người dùng khác.
- [ ] Có test sentinel cho stack trace, path và dependency version.
- [ ] Có test header, HTML source, source map và diagnostic endpoint.
- [ ] Có kiểm soát access, audit và retention cho log/error tracking.
- [ ] Dependency được patch theo inventory; không dựa vào che giấu version.

## Kết luận

Stack trace, path và dependency version cần thiết cho vận hành nhưng không nên tự động xuất hiện trong response công khai. Hãy ánh xạ exception sang error code/message ổn định, trả correlation ID và giữ diagnostics ở log hoặc tracing nội bộ có redaction, access control và retention. Kiểm tra cả header, error page, GraphQL, WebSocket, webhook, source map, build metadata và endpoint chẩn đoán. Giảm version disclosure giúp hạn chế reconnaissance, nhưng không thay thế inventory, vulnerability scanning và patching. Mục tiêu là caller nhận đủ thông tin để xử lý yêu cầu, còn đội vận hành có đủ bằng chứng để điều tra mà không làm lộ cấu trúc hệ thống.
