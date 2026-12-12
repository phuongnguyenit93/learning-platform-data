# Sanitize URL, style, attribute và embedded content

HTML sanitizer không chỉ quyết định thẻ nào được giữ lại. Một thẻ có thể vô hại về tên nhưng vẫn nguy hiểm qua URL, CSS, thuộc tính hoặc nội dung nhúng. Ví dụ, thẻ liên kết có thể mang scheme không được phép; thuộc tính `style` có thể tải tài nguyên ngoài; `iframe` có thể mở một origin khác; `srcdoc` lại chứa một tài liệu HTML lồng bên trong.

Vì vậy, khi sản phẩm cho phép người dùng nhập rich HTML, chính sách sanitizer phải kiểm soát đồng thời cấu trúc HTML và các giá trị có ngữ nghĩa riêng. Mỗi context cần allowlist phù hợp, parser đúng định dạng và kiểm tra bổ sung theo mục đích sử dụng. Nếu chức năng chỉ cần văn bản, hãy dùng `textContent` hoặc template auto-escaping thay vì nhận HTML.

Bài học này thuộc phạm vi kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Mục tiêu là hiểu cách xử lý URL, style, attribute và embedded content trong HTML fragment để giảm XSS, điều hướng độc hại, tải tài nguyên ngoài ý muốn và rò rỉ dữ liệu.

## 1. Vì sao sanitizer phải kiểm soát cả giá trị thuộc tính?

HTML parser xử lý cấu trúc thẻ, thuộc tính và nội dung. Sau đó, trình duyệt hoặc thành phần khác có thể diễn giải một số giá trị theo grammar riêng:

| Vị trí | Cách được diễn giải | Rủi ro điển hình |
|---|---|---|
| `a[href]`, `area[href]` | URL điều hướng | Scheme nguy hiểm, host giả mạo, open redirect |
| `img[src]`, `video[src]`, `source[src]` | URL tải tài nguyên | Tải nội dung ngoài, theo dõi người dùng, nội dung chủ động |
| `srcset` | Danh sách URL kèm descriptor | Một ứng viên URL không an toàn bị bỏ sót |
| `style` và `<style>` | CSS parser | CSS injection, tải tài nguyên qua `url()`, `@import` |
| `iframe[src]` | URL tài liệu nhúng | Nhúng origin không tin cậy, phishing, quyền truy cập quá rộng |
| `iframe[srcdoc]` | HTML document lồng nhau | Một context HTML mới bên trong trang |
| `form[action]`, `button[formaction]` | URL nhận dữ liệu form | Gửi dữ liệu đến endpoint ngoài ý muốn |
| `object[data]`, `embed[src]` | Tài nguyên nhúng theo định dạng riêng | Tải nội dung chủ động hoặc parser phức tạp |
| `on*` event attributes | JavaScript handler | Thực thi mã khi sự kiện xảy ra |

Allowlist tên thẻ thôi là chưa đủ. Nếu sanitizer cho phép `a` nhưng không kiểm tra `href`, hoặc cho phép `div` và giữ `style`, dữ liệu vẫn có thể thay đổi hành vi trang.

Một nguyên tắc thực tế là chỉ giữ những phần tử và thuộc tính mà chức năng thật sự cần. Sau đó xác thực giá trị theo ngữ nghĩa của từng thuộc tính. Các thuộc tính không có nhu cầu rõ ràng nên bị loại bỏ mặc định.

## 2. Sanitize URL trong thuộc tính HTML

### Phân biệt HTML attribute encoding và URL validation

HTML attribute encoding giữ dữ liệu bên trong ranh giới thuộc tính. Nó không quyết định URL có được phép hay không. Ví dụ, một giá trị `href` có thể được encode đúng cho HTML nhưng vẫn dùng scheme không phù hợp với chức năng.

Khi xử lý URL, hãy:

1. Parse bằng URL parser chuẩn, không tự tách chuỗi bằng regex.
2. Resolve URL tương đối bằng base origin đáng tin cậy do ứng dụng cấu hình.
3. Allowlist scheme theo chức năng; với liên kết web thường chỉ cần `https:`.
4. Allowlist origin/hostname và port nếu chỉ cho phép một nhóm đích.
5. Từ chối userinfo nếu không có nhu cầu xác thực nhúng.
6. Canonicalize và kiểm tra URL sau parse; không decode lặp.
7. Encode/serialize đúng HTML attribute khi xuất.

Không dùng kiểm tra kiểu `startsWith('https://trusted.example')` hoặc `includes('trusted.example')`. Những cách đó có thể chấp nhận hostname giả mạo hoặc URL có userinfo khiến phần hostname bị hiểu nhầm.

### Chính sách URL theo thuộc tính

Không phải mọi URL attribute có cùng mục đích:

- `href` thường là điều hướng. Có thể cho phép HTTPS và, nếu chức năng cần, `mailto:` hoặc `tel:` theo một nhánh kiểm tra riêng.
- `src` tải tài nguyên. Hãy giới hạn origin theo loại tài nguyên, ví dụ chỉ ảnh từ CDN được duyệt.
- `action` và `formaction` quyết định nơi gửi dữ liệu form; thường nên loại bỏ khỏi HTML do người dùng cung cấp.
- `poster`, `cite`, `data` và `xlink:href` có ngữ nghĩa riêng; chỉ giữ khi có yêu cầu và chính sách cụ thể.
- `srcset` chứa nhiều URL và descriptor; cần parser hiểu đúng cú pháp `srcset`, không kiểm tra cả chuỗi như một URL đơn.

Từ chối `javascript:` và các scheme không cần thiết. Không cho phép `data:` một cách tổng quát. Nếu sản phẩm cần data URL cho ảnh, chỉ cho phép MIME type cụ thể, giới hạn kích thước và cân nhắc decode rồi encode lại ảnh ở server; tránh SVG hoặc nội dung có thể chứa markup chủ động.

### Ví dụ kiểm tra URL cho liên kết

~~~js
const APP_BASE = new URL('https://app.example.com/');
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://docs.example.com'
]);

function sanitizeLinkHref(rawValue) {
  let target;
  try {
    target = new URL(rawValue, APP_BASE);
  } catch {
    return null;
  }

  if (target.protocol !== 'https:') return null;
  if (target.username !== '' || target.password !== '') return null;
  if (!allowedOrigins.has(target.origin)) return null;

  return target.href;
}
~~~

Ví dụ này chỉ phù hợp với liên kết HTTPS đến hai origin đã cấu hình. Nếu cần `mailto:` hoặc `tel:`, hãy kiểm tra chúng bằng chính sách riêng; đừng nới toàn bộ allowlist chỉ để hỗ trợ một trường hợp. Với ảnh hoặc media, dùng danh sách origin riêng cho `src` và kiểm soát kiểu tài nguyên.

Nếu liên kết mở tab mới, hãy đặt `target` và `rel` bằng code do ứng dụng kiểm soát. Không cần cho người dùng tự quyết định thuộc tính này trong rich HTML.

## 3. Sanitize style và CSS

CSS là một ngôn ngữ riêng, có parser, cú pháp và khả năng tham chiếu tài nguyên. Không coi `style` là văn bản HTML bình thường. Giá trị CSS có thể chứa hàm, URL, custom property, at-rule hoặc cấu trúc lồng nhau.

### Lựa chọn ưu tiên: không nhận CSS tùy ý

Nếu người dùng chỉ cần chọn màu, cỡ chữ hoặc kiểu hiển thị, hãy cung cấp các lựa chọn hữu hạn rồi ánh xạ sang class CSS do ứng dụng định nghĩa:

~~~js
const styleClasses = new Map([
  ['info', 'notice--info'],
  ['warning', 'notice--warning'],
  ['success', 'notice--success']
]);

const className = styleClasses.get(input.variant);
if (!className) throw new Error('Unsupported display variant');

notice.classList.add(className);
~~~

Cách này không đưa CSS do người dùng viết vào trang. Nếu cần màu tùy chỉnh, ưu tiên palette token hoặc allowlist giá trị màu đã định nghĩa:

~~~js
const colors = new Map([
  ['blue', '#1d4ed8'],
  ['green', '#15803d'],
  ['amber', '#b45309']
]);

const color = colors.get(input.colorName);
if (!color) throw new Error('Unsupported color');
notice.style.color = color;
~~~

Chỉ gán vào property cố định bằng giá trị đã kiểm tra. Không ghép chuỗi người dùng vào thuộc tính `style`, không đặt raw CSS vào `style.cssText`, và không tạo thẻ `<style>` từ input.

### Khi thật sự cần rich CSS

Nếu sản phẩm cho phép người dùng định dạng nội dung bằng CSS, dùng CSS parser/sanitizer được duy trì và một chính sách allowlist rõ ràng. Chính sách cần:

- Chỉ cho phép các property thực sự cần, ví dụ một số thuộc tính màu hoặc căn lề.
- Kiểm tra value theo grammar của từng property, không chỉ kiểm tra chuỗi có chứa từ khóa nguy hiểm.
- Từ chối `@import`, các at-rule không cần thiết và các cơ chế tải tài nguyên ngoài.
- Từ chối `url()` trừ khi có yêu cầu rõ và URL được kiểm tra bằng chính sách riêng.
- Không cho phép `expression()`, `behavior`, `-moz-binding` hoặc cú pháp cũ/đặc thù trình duyệt.
- Kiểm soát custom property (`--name`) và `var()` để không tạo đường vòng qua giá trị chưa kiểm tra.
- Giới hạn độ dài, số declaration và độ phức tạp của stylesheet.

Không dùng regex để lọc CSS. Parser phải hiểu comment, escape, hàm, chuỗi và dấu phân cách theo grammar CSS. CSS có thể được diễn giải khác nhau theo trình duyệt và phiên bản; cần kiểm thử trên môi trường hỗ trợ thực tế.

`CSS.escape()` chỉ escape một chuỗi dùng trong vị trí identifier, chẳng hạn selector. Nó không phải CSS sanitizer và không làm một declaration hoặc stylesheet tùy ý trở nên an toàn.

### Thuộc tính `style` và thẻ `<style>`

Đối với rich HTML, chính sách an toàn mặc định thường loại bỏ cả thuộc tính `style` lẫn thẻ `<style>`. Nếu chỉ cho phép một vài style inline, hãy parse và kiểm tra từng declaration theo property/value allowlist trước khi giữ lại. Không chuyển nguyên chuỗi style từ người dùng vào DOM.

CSP `style-src` có thể hạn chế nguồn stylesheet, nhưng không thay thế việc kiểm tra CSS. CSP cũng có các khác biệt về inline style và trình duyệt; cần thiết kế theo chính sách triển khai thay vì coi nó là sanitizer.

## 4. Sanitize HTML attributes theo từng phần tử

Một sanitizer nên có allowlist thuộc tính theo phần tử hoặc một chính sách tương đương. Allowlist toàn cục quá rộng có thể giữ thuộc tính không phù hợp với thẻ hoặc vô tình mở một context mới.

Ví dụ về chính sách:

| Phần tử | Thuộc tính có thể cân nhắc | Kiểm soát giá trị |
|---|---|---|
| `a` | `href`, `title` | URL allowlist; title là text có giới hạn |
| `img` | `src`, `alt`, `width`, `height` | Origin ảnh được duyệt; alt là text; kích thước là số nguyên trong khoảng |
| `td`, `th` | `colspan`, `rowspan` | Số nguyên dương với giới hạn nhỏ |
| `ol` | `start` | Số nguyên trong miền hợp lệ |
| `blockquote` | Có thể không cần thuộc tính | Nội dung text/HTML fragment đã sanitize |

Các thuộc tính thường nên loại bỏ khỏi nội dung người dùng:

- Tất cả event handler có tên bắt đầu bằng `on`, ví dụ `onclick`, `onload`, `onerror`.
- `srcdoc`, vì nó chứa một tài liệu HTML lồng bên trong.
- `style` và các thuộc tính URL chưa có chính sách như `formaction`, `action`, `xlink:href`.
- `target`, `ping`, `download` hoặc thuộc tính có hành vi điều hướng/tải xuống nếu chức năng không cần.
- `id` và `name` nếu không có nhu cầu, vì chúng có thể gây DOM clobbering hoặc va chạm với tên toàn cục trong trang.
- `data-*` nếu ứng dụng không cần; dữ liệu này có thể bị JavaScript phía client đọc và sử dụng ở sink khác.

Không phải mọi thuộc tính ngoài danh sách trên đều luôn nguy hiểm. Quyết định phải dựa trên element, browser behavior và nhu cầu sản phẩm. Tuy nhiên, allowlist thường dễ review và ít bỏ sót hơn việc cố duy trì một blacklist thuộc tính.

Giá trị của thuộc tính cũng cần validation. `width` và `height` nên là số nguyên trong giới hạn; `class` nên là danh sách class do ứng dụng định nghĩa; `href` và `src` phải qua URL policy; `alt` và `title` nên được hiển thị như văn bản.

## 5. Embedded content: iframe, object, embed và nội dung lồng nhau

Embedded content mở thêm một tài liệu hoặc một bộ xử lý định dạng bên trong trang. Một thẻ `iframe` có thể tải website khác; `object` và `embed` có thể tải định dạng phức tạp; SVG có thể chứa liên kết và cấu trúc chủ động; `srcdoc` tạo một HTML document ngay trong thuộc tính.

Nếu rich text không cần nhúng nội dung, hãy loại bỏ `iframe`, `object`, `embed`, `applet`, `portal`, SVG và MathML theo chính sách. Đừng cho phép chỉ vì chúng là thẻ HTML hợp lệ.

### Khi cần iframe từ nhà cung cấp được duyệt

Nếu sản phẩm cần video hoặc bản đồ nhúng, chỉ cho phép provider và URL format cụ thể. Kiểm tra scheme HTTPS, hostname chính xác, port, path và query cần thiết. Không cho phép URL tùy ý hoặc wildcard domain rộng.

Thiết lập iframe do ứng dụng kiểm soát:

- Dùng `sandbox` với tập quyền tối thiểu cần thiết.
- Chỉ thêm token `allow-scripts`, `allow-forms`, `allow-popups` hoặc `allow-same-origin` khi có lý do và đã đánh giá tác động.
- Tránh kết hợp `allow-scripts` và `allow-same-origin` cho nội dung cùng origin với trang cha, vì sandbox có thể mất phần lớn tác dụng.
- Dùng `allow` để giới hạn camera, microphone, geolocation và các quyền thiết bị.
- Đặt `referrerpolicy` phù hợp, thường là `strict-origin-when-cross-origin` hoặc nghiêm ngặt hơn theo yêu cầu.
- Không để người dùng tự đặt `srcdoc`, `name`, `allow` hoặc token sandbox tùy ý.

Ví dụ tạo iframe từ cấu hình provider đã duyệt:

~~~js
const providerOrigins = new Set([
  'https://video.example.com'
]);

function createApprovedEmbed(rawUrl) {
  const target = new URL(rawUrl);
  if (target.protocol !== 'https:' || !providerOrigins.has(target.origin)) {
    throw new Error('Embed provider is not allowed');
  }

  const frame = document.createElement('iframe');
  frame.src = target.href;
  frame.title = 'Embedded video';
  frame.loading = 'lazy';
  frame.referrerPolicy = 'strict-origin-when-cross-origin';
  frame.sandbox = 'allow-scripts allow-presentation';
  frame.allow = 'fullscreen';
  return frame;
}
~~~

Ví dụ này chỉ minh họa cấu trúc; token sandbox và quyền `allow` phải được điều chỉnh theo chức năng của provider. Một số dịch vụ cần origin hoặc quyền bổ sung; hãy đánh giá riêng, không nới sandbox cho mọi iframe.

### `srcdoc` là HTML lồng nhau

`iframe[srcdoc]` chứa HTML được parse thành một document mới. Nếu cho phép thuộc tính này, sanitizer phải xử lý nội dung bên trong bằng chính sách HTML độc lập và iframe vẫn cần sandbox. Cách đơn giản, an toàn hơn là loại bỏ `srcdoc` khỏi rich HTML và để ứng dụng tạo iframe từ URL provider đã duyệt.

### Media và tài nguyên nhúng

Với `video`, `audio`, `source`, `track` hoặc `img`, kiểm tra URL nguồn theo chính sách riêng cho từng loại. `srcset` phải được parse thành từng candidate URL và descriptor; không áp dụng một URL parser lên cả chuỗi. Nếu không cần tải tài nguyên từ người dùng, chỉ cho phép ảnh đã được upload, quét/giải mã và phục vụ từ origin hoặc CDN của ứng dụng.

Không cho phép `object` hoặc `embed` mặc định. Nếu ứng dụng phải hiển thị PDF hoặc tài liệu, ưu tiên viewer cô lập hoặc dịch vụ chuyển đổi an toàn, giới hạn tài nguyên và quyền truy cập. Không phục vụ file chủ động từ cùng origin có cookie/quyền của ứng dụng nếu có thể tránh.

## 6. SVG, MathML và data URL cần chính sách riêng

SVG là XML-based vector format nhưng khi được nhúng inline vào HTML, trình duyệt có thể diễn giải element, attribute, link và các tính năng liên quan. MathML cũng có grammar và cách tích hợp với HTML parser riêng. Nếu sản phẩm không cần các định dạng này, loại bỏ chúng khỏi rich HTML allowlist.

Nếu phải hỗ trợ SVG, dùng sanitizer có hỗ trợ SVG được kiểm chứng, allowlist phần tử/thuộc tính tối thiểu, loại bỏ event handler và external reference, đồng thời cân nhắc rasterize thành ảnh ở server. Không coi SVG là một ảnh raster vô hại.

Data URL có thể chứa nhiều loại nội dung. Không cho phép `data:` chung chung trong `href` hoặc `src`. Nếu chỉ cần ảnh inline, giới hạn MIME type cụ thể, kích thước byte, kích thước pixel và quy trình decode/re-encode. Từ chối SVG data URL trừ khi có chính sách riêng.

Blob URL thường gắn với context và vòng đời của trang tạo ra nó. Không coi mọi `blob:` URL do người dùng gửi là đáng tin; chỉ dùng blob URL do ứng dụng tạo từ nội dung đã kiểm tra.

## 7. Ví dụ sanitizer HTML với chính sách hẹp

Ví dụ sau dùng DOMPurify để chỉ giữ một tập HTML định dạng cơ bản và liên kết HTTPS đến origin đã duyệt. Chính sách loại bỏ style, embedded content và các thuộc tính không cần thiết:

~~~js
import DOMPurify from 'dompurify';

const baseUrl = new URL('https://app.example.com/');
const allowedLinkOrigins = new Set([
  'https://app.example.com',
  'https://docs.example.com'
]);

DOMPurify.addHook('uponSanitizeAttribute', (node, data) => {
  if (data.attrName.toLowerCase() !== 'href') return;
  if (node.nodeName.toLowerCase() !== 'a') {
    data.keepAttr = false;
    return;
  }

  try {
    const target = new URL(data.attrValue, baseUrl);
    if (target.protocol !== 'https:' ||
        !allowedLinkOrigins.has(target.origin) ||
        target.username !== '' || target.password !== '') {
      data.keepAttr = false;
      return;
    }
    data.attrValue = target.href;
  } catch {
    data.keepAttr = false;
  }
});

const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li',
    'blockquote', 'code', 'pre', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed', 'svg', 'math'],
  FORBID_ATTR: [
    'style', 'srcdoc', 'srcset', 'formaction', 'action',
    'target', 'id', 'name'
  ],
  ALLOW_DATA_ATTR: false
});

richTextContainer.innerHTML = cleanHtml;
~~~

Đây là ví dụ chính sách hẹp, không phải cấu hình phù hợp cho mọi sản phẩm. Hook được đăng ký trên instance DOMPurify mà ứng dụng sử dụng; trong môi trường có nhiều chính sách, hãy cô lập instance và hook để tránh chính sách của chức năng này ảnh hưởng chức năng khác. Chỉ cho phép các origin cần thiết và giữ allowlist trong cấu hình do ứng dụng quản lý.

Ví dụ không cho phép `target` từ người dùng. Nếu muốn mở link ngoài ở tab mới, hãy duyệt URL trước rồi đặt `target` và `rel="noopener noreferrer"` bằng code của ứng dụng. Nếu cần hỗ trợ `mailto:` hoặc URL ảnh, hãy mở rộng policy theo từng thuộc tính và kiểm thử riêng, không nới một regex URI chung.

Kết quả `cleanHtml` chỉ được dùng như HTML fragment tại `richTextContainer`. Không dùng chuỗi này trong JavaScript, CSS, URL, SQL hoặc shell. Nếu cùng dữ liệu cần hiển thị như text ở một nơi khác, dùng `textContent` hoặc output encoding phù hợp.

## 8. Không nhầm sanitizer với output encoding

Sanitizer loại bỏ hoặc biến đổi cấu trúc HTML không được phép theo chính sách. Output encoding giữ một giá trị ở vai trò dữ liệu trong context đầu ra. Hai kỹ thuật có mục tiêu khác nhau:

| Nhu cầu | Kiểm soát phù hợp |
|---|---|
| Hiển thị tên hoặc bình luận dạng text | `textContent` hoặc HTML text auto-escaping |
| Cho phép một tập HTML rich text | HTML parser-based sanitizer với allowlist |
| Đưa URL vào `href` | URL parsing/allowlist, sau đó HTML attribute handling |
| Đưa giá trị vào CSS | Tránh CSS tùy ý; dùng class/token cố định hoặc CSS parser/sanitizer |
| Nhúng iframe | Provider origin allowlist, sandbox, permission policy và CSP |
| Đưa dữ liệu vào JavaScript/JSON | Serializer cho đúng context; ưu tiên endpoint JSON riêng |

HTML đã sanitize không tự động an toàn trong thuộc tính HTML, script, CSS hoặc URL. Tương tự, HTML attribute encoding không kiểm tra scheme URL; CSS escaping không xác nhận CSS property được phép; URL encoding không làm HTML fragment an toàn.

Không sanitize một lần rồi tái sử dụng kết quả cho mọi sink. Giữ dữ liệu gốc theo ngữ nghĩa, áp dụng policy phù hợp ở điểm sử dụng và tránh các bước decode làm thay đổi giá trị sau khi kiểm tra.

## 9. Defense in depth

Sanitizer là một lớp trong kiến trúc bảo vệ. Có thể bổ sung:

- **CSP:** dùng `object-src 'none'`, giới hạn `frame-src`, `img-src`, `media-src` và `style-src` theo nguồn cần thiết. CSP giảm phạm vi tải tài nguyên nhưng không thay thế sanitizer.
- **Trusted Types:** trên trình duyệt hỗ trợ, yêu cầu một số DOM HTML sinks nhận dữ liệu qua policy đã định nghĩa, giúp phát hiện việc gán chuỗi tùy ý.
- **Iframe sandbox:** giới hạn script, form, popup và quyền truy cập của tài liệu nhúng.
- **Permissions Policy:** giới hạn camera, microphone, geolocation và các capability khác cho frame.
- **Origin isolation:** phục vụ nội dung người dùng có thể chủ động từ origin riêng, không chia sẻ cookie/quyền với ứng dụng chính.
- **Dependency updates:** cập nhật sanitizer, CSS parser, framework và browser support; theo dõi thông báo bảo mật của thư viện.

`frame-src` kiểm soát nguồn mà trang được phép tải vào frame; `frame-ancestors` kiểm soát những trang nào được phép nhúng chính trang của ứng dụng. Hai directive có mục đích khác nhau. Không dựa vào một directive CSP để thay thế allowlist URL trong sanitizer.

## 10. Kiểm thử chính sách sanitizer

Kiểm thử phải xác nhận cả phần tử/thuộc tính được giữ và nội dung bị loại bỏ. Đừng chỉ kiểm tra chuỗi output có chứa một từ khóa hay không; hãy parse kết quả và kiểm tra DOM tree cùng các giá trị thuộc tính.

Các nhóm test nên có:

- URL: scheme không được phép, userinfo, hostname giả, port khác, protocol-relative URL, URL tương đối và ký tự percent-encoded.
- Attribute: mọi `on*`, `srcdoc`, `style`, `formaction`, `action`, `xlink:href`, `target`, `id`, `name` và `data-*` không được phép.
- CSS: `url()`, `@import`, at-rule, custom property, `var()`, escape, comment và declaration quá dài.
- Embedded content: iframe ngoài allowlist, iframe thiếu sandbox, `srcdoc`, object/embed, SVG, MathML và media source ngoài allowlist.
- `srcset`: nhiều candidate, URL có dấu phẩy/descriptor và một candidate không an toàn giữa các candidate hợp lệ.
- Parser edge cases: entity, markup sai cấu trúc, namespace, thẻ lồng nhau và ký tự Unicode.
- Regression: dữ liệu đã lưu, cache, dashboard và trang quản trị dùng cùng policy.

Sau sanitize, kiểm tra DOM kết quả: không còn event handler, URL phải đúng origin/scheme, không còn style hoặc embedded content ngoài chính sách, và chỉ có các thẻ/thuộc tính được duyệt. Khi nâng cấp sanitizer hoặc browser engine, chạy lại bộ test này.

## 11. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Chỉ allowlist tên thẻ | Thuộc tính URL/style vẫn có thể thay đổi hành vi | Allowlist cả thuộc tính và giá trị theo phần tử |
| HTML-escape rồi cho rằng `href` an toàn | Scheme/host vẫn có thể không được phép | Parse URL và kiểm tra policy trước khi xuất |
| Giữ mọi `style` vì đã sanitize HTML | CSS là grammar riêng, có thể tải tài nguyên | Loại bỏ style hoặc dùng CSS parser với property/value allowlist |
| Dùng regex xóa `url()` hoặc `javascript:` | Bỏ sót escape, comment và cú pháp parser | Dùng parser chuyên dụng và policy theo context |
| Cho phép `srcdoc` mà không xử lý nội dung | Tạo HTML document lồng nhau không được kiểm soát | Loại bỏ hoặc sanitize riêng và sandbox |
| Cho phép mọi iframe | Nhúng origin và quyền ngoài dự kiến | Provider allowlist, sandbox và Permissions Policy |
| Cho phép `data:` chung chung | Có thể nhúng định dạng ngoài ý muốn | Từ chối mặc định; chỉ cho loại ảnh cụ thể nếu cần |
| Cho phép mọi `data-*`, `id`, `name` | Tạo hành vi phía client hoặc DOM clobbering | Chỉ giữ thuộc tính cần thiết và chuẩn hóa namespace/id |
| Dùng kết quả sanitizer ở mọi context | HTML fragment không an toàn cho JS/CSS/URL | Chỉ dùng tại HTML fragment sink đã định nghĩa |

## 12. Checklist triển khai

- [ ] Xác định rich HTML có thật sự cần thiết; ưu tiên text API nếu không cần markup.
- [ ] Allowlist thẻ và thuộc tính theo phần tử; mặc định loại bỏ `on*`, `style`, `srcdoc` và thuộc tính không cần.
- [ ] Parse URL bằng thư viện chuẩn; allowlist scheme, origin/host và port theo từng thuộc tính.
- [ ] Xử lý riêng `href`, `src`, `srcset`, `action`, `formaction`, `poster`, `data` và `xlink:href`.
- [ ] Từ chối `data:` và scheme khác theo mặc định; chỉ mở ngoại lệ cho loại tài nguyên cụ thể.
- [ ] Không nhận CSS tùy ý; dùng class/token do ứng dụng kiểm soát hoặc CSS parser/sanitizer với allowlist.
- [ ] Kiểm soát property/value, `url()`, `@import`, custom property và giới hạn độ phức tạp CSS.
- [ ] Loại bỏ embedded content nếu không cần; nếu cần iframe, allowlist provider và cấu hình sandbox/quyền tối thiểu.
- [ ] Loại bỏ `srcdoc` hoặc sanitize nội dung lồng nhau theo policy riêng.
- [ ] Cân nhắc loại bỏ SVG/MathML; nếu cần, dùng sanitizer chuyên dụng và kiểm thử riêng.
- [ ] Chỉ đưa kết quả sanitizer vào HTML fragment sink; không dùng lại cho JS, CSS, URL hoặc SQL.
- [ ] Bổ sung CSP, Trusted Types, Permissions Policy và origin isolation theo kiến trúc.
- [ ] Kiểm thử URL, style, attribute, srcset, iframe, SVG, markup lỗi và regression sau nâng cấp thư viện.
- [ ] Log quyết định policy mà không ghi toàn bộ nội dung nhạy cảm của người dùng.

Sanitize URL, style, attribute và embedded content đòi hỏi kiểm soát riêng cho từng grammar mà trình duyệt sẽ diễn giải. Hãy giữ allowlist nhỏ, parse và xác thực giá trị theo mục đích, loại bỏ nội dung nhúng không cần thiết và dùng DOM API để tạo phần tử đặc biệt. Kết quả sanitizer chỉ phù hợp với HTML fragment context đã định nghĩa; mọi lần chuyển sang URL, CSS, JavaScript hoặc định dạng khác đều cần kiểm soát tương ứng.
