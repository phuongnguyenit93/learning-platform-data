# Encoding không thay thế sanitize khi cần HTML

Khi hiển thị dữ liệu do người dùng cung cấp, ứng dụng phải bảo đảm trình duyệt hiểu dữ liệu đó là nội dung, không phải mã lệnh. Output encoding giải quyết việc này bằng cách biểu diễn ký tự theo đúng ngữ cảnh HTML, attribute, JavaScript hoặc URL. Tuy nhiên, có những sản phẩm cho phép người dùng viết nội dung giàu định dạng như đoạn văn, tiêu đề, danh sách hoặc liên kết. Trong trường hợp đó, ứng dụng muốn trình duyệt diễn giải một phần markup thành cấu trúc HTML.

Nếu encode toàn bộ HTML, thẻ sẽ hiển thị như văn bản và định dạng không hoạt động. Nếu đưa HTML thô vào trang, script, event handler, URL nguy hiểm hoặc cấu trúc độc hại có thể được thực thi. **Khi cần giữ lại một tập markup được phép, phải dùng HTML sanitizer có chính sách allowlist; output encoding đơn thuần không thực hiện được công việc chọn lọc cấu trúc HTML.**

Hai cơ chế có mục đích khác nhau:

- **Output encoding** làm cho dữ liệu được hiểu là dữ liệu trong một ngữ cảnh đầu ra cụ thể.
- **HTML sanitization** phân tích cấu trúc HTML và loại bỏ hoặc vô hiệu hóa những phần tử, thuộc tính, URL hay cấu trúc không được chính sách cho phép, trong khi giữ lại một tập markup có ích.

Không nên dùng sanitizer cho mọi chuỗi. Nếu người dùng chỉ cần hiển thị văn bản, hãy dùng text sink hoặc template auto-escaping. Sanitizer chỉ cần thiết khi sản phẩm chủ động cho phép một phần HTML.

## 1. Khi nào encoding là đủ, khi nào cần sanitization?

Trước khi chọn biện pháp, hãy xác định người dùng được phép gửi loại nội dung nào và ứng dụng muốn trình duyệt diễn giải nó ra sao.

| Nhu cầu | Ví dụ | Cách xử lý phù hợp |
|---|---|---|
| Hiển thị văn bản thuần | Tên, bình luận không hỗ trợ markup, mã tham chiếu | Gán bằng `textContent` hoặc dùng template có auto-escaping HTML |
| Hiển thị giá trị trong HTML attribute | `title`, `value`, `aria-label` | Dùng template engine/framework tự encode attribute; không ghép chuỗi HTML thủ công |
| Hiển thị dữ liệu trong JavaScript | Dữ liệu ban đầu cho giao diện | Tránh nội suy vào source code; truyền qua JSON an toàn hoặc data binding |
| Tạo URL từ dữ liệu | Từ khóa tìm kiếm, tham số đường dẫn | Parse URL và encode từng component; kiểm tra scheme/host khi URL là đích điều hướng |
| Cho phép định dạng HTML có giới hạn | Nội dung bài viết có đoạn văn, danh sách và liên kết | Dùng HTML sanitizer được duy trì, với allowlist phần tử, thuộc tính và URL |
| Cho phép HTML/CSS tùy ý | Trình soạn thảo cho phép style phức tạp hoặc nội dung nhúng | Cần mô hình cách ly riêng, kiểm soát mạnh và đánh giá rủi ro; không nới allowlist một cách tùy tiện |

Ví dụ, khi hiển thị bình luận `Xin chào <script>...</script>`, nếu bình luận là văn bản thuần thì trình duyệt phải hiển thị nguyên các ký tự `<` và `>`. HTML text encoding hoặc `textContent` đạt mục tiêu này. Nếu một trình soạn thảo cho phép người viết dùng `<strong>` và `<a>`, encode toàn bộ nội dung sẽ làm mất định dạng; cần sanitizer chỉ giữ lại những thẻ và thuộc tính được phê duyệt.

## 2. Output encoding và sanitization không thể thay thế nhau

### 2.1. Output encoding bảo vệ một ngữ cảnh

Encoding chuyển các ký tự đặc biệt thành dạng mà parser của ngữ cảnh đích hiểu là dữ liệu. Ví dụ, trong HTML text context, ký tự `<` thường được biểu diễn thành `&lt;`, `>` thành `&gt;` và `&` thành `&amp;`. Nhờ vậy, một chuỗi có vẻ giống thẻ HTML được hiển thị như văn bản.

Encoding phải đúng vị trí:

- HTML text node cần HTML text encoding.
- HTML attribute cần attribute encoding và giá trị phải được đặt trong dấu nháy theo cú pháp hợp lệ.
- JavaScript cần tránh nội suy chuỗi; dùng JSON serialization hoặc data binding an toàn.
- URL cần encode từng component theo cấu trúc URL; đồng thời kiểm tra scheme và đích khi ứng dụng cho phép điều hướng hoặc gọi mạng.
- CSS có quy tắc riêng; không đưa input tùy ý vào selector, property hoặc stylesheet.

Một chuỗi đã được HTML-encode không tự động an toàn khi đưa vào JavaScript, URL hay CSS. Tương tự, URL encoding không biến `javascript:` thành một scheme được phép. Encoding không quyết định phần tử hoặc thuộc tính HTML nào được phép tồn tại.

### 2.2. Sanitization giữ lại một tập HTML được phép

HTML sanitizer cần hiểu cấu trúc HTML bằng parser, sau đó tạo ra một fragment mới theo chính sách. Chính sách thường xác định:

- Phần tử được phép, ví dụ `p`, `br`, `strong`, `em`, `ul`, `ol`, `li` và `a`.
- Thuộc tính được phép trên từng phần tử, ví dụ `href` và `title` trên liên kết.
- Scheme URL được phép và cách xử lý URL tương đối.
- Phần tử, thuộc tính và namespace bị cấm, bao gồm event handler như `onclick`.
- Cách xử lý comment, malformed markup, nội dung lồng nhau và các cấu trúc không hợp lệ.

Sanitizer tốt không chỉ xóa chuỗi `<script>`. Nó phải xử lý những cách biểu diễn HTML phức tạp, thuộc tính sự kiện, URL nguy hiểm, parser edge case và sự khác biệt giữa cách trình duyệt diễn giải markup. Không dùng regex tự viết để “lọc HTML”; regex không thay thế được parser HTML và rất dễ bỏ sót các dạng cú pháp tương đương.

## 3. Vì sao HTML được phép vẫn có thể gây XSS?

HTML là một ngôn ngữ có khả năng tạo cấu trúc tương tác. Ngay cả khi không có thẻ `script`, một số thuộc tính và phần tử vẫn có thể kích hoạt hành vi nguy hiểm.

### 3.1. Event handler và phần tử nguy hiểm

Các thuộc tính như `onclick`, `onerror`, `onload` hoặc những event handler khác có thể chứa JavaScript. Nếu sanitizer cho phép thuộc tính tùy ý, nội dung có thể thực thi mã khi người dùng tương tác hoặc khi phần tử được tải.

Các phần tử như `script`, `iframe`, `object`, `embed`, `form`, `base`, `meta` và các phần tử nhúng nội dung khác có thể tạo ra hành vi hoặc ranh giới bảo mật không mong muốn. `style` và thuộc tính `style` cũng có thể dẫn đến các vấn đề về URL, tài nguyên ngoài, giao diện giả mạo hoặc parser behavior. SVG và MathML có bề mặt cú pháp phức tạp; nếu sản phẩm không cần chúng, hãy loại khỏi allowlist.

Một allowlist rich text cơ bản nên giữ số lượng phần tử và thuộc tính nhỏ nhất đáp ứng nhu cầu sản phẩm. Đừng cho phép một phần tử chỉ vì nó thường xuất hiện trong HTML hợp lệ.

### 3.2. URL nguy hiểm trong thuộc tính

Một liên kết có thể có cấu trúc HTML hợp lệ nhưng URL của nó vẫn nguy hiểm. Ví dụ, `href` có thể dùng scheme thực thi như `javascript:`. Các biến thể có whitespace, ký tự điều khiển, entity hoặc cách viết mã hóa có thể khiến kiểm tra chuỗi đơn giản thất bại.

Vì vậy, sanitizer cần kiểm tra URL bằng parser và chính sách scheme an toàn. Nếu sản phẩm chỉ cần liên kết web, allowlist có thể giới hạn `https` và có thể `http` tùy yêu cầu. Nếu cần email, chỉ thêm `mailto` sau khi đánh giá chính sách. Với URL tương đối, cần xác định base URL và quy tắc điều hướng rõ ràng. Không dựa vào kiểm tra kiểu `startsWith('https')` hoặc tìm chuỗi `javascript` bằng regex.

Khi ứng dụng tự tạo link từ dữ liệu đã sanitize, vẫn phải parse và kiểm tra đích. Nếu mở liên kết trong tab mới, đặt quan hệ an toàn phù hợp như `rel="noopener noreferrer"` cùng với `target="_blank"`; không cho HTML do người dùng cung cấp tự quyết định các thuộc tính điều hướng đặc quyền.

### 3.3. Markup lỗi và parser khác nhau

HTML parser có cơ chế sửa markup lỗi và xử lý lồng nhau phức tạp. Một chuỗi có thể được sanitizer hiểu theo một cấu trúc nhưng sau đó được trình duyệt parse lại theo cấu trúc khác. Những sai lệch parser này có thể tạo ra mutation XSS hoặc làm markup độc hại xuất hiện sau khi đã kiểm tra.

Hãy dùng sanitizer được thiết kế cho HTML fragment trong môi trường tương ứng, được cập nhật thường xuyên và kiểm thử với browser/parser thực tế. Tránh sanitize bằng một parser rồi chuyển đổi, decode entity, nối thêm markup hoặc biến đổi chuỗi theo cách làm thay đổi cấu trúc trước khi đưa vào DOM.

## 4. Thiết kế allowlist HTML

Allowlist nên được xây dựng từ nhu cầu nội dung cụ thể. Với một trình soạn thảo rich text đơn giản, chính sách có thể chỉ cần đoạn văn, xuống dòng, nhấn mạnh, danh sách và liên kết.

| Nhóm | Cho phép có thể cân nhắc | Mặc định nên loại nếu không có nhu cầu rõ ràng |
|---|---|---|
| Cấu trúc văn bản | `p`, `br`, `blockquote` | `script`, `style`, `template` |
| Nhấn mạnh | `strong`, `em`, `code` | Event handler trên mọi phần tử |
| Danh sách | `ul`, `ol`, `li` | `form`, `input`, `button` |
| Liên kết | `a` với `href`, `title` đã kiểm tra | Scheme thực thi, URL không hợp lệ, thuộc tính điều hướng không được phép |
| Media/nhúng | Chỉ bật khi có mô hình proxy và kiểm soát nguồn rõ ràng | `iframe`, `object`, `embed`, SVG/MathML tùy tiện |

Thuộc tính phải được allowlist theo phần tử, không phải cho phép mọi thuộc tính trên mọi thẻ. Ví dụ, `href` chỉ có ý nghĩa trên một số phần tử; `style` không nên được cho phép chỉ vì giao diện muốn giữ màu sắc. Nếu cần style, ưu tiên các class do ứng dụng quản lý hoặc một tập style có schema riêng thay vì chấp nhận CSS tùy ý.

### 4.1. Ví dụ dùng sanitizer đã được duy trì

Ví dụ sau minh họa một allowlist tối thiểu với DOMPurify trong ứng dụng JavaScript. Cần dùng phiên bản thư viện đã được cập nhật và cấu hình phù hợp với phiên bản DOM/browser được hỗ trợ.

```ts
import DOMPurify from 'dompurify';

const richTextPolicy = {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'blockquote', 'code', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: ['style', 'svg', 'math', 'iframe', 'object', 'embed'],
  FORBID_ATTR: ['style']
};

function sanitizeRichText(untrustedHtml: string): string {
  return DOMPurify.sanitize(untrustedHtml, richTextPolicy);
}

const cleanHtml = sanitizeRichText(untrustedHtml);
richTextContainer.innerHTML = cleanHtml;
```

Ví dụ là điểm khởi đầu, không phải cấu hình phù hợp cho mọi sản phẩm. Cần xác minh cách sanitizer xử lý URL và scheme trong phiên bản đang dùng, giới hạn độ dài/kích thước input, kiểm thử các trường hợp malformed markup và chỉ đưa kết quả vào HTML fragment sink. Nếu không cần HTML, không gọi sanitizer; dùng `textContent`.

Không thêm `onclick`, `onerror`, `style`, `srcdoc`, `formaction` hoặc các thuộc tính khác vào allowlist chỉ để nội dung trông đẹp hơn. Nếu cần ảnh, video hoặc nhúng nội dung, thiết kế một quy trình riêng: kiểm tra URL và nguồn, proxy tài nguyên nếu cần, giới hạn loại nội dung, áp dụng CSP và cân nhắc cách ly bằng origin riêng.

### 4.2. Đầu ra sanitizer chỉ dùng cho đúng ngữ cảnh

Kết quả sanitizer được tạo để dùng như một HTML fragment theo chính sách đã chọn. Không đưa chuỗi đó vào:

- JavaScript string hoặc inline script.
- CSS hoặc style attribute.
- URL, query parameter hay HTTP header.
- SQL hoặc shell command.
- Log text hoặc một template khác mà không có encoding phù hợp.

Nếu muốn hiển thị kết quả sanitizer trong một HTML attribute, phải xử lý theo ngữ cảnh attribute và xem xét lại thiết kế. Thông thường, rich HTML nên được gắn vào một phần tử container chuyên biệt trong DOM. Với các sink nguy hiểm, giữ một đường đi dữ liệu rõ ràng để reviewer biết giá trị nào đã qua sanitizer và chỉ được dùng tại HTML fragment sink.

## 5. Vị trí và thời điểm sanitize

Sanitize càng gần nơi ứng dụng quyết định cho phép HTML càng tốt, và luôn trước khi nội dung được đưa vào HTML sink. Một số hệ thống sanitize khi nhận dữ liệu rồi lưu bản đã sanitize; hệ thống khác lưu raw content và sanitize khi render. Lựa chọn phụ thuộc nhu cầu audit, nhiều loại output, thay đổi chính sách và cách xử lý nội dung lịch sử.

| Cách làm | Ưu điểm | Điều cần kiểm soát |
|---|---|---|
| Sanitize khi ghi | Có thể lưu nội dung đã được giới hạn; giảm nguy cơ quên sanitize ở một số luồng render | Phải giữ chính sách phiên bản, cân nhắc lưu raw riêng nếu cần audit, xử lý lại dữ liệu khi sanitizer có lỗ hổng hoặc policy thay đổi |
| Sanitize khi đọc/render | Có thể áp dụng policy mới cho nội dung cũ và giữ bản gốc | Mọi HTML sink phải đi qua cùng sanitizer; tránh một endpoint render quên bước xử lý |
| Lưu cả raw và sanitized | Hỗ trợ audit và tái xử lý theo policy mới | Raw content phải được bảo vệ và tuyệt đối không render trực tiếp; quản lý quyền truy cập và thời hạn lưu giữ |

Không có một lựa chọn đúng cho mọi hệ thống. Dù chọn cách nào, dữ liệu raw phải được coi là không tin cậy. Bản đã sanitize cũng chỉ an toàn trong phạm vi policy và ngữ cảnh mà sanitizer hỗ trợ.

### 5.1. Sanitize sau cùng trước khi đưa vào sink

Không sửa chuỗi HTML sau khi sanitize bằng cách nối thêm markup, decode entity, thay thế chuỗi hoặc chạy một bước chuyển đổi không hiểu cấu trúc HTML. Những thao tác đó có thể tạo lại thuộc tính hoặc phần tử nguy hiểm. Nếu cần thay đổi nội dung, hãy thay đổi bằng API DOM an toàn rồi sanitize lại kết quả cuối.

Tương tự, không sanitize một lần rồi cho phép client hoặc service khác sửa nội dung trước khi render. Sanitization phải gắn với giá trị cụ thể; mọi biến đổi sau đó cần được xem như dữ liệu không tin cậy cho đến khi được xử lý lại.

### 5.2. Server-side và client-side

Nếu server render HTML, hãy sanitize ở server bằng thư viện phù hợp với môi trường và giữ output an toàn cho HTML fragment. Nếu client render rich text, dùng sanitizer client-side được duy trì trước khi gắn vào DOM. Với ứng dụng có nhiều consumer, có thể sanitize ở một service tập trung hoặc cung cấp một representation đã được đánh dấu rõ; nhưng không được coi việc một client đã sanitize là bằng chứng rằng mọi consumer đều an toàn.

Không tin rằng HTML đến từ database, cache, CMS hoặc một service nội bộ là an toàn. Nguồn lưu trữ không làm mất nguồn gốc không tin cậy của nội dung. Nếu một nội dung được tạo bởi người dùng hoặc hệ thống bên ngoài, phải áp dụng chính sách ở mỗi ranh giới nơi nó được diễn giải thành HTML.

## 6. Ví dụ: văn bản thuần và rich text

### 6.1. Văn bản thuần

Với bình luận không cho phép HTML, dùng DOM API an toàn:

```ts
const commentNode = document.createElement('p');
commentNode.textContent = untrustedComment;
commentsContainer.append(commentNode);
```

`textContent` tạo text node, vì vậy chuỗi giống markup không được parse thành phần tử. Trong server-side template, giữ auto-escaping bật và không dùng cú pháp “raw HTML” cho dữ liệu chưa tin cậy.

### 6.2. Rich text có giới hạn

Với nội dung cho phép một số thẻ, dùng sanitizer theo allowlist rồi mới gắn vào HTML fragment sink:

```ts
const cleanFragment = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});

articleBody.innerHTML = cleanFragment;
```

Chính sách thực tế còn cần kiểm tra scheme URL, giới hạn kích thước, cập nhật sanitizer và kiểm thử parser. Đoạn code không cấp quyền cho HTML nhúng, event handler, CSS hoặc nội dung SVG/MathML.

### 6.3. Liên kết được tạo từ dữ liệu

Nếu giao diện chỉ cần tạo một liên kết từ một URL, không cần nhận HTML. Parse URL, kiểm tra scheme/host theo yêu cầu, sau đó gán qua DOM API:

```ts
function createSafeLink(rawUrl: string, label: string): HTMLAnchorElement {
  const url = new URL(rawUrl, window.location.origin);
  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('unsupported URL scheme');
  }

  const link = document.createElement('a');
  link.href = url.href;
  link.textContent = label;
  return link;
}
```

Ví dụ cho phép URL tuyệt đối và tương đối theo base origin hiện tại, chỉ chấp nhận HTTP/HTTPS và dùng text cho nhãn. Nếu nghiệp vụ chỉ cho phép một tập host, cần kiểm tra `url.hostname` theo allowlist. Với ứng dụng server gọi URL thay mặt người dùng, phải bổ sung kiểm soát SSRF như DNS/IP policy, redirect và egress; kiểm tra scheme ở trình duyệt không giải quyết SSRF phía server.

## 7. Các lớp phòng vệ bổ sung

HTML sanitization là một kiểm soát quan trọng khi cho phép rich HTML, nhưng cần kết hợp với thiết kế ứng dụng an toàn:

- **Template auto-escaping:** mặc định encode dữ liệu văn bản; chỉ dùng raw HTML cho kết quả sanitizer tại sink đã xác định.
- **Content Security Policy (CSP):** giới hạn nguồn script, object, frame và các tài nguyên; tránh `unsafe-inline` nếu có thể. CSP là lớp phòng vệ bổ sung, không sửa HTML độc hại đã được lưu hoặc thay thế sanitizer.
- **Trusted Types:** trên trình duyệt hỗ trợ, có thể yêu cầu giá trị TrustedHTML cho các sink như `innerHTML`, giảm khả năng gán chuỗi tùy ý. Trusted Types không tự làm sạch dữ liệu; policy tạo TrustedHTML phải gọi sanitizer đáng tin cậy.
- **Cách ly nội dung:** nếu cho phép nội dung nhúng hoặc HTML phức tạp, cân nhắc phục vụ từ origin riêng với quyền và cookie tách biệt.
- **Cập nhật thư viện:** theo dõi bản vá sanitizer và parser; kiểm thử regression khi nâng cấp.
- **Giới hạn tài nguyên:** giới hạn kích thước HTML, độ sâu lồng nhau và thời gian xử lý để giảm nguy cơ từ input lớn hoặc cấu trúc gây tốn tài nguyên.

Không dùng CSP, Trusted Types hoặc việc lưu dữ liệu trong database như lý do để bỏ sanitizer. Mỗi lớp giải quyết một phần rủi ro khác nhau.

## 8. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Encode toàn bộ rich HTML rồi kỳ vọng thẻ vẫn hoạt động | Markup hiển thị như văn bản; yêu cầu định dạng không được đáp ứng | Dùng sanitizer allowlist nếu cần giữ markup |
| Đưa HTML thô vào `innerHTML` | Có thể thực thi script hoặc event handler và tạo XSS | Dùng `textContent` hoặc sanitize bằng thư viện phù hợp |
| Xóa riêng thẻ `script` bằng regex | Bỏ sót event handler, URL nguy hiểm, markup lỗi và parser edge case | Dùng HTML parser và sanitizer được duy trì |
| Allowlist mọi thuộc tính | Cho phép `on*`, `style` hoặc thuộc tính nguy hiểm khác | Allowlist thuộc tính tối thiểu theo từng phần tử |
| Chỉ kiểm tra URL bằng chuỗi con | Bỏ sót scheme được viết theo dạng mã hóa hoặc cú pháp khác | Dùng URL parser và allowlist scheme/host |
| Sanitize xong rồi nối thêm HTML | Tạo lại cấu trúc chưa được kiểm tra | Thay đổi bằng DOM API an toàn rồi sanitize kết quả cuối |
| Tin nội dung lấy từ database/CMS | Nội dung do người dùng tạo vẫn có thể chứa markup độc hại | Áp dụng policy ở ranh giới render HTML |
| Dùng kết quả sanitizer trong JavaScript hoặc attribute | Sai ngữ cảnh, có thể tạo injection | Chỉ dùng kết quả cho HTML fragment sink; encode theo ngữ cảnh khác |

## 9. Kiểm thử sanitizer và HTML sink

Kiểm thử phải xác minh cấu trúc kết quả, không chỉ tìm chuỗi `script` trong output. Cần có bộ test đại diện cho:

1. Thẻ và thuộc tính được phép: đoạn văn, nhấn mạnh, danh sách và liên kết hợp lệ vẫn hiển thị đúng.
2. Thẻ bị cấm: script, iframe, object, embed, form, style và phần tử không nằm trong allowlist bị loại bỏ hoặc xử lý theo policy.
3. Event handler: mọi thuộc tính `on...` bị loại bỏ.
4. URL nguy hiểm: scheme thực thi, URL lỗi, URL có ký tự điều khiển hoặc cách mã hóa khác thường không được giữ lại.
5. HTML malformed: tag lồng nhau sai, comment, entity, thuộc tính trùng và các trường hợp parser sửa cấu trúc.
6. Namespace và nội dung nhúng: SVG, MathML, template hoặc thành phần không được phép không thể tạo ra markup hoạt động.
7. Mutation XSS: output sau sanitize được parse lại trong browser không làm xuất hiện phần tử hoặc thuộc tính ngoài policy.
8. Giới hạn tài nguyên: input quá lớn, lồng sâu hoặc có nhiều node bị từ chối hoặc xử lý trong giới hạn.
9. Regression: khi nâng cấp sanitizer, chạy lại payload test và xác minh hành vi allowlist không bị nới ngoài ý muốn.
10. Từng sink: kiểm tra văn bản thuần qua `textContent`, rich HTML qua sanitizer và các giá trị JavaScript/URL/JSON qua cơ chế đúng ngữ cảnh.

Đánh giá sanitizer bằng thư viện và test suite chính thức của dự án; không tự xây dựng một danh sách payload nhỏ rồi coi đó là bằng chứng đầy đủ. Theo dõi advisory bảo mật và cập nhật thư viện khi có bản vá.

## 10. Checklist áp dụng

- [ ] Xác định rõ trường nào là văn bản thuần và trường nào được phép chứa HTML.
- [ ] Với văn bản thuần, dùng `textContent` hoặc template auto-escaping.
- [ ] Với rich HTML, dùng sanitizer có parser và allowlist phần tử, thuộc tính, URL rõ ràng.
- [ ] Không dùng regex hoặc thao tác xóa thẻ đơn giản để sanitize HTML.
- [ ] Loại event handler, phần tử nhúng không cần thiết, CSS tùy ý và namespace nguy hiểm nếu không có nhu cầu.
- [ ] Kiểm tra URL bằng parser và allowlist scheme/host theo mục đích.
- [ ] Chỉ đưa kết quả sanitizer vào HTML fragment sink; không tái sử dụng trong JavaScript, CSS, URL, SQL hoặc log.
- [ ] Không decode, nối hoặc sửa chuỗi sau sanitization theo cách có thể tạo lại markup.
- [ ] Dùng CSP và Trusted Types như lớp phòng vệ bổ sung; policy Trusted Types phải dựa trên sanitizer đáng tin cậy.
- [ ] Giới hạn kích thước và độ phức tạp HTML; cập nhật thư viện sanitizer.
- [ ] Kiểm thử malformed HTML, URL nguy hiểm, event handler, mutation XSS và mọi output sink.
- [ ] Nội dung raw từ database, CMS hoặc service khác vẫn được coi là không tin cậy khi render.

Output encoding bảo vệ dữ liệu trong ngữ cảnh cụ thể bằng cách ngăn parser diễn giải nó thành cú pháp hoạt động. Khi sản phẩm cần giữ lại một phần markup, nhiệm vụ là chọn lọc cấu trúc HTML được phép; vì vậy phải sanitize bằng parser và allowlist phù hợp trước khi đưa kết quả vào HTML fragment sink. Dùng đúng cơ chế cho đúng mục tiêu giúp ứng dụng vừa hỗ trợ rich text vừa kiểm soát XSS và các hành vi HTML ngoài dự kiến.
