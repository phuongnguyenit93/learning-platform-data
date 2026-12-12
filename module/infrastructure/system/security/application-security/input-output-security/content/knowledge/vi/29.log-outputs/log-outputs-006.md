# Escape khi log viewer render HTML

Log viewer thường hiển thị dữ liệu do nhiều thành phần trong hệ thống tạo ra: request, response, header, user agent, exception, tên file, nội dung message, event và metadata từ dịch vụ bên ngoài. Một phần dữ liệu này có thể do người dùng kiểm soát. Nếu log viewer đưa nội dung đó vào HTML mà không encode theo đúng context, một dòng log có thể trở thành stored XSS: payload được ghi vào log trước, sau đó chạy mã khi nhân viên mở trang xem log.

Log là dữ liệu để quan sát và điều tra, không phải HTML đáng tin cậy. Việc dữ liệu đã được ghi vào hệ thống logging, parse thành JSON hoặc lấy từ database không làm nó an toàn để render. Cần giữ dữ liệu ở dạng text, dùng template auto-escaping hoặc DOM API an toàn, và chỉ cho phép HTML đã được sanitize theo allowlist khi sản phẩm thực sự cần rich text.

Bài học này thuộc phạm vi bảo vệ output cho log. Trọng tâm là escape đúng context khi log viewer render HTML, tránh stored XSS qua dữ liệu log, giữ chức năng tìm kiếm/highlight an toàn và kiểm thử toàn bộ luồng từ lúc ghi log tới lúc trình duyệt hiển thị.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích stored XSS trong log viewer và vì sao log là nguồn dữ liệu không tin cậy.
- Phân biệt HTML text, HTML attribute, URL, JavaScript và JSON context.
- Dùng textContent, text node và template auto-escaping để hiển thị log.
- Tránh innerHTML, document.write và raw HTML cho nội dung log.
- Thiết kế chức năng highlight, filter và expand log mà không tạo HTML từ chuỗi.
- Hiểu vì sao JSON serialization hoặc HTML escaping ở lúc ingest không thay thế encoding lúc render.
- Dùng sanitizer HTML theo allowlist nếu cần rich text.
- Cách ly log viewer bằng origin, cookie, CSP và quyền truy cập phù hợp.
- Kiểm thử log độc hại qua pipeline ingestion, storage, API và browser.

## 1. Log viewer là một bề mặt XSS

Log viewer thường được nhân viên vận hành, hỗ trợ, bảo mật hoặc quản trị sử dụng. Trang này có thể hiển thị dữ liệu từ hàng nghìn nguồn và đôi khi chạy trong cùng origin với ứng dụng nội bộ. Nếu log viewer render một field như HTML, dữ liệu đó có thể tác động tới DOM và thực thi hành vi trong phiên trình duyệt của người xem.

Một kịch bản điển hình:

1. Người dùng gửi request có một giá trị chứa markup hoặc nội dung đặc biệt.
2. Ứng dụng ghi giá trị đó vào access log, audit log hoặc application log.
3. Log pipeline lưu trữ và cung cấp lại bản ghi qua API.
4. Log viewer nhận dữ liệu rồi đưa chuỗi vào HTML parser.
5. Khi nhân viên mở trang, browser diễn giải nội dung như markup thay vì text.

Đây là stored XSS vì dữ liệu độc hại được lưu trước và kích hoạt ở lần xem sau. Người tạo payload có thể không có quyền truy cập log viewer; họ chỉ cần khiến hệ thống ghi dữ liệu của mình vào log mà nhân viên có quyền xem.

### 1.1 Vì sao log không đáng tin chỉ vì nó đến từ hệ thống nội bộ?

Log có thể chứa:

- URL path, query string và fragment do client gửi.
- Header như User-Agent, Referer và custom header.
- Tên file upload hoặc tên tài nguyên.
- Nội dung form, comment hoặc search term.
- Error message từ dịch vụ bên ngoài.
- Dữ liệu webhook và message queue.
- Tên user, tenant, device hoặc integration.
- Chuỗi do một service khác ghi lại mà không validate.
- Metadata từ thư viện, proxy hoặc infrastructure.

Một service nội bộ có thể ghi lại nguyên văn dữ liệu từ Internet. Vì vậy, ranh giới tin cậy phải dựa trên nguồn gốc và policy, không dựa trên nơi lưu trữ.

### 1.2 Log viewer có thể có quyền cao

Nhân viên mở log viewer có thể đang đăng nhập vào hệ thống nội bộ với quyền rộng. Nếu payload chạy trong origin đó, nó có thể tác động tới phiên làm việc hoặc dữ liệu mà người xem có quyền truy cập, tùy các lớp bảo vệ khác.

Không dựa vào việc log viewer chỉ dành cho nhân viên. Nội dung do người ngoài kiểm soát vẫn có thể đi vào qua request, upload, webhook hoặc tên tài nguyên.

## 2. Escape tại thời điểm render

Output encoding phải được thực hiện tại sink cuối cùng, nơi dữ liệu được đưa vào một context cụ thể. Một giá trị có thể được dùng trong HTML text ở trang này, HTML attribute ở trang khác hoặc URL trong link. Mỗi context có quy tắc riêng.

Ví dụ, một chuỗi đã được HTML-escape trước khi lưu log có thể hiển thị đúng trong một trang HTML nhưng lại hiển thị entity literal trong JSON export hoặc bị encode hai lần ở giao diện khác. Nếu một tầng decode lại để sửa hiển thị, dữ liệu có thể trở nên nguy hiểm ở một sink khác.

Quy tắc:

- Lưu log dưới dạng dữ liệu, ưu tiên structured fields.
- Không biến log message thành HTML trong quá trình ingest.
- Khi render, xác định context cụ thể và encode tại sink.
- Dùng framework auto-escaping hoặc DOM API giữ dữ liệu ở dạng text.
- Không dùng raw HTML chỉ vì dữ liệu đã được escape ở một bước trước.
- Không decode entity tùy tiện trước khi render.

### 2.1 HTML text context

Nếu mục tiêu là hiển thị nội dung log như văn bản, dùng text node hoặc textContent:

~~~js
const message = logEntry.message;
const target = document.querySelector("#log-message");

target.textContent = message;
~~~

Browser hiển thị dấu nhỏ hơn, dấu nháy và các ký tự đặc biệt như nội dung văn bản. Chuỗi không được parse thành element hoặc attribute.

Trong framework, dùng interpolation thông thường hoặc text binding có auto-escaping. Không dùng API chèn HTML thô cho một field log.

### 2.2 HTML attribute context

Nếu log viewer cần đặt dữ liệu vào title, aria-label hoặc data attribute, dùng binding có tên thuộc tính cố định:

~~~js
const row = document.createElement("div");
row.setAttribute("title", logEntry.message);
row.textContent = logEntry.message;
~~~

Tên attribute do ứng dụng kiểm soát. Không cho dữ liệu log quyết định tên attribute, đặc biệt là event handler như thuộc tính bắt đầu bằng on.

Attribute encoding chỉ bảo vệ cú pháp HTML. Nó không xác minh ý nghĩa của thuộc tính. Nếu gán href hoặc src từ log data, cần URL validation riêng; tốt nhất không tạo link có thể điều hướng từ dữ liệu log tùy ý.

### 2.3 URL context

Log viewer đôi khi biến URL trong log thành link để tiện điều tra. Không đưa nguyên URL không tin cậy vào href.

Nếu chức năng link là cần thiết:

- Parse URL bằng URL parser.
- Chỉ cho phép scheme phù hợp, thường là https và http theo policy.
- Cân nhắc chỉ cho phép host hoặc domain trong allowlist.
- Từ chối javascript:, data:, file: và custom scheme không cần thiết.
- Không tự động điều hướng hoặc tải tài nguyên khi render log.
- Dùng rel phù hợp khi mở tab mới.
- Hiển thị URL gốc dưới dạng text đã encode.

URL validation và HTML attribute encoding là hai kiểm soát riêng. Một URL được encode đúng trong attribute vẫn có thể dẫn tới scheme hoặc host không được phép.

### 2.4 JavaScript và JSON context

Không nhúng trực tiếp log message vào đoạn JavaScript bằng cách nối chuỗi. Nếu cần cung cấp dữ liệu cho client, trả JSON qua API với Content-Type phù hợp và dùng JSON serializer chuẩn.

JSON serialization không phải HTML encoding. Nếu nhúng JSON vào script block trong HTML, cần helper script-safe của framework để tránh HTML parser nhận diện chuỗi đóng script. Ưu tiên tải log qua API JSON riêng thay vì nhúng log body vào executable script.

Không dùng eval để parse log data hoặc cấu hình. Dùng JSON.parse rồi runtime validation.

## 3. Những sink cần tránh trong log viewer

Các API sau có thể đưa chuỗi vào HTML parser hoặc JavaScript engine:

| Sink | Vì sao nguy hiểm | Lựa chọn an toàn hơn |
|---|---|---|
| innerHTML | Parse chuỗi thành HTML | textContent, createTextNode, createElement |
| outerHTML | Parse chuỗi để thay phần tử | DOM API có cấu trúc |
| insertAdjacentHTML | Parse chuỗi rồi chèn markup | append, appendChild, text node |
| document.write | Ghi dữ liệu vào luồng HTML parser | Tạo node và append |
| eval | Diễn giải chuỗi thành JavaScript | JSON.parse hoặc logic cố định |
| Function constructor | Biên dịch chuỗi thành function | Callback hoặc handler allowlist |
| jQuery html() | Có thể parse HTML string | text() hoặc DOM API |
| Framework raw HTML API | Bỏ qua auto-escaping | Text binding mặc định |

Ví dụ không an toàn:

~~~js
logContainer.innerHTML += "<pre>" + logEntry.message + "</pre>";
~~~

Ví dụ an toàn:

~~~js
const pre = document.createElement("pre");
pre.textContent = logEntry.message;
logContainer.append(pre);
~~~

Không dựa vào việc một loại thẻ script cụ thể có thực thi khi chèn bằng innerHTML hay không. Các thuộc tính, URL và cấu trúc HTML khác vẫn có thể tạo hành vi nguy hiểm.

## 4. Highlight search term mà không tạo HTML

Log viewer thường tô sáng từ khóa tìm kiếm. Một cách làm nguy hiểm là escape một phần chuỗi rồi ghép thẻ mark bằng innerHTML. Cách đó dễ sai khi có nhiều loại ký tự, nhiều match hoặc dữ liệu đã được biến đổi.

Dùng DOM node để tách text và highlight:

~~~js
function appendHighlightedText(container, text, query) {
  if (!query) {
    container.append(document.createTextNode(text));
    return;
  }

  const lowerText = text.toLocaleLowerCase();
  const lowerQuery = query.toLocaleLowerCase();
  let cursor = 0;

  while (cursor < text.length) {
    const matchIndex = lowerText.indexOf(lowerQuery, cursor);

    if (matchIndex === -1) {
      container.append(
        document.createTextNode(text.slice(cursor))
      );
      break;
    }

    if (matchIndex > cursor) {
      container.append(
        document.createTextNode(text.slice(cursor, matchIndex))
      );
    }

    const mark = document.createElement("mark");
    mark.textContent = text.slice(
      matchIndex,
      matchIndex + query.length
    );
    container.append(mark);

    cursor = matchIndex + query.length;
  }
}
~~~

Ví dụ này minh họa việc tạo node text và mark riêng. Trong production, cần xác định quy tắc case folding, Unicode normalization, locale và cách xử lý match chồng lấp. Dù thuật toán tìm kiếm thay đổi, dữ liệu vẫn phải được gán qua textContent hoặc createTextNode.

Không tạo HTML string từ prefix, match và suffix rồi đưa vào innerHTML.

## 5. Render log có cấu trúc

Log viewer nên nhận dữ liệu có cấu trúc thay vì một chuỗi HTML hoàn chỉnh. Ví dụ record:

~~~json
{
  "timestamp": "2026-12-12T10:30:00Z",
  "level": "warning",
  "service": "account-api",
  "requestId": "req_82b1d4",
  "message": "Request rejected",
  "fields": {
    "path": "/profile",
    "userAgent": "Example browser",
    "reason": "Invalid input"
  }
}
~~~

UI tạo từng vùng hiển thị từ field đã biết:

- Timestamp hiển thị bằng text.
- Level dùng enum và class CSS cố định.
- Service name hiển thị bằng text.
- Request ID hiển thị bằng text hoặc link nội bộ được tạo từ route cố định.
- Message và field value hiển thị bằng text.
- Object lồng nhau được trình bày bằng component đệ quy có giới hạn độ sâu.

Không nhận một field html hoặc renderedMessage từ log pipeline rồi coi nó là markup đáng tin cậy.

### 5.1 Kiểm soát object lồng nhau

Log fields có thể là object hoặc array. Khi render:

- Giới hạn độ sâu và số phần tử.
- Kiểm tra kiểu dữ liệu trước khi hiển thị.
- Tạo component cho object, array, string, number và boolean.
- Không gọi toString hoặc custom formatter tùy ý trên object không tin cậy nếu có thể chạy logic ngoài dự kiến.
- Không serialize object rồi đưa vào innerHTML.
- Không cho key của object trở thành tên HTML tag hoặc attribute.
- Redact field nhạy cảm trước khi đưa vào UI.

Một object lồng nhau có thể chứa token hoặc dữ liệu cá nhân. Encoding đúng không thay thế redaction và authorization.

## 6. Auto-escaping trong template engine

Nếu log viewer dùng server-side template, bật auto-escaping cho HTML và giữ interpolation ở chế độ thông thường.

Ví dụ khái niệm:

~~~html
<pre>{{ log.message }}</pre>
~~~

Trong template engine có auto-escaping, giá trị được encode cho HTML text context. Cú pháp cụ thể tùy engine và cấu hình.

Tránh các cơ chế bỏ qua escaping:

- raw hoặc safe filter.
- mark_safe.
- Html.Raw.
- Template helper trả SafeString.
- Framework API chèn HTML thô.
- Component có thuộc tính tương tự dangerouslySetInnerHTML.

Không đánh dấu log data là safe chỉ vì nó đến từ database hoặc log collector. Nếu một field được lưu dưới dạng HTML đã sanitize theo policy riêng, cần biết chính xác sanitizer, context và thời điểm xử lý trước khi cho phép render raw.

### 6.1 Double encoding và decode sai chỗ

Double encoding xảy ra khi dữ liệu được encode nhiều lần cho cùng context. Ví dụ ký tự ampersand có thể hiển thị thành chuỗi entity literal nếu encode hai lần.

Giải pháp không phải là tắt auto-escaping hoặc decode mọi entity trước khi render. Hãy xác định dữ liệu được lưu ở dạng raw text, để framework encode một lần tại sink.

Nếu hệ thống cũ đã lưu HTML-escaped log, cần migration hoặc adapter có hợp đồng rõ. Không decode các giá trị đó theo cách tổng quát rồi đưa vào raw HTML. Xử lý dữ liệu lịch sử như không tin cậy và hiển thị bằng text cho tới khi có quy trình chuyển đổi an toàn.

## 7. Khi nào cần HTML sanitizer?

Một số log viewer có thể hiển thị rich text được tạo bởi hệ thống khác, ví dụ mô tả sự cố có định dạng hoặc nội dung từ một công cụ ticket. Chỉ khi sản phẩm thật sự cần giữ markup mới cân nhắc HTML sanitizer.

Sanitizer cần:

- Parse HTML bằng parser hiểu cấu trúc, không dùng regex.
- Chỉ cho phép thẻ tối thiểu như p, strong, em, ul, ol, li và code nếu cần.
- Chỉ cho phép thuộc tính cần thiết.
- Loại bỏ event handler, script, iframe, object, embed và form.
- Kiểm tra URL scheme trên href.
- Loại bỏ style tùy ý hoặc áp dụng allowlist property/value rất hẹp.
- Giới hạn kích thước và độ sâu.
- Dùng thư viện được duy trì, cập nhật và kiểm thử.

Ví dụ với DOMPurify:

~~~js
const safeFragment = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "code", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

target.innerHTML = safeFragment;
~~~

Đây chỉ là ví dụ minh họa. Cấu hình production cần xác định URL scheme, target/rel, policy cho link ngoài và phiên bản thư viện. Nếu có thể, dùng tích hợp Trusted Types của sanitizer và tạo TrustedHTML từ kết quả đã sanitize. Không tạo identity policy trả nguyên input.

### 7.1 Không tái sử dụng sanitized HTML ở context khác

Sanitized HTML chỉ có ý nghĩa theo policy và sink HTML mà sanitizer hỗ trợ. Không dùng nó làm JavaScript, CSS, URL, SQL hoặc shell argument.

Không sửa chuỗi sau sanitization bằng cách nối thêm dữ liệu không tin cậy. Nếu cần thay đổi nội dung, tạo lại fragment và sanitize lại toàn bộ theo policy.

Nếu chỉ cần hiển thị log message, textContent an toàn và đơn giản hơn sanitizer.

## 8. Escape lúc ghi log và lúc render là hai mục đích khác nhau

Có thể cần chuẩn hóa hoặc encode dữ liệu khi ghi log để bảo vệ định dạng log, nhưng không nên dùng HTML escaping làm định dạng lưu trữ chung.

### 8.1 Log injection qua CR/LF

Một giá trị request chứa newline có thể làm một event log trông giống nhiều dòng hoặc tạo log forging nếu logger ghi chuỗi không cấu trúc.

Biện pháp ở tầng logging:

- Dùng structured logging với field riêng.
- Logger phải serialize newline và control character theo định dạng.
- Giới hạn độ dài field.
- Không nối raw input vào log prefix hoặc format string.
- Gắn request ID và nguồn dữ liệu.
- Redact token, credential và dữ liệu cá nhân.
- Không để user kiểm soát log level, logger name hoặc destination.

Đây là kiểm soát tính toàn vẹn và riêng tư của log. Nó không thay thế HTML output encoding trong viewer.

### 8.2 Không lưu HTML entity như dữ liệu gốc

Nếu logger lưu giá trị đã HTML-escape, các consumer khác như JSON export, CLI, SIEM hoặc hệ thống tìm kiếm có thể hiển thị sai hoặc phải decode. Một tầng decode sai có thể khôi phục payload rồi đưa vào HTML thô.

Ưu tiên:

- Lưu dữ liệu ở dạng structured value phù hợp với schema log.
- Dùng JSON serializer hoặc formatter của logger để bảo vệ định dạng lưu trữ.
- Encode theo context khi render trên HTML viewer.
- Encode riêng khi export sang CSV, terminal hoặc định dạng khác.
- Không giả định một lần escaping dùng được cho mọi consumer.

## 9. URL trong log viewer

Log có thể chứa request URL, redirect target, callback URL hoặc link do người dùng nhập. Việc hiển thị URL dưới dạng text an toàn; việc biến nó thành link cần policy riêng.

Nếu tạo link:

1. Parse URL bằng URL API.
2. Xác định scheme được phép.
3. Kiểm tra hostname nếu chỉ cho phép một số domain.
4. Từ chối credentials trong URL.
5. Không tự động fetch URL để tạo preview.
6. Gán href bằng DOM property sau validation.
7. Dùng rel phù hợp khi mở tab mới.
8. Hiển thị URL gốc dưới dạng text để người xem kiểm tra.

Không tự động tạo link từ mọi chuỗi bắt đầu bằng http hoặc https bằng regex. Một URL có thể có hostname giả mạo, credentials hoặc encoding gây nhầm lẫn. Log viewer cũng không nên trở thành công cụ SSRF bằng cách tự fetch URL trong log.

## 10. Quyền truy cập và dữ liệu nhạy cảm trong log

Output encoding ngăn dữ liệu trở thành markup hoặc script. Nó không ngăn người xem có quyền đọc dữ liệu nhạy cảm.

Trước khi render log:

- Kiểm tra người dùng có quyền xem service, tenant, environment và log category.
- Redact token, cookie, password, authorization header và secret.
- Giới hạn field hiển thị theo vai trò và mục đích.
- Không trả toàn bộ raw event nếu UI chỉ cần một số field.
- Phân biệt quyền tìm kiếm, xem chi tiết, export và tải raw log.
- Ghi audit cho thao tác export hoặc truy cập log nhạy cảm.
- Giới hạn thời gian lưu và số lượng record có thể truy vấn.

Một log viewer an toàn cần cả authorization, data minimization và output encoding. Ba kiểm soát này giải quyết các rủi ro khác nhau.

### 10.1 Không để XSS trở thành đường truy cập log khác

Nếu viewer hỗ trợ mở raw event, download JSON hoặc xem context xung quanh, các endpoint đó cũng phải kiểm tra quyền. Không giả định người dùng đã xem được một dòng log thì được phép xem mọi event liên quan hoặc toàn bộ file log.

## 11. Cách ly log viewer

Nếu kiến trúc cho phép, cân nhắc phục vụ log viewer hoặc nội dung log từ origin riêng biệt, tách cookie và credential khỏi ứng dụng nội bộ quan trọng.

Các biện pháp bổ sung:

- Không chia sẻ cookie session với domain phục vụ nội dung log không tin cậy.
- Dùng cookie HttpOnly, Secure và SameSite phù hợp.
- Áp dụng CSP nghiêm ngặt cho viewer.
- Không dùng unsafe-inline hoặc unsafe-eval nếu không cần.
- Cân nhắc Trusted Types để kiểm soát DOM XSS sink.
- Không nhúng log raw vào script.
- Hạn chế quyền API của viewer theo least privilege.
- Cân nhắc sandbox cho preview nội dung đặc biệt.
- Tách chức năng tải raw file khỏi trang render HTML.

Cách ly origin làm giảm tác động của lỗi, nhưng không thay thế escaping. Một XSS trong origin riêng vẫn có thể đọc dữ liệu mà viewer được phép tải.

## 12. Content Security Policy và Trusted Types

CSP có thể hạn chế script được phép chạy và giảm tác động của một số lỗi XSS. Log viewer nên dùng policy phù hợp với asset và framework thực tế.

Cân nhắc:

- script-src giới hạn nguồn script.
- Không cho unsafe-eval nếu không có nhu cầu đã đánh giá.
- Dùng nonce hoặc hash cho inline script nếu cần.
- object-src 'none'.
- base-uri 'none' hoặc giới hạn chặt.
- frame-ancestors theo chính sách nhúng.
- connect-src giới hạn API mà viewer cần.
- report-to hoặc report-uri theo hệ thống thu thập violation.

Trusted Types có thể buộc một số DOM sink yêu cầu TrustedHTML thay vì chuỗi thường trên browser hỗ trợ. Policy phải gọi sanitizer thực sự. Không tạo policy identity để chuyển mọi chuỗi thành trusted.

CSP và Trusted Types là defense in depth. Không dùng chúng làm lý do tiếp tục render log data bằng innerHTML.

## 13. Kiểm thử log viewer end-to-end

Kiểm thử cần đi qua toàn bộ đường dữ liệu:

1. Tạo log entry từ nguồn đầu vào không tin cậy trong môi trường test.
2. Xác nhận logger lưu dữ liệu có cấu trúc, không phá record.
3. Xác nhận API trả dữ liệu theo quyền và schema.
4. Mở log viewer bằng browser automation.
5. Kiểm tra DOM sau khi render.
6. Xác nhận dữ liệu hiển thị như text, không tạo element hoặc event handler.
7. Kiểm tra search highlight, expand, filter và export.
8. Kiểm tra CSP/Trusted Types violation.
9. Kiểm tra log cũ đã lưu trước khi thay đổi viewer.
10. Kiểm tra quyền truy cập và redaction.

Không chỉ test component với một chuỗi mẫu. Payload có thể đi qua nhiều lớp transform trước khi tới browser.

### 13.1 Nhóm dữ liệu cần thử

- Dấu nhỏ hơn, dấu lớn hơn, ampersand và dấu nháy.
- Chuỗi giống thẻ HTML và event handler.
- CR, LF, tab và control character.
- URL có scheme hoặc hostname không được phép.
- Unicode, combining mark và ký tự bidi.
- Chuỗi rất dài và object lồng sâu.
- JSON có array, null và nested object.
- Error message từ service ngoài.
- User-Agent, Referer và query string.
- Field chứa token hoặc secret giả để xác nhận redaction.

Dùng payload kiểm thử không có side effect và chỉ trong môi trường kiểm soát. Kết quả cần xác nhận không có DOM node ngoài dự kiến, không có script execution, không có request tài nguyên bất ngờ và không có dữ liệu nhạy cảm lộ ra.

### 13.2 Assertion trên DOM

Ví dụ Playwright:

~~~ts
test("log message is rendered as text", async ({ page }) => {
  await page.goto("/internal/logs/test-event");

  const message = page.locator("[data-testid=log-message]");
  await expect(message).toContainText("<sample>");
  await expect(message.locator("img, script, iframe")).toHaveCount(0);
});
~~~

Selector và fixture cần khớp ứng dụng. Test nên kiểm tra cả text hiển thị lẫn DOM con thực tế. Nếu chỉ kiểm tra HTML string hoặc response JSON, có thể bỏ sót lỗi phát sinh ở bước render.

### 13.3 Test không có network side effect

Theo dõi request trong browser để xác nhận log payload không tạo image, script, stylesheet hoặc navigation ngoài dự kiến. Điều này đặc biệt hữu ích khi viewer có URL auto-link hoặc preview.

## 14. Các lỗi triển khai thường gặp

- **Coi log là dữ liệu nội bộ đáng tin:** log có thể chứa input do Internet kiểm soát.
- **Dùng innerHTML để render message:** browser parse log thành markup.
- **Escape khi ghi log rồi đánh dấu safe:** dữ liệu có thể đi qua consumer khác hoặc bị decode.
- **Dùng JSON.stringify như HTML encoder:** JSON hợp lệ không có nghĩa HTML-safe.
- **Highlight bằng nối HTML string:** match hoặc phần còn lại có thể tạo markup.
- **Cho field log điều khiển tên attribute:** có thể tạo event handler hoặc thay đổi DOM.
- **Auto-link mọi URL bằng regex:** URL không được kiểm tra scheme/host.
- **Dùng raw/safe/mark_safe để sửa hiển thị:** bỏ qua auto-escaping.
- **Sanitize bằng regex:** không xử lý đầy đủ HTML parser và malformed markup.
- **Sanitize xong rồi sửa chuỗi:** làm mất bảo đảm sanitizer.
- **Chỉ test dữ liệu mới:** log lịch sử vẫn có thể chứa payload cũ.
- **Chỉ kiểm tra response JSON:** bỏ sót stored XSS khi browser render.
- **Dùng CSP thay cho sửa sink:** policy không loại bỏ nguyên nhân.
- **Không redaction:** dữ liệu vẫn có thể được hiển thị an toàn về cú pháp nhưng lộ secret.
- **Không kiểm tra quyền export/raw log:** người xem có thể lấy nhiều dữ liệu hơn UI cần.

## 15. Checklist trước khi phát hành

- [ ] Log được coi là dữ liệu không tin cậy, kể cả khi đến từ hệ thống nội bộ.
- [ ] Logger dùng structured fields và xử lý CR/LF/control characters.
- [ ] Log viewer hiển thị message bằng textContent hoặc template auto-escaping.
- [ ] Không dùng innerHTML, outerHTML, insertAdjacentHTML hoặc document.write cho log text.
- [ ] Không dùng eval hoặc Function để xử lý log data.
- [ ] HTML attribute có tên cố định; dữ liệu không điều khiển event handler.
- [ ] URL trong log chỉ thành link sau khi parse và validate scheme/host.
- [ ] Search highlight tạo DOM node, không nối HTML string.
- [ ] Nested object được render theo schema và có giới hạn depth/size.
- [ ] Không serialize entity hoặc raw event không giới hạn vào viewer.
- [ ] Không lưu HTML-escaped text làm định dạng log chung.
- [ ] Auto-escaping được bật và không bị bypass bởi raw/safe helper.
- [ ] Rich HTML chỉ dùng khi cần và qua sanitizer allowlist cập nhật.
- [ ] Sanitized output không bị sửa hoặc tái sử dụng ở context khác.
- [ ] Secret và dữ liệu cá nhân được redact trước khi hiển thị.
- [ ] Authorization được áp dụng cho search, detail, export và raw log.
- [ ] CSP và Trusted Types được cấu hình như lớp phòng thủ bổ sung.
- [ ] Log viewer được cách ly origin/cookie nếu kiến trúc yêu cầu.
- [ ] Browser test kiểm tra DOM, script execution và network side effect.
- [ ] Test bao gồm log cũ, URL, header, error message và Unicode.
- [ ] Không có dữ liệu nhạy cảm trong response, cache hoặc telemetry ngoài policy.

## Kết luận

Log viewer là một bề mặt stored XSS vì log có thể chứa dữ liệu do người dùng hoặc dịch vụ ngoài kiểm soát. Hãy lưu log dưới dạng structured data và render nội dung bằng textContent hoặc template auto-escaping. Không đưa message vào innerHTML, không tạo link URL tùy ý và không nối chuỗi HTML để highlight. Nếu cần rich text, dùng sanitizer theo allowlist và giữ kết quả trong đúng HTML context. Kết hợp authorization, redaction, CSP, Trusted Types, cách ly origin và browser test end-to-end. Escape tại thời điểm render theo context cuối cùng giúp dữ liệu log luôn được trình bày như dữ liệu, không trở thành markup hoặc mã thực thi.
