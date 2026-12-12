# Checklist HTML, JS, CSS, URL, JSON và XML

Ứng dụng không chỉ nhận dữ liệu mà còn đưa dữ liệu ra nhiều ngữ cảnh: HTML page, JavaScript state, CSS style, URL, JSON API, XML message, log và template. Cùng một chuỗi có thể an toàn khi hiển thị như text nhưng nguy hiểm khi được diễn giải như markup, script, CSS hoặc URL. Vì vậy, kiểm soát output phải bắt đầu từ việc xác định chính xác sink và grammar mà trình duyệt hoặc consumer sẽ phân tích.

Checklist triển khai cần xác nhận ba việc riêng biệt. Validation kiểm tra dữ liệu có đúng hợp đồng và quy tắc nghiệp vụ không. Canonicalization đưa dữ liệu về biểu diễn chuẩn trước khi so sánh hoặc kiểm tra policy. Sanitization loại bỏ hoặc biến đổi cấu trúc không được phép trong một định dạng cụ thể. Output encoding biểu diễn dữ liệu sao cho nó vẫn là dữ liệu trong đúng context. Không thao tác nào thay thế hoàn toàn thao tác còn lại.

Bài học này thuộc phạm vi kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Nội dung cung cấp checklist cho HTML, JavaScript, CSS, URL, JSON và XML; cách chọn API và serializer; những kiểm soát ở response, template, browser và service consumer; cùng bằng chứng cần có trước khi phát hành.

## Kết quả cần đạt

Sau bài học, người phát triển và reviewer có thể:

- Xác định output context và sink thực tế của từng dữ liệu.
- Phân biệt validation, canonicalization, sanitization và output encoding.
- Dùng HTML text/attribute encoding và sanitizer theo đúng nhu cầu.
- Tránh đưa dữ liệu vào JavaScript source hoặc dynamic code.
- Dùng CSS property/value allowlist thay cho ghép CSS tùy ý.
- Parse và kiểm tra URL scheme, host, port và redirect.
- Dùng JSON serializer chuẩn và giữ JSON tách khỏi HTML/script context.
- Dùng XML serializer, namespace cố định và parser an toàn.
- Kiểm tra response headers, logs, exports, messages và browser rendering.
- Lập test evidence và tiêu chí go/no-go cho release.

## 1. Phân biệt bốn lớp kiểm soát

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Validation | Giá trị có đúng contract không? | quantity là integer trong miền 1 đến 100 |
| Canonicalization | Có nhiều biểu diễn tương đương cần quy về một dạng không? | Decode URL đúng một lần, chuẩn hóa identifier theo policy |
| Sanitization | Cấu trúc nào được phép tồn tại trong định dạng này? | Giữ thẻ rich text theo HTML allowlist |
| Output encoding | Làm sao giữ dữ liệu ở dạng dữ liệu trong sink? | Encode ký tự theo HTML text hoặc attribute context |

### 1.1 Validation không phải encoding

Một chuỗi có thể hợp lệ theo nghiệp vụ nhưng vẫn cần encode khi đưa vào HTML. Ví dụ tên hiển thị có thể chứa dấu nháy và dấu nhỏ hơn; đó là dữ liệu hợp lệ, nhưng không được nối trực tiếp vào HTML source.

Ngược lại, encoding không chứng minh giá trị hợp lệ. Một URL được encode đúng vẫn có thể dùng scheme không được phép. Một JSON string hợp lệ vẫn có thể chứa dữ liệu không được phép chia sẻ.

### 1.2 Canonicalization phải có thứ tự

Nếu validator kiểm tra một biểu diễn nhưng sink hoặc tầng sau dùng biểu diễn khác, dữ liệu có thể bypass policy. Quy định decode và canonicalization tại boundary cụ thể, từ chối encoding lỗi hoặc mơ hồ, rồi validate biểu diễn chuẩn. Không decode lần nữa ở tầng sau.

### 1.3 Sanitization dành cho cấu trúc có chủ đích

Sanitizer phù hợp khi sản phẩm thực sự cho phép một tập con cấu trúc, ví dụ rich text HTML. Nếu chỉ cần hiển thị văn bản, dùng text node hoặc textContent. Không sanitize bằng regex tự viết để xử lý HTML, CSS hoặc JavaScript grammar.

### 1.4 Output encoding phụ thuộc context

Không có một hàm encode chung cho mọi output. HTML text, HTML attribute, JavaScript string, URL component, CSS value, JSON string và XML text có quy tắc khác nhau. Không tái sử dụng encoder của một context cho context khác.

## 2. Lập inventory nguồn dữ liệu và sink

Trước release, lập danh sách dữ liệu đi qua các ranh giới:

- Request body, query, path parameter và header.
- Dữ liệu lưu trong database hoặc cache.
- Message queue, webhook và event bus.
- File upload, metadata và tên file.
- Dữ liệu từ service hoặc đối tác.
- CMS, rich text editor và template variable.
- Configuration có thể thay đổi bởi operator.
- Dữ liệu từ browser storage, URL fragment hoặc postMessage.

Ghi lại nơi dữ liệu được sử dụng:

| Sink | Ví dụ | Kiểm soát chính |
|---|---|---|
| HTML text | Nội dung bài viết, tên người dùng | Text node hoặc HTML text encoding |
| HTML attribute | title, alt, data-* | Attribute encoding hoặc DOM API phù hợp |
| HTML markup | Rich text, nội dung CMS | Sanitizer allowlist, Trusted Types nếu hỗ trợ |
| JavaScript | Script state, inline code | Tránh nối source; truyền dữ liệu qua JSON-safe channel |
| CSS | Màu, kích thước, class | Property và value allowlist |
| URL | href, src, redirect, fetch target | URL parser, scheme/host allowlist |
| JSON | API response, message payload | JSON serializer và response DTO |
| XML | Partner integration, SOAP | XML serializer, namespace/schema |
| Log | Error, audit, telemetry | Structured logging, redaction, control-character handling |

Mỗi flow nên ghi nguồn, bước decode, validator, canonicalization, sanitizer/encoder, sink, owner và test. Dữ liệu đã lưu trong database không tự động đáng tin cậy; nó có thể đến từ phiên bản ứng dụng cũ, import, partner hoặc user khác.

## 3. Checklist HTML text và attribute

### 3.1 HTML text

Nếu mục tiêu là hiển thị văn bản, ưu tiên API tạo text node hoặc textContent:

~~~js
const message = document.querySelector("#message");
message.textContent = untrustedText;
~~~

Kiểm tra:

- [ ] Văn bản được render như text node.
- [ ] Input có dấu nhỏ hơn, dấu lớn hơn, ampersand và dấu nháy không tạo element.
- [ ] Không có script, event handler hoặc network request phát sinh.
- [ ] Không dùng innerHTML chỉ để chèn text.
- [ ] Template engine bật auto-escaping cho HTML text.
- [ ] Không có helper đánh dấu nội dung là raw/safe mà không qua review.

### 3.2 HTML attribute

Với attribute, dùng template engine có context-aware escaping hoặc DOM API phù hợp:

~~~js
const link = document.createElement("a");
link.textContent = label;
link.setAttribute("title", title);
~~~

Kiểm tra:

- [ ] Giá trị vẫn nằm trong attribute dự kiến.
- [ ] Không thể tạo attribute mới bằng dấu nháy hoặc whitespace.
- [ ] Không đưa dữ liệu vào event handler attribute như onclick.
- [ ] Không dùng setAttribute để bỏ qua URL validation cho href/src.
- [ ] Attribute nhạy cảm được giới hạn theo allowlist.
- [ ] Không chèn raw fragment vào thẻ HTML.

Một số attribute có semantics riêng. href, src, style, srcdoc và event handler không được bảo vệ chỉ bằng attribute encoding. Cần kiểm tra URL, CSS hoặc loại bỏ sink nguy hiểm tương ứng.

### 3.3 HTML rich text

Nếu sản phẩm cần rich text, xác định allowlist thẻ, attribute và URL scheme. Dùng sanitizer HTML được duy trì; không dùng regex hoặc replace thủ công.

- [ ] Chỉ thẻ cần thiết được cho phép.
- [ ] Chỉ attribute cần thiết được cho phép.
- [ ] Event handler attribute bị loại bỏ.
- [ ] URL scheme được kiểm soát.
- [ ] SVG/MathML và namespace được xử lý theo policy.
- [ ] Sanitizer version được cập nhật và kiểm thử.
- [ ] Không sửa/nối dữ liệu không tin cậy sau sanitize.
- [ ] Trusted Types được bật khi browser support và ứng dụng phù hợp.
- [ ] Không có identity/default policy pass-through.

## 4. Checklist JavaScript context

Dữ liệu không nên trở thành JavaScript source. Ưu tiên external script, module và DOM API. Truyền dữ liệu qua API JSON hoặc cơ chế state của framework thay vì nối chuỗi vào inline script.

Ví dụ an toàn hơn:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();
document.querySelector("#name").textContent = profile.displayName;
~~~

Kiểm tra:

- [ ] Không dùng eval hoặc Function với dữ liệu động.
- [ ] Không truyền string vào setTimeout/setInterval.
- [ ] Không nối request data vào inline script.
- [ ] Không tạo event handler từ chuỗi.
- [ ] Không đưa dữ liệu người dùng vào script URL.
- [ ] State được truyền qua serializer/loader chính thức của framework.
- [ ] Nếu nhúng JSON vào HTML, dùng cơ chế script-safe embedding của framework.
- [ ] Kiểm tra dấu đóng script, dấu nháy, backslash, newline và Unicode separator.
- [ ] CSP script-src được kiểm thử trên browser.
- [ ] Nonce/hash được tạo và gắn với đúng response nếu sử dụng.

JSON serialization tự nó không bảo vệ một chuỗi khi được nhúng vào script element. JSON và JavaScript có các quy tắc grammar liên quan nhưng không đồng nhất; cần serializer hoặc framework có cơ chế embedding an toàn.

## 5. Checklist CSS context

Không đưa raw input vào CSS source, style attribute hoặc selector. Nếu sản phẩm cho phép người dùng chọn màu, cỡ chữ hoặc layout, ánh xạ lựa chọn sang giá trị cố định.

Ví dụ:

~~~ts
const colors = {
  blue: "#2457A7",
  green: "#237A45",
  gray: "#606770"
} as const;

function getThemeColor(value: string): string {
  if (!Object.hasOwn(colors, value)) {
    throw new Error("Unsupported color");
  }
  return colors[value as keyof typeof colors];
}
~~~

Kiểm tra:

- [ ] CSS property name do ứng dụng cố định.
- [ ] CSS value đến từ allowlist hoặc parser theo grammar cần thiết.
- [ ] Không nối raw input vào style string.
- [ ] Không cho người dùng điều khiển selector hoặc stylesheet source.
- [ ] URL trong CSS được kiểm soát theo policy.
- [ ] Không cho phép expression hoặc cú pháp legacy nguy hiểm.
- [ ] CSP style-src phù hợp với kiến trúc.
- [ ] Browser test xác nhận computed style đúng và không tạo request ngoài ý muốn.

Không có một CSS encoder tổng quát thay thế allowlist property/value. Sanitizer HTML cũng không tự bảo đảm style an toàn.

## 6. Checklist URL, href, src và redirect

URL phải được parse bằng URL parser phù hợp, sau đó kiểm tra scheme, host, port và các thành phần theo use case. Percent-encoding là biểu diễn dữ liệu, không phải biện pháp xác thực destination.

Ví dụ:

~~~js
function parseAllowedLink(raw) {
  const url = new URL(raw, window.location.origin);

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported URL scheme");
  }

  const allowedHosts = new Set([
    "docs.example.test",
    "support.example.test"
  ]);

  if (!allowedHosts.has(url.hostname)) {
    throw new TypeError("Unsupported destination");
  }

  return url;
}
~~~

Kiểm tra:

- [ ] URL được parse bằng API chuẩn.
- [ ] Scheme được allowlist; HTTPS là mặc định cho link ngoài.
- [ ] Host được so sánh chính xác, không dùng contains/endsWith lỏng.
- [ ] Port được kiểm soát nếu có ý nghĩa.
- [ ] Userinfo trong URL bị từ chối nếu không cần.
- [ ] Redirect target được kiểm tra độc lập.
- [ ] javascript:, data: và scheme ngoài policy bị từ chối.
- [ ] Protocol-relative URL được xử lý theo contract.
- [ ] IDN/punycode và hostname trailing dot được xem xét.
- [ ] URL được encode theo component khi xây dựng query/path.
- [ ] Không double-decode hoặc validate trước một decode khác ở tầng sau.
- [ ] Link mở tab mới dùng rel phù hợp như noopener khi cần.
- [ ] Download filename không chứa path hoặc header control character.

Encoding URL component không thay URL validation. Một URL có thể được encode hoàn hảo nhưng vẫn trỏ tới host hoặc scheme không đáng tin.

## 7. Checklist JSON

Dùng serializer JSON chuẩn của runtime hoặc thư viện được duy trì. Không nối JSON bằng string concatenation. Tạo DTO theo allowlist để không serialize entity hoặc object nội bộ trực tiếp.

Ví dụ:

~~~ts
const response = {
  id: user.publicId,
  displayName: user.displayName,
  avatarUrl: user.avatarUrl
};

const body = JSON.stringify(response);
~~~

Kiểm tra:

- [ ] JSON được tạo bằng serializer, không tự ghép chuỗi.
- [ ] Response DTO chỉ chứa field cần thiết.
- [ ] Password hash, token, internal note và metadata nội bộ bị loại khỏi DTO.
- [ ] Unknown field và nested object được xử lý theo schema.
- [ ] Undefined, null và missing có semantics rõ.
- [ ] BigInt, integer lớn, decimal và tiền tệ không mất chính xác.
- [ ] Date/time có timezone và format thống nhất.
- [ ] NaN/Infinity và circular reference được xử lý rõ.
- [ ] Content-Type là application/json phù hợp.
- [ ] Charset/bytes được thống nhất, thường là UTF-8.
- [ ] JSON không được nối vào HTML/JavaScript sink mà không có xử lý context tiếp theo.
- [ ] API error không trả stack trace, path, SQL hoặc dependency version.
- [ ] Response size và nesting depth có giới hạn.

JSON serializer chỉ bảo vệ grammar JSON. Nó không tự sanitize HTML, kiểm tra URL, authorize field hoặc ngăn consumer dùng dữ liệu sai context.

## 8. Checklist XML

Dùng XML builder/serializer được duy trì. Không nối dữ liệu vào XML string. Tên element, attribute và namespace nên do ứng dụng kiểm soát; input chỉ đi vào text/attribute value thông qua API của serializer.

Kiểm tra:

- [ ] XML được tạo bằng builder/serializer, không nối chuỗi.
- [ ] Element name, attribute name và namespace cố định hoặc allowlist.
- [ ] Text và attribute được escape bởi serializer.
- [ ] XML declaration khớp encoding bytes thực tế.
- [ ] Content-Type và charset đúng hợp đồng.
- [ ] XSD hoặc schema contract được kiểm tra khi cần.
- [ ] Không chèn raw XML fragment không được kiểm tra.
- [ ] Parser consumer tắt DTD/external entity nếu không cần.
- [ ] XXE và external resource loading được test ở phía nhận.
- [ ] Namespace, duplicate element và malformed XML được xử lý rõ.
- [ ] Payload size, nesting và entity expansion có giới hạn.
- [ ] Không trả path hoặc exception detail từ XML parser cho caller.

XML serializer xử lý cú pháp output nhưng không tự chứng minh schema hoặc business rule. Cấu hình parser ở consumer là một phần khác của bảo mật.

## 9. Canonicalization và validation tại input boundary

Trước khi dữ liệu được sử dụng hoặc đưa ra output, xác định cách biểu diễn chuẩn:

- Decode transport encoding đúng một lần.
- Từ chối invalid encoding và input mơ hồ.
- Chuẩn hóa Unicode chỉ khi field policy yêu cầu.
- Parse URL/path bằng API phù hợp.
- Validate sau canonicalization.
- Dùng đúng giá trị đã validate ở các tầng sau.
- Không decode/normalize lại theo quy tắc khác.

Kiểm tra các trường hợp:

- Percent-encoded separator và double encoding.
- Unicode NFC/NFD và compatibility character.
- Case variation và whitespace.
- Null byte/control character.
- Duplicate JSON key hoặc query parameter.
- Parser khác nhau giữa proxy, gateway và application.
- Chuỗi quá dài trước và sau normalization.

Không áp dụng cùng một normalization cho mọi field. Password, token, display name, identifier và URL có semantics khác nhau.

## 10. Sanitization và output encoding trong template

Template engine auto-escaping giúp giảm lỗi, nhưng cần xác nhận context và các điểm bypass.

- [ ] Auto-escaping bật trong production.
- [ ] Biết rõ template engine đang escape HTML text hay attribute context.
- [ ] Raw/safe/triple-brace helper được review.
- [ ] Không đưa dữ liệu không tin cậy vào script/style block.
- [ ] Rich text được sanitize theo allowlist.
- [ ] URL attribute được validate trước khi render.
- [ ] Helper không nhận raw string rồi đánh dấu trusted vô điều kiện.
- [ ] Template partial và component nested được kiểm tra.
- [ ] Framework upgrade không làm thay đổi semantics escaping ngoài dự kiến.
- [ ] Browser test xác nhận DOM cuối cùng.

Không cho rằng auto-escaping xử lý mọi context. Template có thể hỗ trợ HTML text nhưng không tự làm JavaScript, CSS hoặc URL an toàn.

## 11. Response headers và các output không phải body

Output còn xuất hiện trong header, cookie, filename, log, message và export.

Kiểm tra:

- [ ] Content-Type chính xác theo response.
- [ ] X-Content-Type-Options: nosniff được cấu hình phù hợp.
- [ ] Content-Security-Policy được gửi và kiểm thử.
- [ ] Referrer-Policy giảm rò rỉ URL/referrer theo yêu cầu.
- [ ] Strict-Transport-Security dùng đúng phạm vi khi HTTPS đã sẵn sàng.
- [ ] Content-Disposition filename được tạo an toàn và không chứa CR/LF/path.
- [ ] Redirect Location được validate.
- [ ] Cookie có Secure, HttpOnly, SameSite phù hợp.
- [ ] Không expose Server/X-Powered-By hoặc dependency version ngoài policy.
- [ ] Error response không chứa stack trace, filesystem path hoặc SQL.
- [ ] Log dùng structured fields, redaction và xử lý control character.
- [ ] Message/webhook payload có schema và DTO riêng.
- [ ] Export CSV được kiểm tra formula injection nếu hướng tới spreadsheet.

## 12. JSON/XML message và serializer

Khi gửi dữ liệu sang service khác, broker hoặc partner:

- [ ] Event/message DTO được định nghĩa riêng.
- [ ] Serializer được duy trì và có bản vá bảo mật.
- [ ] Không serialize domain entity trực tiếp.
- [ ] JSON/XML/binary format được thống nhất giữa producer và consumer.
- [ ] UTF-8 hoặc binary encoding được khai báo rõ.
- [ ] Schema version và compatibility policy được quản lý.
- [ ] Unknown field/enum có cách xử lý an toàn.
- [ ] Message size, array length và nesting depth có giới hạn.
- [ ] Signing/encryption áp dụng trên bytes hoặc canonical form đúng đặc tả.
- [ ] Consumer không deserialize object type tùy ý.
- [ ] Lỗi serialize không publish payload một phần hoặc retry vô hạn.
- [ ] Logs không chứa raw payload nhạy cảm.

Không dùng Base64 thay encryption. Không dùng JSON escaping thay HTML encoding. Không ký object rồi serialize lại theo cách làm thay đổi bytes nếu chữ ký được tính trên representation cụ thể.

## 13. Checklist test theo từng context

Test phải xác nhận hành vi trong sink thật, không chỉ gọi hàm encoder.

| Context | Test input | Assertion |
|---|---|---|
| HTML text | Markup-like text, quotes, ampersand | Chỉ tạo text node |
| HTML attribute | Quote, whitespace, control chars | Không tạo attribute mới |
| Rich HTML | Event handler, script-like tag, URL scheme lạ | Sanitizer loại bỏ theo allowlist |
| JavaScript | Quote, backslash, closing script marker, Unicode separator | Không tạo code hoặc execution |
| CSS | Delimiter, URL-like value, token lạ | Chỉ property/value được phép |
| URL | javascript scheme, host giả, port lạ, encoded separator | Từ chối destination ngoài policy |
| JSON | Unicode, null, BigInt, number lớn, unknown field | Parse/serialize đúng contract |
| XML | Ampersand, angle bracket, namespace, malformed input | Well-formed và schema hợp lệ |
| Headers | CR/LF, path, filename, token | Không header injection hoặc disclosure |
| Logs | Newline, control chars, secret sentinel | Structured, redacted, không log forging |

### 13.1 Unit test

- Test validator, canonicalizer, sanitizer và encoder riêng.
- Test boundary min/max, byte length và Unicode.
- Test unknown fields, null/missing và nested object.
- Test URL scheme/host allowlist.
- Test JSON/XML serializer round-trip.
- Test exception và redaction policy.

### 13.2 Integration test

- Gọi endpoint qua framework parser thật.
- Kiểm tra status, headers và response body.
- Kiểm tra database/file/message không có side effect khi input invalid.
- Kiểm tra authorization và response DTO.
- Kiểm tra template rendering sau middleware/interceptor.
- Kiểm tra message producer/consumer và schema compatibility.

### 13.3 Browser test

- Chạy browser automation trên engine được hỗ trợ.
- Quan sát DOM, network, console và CSP violation.
- Xác nhận marker không thực thi.
- Kiểm tra text, attribute, URL và rich HTML.
- Kiểm tra CORS, cookie, CSP và Trusted Types nếu được dùng.
- Kiểm tra hydration, client-side route và lazy component.

### 13.4 Regression và fuzzing

Lưu payload tái hiện lỗi đã sửa thành regression test. Bổ sung property-based testing hoặc fuzzing có giới hạn tài nguyên cho parser, canonicalizer, sanitizer và serializer. Fuzzing không thay thế boundary test deterministic.

## 14. Bằng chứng release cần lưu

Mỗi checklist item quan trọng cần có bằng chứng:

- Test ID và kết quả pass/fail.
- Commit hoặc artifact version được kiểm tra.
- Browser/engine version và môi trường.
- Response headers thực tế từ ingress/CDN.
- DOM assertion hoặc screenshot không chứa dữ liệu thật.
- CSP report/violation đã được phân loại.
- CORS test từ allowed và untrusted origin.
- Serializer/schema version và cross-language test.
- Dependency version và advisory status trong inventory nội bộ.
- Exception/log redaction test.
- Owner và thời điểm chấp thuận ngoại lệ.

Không lưu payload chứa secret hoặc dữ liệu cá nhân trong evidence. Dùng sentinel giả và redaction. Không chỉ lưu ảnh chụp console; cần assertions có thể chạy lại.

## 15. Tiêu chí go/no-go

Chỉ phát hành khi:

- Không còn raw input đi vào sink nguy hiểm mà không có kiểm soát phù hợp.
- Mỗi output context có encoder, sanitizer hoặc safe API đúng loại.
- URL và CSS value có policy riêng.
- JSON/XML dùng serializer chuẩn và contract rõ.
- Response không lộ field nội bộ hoặc diagnostics.
- Security headers được kiểm tra trên endpoint triển khai thực tế.
- Browser tests xác nhận rendering và CSP/CORS behavior.
- Không có marker execution hoặc network request ngoài ý muốn.
- Invalid input không tạo side effect.
- Ngoại lệ còn lại có owner, phạm vi, thời hạn và biện pháp giảm thiểu.

Nếu một sink chưa được xác minh, một response có field nhạy cảm, một serializer không được duy trì hoặc một test browser thất bại, giữ release cho tới khi có quyết định rủi ro được phê duyệt theo quy trình.

## 16. Các lỗi triển khai thường gặp

- **Dùng một encoder cho mọi context:** HTML, JS, CSS, URL, JSON và XML có grammar khác nhau.
- **Xem validation là output encoding:** giá trị hợp lệ vẫn có thể phá cú pháp sink.
- **Decode sau validation:** biểu diễn thay đổi sau khi policy đã kiểm tra.
- **Dùng regex để sanitize HTML/CSS/JS:** không xử lý đầy đủ grammar và parser behavior.
- **Serialize entity trực tiếp:** field nội bộ mới có thể tự xuất hiện.
- **Dùng JSON serializer để nhúng script:** JSON không tự an toàn trong HTML script context.
- **Dùng attribute encoding cho href:** scheme nguy hiểm vẫn có thể hợp lệ về cú pháp.
- **Cho raw HTML vì template auto-escape:** bypass helper làm mất bảo vệ.
- **Nối CSS từ request:** value có thể thay đổi cấu trúc stylesheet.
- **Nối XML bằng chuỗi:** escaping, namespace và encoding dễ sai.
- **Không kiểm tra response headers:** dữ liệu có thể rò qua header hoặc filename.
- **Chỉ test encoder unit:** bỏ sót framework, browser, proxy và cache.
- **Coi CSP là cách sửa XSS:** CSP là defense-in-depth, không thay sink-safe coding.
- **Coi CORS là authorization:** client ngoài browser vẫn có thể gọi API.
- **Không giữ evidence:** lỗi có thể quay lại khi nâng framework hoặc thay serializer.

## 17. Checklist tổng hợp trước khi phát hành

### HTML

- [ ] Text dùng textContent/text node hoặc auto-escaped template.
- [ ] Attribute dùng context-aware escaping/API phù hợp.
- [ ] Không đưa dữ liệu vào event handler attribute.
- [ ] Rich HTML qua sanitizer allowlist được duy trì.
- [ ] Raw HTML helper và Trusted Types policy được review.

### JavaScript

- [ ] Không nối dữ liệu vào script source.
- [ ] Không dùng eval, Function hoặc string-based timer với dữ liệu động.
- [ ] State được truyền qua JSON-safe framework mechanism.
- [ ] Script URL đến từ manifest/allowlist.
- [ ] CSP nonce/hash và script-src được test.

### CSS

- [ ] Property name cố định.
- [ ] Value qua allowlist/parser phù hợp.
- [ ] Không nối input vào CSS source hoặc style string.
- [ ] URL trong CSS được kiểm soát.
- [ ] Browser computed style và network behavior được test.

### URL

- [ ] Parse bằng URL API.
- [ ] Scheme/host/port được allowlist.
- [ ] Không dùng suffix/substring matching lỏng.
- [ ] Redirect và protocol-relative URL được kiểm tra.
- [ ] Không double-decode.
- [ ] Filename/header không chứa path hoặc CR/LF.

### JSON

- [ ] Dùng serializer chuẩn.
- [ ] DTO allowlist và runtime schema validation.
- [ ] Null/missing/undefined và number precision được quy định.
- [ ] Content-Type/UTF-8 đúng.
- [ ] Không nhúng JSON vào HTML/JS mà thiếu context-safe mechanism.

### XML

- [ ] Dùng XML builder/serializer được duy trì.
- [ ] Namespace và element name được kiểm soát.
- [ ] Encoding declaration khớp bytes.
- [ ] Schema validation khi cần.
- [ ] Consumer parser không bật DTD/external entity ngoài nhu cầu.

### Cross-cutting

- [ ] Canonicalization và validation theo thứ tự thống nhất.
- [ ] Sanitization chỉ dùng cho cấu trúc được cho phép.
- [ ] Response, logs, exports, messages và headers đều được review.
- [ ] CORS/CSP/security headers được test trên browser và ingress.
- [ ] Unit, integration, browser và regression tests pass.
- [ ] Evidence không chứa secret hoặc dữ liệu cá nhân.
- [ ] Ngoại lệ có owner, scope và expiry.

## Kết luận

Checklist HTML, JS, CSS, URL, JSON và XML phải bắt đầu từ việc xác định sink và grammar thực tế. Dùng text API cho văn bản, sanitizer cho rich HTML, allowlist cho CSS/URL, tránh dynamic JavaScript và serializer chuẩn cho JSON/XML. Canonicalization phải diễn ra nhất quán trước validation; output encoding phải đúng context; response DTO, header, log và message cũng cần được kiểm soát. Kiểm thử trên server, browser và artifact triển khai để xác nhận dữ liệu vẫn là dữ liệu, không tạo cấu trúc hoặc hành vi ngoài ý muốn. Chỉ phát hành khi các sink đã có owner, policy rõ và bằng chứng regression có thể tái hiện.
