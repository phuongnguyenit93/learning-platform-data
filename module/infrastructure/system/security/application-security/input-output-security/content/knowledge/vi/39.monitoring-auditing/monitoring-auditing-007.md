# Bảo vệ log khỏi dữ liệu được attacker kiểm soát

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Giám sát và kiểm toán**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API, shell.

Log thường ghi lại request, lỗi, hành động người dùng và kết quả xử lý. Nhiều trường có thể bị attacker kiểm soát trực tiếp hoặc gián tiếp: username, tên file, URL, query parameter, header, User-Agent, dữ liệu upload, nội dung message và exception chứa input. Nếu ứng dụng ghi các giá trị này như chuỗi tự do, attacker có thể giả mạo dòng log, làm sai cấu trúc record, gây lỗi dashboard, che khuất dấu vết hoặc đưa mã chủ động vào hệ thống xem log.

Nguyên tắc bảo vệ là **xem mọi dữ liệu xuất phát từ request, file, tích hợp hoặc exception là không tin cậy khi ghi log và khi hiển thị log**. Ưu tiên structured logging với schema và key cố định; serialize bằng logger chuẩn; giới hạn và redaction giá trị; xử lý control character theo định dạng log; encode lại theo context của log viewer. Không ghi raw payload, secret hoặc toàn bộ exception chỉ để giữ thêm chi tiết.

## 1. Log injection và log forging

Log injection xảy ra khi dữ liệu không tin cậy được ghi vào log theo cách làm thay đổi ý nghĩa hoặc cấu trúc của bản ghi. Log forging là trường hợp attacker chèn nội dung khiến người đọc hoặc hệ thống phân tích tưởng rằng một sự kiện khác đã xảy ra.

Ví dụ, ứng dụng ghi request path bằng cách nối chuỗi:

~~~js
// Không an toàn: path có thể chứa CR/LF hoặc nội dung giả mạo.
logger.info("Request path: " + req.url);
~~~

Nếu giá trị đầu vào chứa ký tự xuống dòng, một sự kiện có thể bị chia thành nhiều dòng và phần tiếp theo trông như một event mới. Trong hệ thống log phân tách theo dòng, attacker có thể giả mạo timestamp, severity, actor hoặc thông báo lỗi. Với log parser, ký tự phân cách có thể làm sai cột hoặc trường.

Các dữ liệu thường bị lợi dụng:

- URL, path, query string, fragment và giá trị redirect.
- Username, tên hiển thị, email hoặc ID do người dùng cung cấp.
- Header như User-Agent, Referer, X-Forwarded-For hoặc header tích hợp.
- Tên file upload, archive entry, object key và metadata tài liệu.
- Nội dung form, comment, chat, webhook hoặc message queue.
- Exception message có nhúng input hoặc giá trị database.
- Dữ liệu do dịch vụ bên thứ ba trả về.

Không phải mọi input bất thường đều là tấn công. Mục tiêu của kiểm soát log là bảo đảm input không thể phá cấu trúc, giả mạo event hoặc làm lộ dữ liệu, đồng thời giữ đủ thông tin đã được cho phép để điều tra.

## 2. CR, LF và các control character

Hai ký tự quan trọng với log dạng dòng là:

- CR (carriage return, U+000D): có thể đưa con trỏ về đầu dòng.
- LF (line feed, U+000A): thường tạo dòng mới.

Kết hợp CR/LF trong một giá trị có thể tạo thêm record hoặc ghi đè cách hiển thị trên một số terminal. Các control character khác, tab, NUL, escape sequence và ký tự phân tách cũng có thể làm sai parser hoặc giao diện.

Unicode còn có các dấu phân tách dòng như U+0085, U+2028 và U+2029. Một số hệ thống, runtime hoặc viewer có thể xử lý chúng như ranh giới dòng. Các ký tự điều khiển hướng văn bản (bidirectional controls) có thể khiến nội dung hiển thị theo thứ tự gây hiểu nhầm. Vì vậy, chỉ loại bỏ CR và LF có thể chưa đủ cho mọi định dạng và mọi sink.

Chính sách xử lý cần dựa vào định dạng log:

- Với JSON Lines, để serializer JSON escape ký tự điều khiển trong giá trị chuỗi; mỗi event vẫn là một JSON object trên một dòng vật lý.
- Với syslog hoặc định dạng key-value, dùng encoder/formatter đúng chuẩn thay vì nối chuỗi thủ công.
- Với plain text line-oriented, biểu diễn control character bằng dạng escape hiển thị như `\\r`, `\\n`, `\\u2028` hoặc thay bằng ký hiệu đã quy định.
- Với terminal, loại bỏ hoặc escape ANSI/OSC escape sequence và control character trước khi hiển thị dữ liệu không tin cậy.
- Với trường nhiều dòng được phép, lưu dưới dạng field riêng có giới hạn và serialization rõ ràng; không để nó tạo record mới ngoài ý muốn.

Không nên âm thầm xóa mọi ký tự ngoài ASCII. Điều đó có thể làm mất bằng chứng hoặc phá nội dung đa ngôn ngữ. Hãy giữ biểu diễn có thể đọc được nhưng không cho ký tự điều khiển thay đổi cấu trúc log.

## 3. Ưu tiên structured logging thay vì nối chuỗi

Structured logging lưu event thành các field riêng biệt với key cố định. Logger chịu trách nhiệm serialize giá trị theo format đã chọn:

~~~js
logger.warn({
  event: "request.validation.failed",
  requestId: context.requestId,
  route: "profile.update",
  field: "displayName",
  reasonCode: "INVALID_LENGTH",
  inputLength: displayName.length
}, "Request rejected");
~~~

Trong ví dụ, tên event, route, field và reason code là các giá trị do ứng dụng định nghĩa. Giá trị đầu vào không được đưa nguyên văn vào event; chỉ ghi metadata cần thiết. Nếu cần ghi một giá trị đã được cho phép, đặt nó trong field riêng và để serializer encode đúng format.

So sánh:

| Cách ghi | Rủi ro | Cách phù hợp |
|---|---|---|
| Nối userInput vào câu log | CR/LF và delimiter có thể giả mạo record | Structured event, field riêng |
| Dùng input làm tên field | Attacker có thể thay đổi schema hoặc tạo field giả | Key cố định trong schema |
| Dùng input làm log level/event name | Có thể làm sai phân loại hoặc gây cardinality cao | Severity và event name do code chọn |
| Serialize cả request/exception | Lộ token, password, SQL hoặc dữ liệu cá nhân | Chọn field allowlist và reason code |
| Tự nối JSON bằng string | Quote, backslash và control character có thể phá JSON | JSON serializer chuẩn |

Structured logging không tự động bảo vệ dữ liệu. Một JSON event có field rawInput vẫn có thể chứa secret; một dashboard vẫn có thể render giá trị đó thành HTML. Cần kiểm soát cả khâu tạo event, truyền tải, lưu trữ, truy vấn và hiển thị.

## 4. Không để input điều khiển cấu trúc event

Schema log phải do ứng dụng kiểm soát. Không cho dữ liệu từ request quyết định:

- Tên event, severity hoặc category.
- Tên field, nested object key hoặc tên logger.
- Format string hoặc template được logger thực thi.
- Index, partition, tenant hoặc destination log mà không qua mapping được kiểm soát.
- Câu truy vấn hoặc filter expression của hệ thống log.

Ví dụ không an toàn:

~~~js
// Không an toàn: cả event name và field key lấy từ input.
logger.log(req.body.level, {
  [req.body.fieldName]: req.body.value
});
~~~

Cách làm phù hợp là ánh xạ request vào các event đã định nghĩa:

~~~js
const eventByFailure = {
  invalid_type: "input.validation.invalid_type",
  too_large: "input.validation.too_large",
  unsupported_value: "input.validation.unsupported_value"
};

const eventName = eventByFailure[validationResult.code]
  ?? "input.validation.failed";

logger.warn({
  event: eventName,
  requestId: context.requestId,
  field: validationResult.knownField,
  outcome: "rejected"
});
~~~

validationResult.code và knownField phải được tạo từ schema nội bộ. Không dùng trực tiếp chuỗi do client gửi làm key hoặc event. Giới hạn số lượng giá trị enum và cardinality để attacker không thể tạo hàng triệu loại event khác nhau.

## 5. Dùng API logging có tham số đúng cách

Nhiều logger hỗ trợ message template hoặc placeholder. Dùng API structured/parameterized của thư viện thay vì format string do người dùng cung cấp:

~~~js
// Message template cố định, value được truyền riêng.
logger.info("Upload rejected for request {RequestId}", {
  RequestId: context.requestId
});
~~~

Không làm như sau:

~~~js
// Không an toàn: input trở thành format/template.
logger.info(userSuppliedMessage);
~~~

Với thư viện có API dạng logger.info(format, ...args), format string phải là hằng số do code kiểm soát. Với C/C++ hoặc API printf-style, không dùng dữ liệu không tin cậy làm format string vì các ký hiệu format có thể làm sai cách diễn giải tham số. Với .NET, Java, Node.js hoặc Python, kiểm tra đúng overload và hành vi của logger; tên hàm giống nhau không bảo đảm cách serialize giống nhau.

Truyền giá trị riêng không có nghĩa logger sẽ escape mọi control character cho mọi output. Xác minh formatter đang dùng, đặc biệt khi log ra text file, console, syslog, JSON collector hoặc giao diện web.

## 6. Redaction: loại bỏ secret và dữ liệu nhạy cảm

Log thường không cần giữ toàn bộ giá trị để phục vụ điều tra. Xây dựng allowlist trường được phép ghi và denylist các trường nhạy cảm cần loại bỏ. Các trường cần xem xét:

- Password, password reset token, one-time code và authentication secret.
- Cookie, Authorization header, access token, refresh token và API key.
- Connection string, private key, signing secret và credential.
- Dữ liệu thanh toán, thông tin sức khỏe hoặc dữ liệu cá nhân theo chính sách.
- Request/response body có thể chứa nội dung người dùng hoặc tài liệu.
- Query parameter có thể mang token hoặc thông tin xác thực.

Ví dụ redaction theo field:

~~~js
function safeRequestAudit(req, context) {
  return {
    event: "http.request.completed",
    requestId: context.requestId,
    method: req.method,
    route: context.routeId,
    statusCode: context.statusCode,
    durationMs: context.durationMs,
    userRef: context.pseudonymousUserRef
  };
}

logger.info(safeRequestAudit(req, context));
~~~

Ví dụ không serialize toàn bộ req.headers, req.cookies, req.body hoặc req. Chọn trường cần thiết và loại bỏ query string nhạy cảm. Nếu cần ghi IP hoặc user reference, đánh giá mục đích, quyền truy cập và retention; pseudonymization không làm dữ liệu tự động vô danh.

Redaction nên diễn ra trước khi event rời ứng dụng. Có thể thêm lớp lọc ở collector và dashboard, nhưng không nên gửi secret vào pipeline với giả định sẽ che ở bước cuối. Kiểm thử redaction bằng marker giả để tìm giá trị trong log, trace, export và alert.

## 7. Giới hạn độ dài và cardinality

Attacker có thể gửi chuỗi rất dài hoặc tạo nhiều giá trị duy nhất nhằm làm tăng dung lượng log, chi phí indexing và tải truy vấn. Mỗi field cần có giới hạn:

- Giới hạn số byte hoặc số ký tự sau khi encode.
- Cắt ngắn có đánh dấu, ví dụ truncated=true và originalLength, nếu metadata độ dài được phép.
- Không cắt ở giữa một code point UTF-8 hoặc làm hỏng JSON serialization.
- Giới hạn số field, số phần tử trong array và độ sâu object.
- Dùng enum hoặc bucket cho các giá trị có cardinality cao.
- Rate limit event lặp lại và tổng hợp số lượng theo reason code.

Không dùng raw URL, raw user-agent hoặc input tùy ý làm metric label/tag. Hệ thống metrics thường có chi phí theo số lượng label combinations; attacker có thể tạo cardinality explosion. Dùng route template, browser family hoặc reason code đã chuẩn hóa.

Giới hạn không nên làm mất dấu hiệu quan trọng. Với dữ liệu bị cắt, ghi rõ trạng thái truncate và chiều dài gốc khi an toàn; không tự lưu thêm bản raw để “phòng khi cần”.

## 8. Canonicalization và bảo toàn bằng chứng

Input có thể biểu diễn cùng một nội dung theo nhiều cách: percent-encoding, Unicode normalization, nhiều dạng xuống dòng hoặc escape sequence. Nếu hệ thống chỉ lọc một dạng, attacker có thể đưa một biểu diễn khác tới log viewer hoặc parser.

Quy trình hợp lý:

1. Xác định nguồn và định dạng của giá trị.
2. Parse/canonicalize theo quy tắc của giao thức hoặc ứng dụng nếu việc so sánh cần một biểu diễn chuẩn.
3. Validate độ dài, kiểu và miền giá trị.
4. Ghi metadata đã chọn; với giá trị cần lưu, escape control character theo log format.
5. Giữ context nguồn và kết quả validation nếu cần điều tra.

Không áp dụng một hàm decode lặp lại hoặc Unicode normalize tùy tiện cho mọi trường. Decode sai số lần có thể biến dữ liệu vô hại thành ký tự điều khiển sau khi đã kiểm tra. Hãy parse đúng một lần theo giao thức, giữ giá trị gốc ở vùng bảo quản có kiểm soát nếu có yêu cầu pháp chứng, và lưu biểu diễn an toàn riêng cho log thường ngày.

Log phục vụ điều tra nên giữ đủ bằng chứng để hiểu input đã bị từ chối, nhưng không nhất thiết lưu toàn bộ payload. Có thể ghi nguồn, field, độ dài, encoding, reason code, hash/HMAC có phê duyệt và một biểu diễn escaped giới hạn.

## 9. Escape theo định dạng log và sink hiển thị

Không có một encoder dùng được cho mọi nơi. Dữ liệu đi qua nhiều tầng:

~~~mermaid
flowchart LR
  A[Attacker-controlled input] --> B[Parse and validate]
  B --> C[Select safe audit fields]
  C --> D[Structured serializer]
  D --> E[Log transport and storage]
  E --> F[Log viewer / terminal / export]
  F --> G[Context-specific output encoding]
~~~

Mỗi tầng có trách nhiệm riêng:

| Sink | Kiểm soát |
|---|---|
| JSON Lines file | JSON serializer escape quote, backslash và control character |
| Syslog/key-value | Formatter theo chuẩn, kiểm soát delimiter và line break |
| Terminal/console | Escape control character và ANSI/OSC sequence |
| HTML dashboard | Render bằng text node hoặc HTML encoding; không dùng innerHTML |
| CSV export | Quote/escape theo CSV; xử lý formula injection cho spreadsheet |
| SQL-based log search | Parameterized query và quyền truy cập; không nối filter từ input |
| Alert/email | Template encoding theo HTML/text và giới hạn field |

Ví dụ log viewer:

~~~js
// An toàn khi mục tiêu là hiển thị văn bản.
messageCell.textContent = event.message;
sourceCell.textContent = event.source;
~~~

Không làm:

~~~js
// Không an toàn: nội dung log được parse thành HTML.
messageCell.innerHTML = event.message;
~~~

Log có thể chứa payload XSS do attacker cố tình gửi trước đó. Khi analyst mở dashboard, một sink không an toàn có thể biến log thành stored XSS trong chính hệ thống giám sát. Vì vậy, hệ thống log và dashboard cũng phải được xem là ứng dụng xử lý dữ liệu không tin cậy.

## 10. Bảo vệ terminal và công cụ vận hành

Một số log được xem qua terminal, SSH session, CI output hoặc công cụ hỗ trợ. Escape sequence có thể thay đổi màu, di chuyển con trỏ, xóa nội dung hoặc tạo liên kết/chuỗi hiển thị gây hiểu nhầm. Một số terminal hỗ trợ OSC sequence có thể tương tác với clipboard hoặc mở liên kết tùy cấu hình.

Khi hiển thị trường không tin cậy trong terminal:

- Escape hoặc biểu diễn control character thay vì gửi nguyên byte điều khiển.
- Vô hiệu hóa hoặc loại bỏ ANSI/OSC sequence từ dữ liệu không tin cậy.
- Giới hạn chiều dài và số dòng.
- Không cho input điều khiển màu/severity hoặc tiền tố tin cậy của log.
- Giữ nguyên bản gốc chỉ trong kho lưu trữ hạn chế nếu cần phục vụ điều tra và có chính sách rõ.

Đừng nhầm màu do terminal render với severity thực của event. Severity phải là field do logger và ứng dụng chọn, không phải chuỗi màu hoặc prefix do input quyết định.

## 11. Exception và stack trace có thể chứa input

Exception từ parser, database, filesystem hoặc HTTP client đôi khi nhúng trực tiếp dữ liệu đầu vào vào message. Ví dụ lỗi parse có thể trích một đoạn JSON; lỗi path có thể chứa tên file; lỗi SQL có thể chứa query hoặc parameter.

Không ghi nguyên exception vào mọi log channel:

~~~js
// Có thể lộ dữ liệu đầu vào hoặc chi tiết nội bộ.
logger.error(error);
~~~

Thay vào đó, phân loại lỗi và chọn trường:

~~~js
logger.error({
  event: "upload.processing.failed",
  requestId: context.requestId,
  operation: "document.convert",
  errorClass: classifyError(error),
  errorCode: safeErrorCode(error),
  outcome: "failed"
}, "Upload processing failed");
~~~

classifyError và safeErrorCode phải ánh xạ sang enum nội bộ; không trả nguyên error.message, error.stack, error.path hoặc error.query nếu chưa được review. Nếu cần stack trace để debug, gửi vào hệ thống chẩn đoán có quyền truy cập hạn chế, redaction và retention ngắn hơn; không đưa vào response công khai.

## 12. Logging pipeline và quyền truy cập

Log có thể đi qua nhiều thành phần: application logger, stdout, container runtime, agent, message queue, collector, indexer, object storage, SIEM và dashboard. Mỗi bước có thể biến đổi, thêm metadata hoặc lưu một bản sao.

Rà soát toàn bộ pipeline:

- Xác định nơi log được serialize và nơi parse lại.
- Tắt debug logging của framework/driver nếu nó ghi raw payload hoặc secret.
- Bảo đảm collector không tách record sai khi gặp newline.
- Giới hạn quyền đọc, tìm kiếm, export và quản trị log.
- Mã hóa khi truyền/lưu theo chính sách nền tảng.
- Đặt retention và xóa tự động; tránh giữ log vô thời hạn.
- Ghi audit cho thao tác truy cập/export log nhạy cảm.
- Dùng correlation ID do server tạo để liên kết event thay vì sao chép payload giữa các service.

Không phải ai có quyền vận hành ứng dụng cũng cần quyền xem toàn bộ nội dung log production. Dùng role và phân vùng theo môi trường/tenant khi cần. Redaction trong dashboard không xóa bản raw đã được collector lưu trước đó.

## 13. Rate limit và chống log flooding

Một attacker có thể tạo hàng nghìn request lỗi hoặc gửi payload lớn để làm tăng tốc độ ghi log. Log flooding có thể tăng chi phí, lấp đầy disk, gây nghẽn collector và che khuất sự cố thật.

Các biện pháp:

- Rate limit theo endpoint, actor hoặc tín hiệu phù hợp.
- Dedupe event lặp lại và tổng hợp counter theo khoảng thời gian.
- Giới hạn kích thước event và số field.
- Dùng queue có quota, backpressure và chính sách drop có kiểm soát.
- Ưu tiên lưu security signal có giá trị; ghi metric tổng hợp cho noise thường gặp.
- Cảnh báo khi tỷ lệ drop, queue lag, disk usage hoặc event volume vượt ngưỡng.

Không drop im lặng mọi log khi hệ thống quá tải. Cần metric về số event bị sample/drop và bảo đảm các event bảo mật quan trọng có đường lưu phù hợp. Sampling phải được thiết kế theo loại event; ví dụ không nên sample mất toàn bộ sự kiện thay đổi quyền hoặc truy cập dữ liệu nhạy cảm.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Nối trực tiếp URL hoặc username vào dòng log | CR/LF có thể giả mạo record | Structured logging và serialization đúng format |
| Chỉ xóa CR/LF | Bỏ sót control character, Unicode separator và escape sequence | Chính sách theo format và sink |
| Tự nối JSON bằng chuỗi | Quote/backslash/control character phá cấu trúc | JSON serializer chuẩn |
| Dùng input làm event name hoặc key | Attacker thay đổi schema và tạo cardinality cao | Key và event name tĩnh |
| Log toàn bộ request hoặc exception | Rò rỉ token, PII, SQL và path | Allowlist field, reason code và redaction |
| Tin structured logging tự bảo vệ mọi viewer | Dashboard/terminal vẫn có thể diễn giải dữ liệu chủ động | Encode ở từng sink |
| Hiển thị log bằng innerHTML | Payload cũ có thể trở thành stored XSS | textContent hoặc HTML encoding |
| Cho raw input làm metric label | Cardinality explosion và chi phí cao | Route template, enum và bucket |
| Ghi không giới hạn | Attacker gây log flooding hoặc cạn disk | Field limit, rate limit, quota và aggregation |
| Chỉ redaction ở giao diện | Secret vẫn nằm trong collector hoặc export | Không thu thập secret từ đầu; kiểm tra toàn pipeline |

## 15. Kiểm thử log injection và redaction

Kiểm thử cần xác nhận dữ liệu không tin cậy không thể tạo record giả, phá JSON, thao túng terminal hoặc thực thi trong dashboard. Dùng fixture an toàn, không thử trên log production.

Ma trận kiểm thử:

| Input thử nghiệm | Kết quả mong đợi |
|---|---|
| Chuỗi chứa CR/LF | Không tạo record log giả hoặc thêm dòng ngoài schema |
| Tab, NUL và control character | Được escape/loại bỏ theo policy; parser vẫn đọc được |
| U+0085, U+2028, U+2029 | Không phá ranh giới record của format đích |
| ANSI/OSC escape sequence | Không thay đổi terminal hoặc tạo hành vi ngoài ý muốn |
| Quote, backslash và delimiter | JSON/key-value record vẫn parse đúng |
| Chuỗi rất dài | Bị giới hạn/cắt có đánh dấu; không gây log flood |
| Key/event name do client gửi | Không ảnh hưởng schema hoặc severity |
| Password/token marker giả | Không xuất hiện trong log, trace, alert hoặc export |
| HTML/script marker trong message | Dashboard hiển thị như text, không tạo DOM node hoặc chạy script |
| URL có query nhạy cảm | Query/fragment được redaction theo policy |
| Exception chứa input | Log chỉ có error class/code đã chọn |
| Nhiều event lặp lại | Rate limit/dedupe hoạt động và có metric drop/sample |

Sau khi ghi fixture, kiểm tra cả file log thô, event sau collector, truy vấn dashboard, terminal output và export. Đừng chỉ kiểm tra chuỗi log ở unit test; pipeline có thể parse rồi serialize lại theo cách khác. Dùng marker giả như TEST_TOKEN_DO_NOT_LOG để xác nhận redaction trên mọi lớp.

## 16. Checklist review

- [ ] Mọi trường có nguồn từ request, file, tích hợp hoặc exception được xem là không tin cậy.
- [ ] Event name, severity, logger name và field key được ứng dụng kiểm soát.
- [ ] Structured logging dùng serializer chuẩn; không tự nối JSON hoặc record line.
- [ ] CR/LF, Unicode line separator và control character được xử lý theo format đích.
- [ ] Terminal output loại bỏ/escape ANSI và OSC sequence không tin cậy.
- [ ] Không ghi password, cookie, token, API key, secret hoặc raw request body.
- [ ] Exception được phân loại; không serialize toàn bộ object hoặc message thô.
- [ ] Field có giới hạn độ dài, số lượng, độ sâu và cardinality.
- [ ] Input không được dùng làm metric label hoặc partition key tùy ý.
- [ ] Log viewer render nội dung như text và encode theo HTML context.
- [ ] CSV, email, alert, syslog và các sink khác có encoding/format riêng.
- [ ] Collector, APM, tracing và debug logger không tự thu thập dữ liệu ngoài chính sách.
- [ ] Log có quyền truy cập, mã hóa, retention và audit export phù hợp.
- [ ] Có rate limit, dedupe, quota, backpressure và metric cho log drop.
- [ ] Có test CR/LF, Unicode, control sequence, secret marker và stored XSS trong viewer.

## Kết luận

Bảo vệ log khỏi dữ liệu được attacker kiểm soát cần giữ ranh giới giữa dữ liệu và cấu trúc event ở mọi tầng. Dùng structured logging với key cố định, serializer chuẩn, field allowlist, redaction và giới hạn kích thước; xử lý CR/LF, Unicode separator và control sequence theo định dạng log. Không ghi raw request, secret hoặc exception chưa kiểm soát. Khi xem log, encode theo context HTML, terminal, CSV hoặc alert tương ứng vì log viewer cũng là một ứng dụng xử lý dữ liệu không tin cậy. Kiểm thử toàn pipeline từ logger tới collector và dashboard để ngăn log forging, log flooding, rò rỉ dữ liệu và stored XSS.
