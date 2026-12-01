# Reject control characters: từ chối ký tự điều khiển trong HTTP Header và CRLF

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **control characters**, phân biệt CR (`U+000D`), LF (`U+000A`), NUL, HTAB, DEL và các nhóm C0/C1; hiểu vì sao chúng nguy hiểm khi một giá trị chưa tin cậy được dùng trong HTTP headers.
2. Phân biệt **HTTP message framing** với **giá trị dữ liệu**: CRLF có vai trò tách dòng header trong HTTP/1.1, còn nội dung người dùng chỉ được phép là một giá trị đã được kiểm tra.
3. Nhận diện các đường gây **CRLF injection**, **HTTP response splitting**, header injection, log forging và những tác động có thể có như thay đổi response headers hoặc cache behavior.
4. Thực hiện chiến lược **reject control characters** ở ranh giới thích hợp, thay vì chỉ xóa ký tự, thay thế bằng khoảng trắng hay tự escape một số dấu chấm.
5. Thiết kế kiểm tra **theo kiểu trường và ngữ cảnh**: header name, header value, redirect target, `Content-Disposition` filename, cookie, custom headers và dữ liệu chỉ nên nằm trong JSON body.
6. Phân biệt tầng **URL/JSON decoding, Unicode normalization, HTTP/1.1–2–3** và hành vi của framework/proxy; không coi chuỗi `%0d%0a` hoặc `\\r\\n` là CRLF trước khi thực sự decode.
7. Viết unit/integration tests chứng minh một input không hợp lệ **bị từ chối trước khi set header**, không tạo thêm headers và không làm thay đổi cấu trúc HTTP response.

Bài thuộc chương **Header và CRLF** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; đi kèm các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm ở đây là nguyên tắc **Reject control characters**: nếu một trường được dùng làm **giá trị header một dòng** thì dữ liệu chứa ký tự điều khiển trái hợp đồng phải bị từ chối, không được nâng thành cấu trúc của giao thức.

## 1. HTTP header và ranh giới giữa giá trị với cú pháp giao thức

Trong HTTP/1.1, một response có thể được biểu diễn trên đường truyền dưới dạng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Report-Id: report-42

{"ok":true}
~~~

Phần hiển thị trên là **minh họa văn bản**, không biểu diễn trực tiếp byte CRLF. Trên wire HTTP/1.x, dòng bắt đầu, các field lines và ranh giới kết thúc header section sử dụng sequence **CRLF**, tức bytes `0x0D 0x0A`. Ranh giới giữa HTTP headers và body là một dòng trống theo framing HTTP/1.x.

Trong lập trình ứng dụng, ta thường làm:

~~~javascript
res.setHeader("X-Report-Id", reportId);
~~~

`"X-Report-Id"` là **tên header** do mã nguồn chọn, còn `reportId` là **giá trị**. Lỗi xuất hiện khi một giá trị chứa ký tự điều khiển được trao cho một tầng xử lý có thể diễn giải chúng thành **dấu phân cách header** hoặc khi ứng dụng tự nối raw HTTP header lines.

**Bất biến:** dữ liệu từ người dùng không được quyết định vị trí bắt đầu/kết thúc một dòng header hoặc một header field mới.

### Các tầng phải phân biệt

~~~mermaid
flowchart TD
    A["Request, URL, JSON, database, webhook"] --> B["Decode theo đúng giao thức"]
    B --> C["Validate kiểu/format và reject controls"]
    C --> D{"Giá trị thuộc header nào?"}
    D -->|Allowlisted typed value| E["Framework header/cookie/redirect API"]
    D -->|Chỉ dùng cho text| F["JSON/HTML body theo context"]
    E --> G["HTTP server serialization"]
    G --> H["HTTP proxy / CDN / client"]
~~~

Người nhập có thể điều khiển **giá trị dữ liệu**, nhưng không được điều khiển **cú pháp header** ở bất kỳ tầng nào của sơ đồ.

## 2. Control characters là gì?

Theo hệ ký tự ASCII và Unicode, có các ký tự không được dùng để biểu diễn chữ thông thường mà phục vụ điều khiển dòng, thiết bị, định dạng hoặc giao thức.

| Ký tự/nhóm | Code point | Ý nghĩa | Vấn đề trong header một dòng |
|---|---|---|---|
| **CR** | `U+000D` / `0x0D` | Carriage Return, `\\r` | Thành phần phân cách dòng HTTP/1.x |
| **LF** | `U+000A` / `0x0A` | Line Feed, `\\n` | Thành phần phân cách dòng, có thể ảnh hưởng parser |
| **NUL** | `U+0000` | Null | Có thể gây truncate/khác biệt giữa các tầng |
| **HTAB** | `U+0009` / `\\t` | Tab ngang | Có vai trò hợp lệ trong một số cú pháp HTTP, nhưng thường trái hợp đồng giá trị ứng dụng |
| **VT** | `U+000B` | Tab dọc | Ký tự điều khiển ngoài nội dung một dòng thông thường |
| **FF** | `U+000C` | Form feed | Có thể gây khác biệt parsing/log/display |
| **DEL** | `U+007F` | Delete | Không phải ký tự in được |
| **C0** | `U+0000–U+001F` | 32 ký tự điều khiển đầu tiên | Phần lớn không hợp lệ cho một trường nhãn/header từ user |
| **C1** | `U+0080–U+009F` | Nhóm Unicode C1 control | Có thể gây nhầm lẫn biểu diễn/đường xử lý; chính sách ứng dụng thường chọn từ chối |
| **LS/PS** | `U+2028` / `U+2029` | Unicode Line/Paragraph Separator | Không phải CR/LF, nhưng nên cân nhắc từ chối nếu hợp đồng là chuỗi một dòng |

### Quy tắc của bài

Với trường là **single-line header value do user ảnh hưởng**, bài này sử dụng một chính sách **nghiêm ngặt hơn mức tối thiểu của HTTP**:

~~~text
Reject: U+0000–U+001F, U+007F–U+009F,
        và U+2028/U+2029 nếu hợp đồng yêu cầu đúng một dòng.
~~~

Đây là **application input policy**, không phải tuyên bố rằng từng code point trên đều bị RFC HTTP cấm trong mọi vị trí và mọi phiên bản giao thức.

Ví dụ, **HTAB** có thể hợp lệ ở các vị trí whitespace trong HTTP field syntax và **obs-text** có vai trò tương thích trong HTTP/1.1. Nhưng nếu một API chỉ cấp phép nhận `reportId`, `locale`, `download filename` hoặc `theme`, thì không có lý do cho user nhúng tab, NUL hoặc newline vào trường này. Chính sách hẹp giúp giảm khác biệt parser và nguy cơ log forging.

## 3. CRLF injection và HTTP response splitting

Trong HTTP/1.1, một chuỗi có CRLF có thể mang ý nghĩa **kết thúc field line** nếu tầng serialization không bảo vệ đầu vào. Giả sử ứng dụng tự xây response bằng cách nối raw strings:

~~~javascript
// SAI: mô tả một HTTP serializer tự viết, không dùng production.
const responseText =
  "HTTP/1.1 302 Found\r\n" +
  "Location: " + rawNext + "\r\n" +
  "Cache-Control: no-store\r\n" +
  "\r\n";
~~~

Nếu `rawNext` có chứa CR/LF thực, nó có thể **đóng dòng Location** và mở một dòng khác trong môi trường parser chấp nhận. Dữ liệu không còn là một URL đơn lẻ mà làm thay đổi cấu trúc header.

### Minh họa giá trị kiểm thử không phá hoại

~~~text
next = "/dashboard" + CR + LF + "X-Demo-Injected: yes"
~~~

Ở đây `CR + LF` nghĩa là **hai ký tự điều khiển thực tế**, không phải bốn ký tự nhìn thấy `\\r\\n`. Trong ứng dụng bị lỗi, chuỗi này có thể khiến một field mới xuất hiện trong HTTP/1.x response.

**Lưu ý:** các server/framework hiện đại thường kiểm tra hoặc chặn CR/LF trong header values. Ví dụ Node.js `http.ServerResponse.setHeader()` có validation và sẽ không đơn giản chấp nhận mọi chuỗi. Không suy luận rằng mẫu dữ liệu trên có thể khai thác trên mọi server. Bài học là tránh tạo điều kiện cho **lower-level serializer, proxy hoặc code tùy biến** diễn giải control characters như giao thức.

### Vì sao gọi là response splitting?

Thuật ngữ **HTTP response splitting** thường mô tả khả năng injection làm thay đổi cấu trúc HTTP response, có thể tác động đến:

- Các response headers như `Location`, `Set-Cookie` hoặc cache metadata.
- Ranh giới giữa headers và body trong một số HTTP/1.x parser/serializer bị lỗi.
- Cách proxy, cache hoặc client hiểu các byte nếu nhiều thành phần parse không nhất quán.

Hậu quả thực tế phụ thuộc rất nhiều vào **stack cụ thể**, cách request/response đi qua proxy, header validation, normalization và caching. Không đồng nhất mọi input chứa `\\r\\n` với khai thác thành công hoặc với request smuggling.

## 4. Header injection khác request smuggling và open redirect

Ba khái niệm dễ bị lẫn:

| Vấn đề | Ranh giới bị ảnh hưởng | Điểm phân biệt |
|---|---|---|
| **CRLF/header injection** | Dữ liệu bị hiểu như header delimiters hoặc syntax | Có thể thêm/thay đổi header nếu tầng tạo/parse yếu |
| **HTTP response splitting** | Response framing hoặc nhiều phần của response | Một dạng tác động có thể phát sinh từ header injection |
| **HTTP request smuggling** | Các HTTP parsers bất đồng về message length/framing của **request** | Thường liên quan `Content-Length`, `Transfer-Encoding`, HTTP downgrades; không mặc định là header injection từ `Location` |
| **Open redirect** | Ứng dụng chuyển hướng đến đích không được duyệt | Có thể tồn tại dù URL không có CR/LF |
| **Log forging** | Dữ liệu đổi cấu trúc log entries | Có thể dùng CR/LF khi không đi vào HTTP header |

Một redirect URL như `https://unapproved.example/` có thể là **open redirect** mà không chứa control characters. Ngược lại, một chuỗi chỉ chứa CR/LF nhưng bị framework từ chối sẽ không tự dẫn tới response splitting.

Do đó cần hai chính sách riêng:

1. **Reject controls** trước khi đưa dữ liệu vào single-line header.
2. **Validate destination/format theo ngữ nghĩa** của trường, ví dụ chỉ cho phép relative routes hoặc host nằm trong allowlist.

## 5. Những nguồn dữ liệu có thể dẫn tới header sink

Không chỉ query string trực tiếp mới gây rủi ro. Các field header thường lấy dữ liệu từ:

- Query parameter `next`, `redirect`, `filename`, `language`.
- Request body JSON, form field, multipart filename.
- HTTP request headers được sao chép hoặc phản chiếu, như custom correlation ID.
- Database record do user từng tạo: tên tài liệu, tên tải xuống, tiêu đề báo cáo.
- Thông tin từ OAuth/SAML/SSO hoặc callback URL do cấu hình/đối tác cung cấp.
- Webhook và third-party metadata.
- Email subject/from-name được dùng lại ở HTTP download headers.
- Giá trị tìm thấy trong log, cache, queue hoặc file metadata.
- Nội dung sinh bởi AI/agent được downstream code đem dùng làm header hoặc filename.

Ví dụ lỗi **second-order**:

~~~text
POST /documents
  -> lưu document.title = dữ liệu của user
  -> nhiều ngày sau GET /documents/{id}/download
  -> Content-Disposition: attachment; filename=" + title
~~~

Ngay cả khi lúc lưu đã sử dụng prepared SQL statements, **giá trị title vẫn chưa đáng tin cho header context**. Cần validate lại ở đường download, sử dụng encoder/API `Content-Disposition` đúng cú pháp và bảo vệ resource authorization.

## 6. Reject trước khi dữ liệu tới serializer

**Reject control characters** nghĩa là không chấp nhận giá trị nếu nó chứa ký tự điều khiển trái hợp đồng, thay vì âm thầm sửa nó cho hợp lệ.

~~~text
raw input
  -> parse đúng giao thức
  -> validate kiểu và giá trị sau decode
  -> kiểm có control characters? YES => từ chối
  -> kiểm schema/enum/allowlist/authorization
  -> gọi API tạo header ở framework
~~~

Hành vi mong muốn khi gặp input không hợp lệ:

- Trả lỗi có kiểm soát, ví dụ HTTP `400 Bad Request` đối với request parameter sai cú pháp.
- Không gọi `setHeader`, `redirect`, `send_file` hoặc generic header writer với dữ liệu không hợp lệ.
- Không tự chuyển ký tự newline thành dấu cách rồi dùng làm dữ liệu hợp lệ.
- Không để phần input đã bị từ chối xuất hiện trong response headers khác, log raw hoặc error page không được encode.
- Ghi audit có kiểm soát: tên field và lý do lỗi, không ghi trực tiếp control chars gây log forging.

### Vì sao không chỉ `replaceAll("\r", "").replaceAll("\n", "")`?

Ví dụ:

~~~javascript
// Không phải chiến lược mặc định nên dùng.
const normalized = rawValue
  .replaceAll("\r", "")
  .replaceAll("\n", "");
~~~

Việc **silently strip** có những nhược điểm:

1. Tạo ra giá trị **khác** với ý định của người gửi, có thể gây lỗi business logic hoặc authorization.
2. Che tín hiệu đầu vào không hợp lệ, làm regression tests khó phát hiện.
3. Không xử lý NUL, tab, DEL, C1 hoặc Unicode separators nếu ứng dụng yêu cầu single-line.
4. Dễ dẫn tới sự khác biệt giữa lúc validate, ký/xác thực và lúc sử dụng giá trị.
5. Một bước decode hoặc normalization sau đó vẫn có thể tạo control characters mới.

Nếu nghiệp vụ thật sự muốn chuyển **văn bản nhiều dòng** thành một dòng (ví dụ preview search result), đó là một **transformation có contract rõ** ở tầng dữ liệu. Không nên dùng nó như lý do cho phép mọi chuỗi vào header; đầu ra sau transformation vẫn phải validate theo header policy.

## 7. Phân biệt header names và header values

Trong HTTP, tên field có cú pháp **token** riêng, không phải một chuỗi Unicode tự do. Tên header do ứng dụng quyết định sẽ an toàn hơn nhiều so với cho client lựa chọn.

~~~javascript
// ĐÚNG HƯỚNG: tên header cố định.
response.setHeader("X-Export-Mode", approvedMode);

// RỦI RO/không cần thiết: cả tên header do user chọn.
response.setHeader(request.headerName, request.headerValue);
~~~

Ngay cả nếu `request.headerName` khớp cú pháp token hợp lệ, người dùng vẫn không nên tự quyết định tên `Set-Cookie`, `Content-Length`, `Transfer-Encoding`, `Location` hoặc những security headers khác.

### Đề xuất policy

| Field | Quy tắc |
|---|---|
| Header name | **Hardcode** hoặc exact server-side allowlist |
| Header value | Reject controls + schema của từng field |
| Tên nhãn tự do | Thường đặt vào JSON body/HTML text, không phải custom response header |
| Redirect target | Chọn route/URL đã duyệt; không chỉ kiểm CRLF |
| Download filename | Ràng buộc tên file + serialize theo `Content-Disposition` |
| Cookie | Dùng cookie/session API; không nối raw `Set-Cookie` |
| Response security headers | Giá trị từ cấu hình tin cậy, không từ request |

Nếu một hệ thống tạo custom headers động từ user configuration, phải có một **header schema cụ thể**, không chỉ kiểm “không có CRLF”, vì cú pháp hợp lệ không chứng minh quyền thay HTTP behavior.

## 8. HTAB, obs-fold và các quy tắc HTTP cần hiểu chính xác

Không nên dạy rằng **mọi ký tự tab luôn vi phạm HTTP syntax** trong mọi trường hợp. Trong HTTP/1.1, `SP` và `HTAB` có vai trò ở một số vị trí optional whitespace (`OWS`). Ngoài ra, RFC HTTP mô tả những quy tắc tương thích lịch sử như **obsolete line folding (obs-fold)**, nhưng sender không nên tạo folded field lines theo dạng cũ, và recipients có quy tắc xử lý hoặc từ chối tùy vai trò giao thức.

Tuy nhiên, khi source là user-controlled **single-line business value**, có thể áp dụng quy tắc hẹp:

~~~text
reportId       => [A-Za-z0-9_-] và giới hạn độ dài
locale         => tập locale được duyệt
exportMode     => một trong {"summary", "detail"}
correlationId  => UUID/opaque token đúng schema
filename       => tên file hợp lệ + builder theo RFC
~~~

Khi đó `HTAB`, CR, LF và các controls khác **đều trái hợp đồng**, dù một vài ký tự được chuẩn HTTP cho phép ở vị trí khác.

### Tại sao nên từ chối obs-fold?

Một số proxy/framework cũ có thể xử lý sequence **CRLF + SP/HTAB** như header continuation, trong khi parser khác xem đó là malformed line. Việc dựa vào các cách diễn giải khác nhau có thể tạo bề mặt parsing ambiguity. Với dữ liệu business một dòng, tốt nhất **không để sequence này tới HTTP serializer**.

## 9. URL decoding và JSON decoding: kiểm trên giá trị thực sự dùng

Cùng một ký tự có thể được biểu diễn qua các lớp encoding:

| Nguồn biểu diễn | Dữ liệu nhìn thấy | Sau parse/decoding thích hợp |
|---|---|---|
| JSON string | `"a\\r\\nb"` | Chuỗi có CR + LF |
| URL parameter | `name=a%0D%0Ab` | Có thể thành CR + LF khi URL-decoded |
| URL parameter | `name=a%250D%250Ab` | Sau một lần decode có literal `%0D%0A` |
| Raw Unicode string | Code point `U+000A` | LF thực sự |
| Literal text | Hai ký tự backslash và `n` | **Không phải LF** nếu không có bước diễn giải escape |

Một payload chứa chữ `%0D%0A` **không phải CRLF** nếu nó được giữ nguyên như các ký tự percent, chữ số và chữ cái. Tương tự, các ký tự `\\r\\n` hiển thị nguyên văn không tự là newline. Nguy cơ nằm ở **giá trị sau khi application/parser thực sự chuyển đổi**.

### Quy tắc pipeline

1. Parse URL, JSON hoặc form theo đúng chuẩn một lần ở boundary.
2. Validate giá trị **sau parsing** mà ứng dụng sẽ dùng.
3. Không tự decode lần hai sau validation.
4. Không truyền một string đã validate qua một utility bất ngờ chuyển `%0A`, `\\u000A` hoặc escape khác thành control characters rồi mới set header.
5. Nếu contract yêu cầu URL-encoded payload riêng, hãy định nghĩa decoding đúng tầng và **validate lại sau mỗi phép chuyển đổi có thể thay đổi giá trị**.

Một **regex trên raw request bytes** không đủ để xác định chuỗi cuối cùng có control characters hay không. Điều quan trọng là đường đi của dữ liệu tới **header-writing sink**.

## 10. Unicode: kiểm đúng code points, không chỉ ký tự ASCII

Một hệ thống có thể nhận tên có dấu, emoji và nhiều hệ chữ khác nhau. Việc **từ chối control characters** không đồng nghĩa phải cấm toàn bộ Unicode.

Ví dụ hợp lệ cho một **trường text trong JSON body**:

~~~text
Trần Minh Anh
Lịch làm việc – Tháng 12
Báo cáo 🧩
~~~

Nhưng chuỗi được dùng làm HTTP header có thêm ràng buộc về **cách biểu diễn bytes và cú pháp trường**. Trong HTTP/1.1, field values được định nghĩa ở mức octets; khái niệm `obs-text` không có nghĩa mọi JavaScript Unicode string đều có thể đưa trực tiếp qua mọi HTTP library. HTTP/2 và HTTP/3 có cơ chế representation khác HTTP/1.1.

Quyết định tốt hơn là:

1. **Không đặt arbitrary user-visible text vào custom header** nếu có thể dùng JSON body.
2. Với trường có chuẩn riêng cho Unicode như tên file tải xuống, dùng **builder/encoder phù hợp chuẩn field đó**, không truyền raw Unicode tùy ý.
3. Với header là opaque ID, locale, enum hoặc token, định nghĩa **ASCII allowlist** cụ thể.
4. Nếu business contract cho phép một header value Unicode qua một dạng mã hóa, xác định chính xác cách chuyển text thành bytes và giới hạn sau decoding/normalization.
5. Khi dùng `String.normalize("NFC")`, kiểm trên giá trị cuối cùng; nếu một phép chuyển đổi ở bước sau có thể sinh ký tự bị cấm, validate sau phép chuyển đổi đó.

### Unicode line separators không phải CRLF

`U+2028` (LINE SEPARATOR) và `U+2029` (PARAGRAPH SEPARATOR) **không phải** bytes `0x0D 0x0A`. Không nên tuyên bố rằng chúng mặc định tạo HTTP/1.1 header line. Tuy nhiên, với một **single-line business field**, từ chối chúng là lựa chọn hợp lý để tránh nội dung nhiều dòng giữa các hệ thống hiển thị/log.

Tương tự, C1 code points `U+0080–U+009F` là Unicode control characters; việc chặn nhóm này trong bài là **quy tắc ứng dụng bảo thủ**, không phải danh sách byte bắt buộc của mọi phiên bản HTTP.

## 11. JavaScript: hàm reject control characters rõ ràng

Mẫu validation sau thể hiện **chính sách một dòng của ứng dụng**. Nó kiểm kiểu, độ dài và ký tự điều khiển; nó **chưa thay thế schema riêng cho từng header**.

~~~javascript
// Chính sách strict cho dữ liệu nghiệp vụ một dòng.
const FORBIDDEN_SINGLE_LINE =
  /[\u0000-\u001F\u007F-\u009F\u2028\u2029]/u;

function assertSingleLineValue(value, fieldName, maxLength = 200) {
  if (typeof value !== "string") {
    throw new TypeError(fieldName + " must be a string");
  }
  if (value.length === 0 || value.length > maxLength) {
    throw new RangeError(fieldName + " length is invalid");
  }
  if (FORBIDDEN_SINGLE_LINE.test(value)) {
    throw new TypeError(
      fieldName + " contains control characters"
    );
  }
  return value;
}
~~~

### Vì sao không chỉ kiểm `includes("\\r\\n")`?

Chỉ kiểm cặp CRLF bỏ sót:

- CR đứng riêng hoặc LF đứng riêng.
- NUL, tab, vertical tab, form feed hoặc DEL.
- Những control code points khác trái schema.
- Các trường hợp dữ liệu được decode thêm ở downstream.

Regex trên **giá trị đã parse** ở đây giúp thực hiện chính sách, nhưng không nên được dùng như “sanitizer cho mọi header field”. Sau khi kiểm `assertSingleLineValue`, mỗi field vẫn cần **business allowlist**.

### Header ID hoặc enum cần hẹp hơn nữa

~~~javascript
const REPORT_ID = /^[A-Za-z0-9_-]{1,48}$/;
const EXPORT_MODES = new Set(["summary", "detail"]);

function parseReportId(raw) {
  assertSingleLineValue(raw, "reportId", 48);
  if (!REPORT_ID.test(raw)) {
    throw new TypeError("Invalid report ID");
  }
  return raw;
}

function parseExportMode(raw) {
  assertSingleLineValue(raw, "exportMode", 16);
  if (!EXPORT_MODES.has(raw)) {
    throw new TypeError("Unsupported export mode");
  }
  return raw;
}
~~~

Trong ví dụ này, regex ID hoặc enum đã loại luôn CR/LF. Hàm `assertSingleLineValue` vẫn có giá trị như một **contract dùng chung** và giúp đưa thông điệp lỗi rõ ràng, nhưng không nhất thiết phải kiểm trùng nhiều lần nếu schema hẹp đã đầy đủ. Điều quan trọng là **mọi đường gọi tới header sink đều được kiểm**.

## 12. Node.js/Express: tạo custom header an toàn

Ví dụ endpoint trả báo cáo dạng JSON và một header `X-Export-Mode` từ tập giá trị đã duyệt:

~~~javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "20kb" }));

app.get("/api/reports/:reportId", async (req, res) => {
  let reportId;
  let exportMode;
  try {
    reportId = parseReportId(req.params.reportId);
    exportMode = parseExportMode(
      req.query.mode === undefined
        ? "summary"
        : req.query.mode
    );
  } catch {
    return res.status(400).json({ error: "Invalid request" });
  }

  // Ví dụ: authz phải kiểm reportId thuộc user/tenant.
  const report = await loadAuthorizedReport(req, reportId);
  if (!report) {
    return res.status(404).json({ error: "Not found" });
  }

  // Field name do ứng dụng quyết định; value là enum.
  res.setHeader("X-Export-Mode", exportMode);
  res.setHeader("Cache-Control", "private, no-store");
  return res.json({
    id: reportId,
    mode: exportMode,
    data: report
  });
});
~~~

`loadAuthorizedReport` là hàm nghiệp vụ giả định, bắt buộc xác minh quyền theo report và tenant. `parseExportMode` từ chối cả array/object nếu framework parse query theo dạng phức tạp. Không dùng `String(req.query.mode)` để ép các giá trị bất kỳ thành chuỗi có vẻ hợp lệ.

### Có thể chỉ dựa vào Node.js setHeader không?

Các phiên bản Node.js hiện đại có validation cho header name/value; nếu chứa ký tự không hợp lệ, API có thể ném lỗi. Điều này là **phòng vệ cuối cùng có ích**, nhưng không nên dùng exception ở tầng HTTP như cơ chế validation nghiệp vụ:

- Lỗi có thể xảy ra **sau** nhiều thao tác service/database.
- Một framework/proxy khác hoặc code tự xây response có thể có chính sách khác.
- Exception không được xử lý có thể tạo lỗi 500 thay vì 400.
- Một chuỗi không chứa controls vẫn có thể sai field grammar, ví dụ URL tới host ngoài.

Ứng dụng nên validate tại boundary phù hợp, rồi tiếp tục dùng **framework header APIs**, không tự tạo HTTP lines.

## 13. Redirect: từ chối CRLF và kiểm đích chuyển hướng

Một endpoint `/continue?next=...` có thể chứa cả hai vấn đề: header injection nếu có tầng xử lý yếu và **open redirect** nếu cho phép URL bất kỳ.

Mẫu không nên dùng:

~~~javascript
// SAI: client quyết định toàn bộ redirect target.
res.redirect(req.query.next);
~~~

Ngay cả khi framework chặn CR/LF, `next` vẫn có thể dẫn tới một external destination không được duyệt. Nếu ứng dụng chỉ cần chuyển đến một số trang, hãy cho client gửi **logical route key**:

~~~javascript
const NEXT_ROUTES = Object.freeze({
  dashboard: "/dashboard",
  reports: "/reports",
  settings: "/settings"
});

function approvedNextRoute(rawNext) {
  if (typeof rawNext !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        NEXT_ROUTES, rawNext
      )) {
    throw new TypeError("Invalid next route");
  }
  return NEXT_ROUTES[rawNext];
}

app.post("/continue", (req, res) => {
  let location;
  try {
    location = approvedNextRoute(req.body?.next);
  } catch {
    return res.status(400).json({ error: "Invalid next" });
  }

  // res.redirect dùng path do ứng dụng sở hữu.
  return res.redirect(303, location);
});
~~~

Trong ví dụ, khóa `next` là enum. Một chuỗi có control characters hoặc URL ngoài chính sách không có key tương ứng và bị từ chối. Route values là **constants**, không được nối từ user input.

Nếu sản phẩm bắt buộc dùng URL tùy biến, cần dùng `URL` parser, quy tắc scheme/host/port/path, xử lý URL relative hoặc protocol-relative, và kiểm redirect chains/ownership theo tính năng. Kiểm controls vẫn cần nhưng **không đủ**.

## 14. Content-Disposition: filename là dữ liệu, không phải raw header

Một đường tấn công xuất hiện khi backend xây header download:

~~~javascript
// SAI: fileName lấy từ tên tài liệu của user, được nối vào cú pháp header.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + fileName + '"'
);
~~~

Ngay cả khi Node chặn CR/LF, tên file vẫn có thể chứa dấu nháy, backslash, path separators hoặc ký tự không tương thích với `filename` parameter nếu không serialize đúng. Một header hợp lệ cú pháp cũng không tự ngăn **tên file nguy hiểm** khi client sử dụng.

### Quy trình khuyến nghị

1. Client cung cấp **document ID**, backend kiểm quyền đối với tài liệu.
2. Tên file được lấy từ dữ liệu có schema, giới hạn độ dài và từ chối control characters.
3. Không để raw input quyết định đường dẫn đọc file; document ID được map sang resource server quản lý.
4. Dùng **thư viện/builder Content-Disposition** có xử lý quoted-string, mã hóa tên file không ASCII và các tham số theo chuẩn field.
5. Không nối header string bằng raw input.

Ví dụ Node.js với thư viện `content-disposition` đã được duyệt và cài trong dự án:

~~~javascript
import contentDisposition from "content-disposition";

function buildDownloadDisposition(rawName) {
  if (typeof rawName !== "string") {
    throw new TypeError("Invalid download filename type");
  }
  const name = assertSingleLineValue(
    rawName.normalize("NFC"),
    "downloadName",
    160
  );

  if (
    name === "." ||
    name === ".." ||
    name.includes("/") ||
    name.includes("\\")
  ) {
    throw new TypeError("Invalid download filename");
  }

  // Library chuyên dụng xử lý cú pháp Content-Disposition.
  return contentDisposition(name, {
    type: "attachment"
  });
}

// Sau khi kiểm quyền tải tài liệu và tên file:
res.setHeader(
  "Content-Disposition",
  buildDownloadDisposition(authorizedDocument.downloadName)
);
~~~

`content-disposition` là tên một thư viện ví dụ, **không phải thành phần tích hợp sẵn của Node.js**. Cần quản lý phiên bản và đọc tài liệu version thực tế. Hàm đã kiểm kiểu trước khi chuẩn hóa Unicode và kiểm lại các controls trên giá trị sau NFC. Có thể dùng builder tương đương của framework đang sử dụng; đầu ra vẫn phải được dùng qua `setHeader`/framework API và kiểm thử với các browser mà sản phẩm hỗ trợ.

## 15. Unicode filenames và RFC field-specific encoding

Một số trường HTTP có quy tắc mã hóa riêng. Với `Content-Disposition`, tham số `filename*` thường dùng dạng extended value với charset UTF-8 và percent-encoding theo các RFC liên quan.

Ví dụ dạng minh họa:

~~~http
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''bao-cao.pdf
~~~

Trong triển khai, một filename Unicode có thể cần mã hóa khác ASCII fallback; **không dùng trực tiếp hàm URL encoding hoặc HTML encoding cho toàn bộ field** mà không hiểu grammar `Content-Disposition`.

Không tự ghép `filename*` bằng `encodeURIComponent` rồi coi như hoàn chỉnh: một số ký tự được `encodeURIComponent` để nguyên nhưng có ý nghĩa khác trong extended parameter syntax. Dùng một thư viện header builder chuẩn sẽ giảm nguy cơ lỗi quoting, escaping và tương thích browser.

### Tốt nhất: tạo tên từ server

Nếu tên tải xuống không cần giữ nguyên user-provided title, một cách đơn giản là:

~~~javascript
const downloadName = "report-" + parseReportId(reportId) + ".pdf";
res.setHeader(
  "Content-Disposition",
  contentDisposition(downloadName, { type: "attachment" })
);
~~~

Tên được tạo từ ID ký tự ASCII an toàn và hậu tố hằng số. Đây là thiết kế ít bề mặt hơn so với đưa mọi tên file của user vào header.

## 16. Cookies và Set-Cookie cần API chuyên dụng

Cookie không phải một header string tùy ý. Các thành phần như cookie name, value, Path, Domain, SameSite, Secure và HttpOnly có cú pháp và tác động bảo mật khác nhau.

Mẫu lỗi cần tránh:

~~~javascript
// SAI: cookie value chưa kiểm được nối vào cú pháp Set-Cookie.
res.setHeader(
  "Set-Cookie",
  "session=" + req.body.session + "; Path=/; HttpOnly"
);
~~~

Thay vào đó:

~~~javascript
// Session token phải do server sinh, không lấy từ client.
const sessionToken = createCryptographicallySecureSessionToken();

res.cookie("session", sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/"
});
~~~

`createCryptographicallySecureSessionToken` là hàm giả định thuộc session management, không có sẵn trong Express. Trường `secure: true` yêu cầu HTTPS phù hợp; môi trường development khác có thể cần cấu hình riêng. Cookie API xử lý serialization, nhưng **authorization/session lifecycle** vẫn cần thiết kế đúng.

Đừng cho client chọn cookie name, `Domain` hoặc security flags từ request nếu không có yêu cầu và chính sách rõ ràng. Reject controls là một lớp nhỏ; cookie injection, session fixation và quyền điều khiển cookie attributes là những vấn đề riêng.

## 17. Header với cấu trúc phức tạp cần parser hoặc builder riêng

Một header value không đơn giản chỉ là text. Ví dụ:

| Header | Ý nghĩa/cú pháp | Hướng xử lý |
|---|---|---|
| `Location` | URI reference | Route/URL allowlist và framework redirect API |
| `Content-Disposition` | Disposition type và parameters | Builder có filename encoding |
| `Set-Cookie` | Cookie-pair và attributes | Cookie/session API |
| `Cache-Control` | Danh sách directives | Constants hoặc enum đã duyệt |
| `Content-Type` | Media type và parameters | Enum chuẩn từ server |
| `Access-Control-Allow-Origin` | Origin hoặc wildcard theo policy | CORS middleware/config rõ, không phản chiếu tùy ý |
| `Content-Security-Policy` | Security directives | Static/server trusted policy, không lấy raw user text |
| `Vary` | Header field names | Danh mục names do code xác định |
| `Retry-After` | Delta seconds hoặc HTTP date | Integer/date serialization chính xác |
| `X-Correlation-Id` | Opaque ID theo hợp đồng | UUID/token validation, không phản chiếu mọi request text |

Một header value **không chứa control characters** nhưng có cú pháp sai hoặc vi phạm quyền cấu hình vẫn có thể nguy hiểm. Ví dụ `Access-Control-Allow-Origin` được phản chiếu tùy tiện là một vấn đề **CORS policy**, không tự được giải quyết bởi regex chặn CR/LF.

## 18. HTTP/2 và HTTP/3 không dùng CRLF text framing như HTTP/1.1

HTTP/2 và HTTP/3 truyền header fields bằng các cơ chế binary/framed representations thay vì một chuỗi raw status/header lines phân tách bằng CRLF như HTTP/1.1.

Điều đó **không** có nghĩa cần bỏ validation:

- Các header fields vẫn có quy tắc value/name hợp lệ.
- HTTP/2 có yêu cầu header names dạng lowercase và các ràng buộc với pseudo-headers; thư viện thường quản lý.
- Một proxy hoặc load balancer có thể **chuyển đổi giao thức** giữa HTTP/2/3 và HTTP/1.1 ở một hop khác.
- Dữ liệu người dùng có thể được dùng để tạo headers ở nhiều tầng mà implementation kiểm tra khác nhau.
- Newline trong custom business value vẫn sai hợp đồng và có thể ảnh hưởng logs hoặc consumers sau đó.

Vì vậy chính sách **reject controls theo application field** vẫn có giá trị dù client dùng HTTP/2 hoặc HTTP/3. Không dựa vào giả định rằng “HTTP/2 không có CRLF nên input nào cũng hợp lệ”.

## 19. Reverse proxy/CDN và khác biệt giữa các tầng

Một request/response có thể đi qua:

~~~text
Browser
  -> CDN/WAF
  -> reverse proxy
  -> API gateway
  -> application framework
  -> backend service
~~~

Mỗi tầng có thể:

- Normalize headers/whitespace khác nhau.
- Từ chối, thay thế hoặc đồng nhất một số ký tự.
- Giải mã URL ở vị trí khác.
- Tạo lại `Location`, `Set-Cookie` hay cache fields.
- Chuyển HTTP/2 ↔ HTTP/1.1.
- Thêm headers thông qua config hoặc plugins.

**Không dựa vào một tầng phía trước đã loại CRLF** làm bằng chứng mọi nơi tạo headers bên trong đều an toàn. Với values từ database/webhook, chúng thậm chí có thể không đi qua WAF cho tới khi được ghi ra response.

### Cache poisoning không tự xảy ra chỉ vì có CRLF

Nếu response splitting hoặc header pollution ảnh hưởng cách shared cache hiểu response, có thể phát sinh cache-related impact. Nhưng phải kiểm **cache key, caching directives, trạng thái authentication và parser thực tế**. Không mặc định mọi `X-Demo-Injected` thành công đều dẫn tới cache poisoning.

Ưu tiên các framework/proxy versions được duy trì, không tự nối wire-format HTTP response và kiểm thử trực tiếp trên pipeline gần giống production.

## 20. Python: kiểm tra ký tự điều khiển trước khi tạo header

Trong Python, một giá trị kiểu `str` có thể chứa các code points CR, LF, NUL, C1 hoặc Unicode separators. Một validator strict cho trường một dòng:

~~~python
import re

CONTROL_CHAR = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u2028\u2029]"
)
REPORT_ID = re.compile(r"[A-Za-z0-9_-]{1,48}\Z")


def require_single_line(value: str, field: str, limit: int = 200):
    if not isinstance(value, str):
        raise TypeError(f"{field} must be text")
    if not 1 <= len(value) <= limit:
        raise ValueError(f"{field} length is invalid")
    if CONTROL_CHAR.search(value):
        raise ValueError(f"{field} contains control characters")
    return value


def parse_report_id(value: str):
    require_single_line(value, "report_id", 48)
    if not REPORT_ID.fullmatch(value):
        raise ValueError("Invalid report ID")
    return value
~~~

Ở đây `CONTROL_CHAR` mô tả **policy strict của bài**, không phải một parser tổng quát cho mọi trường HTTP. Lưu ý `\\Z` trong regex Python là anchor cuối chuỗi; `fullmatch` đã ràng buộc toàn bộ nội dung.

Không trộn Unicode normalization, HTML escaping hoặc URL decoding vào hàm validate control chars mà không có hợp đồng rõ: mỗi bước đó giải quyết một bài toán riêng.

### Flask: response header là enum, không phải chuỗi tự do

~~~python
from flask import Flask, jsonify, request

app = Flask(__name__)
ALLOWED_MODES = {"summary", "detail"}


@app.get("/reports/<report_id>")
def get_report(report_id):
    try:
        report_id = parse_report_id(report_id)
        raw_mode = request.args.get("mode", "summary")
        mode = require_single_line(raw_mode, "mode", 16)
        if mode not in ALLOWED_MODES:
            raise ValueError("Unknown mode")
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid request"}), 400

    # get_authorized_report là hàm nghiệp vụ do ứng dụng triển khai.
    report = get_authorized_report(request, report_id)
    if report is None:
        return jsonify({"error": "Not found"}), 404

    response = jsonify({
        "id": report_id,
        "mode": mode,
        "report": report,
    })
    response.headers["X-Export-Mode"] = mode
    response.headers["Cache-Control"] = "private, no-store"
    return response
~~~

`get_authorized_report` phải kiểm user/tenant/permission. Flask/Werkzeug có cơ chế header serialization/validation riêng, nhưng **validation ở application layer** giúp lỗi không tới framework và đảm bảo đúng schema.

### Django

Django có thể ném `BadHeaderError` nếu header value chứa CR hoặc LF. Đây là một chốt bảo vệ hữu ích nhưng **không thay thế** kiểm kiểu, enum, authorization và giá trị được phép của mỗi header. Đừng bắt `BadHeaderError` rồi thử “sửa” bằng cách strip CRLF để tiếp tục.

## 21. Python: tải file bằng API framework thay vì ghép raw Content-Disposition

Nếu cần trả một tài liệu, ưu tiên builder của framework:

~~~python
from pathlib import Path
from flask import send_file


def send_authorized_pdf(user, report_id):
    report_id = parse_report_id(report_id)
    # Hàm bên dưới phải trả về file đã được phép và thuộc tenant/user.
    allowed_path: Path = resolve_authorized_report_path(
        user, report_id
    )

    # Tên server-generated; không nhận nguyên filename raw từ query.
    safe_name = f"report-{report_id}.pdf"

    return send_file(
        allowed_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=safe_name,
    )
~~~

`resolve_authorized_report_path` là hàm giả định. Nó phải kiểm resource authorization và giới hạn filesystem path; **không** lấy `report_id` nối trực tiếp vào một absolute path nếu không có policy.

Hàm `send_file` của Flask/Werkzeug quản lý header theo API đã định nghĩa, thay vì người viết tự serialize `filename="..."`. Với filename từ user, vẫn cần kiểm controls, độ dài, cấu trúc tên file và các giả định nghiệp vụ.

Không sử dụng `send_file` để phục vụ một đường dẫn không tin cậy chỉ vì tên file đã được xử lý an toàn cho header.

## 22. Java: validator Unicode và header value có kiểu

Ví dụ Java 17 kiểm control code points trước khi thêm custom response header:

~~~java
public final class HeaderInputPolicy {
    private HeaderInputPolicy() {}

    public static String singleLine(
            String value, String field, int maxChars) {
        if (value == null ||
                value.isEmpty() ||
                value.length() > maxChars) {
            throw new IllegalArgumentException(
                "Invalid " + field + " length"
            );
        }

        for (int offset = 0; offset < value.length();) {
            int cp = value.codePointAt(offset);
            if ((cp <= 0x1F) ||
                    (cp >= 0x7F && cp <= 0x9F) ||
                    cp == 0x2028 ||
                    cp == 0x2029) {
                throw new IllegalArgumentException(
                    "Invalid " + field + " characters"
                );
            }
            offset += Character.charCount(cp);
        }
        return value;
    }

    public static String reportId(String raw) {
        singleLine(raw, "report ID", 48);
        if (!raw.matches("[A-Za-z0-9_-]{1,48}")) {
            throw new IllegalArgumentException(
                "Invalid report ID"
            );
        }
        return raw;
    }
}
~~~

Việc lặp trên **code points** giúp biểu diễn chính sách rõ ràng. Một số Unicode supplementary characters là surrogate pairs trong UTF-16; code ở đây không chủ đích từ chối mọi supplementary characters, vì mục tiêu là **control characters**. Nếu header cụ thể chỉ cho phép ASCII ID thì regex `reportId` mới là lớp giới hạn phù hợp.

### Spring MVC/ResponseEntity

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;

public class ReportController {
    @GetMapping("/api/reports/{id}/meta")
    public ResponseEntity<String> metadata(
            @PathVariable("id") String id,
            @RequestParam(defaultValue = "summary") String mode) {
        String reportId = HeaderInputPolicy.reportId(id);

        if (!("summary".equals(mode) || "detail".equals(mode))) {
            return ResponseEntity.badRequest()
                .body("Invalid mode");
        }

        // Resource authorization bắt buộc ở service/controller:
        // reportAccess.requireCanRead(currentUser(), reportId);

        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Export-Mode", mode);
        headers.setCacheControl("private, no-store");

        return ResponseEntity.ok()
            .headers(headers)
            .contentType(MediaType.TEXT_PLAIN)
            .body("Report metadata");
    }
}
~~~

Đoạn Java trên chỉ minh họa policy header và cần triển khai **authorization thật**, xử lý validation exceptions thành mã lỗi `400` và xác thực report có tồn tại. Không gọi `HttpHeaders.add(request.getHeaderName(), request.getValue())` với names tùy ý.

### Content-Disposition builder của Spring

Trong Spring Framework versions có hỗ trợ API tương ứng:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;

String safeName =
    "report-" + HeaderInputPolicy.reportId(reportId) + ".pdf";

ContentDisposition disposition =
    ContentDisposition.attachment()
        .filename(safeName, StandardCharsets.UTF_8)
        .build();

HttpHeaders headers = new HttpHeaders();
headers.setContentDisposition(disposition);
~~~

Đây là ví dụ builder, không bao gồm phần đọc tài liệu. Nếu dự án sử dụng Spring version khác hoặc các HTTP clients đặc thù, cần kiểm API và serialization thực tế. **Không** ghép tên file chưa kiểm vào `"attachment; filename=..."`.

## 23. Go net/http: kiểm trước khi gọi Header.Set

Trong Go, `net/http` có những quy tắc header validation và canonicalization riêng. Ứng dụng vẫn nên có **input policy** rõ:

~~~go
package main

import (
    "errors"
    "net/http"
)

func validSingleLine(s string, maxRunes int) bool {
    if s == "" {
        return false
    }
    count := 0
    for _, r := range s {
        count++
        if count > maxRunes ||
            r <= 0x1F ||
            (r >= 0x7F && r <= 0x9F) ||
            r == 0x2028 || r == 0x2029 {
            return false
        }
    }
    return true
}

func parseMode(raw string) (string, error) {
    if !validSingleLine(raw, 16) ||
        (raw != "summary" && raw != "detail") {
        return "", errors.New("invalid mode")
    }
    return raw, nil
}

func reportHandler(w http.ResponseWriter, r *http.Request) {
    mode := r.URL.Query().Get("mode")
    if mode == "" {
        mode = "summary"
    }

    approved, err := parseMode(mode)
    if err != nil {
        http.Error(w, "Invalid request", http.StatusBadRequest)
        return
    }

    // Kiểm authorization/report ID ở tầng nghiệp vụ.
    w.Header().Set("X-Export-Mode", approved)
    w.Header().Set("Cache-Control", "private, no-store")
    w.Header().Set("Content-Type", "text/plain; charset=utf-8")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write([]byte("Report metadata"))
}
~~~

Không dùng `w.Header().Set(rawName, rawValue)` cho arbitrary names/values do client quyết định. Một Go HTTP server có thể sửa/loại các header values không hợp lệ khi ghi ra wire, nhưng behavior đó không thay thế việc ứng dụng **từ chối input vi phạm schema**.

## 24. C#/.NET: header APIs và kiểm trường nghiệp vụ

Một ASP.NET Core endpoint có thể dùng typed hoặc framework APIs để set headers, nhưng vẫn cần parse dữ liệu thành enum/ID trước:

~~~csharp
app.MapGet("/api/export-mode", (HttpContext context) =>
{
    string? rawMode =
        context.Request.Query["mode"].ToString();

    if (string.IsNullOrEmpty(rawMode))
    {
        rawMode = "summary";
    }

    if (rawMode != "summary" && rawMode != "detail")
    {
        return Results.BadRequest(
            new { error = "Invalid mode" }
        );
    }

    context.Response.Headers["X-Export-Mode"] = rawMode;
    context.Response.Headers["Cache-Control"] =
        "private, no-store";

    return Results.Ok(new { mode = rawMode });
});
~~~

Ví dụ trên dùng **exact enum**, do đó không có đường chấp nhận CR/LF hoặc các control chars khác. Thực tế triển khai phải kết hợp authentication/authorization nếu endpoint trả dữ liệu riêng, không dùng `Headers["..."] = requestString` tùy ý. API và cách validation ở framework/runtime cụ thể vẫn phải được kiểm thử với phiên bản đang dùng.

## 25. Không đưa arbitrary user text vào response headers nếu không cần

Một API muốn trả tên hiển thị của người dùng có thể không cần custom header:

~~~javascript
// Không khuyến nghị nếu displayName là arbitrary Unicode text:
res.setHeader("X-Display-Name", profile.displayName);
~~~

Thay bằng JSON body:

~~~javascript
res.setHeader("Content-Type", "application/json; charset=utf-8");
res.json({
  id: profile.id,
  displayName: profile.displayName
});
~~~

JSON response có cơ chế serialization riêng và có thể chứa Unicode/newlines theo quy tắc JSON. Tuy nhiên nó **không tự chống XSS** nếu frontend đem `displayName` gán vào `innerHTML`; ở giao diện text nên dùng `textContent` hoặc framework escaping.

Đặt dữ liệu vào body đúng kiểu sẽ giảm yêu cầu mã hóa field-specific headers và tránh phải “nhét mọi văn bản” vào một single-line transport field.

### Nếu cần truyền metadata trong header

Hãy cân nhắc một **opaque ID** hoặc enum theo schema:

~~~text
X-Report-Id: report_42
X-Export-Mode: summary
~~~

Không cố encode toàn bộ tên người dùng chứa dấu xuống dòng vào một custom header nếu giao thức/application contract không định nghĩa cách biểu diễn an toàn.

## 26. Email header injection: nguyên tắc tương tự, giao thức khác

Trong email, các field như `Subject`, `To`, `Cc` cũng có cú pháp header và newline có vai trò đặc biệt. Nếu ứng dụng tự nối user-provided subject/recipient vào raw SMTP message, dữ liệu có thể trở thành **email header injection** nếu không dùng API phù hợp.

Nhưng HTTP headers và email headers **không giống hệt grammar**:

- Email hỗ trợ folding và encoded-word theo các RFC mail headers.
- Một địa chỉ email phải được validate theo **mailbox/address grammar**, không chỉ reject CRLF.
- Một email subject Unicode cần được mail library encode, không dùng HTTP `Content-Disposition` encoder.
- `From`/`To`/`Bcc` có ngữ nghĩa quyền gửi và chính sách chống spoofing riêng.

Hãy dùng email message/SMTP library có builder phù hợp và validation ở boundary. Không dùng `subject.replace("\n", "")` rồi tự nối raw header lines.

Điểm được tái sử dụng là **ngăn dữ liệu tùy ý điều khiển cú pháp header**, nhưng cách serialize là **theo giao thức đích**.

## 27. Log injection và cảnh báo khi ghi dữ liệu bị từ chối

Nếu một request chứa CRLF và ứng dụng ghi nguyên:

~~~javascript
// SAI: giá trị chưa tin cậy có thể tạo dòng log giả.
console.warn("Invalid header value: " + rawValue);
~~~

Ký tự newline trong `rawValue` có thể làm bản ghi log dạng plain text bị tách thành nhiều dòng. Điều đó không tự là HTTP response splitting, nhưng là **log forging/log injection**, có thể gây nhầm lẫn khi điều tra.

Các hướng phù hợp:

- Log theo **structured fields** với encoder/formatter được duy trì.
- Ghi field name, error category, request ID và user/tenant ID đã kiểm.
- Không log raw header value chứa secret, token hoặc dữ liệu cá nhân.
- Nếu bắt buộc lưu giá trị để điều tra, biểu diễn control code points dưới dạng **escaped visible text** trong kênh log giới hạn truy cập.
- Giới hạn kích thước log field và tổng log volume; một attacker không được tạo log vô hạn chỉ bằng invalid input.

Ví dụ:

~~~javascript
logger.warn({
  event: "invalid_header_field",
  field: "reportId",
  reason: "control_character",
  requestId: validatedRequestId
});
~~~

`logger` là structured logging API giả định. Một logger chỉ gắn `{key: value}` nhưng output cuối là plain-text interpolation không escape vẫn có thể có lỗi; cần xác minh **formatter và sink thực**.

## 28. Control characters trong HTML, CSV và body: bảo vệ khác header

Không cần **xóa toàn bộ newline khỏi mọi nội dung người dùng** chỉ vì HTTP header phải một dòng. Một trường `comment.body` hoặc `message.text` có thể hợp lệ nếu chứa nhiều dòng. Phân biệt:

| Dữ liệu đích | Newline có thể hợp lệ? | Bảo vệ chính |
|---|---|---|
| Custom header value dạng ID | Không, theo policy strict | Reject + regex/enum |
| URL redirect target | Không cho controls; URL policy riêng | Route allowlist, URL parser |
| Content-Disposition filename | Không, kèm name/parameter grammar | Reject + header builder |
| JSON body `message` | Có thể, theo schema | JSON serializer + DOM text API khi hiển thị |
| HTML text | Có thể | Contextual HTML encoding hoặc `textContent` |
| CSV cell | Có thể nhưng cần chính sách CSV/formula | CSV serializer, spreadsheet formula injection defense |
| Plain-text log entry | Thường phải kiểm/escape để chống giả log | Structured logging |
| Email body | Có thể | Mail library, body encoding |
| Email header | Chịu grammar riêng | Email header builder |

**Đừng lấy rule của header áp đặt vô điều kiện cho mọi trường văn bản.** Validation tốt là **theo kiểu và nơi dữ liệu được sử dụng**, thay vì “cấm ký tự lạ” trên toàn ứng dụng.

## 29. Unit tests Node.js: reject controls, giữ nguyên dữ liệu hợp lệ

Các bài test dưới đây sử dụng `node:test` và `node:assert/strict`, giả định những hàm `assertSingleLineValue`, `parseReportId`, `parseExportMode`, `approvedNextRoute` đã được export/import từ module ứng dụng.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import {
//   assertSingleLineValue,
//   parseReportId,
//   parseExportMode,
//   approvedNextRoute
// } from "./header-input-policy.js";

test("rejects C0, DEL, C1 and Unicode line separators", () => {
  const invalidValues = [
    "a\r\nb",
    "a\rb",
    "a\nb",
    "a\0b",
    "a\tb",
    "a\x0Bb",
    "a\x0Cb",
    "a\x7Fb",
    "a\u0085b",
    "a\u2028b",
    "a\u2029b"
  ];

  for (const value of invalidValues) {
    assert.throws(
      () => assertSingleLineValue(value, "sample", 200),
      /control characters/
    );
  }
});

test("accepts ordinary one-line values without rewriting", () => {
  for (const value of ["report-42", "O'Neil", "Tên báo cáo"]) {
    assert.equal(
      assertSingleLineValue(value, "sample", 200),
      value
    );
  }
});

test("rejects wrong types, empty and excessive length", () => {
  for (const value of [null, undefined, 123, [], {}]) {
    assert.throws(
      () => assertSingleLineValue(value, "sample")
    );
  }
  assert.throws(
    () => assertSingleLineValue("", "sample")
  );
  assert.throws(
    () => assertSingleLineValue("x".repeat(201), "sample")
  );
});

test("report IDs use a stricter ASCII grammar", () => {
  assert.equal(parseReportId("report_42"), "report_42");

  for (const input of [
    "id with spaces",
    "id/../other",
    "%0d%0a",
    "id\r\nX-Demo-Injected: yes",
    "định-danh"
  ]) {
    assert.throws(() => parseReportId(input));
  }
});

test("export mode and route keys are exact allowlists", () => {
  assert.equal(parseExportMode("summary"), "summary");
  assert.equal(parseExportMode("detail"), "detail");
  assert.equal(
    approvedNextRoute("dashboard"), "/dashboard"
  );

  assert.throws(() => parseExportMode("summary\nother"));
  assert.throws(() => parseExportMode("debug"));
  assert.throws(
    () => approvedNextRoute("https://unapproved.invalid/")
  );
  assert.throws(
    () => approvedNextRoute("dashboard\r\nX-Test: yes")
  );
});
~~~

Test kiểm **policy trên chuỗi đã tạo**. Không cần và không nên dùng các payload đánh cắp session hoặc tác động tới tài nguyên thật; chỉ dùng ví dụ `X-Demo-Injected` để chứng minh ranh giới header.

### Điểm đáng lưu ý

`assertSingleLineValue("Tên báo cáo")` có thể **đậu** vì đây là chuỗi Unicode không chứa control chars. Điều đó **không có nghĩa** có thể đưa chuỗi này vào mọi raw HTTP header. Một custom header chỉ cho ASCII có thể cần validator riêng; với filename, dùng `Content-Disposition` builder.

## 30. Kiểm thử decode: literal escape và control character là hai dữ liệu khác nhau

Unit test cần thể hiện rõ **giá trị trước/sau decode**:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("URL parser decodes percent-encoded CRLF", () => {
  const decoded = new URLSearchParams(
    "name=a%0D%0Ab"
  ).get("name");

  assert.equal(decoded, "a\r\nb");
  assert.throws(
    () => assertSingleLineValue(decoded, "name")
  );
});

test("literal percent signs are not CRLF by themselves", () => {
  const raw = "a%0D%0Ab";

  // Chỉ là một string gồm ký tự in được tại thời điểm này.
  assert.equal(
    assertSingleLineValue(raw, "sample"),
    raw
  );

  // Nếu một bước sau giải mã, phải validate giá trị mới.
  const decoded = decodeURIComponent(raw);
  assert.throws(
    () => assertSingleLineValue(decoded, "sample")
  );
});

test("JSON parsing turns escape syntax into actual controls", () => {
  const value = JSON.parse('"a\\r\\nb"');
  assert.equal(value, "a\r\nb");
  assert.throws(
    () => assertSingleLineValue(value, "sample")
  );
});

test("literal backslash-r and backslash-n are not line breaks", () => {
  const literal = "a\\r\\nb";
  assert.equal(
    assertSingleLineValue(literal, "sample"),
    literal
  );
});
~~~

Đây là chỗ dễ xảy ra lỗi do **double decoding**. Một tầng kiểm soát có thể chỉ thấy `%0D%0A`, trong khi code dùng giá trị sau một vòng `decodeURIComponent`. Bài test nên phản ánh **đúng pipeline thực tế**, không chỉ một phép decode đơn lẻ được viết trong test.

### Có nên từ chối luôn chuỗi `%0D`?

Nếu schema là **report ID** thì ký tự `%` không nằm trong allowlist và bị từ chối, dù nó chưa được decode. Nếu schema là một đoạn văn bản có ký hiệu phần trăm, việc từ chối mọi chuỗi `%0D` chỉ vì “có vẻ nguy hiểm” có thể không đúng nghiệp vụ.

Quy tắc tốt hơn là **đừng decode thêm sau validation**, và validate trên **giá trị cuối cùng** đưa vào header.

## 31. Unit tests Python: control characters và grammar của ID

Ví dụ dùng `unittest`, giả định các hàm ở mục 20 đã được import vào test:

~~~python
import unittest

# from app.header_policy import (
#     require_single_line,
#     parse_report_id,
# )


class HeaderInputPolicyTests(unittest.TestCase):
    def test_rejects_control_characters(self):
        invalid = [
            "alpha\r\nbeta",
            "alpha\rbeta",
            "alpha\nbeta",
            "alpha\0beta",
            "alpha\tbeta",
            "alpha\x7fbeta",
            "alpha\u0085beta",
            "alpha\u2028beta",
            "alpha\u2029beta",
        ]
        for value in invalid:
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    require_single_line(value, "sample")

    def test_preserves_valid_text(self):
        value = "Đã duyệt: O'Neil"
        self.assertEqual(
            require_single_line(value, "sample"),
            value,
        )

    def test_rejects_bad_types_and_lengths(self):
        for bad in (None, 7, [], {}):
            with self.assertRaises(TypeError):
                require_single_line(bad, "sample")
        with self.assertRaises(ValueError):
            require_single_line("", "sample")
        with self.assertRaises(ValueError):
            require_single_line("x" * 201, "sample")

    def test_report_id_exact_grammar(self):
        self.assertEqual(
            parse_report_id("report_42"),
            "report_42",
        )
        for bad in ("a b", "a/b", "%0A", "a\r\nX-T: y"):
            with self.assertRaises(ValueError):
                parse_report_id(bad)


if __name__ == "__main__":
    unittest.main()
~~~

Các tests này xác minh validator, không xác minh HTTP serializer hoặc proxy. Một test tích hợp vẫn cần thiết để chứng minh **không có extra response headers** trong pipeline thực.

## 32. Integration test: từ request tới HTTP response

Đối với HTTP/1.1, một test end-to-end hợp lý là:

~~~text
Request với query param đã URL-encode CRLF
  -> framework decode query
  -> application validation
  -> trả 400, không set header từ input
  -> browser/http client nhận một response hợp lệ
  -> không xuất hiện header "X-Demo-Injected"
~~~

Ví dụ self-contained với Node.js `node:http` và `fetch` (Node version có hỗ trợ global `fetch`):

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";

// Ví dụ này sử dụng assertSingleLineValue của mục 11.
// Cần import/khai báo nó trong test module.

test("invalid control chars never become response headers", async () => {
  const server = createServer((req, res) => {
    const url = new URL(req.url, "http://127.0.0.1");
    const value = url.searchParams.get("value");

    try {
      assertSingleLineValue(value, "value");
    } catch {
      res.writeHead(400, {
        "Content-Type": "text/plain; charset=utf-8"
      });
      res.end("Invalid input");
      return;
    }

    res.setHeader("X-Demo-Value", value);
    res.end("ok");
  });

  await new Promise((resolve) => {
    server.listen(0, "127.0.0.1", resolve);
  });

  try {
    const address = server.address();
    const probe = "ok\r\nX-Demo-Injected: yes";
    const url = "http://127.0.0.1:" + address.port +
      "/?value=" + encodeURIComponent(probe);

    const response = await fetch(url);
    assert.equal(response.status, 400);
    assert.equal(response.headers.has("x-demo-injected"), false);
    assert.equal(response.headers.has("x-demo-value"), false);
    assert.equal(await response.text(), "Invalid input");
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
});
~~~

Đây là test của một **server đơn giản có validator**. Với ứng dụng thật, gửi cùng case tới **endpoint thực**, qua môi trường staging có cấu hình reverse proxy/CDN tương đồng, và kiểm cả đường sử dụng dữ liệu đã lưu. Một test dùng `fetch` sẽ không cho thấy mọi chi tiết raw wire bytes; nếu cần xác minh parser ambiguity ở HTTP/1.x, hãy dùng kiểm thử wire-level được phê duyệt trong môi trường cô lập.

### Không kiểm trên production bằng cách gửi payload nguy hiểm

Để kiểm tra một lỗi thiết kế, dùng các giá trị marker vô hại như `X-Demo-Injected: yes` và một server/fixture do nhóm sở hữu. Tránh thử trên endpoint thực chứa tài khoản hoặc dữ liệu nhạy cảm nếu chưa có ủy quyền kiểm thử.

## 33. Kiểm thử framework và nhiều hop

Một giá trị có thể được hệ thống từ chối ở một API nhưng lại được consumer khác dùng:

~~~text
HTTP POST /documents
  -> database
  -> worker xuất PDF
  -> service sinh Content-Disposition
  -> gateway đổi HTTP/2 thành HTTP/1.1
  -> browser
~~~

Kiểm thử nên bao phủ:

1. **Đường ghi mới:** input điều khiển có bị từ chối trước khi lưu nếu schema không cho phép?
2. **Dữ liệu cũ:** tên file trong database chứa CR/LF từ trước có được kiểm lại ở đường download?
3. **Queue/job:** thông điệp từ third-party có bị kiểm trước khi tạo header?
4. **Proxy/caching:** header set ở backend có bị thay đổi hoặc duplicate ở gateway không?
5. **Client:** download filename, redirect và cookies có được hiển thị/xử lý đúng không?
6. **Lỗi:** khi input bị từ chối, có header nào đã được set trước đó chứa dữ liệu không an toàn không?
7. **Log:** có bị tách dòng hoặc lộ raw control characters khi ghi lý do từ chối không?
8. **HTTP versions:** chạy các cấu hình HTTP/1.1 và HTTP/2/3 mà sản phẩm hỗ trợ, kể cả downgrade hops.

### Công cụ quan sát phù hợp

- Unit tests ở validators và field serializers.
- Integration tests ở HTTP framework với `supertest`, Flask test client, Spring MockMvc hoặc Go `httptest`.
- Raw HTTP/1.x framing tests trong lab khi cần xác minh message boundary; công cụ phải được dùng trong phạm vi được phép.
- Proxy access logs, tracing và response header snapshots.
- Test cases trên dữ liệu được lưu, file names, redirect targets và request headers được phản chiếu.

Không kết luận “không có CRLF injection” chỉ vì `curl -I` cho một request đơn lẻ không hiện header lạ. Kết quả còn phụ thuộc decode pipeline và đường xử lý cụ thể.

## 34. Ma trận kiểm thử Reject control characters

| ID | Đầu vào/điều kiện | Kỳ vọng |
|---|---|---|
| RC-01 | `"report-42"` | Giá trị ASCII đúng schema được chấp nhận |
| RC-02 | `"a\\r\\nb"` với **CR/LF thực** sau JSON decode | Từ chối |
| RC-03 | `"a\\rb"` | Từ chối CR đứng riêng |
| RC-04 | `"a\\nb"` | Từ chối LF đứng riêng |
| RC-05 | String chứa `U+0000` | Từ chối NUL |
| RC-06 | String chứa `U+0009` | Từ chối HTAB theo policy strict |
| RC-07 | `U+000B` / `U+000C` | Từ chối VT/FF |
| RC-08 | `U+007F` | Từ chối DEL |
| RC-09 | `U+0085` | Từ chối C1 NEL |
| RC-10 | `U+2028` hoặc `U+2029` | Từ chối theo single-line contract |
| RC-11 | Literal `"%0D%0A"` chưa decode | Chưa phải CR/LF; field-specific allowlist quyết định |
| RC-12 | URL-encoded `%0D%0A` qua query parser | Từ chối giá trị **sau decode** |
| RC-13 | Double-encoded `%250D%250A` | Không decode lại sau validation; test downstream |
| RC-14 | Literal hai ký tự `\\n` | Không nhầm với LF thực; schema quyết định |
| RC-15 | JSON `\\u000D\\u000A` | JSON parse thành CRLF, từ chối |
| RC-16 | Chuỗi rỗng | Từ chối nếu field bắt buộc |
| RC-17 | `null`, object, array | Từ chối kiểu sai |
| RC-18 | Chuỗi vượt max length | Từ chối |
| RC-19 | Opaque ID chứa Unicode có dấu | Từ chối nếu ID chỉ cho ASCII |
| RC-20 | Tên hiển thị Unicode trong JSON body | Chấp nhận theo text schema; không tự đưa vào raw header |
| RC-21 | Custom header name từ request | Không được quyền chọn tên header |
| RC-22 | `Location` chứa URL ngoài allowlist | Từ chối dù không chứa controls |
| RC-23 | Route key `"constructor"` | Không cho lookup prototype/unknown key |
| RC-24 | Filename có CR/LF | Từ chối trước `Content-Disposition` builder |
| RC-25 | Filename có dấu nháy/Unicode hợp lệ | Dùng builder chuẩn, kiểm browser behavior |
| RC-26 | Filename chứa path separators | Từ chối hoặc xử lý qua schema an toàn riêng |
| RC-27 | Cookie value từ client | Không được tự viết `Set-Cookie` raw |
| RC-28 | Correlation ID từ inbound header | Kiểm opaque ID format trước khi phản chiếu |
| RC-29 | Data đã lưu từ phiên bản cũ có LF | Revalidate tại download/job |
| RC-30 | Lỗi xảy ra sau khi set một header không an toàn | Test xác nhận validation diễn ra **trước** |
| RC-31 | Header invalid trong HTTP/2/3 | App vẫn reject theo contract |
| RC-32 | Proxy downgrade HTTP/2 → HTTP/1.1 | Không sinh extra headers/wire ambiguity |
| RC-33 | Log chứa control chars | Formatter không tạo fake log entries |
| RC-34 | Security header `CSP`/CORS có giá trị user-controlled | Chính sách ứng dụng không cho raw input điều khiển |
| RC-35 | Người dùng không có quyền report | Từ chối resource dù `reportId` hợp lệ |

### Assertions bắt buộc cho kiểm thử tích hợp

- **Header names** ở response chỉ thuộc danh mục dự kiến, không có header do dữ liệu tạo.
- Header value được framework serialize đúng contract, không chứa CR/LF đầu vào.
- Với invalid input, response không vô tình phản chiếu lại input vào header lỗi, `Location` hoặc cookie.
- Không có log entry giả và không lộ secret trong error response.
- Nếu có cache/proxy, response không bị cache khi user data không được phép được chia sẻ.
- Resource authorization được kiểm theo user/tenant ở cả đường ghi và đường đọc.

## 35. Các phản mẫu và cách thay thế

| Phản mẫu | Vấn đề | Cách thay |
|---|---|---|
| `header = "X: " + raw + "\\r\\n"` | Dữ liệu tham gia cấu trúc header lines | Framework header API với value đã validate |
| `res.setHeader(userName, userValue)` | User chọn header name và value | Tên cố định hoặc allowlist chính xác |
| `raw.replace("\\r", "").replace("\\n", "")` | Silently strip, thiếu controls khác | Reject toàn bộ giá trị sai hợp đồng |
| Chỉ tìm `"%0d%0a"` | Không kiểm chuỗi sau decode | Parse chuẩn rồi validate |
| Tự `decodeURIComponent` sau validation | Có thể sinh CRLF muộn | Không double decode; revalidate nếu có transform |
| Đưa mọi tên Unicode vào raw header | Vấn đề serializer/field grammar | JSON body hoặc header builder |
| `redirect(req.query.next)` | Open redirect và input typing | Logical route enum, URL policy |
| `filename="' + title + '"` | Quoting/Unicode/header grammar | `Content-Disposition` builder |
| Dùng `send_file` với raw path | Path traversal/file disclosure | Resource ID + authorization |
| `Set-Cookie: session=` + client value | Cookie/header injection, session fixation | Session API, token server-generated |
| Phản chiếu `Origin` tùy ý | CORS policy lỗi dù không có CRLF | Origin allowlist + CORS middleware |
| Chỉ tin Node/Django sẽ ném lỗi | Lỗi 500/khác biệt stack | Validation ở boundary + framework safeguard |
| Từ chối trên POST nhưng không kiểm dữ liệu DB cũ | Second-order header injection | Revalidate ở mọi header sink |
| Log raw giá trị bị từ chối | Log forging hoặc lộ token | Structured logging an toàn |
| Cấm newline trên mọi form | Làm hỏng textarea/email body hợp lệ | Validation theo field và sink |
| Chỉ kiểm response HTTP/1.1 đơn hop | Bỏ proxy/gateway, downgrade | Test pipeline/version thực tế |

## 36. Checklist code review dành cho Header và CRLF

1. **Nguồn:** mọi giá trị dùng để set header đến từ đâu — request, query, body, file metadata, database, queue, webhook hay AI output?
2. Có đường nào tự viết HTTP response lines hoặc nối header strings không?
3. Có chỗ nào gọi `setHeader`, `Header.Set`, `HttpHeaders.set`, `response.headers[` với tên từ user không?
4. Với mỗi custom header, **field-specific grammar** có được định nghĩa không?
5. Với dữ liệu một dòng, có reject CR, LF, NUL, HTAB, DEL và các controls khác theo hợp đồng không?
6. Có phân biệt quy tắc strict của ứng dụng với syntax RFC (đặc biệt HTAB, obs-text) không?
7. Input được parse/decode một lần đúng giao thức trước validation chứ?
8. Có utility nào decode/normalize giá trị **sau validation** rồi đưa vào header không?
9. URL `%0D%0A` có được kiểm sau khi query parser decode không?
10. Literal `\\r\\n` có bị nhầm với CRLF thực không?
11. Unicode normalization có được áp dụng thống nhất và kiểm lại trên giá trị cuối không?
12. Có tránh silent strip/split controls chỉ để qua validation không?
13. Redirect `Location` có route key/URL allowlist, không chỉ chặn CRLF không?
14. Download filename có được kiểm controls, path components, độ dài và qua field builder không?
15. Có tránh dùng file name như filesystem path không?
16. Cookie/session headers có được tạo qua cookie API và server-managed tokens không?
17. Security headers (CSP/CORS/cache) có nằm trong quyền quyết định của backend không?
18. Có phản chiếu request header như `X-Request-Id` mà chưa kiểm format không?
19. Framework/server đã có header validation như **lớp bổ sung**, không phải lớp duy nhất, đúng không?
20. Với các shared services, có kiểm config proxy/CDN/HTTP versions và header normalization không?
21. Có nguy cơ HTTP/2/3 downgrade sang HTTP/1.1 qua proxy cần kiểm không?
22. Dữ liệu từ DB/cache/queue trước khi tạo header có được kiểm lại không?
23. Lỗi validation có được trả dưới dạng response có header hằng, không mang raw input không?
24. Logging có escape/structure controls và không lộ secret không?
25. Unit tests có kiểm CR, LF đơn lẻ, CRLF, NUL, tab, DEL, C1, LS/PS và kiểu sai không?
26. Tests có kiểm percent-encoded, double-encoded, JSON-escaped và literal backslashes không?
27. Test HTTP tích hợp có xác nhận **không xuất hiện extra headers**, không chỉ mã `400` không?
28. Có kiểm authorization/tenant/resource độc lập với header schema không?
29. Nếu một field cần text nhiều dòng, nó có được đặt trong body thay vì nhồi vào header không?
30. Có dấu hiệu dùng một hàm “sanitize mọi thứ” thay vì xử lý theo từng grammar không?

## 37. Bài tập tình huống: báo cáo tải xuống trong nền tảng nhiều tenant

Một nền tảng báo cáo có ba endpoint:

~~~text
POST /reports
GET  /reports/{id}/download?format=pdf
POST /continue
~~~

Người dùng có thể nhập:

- `report.title` — văn bản Unicode hiển thị trên giao diện.
- `reportId` — opaque ID do server cấp.
- `format` — chỉ `pdf` hoặc `csv`.
- `next` — một route key sau khi xác nhận.

Nhóm phát triển hiện đang:

~~~javascript
// SAI: minh họa tổng hợp nhiều vấn đề.
app.get("/reports/:id/download", async (req, res) => {
  const report = await getReport(req.params.id);
  res.setHeader(
    "Content-Disposition",
    'attachment; filename="' + report.title + '.pdf"'
  );
  res.setHeader("X-Report-Title", report.title);
  res.send(await buildPdf(report));
});

app.post("/continue", (req, res) => {
  res.redirect(req.body.next);
});
~~~

### Phân tích yêu cầu

1. **Phân quyền:** `getReport(id)` phải kiểm người gọi được phép đọc/export tài nguyên trong tenant, không chỉ ID tồn tại.
2. **Title:** title là text; không bắt buộc xuất hiện trong custom header. Trả nó qua JSON metadata nếu cần giao diện hiển thị.
3. **Content-Disposition:** dùng tên được tạo từ `reportId` hoặc builder chuyên dụng cho Unicode filename đã validate.
4. **Format:** enum `pdf/csv`, không cho client chọn arbitrary MIME, extension hay serializer.
5. **Redirect:** chỉ nhận route key `dashboard/reports/settings`, map sang path cố định.
6. **Control characters:** từ chối các ký tự điều khiển trong trường sử dụng ở header, không tự xóa.
7. **Dữ liệu cũ:** một title có newline vẫn có thể hợp lệ là **nội dung hiển thị**; không được đưa nó vào header tùy ý. Nếu sản phẩm cần download name từ title, phải áp dụng riêng một **filename contract** trước khi build header.
8. **Logs:** khi request sai, không ghi thẳng raw title/query vào log text.
9. **Headers:** `Content-Type`, `Cache-Control`, `Content-Disposition`, `X-Report-Id` do server quyết định và serialize qua framework.
10. **Testing:** kiểm trường hợp title có nháy, dấu `<`, Unicode, CR/LF; report ID sai kiểu; external redirect; quyền khác tenant; filename đã lưu từ phiên bản cũ.

### Thiết kế request đề xuất

~~~json
{
  "reportId": "report_2048",
  "format": "pdf",
  "next": "reports"
}
~~~

Phần title được API metadata trả trong **JSON body**, không dùng để tạo header tự do:

~~~json
{
  "id": "report_2048",
  "title": "Báo cáo năm 2026",
  "canDownload": true
}
~~~

### Hướng triển khai

~~~javascript
async function downloadReport(req, res) {
  let reportId;
  try {
    reportId = parseReportId(req.params.id);
    if (req.query.format !== "pdf") {
      throw new TypeError("Invalid format");
    }
  } catch {
    return res.status(400).json({ error: "Invalid request" });
  }

  // Function giả định bắt buộc kiểm người dùng/tenant và tài liệu.
  const report = await getAuthorizedReport(
    req.auth,
    reportId
  );
  if (!report) {
    return res.status(404).json({ error: "Not found" });
  }

  // Download filename được tạo từ opaque ID hợp lệ.
  const filename = "report-" + reportId + ".pdf";

  res.setHeader("Content-Type", "application/pdf");
  res.setHeader(
    "Content-Disposition",
    contentDisposition(filename, { type: "attachment" })
  );
  res.setHeader("Cache-Control", "private, no-store");

  return res.send(await buildAuthorizedPdf(report));
}
~~~

`getAuthorizedReport`, `buildAuthorizedPdf` là hàm nghiệp vụ cần được triển khai; `contentDisposition` là thư viện đã đề cập. **Handler minh họa này chỉ xử lý nhánh PDF**; để hỗ trợ `csv` cần nhánh hoặc handler riêng với renderer, MIME type, filename extension và quyền tương ứng được định nghĩa rõ. Trong thực tế cần xác thực cả kích thước dữ liệu, streaming/error handling và thời điểm gửi headers. Đây là minh họa một **luồng dữ liệu có kiểu** cho mục đích của bài.

### Đầu vào kiểm thử

~~~text
reportId = "report_2048"               -> hợp lệ
reportId = "report_2048\nX-Test: yes"  -> từ chối
format = "pdf"                         -> hợp lệ
format = "pdf\r\nX-Test: yes"          -> từ chối
next = "reports"                       -> mapping cố định
next = "https://unapproved.invalid/"   -> từ chối
title = "Báo cáo <Q4>"                -> text JSON hợp lệ theo schema
title = "Báo cáo\ntháng 12"           -> có thể hợp lệ như text,
                                       nhưng không thành header value
~~~

Các dòng `\\n`/`\\r\\n` ở ví dụ trên biểu diễn **escape notation** cho newline trong dữ liệu kiểm thử; với test thực cần phân biệt rõ literal string và control code points sau parse.

### Tiêu chí đánh giá

Một lời giải đạt yêu cầu khi nêu được **tại sao không xóa CRLF rồi tiếp tục**, thiết kế **enum/route mapping/filename builder**, kiểm quyền tài nguyên, và có integration test chứng minh **không phát sinh header mới dù dữ liệu đã đi qua database hoặc proxy**.

## 38. Câu hỏi tự kiểm tra

1. CR và LF là những code points/bytes nào?
2. Vì sao cặp CRLF quan trọng trong HTTP/1.1 framing?
3. `U+2028` có phải CR hoặc LF không? Vì sao vẫn có thể bị từ chối theo single-line contract?
4. HTAB có luôn vi phạm HTTP syntax ở mọi vị trí không?
5. C0, C1 và DEL khác nhau ở đâu?
6. Vì sao một ứng dụng có thể chọn strict controls policy hơn mức RFC tối thiểu?
7. Response splitting khác open redirect và request smuggling ở điểm nào?
8. Vì sao `"a%0D%0Ab"` chưa chắc đã chứa CR/LF?
9. JSON string `"a\\r\\nb"` sau `JSON.parse` có gì khác trước khi parse?
10. Tại sao validation trên raw URL bytes có thể không bảo vệ dữ liệu sau URL decode?
11. Vì sao không nên decode lần hai sau validation?
12. Silent strip newline có những rủi ro gì ngoài việc bỏ sót vài ký tự khác?
13. Vì sao tên HTTP header phải do backend quyết định?
14. Reject controls có đủ ngăn open redirect không?
15. Có thể dùng một tên file bất kỳ làm `Content-Disposition` value bằng string concatenation không?
16. `filename*` có liên quan đến việc biểu diễn Unicode như thế nào?
17. Cookie API giúp giảm nguy cơ nào mà `Set-Cookie` raw string không giải quyết?
18. Vì sao arbitrary displayName thường nên đặt trong JSON body?
19. Cấu hình `X-Export-Mode` từ enum có ích gì so với raw user string?
20. Node.js `setHeader` có header validation thì còn cần input validation ở backend không?
21. HTTP/2/3 có loại bỏ nhu cầu single-line business value policy không?
22. Vai trò của reverse proxy và protocol downgrade đối với header validation là gì?
23. Dữ liệu từ database đã lưu bằng SQL parameter binding có thể gây second-order header injection không?
24. Vì sao log raw invalid input có thể gây log forging?
25. Nếu app không muốn dùng Unicode trong một opaque ID, nên kiểm kiểu/format thế nào?
26. Tại sao tên file an toàn cho header chưa chứng minh đường dẫn file được phép đọc?
27. Unit test và HTTP integration test cung cấp những bằng chứng khác nhau nào?
28. Vì sao chỉ assert HTTP status `400` chưa đủ để chứng minh không có extra headers?
29. Nếu một textarea cần newline hợp lệ, nên truyền nội dung như thế nào?
30. Khi một trường được sử dụng ở HTML/SQL/Email sau đó, có cần phòng vệ riêng không?

## Kết luận

**Reject control characters** là lớp bảo vệ nền tảng tại ranh giới giữa **dữ liệu chưa tin cậy** và **HTTP header syntax**. Với những giá trị header một dòng do người dùng ảnh hưởng, cần từ chối CR, LF, NUL và các control code points trái hợp đồng **trên giá trị đã parse/decode thực sự**, thay vì âm thầm xóa newline, kiểm raw bytes không đầy đủ hoặc dựa duy nhất vào exception của framework. Nhưng **chặn control characters chỉ là một lớp**: `Location` còn cần URL/route allowlist, `Content-Disposition` cần filename builder, cookies cần session API, và header names/security policies phải do backend sở hữu. Phân biệt HTTP/1.1 với HTTP/2/3, body với headers và header injection với các lỗi khác giúp thiết kế kiểm soát đúng ngữ cảnh. Hãy kiểm thử toàn bộ đường **nguồn → decode → validate → tạo header → proxy/client**, bao gồm dữ liệu đã lưu, và xác nhận **không có header nào được tạo trái ý định**. Giữ dữ liệu trong vai trò giá trị đã được cấp quyền, không cho phép nó quyết định cấu trúc giao thức, là mục tiêu cốt lõi của phòng chống Header/CRLF injection.
