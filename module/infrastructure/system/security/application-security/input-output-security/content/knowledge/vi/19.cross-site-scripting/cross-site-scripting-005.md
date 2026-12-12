# Safe sink, framework escaping và sanitizer

Cross-site scripting (XSS) xảy ra khi dữ liệu không tin cậy được đưa vào trang web và trình duyệt diễn giải dữ liệu đó thành markup hoặc mã có thể thực thi. Một chuỗi do người dùng gửi có thể trông vô hại trong database, API response hoặc log, nhưng trở thành nguy hiểm khi được đưa vào `innerHTML`, thuộc tính HTML, JavaScript, URL hay một template không escape.

Ba lớp kiểm soát thường được dùng để ngăn lỗi này là **safe sink**, **framework escaping** và **sanitizer**. Chúng giải quyết các tình huống khác nhau:

- Safe sink đưa dữ liệu vào DOM như text hoặc qua API có ngữ nghĩa rõ ràng, tránh yêu cầu browser parse một chuỗi HTML tùy ý.
- Framework escaping mã hóa dữ liệu tự động theo context mà template engine hỗ trợ, để dữ liệu được hiển thị như dữ liệu.
- Sanitizer phân tích nội dung có cấu trúc như HTML và chỉ giữ lại phần tử, thuộc tính, URL được cho phép khi sản phẩm thực sự cần rich text.

Không có một hàm escape hoặc sanitizer chung phù hợp cho mọi context. Cách chọn đúng phụ thuộc vào nơi dữ liệu được đưa vào, parser nào sẽ xử lý nó và liệu sản phẩm có cần giữ lại markup hay không.

## 1. Xác định source, transformation và sink

Để đánh giá XSS, hãy lần theo dữ liệu từ nguồn đến nơi trình duyệt sử dụng nó:

| Thành phần | Ví dụ | Câu hỏi bảo mật |
|---|---|---|
| Source | Form, query string, URL fragment, API, file upload, CMS, database, message queue | Dữ liệu có thể bị người dùng hoặc hệ thống bên ngoài kiểm soát không? |
| Transformation | Decode, parse, normalize, template rendering, sanitizer, string concatenation | Có bước nào thay đổi cách diễn giải hoặc làm mất trạng thái đã kiểm tra không? |
| Sink | DOM API, template output, HTML attribute, JavaScript, URL, CSS | Parser nào nhận dữ liệu và dữ liệu được hiểu là text hay cú pháp? |

Nguồn dữ liệu không tự trở nên đáng tin chỉ vì đã đi qua database, cache hoặc một service nội bộ. Nếu dữ liệu bắt nguồn từ người dùng, nó vẫn cần được bảo vệ khi được render. Ngược lại, một giá trị đã được kiểm tra cho một mục đích cũng không tự động an toàn ở sink khác.

Ví dụ, `displayName` có thể hợp lệ theo schema và được lưu thành công. Khi hiển thị trong một HTML text node, framework auto-escaping có thể xử lý phù hợp. Nếu cùng giá trị được ghép vào một đoạn JavaScript, CSS hoặc URL, cần cơ chế riêng cho context đó.

## 2. Safe sink: ưu tiên API nhận dữ liệu theo cấu trúc

Safe sink là API mà hợp đồng sử dụng giúp giữ ranh giới giữa dữ liệu và cú pháp. Với văn bản, hãy tạo text node hoặc gán `textContent`. Với thuộc tính, hãy dùng DOM API với tên thuộc tính cố định và giá trị đã được xác thực. Với URL, hãy parse và kiểm tra scheme/host trước khi gán. Tránh đưa chuỗi không tin cậy vào một API yêu cầu browser parse HTML hoặc JavaScript.

### 2.1. Dùng `textContent` cho văn bản

```ts
const message = document.createElement('p');
message.textContent = untrustedMessage;
container.append(message);
```

`textContent` tạo nội dung văn bản. Nếu `untrustedMessage` chứa chuỗi như `<img ...>`, browser hiển thị các ký tự đó thay vì tạo một phần tử ảnh. Đây là lựa chọn phù hợp cho bình luận, tên, nhãn và thông báo thuần.

Các API tương tự gồm `document.createTextNode()` và các framework component render text theo mặc định. Tránh thay thế bằng `innerHTML` chỉ vì dữ liệu có ký tự `<` hoặc `>`.

### 2.2. Gán thuộc tính bằng API có cấu trúc

Tên thuộc tính nên là hằng số do ứng dụng kiểm soát. Không tạo tên thuộc tính từ input và không dùng các thuộc tính có hành vi thực thi như `onclick`, `onerror` hoặc `onload` để chuyển dữ liệu thành mã.

```ts
const input = document.createElement('input');
input.setAttribute('aria-label', untrustedLabel);
input.value = untrustedValue;
```

DOM API tránh việc tự ghép chuỗi HTML, nhưng không có nghĩa mọi thuộc tính và mọi giá trị đều an toàn. `href`, `src`, `srcdoc`, `style`, `formaction` và các thuộc tính đặc biệt cần chính sách riêng. Dùng `setAttribute('onclick', userValue)` vẫn nguy hiểm vì giá trị được xử lý như event-handler code. Dùng tên thuộc tính cố định, chọn đúng property API và validate giá trị theo ngữ nghĩa của thuộc tính.

### 2.3. Kiểm tra URL trước khi gán

URL hợp lệ về cú pháp vẫn có thể dùng scheme không được phép hoặc trỏ tới host ngoài dự kiến. Nếu giao diện chỉ cần liên kết web, parse URL rồi allowlist scheme; nếu nghiệp vụ giới hạn host, kiểm tra cả hostname.

```ts
function setSafeLink(anchor: HTMLAnchorElement, rawUrl: string): void {
  const url = new URL(rawUrl, window.location.origin);
  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('unsupported URL scheme');
  }

  const allowedOrigins = new Set([
    window.location.origin,
    'https://docs.example.test',
    'https://www.example.test'
  ]);
  if (!allowedOrigins.has(url.origin)) {
    throw new Error('URL origin is not allowed');
  }

  anchor.href = url.href;
}
```

Đoạn code minh họa allowlist origin chính xác, gồm scheme, hostname và port, đồng thời cho phép URL tương đối theo origin hiện tại. Thay `example.test` bằng origin thực tế được sản phẩm phê duyệt. Với URL được dùng làm đích điều hướng, cân nhắc kiểm soát redirect và hiển thị domain đích. Nếu server sẽ fetch URL thay mặt người dùng, cần thêm kiểm soát SSRF ở phía server; kiểm tra URL trong browser không bảo vệ outbound request của backend.

### 2.4. Safe sink không phải là một nhãn cho mọi API DOM

Một số API có tên giống nhau nhưng khác ngữ nghĩa:

| API/sink | Cách diễn giải | Hướng xử lý |
|---|---|---|
| `textContent`, `createTextNode` | Text node | Ưu tiên cho văn bản |
| `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Parse chuỗi thành HTML | Tránh với input thô; chỉ dùng fragment đã sanitize và đúng policy |
| `document.write` | Parse chuỗi trong luồng HTML document | Tránh dùng với dữ liệu động |
| `setAttribute` | Gán giá trị cho attribute có tên cụ thể | Tên phải cố định; validate giá trị theo attribute; cấm event handler động |
| `element.href`, `element.src` | Gán URL property | Parse URL, allowlist scheme/host và kiểm soát nguồn tài nguyên |
| `style.setProperty` | Parse CSS value cho property | Property cố định; allowlist giá trị theo property |
| `eval`, `Function`, inline event handler | Diễn giải chuỗi thành JavaScript | Không đưa dữ liệu không tin cậy vào |

Safe sink là lựa chọn API phù hợp với loại dữ liệu. Một DOM API không tự làm sạch mọi giá trị; vẫn phải kiểm tra ngữ nghĩa và quyền của dữ liệu được gán.

## 3. Framework escaping: giữ cơ chế mặc định

Template engine và UI framework thường escape dữ liệu động trong những context nhất định. HTML escaping chuyển các ký tự có ý nghĩa cú pháp thành dạng văn bản, chẳng hạn `<` thành `&lt;` và `&` thành `&amp;` trong HTML text context. Khi browser parse kết quả, dữ liệu được hiển thị như text thay vì tạo thẻ.

Giữ auto-escaping bật mặc định và không tự ghép HTML bằng string concatenation. Tuy nhiên, phải biết framework escape cho context nào. HTML text escaping không tự động bảo vệ JavaScript, CSS, URL hoặc mọi loại HTML attribute.

### 3.1. Ví dụ theo framework

| Framework/template | Cách render text mặc định | Cách chèn HTML thô cần rà soát |
|---|---|---|
| React JSX | `{value}` được render thành text và escape | `dangerouslySetInnerHTML` |
| Vue | `{{ value }}` được escape | `v-html` |
| Angular | Interpolation được escape theo context của binding | `bypassSecurityTrustHtml` và các API `bypassSecurityTrust...` |
| Jinja | Autoescape khi được cấu hình cho HTML template | `Markup`, filter `safe` |
| Django Templates | Autoescape mặc định | `mark_safe()`, filter `safe` |
| Handlebars | `{{value}}` được HTML-escape | `{{{value}}}`, `SafeString` |
| Thymeleaf | `th:text` escape nội dung | `th:utext` |
| ASP.NET Razor | `@value` được HTML encode | `Html.Raw()` |

Tên API có thể thay đổi theo phiên bản framework và cấu hình. Hãy xác minh hành vi trong phiên bản dự án đang dùng, đặc biệt với template được render ở server, template HTML/XML và binding vào thuộc tính. Không coi autoescaping là cơ chế thay thế validation hoặc authorization.

### 3.2. React: text an toàn, raw HTML cần kiểm soát

```tsx
function Comment({ text }: { text: string }) {
  return <p>{text}</p>;
}
```

JSX biểu diễn `text` như nội dung, nên React escape nó. Nếu dùng `dangerouslySetInnerHTML`, ứng dụng yêu cầu React gắn HTML fragment vào DOM mà không đi qua đường render text:

```tsx
function RichComment({ cleanHtml }: { cleanHtml: SanitizedHtmlFragment }) {
  return <div dangerouslySetInnerHTML={{ __html: cleanHtml }} />;
}
```

Component thứ hai chỉ nên nhận giá trị được tạo qua sanitizer và không nên nhận chuỗi tùy ý. Đặt raw HTML sink trong một component nhỏ giúp review và tìm kiếm dễ hơn.

### 3.3. Angular: phân biệt binding với bypass API

Angular có cơ chế sanitization theo security context cho một số binding. Interpolation và property binding thường được xử lý theo ngữ cảnh mà framework biết. Các API `bypassSecurityTrustHtml`, `bypassSecurityTrustUrl`, `bypassSecurityTrustResourceUrl`, `bypassSecurityTrustScript` và `bypassSecurityTrustStyle` yêu cầu ứng dụng bỏ qua một phần kiểm tra mặc định.

Không gọi `bypassSecurityTrust...` trực tiếp trên input người dùng. Tên phương thức có chữ “Trust” không chứng minh dữ liệu đã an toàn. Chỉ dùng khi ứng dụng đã kiểm tra và xử lý giá trị theo đúng security context, đồng thời giới hạn điểm gọi trong một module có thể review.

### 3.4. Server-side template

Với Jinja, Django, Handlebars, Thymeleaf hoặc Razor, giữ autoescape bật cho dữ liệu thông thường. Không dùng `safe`, `mark_safe`, triple braces, `th:utext` hoặc `Html.Raw` như cách sửa nhanh khi dấu `<` xuất hiện trên giao diện. Nếu sản phẩm cần rich HTML, tạo một luồng sanitizer riêng và chỉ đưa kết quả tới HTML fragment sink.

## 4. Sanitizer: chỉ khi cần giữ lại cấu trúc HTML

Sanitizer khác với output encoding. Encoding làm cho dữ liệu được hiểu như text trong một context. Sanitizer phân tích cấu trúc HTML và loại bỏ hoặc biến đổi các phần tử, thuộc tính và URL không được phép, đồng thời giữ lại một tập markup được chấp nhận.

Hãy dùng sanitizer khi sản phẩm chủ động cho phép rich text như đoạn văn, tiêu đề, danh sách hoặc liên kết. Nếu chỉ hiển thị bình luận văn bản, `textContent` hoặc framework autoescaping đơn giản và ít rủi ro hơn.

### 4.1. Dùng parser và allowlist

HTML sanitizer nên dùng parser HTML, không phải regex tự viết. Allowlist cần xác định:

- Phần tử được phép, ví dụ `p`, `br`, `strong`, `em`, `ul`, `ol`, `li` và `a`.
- Thuộc tính được phép trên từng phần tử, ví dụ `href` và `title` trên `a`.
- Scheme URL được phép và cách xử lý URL tương đối.
- Các phần tử/thuộc tính bị cấm như `script`, event handler `on...`, `srcdoc` và nội dung nhúng không cần thiết.
- Giới hạn kích thước, độ sâu và độ phức tạp của fragment.

Không allowlist `style`, SVG, MathML, iframe hoặc media tùy ý nếu sản phẩm không có yêu cầu cụ thể và mô hình kiểm soát riêng. Một liên kết vẫn cần kiểm tra URL; HTML hợp lệ về cú pháp không đồng nghĩa URL an toàn.

### 4.2. Ví dụ với DOMPurify

```ts
import DOMPurify from 'dompurify';

const richTextPolicy = {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed', 'svg', 'math'],
  FORBID_ATTR: ['style']
};

function sanitizeRichText(rawHtml: string): string {
  return DOMPurify.sanitize(rawHtml, richTextPolicy);
}

const cleanHtml = sanitizeRichText(untrustedHtml);
richTextContainer.innerHTML = cleanHtml;
```

Ví dụ là cấu hình minh họa cho rich text đơn giản. Cần dùng phiên bản DOMPurify được cập nhật, xác minh URL policy trong phiên bản đó, giới hạn kích thước input và kiểm thử với browser/parser thực tế. Nếu không cần HTML, không dùng `innerHTML` và sanitizer; hãy dùng `textContent`.

### 4.3. Sanitization không tạo ra giá trị an toàn cho mọi sink

Kết quả sanitizer chỉ được dùng cho HTML fragment context mà policy hỗ trợ. Không đưa `cleanHtml` vào JavaScript string, CSS, URL, SQL, shell hoặc log. Không nối thêm chuỗi chưa sanitize, decode entity hoặc thay thế thuộc tính sau bước sanitize theo cách làm thay đổi cấu trúc.

Nếu cần sửa nội dung sau sanitize, hãy dùng DOM API có cấu trúc và sanitize lại fragment cuối trước khi gắn vào HTML sink. Nếu lưu nội dung lâu dài, cân nhắc lưu raw input tách biệt với bản đã sanitize, ghi nhận phiên bản policy và có quy trình tái sanitize khi thư viện hoặc allowlist thay đổi.

## 5. Bảo vệ theo từng context đầu ra

XSS thường xảy ra khi ứng dụng dùng một cơ chế bảo vệ không phù hợp với context thực tế. Bảng sau tóm tắt lựa chọn chính:

| Context | Lựa chọn ưu tiên | Tránh |
|---|---|---|
| HTML text | `textContent`, template autoescaping | `innerHTML` với chuỗi thô |
| HTML attribute | Template autoescape; tên attribute cố định; giá trị được validate | Ghép attribute bằng chuỗi, event handler động |
| URL trong `href`/`src` | URL parser, allowlist scheme/host, DOM property | Chỉ kiểm tra bằng `startsWith` hoặc regex đơn giản |
| JavaScript | Tránh nội suy vào source; dùng JSON serialization/data binding | `eval`, `Function`, inline event handler, nối chuỗi script |
| CSS | Class cố định, CSSOM với property/value allowlist | Nối input vào stylesheet hoặc `style` attribute |
| Rich HTML | HTML sanitizer có parser và allowlist | Regex lọc thẻ hoặc đánh dấu raw input là trusted |
| JSON/API | Serializer chuẩn, response schema allowlist | Nối chuỗi JSON hoặc trả toàn bộ object nội bộ |
| Log | Structured logging, giới hạn và redact trường nhạy cảm | Ghi payload hoặc HTML thô không kiểm soát |

### 5.1. JavaScript và JSON

Không nội suy dữ liệu vào JavaScript source:

```html
<!-- Tránh: dữ liệu có thể phá chuỗi hoặc script context. -->
<script>
  const displayName = 'USER_VALUE_HERE';
</script>
```

Ưu tiên truyền dữ liệu qua endpoint JSON rồi dùng `response.json()` hoặc cơ chế data binding của framework. JSON serialization bảo vệ cú pháp JSON, nhưng nếu nhúng JSON trực tiếp trong HTML `<script>` thì còn phải xử lý ranh giới HTML raw-text, đặc biệt chuỗi đóng `</script>`. Tránh tự ghép JSON vào script; dùng framework/bootstrap mechanism đã thiết kế cho mục đích đó hoặc đặt dữ liệu trong response JSON riêng.

### 5.2. URL và navigation

URL encoding bảo vệ cách biểu diễn component, không quyết định scheme nào được phép. Parse URL, allowlist scheme và host theo mục tiêu. Nếu ứng dụng chỉ cho phép đường dẫn nội bộ, xác minh URL sau khi parse vẫn cùng origin và xử lý redirect theo chính sách. Không cho `javascript:`, `data:` hoặc scheme khác vào vị trí điều hướng nếu sản phẩm không có lý do rõ ràng.

### 5.3. CSS

CSS escaping chỉ áp dụng cho token/context cụ thể. `CSS.escape()` dùng cho identifier trong selector, không phải sanitizer cho CSS value hoặc stylesheet. Ưu tiên class cố định và mapping từ lựa chọn nghiệp vụ sang class. Nếu dùng `style.setProperty`, property phải cố định và value phải được kiểm tra theo allowlist của property.

## 6. Những lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Dùng `innerHTML` cho text | Browser parse dữ liệu thành HTML | Dùng `textContent` hoặc template autoescaping |
| Tắt autoescaping toàn cục | Mọi template phải tự xử lý mọi nguồn dữ liệu | Giữ autoescape bật, tạo ngoại lệ có kiểm soát |
| Gọi bypass/safe API trên input thô | Bỏ qua framework escaping | Chỉ tạo trusted value sau sanitizer hoặc từ hằng số nội bộ |
| Dùng sanitizer cho mọi loại context | HTML sanitizer không bảo vệ JS, CSS, URL hay SQL | Chọn encoder/API theo sink |
| Dùng regex để lọc HTML | Bỏ sót parser edge cases, event handler và URL nguy hiểm | Dùng sanitizer dựa trên HTML parser |
| Tin dữ liệu từ database/CMS | Dữ liệu vẫn có thể bắt nguồn từ người dùng | Giữ provenance và bảo vệ tại output sink |
| Sanitize rồi nối chuỗi mới | Phần nối thêm chưa qua sanitizer | Dựng DOM có cấu trúc hoặc sanitize lại fragment cuối |
| Chỉ dựa vào CSP | CSP là lớp bổ sung và có thể cấu hình sai | Kết hợp safe sink, escaping, sanitizer và CSP |

## 7. Kiểm thử và rà soát

Kiểm thử XSS cần bao phủ cả positive case và negative case. Không chỉ tìm chuỗi `<script>` trong output; hãy kiểm tra browser đã tạo node gì, attribute nào tồn tại và sink nào đã được gọi.

Các nhóm kiểm thử cần có:

1. **Text rendering:** chuỗi có `<`, `>`, `&`, dấu nháy, Unicode và markup giả phải hiển thị như text.
2. **Attribute:** giá trị không phá cấu trúc HTML; tên attribute cố định; không có event handler ngoài dự kiến.
3. **URL:** scheme và host ngoài allowlist bị từ chối; URL tương đối được xử lý theo origin đã định.
4. **JavaScript:** input không thể trở thành code; không có `eval` hoặc inline handler nhận dữ liệu động.
5. **CSS:** input không thể tạo declaration, selector hoặc resource request ngoài allowlist.
6. **Rich HTML:** sanitizer giữ markup hợp lệ và loại phần tử, thuộc tính, URL nguy hiểm.
7. **Malformed markup:** kiểm tra comment, entity, thuộc tính trùng, tag lồng sai và parser mutation.
8. **Stored XSS:** nội dung từ database, CMS, cache và queue vẫn được xử lý khi render.
9. **DOM sink inventory:** tìm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `dangerouslySetInnerHTML`, `v-html`, `th:utext`, `Html.Raw`, `mark_safe`, `Markup`, `SafeString` và các bypass API tương tự.
10. **Defense in depth:** kiểm tra CSP, Trusted Types nếu dùng, browser console và network request ngoài dự kiến.

Static analysis và code search có thể phát hiện nhiều sink nhạy cảm. Với mỗi sink, ghi rõ source, transformation, context và lý do sink đó được chấp nhận. Nếu không chứng minh được đường đi dữ liệu, hãy coi đó là một điểm cần sửa hoặc điều tra.

## 8. Checklist triển khai

- [ ] Xác định source và sink cho mọi dữ liệu động được render.
- [ ] Ưu tiên safe sink như `textContent`, text binding và DOM API có cấu trúc.
- [ ] Giữ framework autoescaping bật mặc định.
- [ ] Rà soát mọi API bỏ escape/bypass và giới hạn điểm gọi.
- [ ] Dùng URL parser và allowlist scheme/host cho `href`, `src` và navigation.
- [ ] Không đưa input vào JavaScript source, event handler hoặc CSS string bằng nối chuỗi.
- [ ] Dùng sanitizer dựa trên parser và allowlist khi thực sự cần rich HTML.
- [ ] Không dùng HTML sanitizer thay cho encoding/validation ở JavaScript, CSS, URL, JSON hoặc SQL context.
- [ ] Không biến đổi hoặc nối dữ liệu không tin cậy sau sanitization mà không xử lý lại.
- [ ] Xem dữ liệu trong database, CMS, cache và queue là không tin cậy nếu nguồn gốc ban đầu không tin cậy.
- [ ] Dùng CSP và Trusted Types như lớp phòng vệ bổ sung, không thay thế các kiểm soát chính.
- [ ] Có test cho reflected/stored/DOM XSS, malformed HTML, URL nguy hiểm và các bypass API.
- [ ] Log phục vụ audit mà không ghi toàn bộ payload hoặc dữ liệu nhạy cảm.

Safe sink, framework escaping và sanitizer tạo thành các lựa chọn bổ sung cho nhau. Dùng text sink hoặc autoescaping cho văn bản thông thường; dùng URL/CSS/JavaScript API và validation đúng context khi cần các giá trị đặc biệt; chỉ dùng sanitizer khi phải giữ lại rich HTML. Giữ các điểm bỏ escape ít, có thể truy vết và được kiểm thử sẽ giúp giảm XSS mà vẫn giữ được hành vi giao diện cần thiết.
