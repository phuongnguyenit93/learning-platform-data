# Phát hiện input bất thường nhưng không log payload nhạy cảm

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Giám sát và kiểm toán**. Nội dung hướng dẫn cách nhận diện hành vi nhập liệu bất thường bằng metadata, mã lỗi, thống kê và tín hiệu hành vi, trong khi vẫn bảo vệ payload có thể chứa password, token, cookie, thông tin cá nhân, dữ liệu tài khoản hoặc nội dung độc hại. Mục tiêu là để đội vận hành phát hiện abuse, probing, injection attempt và lỗi tích hợp mà không biến log, metric hay trace thành một bản sao thứ hai của dữ liệu nhạy cảm.

Nguyên tắc cốt lõi: **ghi nhận điều gì đã xảy ra và mức độ bất thường, không ghi lại toàn bộ dữ liệu người dùng đã gửi**. Dùng event schema có field được chọn trước, giới hạn dữ liệu theo mục đích, redaction ở nguồn, kiểm soát log pipeline và đặt ngưỡng phát hiện dựa trên tần suất, loại lỗi, kích thước, pattern và ngữ cảnh. Việc không log payload không có nghĩa là bỏ qua security telemetry; ứng dụng vẫn có thể tạo tín hiệu hữu ích mà không lưu nội dung thô.

## 1. Vì sao cần phát hiện input bất thường?

Input không hợp lệ có thể xuất phát từ nhiều nguyên nhân:

- Người dùng nhập sai định dạng hoặc gửi dữ liệu thiếu.
- Client cũ không còn khớp API schema sau một lần nâng cấp.
- Bug ở frontend, mobile app hoặc service tích hợp.
- Bot hoặc script dò endpoint, field và kiểu dữ liệu.
- Attacker thử SQL injection, XSS, path traversal, template injection hoặc parser edge case.
- Một tài khoản bị chiếm dụng gửi nhiều request khác thường.
- Payload được tạo để gây tốn CPU, RAM, storage hoặc làm nghẽn parser.
- Một nguồn dữ liệu bên ngoài thay đổi format hoặc gửi dữ liệu lỗi hàng loạt.

Một request sai đơn lẻ thường chưa đủ để kết luận có tấn công. Tuy nhiên, chuỗi sự kiện có thể cho thấy hành vi đáng ngờ: cùng client liên tục gửi field không tồn tại, thử nhiều kiểu dữ liệu trên cùng endpoint, tăng dần kích thước payload, lặp lại encoding bất thường hoặc chuyển nhanh giữa nhiều resource ID.

Giám sát input giúp phân biệt lỗi sử dụng bình thường, lỗi tích hợp và hành vi cần điều tra. Nó cũng cung cấp bằng chứng về xu hướng theo thời gian để cải thiện validation, rate limit và API contract.

## 2. Vì sao không log raw payload?

Request body và header có thể chứa dữ liệu mà ứng dụng không nên lưu trong log:

- Password, OTP, recovery code, API key, bearer token và session cookie.
- Authorization header, CSRF token hoặc signed URL.
- Email, số điện thoại, địa chỉ, mã định danh và dữ liệu cá nhân.
- Nội dung tài liệu, ảnh, tệp upload hoặc thông tin trong biểu mẫu.
- Dữ liệu thanh toán, hồ sơ, y tế hoặc nội dung nghiệp vụ nhạy cảm.
- Query string có access token, reset token hoặc dữ liệu tìm kiếm riêng tư.
- Payload do attacker kiểm soát có thể chứa exploit string, control character hoặc dữ liệu cực lớn.

Raw payload có thể bị sao chép sang nhiều nơi: application log, reverse proxy, API gateway, APM trace, error tracker, SIEM, dashboard, alert email, backup và data lake. Một khi đã phát tán, việc xóa hết bản sao rất khó.

Log thường có quyền truy cập rộng hơn database nghiệp vụ và có retention dài. Vì vậy, ghi raw payload làm tăng số hệ thống có thể truy cập dữ liệu nhạy cảm, tạo thêm rủi ro nội bộ, rò rỉ qua vendor và vi phạm chính sách lưu trữ.

Không log payload ngay cả khi mục đích là debug tạm thời nếu chưa có cơ chế được phê duyệt để giới hạn nội dung, người xem, thời hạn và nơi lưu. Ưu tiên metadata đủ để tái hiện loại lỗi mà không cần lưu giá trị thật.

## 3. Ghi metadata thay cho giá trị đầu vào

Một event hữu ích thường ghi nhận:

- Thời điểm và event type.
- Request/correlation ID do server tạo.
- Route template và HTTP method, không phải URL đầy đủ có query string.
- Tên field đã được giới hạn theo schema hoặc mã field.
- Validation rule/code đã thất bại.
- Kiểu dữ liệu mong đợi và loại dữ liệu quan sát được ở mức tổng quát.
- Độ dài hoặc kích thước theo đơn vị đã quy định.
- Số lượng phần tử, độ sâu object hoặc số field nếu liên quan.
- Kết quả xử lý: rejected, throttled, quarantined hoặc accepted with warning.
- Nguồn request ở mức cần thiết và đã được giảm nhạy cảm.
- Phiên bản API/schema hoặc component đã xử lý.

Ví dụ một event an toàn hơn:

~~~json
{
  "event": "input_validation_failed",
  "requestId": "req-8d7f...",
  "route": "/api/profiles",
  "method": "POST",
  "field": "email",
  "rule": "INVALID_FORMAT",
  "expectedType": "string",
  "observedType": "string",
  "length": 412,
  "outcome": "rejected"
}
~~~

Event này cho biết endpoint, field, rule và độ dài của giá trị bị từ chối. Nó không ghi email thực tế. Độ dài vẫn có thể là metadata nhạy cảm trong một số ngữ cảnh; chỉ ghi nếu có mục đích rõ ràng, và có thể dùng bucket thay vì số chính xác.

Không thêm một field generic như payload, requestBody, rawValue hoặc exceptionMessage vào event schema. Một field tùy ý dễ trở thành đường vòng để log dữ liệu mà policy muốn loại bỏ.

## 4. Thiết kế event schema có allowlist

Log event nên có schema được quản lý như API contract. Mỗi field cần có tên, kiểu, mục đích, độ nhạy cảm, nguồn dữ liệu và retention.

Ví dụ:

| Field | Nguồn | Dùng để | Quy tắc |
|---|---|---|---|
| event | Server constant | Phân loại sự kiện | Chỉ nhận giá trị trong enum. |
| requestId | Server | Correlation | ID ngẫu nhiên, không chứa dữ liệu user. |
| route | Route template | Gom theo endpoint | Không dùng raw URL/query. |
| method | HTTP server | Phân loại request | GET/POST/PATCH... |
| field | Schema validation | Tìm field hay lỗi | Allowlist field name hoặc mã field. |
| rule | Validator mapping | Nhận diện lỗi | Mã ổn định, không dùng exception text. |
| observedType | Type classifier | Phát hiện mismatch | Chỉ dùng nhãn tổng quát. |
| lengthBucket | Validator | Phát hiện kích thước bất thường | Bucket hữu hạn, không lưu giá trị. |
| outcome | Server | Theo dõi quyết định | accepted/rejected/throttled. |
| principalRef | Auth layer | Phân tích lặp theo principal | Pseudonymous ID, chỉ khi cần và có quyền truy cập. |

Không cho request tự đặt tên event, route label, severity, logger name hoặc field tùy ý. Nếu attacker điều khiển các field này, họ có thể tạo metric cardinality cao, làm nhiễu dashboard hoặc chèn dữ liệu giả vào hệ thống giám sát.

Dùng enum/mapping ở server để biến lỗi nội bộ thành event code. Khi schema thay đổi, review tác động tới quyền riêng tư, retention, alert và dashboard trước khi triển khai.

## 5. Phát hiện bất thường bằng rule và hành vi

Các tín hiệu input có thể được nhóm theo loại:

| Nhóm tín hiệu | Ví dụ | Giá trị giám sát |
|---|---|---|
| Schema/type mismatch | Gửi object thay cho string, field lạ, enum không hợp lệ | Client lỗi hoặc probing. |
| Format/encoding | Unicode lỗi, control character, encoding không nhất quán | Parser edge case hoặc input manipulation. |
| Boundary | Chuỗi, array hoặc object vượt giới hạn | Abuse tài nguyên hoặc validation bug. |
| Repetition | Lặp cùng rule failure nhiều lần | Automation, brute-force probing hoặc client bug. |
| Distribution | Nhiều field khác nhau sai trong thời gian ngắn | Fuzzing hoặc schema discovery. |
| Resource access | Thử nhiều ID hoặc tenant không liên quan | Enumeration hoặc authorization probing. |
| Protocol | Content-Type không hỗ trợ, body malformed | Client mismatch hoặc parser probing. |
| Rate/volume | Tăng đột ngột request, byte hoặc error rate | Bot, abuse hoặc sự cố tích hợp. |

Một rule nên mô tả hành vi cần phát hiện, cửa sổ thời gian, nhóm đối tượng và mức độ phản ứng. Ví dụ: một principal có nhiều lần validation failure trên cùng route trong một cửa sổ ngắn; một IP/network bucket thử nhiều route không tồn tại; hoặc số request vượt ngưỡng cùng với tỷ lệ parser error tăng.

Không kết luận tấn công chỉ từ một ký tự đặc biệt hoặc một lần validation fail. Dữ liệu hợp lệ trong nghiệp vụ có thể chứa dấu nháy, dấu ngoặc, Unicode hoặc chuỗi giống payload. Phân loại theo schema, vị trí sử dụng, tần suất và các tín hiệu kết hợp.

## 6. Định lượng bất thường mà không giữ nội dung

Một số đặc trưng hữu ích có thể biểu diễn thành số hoặc bucket:

- Byte length của request body.
- Character length của field text.
- Số phần tử trong array.
- Số field không được nhận diện.
- Độ sâu JSON/XML đã parse.
- Số lần decode/normalization cần thực hiện.
- Tỷ lệ validation failure trên tổng request.
- Số endpoint khác nhau được gọi trong một cửa sổ.
- Số lần lỗi trên một rule code.
- Kích thước output parser hoặc số record bị từ chối.

Bucket giúp giảm độ chi tiết và cardinality. Ví dụ:

| Bucket | Độ dài chuỗi |
|---|---:|
| 0 | Rỗng |
| 1_32 | 1–32 ký tự |
| 33_128 | 33–128 ký tự |
| 129_512 | 129–512 ký tự |
| 513_2k | 513–2.048 ký tự |
| over_2k | Trên 2.048 ký tự |

Chọn bucket theo schema và threat model. Không ghi chính xác độ dài nếu bucket đã đủ để phát hiện hành vi. Với payload binary hoặc multipart, đo byte count và số part; không cố decode toàn bộ chỉ để tạo telemetry.

Giới hạn kích thước cần được enforce trong parser/request handling, không chỉ phát hiện sau khi request đã được đọc vào bộ nhớ. Telemetry quan sát sự kiện; nó không thay thế resource limit.

## 7. Không log query string, header và rejected value một cách mặc định

Nhiều framework có access log mặc định ghi request line hoặc URL đầy đủ. Query parameter có thể chứa token, email, search term, reset code hoặc dữ liệu riêng tư. Header có thể chứa cookie và authorization.

Cần rà soát:

- Reverse proxy access log.
- Web server access log.
- Framework request logging middleware.
- Debug logging của HTTP client/server.
- APM agent tự capture request/response.
- Exception tracker tự đính kèm local variables.
- Gateway log và WAF event.
- Audit log của ứng dụng.

Ưu tiên log route template, method, status, duration và byte count. Nếu cần phân biệt endpoint, dùng route name như /api/users/{id} thay vì URL thật có identifier/query. Không ghi Authorization, Cookie, Set-Cookie, Proxy-Authorization, token query parameter hoặc body mặc định.

Không log rejected value trong Spring hoặc object tương đương trong framework khác. Chỉ lấy field name đã kiểm soát, mã constraint đã map và metadata đã được cho phép.

## 8. Redaction tại nguồn, không phụ thuộc downstream

Redaction là việc loại bỏ hoặc thay thế dữ liệu nhạy cảm trước khi ghi hoặc gửi event tới hệ thống khác. Thực hiện càng gần nơi dữ liệu phát sinh càng tốt.

Không dựa hoàn toàn vào log collector hoặc SIEM để xóa secret sau khi ứng dụng đã gửi raw payload. Trong khoảng thời gian đó, dữ liệu đã đi qua agent, buffer, network, queue hoặc storage trung gian.

Thiết kế theo nguyên tắc:

1. Không đưa raw payload vào event object.
2. Chỉ tạo field từ allowlist và enum server-side.
3. Redact hoặc bỏ field nhạy cảm trước khi gọi logger.
4. Cấu hình logger/APM không tự capture body/header nhạy cảm.
5. Kiểm tra pipeline downstream như một lớp phòng thủ bổ sung.
6. Test cả log file, console, trace exporter và alert payload.

Redaction bằng regex là lớp bổ sung, không phải thiết kế chính. Token có thể xuất hiện ở nhiều dạng encoding, trong nested object hoặc trong exception message. Tốt nhất là không đưa dữ liệu đó vào event ngay từ đầu.

## 9. Hash và pseudonymization: dùng có mục đích

Đôi khi cần biết nhiều sự kiện có cùng một principal hoặc giá trị identifier hay không mà không lưu identifier rõ. Có thể dùng pseudonymous reference.

Ví dụ, thay vì log email hoặc IP nguyên văn, hệ thống có thể tạo HMAC với secret key riêng cho telemetry:

~~~text
principalRef = HMAC-SHA-256(telemetryKey, canonicalPrincipalId)
~~~

Lưu ý:

- Hash không khóa của email, số điện thoại hoặc ID có miền giá trị nhỏ có thể bị dò ngược bằng dictionary.
- HMAC với secret key được bảo vệ làm giảm nguy cơ dò offline từ log bị lộ.
- Pseudonym vẫn có thể liên kết hoạt động của cùng một người và vẫn có thể là dữ liệu cá nhân theo chính sách áp dụng.
- Dùng key riêng cho telemetry, không tái sử dụng signing key, encryption key hoặc application secret.
- Có kế hoạch rotation; key rotation có thể làm mất khả năng liên kết lịch sử nếu không có chiến lược migration.
- Dùng domain separation/purpose-specific input để tránh liên kết cùng reference giữa các hệ thống không cần chia sẻ.
- Không dùng HMAC reference làm credential hoặc authorization token.

Chỉ tạo pseudonymous ID khi có mục đích phân tích rõ ràng. Nếu tổng hợp theo IP không cần biết chính xác client, cân nhắc subnet bucket hoặc network class thay cho địa chỉ đầy đủ. Việc rút gọn IP vẫn cần được đánh giá theo chính sách riêng tư và bối cảnh.

## 10. Phân biệt logs, metrics và traces

Ba loại telemetry có cách dùng và rủi ro khác nhau:

| Loại | Phù hợp để | Rủi ro cần kiểm soát |
|---|---|---|
| Logs/events | Điều tra một sự kiện cụ thể, giữ context có cấu trúc | Có thể chứa dữ liệu nhạy cảm và tồn tại lâu. |
| Metrics | Theo dõi xu hướng, tỷ lệ và ngưỡng | Label cardinality cao gây tốn tài nguyên và có thể chứa identifier. |
| Traces | Theo dõi luồng qua nhiều service | Span attribute, baggage và event có thể vô tình chứa payload/header. |

Metrics nên dùng label hữu hạn như route template, method, validation code, outcome và service name. Không dùng raw user ID, email, request ID, token, URL đầy đủ hoặc input value làm label. Mỗi giá trị mới có thể tạo một time series riêng, làm hệ thống metrics quá tải.

Trace nên ghi span name, route template, status, duration và mã lỗi. Không đưa request body, response body, authorization header, cookie hoặc rejected value vào span attributes/baggage. Kiểm tra cấu hình auto-instrumentation vì agent có thể capture HTTP metadata mà code ứng dụng không trực tiếp ghi.

Logs có thể giữ event chi tiết hơn metrics, nhưng phải tuân theo cùng nguyên tắc data minimization và retention.

## 11. Structured logging và chống log injection

Dùng structured logging để mỗi event là một record có field tách biệt. Tránh nối raw input vào chuỗi log.

Ví dụ không nên làm:

~~~java
log.warn("Invalid input: " + rawValue);
~~~

Cách này lưu trực tiếp giá trị không tin cậy, có thể chứa password/PII, newline hoặc control character.

Thay bằng event đã chọn field:

~~~java
log.atWarn()
    .addKeyValue("event", "input_validation_failed")
    .addKeyValue("requestId", requestId)
    .addKeyValue("route", "/api/profiles")
    .addKeyValue("field", "email")
    .addKeyValue("rule", "INVALID_FORMAT")
    .addKeyValue("observedType", "string")
    .addKeyValue("lengthBucket", "129_512")
    .log("Input rejected by schema validation");
~~~

Ví dụ dùng fluent key-value API của SLF4J 2.x; với logger/encoder khác, dùng cơ chế structured event tương đương. Không thêm rawValue, request body hoặc exception message vào event.

Structured logging không tự redaction. Nếu đưa payload vào field JSON, serializer chỉ encode cú pháp; nó không xóa secret. Cũng cần escape newline/control character trong field text được phép để attacker không thể giả mạo dòng log hoặc cấu trúc event ở sink text.

## 12. Java/Spring: ghi validation event mà không log rejected value

Trong Spring, MethodArgumentNotValidException chứa FieldError, có thể bao gồm rejected value. Chỉ trích field name đã được allowlist và constraint code đã ánh xạ. Không serialize toàn bộ exception hoặc binding result.

Ví dụ minh họa:

~~~java
private void recordValidationFailure(
        String requestId,
        String routeTemplate,
        FieldError error) {

    String field = publicFieldNames.contains(error.getField())
            ? error.getField()
            : "unknown";

    String rule = mapConstraintCode(error.getCode());
    Object rejected = error.getRejectedValue();

    String observedType = classifyInputType(rejected);
    String lengthBucket = rejected instanceof CharSequence text
            ? bucketLength(text.length())
            : "not_applicable";

    log.atWarn()
            .addKeyValue("event", "input_validation_failed")
            .addKeyValue("requestId", requestId)
            .addKeyValue("route", routeTemplate)
            .addKeyValue("field", field)
            .addKeyValue("rule", rule)
            .addKeyValue("observedType", observedType)
            .addKeyValue("lengthBucket", lengthBucket)
            .log("Request rejected by validation");
}
~~~

Hàm classifyInputType chỉ nên trả nhãn hữu hạn như null, string, number, boolean, array, object hoặc unknown; không log tên class tùy ý. mapConstraintCode phải ánh xạ constraint nội bộ sang mã ổn định, không dùng message do validator tạo ra. publicFieldNames là allowlist theo schema, không lấy field name tùy ý từ payload.

Đoạn code minh họa cần được điều chỉnh cho logger và phiên bản Java thực tế. Mục đích là chứng minh cách tạo telemetry từ metadata; tuyệt đối không thêm error.getRejectedValue() vào log hoặc response.

## 13. Phát hiện injection attempt mà không lưu payload

Có thể nhận diện một số hành vi đáng ngờ từ tín hiệu cấu trúc:

- Nhiều lần gửi field có type sai trên cùng endpoint.
- Tần suất cao các request bị parser từ chối.
- Nhiều lần gửi encoding không hợp lệ hoặc control character ở field không chấp nhận.
- Chuỗi vượt giới hạn liên tục hoặc payload có độ sâu bất thường.
- Tăng đột biến số field không được nhận diện.
- Nhiều request dò các route/parameter khác nhau trong thời gian ngắn.
- Tỷ lệ lỗi tăng sau khi một client đổi phiên bản.
- Một principal có hành vi khác đáng kể so với baseline lịch sử.

Không cần lưu chuỗi payload injection để phát hiện xu hướng. Có thể ghi rule code như INVALID_ENUM, UNEXPECTED_CONTROL_CHAR, JSON_DEPTH_LIMIT, UNSUPPORTED_MEDIA_TYPE hoặc SCHEMA_FIELD_UNKNOWN.

Tuy nhiên, không phân loại một input là injection chỉ vì nó chứa dấu nháy, dấu ngoặc, <, >, dấu gạch chéo hoặc từ khóa SQL. Những ký tự này có thể hợp lệ trong văn bản, tên hoặc nội dung nghiệp vụ. Phát hiện cần dựa trên context và rule validation cụ thể, không dùng blacklist ký tự chung chung.

## 14. Baseline, threshold và cửa sổ thời gian

Threshold cố định có thể quá nhạy với hệ thống có traffic biến động. Nên chọn cửa sổ thời gian và baseline theo endpoint, loại principal và pattern sử dụng.

Ví dụ minh họa:

| Tín hiệu | Cách đánh giá | Phản ứng ban đầu |
|---|---|---|
| Validation failure tăng gấp nhiều lần baseline trong 5 phút | Tỷ lệ lỗi theo route và client bucket | Tạo cảnh báo điều tra. |
| Một principal có nhiều lỗi cùng rule trong thời gian ngắn | Đếm event theo pseudonymous principal reference | Throttle hoặc yêu cầu kiểm tra thêm. |
| Request body liên tục vượt giới hạn | Byte bucket và số lần rejected | Từ chối tại ingress, áp dụng rate limit. |
| Nhiều route không tồn tại từ một nguồn | Route template/status distribution | Tăng mức giám sát hoặc rate limit. |
| Parser error tăng đồng thời trên nhiều instance | Tổng hợp theo service/version | Kiểm tra rollout, dependency hoặc traffic bất thường. |

Các con số cần được hiệu chỉnh bằng dữ liệu thực tế, không sao chép một ngưỡng chung cho mọi endpoint. Endpoint upload, search, đăng nhập và API quản trị có phân phối traffic khác nhau.

Dùng rolling window, percentile hoặc baseline theo thời gian trong ngày khi phù hợp. Có thể yêu cầu nhiều tín hiệu độc lập trước khi tạo alert nghiêm trọng để giảm false positive. Không trì hoãn chặn một request vượt hard limit chỉ vì anomaly score thấp; hard limit vẫn được enforce ngay tại request boundary.

## 15. Phân biệt anomaly detection với validation và enforcement

Ba lớp có nhiệm vụ khác nhau:

- **Validation:** quyết định input có đáp ứng schema và business rule hay không.
- **Enforcement:** từ chối, throttle, quarantine hoặc yêu cầu bước xác minh khi policy bị vi phạm.
- **Monitoring/anomaly detection:** quan sát sự kiện, nhận diện xu hướng và cảnh báo khi hành vi bất thường.

Không đợi hệ thống monitoring phát hiện mới từ chối payload vượt giới hạn. Validation và resource limit phải hoạt động đồng bộ trong request path.

Cũng không tự động block user chỉ vì một điểm anomaly cao nếu tín hiệu có thể là lỗi client hoặc thay đổi sản phẩm. Đối với rule chắc chắn như body vượt hard limit, từ chối trực tiếp. Với hành vi mơ hồ, tăng telemetry, rate limit thận trọng hoặc yêu cầu xác minh thêm theo risk policy.

Anomaly detection là tín hiệu hỗ trợ quyết định, không phải bằng chứng chắc chắn về ý định tấn công.

## 16. IP, user ID và các dimension có thể nhận diện

IP address, user ID, device ID và tenant ID có thể là dữ liệu cá nhân hoặc dữ liệu nhạy cảm theo bối cảnh. Chỉ ghi những dimension cần thiết để điều tra.

Các lựa chọn:

- Dùng principal reference giả danh thay cho email hoặc username.
- Dùng HMAC reference nếu cần liên kết sự kiện cùng principal.
- Rút gọn IP thành subnet hoặc network bucket nếu đủ cho mục đích.
- Dùng route template thay cho URL chứa resource identifier.
- Không đưa device fingerprint hoặc user-agent đầy đủ vào mọi event nếu không cần.
- Hạn chế quyền truy cập các dimension có khả năng tái nhận diện.
- Định nghĩa retention ngắn hơn cho dữ liệu chi tiết.

Không coi IP đã rút gọn hoặc ID đã hash là dữ liệu vô danh trong mọi trường hợp. Khả năng liên kết với dữ liệu khác vẫn có thể tái nhận diện. Tuân theo chính sách riêng tư, cơ sở pháp lý và quy định nội bộ áp dụng cho tổ chức.

## 17. Bảo vệ log pipeline và hệ thống cảnh báo

Ngay cả event đã giảm dữ liệu cũng cần được bảo vệ:

- Truyền log qua kênh mã hóa và xác thực.
- Phân quyền theo role và mục đích; không cho toàn bộ developer đọc mọi security event.
- Tách log security khỏi log debug thông thường nếu yêu cầu vận hành khác nhau.
- Mã hóa storage và backup.
- Thiết lập retention, deletion và legal hold theo policy.
- Audit thao tác tìm kiếm, export và tải log.
- Giới hạn kích thước event và queue/buffer.
- Theo dõi log loss, drop rate và collector availability.
- Không đưa payload vào alert email, chat notification hoặc ticket tự động.
- Đảm bảo dashboard không hiển thị identifier nhạy cảm với người xem không cần quyền.

Một log pipeline bị đầy hoặc bị attacker làm tăng cardinality có thể khiến sự kiện quan trọng bị mất. Đặt quota và ưu tiên cho security event quan trọng, đồng thời theo dõi trạng thái collector và cảnh báo khi telemetry bị drop.

## 18. Sampling và giữ lại sự kiện quan trọng

Sampling giúp giảm volume nhưng có thể bỏ sót tín hiệu hiếm hoặc quan trọng. Cần phân biệt:

- Access log thành công có thể sample theo traffic và mục đích vận hành.
- Validation failure phổ biến có thể aggregate theo bucket và cửa sổ thời gian.
- Security event mức cao, ví dụ credential abuse đã xác nhận hoặc policy violation nghiêm trọng, có thể cần giữ từng event theo policy.
- Payload vượt hard limit nên ghi metadata event dù request body không được lưu.
- Repeated event có thể aggregate để tránh log flood nhưng vẫn giữ count, first/last seen và severity.

Không sample bằng cách chọn ngẫu nhiên trước khi phân loại nếu điều đó có thể bỏ mất event cần điều tra. Thực hiện classification tối thiểu trước, sau đó áp dụng sampling/aggregation theo event class.

Nếu cần giữ một số mẫu để debug, chỉ dùng dữ liệu giả hoặc synthetic fixture. Không lưu raw payload production vào log thường; nếu có quy trình forensic đặc biệt, phải có phê duyệt, access control, encryption, scope và thời hạn riêng.

## 19. Alert phải có ngữ cảnh và hành động rõ ràng

Một alert hữu ích cần trả lời:

- Tín hiệu nào vượt ngưỡng?
- Bắt đầu và kết thúc trong khoảng thời gian nào?
- Route/service/version nào bị ảnh hưởng?
- Số lượng event và tỷ lệ so với baseline?
- Các rule code nào nổi bật?
- Có ảnh hưởng tới một principal bucket hay nhiều client?
- Có dấu hiệu deployment hoặc dependency change cùng thời điểm?
- Ai là owner xử lý và bước điều tra đầu tiên là gì?

Alert không nên chứa payload, token, email hoặc rejected value. Chỉ đưa event code, count, route template, request reference phù hợp và link tới dashboard đã phân quyền.

Tránh tạo alert riêng cho từng validation failure bình thường. Dùng aggregation, deduplication và severity level để tránh alert fatigue. Một alert không có owner hoặc hành động tiếp theo sẽ nhanh chóng bị bỏ qua.

## 20. Retention, deletion và mục đích sử dụng

Telemetry cần có retention phù hợp với mục đích. Không giữ event chi tiết vô thời hạn chỉ vì storage còn chỗ.

Xác định:

- Thời hạn lưu security event và access log.
- Thời hạn cho pseudonymous identifier và key liên quan.
- Quy trình xóa theo retention hoặc yêu cầu hợp lệ.
- Quy định legal hold khi có incident.
- Ai được phép export và chia sẻ event.
- Có dùng dữ liệu cho analytics hoặc model training nội bộ không, và có policy riêng hay không.
- Cách xóa bản sao trong backup, archive, SIEM và data lake.

Không dùng security log làm kho lưu trữ payload thay thế database. Nếu incident cần dữ liệu forensic chi tiết, dùng quy trình riêng có kiểm soát và không mở rộng mặc định sang mọi request.

## 21. Kiểm thử để chứng minh payload không lọt vào telemetry

Kiểm thử không chỉ assert rằng logger được gọi. Cần đặt marker giả vào các vị trí nhạy cảm và kiểm tra mọi sink có thể nhận event.

Ví dụ fixture:

~~~text
password marker: SECRET_PASSWORD_MARKER
token marker: SECRET_TOKEN_MARKER
email marker: PRIVATE_EMAIL_MARKER
payload marker: RAW_INPUT_MARKER
path marker: INTERNAL_PATH_MARKER
~~~

Test cases:

- Request validation failure có password/token giả lập trong body.
- Authorization header và cookie chứa marker.
- Query string chứa reset token hoặc dữ liệu riêng tư.
- Rejected value có newline, tab, Unicode và chuỗi rất dài.
- Exception message chứa marker giả lập.
- Multipart filename và parser error chứa path nội bộ.
- APM/trace auto-instrumentation có capture body hoặc header.
- Alert payload và dashboard không hiển thị raw value.
- Event schema từ chối field không nằm trong allowlist.
- Redaction fail closed khi schema/field không nhận diện.

Kết quả mong đợi: marker không xuất hiện trong log, metric label, trace, alert hoặc error tracker; event vẫn có request ID, route template, rule code, size bucket và outcome đủ để điều tra.

Dùng synthetic marker, không dùng secret production trong test. Test cả đường thành công và lỗi, vì nhiều logger chỉ ghi raw payload trong exception path.

## 22. Ví dụ kiểm thử log event ở Java

Có thể dùng appender test hoặc log capture để xác nhận event chứa metadata được phép và không chứa rejected value:

~~~java
@Test
void validationEventDoesNotContainRejectedValue() {
    String marker = "SECRET_PASSWORD_MARKER";

    FieldError error = new FieldError(
            "profileRequest",
            "email",
            marker,
            false,
            new String[] {"Email"},
            null,
            "invalid"
    );

    auditService.recordValidationFailure(
            "req-test-123",
            "/api/profiles",
            error
    );

    String capturedLog = testAppender.eventsAsText();

    assertThat(capturedLog).contains("input_validation_failed");
    assertThat(capturedLog).contains("req-test-123");
    assertThat(capturedLog).contains("INVALID_FORMAT");
    assertThat(capturedLog).doesNotContain(marker);
}
~~~

Ví dụ cần điều chỉnh constructor của FieldError, appender và assertion theo phiên bản Spring/SLF4J trong project. Mục tiêu quan trọng là kiểm tra nội dung cuối cùng được ghi, không chỉ kiểm tra object event trước khi encoder serialize.

Bổ sung test cho trace exporter và gateway log nếu các thành phần này tự động thu thập HTTP metadata.

## 23. Những sai lầm thường gặp

- **Log raw body để debug:** tạo bản sao dữ liệu nhạy cảm ở nhiều hệ thống.
- **Chỉ redaction ở SIEM:** dữ liệu đã rời ứng dụng và có thể nằm trong buffer hoặc collector.
- **Hash email bằng SHA-256 không khóa:** giá trị miền nhỏ có thể bị dò bằng dictionary.
- **Dùng raw URL làm metric label:** tạo cardinality cao và có thể lộ query token.
- **Log rejected value trong validation exception:** field error có thể chứa password hoặc PII.
- **Coi mọi dấu nháy hoặc ký tự đặc biệt là tấn công:** tạo false positive và che khuất ngữ cảnh.
- **Block user chỉ vì một validation error:** lỗi client bình thường có thể bị coi nhầm là abuse.
- **Sample mọi event như nhau:** có thể bỏ mất security event quan trọng.
- **Đưa request ID hoặc user ID vào metric label:** làm tăng cardinality không cần thiết.
- **Để APM tự capture body/header:** có thể lách policy logging của ứng dụng.
- **Gửi payload trong alert:** làm lan dữ liệu nhạy cảm sang email/chat/ticket.
- **Giữ log vô thời hạn:** tăng tác động nếu log storage bị truy cập trái phép.
- **Không test log cuối cùng:** formatter, encoder hoặc middleware có thể thêm dữ liệu ngoài dự kiến.

## 24. Checklist triển khai

- [ ] Có mục đích rõ ràng cho từng event input anomaly.
- [ ] Event schema dùng allowlist field và enum server-side.
- [ ] Ghi route template, method, rule code, type/size metadata và outcome.
- [ ] Không log request body, rejected value, password, token, cookie hoặc raw query string.
- [ ] Không log exception message/stack trace vào kênh công khai hoặc sink không phù hợp.
- [ ] Redaction diễn ra tại nguồn; downstream redaction chỉ là lớp bổ sung.
- [ ] Dùng length/size bucket nếu số chính xác không cần thiết.
- [ ] Pseudonymous identifier dùng HMAC/key riêng khi cần correlation; không dùng hash không khóa cho dữ liệu miền nhỏ.
- [ ] Metrics label có cardinality hữu hạn; không dùng raw user ID, request ID hoặc input value.
- [ ] Trace và APM không tự capture body/header nhạy cảm.
- [ ] Có baseline, rolling window, threshold và deduplication theo endpoint.
- [ ] Kết hợp nhiều tín hiệu để giảm false positive; hard limit vẫn được enforce ngay.
- [ ] IP/user/device dimensions được tối thiểu hóa và có policy riêng tư.
- [ ] Log pipeline có encryption, access control, audit, quota và retention.
- [ ] Alert chỉ chứa metadata cần thiết, có owner và hành động tiếp theo.
- [ ] Sampling/aggregation không bỏ mất event mức cao.
- [ ] Có synthetic marker tests trên log, metrics, traces, APM và alert.
- [ ] Kiểm thử cả validation failure, parser error, exception và request thành công.

## 25. Kết luận

Có thể phát hiện input bất thường mà không lưu payload bằng cách ghi event có cấu trúc, mã validation ổn định, route template, loại dữ liệu, size bucket, tần suất và outcome. Thiết kế event theo allowlist, redaction tại nguồn và kiểm tra cả log, metrics, traces, APM cùng alert pipeline. Dùng baseline và nhiều tín hiệu để phân biệt lỗi client với hành vi đáng ngờ; enforce validation và resource limit ngay trong request path. Pseudonymization, sampling và retention phải có mục đích, giới hạn và kiểm soát riêng. Telemetry tốt giúp điều tra được sự kiện mà không biến hệ thống giám sát thành nơi lưu trữ raw payload nhạy cảm.
