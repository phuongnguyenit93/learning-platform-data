# Phân biệt text thường với HTML người dùng soạn

Text thường và HTML do người dùng soạn là hai loại dữ liệu có hợp đồng khác nhau. Text thường là nội dung cần được hiển thị nguyên văn; các ký tự như `<`, `>`, `&` hoặc dấu nháy vẫn chỉ là ký tự. HTML người dùng soạn là một tài liệu hoặc fragment có cấu trúc; thẻ, thuộc tính và URL bên trong có thể làm thay đổi DOM, tải tài nguyên hoặc tạo hành vi trong trình duyệt.

Nếu ứng dụng nhầm text thành HTML, nội dung bình thường có thể bị parse ngoài ý muốn. Nếu ứng dụng nhầm HTML được cho phép thành text, chức năng định dạng sẽ mất. Quan trọng hơn, nếu ứng dụng coi mọi HTML do người dùng gửi là đáng tin, nội dung lưu trữ có thể trở thành stored XSS khi được hiển thị cho người khác.

Trong kiểm soát dữ liệu không tin cậy, hãy khai báo rõ loại nội dung ở API và storage, giữ dữ liệu theo đúng ngữ nghĩa, rồi chọn cách render tương ứng. Text nên đi qua text API hoặc output encoding; rich HTML phải đi qua sanitizer có allowlist và chỉ được đưa vào HTML fragment sink đã thiết kế.

## 1. Hai loại nội dung, hai hợp đồng

| Thuộc tính | Text thường | HTML người dùng soạn |
|---|---|---|
| Ý nghĩa | Chuỗi ký tự cần hiển thị nguyên văn | Markup có cấu trúc gồm element, attribute và text node |
| Ví dụ | Tên, tiêu đề, bình luận thuần, mã tham chiếu | Bài viết có đoạn, danh sách, liên kết hoặc định dạng |
| Ký tự `<` và `>` | Ký tự hiển thị | Có thể mở/đóng thẻ |
| Cách lưu | Chuỗi theo ngữ nghĩa nghiệp vụ | Nguồn rich content hoặc kết quả đã sanitize kèm metadata policy |
| Cách render | `textContent`, text node hoặc template auto-escaping | Parser-based sanitizer rồi HTML fragment sink |
| Rủi ro chính | Sai encoding, dữ liệu bị cắt hoặc hiển thị sai | XSS, URL độc hại, CSS injection và embedded content |

Text thường không phải là HTML bị thiếu một bước sanitize. Nó là một loại dữ liệu khác. Một chuỗi chứa `<strong>Xin chào</strong>` vẫn có thể chỉ là text nếu người dùng nhập nó vào trường ghi chú hoặc tên hiển thị.

Tương tự, HTML hợp lệ về cú pháp không mặc nhiên an toàn. Một fragment có thể parse thành DOM đúng nhưng chứa link ngoài chính sách, thuộc tính sự kiện hoặc nội dung nhúng không được phép. Sanitizer cần áp dụng chính sách sản phẩm trước khi fragment được render.

## 2. Khai báo loại nội dung một cách tường minh

Không suy đoán loại nội dung bằng cách xem chuỗi có bắt đầu bằng `<`, có chứa tag hay có vẻ giống HTML. Cách đoán này không đáng tin: text có thể chứa ví dụ code/markup, còn rich HTML có thể bắt đầu bằng khoảng trắng, comment hoặc một cấu trúc khác.

Hãy để API và model thể hiện ý định. Ví dụ một hệ thống bài viết có thể dùng hai field riêng:

~~~json
{
  "title": "Hướng dẫn sử dụng",
  "bodyFormat": "html",
  "body": "<p>Đọc <strong>hướng dẫn</strong> trước khi bắt đầu.</p>"
}
~~~

`bodyFormat` phải là enum do server cho phép, chẳng hạn `plain_text` hoặc `html`. Không cho client gửi một MIME type tùy ý rồi yêu cầu server render theo type đó. Nếu một endpoint chỉ hỗ trợ text, cố định hợp đồng thành text; nếu hỗ trợ rich HTML, kiểm tra format và quyền sử dụng tính năng.

Một thiết kế khác là tách endpoint hoặc field: `commentText` luôn là text, `articleHtml` luôn là rich HTML. Cách này làm rõ hơn cách xử lý ở từng nơi và giảm nguy cơ một field được render bằng sink không phù hợp.

Ví dụ validation format:

~~~js
const allowedFormats = new Set(['plain_text', 'html']);

function validateBodyInput(input) {
  if (typeof input.body !== 'string') {
    throw new Error('body must be a string');
  }

  if (!allowedFormats.has(input.bodyFormat)) {
    throw new Error('Unsupported body format');
  }

  if (input.bodyFormat === 'plain_text') {
    return { format: 'plain_text', value: input.body };
  }

  return { format: 'html', value: input.body };
}
~~~

Ví dụ chỉ kiểm tra hợp đồng kiểu dữ liệu. Rich HTML còn cần sanitizer, giới hạn kích thước và quyền nghiệp vụ; enum format không phải bằng chứng nội dung an toàn.

## 3. Render text thường như text

Khi dữ liệu chỉ cần hiển thị, hãy đặt nó vào text node. Trong trình duyệt, `textContent` không yêu cầu HTML parser diễn giải chuỗi:

~~~js
const message = document.createElement('p');
message.textContent = record.commentText;
commentContainer.append(message);
~~~

Nếu giá trị chứa `<img>` hoặc `<script>`, trình duyệt hiển thị các ký tự đó như văn bản. Không dùng `innerHTML` chỉ vì chuỗi đến từ database hoặc API nội bộ:

~~~js
// Không dùng cho text thường.
message.innerHTML = record.commentText;
~~~

Ở server-side template, giữ auto-escaping bật và truyền biến vào HTML text context:

~~~html
<p class="comment">{{ commentText }}</p>
~~~

Cú pháp template chỉ là minh họa; cần xác nhận engine thực tế tự escape trong context HTML text. Không dùng `safe`, `raw`, triple braces hoặc helper tắt escaping cho field text.

Các API phù hợp khác gồm `document.createTextNode`, `append`, `replaceChildren` và thuộc tính `value` cho input/textarea. Nếu cần hiển thị code hoặc markup mẫu, vẫn dùng text node; có thể thêm CSS như `white-space: pre-wrap` để giữ xuống dòng.

## 4. Rich HTML cần sanitizer parser-based

Khi sản phẩm thật sự cần cho phép người dùng định dạng nội dung, hãy xác định một tập HTML nhỏ và sanitizer hiểu cú pháp HTML. Chính sách nên liệt kê:

- Thẻ được phép, ví dụ `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote`, `code`, `pre` và `a`.
- Thuộc tính được phép theo từng thẻ, ví dụ `href` và `title` trên `a`.
- Scheme và origin URL được phép; từ chối scheme thực thi và đích ngoài chính sách.
- Có cho phép ảnh, media, SVG, iframe, CSS hoặc nội dung nhúng không.
- Cách xử lý markup sai cấu trúc, entity, namespace và nội dung lồng nhau.
- Giới hạn byte, độ sâu, số node, độ dài text và thời gian sanitize.

Không viết sanitizer bằng regex hoặc chỉ xóa một vài chuỗi như `script`. HTML có quy tắc parsing phức tạp; parser có thể sửa markup sai cấu trúc và diễn giải thuộc tính theo cách bộ lọc văn bản không dự đoán được.

Ví dụ với DOMPurify:

~~~js
import DOMPurify from 'dompurify';

const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li',
    'blockquote', 'code', 'pre', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});

richContentContainer.innerHTML = cleanHtml;
~~~

Đây là allowlist minh họa cho một trình soạn thảo đơn giản. Cấu hình thực tế phải xác thực URL trong `href`, dùng phiên bản thư viện được duy trì và được kiểm thử. Nếu ứng dụng có nhiều loại rich content, hãy tạo policy riêng cho từng chức năng thay vì một allowlist rộng dùng chung.

Kết quả sanitizer chỉ phù hợp với HTML fragment sink. Không tái sử dụng `cleanHtml` làm JavaScript, CSS, URL, SQL hoặc shell. Nếu nội dung cần hiển thị ở một context khác, hãy serialize/encode lại theo context đó.

## 5. Sanitization và output encoding làm hai việc khác nhau

Sanitization biến đổi HTML để chỉ còn cấu trúc được chính sách cho phép. Output encoding giữ dữ liệu ở vai trò text hoặc value trong grammar đích. Hai bước có thể cùng xuất hiện trong hệ thống nhưng không thay thế nhau.

| Trường hợp | Xử lý |
|---|---|
| Text thường trong HTML | `textContent` hoặc HTML text auto-escaping |
| Text thường trong JSON | JSON serializer |
| Rich HTML do người dùng soạn | HTML sanitizer theo allowlist, sau đó render ở HTML fragment sink |
| URL trong link | Parse và allowlist scheme/origin, rồi xử lý đúng HTML attribute context |
| Dữ liệu trong JavaScript | Tránh nhúng vào source; dùng JSON endpoint hoặc serializer phù hợp |
| Nội dung trong CSS | Không nhận CSS tùy ý; dùng class/token cố định hoặc CSS parser riêng |

HTML escaping một chuỗi không làm nó thành rich HTML. Ngược lại, sanitizer HTML không bảo đảm chuỗi an toàn nếu đưa vào JavaScript string hoặc thuộc tính URL. Luôn xác định parser cuối cùng sẽ diễn giải dữ liệu như thế nào.

## 6. Không HTML-encode text ngay khi lưu

Một giá trị text có thể được dùng trong web page, JSON API, email, báo cáo hoặc ứng dụng di động. Nếu HTML-encode ngay lúc nhận rồi lưu, dữ liệu bị gắn với một định dạng đầu ra cụ thể.

Điều đó có thể gây:

- Double-encoding khi template tiếp tục escape dữ liệu đã encode.
- API JSON trả chuỗi chứa entity thay vì giá trị nghiệp vụ ban đầu.
- Tìm kiếm, so sánh và export hoạt động khác nhau giữa các hệ thống.
- Một consumer decode entity rồi vô tình đưa kết quả vào raw HTML.

Với text thường, lưu chuỗi theo ngữ nghĩa sau khi parse, canonicalize và validation cần thiết. Encode khi xuất ra từng context. Với rich HTML, lưu nguồn HTML hoặc kết quả đã sanitize theo thiết kế có chủ đích; ghi nhận phiên bản policy nếu cần tái xử lý khi sanitizer được cập nhật.

Không decode HTML entity một cách mù quáng trước khi render. Nếu dữ liệu cũ đã được encode, xác định nguồn gốc và hợp đồng của nó trước khi migration; không biến chuỗi entity thành markup rồi đưa vào DOM.

## 7. Markdown và rich text editor là các định dạng riêng

Markdown không phải HTML an toàn. Một tài liệu Markdown có thể chứa link, ảnh, HTML nội tuyến hoặc cú pháp mở rộng tùy parser. Nếu sản phẩm cho phép Markdown, khai báo `bodyFormat: markdown`, dùng Markdown parser được cấu hình rõ và sanitize HTML đầu ra trước khi render.

Không cho phép cùng một field lúc thì là text, lúc thì Markdown, lúc thì raw HTML dựa trên phỏng đoán. Nếu rich text editor xuất HTML, coi HTML đó là dữ liệu không tin cậy dù editor có toolbar và giới hạn thao tác. Người dùng có thể sửa request trực tiếp hoặc gửi dữ liệu từ client khác.

Quy trình điển hình:

1. Nhận định dạng đã khai báo và kiểm tra quyền sử dụng.
2. Giới hạn kích thước đầu vào và validate metadata.
3. Nếu là Markdown, parse bằng cấu hình đã chọn; nếu là HTML, đưa vào sanitizer HTML.
4. Sanitize HTML fragment theo allowlist của chức năng.
5. Lưu nguồn và metadata policy theo chiến lược sản phẩm.
6. Khi render, chỉ dùng kết quả đã qua pipeline cho đúng HTML fragment sink; nếu policy thay đổi, sanitize lại từ nguồn phù hợp.

## 8. Phân biệt HTML content với file HTML upload

Một file `.html` được upload là tài liệu có thể chủ động chạy trong trình duyệt. Việc người dùng gọi nó là “bài viết” hoặc “tài liệu” không làm file trở thành text vô hại. Nếu file được phục vụ từ cùng origin với ứng dụng, nội dung có thể chạy với quyền của origin đó tùy cookie, CSP và cách phục vụ.

Đối với file HTML upload:

- Không render trực tiếp trong origin chính của ứng dụng.
- Ưu tiên lưu và phục vụ dưới dạng attachment nếu người dùng chỉ cần tải file.
- Nếu phải preview, dùng origin riêng biệt không chia sẻ cookie và quyền với ứng dụng chính.
- Áp dụng CSP nghiêm ngặt, sandbox và giới hạn quyền truy cập cho preview.
- Không dựa vào phần mở rộng hoặc MIME type do client khai báo để kết luận file an toàn.
- Nếu sản phẩm muốn trích xuất nội dung, parse trong môi trường cách ly và xuất thành text hoặc rich HTML đã sanitize.

Rich HTML fragment được sanitizer xử lý để nhúng vào một vùng cụ thể của ứng dụng khác với một file HTML hoàn chỉnh có thể chứa `head`, `script`, form, base URL, iframe và tài nguyên ngoài. Không dùng cùng một policy cho cả hai trường hợp.

## 9. Quyền và giới hạn của rich content

Quyền soạn nội dung không đồng nghĩa quyền thực thi mã. Một người dùng có thể được phép tạo bài viết hoặc bình luận nhưng không được phép thêm script, iframe tùy ý, form hoặc CSS tự do.

Hãy tách các quyền:

- Ai được tạo hoặc sửa nội dung.
- Ai được chọn format text, Markdown hoặc HTML.
- Ai được phép dùng ảnh/link hoặc nhúng provider đã duyệt.
- Ai được xem nội dung theo tenant, nhóm hoặc trạng thái xuất bản.
- Ai được thay đổi policy sanitizer hoặc cấu hình provider.

Kiểm tra authorization ở server cho mỗi thao tác. Ẩn nút chọn HTML trên giao diện không đủ để ngăn client gửi `bodyFormat: html`. Giới hạn quyền giảm bề mặt tấn công nhưng không thay thế sanitizer và output encoding.

## 10. Dữ liệu cũ, cache và nhiều consumer

Nội dung rich có thể được sao chép sang search index, cache, email preview, dashboard, export hoặc service khác. Khi policy sanitizer thay đổi, một bản ghi đã sanitize từ lâu có thể không còn đáp ứng chính sách hiện tại.

Cần biết rõ mỗi bản sao chứa gì: nguồn text/HTML gốc, HTML đã sanitize, hay một representation đã serialize. Đừng dùng cùng một field để chứa lẫn raw HTML, escaped text và sanitized fragment mà không có metadata phân biệt.

Nếu phát hiện sanitizer có bypass hoặc thay đổi allowlist, đánh giá việc sanitize lại dữ liệu từ nguồn gốc đáng tin cậy. Nếu chỉ còn bản đã sanitize, không tự động decode hoặc giả định có thể khôi phục nội dung gốc. Kiểm tra cả cache và index để nội dung cũ không được phát lại sau khi bản ghi chính đã sửa.

## 11. Lỗi thiết kế thường gặp

| Cách làm sai | Rủi ro | Cách làm phù hợp |
|---|---|---|
| Đoán HTML bằng cách tìm dấu `<` | Text mẫu/code bị hiểu nhầm thành markup | Khai báo format tường minh trong hợp đồng |
| Đưa text vào `innerHTML` | Text có thể trở thành element/attribute | Dùng `textContent` hoặc template auto-escaping |
| Tin HTML từ rich text editor | Client có thể gửi markup ngoài toolbar | Sanitize ở server theo allowlist |
| Chỉ allowlist tag, không kiểm tra attribute | `href`, `src`, `style` hoặc event handler còn nguy cơ | Allowlist thuộc tính và xác thực giá trị theo context |
| Dùng regex làm HTML sanitizer | Bỏ sót cú pháp parser và markup sai cấu trúc | Dùng thư viện parser-based được duy trì |
| HTML-encode mọi dữ liệu khi lưu | Double-encoding và sai ngữ nghĩa ở consumer khác | Lưu theo ngữ nghĩa, encode khi xuất |
| Dùng Markdown parser rồi render HTML thô | Markdown có thể tạo link hoặc HTML nguy hiểm | Cấu hình parser và sanitize HTML đầu ra |
| Phục vụ file HTML upload từ origin chính | Nội dung chủ động có thể chạy trong origin ứng dụng | Attachment hoặc origin preview cô lập |
| Tin dữ liệu đã lưu hoặc cache là an toàn | Dữ liệu cũ có thể chưa qua policy hiện tại | Bảo vệ mọi consumer và quản lý phiên bản policy |

## 12. Kiểm thử phân biệt text và HTML

Kiểm thử nên xác minh cả hợp đồng đầu vào lẫn DOM cuối cùng. Một số ca hữu ích:

- Text thường chứa `<b>`, `&`, dấu nháy và chuỗi giống tag phải hiển thị nguyên văn.
- HTML hợp lệ chỉ giữ các thẻ và thuộc tính nằm trong allowlist.
- HTML có event handler, URL scheme không cho phép, style, iframe và `srcdoc` bị loại bỏ theo policy.
- Format không hỗ trợ hoặc sai kiểu bị từ chối; server không tự đoán và fallback sang HTML.
- Client gửi `bodyFormat: html` nhưng không có quyền phải bị từ chối.
- Markdown chứa link, ảnh hoặc HTML nội tuyến được xử lý qua parser và sanitizer đúng pipeline.
- File `.html` upload không được phục vụ trực tiếp từ origin chính; preview dùng origin cô lập.
- Dữ liệu cũ, cache, search index, dashboard và trang quản trị render đúng format.
- Kiểm tra ký tự Unicode, entity, markup lỗi cấu trúc, nội dung rất dài và nesting sâu.

Có thể kiểm tra DOM tree thay vì chỉ tìm chuỗi trong response. Với text, xác nhận dữ liệu tạo text node; với rich HTML, xác nhận chỉ có element/attribute được phép và không có URL ngoài chính sách. Kiểm thử cần chạy qua đường render thực tế của server và client.

## 13. Checklist triển khai

- [ ] Phân biệt rõ `plain_text`, `markdown` và `html` trong hợp đồng API/model nếu sản phẩm hỗ trợ các format đó.
- [ ] Không suy đoán format từ nội dung chuỗi hoặc MIME type tùy ý do client gửi.
- [ ] Validate enum format, quyền sử dụng và giới hạn byte trước khi xử lý.
- [ ] Render text bằng `textContent`, text node hoặc template auto-escaping.
- [ ] Dùng sanitizer parser-based cho rich HTML; allowlist tag, attribute, URL và embedded content.
- [ ] Chỉ đưa sanitized fragment vào HTML fragment sink được thiết kế.
- [ ] Không dùng kết quả sanitizer thay cho encoding ở JavaScript, CSS, URL, JSON hoặc shell.
- [ ] Lưu text theo ngữ nghĩa; quản lý nguồn và phiên bản policy đối với rich HTML.
- [ ] Parse Markdown theo pipeline riêng và sanitize HTML đầu ra.
- [ ] Phân biệt rich HTML fragment với file HTML upload; phục vụ file chủ động từ attachment hoặc origin cô lập.
- [ ] Kiểm tra authorization cho format, thao tác soạn nội dung và phạm vi xem.
- [ ] Rà soát cache, index, dashboard, email preview và mọi consumer của dữ liệu.
- [ ] Kiểm thử text giống markup, HTML độc hại, format sai, quyền sai và dữ liệu cũ.

Text thường là dữ liệu cần hiển thị nguyên văn; HTML người dùng soạn là một cấu trúc cần được parse và giới hạn theo policy. Hãy biểu diễn loại nội dung rõ ràng, render text bằng API văn bản, sanitize rich HTML bằng thư viện chuyên dụng và cô lập file HTML upload. Khi hợp đồng dữ liệu và điểm render nhất quán, ứng dụng giữ được chức năng định dạng mà không biến nội dung người dùng thành mã thực thi ngoài ý muốn.
