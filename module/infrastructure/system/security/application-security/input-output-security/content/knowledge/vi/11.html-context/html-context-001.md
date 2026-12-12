# HTML body text và entity encoding

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, output encoding phải khớp với ngữ cảnh mà dữ liệu được đưa vào. Khi hiển thị dữ liệu không tin cậy như văn bản bên trong phần thân HTML (HTML body text node), ứng dụng cần bảo đảm trình phân tích HTML xem dữ liệu đó là ký tự văn bản, không phải cú pháp markup. HTML entity encoding (mã hóa tham chiếu ký tự HTML) là một cách thực hiện điều này khi tạo HTML dạng chuỗi. Nếu ứng dụng tạo DOM trực tiếp, API như `textContent` hoặc `createTextNode` thường là lựa chọn đơn giản và an toàn hơn.

HTML body text là ngữ cảnh cụ thể: nội dung nằm giữa các thẻ HTML thông thường, ví dụ `<p>...</p>` hoặc `<div>...</div>`. Quy tắc của nó khác với HTML attribute, JavaScript, CSS và URL. Một hàm encode phù hợp cho text node không tự động an toàn khi dùng trong `href`, `onclick`, `<script>` hoặc CSS. Cần xác định sink cuối cùng trước khi chọn encoder.

## 1. HTML parser phân biệt markup và text như thế nào

Trình duyệt không hiển thị HTML source nguyên xi. Nó chạy HTML parser để chuyển source thành cây DOM. Trong body text context, một số ký tự có ý nghĩa cú pháp:

- Dấu nhỏ hơn `<` bắt đầu một tag hoặc markup construct.
- Dấu ampersand `&` bắt đầu một character reference, chẳng hạn `&amp;` hoặc `&#x26;`.
- Dấu lớn hơn `>` thường được xử lý như ký tự văn bản trong text state, nhưng có thể được encode để thống nhất chính sách hoặc tránh các chuỗi đặc biệt trong một số ngữ cảnh liên quan.

Ví dụ, nếu ứng dụng ghép trực tiếp tên hiển thị vào HTML:

```javascript
const html = `<p>Xin chào ${displayName}</p>`;
container.innerHTML = html;
```

Khi `displayName` chứa ký tự có cú pháp HTML, parser có thể tạo node hoặc thuộc tính thay vì hiển thị nguyên văn. Nếu dữ liệu được encode đúng cho HTML text context trước khi tạo HTML, các ký tự đặc biệt được biểu diễn bằng character reference và parser tạo ra text node.

```html
<p>Xin chào &lt;img src=x onerror=alert(1)&gt;</p>
```

Trong ví dụ trên, `&lt;` và `&gt;` được parser chuyển thành ký tự `<` và `>` trong nội dung text node. Các ký tự được phát ra như dữ liệu văn bản; chúng không được quét lại như một tag mở mới. Vì vậy trình duyệt hiển thị chuỗi giống markup như văn bản thay vì tạo phần tử `img`.

## 2. Character references và các ký tự cần encode

HTML có hai dạng character reference phổ biến:

- **Named character reference:** dùng tên đã định nghĩa, ví dụ `&amp;`, `&lt;`, `&gt;`, `&quot;`.
- **Numeric character reference:** biểu diễn code point thập phân hoặc thập lục phân, ví dụ `&#39;` hoặc `&#x27;`.

Các ánh xạ thường gặp:

| Ký tự dữ liệu | Tham chiếu HTML thường dùng | Lý do trong HTML body text |
|---|---|---|
| `&` | `&amp;` | Tránh bắt đầu một character reference ngoài ý muốn |
| `<` | `&lt;` | Không cho dữ liệu mở tag/markup |
| `>` | `&gt;` | Thường được encode cùng `<` để có chính sách nhất quán; trong text state thông thường không phải ký tự kết thúc tag độc lập |
| `"` | `&quot;` | Không bắt buộc cho text node thuần, nhưng có thể được encoder HTML tổng quát encode thêm |
| `'` | `&#39;` hoặc `&apos;` | Không bắt buộc cho text node thuần; encoder có thể encode để dùng chính sách rộng hơn |

Với HTML body text, tối thiểu phải xử lý đúng `&` và `<`; nhiều encoder HTML chuẩn cũng encode `>` và dấu nháy. Dùng thư viện/framework đã được kiểm chứng thay vì tự viết hàm encode bằng một vài phép replace. Nếu phải tự triển khai trong môi trường rất hạn chế, cần tuân theo quy tắc HTML character reference đầy đủ và kiểm thử các trường hợp biên; không dựa vào regex đơn giản.

Ví dụ dữ liệu đầu vào:

```text
R&D <Nhóm hỗ trợ> nói: "xin chào" và 'cảm ơn'
```

Một biểu diễn HTML an toàn cho text node có thể là:

```html
R&amp;D &lt;Nhóm hỗ trợ&gt; nói: &quot;xin chào&quot; và &#39;cảm ơn&#39;
```

Trình duyệt hiển thị lại các ký tự gốc như văn bản. Việc encode không nhằm thay đổi nội dung người dùng nhìn thấy; nó nhằm bảo toàn vai trò dữ liệu trong ngữ pháp HTML.

## 3. Output encode tại nơi hiển thị

Input validation và output encoding có mục đích khác nhau. Validation xác định dữ liệu có đúng kiểu, độ dài, định dạng và quy tắc nghiệp vụ hay không. Output encoding bảo đảm dữ liệu không bị diễn giải thành cú pháp tại sink cụ thể.

Ví dụ, bình luận `Tôi thích dùng <b>đậm</b>` có thể là văn bản hợp lệ nếu sản phẩm cho phép người dùng nhập nội dung tự do. Không nhất thiết phải xóa dấu `<` ở đầu vào. Khi hiển thị dưới dạng văn bản, encode cho HTML text context hoặc dùng DOM text API. Nếu sản phẩm muốn hỗ trợ định dạng rich text, đó là một chức năng khác cần sanitizer HTML chuyên dụng với allowlist tag/attribute/protocol; entity encoding toàn bộ sẽ làm markup hiển thị như văn bản.

Không encode HTML trước khi lưu chỉ để “làm sạch” dữ liệu. Cách đó trộn lẫn dữ liệu domain với một định dạng trình bày, có thể dẫn đến double encoding khi render ở nơi khác hoặc hiển thị sai trong JSON, email, log và ứng dụng di động. Thông thường nên lưu dữ liệu theo ngữ nghĩa của nó, validate tại boundary phù hợp và encode ngay trước khi chèn vào HTML text node.

## 4. Cách hiển thị an toàn trong DOM

Nếu chỉ cần hiển thị văn bản, dùng API DOM không parse chuỗi thành HTML:

```javascript
const paragraph = document.createElement("p");
paragraph.textContent = untrustedComment;
container.appendChild(paragraph);
```

`textContent` tạo nội dung văn bản; trình duyệt không diễn giải chuỗi `untrustedComment` như markup. Tương tự, có thể dùng `document.createTextNode`:

```javascript
const textNode = document.createTextNode(untrustedComment);
paragraph.appendChild(textNode);
```

Với cách này, ứng dụng không cần tự entity-encode chuỗi trước khi gán `textContent`. Nếu vừa entity-encode vừa gán `textContent`, người dùng có thể nhìn thấy literal `&lt;` thay vì dấu `<` mà họ đã nhập. Hãy chọn đúng một cách theo sink:

| Cách tạo nội dung | Cách xử lý dữ liệu |
|---|---|
| DOM `textContent` / `createTextNode` | Truyền dữ liệu văn bản gốc; DOM API giữ nó ở vai trò text |
| HTML string/template trong body text node | Dùng HTML text encoder hoặc template auto-escaping đúng context |
| Rich HTML được phép | Sanitize theo allowlist bằng thư viện chuyên dụng; áp dụng quy tắc hiển thị phù hợp |
| `innerHTML` với chuỗi không tin cậy | Tránh; đây là sink phân tích cú pháp HTML |

`innerHTML` có thể phù hợp khi render một template tĩnh do ứng dụng kiểm soát hoặc một fragment đã được sanitizer đúng cách theo chính sách cụ thể. Không đưa chuỗi người dùng trực tiếp vào đó và không coi việc chuỗi đã qua validation là đủ an toàn.

## 5. Dùng template engine có auto-escaping

Template engine hiện đại thường có cơ chế auto-escaping theo ngữ cảnh. Khi dùng template HTML, hãy giữ chế độ escape mặc định và chèn dữ liệu như một giá trị bình thường:

```html
<p>{{ comment }}</p>
```

Trong ví dụ giả định này, cú pháp template `{{ comment }}` phải thuộc một engine đã được cấu hình để escape HTML text context. Cú pháp của mỗi engine khác nhau; cần xác minh chế độ mặc định và không dùng cú pháp “raw”, “safe”, “unescaped” hoặc đánh dấu nội dung là HTML đáng tin cậy cho dữ liệu người dùng.

Một số lỗi cấu hình thường gặp:

- Tắt auto-escaping toàn cục để một trang rich text hoạt động.
- Dùng helper `safe`/`raw` cho dữ liệu chưa qua sanitizer.
- Gọi HTML encoder thủ công trước khi đưa vào template đã auto-escape, gây double encoding.
- Tái sử dụng kết quả đã encode cho HTML text node trong một thuộc tính hoặc JavaScript context khác.
- Ghép template string hoặc fragment HTML trong controller, bỏ qua cơ chế escape của view layer.

Hãy kiểm tra tài liệu framework và viết test rendering để xác nhận ký tự đặc biệt được hiển thị đúng như văn bản, đồng thời không tạo element/attribute ngoài dự kiến.

## 6. Tránh double encoding và decode không đúng chỗ

HTML entity encoding cần được thực hiện đúng một lần cho lần xuất hiện trong HTML text context. Nếu dữ liệu `&lt;script&gt;` được encode lần nữa, dấu `&` trở thành `&amp;`, trình duyệt hiển thị `&lt;script&gt;` thay vì `<script>` như dữ liệu gốc. Đây là double encoding gây lỗi hiển thị.

| Giá trị trước render | Xử lý | Kết quả hiển thị |
|---|---|---|
| `<b>Hello</b>` | HTML text encode một lần | `<b>Hello</b>` hiển thị như văn bản, không tạo thẻ bold |
| `&lt;` là văn bản literal | Encode đúng một lần thành `&amp;lt;` | Hiển thị `&lt;` như nội dung người dùng đã nhập |
| `<b>Hello</b>` | Encode hai lần | Hiển thị chuỗi entity đã bị encode thêm, gây sai nội dung |

Không cố “sửa” double encoding bằng cách HTML-decode dữ liệu trước khi render. Việc decode có thể biến một chuỗi literal thành ký tự markup trước khi nó đi vào sink. Hãy xác định rõ dạng dữ liệu được lưu và encode theo sink ở thời điểm xuất. Nếu hệ thống cũ đã lưu dữ liệu entity-encoded, cần migration có kiểm soát dựa trên nguồn gốc và hợp đồng cũ; không áp dụng decode đại trà cho mọi bản ghi.

Nếu một encoder thủ công được sử dụng, thứ tự thay thế rất quan trọng: ampersand phải được xử lý trước các phép thay `<`, `>` và dấu nháy để entity vừa tạo không bị encode tiếp. Tuy nhiên, ưu tiên encoder HTML chuẩn vì thư viện xử lý các trường hợp character reference và Unicode tốt hơn.

## 7. HTML body text khác với các ngữ cảnh HTML khác

HTML entity encoding cho text node không phải encoder dùng chung cho mọi vị trí trong tài liệu. Cùng một chuỗi có thể đi vào các parser state khác nhau:

| Vị trí đích | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| HTML body text node | `<p>USER_TEXT</p>` | HTML text encoding hoặc DOM text API |
| HTML attribute value | `<div title="USER_TEXT">` | Attribute encoding, đặt trong dấu nháy và chỉ dùng tên/thuộc tính tĩnh |
| URL trong attribute | `<a href="USER_URL">` | Parse/validate scheme và đích URL, encode URL component, sau đó encode cho attribute context |
| JavaScript | `<script>const x = USER_DATA</script>` | Tránh nhúng trực tiếp; truyền dữ liệu qua JSON/DOM API và dùng cơ chế xử lý đúng context |
| CSS | `<style>...</style>` hoặc style value | Tránh ghép dữ liệu; dùng API/allowlist phù hợp với thuộc tính CSS |
| HTML comment | `<!-- USER_TEXT -->` | Không chèn dữ liệu không tin cậy vào comment; dùng cấu trúc khác |

Ví dụ, HTML text encoding không kiểm tra `javascript:` trong URL và không biến một URL nguy hiểm thành URL an toàn. Tương tự, escape dấu `<` trong JavaScript string không thay thế JavaScript string encoding. Nếu dữ liệu cần xuất hiện trong nhiều ngữ cảnh, mỗi sink phải có bước xử lý riêng.

## 8. Văn bản thuần và rich HTML

Sản phẩm cần quyết định rõ một trường là văn bản thuần hay rich HTML. Hai loại dữ liệu có chính sách khác nhau:

**Văn bản thuần:**

- Lưu nội dung theo giá trị văn bản đã parse.
- Kiểm tra độ dài, kiểu và quy tắc nghiệp vụ.
- Hiển thị bằng `textContent`, `createTextNode` hoặc template auto-escaping.
- Không cần xóa các ký tự `<`, `>` hoặc `&` chỉ vì chúng có thể xuất hiện trong văn bản.

**Rich HTML:**

- Chỉ bật nếu sản phẩm thực sự cần người dùng cung cấp markup.
- Dùng HTML parser/sanitizer chuyên dụng được cập nhật.
- Định nghĩa allowlist cho tag, attribute và URL scheme; loại bỏ event handler và cấu trúc không hỗ trợ.
- Không dựa vào regex hoặc một vài phép replace để loại `<script>`.
- Xử lý URL trong link/image theo chính sách riêng; sanitizer phải hiểu cấu trúc HTML.
- Khi render, chỉ dùng sink được thiết kế cho fragment đã sanitize; không tái sử dụng fragment đó như JavaScript, CSS hoặc URL.

Sanitization và entity encoding giải quyết hai mục tiêu khác nhau. Sanitization giữ lại một tập con markup được cho phép; entity encoding biến toàn bộ chuỗi thành văn bản trong HTML text context. Không dùng entity encoding khi muốn trình duyệt diễn giải rich markup, và không dùng sanitizer thay thế cho encoding trong một context khác.

## 9. Ví dụ xuyên suốt: hiển thị bình luận người dùng

Giả sử API nhận bình luận qua JSON và trang web hiển thị danh sách bình luận.

1. **API boundary:** parse JSON bằng parser chuẩn, giới hạn body và kiểm tra `comment` là string với độ dài cho phép.
2. **Domain/storage:** lưu văn bản bình luận theo giá trị đã parse; không HTML-encode trước khi lưu. Kiểm tra quyền tạo bình luận và trạng thái tài nguyên.
3. **API response:** trả DTO có trường `comment` và serialize bằng JSON serializer. JSON serialization không phải HTML encoding.
4. **Browser sink:** khi hiển thị văn bản, tạo phần tử và gán `textContent`. Nếu server render HTML, template engine phải auto-escape trong HTML text context.
5. **Rich text (nếu có):** chỉ với chức năng riêng được công bố, sanitize bằng allowlist HTML trước khi dùng sink render fragment đã kiểm soát.
6. **Logging:** ghi ID bình luận và trạng thái cần thiết; không ghi cookie/token hoặc toàn bộ request. Nếu log nội dung, escape ký tự điều khiển theo định dạng log.

Ví dụ browser-side:

```javascript
function renderComment(container, comment) {
  const item = document.createElement("p");
  item.className = "comment"; // tên class do ứng dụng kiểm soát
  item.textContent = comment;
  container.appendChild(item);
}
```

Nếu `comment` là `<img src=x onerror=alert(1)>`, nội dung hiển thị đúng chuỗi ký tự đó. Không có phần tử ảnh hoặc event handler nào được tạo ra từ chuỗi này.

## 10. Kiểm thử HTML text encoding

Kiểm thử phải xác nhận cả hai thuộc tính: nội dung hiển thị đúng và dữ liệu không tạo markup ngoài ý muốn.

Các trường hợp nên có:

- Chuỗi chứa `<`, `>`, `&`, dấu nháy đơn/kép và dấu gạch chéo.
- Chuỗi có sẵn entity như `&lt;`, `&amp;` và `&#x3c;` để phát hiện double encoding.
- Chuỗi đa ngôn ngữ, dấu tiếng Việt, emoji, ký tự kết hợp Unicode và ký tự ngoài BMP.
- Chuỗi rỗng, rất dài, newline và ký tự điều khiển theo chính sách input.
- Chuỗi giống markup như `<script>`, `<img ...>`, `</textarea>` và tên tag tùy ý khi được render ở body text node.
- Kiểm tra DOM: nội dung phải là text node; không xuất hiện element hoặc attribute do dữ liệu tạo ra.
- Kiểm tra template auto-escaping vẫn bật; không có helper raw/safe trên trường không tin cậy.
- Kiểm tra dữ liệu được render nhiều lần hoặc qua nhiều trang không bị encode lặp.
- Kiểm tra rich HTML riêng biệt với văn bản thuần, bao gồm allowlist tag/attribute/protocol.

Ví dụ test DOM có thể xác minh:

```javascript
const host = document.createElement("div");
renderComment(host, "<img src=x onerror=alert(1)>");

console.assert(host.querySelector("img") === null);
console.assert(host.textContent === "<img src=x onerror=alert(1)>");
```

Test này xác nhận dữ liệu được giữ nguyên như văn bản và không tạo element `img`. Với server-side rendering, nên parse HTML output trong test và xác nhận cấu trúc DOM cùng nội dung text thực tế.

## 11. Lỗi thường gặp

- Nối dữ liệu không tin cậy vào `innerHTML` hoặc HTML string mà không encode đúng text context.
- Nghĩ rằng validation độ dài hoặc allowlist ký tự có thể thay output encoding.
- Dùng HTML entity encoder cho URL, JavaScript, CSS hoặc HTML attribute mà không xử lý context tương ứng.
- Encode dữ liệu trước khi lưu, rồi template auto-escape encode thêm lần nữa.
- HTML-decode dữ liệu trước khi render để chữa double encoding, vô tình tạo lại ký tự markup.
- Dùng regex để xóa tag hoặc chỉ xóa `<script>` thay vì sanitizer chuyên dụng cho rich HTML.
- Tắt auto-escaping hoặc đánh dấu nội dung người dùng là `safe`/`raw`.
- Dùng `textContent` với chuỗi đã entity-encode, khiến người dùng nhìn thấy entity literal.
- Cho rằng JSON serialization hoặc URL encoding cũng đồng thời bảo vệ HTML body text.
- Kiểm thử chỉ bằng cách xem source string mà không kiểm tra DOM sau khi browser parse.

## 12. Checklist thiết kế

- [ ] Đã xác định sink là HTML body text node, không nhầm với attribute, URL, JavaScript hay CSS.
- [ ] Dữ liệu được lưu theo ngữ nghĩa gốc; không HTML-encode ở input chỉ để lưu trữ.
- [ ] Dùng `textContent`/`createTextNode` khi chỉ cần hiển thị văn bản.
- [ ] Nếu tạo HTML string, dùng HTML text encoder hoặc template auto-escaping đã được xác minh.
- [ ] Encoder xử lý ampersand và dấu nhỏ hơn; chính sách với `>`, dấu nháy được định nghĩa rõ.
- [ ] Không decode entity hoặc encode lặp để sửa dữ liệu; xác định rõ trạng thái dữ liệu và encode một lần tại sink.
- [ ] Không đưa dữ liệu không tin cậy vào `innerHTML`; rich HTML có sanitizer allowlist riêng.
- [ ] Không tái sử dụng HTML text encoder cho attribute, URL, JavaScript hoặc CSS context.
- [ ] Template không tắt auto-escaping và không đánh dấu dữ liệu người dùng là raw/safe.
- [ ] Test xác nhận nội dung hiển thị đúng, DOM không tạo node ngoài ý muốn và không double encode.
- [ ] Log không làm lộ secret và xử lý ký tự điều khiển theo định dạng log.

HTML body text và entity encoding là nền tảng để hiển thị dữ liệu không tin cậy an toàn trong tài liệu HTML. Hãy giữ dữ liệu theo ngữ nghĩa văn bản, chọn sink phù hợp như `textContent` hoặc template auto-escaping, và chỉ entity-encode khi tạo HTML text node. Phân biệt rõ văn bản thuần với rich HTML; sanitizer chỉ dùng cho chức năng cho phép markup. Mỗi ngữ cảnh đầu ra cần cơ chế riêng, vì encoding đúng ở body text không tự bảo vệ attribute, URL, JavaScript hoặc CSS.
