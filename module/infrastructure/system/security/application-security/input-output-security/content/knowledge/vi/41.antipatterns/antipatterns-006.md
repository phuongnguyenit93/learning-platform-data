# Render user HTML mà không sanitize

Render HTML do người dùng cung cấp trực tiếp vào trang là một anti-pattern nghiêm trọng. HTML không chỉ là văn bản có dấu ngoặc nhọn; trình duyệt diễn giải nó thành cây DOM có thể chứa script, event handler, URL điều hướng, resource tải ngoài, form, frame và các cấu trúc tương tác. Nếu ứng dụng đưa raw HTML vào một HTML sink, nội dung đó có thể tạo hành vi dưới origin của ứng dụng và dẫn tới Cross-Site Scripting (XSS), giả mạo giao diện, đánh cắp dữ liệu phiên hoặc thực hiện thao tác thay mặt người dùng.

Rủi ro vẫn tồn tại khi nội dung đến từ người dùng đã đăng nhập, quản trị viên, CMS, webhook, database hoặc file upload. Lưu dữ liệu vào database không làm nó đáng tin. Kiểm tra MIME type, antivirus, input validation hay Content Security Policy cũng không thay thế HTML sanitization.

Cách xử lý phụ thuộc mục đích hiển thị. Nếu chỉ cần văn bản, render bằng text API hoặc template auto-escaping. Nếu sản phẩm cần rich text, dùng HTML sanitizer dựa trên parser với allowlist phần tử, thuộc tính và URL scheme. Chỉ đưa kết quả đã sanitize vào đúng HTML sink được chỉ định. Không tắt auto-escaping toàn template và không dùng regex để tự lọc HTML.

## 1. Vì sao raw user HTML nguy hiểm?

Browser không hiển thị HTML như một chuỗi ký tự. Nó parse markup, sửa một số cấu trúc sai cú pháp, giải mã character references, chuẩn hóa tag/attribute và tạo DOM. Một node trong DOM có thể kích hoạt hành vi khi được parse, tải, focus, click, submit hoặc khi một sự kiện xảy ra.

Ví dụ, một bài viết rich text có thể chứa:

~~~html
<p>Thông báo từ người dùng</p>
<script>marker</script>
<img src="invalid-resource" onerror="marker">
<a href="javascript:marker">Mở nội dung</a>
~~~

Các giá trị marker ở đây chỉ là chuỗi nhận diện để minh họa cấu trúc cần loại bỏ; không dùng chúng để thực thi trong môi trường thật. Nếu ứng dụng render trực tiếp nội dung trên, browser có thể tạo script element, event-handler attribute hoặc URL có scheme nguy hiểm.

Các hậu quả có thể gồm:

- Đọc dữ liệu mà JavaScript cùng origin có quyền truy cập.
- Gửi request dưới phiên hiện tại của người dùng.
- Thay đổi nội dung trang để lừa người dùng nhập thông tin.
- Tạo liên kết hoặc form dẫn tới đích ngoài ý muốn.
- Nạp tài nguyên từ host ngoài và làm lộ metadata request.
- Can thiệp vào các thao tác trong ứng dụng bằng quyền của người đang xem trang.
- Làm ảnh hưởng nhiều người dùng nếu nội dung được lưu và hiển thị lại.

Với stored XSS, một nội dung được lưu một lần có thể ảnh hưởng mọi người dùng xem trang đó. Với reflected XSS, dữ liệu từ request được đưa vào response ngay trong request hiện tại. Với DOM-based XSS, JavaScript phía client đưa dữ liệu vào sink nguy hiểm. Cả ba trường hợp đều có thể liên quan đến việc ứng dụng tin raw HTML.

## 2. Xác định nguồn và ranh giới tin cậy

Mọi HTML không do ứng dụng kiểm soát trực tiếp phải được xem là không tin cậy cho tới khi được xử lý theo policy phù hợp.

Nguồn thường gặp:

| Nguồn | Ví dụ | Cách nhìn nhận |
|---|---|---|
| Form rich text | Nội dung bài viết, bình luận, mô tả | Người dùng kiểm soát markup |
| File upload | HTML export, email archive, tài liệu | File có thể chứa active content |
| CMS | Nội dung biên tập hoặc import | Cần phân quyền và sanitize theo policy |
| Webhook/API ngoài | Nội dung do đối tác gửi | Có thể thay đổi hoặc bị xâm phạm |
| Database | HTML đã lưu từ phiên trước | Storage không phải ranh giới tin cậy |
| Cache/search index | Bản sao nội dung đã lưu | Có thể chứa output cũ hoặc policy cũ |
| Nội dung do admin nhập | Mẫu email, thông báo, banner | Quyền admin không biến HTML thành safe code |

Xác thực người gửi chỉ xác định danh tính hoặc quyền gửi dữ liệu. Nó không chứng minh nội dung an toàn. Một tài khoản hợp lệ có thể bị chiếm quyền; một admin có thể vô tình dán markup không phù hợp; một tích hợp bên thứ ba có thể thay đổi cách serialize nội dung.

Nên phân loại rõ các dạng nội dung:

- Plain text: chỉ cần hiển thị ký tự.
- Rich text: chỉ cho phép một tập markup nhỏ đã định nghĩa.
- HTML document: tài liệu hoàn chỉnh, có thể chứa nhiều hành vi browser.
- Trusted application template: code do đội phát triển review và quản lý phiên bản.

Không dùng chung một trường dữ liệu hoặc một cờ trusted cho tất cả loại nội dung này.

## 3. Nhận diện HTML sink nguy hiểm

Một HTML sink là API hoặc cơ chế mà browser/framework diễn giải chuỗi thành markup. Những điểm thường cần review:

| Sink hoặc tính năng | Rủi ro |
|---|---|
| innerHTML | Parse chuỗi thành DOM |
| outerHTML | Thay thế node bằng markup được parse |
| insertAdjacentHTML | Parse chuỗi và chèn vào DOM |
| document.write | Ghi markup vào document |
| React dangerouslySetInnerHTML | Bỏ qua cơ chế render text thông thường |
| Vue v-html | Chèn nội dung như HTML |
| Angular bypassSecurityTrustHtml | Đánh dấu giá trị là trusted, bỏ qua một lớp bảo vệ |
| Template engine raw/unescaped output | In chuỗi mà không auto-escape |
| Markdown renderer có raw HTML | Chuyển Markdown thành HTML và có thể giữ markup gốc |

Tên API có thể khác giữa framework và version, nhưng nguyên tắc giống nhau: nếu chuỗi được diễn giải thành HTML, cần biết rõ nguồn và trạng thái sanitize của nó.

### Render text an toàn

Nếu người dùng chỉ cần nhập mô tả hoặc ghi chú, dùng text sink:

~~~javascript
const paragraph = document.createElement("p");
paragraph.textContent = userText;
container.append(paragraph);
~~~

textContent tạo text node. Các ký tự như dấu ngoặc nhọn được hiển thị như văn bản thay vì được parse thành element. Trong React, truyền chuỗi như child thông thường cũng được escape theo cơ chế render mặc định:

~~~jsx
function Comment({ text }) {
  return <p>{text}</p>;
}
~~~

Không cần HTML sanitizer cho plain text nếu ứng dụng giữ dữ liệu ở dạng text và render qua text sink đúng cách.

## 4. Anti-pattern: tắt escaping để giữ định dạng

Một số template engine tự động escape dữ liệu khi render. Developer có thể tắt escaping để giữ thẻ HTML do người dùng nhập, ví dụ dùng cú pháp raw output hoặc helper đánh dấu chuỗi là safe.

Đây là lỗi thiết kế nếu giá trị chưa qua sanitizer phù hợp.

Không làm:

~~~text
{{{ userHtml }}}
~~~

hoặc:

~~~javascript
container.innerHTML = userHtml;
~~~

Các cú pháp và API cụ thể tùy framework. Điểm chung là ứng dụng đã yêu cầu engine/browser diễn giải chuỗi thành markup. Nếu dữ liệu đến từ người dùng, phải sanitize trước bằng thư viện phù hợp hoặc render dưới dạng text.

Không tắt auto-escaping toàn cục để sửa một trang rich text. Giữ escaping mặc định cho mọi field plain text và tạo một đường hiển thị riêng cho nội dung rich text đã được xử lý.

## 5. Khi nào cần sanitizer?

Chỉ dùng HTML sanitizer khi sản phẩm thực sự cần cho người dùng định dạng nội dung bằng một tập HTML giới hạn. Nếu sản phẩm chỉ cần text, textContent hoặc template auto-escaping đơn giản hơn và có bề mặt lỗi nhỏ hơn.

Một rich-text policy có thể cho phép:

- Đoạn văn và xuống dòng.
- Nhấn mạnh, in nghiêng.
- Danh sách có thứ tự và không thứ tự.
- Một số heading.
- Liên kết với URL đã kiểm tra.
- Hình ảnh qua media pipeline do ứng dụng kiểm soát, nếu sản phẩm cần.

Không cho phép mặc định:

- Script, iframe, object, embed.
- Event-handler attributes.
- Form, input, button hoặc các phần tử tương tác không cần thiết.
- Element base và meta có hành vi document.
- Style, link hoặc CSS tùy ý.
- SVG/MathML nếu chưa có policy riêng.
- URL scheme ngoài allowlist.
- Attribute không có nhu cầu nghiệp vụ.

Policy phải phản ánh đúng chức năng. Mỗi element hoặc attribute được thêm vào đều làm tăng phần cần review và kiểm thử.

## 6. Dùng sanitizer dựa trên parser, không dùng regex

HTML có grammar phức tạp và browser có quy tắc phục hồi markup sai cú pháp. Một regex tìm chuỗi script, onerror hoặc javascript: không thể hiểu đầy đủ cấu trúc HTML, namespace, character reference, duplicate attribute hay cách parser sửa DOM.

Các lỗi thường gặp khi tự lọc bằng regex:

- Chỉ tìm chữ thường trong khi tag/attribute có thể được viết hoa hoặc hỗn hợp.
- Chỉ xóa thẻ script nhưng bỏ event handler trên element khác.
- Không xử lý URL trong href, src, srcset, action hoặc poster.
- Không xử lý character references và các dạng encoding.
- Không hiểu nội dung lồng nhau hoặc markup malformed.
- Xóa nhầm text hợp lệ nhưng vẫn bỏ sót cấu trúc nguy hiểm.
- Tạo output khác với DOM browser thực tế parse.

Dùng sanitizer được duy trì, dựa trên parser HTML và có policy allowlist. Một sanitizer phù hợp nên parse input, duyệt cây node, áp dụng policy cho tag/attribute/URL/namespace và serialize lại output.

Không viết sanitizer bằng chuỗi replace. Không coi một vài regex blacklist là biện pháp chống XSS.

## 7. Thiết kế allowlist cho rich text

Allowlist xác định chính xác phần tử và thuộc tính sản phẩm cần. Mặc định từ chối phần còn lại.

Ví dụ policy giới hạn:

| Element | Attribute có thể cho phép | Kiểm soát bổ sung |
|---|---|---|
| p, br | Không cần attribute | Giữ cấu trúc đoạn cơ bản |
| strong, em, b, i | Không cần attribute | Chỉ dùng để định dạng |
| ul, ol, li | Có thể không cần attribute | Giới hạn nesting nếu sản phẩm cần |
| h2, h3 | Không cần attribute | Chỉ cho heading được hỗ trợ |
| blockquote | Không cần attribute | Không giữ style tùy ý |
| a | href, title | Parse URL, allowlist scheme/host, kiểm soát target |
| img | src, alt, width, height nếu cần | URL media được kiểm soát, giới hạn kích thước |

Đây là ví dụ định hướng, không phải policy mặc định cho mọi ứng dụng. Nếu không cần ảnh, bỏ img. Nếu chỉ cho link nội bộ, kiểm tra origin sau khi parse URL. Nếu không cần link, bỏ a hoặc bỏ href.

Không cho phép mọi attribute trên một element chỉ vì element đó nằm trong allowlist. Attribute phải được allowlist riêng theo tag và theo mục đích.

## 8. Chặn script và nội dung chủ động

Với rich text thông thường, loại bỏ các element có thể thực thi code hoặc nhúng tài liệu:

- script.
- iframe.
- object và embed.
- form, input, button khi không có nhu cầu tương tác.
- base.
- meta có hành vi refresh hoặc thay đổi document.
- template nếu ứng dụng không có nhu cầu giữ markup ẩn.
- style và link nếu không có CSS policy chuyên biệt.
- SVG và MathML nếu không được hỗ trợ rõ ràng.

Khi loại bỏ một element, policy cần quyết định có giữ text con hay bỏ toàn bộ subtree. Có thể unwrap một element định dạng không được hỗ trợ nhưng vẫn giữ text; với nội dung nhúng hoặc chủ động, loại cả subtree thường phù hợp hơn.

Không chỉ kiểm tra chuỗi output để xem từ script còn xuất hiện không. Hãy parse output bằng browser parser và xác minh DOM cuối cùng không chứa element ngoài allowlist hoặc namespace không được hỗ trợ.

## 9. Loại bỏ mọi event-handler attribute

Event handler là thuộc tính có tên bắt đầu bằng on, ví dụ onclick, onerror, onload và nhiều sự kiện khác. Danh sách event thay đổi theo element và browser; blocklist chỉ liệt kê một số tên cụ thể dễ bị thiếu.

Policy rich text nên không cho phép event-handler attribute trên mọi element:

- Kiểm tra attribute sau khi parser chuẩn hóa tên.
- Không phân biệt chữ hoa/thường.
- Áp dụng cho tất cả element được giữ lại.
- Không cho phép event handler trong namespace khác nếu namespace được hỗ trợ.
- Không nối event handler vào HTML sau bước sanitize.

Ví dụ cấu trúc cần bị loại:

~~~html
<p onclick="marker">Nội dung</p>
<img src="/media/image.png" onerror="marker" alt="Ảnh">
~~~

Test không cần thực thi handler. Sau khi sanitize và parse trong browser, duyệt attribute của mọi element và xác nhận không có tên bắt đầu bằng on.

Không nhầm event attribute với mọi attribute có chứa chuỗi on. Cách dễ kiểm soát nhất vẫn là allowlist attribute theo từng element, thay vì cố xây một blacklist tên attribute.

## 10. Kiểm tra URL theo parser và scheme allowlist

URL là một nguồn XSS và điều hướng độc hại phổ biến. Không chỉ kiểm tra xem chuỗi có bắt đầu bằng https hay không. Browser parse URL theo quy tắc riêng, xử lý whitespace, character reference, percent encoding, Unicode và base URL.

Quy trình an toàn:

1. HTML parser lấy giá trị attribute sau khi giải mã character reference.
2. URL parser phân tích giá trị với base URL do ứng dụng kiểm soát nếu cho phép URL tương đối.
3. Ứng dụng kiểm tra scheme đã chuẩn hóa.
4. Nếu policy yêu cầu, kiểm tra host, port, origin và credential component.
5. Sanitizer chỉ giữ attribute nếu URL thỏa policy.
6. Browser test xác minh URL cuối cùng sau parse.

Với rich text thông thường, chỉ cho phép scheme thật sự cần, ví dụ https và có thể http hoặc mailto tùy sản phẩm. Từ chối mặc định javascript, vbscript, data, file và custom scheme. Không cho phép data URL chung chỉ để hỗ trợ ảnh inline; nếu cần ảnh, dùng upload pipeline và URL media do ứng dụng cấp.

Nếu chỉ cho phép link cùng origin, kiểm tra origin sau khi parse. Một URL https vẫn có thể dẫn tới host ngoài hoặc endpoint redirect. Nếu cho phép link ngoài, hiển thị rõ đó là external link và kiểm soát cách mở tab mới.

Không decode percent encoding nhiều lần hoặc tự xóa whitespace rồi kiểm tra bằng regex. Dùng URL parser và một policy nhất quán.

## 11. Kiểm soát URL trên mọi attribute

URL không chỉ xuất hiện ở href. Mọi attribute có khả năng tải hoặc điều hướng resource cần được xem xét.

| Element/attribute | Hành vi | Mặc định an toàn |
|---|---|---|
| a[href] | Điều hướng | URL parser và scheme/host allowlist |
| img[src] | Tải ảnh | Chỉ URL media được ứng dụng cấp hoặc host cho phép |
| source[src] | Tải media | Loại nếu sản phẩm không cần audio/video |
| video[poster] | Tải poster | Kiểm tra URL và loại resource |
| form[action] | Gửi form | Loại form trong rich text |
| button[formaction] | Gửi form tới đích riêng | Loại button/form |
| iframe[src] | Nhúng document | Loại nếu không có thiết kế sandbox riêng |
| object[data] | Tải nội dung nhúng | Loại object |
| SVG href/xlink:href | Resource hoặc navigation trong SVG | Loại SVG nếu không có policy chuyên biệt |
| srcset | Nhiều URL candidate | Loại nếu không có parser và policy riêng |

srcset có grammar riêng, không phải một URL đơn. Không áp dụng kiểm tra href cho toàn chuỗi srcset. Nếu sản phẩm cần responsive images, dùng sanitizer hỗ trợ đúng grammar và kiểm thử từng candidate.

## 12. CSS và style attribute

Style tùy ý làm tăng bề mặt tấn công và có thể tải resource hoặc thay đổi cách hiển thị nội dung. CSS có grammar riêng, có URL function, import và nhiều tính năng phụ thuộc browser.

Với rich text cơ bản, lựa chọn dễ kiểm soát là loại bỏ style attribute và style element. Dùng class do ứng dụng cấp nếu cần một số kiểu trình bày đã định nghĩa, và chỉ cho phép class nằm trong allowlist.

Nếu sản phẩm thực sự cần CSS do người dùng cung cấp, cần CSS sanitizer chuyên dụng, policy property/value/function chặt chẽ và test browser. Không dùng HTML sanitizer như thể nó cũng đã xử lý đầy đủ CSS. Không ghép chuỗi CSS với dữ liệu không tin cậy.

## 13. SVG, MathML và namespace

SVG và MathML không giống HTML thông thường. Chúng có element, attribute, namespace và cơ chế tham chiếu resource riêng. Một policy chỉ được thiết kế cho HTML cơ bản có thể không an toàn khi cho phép các namespace này.

Nếu không có nhu cầu rõ:

- Loại bỏ SVG và MathML.
- Không giữ attribute có namespace đặc biệt.
- Không cho phép xlink reference ngoài policy.
- Không chuyển node namespace lạ thành trusted HTML mà không kiểm tra lại.
- Kiểm tra namespaceURI của DOM sau parse, không chỉ localName.

Nếu sản phẩm cần SVG, dùng sanitizer hỗ trợ rõ SVG với policy chuyên biệt. Chỉ cho phép subset element/attribute cần thiết và kiểm thử trên browser mục tiêu. Không bật toàn bộ SVG chỉ để giữ nguyên hình minh họa upload.

## 14. Dùng sanitizer trong ứng dụng

Một số thư viện sanitizer phổ biến có API cho allowlist tag, attribute, URI scheme và namespace. Ví dụ dưới đây minh họa cách cấu hình một thư viện như DOMPurify cho rich text giới hạn:

~~~javascript
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "h2", "h3", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: [
    "script", "style", "iframe",
    "object", "embed", "form", "base"
  ],
  FORBID_ATTR: ["style"]
});
~~~

Đây là ví dụ khởi đầu; cần kiểm tra cấu hình theo phiên bản thư viện, policy URI mặc định và nhu cầu ứng dụng. Nếu thêm img, phải thêm policy cho src, alt và các thuộc tính cần thiết, đồng thời kiểm tra host media. Không mở rộng allowlist chỉ để giữ mọi markup của tài liệu gốc.

Một sanitizer được duy trì có thể đã chặn nhiều cấu trúc nguy hiểm, nhưng policy ứng dụng vẫn cần quyết định element/attribute nào được phép. Đọc tài liệu và changelog, cập nhật thư viện có bản vá bảo mật và giữ regression tests.

### Sanitize một lần hay mỗi lần render?

Không có một quy tắc lưu trữ duy nhất cho mọi hệ thống. Có thể sanitize khi nhận nội dung và lưu representation đã lọc, hoặc lưu source không tin cậy ở nơi hạn chế rồi tạo sanitized representation khi render. Dù chọn cách nào:

- Không bao giờ phục vụ raw source như HTML trusted.
- Gắn version/policy version cho sanitized output nếu lưu cache.
- Khi sanitizer hoặc policy thay đổi, có cách tái tạo output đã lọc.
- Không nối thêm dữ liệu không tin cậy sau bước sanitize.
- Không dùng sanitized HTML ở JavaScript, CSS, URL hoặc SQL context.
- Giới hạn quyền đọc raw source và không dùng nó trong preview.

Nếu sanitize tại thời điểm lưu, nội dung đã sanitize có thể trở nên lỗi thời khi policy được cập nhật. Nếu sanitize tại thời điểm render, cần kiểm soát chi phí và cache. Hãy thiết kế một đường xuất rõ ràng để không có code path nào vô tình dùng raw HTML.

## 15. Framework: giữ auto-escaping mặc định

Framework hiện đại thường escape chuỗi khi render text, nhưng cung cấp API escape bypass để hỗ trợ rich HTML. Những API này cần được xem như security boundary.

### React

Render chuỗi như child thông thường:

~~~jsx
function Description({ text }) {
  return <div>{text}</div>;
}
~~~

Đối với rich HTML, React có API dangerouslySetInnerHTML. Chỉ truyền kết quả sanitizer đã được policy phê duyệt:

~~~jsx
function RichDescription({ sanitizedHtml }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />
  );
}
~~~

Tên API nhấn mạnh đây là sink nguy hiểm. Không truyền raw API response hoặc user input trực tiếp vào __html. Nên đóng gói trong một component duy nhất để dễ review và kiểm tra nguồn dữ liệu.

### Vue

v-text hoặc interpolation phù hợp cho text. v-html yêu cầu browser diễn giải chuỗi thành HTML; chỉ dùng với output đã sanitize theo policy. Không gắn v-html vào field API tùy ý.

### Angular

Template interpolation thường escape nội dung. Các API bypass security trust như bypassSecurityTrustHtml có thể vô hiệu hóa lớp bảo vệ framework. Không dùng chúng cho user content. Nếu có nhu cầu rich HTML, sanitize bằng policy rõ ràng và hiểu cách Angular xử lý SafeHtml ở version đang dùng.

### Template server-side

Giữ auto-escaping mặc định. Tránh raw output helper hoặc triple-brace syntax cho dữ liệu không tin cậy. Nếu cần rich text, dùng một biến riêng được tạo từ sanitizer và giới hạn nơi biến đó được render.

Không dùng một cờ generic như isTrusted=true do client hoặc database cung cấp. Trust phải được xác lập bởi code path và policy do ứng dụng kiểm soát.

## 16. Markdown cũng có thể tạo HTML nguy hiểm

Markdown renderer thường chuyển nội dung thành HTML. Một số implementation cho phép raw HTML được nhúng trực tiếp trong Markdown; plugin có thể thêm link, image hoặc HTML node.

Nếu ứng dụng nhận Markdown từ người dùng:

1. Cấu hình renderer tắt raw HTML nếu sản phẩm không cần.
2. Chỉ bật extension/plugin đã được review.
3. Render Markdown thành HTML.
4. Sanitize HTML đầu ra bằng policy rich text.
5. Chỉ đưa sanitized output vào HTML sink được chỉ định.
6. Kiểm tra link và image URL theo policy riêng.

Sanitize trước khi convert Markdown có thể không đủ nếu renderer sinh ra HTML hoặc URL mới. Với pipeline Markdown, thường cần kiểm soát renderer và sanitize kết quả HTML cuối cùng.

Không giả định Markdown là plain text. Các link, image, HTML block và plugin có thể tạo nội dung browser diễn giải.

## 17. URL, attribute và JavaScript context vẫn cần xử lý riêng

Sanitized HTML không phải một representation dùng được ở mọi nơi. Chỉ dùng nó trong HTML sink đã định nghĩa. Nếu cần đưa một field vào JavaScript, URL, CSS hoặc JSON, dùng serializer/encoder của context tương ứng.

| Context | Cách xử lý |
|---|---|
| HTML text | Template auto-escaping hoặc textContent |
| Rich HTML | Parser-based sanitizer theo allowlist |
| HTML attribute | Attribute encoding và kiểm tra giá trị; tránh attribute nguy hiểm |
| URL | URL parser, scheme/host policy và gán qua API phù hợp |
| JavaScript | Tránh nối dữ liệu vào source; truyền dữ liệu qua JSON hoặc DOM API |
| CSS | Không ghép chuỗi; dùng class/allowlist hoặc CSS sanitizer chuyên dụng |
| JSON | JSON serializer; client tiếp tục render field theo sink |

Không encode HTML rồi coi là đã sanitize. Không sanitize HTML rồi nhúng chuỗi vào JavaScript. Không đưa sanitized HTML vào attribute value hoặc URL. Mỗi context cần đúng cách xử lý.

## 18. CSP là lớp bổ sung, không phải sanitizer

Content Security Policy có thể chặn một số script, event handler hoặc nguồn tải tài nguyên. Một policy nghiêm ngặt dùng nonce/hash, giới hạn script source và chặn inline handler có thể giảm tác động của một số XSS.

Tuy nhiên CSP không sửa markup nguy hiểm. Nội dung raw vẫn có thể tạo link lừa đảo, form hoặc giao diện giả; policy rộng có thể cho phép script ngoài ý muốn; browser/client cũ có thể không thực thi đầy đủ.

Dùng CSP như defense-in-depth:

- Chặn inline script và event handler khi có thể.
- Dùng nonce/hash cho script hợp lệ.
- Giới hạn nguồn script và connect.
- Dùng object-src 'none' và base-uri hẹp.
- Triển khai Report-Only rồi chuyển enforcement.
- Giữ sanitizer, output encoding và URL validation độc lập.

Không dùng CSP để hợp thức hóa việc render raw user HTML.

## 19. Trusted Types và DOM injection sink

Trusted Types có thể yêu cầu code đi qua policy được quản lý trước khi đưa chuỗi vào một số DOM injection sink như innerHTML. Đây là một biện pháp hữu ích cho ứng dụng có nhiều code path tạo HTML.

Ví dụ policy khái niệm:

~~~javascript
const richHtmlPolicy = trustedTypes.createPolicy("rich-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input);
  }
});

container.innerHTML = richHtmlPolicy.createHTML(untrustedHtml);
~~~

Đây chỉ là ví dụ minh họa. Policy phải gọi sanitizer đã được review và có allowlist phù hợp. Không tạo default policy trả nguyên input, và không biến mọi string thành TrustedHTML.

Trusted Types không thay sanitizer hoặc output encoding. Nó giúp kiểm soát code path đi vào sink, nhưng chất lượng bảo vệ phụ thuộc policy tạo giá trị trusted. Kiểm tra browser support và rollout theo ứng dụng.

## 20. Phục vụ file HTML upload

Một file HTML hoàn chỉnh có thể chứa nhiều thành phần hơn rich text. Nếu browser mở file đó cùng origin với ứng dụng, nó có thể nằm trong phạm vi cookie, storage và quyền origin của ứng dụng theo chính sách browser.

Các lựa chọn:

- Phục vụ dưới dạng attachment nếu người dùng chỉ cần tải xuống.
- Preview plain text qua text sink.
- Chuyển sang rich text giới hạn rồi sanitize nếu sản phẩm chỉ cần nội dung.
- Nếu phải xem HTML gốc, phục vụ trên origin riêng biệt không chia sẻ cookie/session với ứng dụng chính, có sandbox và response policy phù hợp.

Ví dụ response cho download:

~~~http
Content-Disposition: attachment; filename="document.html"
X-Content-Type-Options: nosniff
Content-Type: application/octet-stream
~~~

Header cần phù hợp với cách phục vụ và browser mục tiêu. nosniff không biến HTML inline thành nội dung an toàn; nó chỉ giúp tránh một số trường hợp MIME sniffing.

Nếu dùng iframe để preview, cấp sandbox permission tối thiểu. Không bật allow-scripts và allow-same-origin cùng nhau cho nội dung không tin cậy nếu chưa có thiết kế cách ly được đánh giá. Không gửi cookie hoặc token của ứng dụng chính tới origin preview.

## 21. Caching, policy version và dữ liệu đã lưu

Sanitized HTML có thể được cache để giảm chi phí render. Nhưng cache cần gắn với phiên bản sanitizer và policy.

Nên:

- Lưu policy version cùng sanitized representation.
- Invalidate hoặc tái tạo cache khi policy thay đổi.
- Không coi sanitized output cũ là an toàn vĩnh viễn.
- Không để cache key bỏ qua tenant, locale hoặc policy khác nhau nếu các yếu tố đó ảnh hưởng nội dung.
- Không trả raw source khi cache miss hoặc sanitizer lỗi.
- Theo dõi tỷ lệ sanitizer failure và fallback; fallback phải fail closed.

Nếu raw HTML được lưu để biên tập lại, giới hạn quyền truy cập và chỉ đưa qua sanitizer trước khi preview hoặc render. Không dùng cùng field vừa làm source editor vừa làm trusted output.

## 22. Kiểm thử sanitizer và DOM cuối cùng

Test không chỉ tìm chuỗi script trong output. Cần parse sanitized output bằng browser engine hoặc DOM parser phù hợp và kiểm tra node, attribute, namespace, URL và hành vi.

Các nhóm test:

| Nhóm | Input marker | Assertion |
|---|---|---|
| Script element | script với marker inert | Không có script element |
| Active content | iframe, object, embed, form | Element ngoài allowlist không xuất hiện |
| Event handler | onclick, onerror, onload | Không có attribute bắt đầu bằng on |
| Case variation | Tag/attribute viết hoa hoặc hỗn hợp | Policy vẫn áp dụng |
| URL scheme | javascript, vbscript, data và custom scheme | URL bị loại hoặc từ chối |
| Character reference | Scheme biểu diễn qua entity | URL sau parse vẫn tuân thủ policy |
| URL relative | Path tương đối và base URL | Resolve về origin dự kiến |
| CSS | style attribute, style element, url() | Bị loại hoặc qua CSS policy chuyên biệt |
| Namespace | SVG/MathML | Không có namespace ngoài policy |
| Malformed HTML | Tag lồng sai hoặc chưa đóng | DOM sau parse vẫn thỏa invariant |
| Duplicate attribute | Nhiều attribute cùng tên | Kết quả xác định và an toàn |
| Mutation/hydration | Serialize rồi parse hoặc framework hydrate | Không xuất hiện node ngoài policy |
| Markdown | Raw HTML và link/image | Renderer và sanitizer cùng enforce policy |
| File upload | HTML document độc lập | Không chạy trong origin có session |

Ví dụ kiểm tra DOM sau sanitize:

~~~javascript
const clean = DOMPurify.sanitize(untrustedHtml, policy);
const parsed = new DOMParser().parseFromString(clean, "text/html");

const forbidden = parsed.querySelector(
  "script, iframe, object, embed, form, base"
);

if (forbidden) {
  throw new Error("sanitizer_policy_violation");
}

for (const element of parsed.body.querySelectorAll("*")) {
  if (!allowedTags.has(element.localName)) {
    throw new Error("unexpected_element");
  }

  if (element.namespaceURI !== "http://www.w3.org/1999/xhtml") {
    throw new Error("unexpected_namespace");
  }

  for (const attribute of element.attributes) {
    if (/^on/i.test(attribute.name)) {
      throw new Error("event_handler_attribute");
    }

    if (!allowedAttributesFor(element.localName).has(attribute.name)) {
      throw new Error("unexpected_attribute");
    }
  }
}
~~~

Pseudocode này cần khớp allowlist thật của ứng dụng. Nếu cho phép a[href] hoặc img[src], thêm assertion URL cho từng attribute đó bằng URL parser và policy scheme/host. Không chỉ kiểm tra event handler mà bỏ qua URL hoặc namespace.

Không click link, submit form hoặc thực thi payload để kiểm tra sanitizer. Dùng marker inert, browser context cô lập và chặn network. Kiểm tra DOM cuối cùng cùng violation report của CSP nếu policy được bật.

## 23. Regression, fuzzing và cập nhật thư viện

Sanitizer là dependency bảo mật. Cần cập nhật khi có bản vá và chạy regression suite khi nâng phiên bản parser, sanitizer hoặc browser.

Quy trình:

1. Duy trì corpus input đã được phân loại.
2. Ghi policy version và sanitizer version.
3. Test input hợp lệ cần giữ lại.
4. Test input nguy hiểm cần bị loại.
5. Parse output trong browser và kiểm tra DOM invariant.
6. So sánh thay đổi output khi nâng thư viện.
7. Giữ lại fixture cho mọi bypass hoặc bug đã phát hiện.
8. Review policy change trước khi triển khai production.

Fuzzing có thể tạo biến thể tag case, attribute order, entity, malformed nesting, namespace, URL encoding và Unicode. Giới hạn kích thước, CPU và thời gian fuzz. Khi có lỗi, rút gọn input và lưu thành regression fixture. Không tự động chấp nhận snapshot mới nếu nó làm xuất hiện element hoặc URL ngoài allowlist.

## 24. Logging và xử lý lỗi sanitizer

Khi sanitizer lỗi hoặc không thể xử lý input, không fallback sang raw HTML. Tùy hợp đồng sản phẩm, có thể từ chối lưu, hiển thị plain text hoặc báo nội dung không hỗ trợ.

Log nên ghi:

- Policy version và sanitizer version.
- Loại node/attribute bị loại theo nhóm.
- Request ID và endpoint template.
- Kích thước input và thời gian xử lý.
- Mã lỗi hoặc loại failure.

Không ghi toàn bộ HTML upload, cookie, token hoặc nội dung cá nhân vào log mặc định. Escape CR/LF và control characters theo log sink để tránh log injection. Giới hạn số event và kích thước log để ngăn flooding.

Nếu cần giữ bản gốc phục vụ điều tra, lưu trong vùng riêng có quyền truy cập và retention phù hợp. Bản gốc vẫn là dữ liệu không tin cậy và không được dùng trực tiếp để preview.

## 25. Checklist loại bỏ anti-pattern

- [ ] Không đưa raw user HTML trực tiếp vào innerHTML, outerHTML, insertAdjacentHTML hoặc document.write.
- [ ] Không truyền raw user content vào dangerouslySetInnerHTML, v-html hoặc template raw output.
- [ ] Không dùng bypassSecurityTrustHtml cho dữ liệu không tin cậy.
- [ ] Plain text được render bằng textContent hoặc auto-escaping mặc định.
- [ ] Rich HTML dùng sanitizer dựa trên parser với allowlist rõ ràng.
- [ ] Script, iframe, object, embed và active content bị loại nếu không có yêu cầu riêng.
- [ ] Mọi event-handler attribute bị loại.
- [ ] URL được parse và kiểm tra scheme/host theo policy.
- [ ] Không cho phép style, SVG, MathML hoặc srcset nếu chưa có policy chuyên biệt.
- [ ] Không dùng regex hoặc string replace làm HTML sanitizer.
- [ ] Sanitized HTML chỉ được dùng tại HTML sink đã chỉ định.
- [ ] Markdown renderer được cấu hình raw HTML và output sanitization rõ ràng.
- [ ] HTML upload được phục vụ attachment, plain text, sanitized preview hoặc isolated origin.
- [ ] CSP và Trusted Types được dùng như lớp bổ sung, không thay sanitizer.
- [ ] Sanitized cache có policy version và được invalidated khi policy thay đổi.
- [ ] Sanitizer lỗi không dẫn tới fallback render raw HTML.
- [ ] Browser tests kiểm tra DOM, attribute, namespace, URL và malformed markup.
- [ ] Regression/fuzzing được giới hạn tài nguyên và lưu fixture.
- [ ] Log được redacted, giới hạn và không chứa raw HTML không cần thiết.

Render user HTML mà không sanitize trao cho dữ liệu không tin cậy khả năng tạo cấu trúc và hành vi trong browser. Hãy dùng text sink nếu chỉ cần văn bản; nếu cần rich text, parse và sanitize bằng allowlist trước khi render. Giữ auto-escaping mặc định, kiểm soát URL và event handler, cách ly HTML upload, rồi kiểm thử DOM cuối cùng trên browser. CSP và Trusted Types có thể giảm thêm rủi ro, nhưng không thay thế sanitization và output encoding theo đúng context.
