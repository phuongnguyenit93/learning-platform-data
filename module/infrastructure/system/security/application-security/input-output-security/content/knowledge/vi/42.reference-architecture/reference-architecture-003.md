# Output encoder ngay tại từng sink

Một giá trị đầu vào có thể đi qua nhiều tầng xử lý trước khi được hiển thị hoặc gửi ra ngoài ứng dụng. Nó có thể được lưu trong database, chuyển qua message queue, đọc từ file import hoặc nhận từ dịch vụ đối tác. Khi giá trị đến nơi sử dụng cuối cùng (sink), parser của nơi đó sẽ diễn giải nó theo một grammar cụ thể: HTML, JavaScript, URL, CSS, JSON, SQL, shell, HTTP header, log hoặc filesystem.

Kiến trúc an toàn phải giữ dữ liệu theo ngữ nghĩa trong suốt quá trình xử lý và áp dụng output encoding hoặc API an toàn ngay tại từng sink. Không có một chuỗi đã encode nào an toàn cho mọi context. HTML encoding không bảo vệ SQL; URL encoding không xác minh URL đích; JSON serialization không làm dữ liệu an toàn khi nhúng tùy tiện vào HTML; shell escaping không thay thế argument array.

Bài học này trình bày cách thiết kế luồng source-to-sink, chọn encoder hoặc API theo parser cuối cùng, tránh double encoding và kiểm thử mọi điểm xuất dữ liệu. Mục tiêu của module là kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt validation, canonicalization, sanitization và output encoding để phòng injection, XSS, xử lý file nguy hiểm và rò rỉ dữ liệu.

## 1. Sink là nơi dữ liệu được diễn giải

Sink không nhất thiết là một trang HTML. Bất kỳ thành phần nào nhận dữ liệu và diễn giải nó theo một định dạng đều có thể là sink:

- Browser parser đọc HTML, attribute, JavaScript hoặc CSS.
- URL parser và router diễn giải scheme, host, path, query và fragment.
- JSON parser hoặc client SDK đọc response.
- Database parser xử lý SQL statement.
- Shell hoặc chương trình con phân tích command và arguments.
- HTTP server/client xử lý header và protocol metadata.
- Log collector, SIEM, terminal hoặc dashboard hiển thị log.
- Spreadsheet mở CSV hoặc TSV.
- Filesystem diễn giải path, filename, symbolic link và quyền truy cập.
- Email client hoặc notification renderer diễn giải subject, header và HTML body.

Một giá trị có thể đi qua nhiều sink khác nhau. Ví dụ tên file upload có thể xuất hiện trong dashboard HTML, log, response header `Content-Disposition`, CSV export và metadata object storage. Mỗi lần xuất phải áp dụng kiểm soát phù hợp với nơi nhận.

## 2. Kiến trúc source-to-sink

Thiết kế nên tách rõ các giai đoạn:

~~~text
Untrusted sources
 request / file / message / database / partner API
             |
             v
 Parse theo format + giới hạn tài nguyên
             |
             v
 Canonicalize theo hợp đồng (nếu cần)
             |
             v
 Validate schema + business rules + authorization
             |
             v
 Lưu dữ liệu theo ngữ nghĩa, chưa encode cho UI
             |
             v
 Chọn sink cuối cùng
   +---------+---------+---------+
   |         |         |         |
  HTML      URL       SQL      Shell
   |         |         |         |
  HTML     URL API   Bind     Arg array
 encoder   + allow   params   shell=false
   |         |         |         |
   +---------+---------+---------+
             |
             v
    Log / JSON / CSV / Header / File
      kiểm soát riêng tại mỗi sink
~~~

Điểm quyết định là nơi dữ liệu được diễn giải cuối cùng. Không encode sớm chỉ vì dữ liệu sắp được lưu. Không dùng một giá trị đã encode cho context trước đó rồi giả định context sau cũng an toàn.

## 3. Phân biệt các lớp kiểm soát

| Lớp | Mục đích | Ví dụ |
|---|---|---|
| Parsing | Chuyển byte/text thành cấu trúc theo một định dạng | JSON parser, URL parser, multipart parser |
| Canonicalization | Quy về representation chuẩn theo hợp đồng | Decode URL component đúng một lần, Unicode NFC khi nghiệp vụ yêu cầu |
| Validation | Kiểm tra kiểu, range, format, length và quy tắc nghiệp vụ | `pageSize` trong khoảng; enum thuộc tập cho phép |
| Authorization | Kiểm tra caller có quyền thực hiện thao tác trên resource | Kiểm tra tenant/owner trước khi trả file |
| Sanitization | Giữ lại cấu trúc được phép trong định dạng có cấu trúc | HTML sanitizer dựa trên parser và allowlist |
| Output encoding | Biểu diễn data để parser của sink coi nó là data | HTML text encoding, attribute encoding |
| Safe API / parameterization | Tránh tạo source code từ dữ liệu | `textContent`, SQL bind parameter, process argument array |

Các lớp này bổ sung cho nhau. Validation không thay thế output encoding; output encoding không thay thế authorization; sanitization không thay thế parser limit; SQL parameterization không bảo vệ HTML output.

## 4. Ma trận chọn kiểm soát theo sink

| Sink | Ưu tiên | Không được dựa vào |
|---|---|---|
| HTML text | `textContent`, text node, template auto-escaping | `innerHTML` với text thường |
| HTML attribute | DOM property/framework binding, attribute encoding, tên attribute cố định | Ghép raw value vào markup hoặc event handler |
| URL | URL parser, allowlist scheme/host/port, encode đúng component | Percent-encoding như bằng chứng URL an toàn |
| JavaScript | Không nhúng dữ liệu vào source; JSON endpoint và DOM API | String concatenation, `eval`, inline handler |
| CSS | Class/token cố định, property allowlist | Nối input vào stylesheet hoặc selector |
| JSON | Serializer chuẩn và DTO field allowlist | Tự ghép JSON bằng chuỗi |
| SQL | Prepared statement/bind parameter; identifier qua allowlist | HTML/URL encode hoặc escape thủ công |
| Shell/process | Executable cố định, argument array, `shell: false` | Ghép command string hoặc tự quote tùy shell |
| HTTP header | API tạo header, từ chối CR/LF và control character | Nối raw input vào header line |
| Log | Structured logging, validation, redaction | Nối raw input vào log line |
| CSV/spreadsheet | CSV serializer và chính sách formula injection | Chỉ quote field rồi cho rằng spreadsheet không thực thi công thức |
| Filesystem | Tên do server tạo, containment, ACL/quyền tối thiểu | Encoder chuỗi hoặc path từ client |

## 5. HTML text: encode khi render

Với nội dung chỉ cần hiển thị, dùng API tạo text node. Browser sẽ hiển thị ký tự đặc biệt như text thay vì parse chúng thành element:

~~~js
const message = document.createElement('p');
message.textContent = untrustedMessage;
container.append(message);
~~~

Trong template server-side, giữ auto-escaping bật và xác minh framework escape đúng HTML text context. Không dùng helper `raw`, `safe`, triple braces hoặc `innerHTML` để hiển thị text không tin cậy.

Ví dụ một chuỗi có nội dung giống markup phải được hiển thị nguyên văn khi sản phẩm chỉ yêu cầu text:

~~~text
Input:  <img src=x onerror=alert(1)>
Output mong muốn trên trang: hiển thị nguyên chuỗi như văn bản
~~~

Không cần tự thay từng ký tự bằng một hàm escape tự viết nếu framework đã có encoder đúng context. Tự viết encoder dễ bỏ sót ký tự, quy tắc entity hoặc thay đổi parser.

## 6. HTML attribute: tên và loại attribute phải cố định

Attribute context khác HTML text. Ưu tiên DOM property hoặc framework binding với attribute name cố định:

~~~js
const image = document.createElement('img');
image.alt = untrustedAltText;
image.title = untrustedTitle;
image.src = validatedImageUrl;
container.append(image);
~~~

Không cho dữ liệu chọn tên attribute và không đặt input vào event attribute như `onclick`, `onerror`, `onload`. Dùng attribute có dấu nháy trong template và encoder đúng HTML attribute context.

Nếu attribute chứa URL, có hai bước riêng: kiểm tra URL theo chính sách và bảo vệ ranh giới HTML attribute. Attribute encoding không ngăn `javascript:` hoặc host ngoài allowlist; URL validation không thay thế attribute encoding khi tạo markup.

## 7. URL trong href, src và redirect

URL có nhiều thành phần và mỗi component có quy tắc riêng. `encodeURIComponent` phù hợp với một component như query value; nó không phải encoder cho toàn URL và cũng không phải allowlist destination.

Dùng URL API để xây query:

~~~js
const url = new URL('/search', 'https://app.example.com');
url.searchParams.set('q', untrustedSearchText);
const href = url.pathname + url.search;
~~~

Nếu nhận URL đầy đủ từ người dùng, parse trước rồi kiểm tra scheme, host, port và các ràng buộc nghiệp vụ:

~~~js
function validateRedirectTarget(raw) {
  const url = new URL(raw, 'https://app.example.com');
  const allowedOrigins = new Set(['https://app.example.com']);

  if (!allowedOrigins.has(url.origin) ||
      !['https:', 'http:'].includes(url.protocol)) {
    throw new Error('Redirect target is not allowed');
  }
  return url.pathname + url.search + url.hash;
}
~~~

Ví dụ trên chỉ cho redirect cùng origin đã cấu hình. Nếu nghiệp vụ cần host ngoài, dùng allowlist chính xác và giới hạn port. Không dùng `startsWith`, `includes` hoặc regex hostname lỏng. Không lấy base origin từ `Host` header không tin cậy.

Sau khi URL được kiểm tra, khi đặt nó vào HTML `href`/`src`, vẫn phải dùng DOM property hoặc attribute encoding. Với HTTP redirect, dùng API response redirect của framework và kiểm tra target trước khi gọi.

## 8. JavaScript context: tránh nhúng dữ liệu vào source

Cách an toàn nhất là không nội suy dữ liệu vào JavaScript source. Lấy dữ liệu qua JSON API rồi cập nhật DOM bằng API an toàn:

~~~js
const response = await fetch('/api/profile');
const profile = await response.json();
document.querySelector('#display-name').textContent = profile.displayName;
~~~

Không tạo script bằng template literal có dữ liệu người dùng, không đặt input trong inline event handler và không dùng `eval`, `Function` hoặc `setTimeout` với chuỗi.

Nếu hệ thống cũ bắt buộc nhúng JSON vào HTML, phải dùng serializer được thiết kế cho HTML script context, xử lý chuỗi có thể đóng `script` element và ký tự đặc biệt theo quy tắc parser. `JSON.stringify` một mình không tự đảm bảo an toàn cho mọi vị trí nhúng trong HTML. Ưu tiên response JSON riêng.

## 9. CSS context: tránh CSS động từ input

CSS có grammar riêng. Một giá trị có thể vô hại trong text nhưng trở thành syntax khi nội suy vào stylesheet, selector hoặc `style` attribute.

Ưu tiên map lựa chọn của người dùng sang class hoặc token cố định:

~~~js
const themes = new Map([
  ['compact', 'theme-compact'],
  ['comfortable', 'theme-comfortable']
]);

const className = themes.get(requestedTheme);
if (!className) throw new Error('Unsupported theme');
element.classList.add(className);
~~~

Không nối input vào CSS selector, property name, stylesheet hoặc `style` attribute. Nếu bắt buộc nhận giá trị CSS như màu, parse theo grammar hẹp của property cụ thể và allowlist giá trị/định dạng; không có một CSS encoder tổng quát thay thế validation.

## 10. JSON response: serializer và schema

JSON serializer giữ đúng JSON grammar cho dấu nháy, dấu gạch chéo và ký tự điều khiển. Không tự ghép response bằng chuỗi:

~~~js
res.json({
  id: record.id,
  displayName: record.displayName,
  status: record.publicStatus
});
~~~

Dùng response DTO hoặc schema để chỉ trả field được phép. JSON hợp lệ không đồng nghĩa dữ liệu được phép lộ; không trả token, password hash, internal flag hoặc field thuộc tenant khác.

Nếu JSON được nhúng trực tiếp vào HTML hoặc script, đó là một context khác với HTTP JSON response. Dùng serializer/embedding helper chuyên dụng hoặc tách JSON ra endpoint riêng.

## 11. SQL: parameterization thay cho output encoding

SQL injection xảy ra khi dữ liệu bị trộn vào câu lệnh SQL source. HTML, URL hoặc JSON encoding không bảo vệ SQL parser. Dùng prepared statement hoặc bind parameter cho mọi value:

~~~js
const result = await pool.query(
  'SELECT id, display_name FROM users WHERE email = $1',
  [email]
);
~~~

Tên bảng, tên cột, operator và sort direction thường không thể bind như value. Map lựa chọn sang fragment cố định từ allowlist; không nối identifier tùy ý.

Sau khi đọc dữ liệu từ database, vẫn phải encode theo output sink tiếp theo. Một record được truy vấn bằng parameter an toàn vẫn có thể chứa HTML do người dùng nhập và gây stored XSS nếu render bằng `innerHTML`.

## 12. Shell và process: truyền arguments tách biệt

Khi gọi chương trình hệ thống, dùng executable cố định và argument array; tắt shell parsing. Kiểm tra option và giá trị theo hợp đồng của chương trình đích:

~~~js
spawn('/usr/local/bin/report-tool', ['--format', 'pdf', '--', inputPath], {
  shell: false,
  cwd: jobDirectory,
  env: { PATH: '/usr/bin:/bin' }
});
~~~

Argument array giúp shell không diễn giải metacharacter như cú pháp shell, nhưng chương trình con vẫn có option semantics riêng. Dùng `--` nếu công cụ hỗ trợ để đánh dấu kết thúc option; validate path, giới hạn quyền process và working directory.

Không nối command string từ request và không tự viết hàm quote chung cho mọi shell. Stdout/stderr của process con cũng là dữ liệu không tin cậy: giới hạn kích thước, ghi log có cấu trúc và encode khi hiển thị.

## 13. HTTP response header

Header có cú pháp riêng và một số ký tự điều khiển như CR/LF có thể gây response splitting hoặc làm hỏng header nếu được nối trực tiếp. Dùng API header của framework, từ chối CR/LF và giới hạn độ dài:

~~~js
function setDownloadName(res, fileName) {
  if (typeof fileName !== 'string' || /[\r\n\u0000]/.test(fileName) ||
      Buffer.byteLength(fileName, 'utf8') > 255) {
    throw new Error('Invalid download filename');
  }
  res.attachment(fileName);
}
~~~

Với `Content-Disposition` và filename Unicode, ưu tiên API/library tạo header theo RFC 6266/5987 thay vì tự nối chuỗi. Không dùng raw filename làm path lưu trữ. Validation header value không thay thế authorization hoặc file access policy.

## 14. Log và audit output

Log là một sink. Raw input có thể chứa newline, tab, control character hoặc nội dung nhạy cảm. Dùng structured logging để field được serialize riêng:

~~~js
logger.info({
  event: 'document.exported',
  requestId: validatedRequestId,
  documentId: document.id,
  outcome: 'success'
});
~~~

Giới hạn độ dài field, redact token/cookie/PII và không ghi raw request body chỉ để debug. Nếu log được export sang text, CSV hoặc dashboard HTML, xử lý thêm theo format đích. Không giả định JSON log tự động an toàn khi render bằng `innerHTML`.

## 15. CSV và spreadsheet formula injection

CSV quoting bảo vệ cấu trúc delimiter/quote của CSV, nhưng spreadsheet có thể diễn giải cell bắt đầu bằng các ký tự như `=`, `+`, `-` hoặc `@` thành công thức. Vì vậy cần phân biệt CSV serialization với formula injection defense.

Khi export dữ liệu có nguồn không tin cậy:

- Dùng CSV serializer đúng chuẩn để quote delimiter, quote và newline.
- Xác định client spreadsheet mục tiêu và chính sách cho cell có thể bị hiểu là formula.
- Có thể prefix apostrophe hoặc biến đổi cell theo chính sách export đã công bố; kiểm thử cách Excel/LibreOffice mở file.
- Không thay đổi dữ liệu lưu trữ gốc chỉ để phục vụ CSV.
- Cân nhắc export định dạng khác nếu cần giữ chính xác dữ liệu mà không kích hoạt công thức.

Không có một biện pháp prefix duy nhất bảo đảm giống nhau trên mọi spreadsheet và mọi cách import. Kiểm thử bằng ứng dụng người dùng thực tế và ghi rõ trade-off dữ liệu.

## 16. Filesystem và filename

Filesystem không được bảo vệ bằng output encoding. Path là định danh tài nguyên, cần kiểm soát bằng thiết kế và quyền hệ điều hành:

- Sinh tên lưu trữ ngẫu nhiên ở server; lưu tên gốc như metadata riêng.
- Từ chối absolute path và separator nếu field chỉ là filename.
- Resolve đường dẫn dưới base directory cố định và kiểm tra containment.
- Xử lý symbolic link/reparse point và race condition theo API nền tảng.
- Dùng thao tác tạo file độc quyền để tránh ghi đè.
- Lưu upload trong quarantine ngoài web root và worker có quyền tối thiểu.

Không ghép filename do client gửi trực tiếp vào path. Không coi `path.normalize` hoặc `path.resolve` là sandbox hoàn chỉnh; quyền filesystem phải giới hạn tác động nếu kiểm tra path có lỗi.

## 17. Rich HTML: sanitization khác encoding

Nếu sản phẩm cho phép người dùng tạo rich HTML, HTML text encoding sẽ hiển thị markup như text; raw HTML lại có thể tạo XSS. Dùng sanitizer dựa trên parser với allowlist tag, attribute và URL scheme phù hợp:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});
richContent.innerHTML = clean;
~~~

Đây chỉ là policy minh họa. Cần cập nhật sanitizer, kiểm tra URL trong `href`, cấu hình theo nhu cầu sản phẩm và test regression. Sanitized HTML fragment chỉ dùng cho HTML fragment sink; không dùng lại làm JavaScript, CSS, SQL, shell hoặc log.

Sanitization nên diễn ra khi chấp nhận hoặc chuẩn bị nội dung rich text theo policy đã xác định; output vẫn cần được render đúng context. Nếu dữ liệu được đưa sang một sink khác, không mang theo giả định rằng nó đã an toàn.

## 18. Lưu dữ liệu thô hay dữ liệu đã encode?

Thông thường lưu dữ liệu theo ngữ nghĩa nghiệp vụ, không lưu sẵn HTML-encoded, JavaScript-escaped hoặc URL-encoded value chỉ để tiện một màn hình. Encoding khi lưu làm dữ liệu gắn với một output format, gây double encoding hoặc hiển thị sai khi cùng dữ liệu được dùng ở context khác.

Có ngoại lệ khi format lưu trữ được định nghĩa rõ, ví dụ nội dung rich HTML đã được sanitize theo một phiên bản policy. Khi đó cần ghi rõ semantics, version sanitizer/policy và cách tái xử lý khi policy thay đổi. Không gọi dữ liệu đó là “safe string” dùng được ở mọi nơi.

Khi đọc dữ liệu cũ, coi nó là không tin cậy cho đến khi biết rõ nguồn, schema và lịch sử xử lý. Database, cache, queue và file import đều có thể chứa dữ liệu đến từ luồng chưa được bảo vệ.

## 19. Tránh double encoding và encoding sai thứ tự

Double encoding xảy ra khi cùng một giá trị bị encode nhiều lần cho cùng context. Ví dụ `&` được chuyển thành `&amp;`, sau đó `&` trong entity tiếp tục bị encode thành `&amp;amp;`. Kết quả hiển thị sai và có thể làm các tầng decode không nhất quán.

Cách giảm lỗi:

- Giữ raw semantic value trong domain model.
- Không dùng tên biến chung như `safeValue`; đặt tên thể hiện context nếu cần, ví dụ `htmlText` hoặc `urlQueryValue`.
- Encode tại sink cuối cùng, ngay trước khi gọi API tạo output.
- Không decode lại dữ liệu đã parse trừ khi hợp đồng yêu cầu rõ.
- Không dùng encoder của context trước cho context sau.
- Test round-trip và output thực tế trên parser đích.

Nếu một giá trị được render ở hai sink, thực hiện hai lần xử lý độc lập từ semantic value gốc. Không lấy HTML-encoded string đưa tiếp vào JavaScript hoặc SQL.

## 20. Framework và thư viện: chọn API có hợp đồng rõ

Ưu tiên API có semantics rõ thay vì tự xây encoder:

| Nhu cầu | API/pattern nên tìm |
|---|---|
| HTML text | Template auto-escaping, DOM `textContent` |
| HTML attribute | Framework binding, DOM property, attribute encoder |
| Rich HTML | Parser-based sanitizer được duy trì |
| URL | WHATWG URL API, `URLSearchParams`, policy allowlist |
| JSON | JSON serializer của framework |
| SQL | Driver prepared statement/query builder có bind parameters |
| Shell | Process API nhận executable và arguments riêng |
| HTTP headers | Framework header API và validation |
| Logging | Structured logger và redaction processor |
| CSV | CSV writer/serializer, export policy cho spreadsheet |

Đọc tài liệu phiên bản cụ thể của framework. Một API tên `escape`, `sanitize` hoặc `safe` không đủ để kết luận nó bảo vệ context nào. Xác minh input type, output context, behavior khi lỗi và các option làm tắt escaping.

## 21. Kiểm thử output tại sink

Test phải xác nhận cách parser đích diễn giải kết quả, không chỉ kiểm tra chuỗi đầu ra có chứa một số ký tự mong đợi.

Các nhóm test:

- HTML text: markup-like input được hiển thị như text; không tạo element hoặc event.
- HTML attribute: quote, whitespace và control character không thoát khỏi attribute; dynamic attribute name không được phép.
- URL: scheme/host/port ngoài allowlist bị từ chối; query component được encode đúng; relative URL theo base cố định.
- JavaScript: input không thể đóng script element hoặc trở thành executable source; ưu tiên không có dynamic inline source.
- CSS: token ngoài allowlist bị từ chối; không tạo selector/property tùy ý.
- JSON: serializer tạo JSON hợp lệ; DTO không lộ field nội bộ; nhúng HTML được test riêng.
- SQL: value chứa quote/keyword vẫn được bind; identifier chỉ đến allowlist.
- Shell: metacharacter không trở thành shell syntax; option semantics và path được kiểm tra.
- Header: CR/LF và control character bị từ chối; filename Unicode theo API chuẩn.
- Log/CSV: newline, formula prefix, Unicode và dữ liệu nhạy cảm được xử lý đúng policy.
- Filesystem: traversal, absolute path, symlink và overwrite được kiểm soát.

Dùng test integration với browser/parser thật cho HTML, URL và CSP-related behavior khi cần. Unit test chỉ kiểm tra helper có thể bỏ sót việc framework tắt auto-escaping hoặc template dùng raw helper ở một route khác.

## 22. Kiểm thử taint flow và code review

Trong code review, tìm source và sink thay vì chỉ tìm chuỗi đáng ngờ. Các source thường gặp:

- HTTP request body, query, path, header và cookie.
- File upload, filename, archive entry và document metadata.
- Message broker, webhook, cache và database record cũ.
- Import CSV/XML/JSON và dữ liệu từ đối tác.
- Process stdout/stderr và error message từ service ngoài.

Các sink thường gặp:

- `innerHTML`, template raw output, DOM insertion và inline script.
- Redirect, `href`, `src`, CSS và navigation API.
- SQL execution, raw query, shell/process invocation.
- Response header, log, audit event, CSV export và email.
- File path, archive extraction, object metadata và public download.

Review từng đường đi: xác định parser, xác nhận API an toàn, xem encoder chạy ngay tại sink, kiểm tra không có decode/transform sau encoder và xác nhận test cover cả output phụ.

## 23. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý |
|---|---|---|
| Encode input một lần rồi tái sử dụng ở mọi nơi | Encoder không phù hợp context mới | Encode độc lập tại từng sink |
| Encode khi lưu database | Double encoding và phụ thuộc format | Lưu theo ngữ nghĩa, encode lúc xuất |
| Dùng HTML encoding để chống SQL injection | SQL parser không dùng HTML entity như cơ chế bind | Prepared statement |
| URL-encode rồi tin URL là hợp lệ | Scheme/host độc hại vẫn có thể được parse | URL parse và allowlist destination |
| JSON stringify rồi nhúng trực tiếp vào script | HTML parser có thể kết thúc script context | Tránh nhúng; dùng serializer chuyên dụng hoặc endpoint riêng |
| Sanitize HTML bằng regex | Bỏ sót grammar và parser behavior | Parser-based sanitizer với allowlist |
| Dùng `innerHTML` cho text | Stored/reflected XSS | `textContent` hoặc auto-escaping |
| Tự quote command string | Khác biệt giữa shell và option parser | Argument array, `shell: false`, validate option |
| Structured JSON log nhưng dashboard dùng `innerHTML` | XSS ở log viewer | Render field như text và encode theo UI context |
| CSV quote nhưng không xử lý formula | Spreadsheet có thể diễn giải cell như công thức | CSV serializer cộng formula policy |
| Path normalize rồi cho rằng đã sandbox | Symlink/race/permission vẫn có thể thoát | Containment, safe open API và OS permissions |

## 24. Ví dụ một giá trị đi qua nhiều sink

Giả sử `displayName` được nhận từ API, lưu vào database và sau đó dùng ở ba nơi:

1. Profile page: đọc semantic value và gán vào `textContent`.
2. Search query: bind semantic value làm SQL parameter.
3. Audit log: ghi thành field trong structured event, áp dụng redaction nếu có dữ liệu nhạy cảm.

~~~js
const displayName = record.displayName;

profileNode.textContent = displayName;

const matches = await pool.query(
  'SELECT id FROM users WHERE display_name = $1',
  [displayName]
);

logger.info({
  event: 'profile.viewed',
  displayName: redactIfSensitive(displayName)
});
~~~

Không cần tạo `encodedDisplayName` dùng chung. Mỗi sink dùng API có hợp đồng riêng; nếu sau này tên được đưa vào CSV export hoặc email HTML, phải thêm kiểm soát cho sink mới.

## 25. Checklist kiến trúc

- [ ] Liệt kê source dữ liệu không tin cậy và tất cả sink cuối cùng.
- [ ] Parser/Content-Type được chọn rõ; byte, depth và resource limits được áp dụng.
- [ ] Canonicalization/decode đúng số lần theo hợp đồng.
- [ ] Validation kiểm tra schema, range, enum, length và business rule.
- [ ] Authorization độc lập với validation và output encoding.
- [ ] Domain model giữ semantic value; không lưu HTML/JS/URL encoded string như dữ liệu chung.
- [ ] HTML text dùng text API hoặc auto-escaping.
- [ ] HTML attribute dùng binding/encoding đúng context và tên attribute cố định.
- [ ] URL được parse, kiểm tra scheme/host/port và encode component đúng cách.
- [ ] JavaScript/CSS không được tạo bằng cách nối input vào source.
- [ ] JSON dùng serializer và DTO field allowlist.
- [ ] SQL dùng bind parameter; dynamic identifier qua allowlist.
- [ ] Shell/process dùng executable cố định và argument array.
- [ ] Header được tạo bằng API chuẩn; CR/LF/control character bị từ chối.
- [ ] Log structured, có redaction và dashboard render như text.
- [ ] CSV có chính sách formula injection đã kiểm thử.
- [ ] Filename/path do server quản lý, containment và OS permission được áp dụng.
- [ ] Rich HTML dùng sanitizer được duy trì và policy allowlist có owner.
- [ ] Encoder chạy tại sink; không tái sử dụng output đã encode cho context khác.
- [ ] Có test integration cho mọi sink quan trọng và regression khi thêm sink mới.

## 26. Quy trình đưa sink mới vào hệ thống

Khi một tính năng thêm output mới, reviewer nên yêu cầu các thông tin sau trước khi merge:

1. Sink là gì và parser nào sẽ đọc output?
2. Source có thể bị ai kiểm soát và dữ liệu đã qua những bước parse/transform nào?
3. API an toàn hoặc encoder cụ thể nào được chọn?
4. Validation, canonicalization hoặc sanitization nào cần thiết ngoài encoding?
5. Dữ liệu có thể được cache, lưu lại hoặc phát sang downstream khác không?
6. Test nào chứng minh output được diễn giải như dự kiến?
7. Ai sở hữu policy/allowlist và cập nhật khi dependency thay đổi?

Nếu không trả lời được parser cuối cùng, chưa đủ cơ sở để chọn encoder. Nếu output đi qua nhiều parser, ghi lại từng ranh giới và kiểm soát tại mỗi ranh giới.

Output encoder ngay tại từng sink là nguyên tắc kiến trúc giúp dữ liệu không tin cậy luôn được diễn giải như data trong đúng context. Hãy giữ semantic value trong domain, dùng API an toàn để tách code khỏi data và chỉ encode hoặc sanitize theo parser đích ở thời điểm xuất. Khi thêm sink mới, cập nhật source-to-sink map, review và test tương ứng; không tái sử dụng một chuỗi đã encode như thể nó an toàn cho mọi nơi.
