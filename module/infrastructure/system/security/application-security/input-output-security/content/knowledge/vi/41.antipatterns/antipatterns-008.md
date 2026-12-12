# Để framework auto-escape rồi dùng API raw tùy tiện

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, auto-escaping của framework là một lớp bảo vệ quan trọng khi đưa dữ liệu vào HTML. Tuy nhiên, lớp bảo vệ này chỉ có tác dụng khi dữ liệu đi qua đúng cơ chế escape và đúng output context mà framework hỗ trợ. Một lời gọi raw API, safe marker hoặc DOM sink có thể bỏ qua cơ chế đó và đưa dữ liệu không tin cậy trở lại thành markup hoặc code có thể thực thi.

Anti-pattern xuất hiện khi nhóm phát triển tin rằng “template engine đã auto-escape toàn cục”, rồi dùng API raw để sửa lỗi hiển thị, render rich text, chèn fragment hoặc tái sử dụng chuỗi HTML. Ví dụ gồm th:utext, filter safe, mark_safe, Html.Raw, dangerouslySetInnerHTML, v-html, bypassSecurityTrustHtml, innerHTML hoặc wrapper tự đặt tên SafeHtml. Tên API có thể khác nhau, nhưng câu hỏi bảo mật giống nhau: ai đã xác nhận dữ liệu này an toàn, cho context nào, bằng quy trình nào và bảo đảm đó còn đúng ở sink cuối cùng không?

Cách thiết kế đúng là giữ dữ liệu không tin cậy dưới dạng text hoặc cấu trúc dữ liệu, dùng output encoding theo context ở điểm render, và chỉ tạo HTML đã sanitize khi sản phẩm thật sự cần cho phép một tập markup giới hạn. Raw API cần được xem như một trust boundary có kiểm soát, không phải tiện ích định dạng.

## 1. Auto-escaping bảo vệ điều gì?

Template engine thường escape dữ liệu khi nội suy vào HTML để trình duyệt hiển thị ký tự như dấu nhỏ hơn, dấu lớn hơn, ampersand và quote dưới dạng text thay vì diễn giải chúng thành markup. Ví dụ, nếu tên hiển thị là một chuỗi chứa thẻ img và event handler, HTML body text được escape đúng sẽ hiển thị chuỗi đó như nội dung, không tạo phần tử ảnh.

Ví dụ template an toàn với HTML text:

```html
<p>Xin chào, {{ displayName }}</p>
```

Nếu displayName là dữ liệu không tin cậy và template engine bật auto-escaping, ký tự đặc biệt được encode theo cơ chế HTML phù hợp. Dữ liệu vẫn giữ ý nghĩa text đối với người dùng.

Auto-escaping có ích vì nó giảm việc lập trình viên phải tự gọi hàm encode cho từng chuỗi. Nhưng nó không chứng minh mọi chuỗi trong ứng dụng đều an toàn. Bảo vệ còn phụ thuộc vào:

- Engine và phiên bản đang dùng.
- Cấu hình auto-escaping của template hoặc file.
- Cú pháp nội suy được chọn.
- Context mà dữ liệu được đặt vào.
- Các filter/helper có đánh dấu output là safe.
- Những API raw hoặc DOM sink được gọi sau template render.
- Cách dữ liệu được truyền tiếp qua component, JavaScript, URL hoặc CSS.

Không suy luận từ một template có auto-escape rằng tất cả template, fragment, email template, admin preview và client-side rendering đều được bảo vệ giống nhau.

## 2. Auto-escaping không phải encoding cho mọi context

HTML có nhiều context khác nhau. Một chuỗi được escape để hiển thị trong text node không tự động an toàn khi được đặt vào JavaScript, URL, CSS hoặc một HTML attribute có semantics đặc biệt.

| Context | Kiểm soát cần có |
|---|---|
| HTML body text | HTML text encoding hoặc text API |
| HTML attribute | Attribute encoding, quoted attribute và giới hạn loại attribute |
| URL trong href/src | Parse URL, allowlist scheme/host khi cần, encode từng component |
| JavaScript | Tránh nội suy trực tiếp; dùng JSON serialization an toàn hoặc DOM API |
| CSS | Không ghép input vào CSS source; dùng property/value cố định và allowlist |
| JSON response | JSON serializer chuẩn; client render string như text |
| Rich HTML | Sanitizer có allowlist, sau đó dùng raw sink hẹp |
| HTTP header | API header chuyên dụng; từ chối CR/LF và control characters |

Ví dụ, HTML attribute escaping có thể xử lý quote trong giá trị attribute, nhưng không ngăn một URL nguy hiểm như javascript scheme nếu ứng dụng cho phép đưa URL đó vào href. URL cần được parse và kiểm tra scheme theo policy.

Tương tự, HTML escaping không phải JavaScript string escaping. Không đưa một chuỗi đã HTML-escape vào script rồi coi nó an toàn. Mỗi context cần cơ chế đúng của nó.

## 3. Raw API phá vỡ bảo đảm của auto-escaping

Raw API thường nói với framework rằng “hãy coi giá trị này là markup đã an toàn” hoặc “đừng escape giá trị này”. Nếu đầu vào đến từ người dùng, database, upstream service, file hoặc CMS mà chưa được xử lý đúng, attacker có thể biến chuỗi thành HTML/JavaScript.

Một số ví dụ thường gặp:

| Công nghệ | Cơ chế raw hoặc bypass | Rủi ro |
|---|---|---|
| Thymeleaf | th:utext | Render nội dung không escape |
| Jinja | safe filter, Markup constructor | Đánh dấu chuỗi là safe |
| Django | mark_safe, safe filter | Bỏ auto-escaping |
| ASP.NET Razor | Html.Raw | Trả HTML thô |
| React | dangerouslySetInnerHTML | Gán HTML vào DOM |
| Vue | v-html | Render HTML string |
| Angular | bypassSecurityTrustHtml | Bỏ qua sanitizer của framework |
| Browser DOM | innerHTML, insertAdjacentHTML | Parse chuỗi thành markup |

Không phải mọi API trên đều có cùng semantics, và framework có thể có thêm lớp bảo vệ. Tuy vậy, gọi chúng là “raw” hoặc “bypass” trong review là tín hiệu cần truy vết nguồn dữ liệu, sanitizer và context. Không dùng tên framework như bằng chứng rằng một raw API an toàn.

## 4. Ví dụ: auto-escape an toàn và raw interpolation nguy hiểm

Với Thymeleaf, th:text escape nội dung để hiển thị text; th:utext render nội dung không escape.

An toàn cho text:

```html
<p th:text="*{displayName}">Tên hiển thị</p>
```

Rủi ro nếu comment body là dữ liệu người dùng:

```html
<p th:utext="*{comment.body}">Nội dung bình luận</p>
```

Nếu comment chứa markup độc hại, trình duyệt có thể parse và thực thi hành vi ngoài ý muốn. Việc comment đã được lưu trong database không làm nó trở nên đáng tin. Attacker có thể lưu payload một lần rồi kích hoạt stored XSS cho mọi người xem.

Trong Jinja, biểu thức hiển thị thông thường được auto-escape khi cấu hình autoescape phù hợp. Thêm safe filter làm thay đổi hợp đồng đó. Trong Razor, biểu thức hiển thị thông thường và Html.Raw có semantics khác nhau. Trong React, nội suy giá trị tạo text node; dangerouslySetInnerHTML lại parse HTML. Review phải hiểu chính xác đường đi của từng engine.

## 5. Nguồn dữ liệu không trở nên tin cậy khi được lưu

Một lỗi tư duy phổ biến là chỉ coi dữ liệu request là không tin cậy, sau đó đánh dấu dữ liệu database hoặc CMS là safe. Dữ liệu có thể đã được tạo bởi user, importer, admin, partner, crawler hoặc hệ thống cũ. Database lưu trữ giá trị, không lưu bằng chứng rằng giá trị đã được encode đúng cho mọi context.

Các nguồn cần coi là không tin cậy cho tới khi có contract và kiểm soát cụ thể:

- Form, query, header, cookie và JSON request.
- Comment, tên hiển thị, mô tả sản phẩm, profile và nội dung CMS.
- Tên file, metadata tài liệu, OCR text và nội dung trích xuất.
- Webhook, partner API và response từ upstream.
- Log, error message và dữ liệu observability.
- Nội dung do admin hoặc moderator nhập nếu tài khoản có thể bị chiếm quyền.
- Dữ liệu import từ CSV, spreadsheet hoặc legacy database.

Nếu dữ liệu từng được sanitize cho một editor preview, điều đó không chứng minh nó an toàn trong email template, JavaScript, URL hoặc một trang khác dùng raw API. Trust decision cần gắn với representation và context cụ thể.

## 6. Không lưu chuỗi đã HTML-encode để tái sử dụng

Lưu dữ liệu đã HTML-encode thường tạo double encoding hoặc khiến nhóm phát triển nhầm rằng dữ liệu đã an toàn. Ví dụ tên A&B được lưu thành A&amp;B; khi hiển thị ở JSON hoặc plain text, người dùng thấy entity literal. Nếu sau đó một nơi decode để sửa hiển thị, chuỗi có thể trở lại dạng cần escape.

Nên lưu representation dữ liệu theo domain, không lưu một representation đã encode cho sink:

- Lưu tên hiển thị dưới dạng text Unicode theo contract.
- Khi render HTML, encode HTML context.
- Khi trả JSON, dùng JSON serializer.
- Khi tạo URL, parse và encode từng component.
- Khi đưa vào log, structured logging và redaction.
- Khi render rich HTML, sanitize theo policy rồi dùng raw sink chỉ tại nơi được phép.

Canonicalization, validation, sanitization và output encoding giải quyết những bài toán khác nhau. Không dùng một chuỗi đã encoded để thay thế cả bốn.

## 7. Sanitization chỉ dành cho sản phẩm thật sự cần HTML

Một số sản phẩm cho phép người dùng định dạng nội dung bằng rich text: tiêu đề, danh sách, liên kết hoặc hình ảnh. Khi đó hiển thị mọi thứ như text có thể không đáp ứng yêu cầu. Giải pháp là sanitizer HTML dựa trên allowlist, không phải raw interpolation tùy tiện.

Một policy rich text có thể chỉ cho phép:

- Các phần tử định dạng như p, br, strong, em, ul, ol, li.
- Heading trong một cấp độ được duyệt.
- a với tập attribute hẹp và URL scheme an toàn.
- Một số thuộc tính cần thiết như title sau khi giới hạn độ dài.
- Không cho phép script, event handler, form, iframe, object, embed hoặc style tùy ý.

Allowlist phải dựa trên tính năng sản phẩm. Nếu không cần ảnh hoặc link, đừng cho phép chúng chỉ vì sanitizer hỗ trợ. Cần xem cả namespace, SVG, MathML, URI scheme, CSS và parser behavior của sanitizer.

Không tự viết sanitizer bằng regex hoặc thao tác xóa script tag. HTML là ngôn ngữ có parser, entity, comment, malformed tag, namespace và nhiều cách diễn giải. Regex đơn giản thường bỏ sót cấu trúc hoặc tạo bypass.

## 8. Ví dụ sanitizer có allowlist

Có thể dùng thư viện sanitizer được duy trì như DOMPurify cho HTML phía browser hoặc pipeline server-side phù hợp. Cấu hình phải theo version, threat model và feature set thực tế.

Ví dụ minh họa cấu hình DOMPurify với một tập thẻ/attribute nhỏ:

```javascript
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "ul", "ol", "li", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  FORBID_TAGS: [
    "style", "script", "iframe", "object", "embed", "form"
  ],
  FORBID_ATTR: ["style"]
});

richTextContainer.innerHTML = cleanHtml;
```

Đây chỉ là ví dụ để minh họa nguyên tắc allowlist; cần kiểm tra API và cấu hình chính xác của phiên bản DOMPurify triển khai. Đừng bỏ qua URI policy mặc định hoặc tự thêm hook cho phép scheme nguy hiểm. Nếu ứng dụng cho link ngoài, cần quy định https (và có thể http theo sản phẩm), xử lý target/rel rõ ràng và không cho phép javascript, data hoặc scheme không cần thiết.

Sanitizer cần chạy ở boundary trước khi đưa nội dung vào raw HTML sink. Nếu dữ liệu được sửa sau khi sanitize, nối thêm fragment hoặc decode entity, bảo đảm sanitize trước đó có thể không còn đúng. Không biến một lần sanitize thành nhãn “safe vĩnh viễn” cho mọi nơi.

## 9. Sanitizer không thay output encoding

Sanitizer và output encoding có mục tiêu khác nhau:

- **Sanitizer** loại bỏ hoặc biến đổi cấu trúc HTML không được phép để tạo rich HTML theo policy.
- **Output encoding** biểu diễn dữ liệu thành dạng an toàn cho một context, chẳng hạn HTML text hoặc attribute.
- **Validation** kiểm tra dữ liệu đáp ứng grammar, type, range và rule nghiệp vụ.
- **Canonicalization** đưa biểu diễn về dạng chuẩn trước khi so sánh hoặc áp dụng policy.

Nếu nội dung chỉ cần hiển thị text, không cần sanitizer HTML; dùng text interpolation hoặc textContent. Nếu nội dung được phép chứa HTML giới hạn, sanitize theo policy rồi dùng raw sink cụ thể. Nếu sanitizer output được đặt vào JavaScript string hoặc URL, nó vẫn không an toàn cho context đó.

Không gọi sanitizer HTML rồi dùng output như CSS, JavaScript, SQL hoặc shell. Sanitizer không tạo ra một giá trị “an toàn mọi nơi”.

## 10. Raw HTML và DOM sink ở client-side

Ở client-side, innerHTML và insertAdjacentHTML khiến browser parse chuỗi thành DOM. Dùng chúng với dữ liệu không tin cậy có thể tạo DOM XSS ngay cả khi server đã escape một lần ở response khác.

Với nội dung text, dùng:

```javascript
const message = document.createElement("p");
message.textContent = untrustedMessage;
container.replaceChildren(message);
```

textContent tạo text node; browser không parse nội dung thành HTML. Với attribute, ưu tiên DOM API và thuộc tính có semantics an toàn, nhưng vẫn phải validate giá trị. Ví dụ, setAttribute với href không tự đảm bảo URL scheme an toàn.

Nếu cần chèn rich HTML, sanitize trước bằng thư viện được duy trì và cấu hình chặt. Tránh:

```javascript
container.innerHTML = untrustedMessage;
container.insertAdjacentHTML("beforeend", untrustedMessage);
document.write(untrustedMessage);
```

Không chỉ kiểm tra chuỗi có script tag hay không. XSS có thể xuất phát từ event handler, URL scheme, SVG, malformed markup, namespace, attribute context hoặc browser parsing behavior.

## 11. URL trong HTML cần validation riêng

Một raw API có thể đưa URL vào href hoặc src mà template auto-escape không thể bảo vệ đầy đủ. HTML attribute encoding xử lý cú pháp attribute; nó không quyết định scheme có an toàn hay host có được phép không.

Ví dụ, URL javascript scheme có thể nguy hiểm dù ký tự được encode đúng để nằm trong attribute. Hãy parse bằng URL API, kiểm tra scheme/host theo yêu cầu và chỉ sau đó render.

```javascript
function safeExternalLink(rawValue) {
  const url = new URL(rawValue, window.location.origin);

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Unsupported URL scheme");
  }

  return url.href;
}
```

Nếu chỉ cho phép một tập domain, so sánh url.hostname với allowlist chính xác; không dùng endsWith với tên domain thiếu ranh giới vì domain lookalike có thể lọt. Với URL nội bộ, ưu tiên route name hoặc relative path được server tạo.

Không dùng raw URL trong href, redirect, iframe src hoặc form action chỉ vì template đã escape. Mỗi loại URL sink cần policy rõ, và một số sink cần cấm hoàn toàn dữ liệu do user kiểm soát.

## 12. JavaScript và JSON không được ghép thủ công

Không đưa dữ liệu không tin cậy trực tiếp vào script source:

```html
<script>
  const userName = "DATA_FROM_TEMPLATE";
</script>
```

Dù template có HTML auto-escape, context JavaScript vẫn có quy tắc parsing riêng. Dùng JSON serializer an toàn để tạo data payload, hoặc tốt hơn là truyền dữ liệu qua API JSON rồi xử lý như data ở client.

Ví dụ, response JSON:

```json
{
  "displayName": "<chuỗi dữ liệu>"
}
```

Client parse JSON rồi render displayName bằng textContent. JSON serializer bảo vệ grammar JSON; nó không biến chuỗi thành HTML-safe. Không gán field JSON vào innerHTML.

Tránh inline script nếu không cần. Nếu buộc phải bootstrap state, dùng framework-supported serialization cho script context, CSP nonce/hash theo policy và không tự nối chuỗi. Không dùng JSON.stringify rồi nhúng thủ công vào mọi vị trí HTML/JavaScript mà không kiểm tra escaping và vị trí cụ thể.

## 13. CSS và style API cũng có trust boundary

Không đưa dữ liệu không tin cậy vào CSS source hoặc raw style block. Một giá trị tưởng như chỉ là màu sắc có thể chứa cú pháp khác nếu nối vào chuỗi CSS rộng.

Thay vì:

```html
<div style="color: USER_VALUE">Nội dung</div>
```

Hãy parse field thành giá trị có grammar hẹp, ví dụ enum màu đã duyệt, hoặc dùng CSS class cố định:

```javascript
const allowedThemes = new Set(["blue", "green", "gray"]);
const theme = allowedThemes.has(requestedTheme)
  ? requestedTheme
  : "gray";

element.classList.add("theme-" + theme);
```

Không cho client gửi CSS declaration, selector, url(...) hoặc style fragment tùy ý. Nếu sản phẩm có tính năng theme/custom styling, cần parser và allowlist chuyên dụng cùng test browser; không dựa vào HTML auto-escape.

## 14. Framework safe marker không phải bằng chứng bảo mật

Một số framework cho phép đánh dấu chuỗi là safe hoặc trusted. Marker thường chỉ là metadata để template engine bỏ escape. Nó không tự sanitize nội dung và không chứng minh nguồn dữ liệu đáng tin.

Ví dụ khái niệm:

- Jinja Markup(value) hoặc safe filter.
- Django mark_safe(value) hoặc filter safe.
- Razor IHtmlContent/Html.Raw.
- Angular SafeHtml và bypassSecurityTrustHtml.
- Wrapper nội bộ tên TrustedHtml, SafeMarkup hoặc SanitizedString.

Các wrapper này có thể hữu ích nếu được tạo ở một module hẹp sau sanitizer có policy rõ. Nhưng nếu mọi controller có thể gọi constructor hoặc cast một string tùy ý thành SafeHtml, kiểu dữ liệu đó chỉ tạo cảm giác an toàn.

Nếu dùng trusted type:

1. Constructor/factory phải được giới hạn quyền gọi.
2. Factory nhận input không tin cậy và chạy sanitizer đã cấu hình.
3. Policy/version sanitizer phải được quản lý và test.
4. Type chỉ đại diện cho một context cụ thể, ví dụ SanitizedHtmlFragment.
5. Không chuyển type đó thành JavaScript, URL, CSS hoặc SQL safe type.
6. Không cho phép deserialize trực tiếp trusted type từ request hoặc database.
7. Review mọi chỗ tạo và sử dụng type.

Tên type nên diễn tả chính xác bảo đảm, ví dụ SanitizedRichTextHtml, không dùng tên mơ hồ SafeString.

## 15. Angular và API bypass

Angular có cơ chế sanitization theo context cho một số binding. API bypassSecurityTrustHtml tuyên bố với framework rằng ứng dụng đã chịu trách nhiệm bảo đảm giá trị an toàn. Gọi API này cho dữ liệu user hoặc CMS mà không sanitize là một bypass.

Không dùng bypassSecurityTrustHtml như cách sửa lỗi khi Angular từ chối một fragment. Hãy xác định fragment có thực sự cần HTML không; nếu chỉ là text, bind text. Nếu cần rich text, sanitize bằng policy được review và chỉ gọi bypass tại một adapter nhỏ sau sanitizer. Không bypass resource URL, script URL hoặc style context bằng cách dùng chung một wrapper.

Các API bypass khác nhau có trust semantics riêng. Không chuyển một SafeHtml sang SafeResourceUrl hoặc ngược lại. Không lưu trusted wrapper trong model chung rồi dùng tùy nơi.

## 16. React, Vue và framework component

Framework UI thường escape text interpolation mặc định, nhưng raw HTML directive là một đường khác.

- React: nội suy giá trị hiển thị text; dangerouslySetInnerHTML nhận HTML.
- Vue: interpolation hiển thị text; v-html render HTML.
- Angular: interpolation và property binding có sanitization theo context; bypass API thay đổi trust decision.
- Các template engine server-side: cú pháp raw/unescaped output có thể khác nhau theo engine và cấu hình.

Không truyền HTML từ API vào raw directive chỉ vì API thuộc cùng hệ thống. Nếu backend trả contentHtml, client vẫn cần biết field được tạo từ nguồn nào, sanitizer nào và policy nào. Cần kiểm tra version framework, SSR/hydration behavior và plugin/component có dùng raw DOM sink hay không.

Một component rich text nên nhận kiểu dữ liệu có contract cụ thể và chỉ được sử dụng tại đúng sink. Component text thông thường không nên có prop tùy chọn raw=true để tiện tái sử dụng.

## 17. Markdown renderer cũng có thể tạo raw HTML

Markdown thường được xem là text, nhưng nhiều parser hỗ trợ raw HTML block hoặc inline HTML. Nếu nội dung Markdown do user cung cấp được render thành HTML, pipeline cần cấu hình raw HTML và sanitizer rõ ràng.

Các quyết định cần có:

- Có cho phép raw HTML trong Markdown không?
- Có bật extension như embedded HTML, link/image hoặc custom directive không?
- Renderer có sanitize output không, hay chỉ parse Markdown?
- Sanitizer chạy sau bước parse cuối cùng hay trước?
- URL scheme, image source và target attribute được giới hạn ra sao?
- Plugin có thể sinh HTML mới sau sanitizer không?

Một pipeline phổ biến là parse Markdown với raw HTML bị tắt nếu sản phẩm không cần, sau đó sanitize HTML output theo allowlist. Nếu renderer hoặc plugin có thể thêm markup sau bước sanitize, phải thay đổi thứ tự pipeline để sanitizer là bước cuối trước raw sink.

Không coi Markdown parser là sanitizer. Parse cú pháp Markdown và làm sạch HTML là hai trách nhiệm khác nhau.

## 18. Nội dung từ CMS, admin và hệ thống bên thứ ba

Nội dung do CMS hoặc admin tạo vẫn có thể chứa XSS. CMS thường có quyền nhập HTML, plugin hoặc import từ bên ngoài; tài khoản quản trị có thể bị chiếm quyền hoặc dữ liệu được đồng bộ từ partner.

Định nghĩa trust level rõ ràng:

| Nguồn | Mức tin cậy mặc định | Xử lý |
|---|---|---|
| User comment/profile | Không tin cậy | Text output hoặc sanitizer rich text |
| Admin-authored HTML | Không tự động tin cậy | Quy trình editor, sanitizer và review |
| Partner HTML/content | Không tin cậy | Parse/validate contract và sanitize nếu cần |
| Server-owned template literal | Trusted code | Review thay đổi như code |
| HTML từ sanitizer factory | Chỉ tin cậy trong policy/context đã định | Chỉ render tại raw HTML sink được phép |

Không tạo một cờ isTrusted trong database mà bất kỳ API nào cũng có thể set. Nếu cần workflow publish, lưu trạng thái moderation riêng; moderation không thay thế sanitizer.

## 19. Stored XSS, reflected XSS và DOM XSS

Raw API có thể tạo ra nhiều dạng XSS:

- **Stored XSS:** attacker lưu comment/description độc hại; một trang khác dùng raw interpolation để render.
- **Reflected XSS:** request parameter hoặc error message được đưa vào raw response/template.
- **DOM XSS:** client lấy dữ liệu từ URL, API, storage hoặc postMessage rồi gán vào innerHTML/raw component.
- **Mutation XSS:** nội dung bị browser/parser biến đổi theo cách khác sau khi sanitizer và khi được chèn vào DOM; sanitizer/parser mismatch có thể tạo rủi ro.

Không chỉ tìm script tag trong payload. Test phải bao gồm event handler, malformed HTML, SVG/namespace, URL scheme, quote, entity encoding và parser edge cases theo browser support. Dùng sanitizer được duy trì và cập nhật; không tự xây bộ lọc dựa trên vài chuỗi tấn công đã biết.

## 20. Content Security Policy và Trusted Types là lớp bổ sung

CSP có thể giảm khả năng thực thi script ngoài policy và giới hạn một số nguồn nội dung. Trusted Types có thể giúp kiểm soát các DOM XSS sink như innerHTML bằng cách yêu cầu giá trị được tạo từ policy được đăng ký.

Nhưng các lớp này không thay thế output encoding hoặc sanitizer:

- CSP không làm một raw HTML sink trở nên an toàn.
- CSP có thể bị suy yếu bởi unsafe-inline, unsafe-eval, nguồn script quá rộng hoặc nonce reuse sai.
- Trusted Types chỉ bảo vệ những sink/browser hỗ trợ và khi policy được cấu hình đúng.
- Một policy Trusted Types trả nguyên input không tạo ra bảo vệ.
- Sanitizer vẫn cần allowlist và kiểm thử.

Triển khai CSP theo chế độ report-only trước nếu cần đánh giá tác động, sau đó enforce theo rollout. Với Trusted Types, chỉ cho phép policy factory có sanitizer đã review; tránh policy default chấp nhận mọi chuỗi.

## 21. Kiểm soát raw API trong kiến trúc

Raw API nên tập trung ở một số adapter/component nhỏ, dễ review. Các tầng nghiệp vụ không nên tự quyết định chuỗi nào được đánh dấu safe.

Một thiết kế có thể gồm:

1. **Domain layer:** lưu text và dữ liệu có kiểu; không biết HTML rendering.
2. **Content policy layer:** nếu có rich text, sanitize bằng policy/version cụ thể.
3. **Presentation layer:** chọn text interpolation hoặc raw rich-text component.
4. **Framework adapter:** là nơi duy nhất gọi raw API, nhận SanitizedRichTextHtml.
5. **Browser:** render theo CSP/Trusted Types và các security headers phù hợp.

Không để controller gọi Html.Raw hoặc component gọi innerHTML rải rác. Tập trung hóa giúp review source, cập nhật sanitizer và audit call sites.

Một factory ví dụ ở mức thiết kế:

```typescript
type SanitizedRichTextHtml = {
  readonly value: string;
  readonly policyVersion: "rich-text-v3";
};

function sanitizeRichText(input: string): SanitizedRichTextHtml {
  const value = DOMPurify.sanitize(input, RICH_TEXT_POLICY);
  return {
    value,
    policyVersion: "rich-text-v3"
  };
}
```

Đây là minh họa về contract; trong ứng dụng thực tế, không export constructor/type cast cho module không được phép. Việc kiểm soát runtime type và API visibility phụ thuộc ngôn ngữ. Đừng coi TypeScript structural type là security boundary nếu code có thể tạo object tùy ý.

## 22. Quy trình review khi thấy raw API

Khi code review phát hiện raw API, không chỉ hỏi “đã escape chưa?”. Truy vết toàn bộ luồng:

1. Xác định sink chính xác: HTML body, attribute, URL, script, style hay DOM.
2. Xác định nguồn: request, database, CMS, upstream, file hay server constant.
3. Kiểm tra nguồn có thể bị actor không tin cậy ảnh hưởng không.
4. Xác định raw API bỏ qua cơ chế nào của framework.
5. Tìm sanitizer/validator cụ thể, version và configuration nếu có.
6. Kiểm tra sanitizer có chạy sau cùng trước sink không.
7. Kiểm tra output có bị nối thêm, decode hoặc biến đổi sau sanitize không.
8. Xác nhận URL scheme/host, attribute và namespace được giới hạn.
9. Xem CSP/Trusted Types như lớp bổ sung, không phải bằng chứng duy nhất.
10. Yêu cầu test browser/integration chứng minh payload được hiển thị theo policy.

Nếu không thể chứng minh một giá trị là sanitized cho context đó, thay raw API bằng text interpolation hoặc textContent. Nếu rich HTML là yêu cầu, tạo adapter sanitizer hẹp và có owner.

## 23. Tìm kiếm và kiểm soát raw sink trong codebase

Có thể tìm các API raw để lập danh sách review. Từ khóa phụ thuộc ngôn ngữ và framework, ví dụ:

| Nhóm | Từ khóa tìm kiếm |
|---|---|
| Thymeleaf | th:utext |
| Jinja/Django | safe, Markup(, mark_safe( |
| Razor | Html.Raw(, IHtmlContent |
| React | dangerouslySetInnerHTML |
| Vue | v-html |
| Angular | bypassSecurityTrust |
| Browser DOM | .innerHTML, insertAdjacentHTML, document.write |
| Sanitizer/trusted wrapper | DOMPurify.sanitize, SafeHtml, TrustedHTML |

Search result không tự động là vulnerability: có thể là test fixture, trusted static template hoặc adapter đã sanitize. Ngược lại, chỉ tìm các từ khóa trên cũng không phát hiện mọi DOM sink. Cần xem data flow và helper wrapper.

Gắn owner cho mỗi call site, ghi nguồn dữ liệu và policy sanitizer. Có thể dùng lint rule, code scanning hoặc custom static analysis để cấm raw API ngoài module được phê duyệt. Suppression phải có lý do, reviewer và test tương ứng.

## 24. Kiểm thử auto-escaping và raw bypass

Test nên xác minh browser output, không chỉ so sánh HTML string ở unit test. Browser có parser behavior và DOM tree thực tế khác với một chuỗi response.

### Test text interpolation

- Payload có dấu nhỏ hơn, lớn hơn, ampersand, quote và apostrophe hiển thị như text.
- Không tạo element, event handler hoặc script execution.
- Unicode, combining characters và entity literal được hiển thị đúng.
- Giá trị dài bị giới hạn theo policy.

### Test raw API và sanitizer

- Raw sink chỉ nhận output từ sanitizer factory được duyệt.
- Tag, attribute, event handler và URI scheme ngoài allowlist bị loại.
- SVG, MathML, malformed markup và namespace edge cases được kiểm tra.
- Sanitizer không bị vô hiệu hóa bởi config khác hoặc helper safe.
- Không có biến đổi/decode/concatenation sau sanitizer trước sink.
- Cập nhật sanitizer version chạy lại regression suite.

### Test URL, JavaScript và CSS

- javascript, data và scheme không được phép bị từ chối.
- Host lookalike và protocol-relative URL được xử lý theo policy.
- Dữ liệu không thể thoát khỏi JavaScript string hoặc tạo script source.
- CSS value chỉ nhận enum/grammar hẹp; không nhận fragment tùy ý.

### Test client-side DOM

- Dữ liệu API được render bằng textContent/text interpolation.
- Không có innerHTML hoặc raw directive với dữ liệu chưa sanitize.
- CSP và Trusted Types được enforce trên browser hỗ trợ.
- SSR/hydration không biến text an toàn thành raw HTML.

Dùng payload test từ bộ kiểm thử XSS được duy trì và test regression theo browser support. Không chỉ test một payload script tag vì nhiều đường XSS không dùng script tag trực tiếp.

## 25. Cách chuyển đổi anti-pattern trong hệ thống đang chạy

Khi phát hiện raw API rải rác, xử lý theo thứ tự để giảm rủi ro và tránh phá vỡ tính năng:

1. Inventory tất cả raw sinks và ghi owner/context/source.
2. Phân loại mỗi trường hợp: text thuần, rich text có yêu cầu, server-owned markup hoặc không còn sử dụng.
3. Thay các trường hợp text bằng auto-escaped interpolation hoặc DOM text API.
4. Với rich text, định nghĩa allowlist theo sản phẩm và chọn sanitizer được duy trì.
5. Tạo factory/type hẹp để tạo sanitized HTML; giới hạn raw sink ở adapter.
6. Loại safe marker và raw API khỏi controller/template thông thường.
7. Thêm test regression browser và static rule cho raw API.
8. Rollout theo route/component; theo dõi CSP report và lỗi rendering.
9. Xóa helper cũ và cập nhật hướng dẫn code review.
10. Ghi nhận ngoại lệ còn lại, owner, lý do và thời hạn review.

Không thay mọi raw API bằng một sanitizer cấu hình rộng mà chưa xác định chức năng. Policy quá rộng có thể vẫn cho markup nguy hiểm; policy quá hẹp có thể làm mất nội dung cần thiết. Chọn allowlist nhỏ nhất đáp ứng yêu cầu.

## 26. Lỗi thiết kế thường gặp

- Tin auto-escaping bật ở một template nghĩa là mọi nơi đều auto-escape.
- Dùng raw API để sửa lỗi hiển thị mà không truy nguồn dữ liệu.
- Đánh dấu nội dung database/CMS là safe vì đã lưu lâu.
- Dùng một chuỗi HTML-safe trong JavaScript, URL hoặc CSS.
- Dùng sanitizer HTML thay cho URL validation hoặc output encoding.
- Viết sanitizer bằng regex hoặc chỉ xóa script tag.
- Sanitize rồi nối thêm HTML hoặc decode entity trước khi render.
- Dùng bypassSecurityTrustHtml, Html.Raw hoặc dangerouslySetInnerHTML trực tiếp trong controller/component phổ thông.
- Cho phép user tạo SafeHtml bằng cast hoặc constructor công khai.
- Cho phép rich text với style, SVG, iframe hoặc URL scheme không cần thiết.
- Render Markdown có raw HTML mà không có sanitizer cuối pipeline.
- Cho rằng CSP hoặc Trusted Types sửa được mọi raw sink.
- Chỉ test response string mà không kiểm tra DOM/browser behavior.
- Không review lại raw API khi nâng version framework hoặc sanitizer.

## 27. Checklist triển khai

- [ ] Mọi dữ liệu không tin cậy được xem là text/data cho tới khi đi qua policy phù hợp.
- [ ] Auto-escaping được bật và kiểm tra theo engine, template và version thực tế.
- [ ] Raw API được inventory, có owner và giới hạn ở adapter/component được review.
- [ ] Text thông thường dùng escaped interpolation hoặc DOM textContent.
- [ ] Rich HTML chỉ được cho phép khi sản phẩm có yêu cầu cụ thể.
- [ ] Sanitizer dùng allowlist nhỏ, được duy trì, có version và regression tests.
- [ ] Sanitizer chạy sau cùng trước raw HTML sink; không decode/append sau đó.
- [ ] Safe/trusted wrapper chỉ được tạo qua factory đã kiểm soát, có tên context-specific.
- [ ] URL scheme/host được validate riêng; HTML attribute encoding không thay thế URL policy.
- [ ] JavaScript data được truyền qua JSON serialization phù hợp hoặc API, không nội suy trực tiếp.
- [ ] CSS chỉ nhận value/enum theo grammar hẹp; không ghép CSS source từ input.
- [ ] Markdown/CMS/upstream content có pipeline parse và sanitize rõ ràng.
- [ ] CSP và Trusted Types được cấu hình như lớp phòng vệ bổ sung.
- [ ] Metric/log/error/dashboard không dùng raw HTML hoặc message chưa encode.
- [ ] Static search/lint và code review phát hiện raw sink mới.
- [ ] Browser/integration tests bao phủ XSS, URL scheme, parser edge cases và sanitizer updates.
- [ ] Ngoại lệ raw còn lại có owner, lý do và lịch review.

Auto-escaping chỉ bảo vệ dữ liệu khi nó đi qua đúng template mechanism và đúng context. Raw API như th:utext, safe filter, Html.Raw, dangerouslySetInnerHTML, v-html, bypassSecurityTrustHtml hoặc innerHTML có thể bỏ qua lớp bảo vệ đó. Hãy dùng text output cho nội dung thông thường; chỉ cho phép rich HTML qua sanitizer allowlist được duy trì và factory hẹp trước raw sink. URL, JavaScript và CSS vẫn cần policy riêng. Kiểm kê raw sinks, kiểm tra data flow và test DOM thực tế để bảo đảm framework không bị vô hiệu hóa bởi một lời gọi tiện tay.
