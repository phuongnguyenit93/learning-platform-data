# Chống log injection và giả mạo dòng log

Log là một phần của bằng chứng vận hành và kiểm toán. Hệ thống dùng log để điều tra sự cố, theo dõi truy cập, phát hiện hành vi bất thường và tái dựng chuỗi sự kiện. Nếu dữ liệu do người dùng kiểm soát được ghi trực tiếp vào log mà không xử lý theo định dạng đích, người dùng có thể chèn dòng mới, giả mạo mức độ nghiêm trọng, làm sai lệch timestamp hiển thị hoặc phá vỡ cấu trúc mà log collector dùng để phân tích. Đây là nhóm lỗi thường gọi là log injection hoặc log forging.

Nguồn dữ liệu có thể gây vấn đề không chỉ là ô nhập liệu. Username, tên file upload, URL, query string, User-Agent, header chuyển tiếp, tên thiết bị, nội dung webhook và thông báo từ dịch vụ bên ngoài đều có thể chứa ký tự điều khiển hoặc delimiter bất thường. Một giá trị trông vô hại trong giao diện vẫn có thể tạo ra record giả khi được ghi vào log dạng dòng.

Cách phòng thủ là ghi log có cấu trúc bằng logger và serializer được duy trì, giữ dữ liệu không tin cậy trong field riêng, escape theo đúng định dạng đích khi cần log văn bản thuần, và để timestamp, severity, event name cùng các metadata tin cậy do hệ thống tạo. Không nối chuỗi thủ công thành log record. Cũng cần bảo vệ toàn bộ pipeline từ ứng dụng tới collector, dashboard, terminal và file export.

## 1. Log injection và log forging là gì?

Log injection xảy ra khi dữ liệu không tin cậy được đưa vào log theo cách làm thay đổi cách record được phân tách, diễn giải hoặc hiển thị. Log forging là trường hợp kẻ tấn công lợi dụng điều đó để tạo nội dung trông như một sự kiện log khác, ví dụ giả một lần đăng nhập thành công, che giấu cảnh báo thật hoặc làm sai lệch chuỗi kiểm toán.

Ví dụ ứng dụng ghi một dòng văn bản:

~~~text
2026-12-12T10:00:00Z INFO login_failed username=guest
~~~

Nếu username chứa ký tự xuống dòng, log có thể bị biến thành hai dòng vật lý:

~~~text
2026-12-12T10:00:00Z INFO login_failed username=guest
2026-12-12T10:00:01Z INFO admin_login_success username=admin
~~~

Dòng thứ hai chỉ là dữ liệu do client chèn vào, nhưng người đọc hoặc công cụ phân tích có thể hiểu nhầm nó là một sự kiện độc lập. Kẻ tấn công không nhất thiết phải thực thi code; chỉ cần làm sai lệch bằng chứng, gây nhiễu cảnh báo hoặc khiến đội vận hành điều tra sai hướng.

Các tác động thường gặp:

- Giả mạo sự kiện xác thực, phân quyền hoặc giao dịch.
- Chèn nhiều dòng để che khuất sự kiện thật trong log viewer.
- Làm hỏng parser hoặc pipeline ingest vì record không còn đúng định dạng.
- Giả mạo timestamp, severity, hostname hoặc tên dịch vụ trong phần text.
- Chèn ký tự terminal control để làm thay đổi cách log hiển thị.
- Tạo log volume lớn nhằm tăng chi phí lưu trữ và làm giảm khả năng phát hiện.
- Gây lỗi truy vấn, dashboard, alert hoặc báo cáo kiểm toán.

Log injection thường bị xem nhẹ vì dữ liệu “chỉ được ghi log”. Trên thực tế, log có thể được dùng làm căn cứ ra quyết định vận hành, bảo mật, tuân thủ và ứng cứu sự cố. Tính toàn vẹn của log là một phần của tính toàn vẹn hệ thống.

## 2. Nguồn dữ liệu không tin cậy trong log

Bất kỳ giá trị nào có thể bị client, người dùng, dịch vụ ngoài hoặc tiến trình khác kiểm soát đều cần được xem là không tin cậy khi ghi log.

| Nguồn | Ví dụ | Rủi ro |
|---|---|---|
| Form/API input | username, display name, comment | CR/LF, delimiter, ký tự điều khiển |
| URL | path, query string, fragment được ứng dụng ghi nhận | Dòng mới, ký tự phân tách, dữ liệu nhạy cảm |
| HTTP headers | User-Agent, Referer, X-Forwarded-For | Nội dung giả mạo hoặc rất dài |
| File upload | filename, archive entry name, metadata | Ký tự điều khiển, Unicode gây nhầm lẫn |
| Dịch vụ ngoài | webhook payload, error message, callback field | Nội dung không tuân theo quy ước nội bộ |
| Database cũ | dữ liệu nhập từ hệ thống trước | Có thể chứa giá trị chưa từng được chuẩn hóa |
| Process output | stdout/stderr của tool | Có thể phản chiếu input hoặc chứa control sequence |
| Message queue | event do producer khác gửi | Producer có thể lỗi hoặc bị xâm phạm |

Không tin một giá trị chỉ vì nó đã đi qua API gateway, database hoặc message broker. Những thành phần này thường chuyển tiếp dữ liệu; chúng không nhất thiết xác nhận dữ liệu phù hợp với định dạng log.

Các header như X-Forwarded-For chỉ nên được xem là metadata mạng đáng tin khi request đến từ proxy được cấu hình tin cậy và proxy đã ghi đè header do client gửi. Nếu ứng dụng ghi nguyên header client-controlled vào log như địa chỉ IP đã xác minh, kẻ tấn công có thể giả mạo nguồn truy cập.

## 3. Ký tự và cấu trúc có thể phá vỡ log

### CR và LF

Carriage return (CR) và line feed (LF) là các ký tự xuống dòng. Nếu log dùng một dòng cho mỗi sự kiện, dữ liệu chứa CR/LF có thể kết thúc record hiện tại và bắt đầu một dòng khác. Nên biểu diễn chúng thành chuỗi escape trong field hoặc dùng serializer có cấu trúc.

### Tab và delimiter

Một số log dùng tab, dấu phẩy, dấu chấm phẩy, dấu pipe hoặc khoảng trắng để phân tách field. Nếu dữ liệu chứa delimiter mà không được quote/escape theo grammar, parser có thể đọc sai cột hoặc field. CSV, TSV và log dạng key=value đều có quy tắc riêng; không có một cách replace chung áp dụng cho mọi định dạng.

### Ký tự điều khiển và terminal escape

Ký tự ESC và các control sequence có thể đổi màu, xóa dòng, di chuyển con trỏ hoặc làm terminal hiển thị khác với byte thực tế. Một log viewer dạng terminal có thể bị đánh lừa ngay cả khi không có newline. Cần escape control characters khi đưa dữ liệu không tin cậy vào console hoặc terminal.

### Unicode và ký tự định hướng hiển thị

Một số ký tự Unicode như line separator, paragraph separator hoặc bidi controls có thể khiến nội dung hiển thị khác thứ tự byte hay tạo cảm giác dòng/đoạn bị chia tách. Điều này đặc biệt quan trọng với log chứa tên file, domain, identifier hoặc nội dung đa ngôn ngữ. Không nên xóa Unicode hợp lệ một cách tùy tiện; cần hiển thị/escape các ký tự điều khiển hoặc ký tự định hướng có thể gây nhầm lẫn theo chính sách viewer.

### Độ dài bất thường

Một field rất dài có thể làm log viewer khó đọc, vượt giới hạn record hoặc tạo chi phí ingest/lưu trữ lớn. Giới hạn độ dài theo field, cắt có đánh dấu và lưu reference tới bản ghi chi tiết được kiểm soát nếu thực sự cần điều tra.

## 4. Ưu tiên structured logging

Structured logging ghi mỗi sự kiện thành một object có field riêng thay vì ghép tất cả thành một câu văn tự do. Logger sẽ serialize object thành định dạng như JSON Lines hoặc một schema sự kiện đã định nghĩa.

Ví dụ event:

~~~json
{
  "timestamp": "2026-12-12T10:00:00Z",
  "level": "warn",
  "event": "auth.login_failed",
  "request_id": "req-7f31",
  "username": "guest",
  "source_ip": "203.0.113.20"
}
~~~

Nếu username chứa CR hoặc LF, JSON serializer chuẩn sẽ biểu diễn control character theo dạng escape trong JSON string. Record vẫn là một JSON object trên một dòng vật lý, miễn là logger ghi một JSON document cho mỗi event và pipeline không tự giải mã rồi nối chuỗi sai cách.

Structured logging mang lại các lợi ích:

- Field dữ liệu không bị nhầm với timestamp, level hoặc event name.
- Collector có thể parse theo schema rõ ràng.
- Truy vấn và lọc theo field dễ hơn.
- Có thể áp dụng redaction theo tên field.
- Không cần tự nối delimiter hoặc tự quote từng giá trị.
- Có thể kiểm tra schema và giới hạn kiểu dữ liệu.

Structured logging không tự động an toàn nếu ứng dụng vẫn tự tạo JSON bằng nối chuỗi, formatter sau đó flatten field không escape, hoặc collector parse rồi ghi lại theo định dạng dễ bị injection. Cần dùng serializer chuẩn ở mỗi ranh giới định dạng.

### Ví dụ JavaScript

~~~javascript
logger.warn({
  event: "auth.login_failed",
  requestId,
  username: userSuppliedName,
  sourceIp: trustedClientIp
});
~~~

Logger có cấu hình JSON serializer sẽ encode các field thành một JSON record. Không dùng một chuỗi message đã nối dữ liệu không tin cậy nếu mục tiêu là giữ field có cấu trúc.

### Ví dụ Python

~~~python
logger.info(
    "request_completed",
    extra={
        "event": "http.request_completed",
        "request_id": request_id,
        "route": route_template,
        "client_name": client_name,
    },
)
~~~

Cách truyền extra chỉ tạo structured output nếu formatter/handler thực sự serialize các field theo schema. Python logging formatter mặc định có thể vẫn tạo text line; cần cấu hình JSON formatter hoặc structured logging library. Không giả định chỉ vì field được truyền riêng thì output cuối cùng tự động an toàn.

## 5. JSON Lines và một event trên mỗi record

JSON Lines (JSONL/NDJSON) thường dùng một JSON object trên mỗi dòng vật lý. Đây là định dạng phù hợp cho log ingest nếu mọi event được serialize bằng JSON serializer chuẩn.

Các quy tắc:

- Tạo một object cho mỗi event.
- Dùng JSON serializer của runtime hoặc logging framework.
- Không tự ghép chuỗi JSON bằng dấu nháy và dấu phẩy.
- Không ghi raw newline bên trong JSON string.
- Không nối nhiều object hoặc fragment theo cách làm hỏng ranh giới record.
- Kiểm tra collector parse được mỗi dòng thành đúng một object.
- Giữ schema nhất quán giữa các phiên bản dịch vụ.

Ví dụ ghi một record:

~~~javascript
const event = {
  timestamp: new Date().toISOString(),
  level: "info",
  event: "file.upload_rejected",
  filename: untrustedFilename
};

process.stdout.write(JSON.stringify(event) + "\n");
~~~

JSON.stringify escape các control character cần thiết trong JSON string. Tuy vậy, ví dụ này chỉ an toàn khi object được tạo từ field có cấu trúc, không có custom serializer nguy hiểm, và downstream giữ nguyên record boundary. Nếu một agent đọc JSON rồi xuất field filename vào terminal hoặc text log, field đó lại cần encoding theo sink mới.

Không dùng JSON stringify một lần rồi decode toàn bộ log ở collector trước khi tách record. Việc decode escape quá sớm có thể biến chuỗi CR/LF trong field trở lại thành ký tự xuống dòng thật, làm mất ranh giới record ở bước tiếp theo.

## 6. Khi phải ghi log văn bản thuần

Một số hệ thống cũ hoặc thiết bị chỉ nhận plain text. Khi đó, mỗi field không tin cậy cần được encode theo đúng grammar của log format.

Ví dụ một dòng key=value:

~~~text
event=login_failed username=guest source=203.0.113.20
~~~

Nếu field có khoảng trắng, dấu bằng, quote, CR/LF hoặc delimiter, parser cần quy tắc quote/escape xác định. Tốt nhất dùng formatter hoặc thư viện của định dạng log. Không tự chọn một ký tự thay thế mà không xem xét cách consumer parse.

Nếu hệ thống chỉ cần một dòng text đơn giản, có thể escape control characters trước khi chèn field:

~~~javascript
function escapeSingleLineLogField(value) {
  return String(value)
    .replace(/\\/g, "\\\\")
    .replace(/\r/g, "\\r")
    .replace(/\n/g, "\\n")
    .replace(/\t/g, "\\t")
    .replace(/\u001b/g, "\\u001b")
    .replace(/[\u0000-\u001f\u007f-\u009f]/g, ch =>
      "\\u" + ch.codePointAt(0).toString(16).padStart(4, "0")
    )
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

Đây là ví dụ minh họa cho một field plain text một dòng, không phải formatter tổng quát cho CSV, syslog hay mọi log format. Hàm này cũng cần chính sách riêng cho bidi controls nếu log viewer có thể hiển thị chúng gây nhầm lẫn. Đừng gọi escape function nhiều lần; double escaping có thể làm khó tìm kiếm và điều tra.

Một lựa chọn tốt hơn là ghi dữ liệu vào field JSON có cấu trúc, rồi để formatter chuẩn xử lý serialization. Nếu buộc phải tạo text log, áp dụng encoding ở ranh giới output, không sửa dữ liệu gốc dùng cho nghiệp vụ.

## 7. Không dùng input làm format string

Ngoài log forging, một số API logging hoặc thư viện native hỗ trợ format string. Nếu dữ liệu không tin cậy được dùng trực tiếp làm format string, các placeholder hoặc specifier có thể bị diễn giải theo cú pháp định dạng.

Không làm:

~~~c
printf(user_input);
~~~

Nên dùng format string cố định và truyền dữ liệu như argument:

~~~c
printf("%s", user_input);
~~~

Với logger, dùng template cố định hoặc structured fields:

~~~javascript
logger.info("User profile updated", {
  displayName: userSuppliedName
});
~~~

Parameterized logging giúp tách template khỏi dữ liệu, nhưng không đảm bảo chống log forging nếu formatter vẫn xuất raw newline từ field vào một text record. Vẫn cần structured serialization hoặc output encoding theo sink.

## 8. Metadata của sự kiện phải do hệ thống kiểm soát

Một log record có thể chứa dữ liệu client-controlled và metadata do hệ thống tạo. Không để client quyết định metadata có ảnh hưởng đến cách diễn giải hoặc độ tin cậy của event.

Các field nên được tạo từ nguồn tin cậy:

| Field | Nguồn nên dùng | Không nên làm |
|---|---|---|
| timestamp | Clock của host hoặc logging service | Lấy timestamp do request gửi rồi dùng làm thời điểm xác thực |
| level/severity | Mức cố định theo nhánh code | Cho client truyền level tùy ý |
| event name/code | Constant hoặc enum trong ứng dụng | Dùng chuỗi event do client cung cấp |
| service/environment | Deployment configuration | Lấy từ header hoặc body |
| request ID | Gateway tin cậy hoặc ID do server sinh | Tin header client gửi nếu chưa xác minh |
| actor ID | Danh tính đã xác thực từ security context | Dùng username chưa xác minh làm actor identity |
| source IP | Socket peer hoặc proxy chain đã xác minh | Ghi X-Forwarded-For bất kỳ như IP thật |
| route | Route template của framework | Ghi raw URL chứa token/query nhạy cảm |

Dữ liệu client-controlled vẫn có thể được ghi vào field riêng như requested_username hoặc user_agent, nhưng phải đánh dấu đúng nguồn và escape theo định dạng. Không dùng field đó để quyết định level, loại event hoặc kết luận xác thực thành công.

Nếu cần ghi timestamp từ hệ thống bên ngoài, lưu nó ở field riêng như source_timestamp và không thay timestamp nhận sự kiện do logger tạo. Khi điều tra, người đọc có thể phân biệt thời điểm hệ thống ghi nhận với thời điểm bên ngoài khai báo.

## 9. Chọn dữ liệu log theo allowlist và giảm thiểu thông tin

Không phải mọi input đều cần được ghi lại. Log toàn bộ request body, header hoặc file metadata làm tăng nguy cơ lộ dữ liệu và log injection.

Nên thiết kế event schema theo allowlist:

- Ghi route template thay vì URL đầy đủ nếu query string có thể chứa token.
- Ghi loại lỗi hoặc mã lỗi thay vì raw error message từ dịch vụ ngoài.
- Ghi identifier đã xác minh thay vì toàn bộ object.
- Ghi kích thước, loại file đã xác minh và kết quả scan thay vì toàn bộ metadata tùy ý.
- Ghi request ID để liên kết các sự kiện thay vì sao chép payload giữa nhiều log.
- Chỉ ghi field cần cho vận hành, bảo mật hoặc kiểm toán.

Không ghi hoặc phải redact trước khi log:

- Password, OTP, recovery code.
- Session ID, cookie, access token, refresh token.
- Authorization header và API key.
- Secret, private key và credential.
- Dữ liệu thanh toán hoặc thông tin cá nhân không cần thiết.
- Request/response body chứa dữ liệu nhạy cảm.

Redaction phải được áp dụng ở nhiều tầng: application logger, reverse proxy, tracing agent, message broker và SIEM. Nếu chỉ redact trong ứng dụng nhưng proxy vẫn ghi Cookie header, credential vẫn có thể bị lộ.

## 10. Escape theo sink: log file, syslog, terminal và dashboard

Không có một kiểu encoding duy nhất an toàn cho mọi đích log. Mỗi sink có grammar và cách hiển thị khác nhau.

| Sink | Rủi ro | Cách xử lý |
|---|---|---|
| JSONL | Raw newline hoặc JSON tự ghép làm hỏng record | JSON serializer, một object mỗi dòng |
| Plain text file | CR/LF và delimiter tạo dòng/field giả | Formatter đúng grammar, escape control characters |
| Syslog | Delimiter/header/structured data bị phá | Syslog library tuân thủ protocol, không nối header thủ công |
| Terminal/console | ANSI escape, control và bidi gây giả mạo hiển thị | Escape control sequence, dùng viewer an toàn |
| Dashboard/web UI | HTML injection hoặc bidi làm người đọc hiểu nhầm | Render text, HTML encode, hiển thị ký tự điều khiển rõ |
| CSV export | Delimiter, quote và công thức spreadsheet | CSV serializer; áp dụng chính sách chống formula injection khi mở bằng spreadsheet |
| SIEM/query language | Field value làm hỏng query hoặc parser | Dùng field binding và query parameter, không ghép query |

Nếu một field được đọc từ JSONL rồi hiển thị trong dashboard, phải encode theo HTML context ở dashboard. JSON serialization không tự bảo vệ HTML sink. Tương tự, log đã escape cho terminal không thể dùng lại như dữ liệu gốc cho JSON hoặc CSV mà không giải mã/serialize đúng quy trình.

### Terminal và ANSI control sequence

Ký tự ESC có thể làm terminal đổi màu, ẩn hoặc xóa nội dung, thay đổi title hoặc thực hiện hành vi terminal tùy môi trường. Khi hiển thị giá trị không tin cậy trong terminal, nên escape control characters hoặc dùng log viewer không diễn giải terminal sequence. Không bật màu bằng cách ghép ANSI trực tiếp với dữ liệu không tin cậy.

### CSV và spreadsheet

Khi export log sang CSV, dùng thư viện CSV để quote delimiter, quote và newline. Nếu file sẽ được mở bằng spreadsheet, các cell bắt đầu bằng ký tự có thể được spreadsheet hiểu là công thức cần được xử lý theo chính sách chống CSV/formula injection. Đây là rủi ro ở bước export/viewer, khác với việc tạo dòng giả trong log gốc.

## 11. Xử lý multiline event và stack trace

Không phải mọi log nhiều dòng đều là injection. Stack trace, exception hoặc audit detail có thể tự nhiên chứa nhiều dòng. Vấn đề là pipeline phải phân biệt một event nhiều dòng hợp lệ với nhiều event độc lập.

Các cách xử lý:

- Ưu tiên ghi stack trace trong một field JSON string; serializer sẽ escape newline trong field.
- Nếu định dạng text yêu cầu multiline, dùng framing/marker rõ ràng và parser có hỗ trợ multiline event.
- Gắn event ID hoặc correlation ID để nhóm các dòng thuộc cùng sự kiện.
- Không cho dữ liệu người dùng tự tạo prefix hoặc marker bắt đầu event.
- Giới hạn kích thước stack trace và message.
- Không nối raw multiline input vào đầu log record.

Không loại bỏ mọi newline khỏi stack trace nếu việc đó làm mất thông tin điều tra. Hãy serialize nó như một field, hoặc dùng multiline parser được cấu hình rõ ràng. Đối với dữ liệu người dùng như comment hoặc filename, nên giữ trong field và biểu diễn newline dưới dạng escape.

## 12. Log collector và pipeline ingest

Bảo vệ ở ứng dụng có thể bị vô hiệu nếu thành phần tiếp theo parse hoặc format lại dữ liệu không an toàn.

Một pipeline thường có dạng:

~~~text
Application logger
      |
      v
stdout / file / syslog
      |
      v
Agent hoặc collector
      |
      v
Queue / transport
      |
      v
Parser và enrichment
      |
      v
Storage / SIEM
      |
      v
Dashboard / alert / export
~~~

Ở mỗi bước cần kiểm tra:

- Record boundary được giữ nguyên.
- JSON được parse đúng một lần theo schema.
- Không unescape CR/LF rồi ghi field thành dòng text mới.
- Enrichment không cho field không tin cậy ghi đè timestamp, severity hoặc service identity.
- Parser lỗi không làm rơi hoặc ghép nhầm các event.
- Dashboard hiển thị field như text.
- Export CSV/terminal có encoding riêng.
- Quyền truy cập và retention phù hợp với độ nhạy cảm của log.

Không dùng dữ liệu trong log làm cấu hình parser hoặc tên index nếu chưa kiểm tra. Ví dụ, client không nên được quyền chọn index, tenant, severity hoặc alert category chỉ bằng cách cung cấp field có cùng tên. Collector cần phân biệt metadata do agent xác thực với dữ liệu event do ứng dụng nhận từ client.

## 13. Giới hạn kích thước và chống log flooding

Log injection có thể kết hợp với log flooding. Một giá trị đầu vào rất dài hoặc nhiều request lặp lại có thể làm tăng dung lượng, chi phí ingest và thời gian truy vấn.

Các giới hạn nên có:

- Maximum length theo từng field.
- Maximum event size.
- Rate limit cho event có thể bị client kích hoạt.
- Sampling cho telemetry tần suất cao, nhưng không loại bỏ audit event bắt buộc.
- Queue có giới hạn và backpressure.
- Chính sách drop/overflow rõ ràng, có metric báo mất log.
- Retention và quota theo service/tenant.
- Tránh label cardinality cao từ raw user input.

Khi cắt field, ghi rõ đã truncate và có thể kèm original length. Không cắt giữa một encoding sequence rồi tạo chuỗi khó parse. Với audit event quan trọng, không âm thầm bỏ record khi queue đầy; cần alert và cơ chế lưu bền phù hợp.

## 14. Kiểm thử log injection

Test cần xác nhận cả record boundary lẫn cách dữ liệu hiển thị ở sink cuối.

| Trường hợp | Input thử nghiệm | Kết quả mong đợi |
|---|---|---|
| CR/LF | Field có carriage return và line feed | Không tạo record vật lý giả |
| Tab/delimiter | Field có tab, pipe, comma, quote | Parser vẫn đọc đúng field |
| Control characters | NUL, ESC, C0/C1 | Được escape hoặc từ chối theo policy |
| Unicode separators | Line/paragraph separator | Không làm sai ranh giới event |
| Bidi controls | Ký tự định hướng trái/phải | Viewer hiển thị rõ hoặc escape |
| Rất dài | Field vượt giới hạn | Bị truncate/từ chối có đánh dấu |
| Duplicate metadata | Input cố cung cấp level/timestamp/event | Metadata hệ thống không bị ghi đè |
| JSONL | Newline bên trong string field | Mỗi dòng vật lý vẫn là một JSON object |
| Multiline exception | Stack trace nhiều dòng | Một event có framing/correlation rõ |
| Terminal output | ESC và control sequence | Không thay đổi giao diện terminal |
| CSV export | Delimiter, quote, newline và cell formula marker | CSV hợp lệ; spreadsheet policy được áp dụng |
| Secret leakage | Cookie, token, password trong input | Redaction trước khi ghi log |
| Collector round-trip | Ingest rồi parse/serialize lại | Field và record boundary được giữ đúng |

### Ví dụ test JSON Lines

~~~javascript
const input = "guest\r\nINFO fake_event=true";
const line = JSON.stringify({
  level: "warn",
  event: "auth.login_failed",
  username: input
});

assert.equal(line.includes("\r"), false);
assert.equal(line.includes("\n"), false);

const parsed = JSON.parse(line);
assert.equal(parsed.username, input);
~~~

Test này xác minh serializer giữ CR/LF bên trong giá trị JSON đã escape và round-trip vẫn khôi phục đúng dữ liệu. Nó không chứng minh mọi downstream viewer đều an toàn; cần kiểm tra cả collector và dashboard.

### Kiểm tra plain text

Với plain text formatter, ghi field có CR/LF, ESC và delimiter rồi xác nhận output vẫn chỉ tạo một record theo framing đã chọn. Kiểm tra parser đọc lại đúng giá trị hoặc đúng representation đã escape. Không chỉ đếm dòng bằng mắt; nên dùng parser/test harness để xác nhận số event.

### Kiểm tra format string

Nếu code có API nhận format string, test rằng format template là constant và input chỉ được truyền như dữ liệu. Static analysis hoặc code review có thể tìm các lời gọi dùng user input làm format argument.

## 15. Xử lý lỗi và logging failure

Không nên để lỗi logging làm ứng dụng tự động ghi raw input ra một sink khác. Ví dụ JSON formatter thất bại rồi fallback sang nối chuỗi plain text có thể tái tạo đúng lỗ hổng vừa được ngăn chặn.

Thiết kế cần quy định:

- Nếu field không serialize được, bỏ field đó hoặc ghi event lỗi tối thiểu có mã định danh.
- Không fallback sang raw string.
- Có metric cho logging failure, dropped event và queue saturation.
- Không để logger đệ quy log lỗi của chính logger bằng payload đầy đủ.
- Không block request vô hạn vì log sink chậm.
- Với audit log bắt buộc, dùng queue/storage bền và xử lý lỗi theo yêu cầu nghiệp vụ.
- Giữ request ID để liên kết sự kiện mà không sao chép payload nhạy cảm.

Logging failure policy cần cân bằng tính sẵn sàng với yêu cầu audit. Một số sự kiện bảo mật bắt buộc phải được ghi bền trước khi hoàn tất thao tác; các telemetry thông thường có thể có chính sách sampling hoặc drop có giám sát. Quyết định này cần được nêu rõ trong thiết kế.

## 16. Checklist triển khai

- [ ] Mọi input từ client, header, file, webhook và process output được coi là không tin cậy khi log.
- [ ] Dùng structured logging và serializer chuẩn thay vì nối chuỗi log thủ công.
- [ ] Mỗi JSONL record là một object trên một dòng vật lý.
- [ ] CR/LF, delimiter và control characters không thể tạo record hoặc field giả.
- [ ] Field plain text được encode theo đúng grammar của sink.
- [ ] Terminal escape và bidi controls được hiển thị/escape theo chính sách viewer.
- [ ] Không dùng input làm format string.
- [ ] Timestamp, severity, event name, service identity và request ID đến từ nguồn tin cậy.
- [ ] Header proxy chỉ được tin sau khi xác minh proxy chain.
- [ ] Log schema dùng allowlist field và giới hạn độ dài.
- [ ] Password, cookie, token, key và dữ liệu nhạy cảm được redact.
- [ ] Multiline stack trace có framing rõ và không bị nhầm với event mới.
- [ ] Collector không unescape rồi ghép field thành record text không an toàn.
- [ ] Dashboard render field như text; CSV/terminal export có encoding riêng.
- [ ] Có giới hạn event size, rate, queue và retention.
- [ ] Logging failure không fallback sang raw input.
- [ ] Test bao phủ CR/LF, delimiter, control, Unicode, long input, metadata spoofing và pipeline round-trip.

Chống log injection cần bảo vệ ranh giới giữa một sự kiện và dữ liệu nằm bên trong sự kiện. Structured logging với serializer chuẩn là lựa chọn mặc định; với plain text, phải escape theo grammar của sink. Metadata xác định danh tính và mức độ sự kiện phải do hệ thống tạo, còn dữ liệu người dùng nằm trong field riêng, có giới hạn và được redact khi cần. Cuối cùng, kiểm thử toàn bộ đường đi từ ứng dụng tới collector, dashboard, terminal và export để bảo đảm dữ liệu không thể giả mạo record hoặc làm sai lệch bằng chứng vận hành.
