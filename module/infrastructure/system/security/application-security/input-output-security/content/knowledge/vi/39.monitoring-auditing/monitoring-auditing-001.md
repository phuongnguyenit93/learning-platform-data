# Ghi validation failure theo loại và endpoint

Validation failure là một tín hiệu quan trọng về chất lượng dữ liệu, trải nghiệm API và an toàn ứng dụng. Khi một request không đáp ứng hợp đồng đầu vào, ứng dụng cần từ chối có kiểm soát và ghi nhận đủ thông tin để đội vận hành biết lỗi xảy ra ở endpoint nào, thuộc nhóm quy tắc nào, có xu hướng tăng hay không và có cần điều tra hay không.

Nếu log chỉ ghi một câu chung như “request invalid”, đội vận hành khó phân biệt client gửi sai định dạng, frontend có regression, tích hợp đối tác bị lệch schema hay một nguồn đang dò tìm endpoint. Ngược lại, nếu ghi nguyên request body, rejected value, token hoặc toàn bộ header, log có thể làm lộ dữ liệu nhạy cảm và tạo thêm nguy cơ log injection. Nếu dùng raw URL hoặc field value làm metric label, hệ thống monitoring có thể gặp cardinality bùng nổ.

Thiết kế phù hợp là ghi validation failure theo một taxonomy ổn định, gắn với HTTP method và route template đã chuẩn hóa, dùng error code có kiểm soát, lưu metadata tối thiểu và redact dữ liệu nhạy cảm. Log, metric và audit event phục vụ các mục đích khác nhau nên không nên dùng chung một schema tùy tiện. Bài học này trình bày cách phân loại, ghi nhận, tổng hợp, cảnh báo và kiểm thử validation failure mà vẫn bảo vệ dữ liệu người dùng.

## 1. Vì sao cần ghi theo loại và endpoint?

Một validation failure riêng lẻ thường không phải sự cố bảo mật. Người dùng có thể nhập thiếu field, gửi sai kiểu dữ liệu hoặc dùng phiên bản client cũ. Giá trị của monitoring đến từ việc nhìn thấy xu hướng và ngữ cảnh.

Ví dụ, cùng một tỷ lệ lỗi tăng có thể mang ý nghĩa khác nhau:

- Endpoint tạo tài khoản tăng lỗi email format sau khi frontend vừa phát hành: có thể là regression giao diện.
- Endpoint webhook của đối tác tăng lỗi schema sau khi đối tác thay đổi payload: có thể là contract drift.
- Endpoint upload tăng lỗi file size: có thể là thay đổi hành vi người dùng hoặc giới hạn chưa phù hợp.
- Endpoint tìm kiếm nhận nhiều lỗi pattern từ một nguồn: có thể là client lỗi, bot hoặc hoạt động dò quét.
- Endpoint admin nhận lỗi enum bất thường từ tài khoản có quyền cao: có thể cần kiểm tra thay đổi cấu hình hoặc client.

Một log chỉ ghi “validation failed” không đủ phân biệt các trường hợp này. Một log chứa toàn bộ payload lại tạo rủi ro riêng và không giúp tổng hợp tốt.

Ghi theo loại và endpoint giúp:

- Xác định endpoint nào có tỷ lệ lỗi cao.
- Tìm constraint hoặc error code thường xuyên bị vi phạm.
- So sánh trước và sau deployment.
- Phát hiện schema drift giữa client và server.
- Ưu tiên sửa lỗi UX hoặc tích hợp.
- Nhận diện pattern bất thường có thể liên quan tới abuse.
- Giữ được bằng chứng vận hành mà không cần lưu payload nhạy cảm.

## 2. Phân biệt validation failure với các loại lỗi khác

Không nên gộp mọi request thất bại thành validation failure. Mỗi nhóm có ý nghĩa, chủ sở hữu và cách phản hồi khác nhau.

| Nhóm | Ví dụ | Nơi ghi nhận phù hợp |
|---|---|---|
| Transport/protocol error | Body quá lớn, framing sai, timeout khi nhận body | HTTP server/proxy telemetry |
| Parse/deserialization error | JSON malformed, kiểu token không phù hợp | API request error log |
| Syntax validation failure | Thiếu field bắt buộc, sai pattern, vượt max length | Validation event |
| Semantic validation failure | Mã tham chiếu không tồn tại, trạng thái không cho phép | Domain/service event |
| Authorization failure | Caller không có quyền thao tác | Security event |
| Conflict/state failure | Version cũ, duplicate resource | Application/domain event |
| Internal failure | Validator lỗi, provider exception, bug code | Application error/exception log |

Ví dụ JSON sai cú pháp có thể bị từ chối trước khi Bean Validation được gọi. Một field đúng pattern nhưng không tồn tại trong database là lỗi ngữ nghĩa. Một người dùng không có quyền chọn tài khoản khác là authorization failure. Các nhóm này không nên bị gắn nhãn chung là “constraint violation”.

Phân loại đúng giúp dashboard và alert không tạo ra kết luận sai. Nếu mọi HTTP 400 đều được tính là validation failure, malformed body, unsupported content type và lỗi business contract có thể bị trộn lẫn.

## 3. Thiết kế taxonomy validation failure ổn định

Taxonomy là tập mã và nhóm lỗi được quản lý như một phần của API/application contract. Nên chọn các nhóm đủ ổn định để so sánh qua nhiều phiên bản.

Ví dụ nhóm:

| Nhóm | Mã gợi ý | Ý nghĩa |
|---|---|---|
| Required | REQUIRED | Giá trị bắt buộc bị thiếu hoặc null |
| Empty/blank | EMPTY | Chuỗi hoặc collection rỗng khi không được phép |
| Type | TYPE_MISMATCH | Giá trị không đúng kiểu mong đợi |
| Format | FORMAT | Không khớp cú pháp hoặc pattern |
| Length | LENGTH | Vượt giới hạn độ dài hoặc kích thước |
| Range | RANGE | Giá trị nằm ngoài khoảng cho phép |
| Collection | COLLECTION_SIZE | Số phần tử không đáp ứng giới hạn |
| Unknown field | UNKNOWN_FIELD | Có field ngoài schema được chấp nhận |
| Enum | UNSUPPORTED_VALUE | Giá trị không nằm trong tập được phép |
| Nested object | NESTED_INVALID | Một phần tử hoặc object con không hợp lệ |
| Cross-field | FIELD_COMBINATION | Nhiều field không thỏa quy tắc cấu trúc kết hợp |
| Semantic | DOMAIN_RULE | Giá trị đúng cú pháp nhưng không hợp lệ theo nghiệp vụ |

Mã cần có định nghĩa rõ và không thay đổi ý nghĩa giữa các release. Không tạo mã mới cho từng giá trị người dùng gửi. Ví dụ, không sinh error code riêng cho mỗi username sai; dùng FORMAT hoặc một mã constraint ổn định.

Có thể giữ thêm constraint identifier nội bộ như NotBlank, Size hoặc Pattern để hỗ trợ developer, nhưng API error code công khai nên ổn định và không phụ thuộc tên class/provider nếu không có cam kết tương thích.

### Tránh taxonomy quá chi tiết hoặc quá chung

Taxonomy quá chung chỉ có một mã INVALID_INPUT sẽ không giúp phân tích. Taxonomy quá chi tiết có thể tạo hàng nghìn mã khó quản lý và khiến dashboard không ổn định.

Một nguyên tắc thực tế:

- Nhóm theo nguyên nhân có hành động khắc phục khác nhau.
- Tách syntax khỏi semantic và authorization.
- Dùng code ổn định, có owner và tài liệu.
- Giữ tên constraint/provider ở field phụ nếu hữu ích.
- Không nhúng raw value, user ID hoặc URL vào error code.
- Có versioning hoặc quy trình deprecation khi thay đổi taxonomy.

## 4. Ghi endpoint bằng route template

Endpoint cần được ghi theo route template hoặc operation ID đã chuẩn hóa, không dùng raw request URL làm nhãn chính.

Ví dụ:

| Không nên dùng | Nên dùng |
|---|---|
| /users/928374/profile | /users/{userId}/profile |
| /orders/ORD-9281/items/17 | /orders/{orderId}/items/{itemId} |
| /search?q=alice&token=... | /search |
| /files/private-name-2026.pdf | /files/{fileId} |
| Raw URL do client gửi | Route template do router xác định |

Raw URL có thể chứa ID, email, token, search term hoặc dữ liệu cá nhân. Nó cũng tạo metric cardinality cao vì mỗi giá trị path/query khác nhau có thể trở thành một nhãn riêng.

Nên ghi:

- HTTP method đã chuẩn hóa.
- Route template hoặc operation ID.
- Service name và environment từ deployment configuration.
- API version nếu có.
- Client/application version nếu đã xác minh và cần thiết.
- Tenant tier hoặc client class nếu có tập giá trị hữu hạn, được kiểm soát.

Không dùng header do client tự gửi để ghi đè route template hoặc service identity. Route nên được lấy từ router sau khi request đã match. Nếu request không match route, dùng một mã route cố định như unmatched thay vì lưu raw path vào metric label.

## 5. Structured event cho validation failure

Dùng structured logging để mỗi validation failure trở thành một event có field riêng. Tránh ghép chuỗi message bằng cách nối dữ liệu request.

Ví dụ event:

~~~json
{
  "timestamp": "2026-12-12T12:00:00Z",
  "level": "info",
  "event": "request.validation_failed",
  "service": "account-api",
  "environment": "production",
  "http_method": "POST",
  "route": "/accounts",
  "api_version": "v2",
  "failure_category": "FORMAT",
  "error_code": "USERNAME_FORMAT",
  "constraint": "Pattern",
  "field_path": "username",
  "request_id": "req-8f3a",
  "client_type": "web"
}
~~~

Đây là schema minh họa. Các field như service, environment, route, timestamp và request ID cần đến từ nguồn server/proxy đáng tin cậy. Không để request body tự khai báo level, event name hoặc route.

Một event có thể chứa nhiều violation. Có hai cách phổ biến:

- Một event cho mỗi request, chứa danh sách violation đã giới hạn.
- Một event cho mỗi violation, gắn cùng request ID và tổng số violation.

Cách thứ nhất giảm event volume nhưng cần giới hạn số item trong danh sách. Cách thứ hai dễ tổng hợp từng loại nhưng có thể tăng volume đáng kể. Chọn theo mục đích và đặt giới hạn để request có hàng nghìn field lỗi không tạo hàng nghìn log record.

## 6. Field path và constraint identifier

Field path giúp biết phần nào của request DTO không hợp lệ. Dùng property path do Bean Validation hoặc framework tạo, sau đó chuẩn hóa theo schema API.

Ví dụ:

- username
- contact.email
- addresses[].postalCode
- items[].quantity

Tránh ghi index cụ thể vào metric label nếu array index có thể thay đổi không giới hạn. Trong log có thể giữ index giới hạn hoặc field path template, nhưng metric nên dùng path đã chuẩn hóa như items[].quantity.

Constraint identifier có thể ghi NotBlank, Size, Pattern, Positive hoặc mã custom nội bộ. Tuy nhiên:

- Không lấy message tự do làm label.
- Không đưa rejected value vào field path.
- Không ghi class name nội bộ nếu nó tiết lộ implementation không cần thiết.
- Map constraint sang taxonomy ổn định trước khi phát event.
- Với custom validator, yêu cầu error code rõ ràng thay vì suy ra từ message.

Thông báo validation có thể được dịch theo locale và thay đổi wording; nó không phải định danh tốt để nhóm metric. Dùng error code ổn định, message chỉ để hỗ trợ người đọc hoặc trả API response.

## 7. Không ghi rejected value mặc định

Rejected value có thể chứa password, OTP, access token, email, số điện thoại, dữ liệu thanh toán, nội dung cá nhân hoặc chuỗi được tạo để log forging. Ghi toàn bộ giá trị làm tăng rủi ro privacy và log injection.

Thông tin thường đủ cho monitoring:

- Loại validation failure.
- Field path đã chuẩn hóa.
- Endpoint template và method.
- Tổng số violation.
- Kích thước đầu vào theo bucket.
- Client version hoặc integration ID đã xác minh nếu cần.
- Request/correlation ID.
- Kết quả xử lý và status code.

Nếu cần biết đặc tính dữ liệu, dùng metadata không nhạy cảm như length bucket hoặc loại ký tự theo enum. Ví dụ ghi length_bucket=32_to_64 thay vì ghi chuỗi người dùng nhập.

Không hash mọi rejected value rồi lưu như giải pháp mặc định. Hash giá trị có thể vẫn tạo dữ liệu liên kết người dùng, cho phép dò từ điển với input phổ biến và tăng cardinality. Chỉ dùng fingerprint khi có mục đích rõ, secret keyed hash phù hợp và retention được duyệt.

### Redaction phải theo field, không chỉ theo tên message

Một logger có thể tự động redaction các field password hoặc token, nhưng nested object và tên field thay đổi có thể làm lọt dữ liệu. Thiết kế event validation nên chỉ chọn field allowlist ngay từ đầu. Redaction là lớp bảo vệ bổ sung, không phải lý do để log toàn bộ request.

## 8. Phân biệt log, metric và audit event

Ba loại dữ liệu này có mục đích khác nhau:

| Loại | Mục tiêu | Nội dung phù hợp |
|---|---|---|
| Log event | Điều tra một request hoặc sự kiện cụ thể | Request ID, route, failure code, field path đã chuẩn hóa |
| Metric | Theo dõi xu hướng và alert | Counter theo route, method, category, code |
| Audit event | Bằng chứng cho hành động có ý nghĩa kiểm toán | Actor đã xác thực, action, target, outcome, timestamp, correlation |

Không biến mọi validation failure thành audit event. Một request sai cú pháp thông thường có thể không phải hành động cần lưu vào audit trail lâu dài. Audit event nên dành cho hành động có ý nghĩa như thay đổi quyền, cập nhật cấu hình, thao tác dữ liệu quan trọng hoặc sự kiện bảo mật cần truy vết theo chính sách.

Metric không nên chứa request ID, user ID, raw field value hoặc raw URL. Những giá trị đó có cardinality rất cao. Log event có thể có request ID để điều tra, còn metric chỉ dùng các dimension có tập giá trị hữu hạn.

Nếu cần điều tra theo actor, dùng identifier đã xác thực trong log với quyền truy cập và retention phù hợp; tránh đưa actor ID thành metric label.

## 9. Metric theo endpoint và loại failure

Một metric counter có thể có tên như validation_failures_total. Labels nên có tập giá trị được kiểm soát:

~~~text
validation_failures_total{
  service="account-api",
  method="POST",
  route="/accounts",
  category="FORMAT",
  code="USERNAME_FORMAT"
}
~~~

Không thêm labels như username, email, request_id, raw_url, rejected_value hoặc query_string. Các giá trị này có thể khác nhau trên mỗi request, tạo hàng triệu time series và làm monitoring backend tốn bộ nhớ, chi phí và thời gian truy vấn.

Dimensions thường hữu ích:

- service: tên service cố định.
- environment: dev/staging/production theo cấu hình.
- method: GET/POST/PUT/PATCH/DELETE và tập method hỗ trợ.
- route: route template hoặc operation ID.
- category: enum validation category.
- code: danh sách error code đã đăng ký.
- client_type: tập client đã kiểm soát nếu cần.

Nếu số route hoặc code lớn, cần giới hạn số combination và chọn dimensions quan trọng nhất. Không thêm label chỉ vì có thể lấy được field đó.

### Counter, rate và ratio

Counter tích lũy tổng số failure. Để so sánh endpoint có lưu lượng khác nhau, cần thêm request count hoặc validation attempts:

- Failure count: số validation failure.
- Request count: số request được xử lý.
- Failure ratio: failures / requests, với cùng định nghĩa và cửa sổ thời gian.
- Unique affected clients: đo bằng hệ thống phân tích riêng có kiểm soát, không nhất thiết là metric label.
- p95/p99 processing time: xem validation có làm tăng latency hay không.

Một endpoint có 100 failure trong 1 triệu request khác với endpoint có 100 failure trong 200 request. Chỉ nhìn count có thể dẫn tới ưu tiên sai.

## 10. Endpoint không match và lỗi trước router

Một request không match route có thể bị từ chối trước khi controller hoặc Bean Validation chạy. Không ghi nó như một validation failure của DTO.

Có thể ghi event riêng:

- route_not_found
- unsupported_method
- unsupported_media_type
- request_body_too_large
- malformed_request
- deserialization_failed

Những event này có thể được tổng hợp theo method, service và một nhóm route unmatched. Không dùng raw path làm metric label. Nếu cần điều tra path cụ thể, lưu ở log đã redacted, giới hạn độ dài và escape theo định dạng đích.

Tương tự, request bị từ chối ở WAF hoặc reverse proxy có thể không đi tới application logger. Cần thống nhất taxonomy ở edge và application để tránh đếm trùng hoặc hiểu nhầm rằng ứng dụng đã xử lý request.

## 11. Phân biệt lỗi người dùng với dấu hiệu abuse

Một validation failure không đồng nghĩa với tấn công. Người dùng có thể nhập sai, client có thể cũ hoặc tài liệu API không rõ. Không nên gắn severity cao cho mọi request invalid.

Cách phân loại gợi ý:

| Tình huống | Diễn giải ban đầu | Hành động |
|---|---|---|
| Một vài lỗi Required/Format trên form | Hành vi bình thường | Metric và log mức thông tin |
| Tăng đột ngột sau deployment | Có thể là regression | So sánh phiên bản và rollback/fix nếu cần |
| Một integration có lỗi schema đồng loạt | Có thể contract drift | Liên hệ owner tích hợp qua quy trình phù hợp |
| Nhiều lỗi lặp từ cùng credential/IP đã xác minh | Có thể automation hoặc abuse | Correlate với rate limit và auth events |
| Pattern bất thường trên nhiều endpoint | Có thể probing | Điều tra cùng WAF/security telemetry |
| Validation failure trên endpoint nhạy cảm kết hợp auth failure | Có thể dò tìm | Tăng giám sát, không kết luận chỉ từ một event |

Dùng nhiều tín hiệu kết hợp: tần suất, endpoint, actor đã xác thực, nguồn mạng đã xác minh, loại lỗi, trạng thái authentication, rate limit và lịch sử hành vi. Một chuỗi ký tự lạ đơn lẻ không đủ kết luận có tấn công.

Không lưu hoặc chia sẻ IP/actor ngoài mục đích và chính sách privacy của tổ chức. Có thể dùng bucket hoặc pseudonymous identifier trong phân tích nếu mục đích yêu cầu.

## 12. Severity và mức độ quan trọng

Severity nên phản ánh tác động và nhu cầu hành động, không chỉ việc validation thất bại.

Một cách phân loại:

- INFO: lỗi input thông thường, được dự kiến trong API.
- WARN: tỷ lệ lỗi tăng, client integration drift hoặc pattern bất thường cần xem xét.
- ERROR: lỗi nội bộ trong validator/provider, không phải giá trị client sai.
- SECURITY: sự kiện có tương quan với tín hiệu abuse hoặc policy violation đã được đánh giá.

Không ghi validation failure thông thường ở ERROR nếu điều đó tạo cảnh báo giả và làm chìm lỗi hệ thống thật. Không dùng severity do client gửi hoặc suy ra từ nội dung field.

Tách failure event khỏi validator exception. Nếu provider ném exception vì bug hoặc dependency hỏng, đó là internal error và cần alert riêng. Nếu provider trả ConstraintViolation theo contract, đó là client/input validation outcome.

## 13. Correlation và trace context

Request ID và trace ID giúp liên kết validation failure với gateway, application log, downstream service và response. Chúng nên được tạo hoặc xác minh ở trusted boundary.

Các nguyên tắc:

- Tạo request ID nếu chưa có giá trị tin cậy.
- Nếu nhận correlation ID từ gateway, chỉ tin khi request đến từ gateway được xác thực.
- Không cho client tùy ý đặt trace ID rồi dùng làm bằng chứng actor.
- Không dùng request ID làm metric label.
- Truyền trace context qua service theo chuẩn đã chọn.
- Tránh ghi full URL hoặc query chứa credential vào span attribute.
- Giới hạn số violation/event được gắn vào một trace.

Correlation giúp điều tra mà không cần sao chép toàn bộ payload vào mọi service. Mỗi tầng chỉ nên ghi dữ liệu cần thiết cho trách nhiệm của mình.

## 14. Tích hợp Bean Validation trong Java

Trong ứng dụng Java dùng Jakarta Bean Validation, controller hoặc framework có thể nhận tập lỗi từ BindingResult hoặc exception tương ứng. Adapter logging nên chuyển lỗi provider thành taxonomy của ứng dụng.

Ví dụ pseudocode Spring MVC:

~~~java
@PostMapping("/accounts")
public ResponseEntity<?> create(
        @Valid @RequestBody CreateAccountRequest request) {
    accountService.create(request);
    return ResponseEntity.accepted().build();
}

@ExceptionHandler(MethodArgumentNotValidException.class)
ResponseEntity<ProblemDetail> handleValidation(
        MethodArgumentNotValidException exception,
        HttpServletRequest request) {

    List<ValidationFailure> failures =
        mapToSafeFailures(exception.getBindingResult());

    validationLogger.record(
        routeTemplate(request),
        request.getMethod(),
        failures
    );

    return validationProblem(failures);
}
~~~

Đây là pseudocode cần điều chỉnh theo phiên bản Spring và error contract. Điểm quan trọng là map lỗi sang cấu trúc an toàn trước khi log. Không truyền toàn bộ BindingResult hoặc rejected value object vào logger mà không kiểm soát.

Một model log có thể gồm:

~~~java
record ValidationFailure(
    String category,
    String code,
    String fieldPath,
    String constraint
) {}
~~~

Mapper nên dùng allowlist cho category/code, chuẩn hóa field path và bỏ rejected value. Với nested path hoặc index, chuyển sang dạng template nếu dùng cho metric.

### Tách log khỏi response mapper

API response và internal log không nhất thiết chứa cùng thông tin. Response có thể cần message thân thiện và field path; log có thể cần deployment version, request ID và route template. Tạo hai mapper riêng từ cùng tập violation đã chuẩn hóa để tránh vô tình trả metadata nội bộ cho client.

## 15. Không log message làm định danh

Message mặc định của provider có thể thay đổi theo phiên bản, locale hoặc cấu hình. Message cũng có thể chứa thông tin về constraint và field, nhưng không phải mã ổn định để tổng hợp.

Không nên nhóm dashboard bằng:

- Toàn bộ message string.
- Rejected value.
- Exception message tự do.
- Class name nội bộ.
- Regex pattern đầy đủ.
- Raw property path có index tùy ý.

Nên nhóm bằng category và error code đã đăng ký. Có thể giữ provider constraint name như một dimension giới hạn hoặc field log phụ để developer tìm nguyên nhân, nhưng cần kiểm soát version và cardinality.

## 16. Alert theo baseline và tỷ lệ

Alert tốt phát hiện thay đổi đáng kể thay vì báo động cho mọi lỗi validation.

Các tín hiệu:

- Failure ratio vượt baseline theo endpoint.
- Một category tăng nhanh so với cửa sổ trước.
- Một client version có tỷ lệ failure khác thường.
- Endpoint quan trọng có nhiều lỗi hơn mức bình thường.
- Nhiều route cùng tăng lỗi sau một deployment.
- Validation failures đi kèm authentication failures hoặc rate-limit events.

Alert nên có:

- Service, environment, method và route template.
- Category/code chính.
- Failure count và request count trong cửa sổ.
- Baseline hoặc so sánh với kỳ trước.
- Deployment version gần nhất.
- Link tới dashboard/log query dùng dimensions an toàn.
- Hướng dẫn owner và bước triage.

Không đặt threshold tuyệt đối giống nhau cho mọi endpoint. Endpoint có lưu lượng lớn sẽ có count cao tự nhiên; endpoint ít dùng có thể cần ratio và minimum sample count để tránh noise.

Nếu dùng anomaly detection, kiểm tra dữ liệu đầu vào và cardinality. Không để raw client-controlled label tạo hàng loạt series khiến hệ thống cảnh báo mất ổn định.

## 17. Sampling và giữ lại sự kiện

Sampling có thể giảm log volume nhưng phải được áp dụng có chủ đích. Nếu sampling đều mọi validation failure, một pattern hiếm nhưng quan trọng có thể bị bỏ qua.

Gợi ý:

- Metrics counter nên ghi nhận đầy đủ theo dimensions giới hạn nếu hệ thống đáp ứng được.
- Log event thông thường có thể sample hoặc aggregate khi volume cao.
- Security-relevant events cần policy retention riêng và có thể không sample theo cùng cách.
- Internal validator/provider exception không nên bị sample mạnh nếu ảnh hưởng dịch vụ.
- Ghi metric về số event bị sample/drop để người vận hành hiểu mức độ đầy đủ.
- Giữ một số mẫu đã redacted phục vụ điều tra, không giữ raw payload.

Nếu có burst lớn, aggregate theo cửa sổ và route/category thay vì ghi một log record cho mỗi violation. Nhưng phải bảo đảm có request ID hoặc sample record đủ để điều tra khi cần.

## 18. Privacy, retention và quyền truy cập

Validation logs có thể chứa dữ liệu cá nhân hoặc thông tin về cấu trúc nội bộ. Cần áp dụng data minimization và retention theo mục đích.

- Chỉ thu thập field cần cho vận hành và bảo mật.
- Redact token, cookie, password và dữ liệu nhạy cảm.
- Hạn chế quyền truy cập log theo role.
- Đặt retention khác nhau cho operational logs và audit records.
- Mã hóa dữ liệu log khi truyền và lưu theo chính sách hệ thống.
- Ghi audit cho việc truy cập hoặc export log nhạy cảm khi cần.
- Xóa hoặc aggregate dữ liệu khi hết thời hạn.
- Không đưa dữ liệu cá nhân vào metric label hoặc dashboard công khai.

Không dùng log như một kho lưu request body thứ hai. Nếu cần lưu payload để debug một lỗi tích hợp, dùng cơ chế hỗ trợ riêng, có consent/authorization phù hợp, redaction, retention ngắn và quyền truy cập hạn chế.

## 19. Kiểm thử validation monitoring

Test phải xác minh không chỉ validation từ chối đúng, mà cả event được ghi đúng taxonomy và không làm lộ dữ liệu.

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| Required | Field bắt buộc bị thiếu | Category/code REQUIRED đúng |
| Format | Pattern không khớp | FORMAT code ổn định |
| Length | Vượt max length | LENGTH được ghi nhận |
| Nested field | Field con không hợp lệ | Field path chuẩn hóa |
| Multiple violations | Một request có nhiều lỗi | Số event/list item bị giới hạn |
| Route template | Request có ID khác nhau | Cùng route label template |
| Raw URL | Query có token | Không xuất hiện trong log/metric |
| Rejected value | Input chứa password hoặc PII | Không được ghi |
| High cardinality | Nhiều user ID/field value khác nhau | Metric series vẫn bị giới hạn |
| Invalid JSON | Body malformed | Phân loại parse error, không gắn Bean Validation |
| Semantic failure | Mã đúng pattern nhưng không tồn tại | Domain failure riêng |
| Provider exception | Validator ném lỗi nội bộ | Internal error event riêng |
| CR/LF | Field có newline/control | Log record không bị giả mạo |
| Correlation | Request qua gateway | Request ID được xác minh và giữ nhất quán |
| Sampling | Burst validation errors | Metric đầy đủ; log sampling được đo |
| Alert | Tỷ lệ failure tăng vượt baseline | Alert có route/category và owner |

### Kiểm tra metric cardinality

Tạo nhiều request với các ID path và rejected values khác nhau nhưng cùng route template và error code. Xác nhận metric chỉ tạo series theo các dimensions đã duyệt, không tạo series mới theo từng giá trị client.

### Kiểm tra log redaction

Dùng dữ liệu giả lập chứa token marker, password marker, email và CR/LF. Xác nhận các secret marker không xuất hiện trong log; field metadata vẫn đủ để phân loại failure. Không dùng credential thật trong test.

## 20. Quy trình triage validation failure tăng bất thường

Khi dashboard phát hiện spike:

1. Xác định service, environment, route template và method.
2. Xem category/error code nào tăng.
3. So sánh thời điểm với deployment, schema change và client release.
4. Kiểm tra client type/version hoặc integration ID đã xác minh.
5. Đối chiếu request count, auth failures, rate-limit events và proxy telemetry.
6. Xem log sample đã redacted theo request ID.
7. Phân biệt regression, contract drift, dữ liệu người dùng bình thường và dấu hiệu abuse.
8. Chọn hành động: sửa client/server, cập nhật contract, điều chỉnh UX, rate limit hoặc mở điều tra bảo mật.
9. Ghi lại quyết định và theo dõi tỷ lệ sau khi thay đổi.

Không tăng giới hạn hoặc nới constraint chỉ để giảm dashboard error. Trước tiên xác định contract hiện tại có đúng nhu cầu sản phẩm không và thay đổi có làm mở rộng bề mặt tấn công không.

## 21. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ log “invalid request” | Không biết endpoint và nguyên nhân | Taxonomy và route template |
| Ghi toàn bộ request body | Rò rỉ secret/PII, tăng chi phí | Allowlist metadata và redaction |
| Ghi raw URL làm metric label | Cardinality bùng nổ và lộ query | Route template |
| Dùng message làm error code | Dashboard thay đổi theo locale/provider | Stable error code |
| Gộp parse, syntax, semantic và auth errors | Alert sai và triage chậm | Taxonomy riêng |
| Ghi mọi lỗi ở ERROR | Nhiễu alert, che lỗi nội bộ | Severity theo tác động |
| Ghi một event cho mọi violation không giới hạn | Log flooding | Cap violations và aggregate |
| Sample mọi event như nhau | Bỏ mất tín hiệu hiếm | Sampling theo event class |
| Tin header client là request identity | Metadata bị giả mạo | Trusted proxy/context |
| Dùng rejected value để debug | Log injection và privacy risk | Length bucket, code và sample redacted |

## 22. Checklist triển khai

- [ ] Có taxonomy validation failure ổn định và được tài liệu hóa.
- [ ] Phân biệt transport, parse, syntax, semantic, authorization và internal errors.
- [ ] Ghi method và route template/operation ID, không dùng raw URL làm metric label.
- [ ] Dùng structured logging với event schema có version/owner.
- [ ] Category và error code lấy từ allowlist, không sinh từ raw input/message.
- [ ] Field path được chuẩn hóa; array index không tạo cardinality không giới hạn.
- [ ] Không ghi rejected value, password, token, cookie hoặc raw request body mặc định.
- [ ] Timestamp, severity, service, route và request ID đến từ nguồn tin cậy.
- [ ] Metrics dùng dimensions hữu hạn; không chứa user ID, request ID hoặc raw value.
- [ ] Có request count để tính failure ratio, không chỉ đếm failure tuyệt đối.
- [ ] Severity phân biệt lỗi client thông thường với validator/provider failure.
- [ ] Log, metric và audit event có mục đích và retention riêng.
- [ ] Correlation ID được xác minh ở trusted boundary.
- [ ] Có rate/size limits, aggregation và sampling policy rõ ràng.
- [ ] Log encoding chống CR/LF và control-character forging.
- [ ] Dashboard và alert dùng baseline, minimum sample count và owner rõ.
- [ ] Test taxonomy, route template, redaction, cardinality, parse-vs-validation và alert.
- [ ] Quy trình triage kiểm tra deployment/client drift trước khi nới validation rules.

Ghi validation failure theo loại và endpoint giúp biến lỗi đầu vào thành tín hiệu vận hành có thể hành động. Hãy dùng taxonomy ổn định, route template, structured event và metric dimensions có giới hạn; giữ rejected value và payload nhạy cảm ngoài log mặc định. Phân biệt lỗi cú pháp, lỗi nghiệp vụ, authorization và lỗi nội bộ để alert đúng người, đúng mức. Cuối cùng, kiểm thử cả tính chính xác của phân loại, privacy, log integrity và cardinality để monitoring hỗ trợ điều tra mà không tạo ra một nguồn rủi ro mới.
