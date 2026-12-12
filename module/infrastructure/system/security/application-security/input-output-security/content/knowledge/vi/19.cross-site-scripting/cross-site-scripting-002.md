# Stored XSS qua dữ liệu lưu trữ lâu dài

Stored cross-site scripting (stored XSS) xảy ra khi ứng dụng nhận dữ liệu không tin cậy, lưu lại dữ liệu đó rồi hiển thị hoặc đưa nó vào một context có thể thực thi trong trình duyệt của người dùng khác. Vì dữ liệu tồn tại lâu dài, lỗ hổng có thể được kích hoạt nhiều lần và ảnh hưởng đến bất kỳ người dùng nào mở trang, bản ghi hoặc báo cáo chứa nội dung đó.

Trong phạm vi kiểm soát input/output của ứng dụng, stored XSS cho thấy dữ liệu không trở nên đáng tin chỉ vì đã được ghi vào database, cache, hàng đợi hoặc kho tệp. Validation khi nhận dữ liệu giúp bảo đảm hợp đồng nghiệp vụ; khi hiển thị, ứng dụng vẫn phải giữ dữ liệu ở vai trò văn bản hoặc xử lý HTML chủ động bằng sanitizer phù hợp. Mỗi sink phải được bảo vệ theo context thực tế của nó.

## 1. Vòng đời của stored XSS

Một luồng stored XSS thường có bốn giai đoạn:

1. **Nguồn dữ liệu:** người dùng gửi bình luận, tên hiển thị, mô tả sản phẩm, ticket, nội dung hồ sơ, nội dung nhập từ đối tác hoặc tệp.
2. **Lưu trữ:** ứng dụng ghi dữ liệu vào database, search index, cache, message queue, object storage hoặc hệ thống báo cáo.
3. **Phát lại:** một trang web, dashboard, email preview, trang quản trị, widget hoặc công cụ nội bộ đọc dữ liệu và dựng giao diện.
4. **Diễn giải sai context:** dữ liệu được đưa vào HTML parser hoặc một sink DOM như thể nó là markup/script thay vì văn bản.

Ví dụ, người dùng gửi một tên hiển thị có chứa chuỗi giống markup. API kiểm tra độ dài rồi lưu vào database. Vài ngày sau, nhân viên hỗ trợ mở trang quản trị; template ghép tên vào raw HTML. Trình duyệt parse nội dung thành markup và có thể thực thi nội dung chủ động trong origin của ứng dụng.

Điểm quan trọng là nguồn và sink có thể nằm ở hai chức năng, hai service hoặc hai thời điểm khác nhau. Người tạo dữ liệu có thể là người dùng ít quyền, trong khi người kích hoạt lại là quản trị viên có quyền cao hơn. Vì vậy stored XSS thường là vấn đề vượt ranh giới tin cậy giữa các vai trò.

## 2. Nguồn lưu trữ thường bị bỏ sót

Không chỉ trường bình luận trong database mới có thể tạo stored XSS. Hãy xem xét mọi nơi ứng dụng lưu nội dung rồi hiển thị lại:

- Hồ sơ người dùng, tên tổ chức, tên tệp và metadata upload.
- Bình luận, bài viết, mô tả sản phẩm, ticket hỗ trợ, ghi chú nội bộ và nội dung chat.
- Dữ liệu nhập từ CSV, XML, JSON, webhook hoặc hệ thống đối tác.
- Nội dung được đồng bộ giữa tenant, service hoặc môi trường.
- Kết quả tìm kiếm, index, cache, bản nháp và bản lưu tự động.
- Log, audit event, trang giám sát, dashboard vận hành và báo cáo.
- Email template, thông báo, bản xem trước tài liệu và nội dung xuất ra HTML.

Một nguồn nội bộ hoặc một bản ghi đã tồn tại lâu không mặc nhiên đáng tin. Dữ liệu có thể được tạo bởi phiên bản ứng dụng cũ, tài khoản bị xâm nhập, quy trình import hoặc service khác có mức kiểm soát thấp hơn. Khi một service nhận dữ liệu từ service khác, vẫn phải xác định ai kiểm soát giá trị ban đầu.

## 3. Stored XSS khác reflected và DOM-based XSS thế nào?

| Dạng XSS | Cách dữ liệu đến sink | Ví dụ |
|---|---|---|
| Reflected XSS | Dữ liệu từ request được phản chiếu trong response hiện tại | Trang lỗi hiển thị lại query parameter |
| Stored XSS | Dữ liệu được lưu rồi render trong một request hoặc phiên khác | Bình luận được lưu và hiển thị cho mọi người xem |
| DOM-based XSS | JavaScript phía client lấy dữ liệu từ URL, storage, API hoặc message rồi đưa vào DOM sink | Widget dùng `innerHTML` với dữ liệu lấy từ API |

Các dạng này có thể kết hợp. Một giá trị được lưu trong database rồi API trả về cho frontend; JavaScript nhận JSON và gán field vào `innerHTML`. Đây là dữ liệu có tính lưu trữ lâu dài, còn điểm thực thi nằm ở DOM phía client.

Đừng chỉ phân loại lỗ hổng theo cách dữ liệu được gửi. Hãy lần theo source-to-sink path từ nơi dữ liệu được tạo, qua các bước biến đổi và lưu trữ, đến tất cả điểm sử dụng cuối cùng.

## 4. Vì sao validation khi nhận dữ liệu chưa đủ?

Input validation xác nhận dữ liệu có đúng kiểu, cấu trúc, độ dài và quy tắc nghiệp vụ hay không. Ví dụ, một tên hiển thị có thể được phép chứa chữ Unicode, dấu nháy, dấu ngoặc và dấu nhỏ hơn. Chuỗi đó có thể hợp lệ với trường tên nhưng vẫn không an toàn nếu được đưa vào raw HTML.

Không nên cố xóa mọi ký tự như `<`, `>`, dấu nháy hoặc dấu gạch chéo khỏi mọi đầu vào. Cách lọc chung có thể làm hỏng dữ liệu hợp lệ mà vẫn không bảo vệ được mọi parser. Hãy validation theo ý nghĩa của field, sau đó xử lý theo context ở điểm xuất.

Ví dụ kiểm tra hợp đồng trường trong Node.js:

~~~js
function validateDisplayName(value) {
  if (typeof value !== 'string') {
    throw new Error('displayName must be a string');
  }

  const normalized = value.normalize('NFC').trim();
  const length = Array.from(normalized).length;

  if (length < 1 || length > 80) {
    throw new Error('displayName length is invalid');
  }

  return normalized;
}
~~~

Ví dụ chỉ minh họa validation kiểu, chuẩn hóa và giới hạn code point. Quy tắc thực tế cần phù hợp với nghiệp vụ và có thể cần thêm giới hạn byte. Kết quả validation vẫn là dữ liệu; nó chưa phải HTML an toàn.

## 5. Lưu dữ liệu theo ngữ nghĩa, không lưu HTML-escaped cho mọi nơi

Một lỗi thường gặp là HTML-encode dữ liệu ngay khi nhận rồi lưu chuỗi đã escape vào database với suy nghĩ rằng nó sẽ an toàn ở mọi nơi. Cách này trộn dữ liệu nghiệp vụ với một định dạng đầu ra cụ thể.

Cùng một giá trị có thể được sử dụng trong HTML text, HTML attribute, JSON API, email, URL hoặc báo cáo. Mỗi context có quy tắc khác nhau. Nếu lưu sẵn HTML entity, API JSON có thể trả chuỗi đã escape, giao diện khác có thể hiển thị sai hoặc encode lần nữa gây double-encoding.

Thông thường, nên lưu giá trị theo ngữ nghĩa nghiệp vụ sau khi parse, canonicalize và validation cần thiết. Khi xuất, chọn encoder hoặc API phù hợp với sink. Ngoại lệ là chức năng chủ động lưu rich HTML đã sanitize; khi đó cần lưu rõ trạng thái/phiên bản chính sách sanitizer và chỉ sử dụng giá trị ở HTML fragment sink được thiết kế.

## 6. Render dữ liệu lưu trữ như văn bản

Nếu chức năng chỉ cần hiển thị văn bản, dùng API không parse HTML. Trong trình duyệt, `textContent` đặt giá trị thành text node:

~~~js
const comment = document.createElement('p');
comment.textContent = record.commentText;
commentList.append(comment);
~~~

Không dùng:

~~~js
comment.innerHTML = record.commentText;
~~~

`innerHTML` yêu cầu trình duyệt phân tích chuỗi thành markup. Dữ liệu đã lưu vẫn có thể chứa nội dung do người dùng kiểm soát và có thể tạo XSS khi được render.

Với server-side template, bật auto-escaping và truyền field như một biến dữ liệu:

~~~html
<article class="comment">
  <p>{{ comment.text }}</p>
</article>
~~~

Cú pháp template chỉ mang tính minh họa; phải xác nhận engine đang bật auto-escaping cho HTML text. Không dùng helper `safe`, `raw` hoặc cú pháp tắt escape cho dữ liệu không tin cậy.

Khi dữ liệu được đưa vào HTML attribute, dùng cơ chế attribute escaping của template, luôn đặt giá trị trong dấu nháy và tránh thuộc tính có ngữ nghĩa thực thi như `onclick`. Với `href` hoặc `src`, còn phải kiểm tra URL scheme/host theo chính sách. HTML attribute encoding không làm một URL nguy hiểm trở nên hợp lệ.

## 7. DOM sink và frontend nhận dữ liệu từ API

Một frontend có thể nhận dữ liệu lưu trữ qua JSON API. JSON serialization chỉ bảo vệ cấu trúc JSON; nó không làm cho mọi field an toàn khi đưa vào HTML.

Ví dụ luồng rủi ro:

~~~js
const response = await fetch('/api/comments');
const comments = await response.json();

for (const item of comments) {
  const row = document.createElement('div');
  row.innerHTML = item.commentText;
  commentList.append(row);
}
~~~

Cách an toàn khi hiển thị text:

~~~js
const response = await fetch('/api/comments');
if (!response.ok) throw new Error('Could not load comments');

const comments = await response.json();
const fragment = document.createDocumentFragment();

for (const item of comments) {
  const row = document.createElement('div');
  row.textContent = item.commentText;
  fragment.append(row);
}

commentList.replaceChildren(fragment);
~~~

Các sink cần rà soát gồm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `Range.createContextualFragment`, thuộc tính event handler và các wrapper thư viện có thể parse HTML. Dùng `textContent`, `createTextNode`, `value` hoặc API DOM có cấu trúc khi chức năng chỉ cần dữ liệu.

Nếu một thư viện UI có API nhận `dangerouslySetInnerHTML`, `html`, `raw` hoặc tên tương tự, xem đó là HTML sink. Không giả định thư viện đã tự làm sạch dữ liệu trừ khi tài liệu và cấu hình xác nhận điều đó.

## 8. Khi chức năng cần rich text HTML

Một số sản phẩm cần cho phép định dạng như đoạn văn, danh sách, nhấn mạnh hoặc liên kết. Khi đó, chỉ hiển thị text sẽ làm mất chức năng; cần sanitizer HTML dựa trên parser với allowlist.

Chính sách sanitizer phải xác định:

- Thẻ được phép, ví dụ `p`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote` và `a`.
- Thuộc tính được phép trên từng thẻ; loại bỏ event handler như `onclick`, `onerror`.
- Scheme URL được phép trong `href`; từ chối scheme thực thi hoặc không thuộc chính sách.
- Có cho phép ảnh, SVG, iframe, CSS hoặc nội dung nhúng hay không.
- Cách xử lý markup sai cấu trúc, entity, namespace và nội dung lồng nhau.
- Phiên bản thư viện và chính sách sanitizer; cách xử lý lại dữ liệu khi chính sách thay đổi.

Không viết sanitizer bằng regex hoặc bằng cách xóa một vài thẻ đáng ngờ. HTML parser có quy tắc phức tạp về entity, thuộc tính, namespace và cách sửa markup sai cấu trúc. Dùng thư viện chuyên dụng được duy trì và kiểm thử.

Ví dụ với DOMPurify:

~~~js
import DOMPurify from 'dompurify';

const cleanHtml = DOMPurify.sanitize(record.richText, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title']
});

richTextContainer.innerHTML = cleanHtml;
~~~

Ví dụ chỉ minh họa allowlist tối thiểu. Cấu hình thực tế phải được kiểm tra với phiên bản thư viện đang dùng, đặc biệt chính sách URL trong `href`. Chỉ đưa kết quả vào HTML fragment sink đã thiết kế; không tái sử dụng chuỗi đã sanitize làm JavaScript, CSS, URL, SQL hoặc shell.

## 9. Dữ liệu cũ và thay đổi chính sách

Stored XSS có thể tồn tại lâu hơn phiên bản code đã tạo ra dữ liệu. Một ứng dụng có thể từng render an toàn, sau đó một trang mới dùng raw HTML; hoặc trước đây sanitizer có allowlist rộng, rồi thư viện phát hiện bypass.

Cần có chiến lược cho dữ liệu đã lưu:

- Rà soát các field có thể chứa markup và liệt kê mọi điểm render hiện tại.
- Nếu trước đây đã lưu HTML-escaped hoặc sanitized, xác định chính xác phiên bản và context mà dữ liệu phù hợp.
- Khi sanitizer có lỗ hổng hoặc chính sách thay đổi, cân nhắc sanitize lại từ bản gốc đáng tin cậy.
- Nếu không còn bản gốc, xử lý dữ liệu cũ theo chính sách thận trọng; không tự decode HTML entity rồi đưa raw vào DOM.
- Dùng migration hoặc job có giới hạn tài nguyên, ghi nhận tiến độ và khả năng rollback.
- Sau migration, kiểm tra lại trang quản trị, dashboard, API consumer và báo cáo.

Không thể giả định mọi bản ghi đã lưu đều đã qua validator hoặc sanitizer hiện tại. Hệ thống có thể chứa dữ liệu từ import, backup restore, API cũ hoặc service khác.

## 10. Các khu vực nội bộ có rủi ro cao

Trang quản trị và công cụ nội bộ thường có quyền cao, nên stored XSS ở đây có thể ảnh hưởng lớn hơn một trang công khai. Các nguồn thường bị quên gồm:

- Tên tệp và metadata trong trang duyệt upload.
- User agent, URL request, trường ghi chú hoặc thông báo lỗi được đưa vào dashboard log.
- Tên người dùng, tên tenant và dữ liệu webhook hiển thị trong màn hình hỗ trợ.
- Nội dung email hoặc ticket được xem trước trong hệ thống vận hành.
- Kết quả import CSV và dữ liệu từ hệ thống bên thứ ba.

Dữ liệu log cũng không đáng tin. Một chuỗi có thể được ghi an toàn vào log dạng cấu trúc nhưng sau đó dashboard hiển thị nó bằng raw HTML. Kiểm soát phải được áp dụng tại giao diện dashboard, không chỉ tại nơi ghi log.

## 11. Phân quyền và cô lập dữ liệu

Stored XSS có thể được một người dùng tạo ra rồi kích hoạt trong phiên của người khác. Do đó, ngoài encoding, cần kiểm tra ai được phép tạo, sửa và xem nội dung:

- Kiểm tra quyền ghi và quyền sửa theo bản ghi, tenant và vai trò.
- Áp dụng phân tách tenant khi truy vấn và render; không để một tenant ghi nội dung vào vùng hiển thị cho tenant khác ngoài chính sách.
- Với nội dung chỉ dành cho nhân viên, không giả định mọi nhân viên đều có cùng quyền; tránh render nội dung chủ động trong trang quản trị.
- Giới hạn các hành động nhạy cảm yêu cầu xác nhận hoặc kiểm tra CSRF; không coi việc ẩn nút trên UI là phân quyền.

Phân quyền giảm ai có thể tạo hoặc xem dữ liệu, nhưng không thay thế output encoding. Một người dùng có quyền tạo bình luận hợp lệ vẫn không nên có khả năng thực thi script trong trình duyệt người khác.

## 12. Phòng vệ bổ sung

Các lớp sau giúp giảm tác động nếu một điểm render chưa được kiểm soát:

- **Content Security Policy (CSP):** giới hạn nguồn script và các hành vi script được phép; dùng nonce hoặc hash theo kiến trúc và tránh cho phép inline script tùy tiện.
- **Trusted Types:** trên trình duyệt hỗ trợ, yêu cầu dữ liệu đi vào một số DOM XSS sink phải qua policy được định nghĩa, giúp phát hiện việc gán chuỗi HTML tùy ý.
- **Cookie flags:** đặt `HttpOnly`, `Secure` và `SameSite` phù hợp để giảm khả năng truy cập cookie hoặc gửi cookie trong một số tình huống. `HttpOnly` không ngăn script thực hiện hành động thay người dùng qua phiên đang hoạt động.
- **Origin isolation:** phục vụ nội dung người dùng có thể chủ động từ origin riêng khi sản phẩm cần render file hoặc rich content có rủi ro.
- **Dependency updates:** cập nhật framework, template engine, sanitizer và thư viện UI; rà soát các helper đánh dấu nội dung là safe.

Các lớp này là defense in depth. CSP không biến `innerHTML` thành an toàn; Trusted Types không thay thế sanitizer; cookie `HttpOnly` không ngăn mọi hành động mà script cùng origin có thể thực hiện.

## 13. Kiểm thử stored XSS theo source-to-sink

Kiểm thử cần bao phủ toàn bộ vòng đời: tạo dữ liệu, lưu, đọc lại, hiển thị trong nhiều giao diện và xử lý bởi tác vụ nền. Chỉ kiểm tra response của API tạo bản ghi là chưa đủ.

Các nhóm ca kiểm thử hữu ích:

- Dữ liệu có dấu `<`, `>`, `&`, dấu nháy và chuỗi trông giống markup phải hiển thị nguyên văn ở field text.
- Dữ liệu được tạo bởi user thường phải hiển thị an toàn khi nhân viên hỗ trợ hoặc admin mở trang.
- Dữ liệu từ import, webhook, API đối tác và bản ghi cũ phải đi qua cùng kiểm soát tại sink.
- Kiểm tra `innerHTML`, `outerHTML`, `insertAdjacentHTML`, template raw output và helper HTML an toàn.
- Với rich text, kiểm thử thẻ, thuộc tính, URL scheme, entity và markup sai cấu trúc qua sanitizer.
- Kiểm tra API JSON consumer không chuyển field text thành raw HTML.
- Kiểm tra dashboard log, email preview, export/report và widget có render cùng bản ghi.
- Kiểm thử tenant isolation và quyền truy cập bản ghi.

Trong môi trường kiểm thử, dùng chuỗi đánh dấu vô hại để xác nhận dữ liệu vẫn là text hoặc bị sanitizer xử lý đúng. Không cần dựa vào payload thực thi để chứng minh parser đã tạo markup ngoài dự kiến; có thể kiểm tra DOM tree, thuộc tính, event handler và loại node được tạo.

Khi một bản ghi được cập nhật hoặc xóa, xác minh cache, search index, bản sao và bản xem trước cũng được làm mới theo chính sách. Nếu dữ liệu độc hại còn tồn tại ở một bản sao, nó có thể được render lại sau khi nguồn chính đã sửa.

## 14. Lỗi thiết kế thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Chỉ validate lúc nhận dữ liệu | Dữ liệu hợp lệ theo nghiệp vụ vẫn có thể chứa markup | Encode theo context ở mọi sink |
| Tin dữ liệu trong database là đáng tin | Nội dung do user hoặc hệ thống ngoài tạo vẫn không tin cậy | Theo dõi nguồn gốc và bảo vệ mỗi lần render |
| Lưu HTML-escaped rồi dùng ở mọi nơi | Double-encoding và sai định dạng ở JSON/email/URL | Lưu theo ngữ nghĩa, encode khi xuất |
| Dùng `innerHTML` cho bình luận hoặc tên | Trình duyệt parse dữ liệu thành markup | Dùng `textContent` hoặc template auto-escaping |
| Dùng regex để xóa thẻ script | Bỏ sót cấu trúc HTML và thuộc tính nguy hiểm | Sanitizer parser-based với allowlist |
| Sanitize một lần rồi dùng mọi context | Kết quả sanitizer chỉ phù hợp với HTML fragment theo chính sách | Chỉ dùng ở sink HTML được thiết kế; encode riêng context khác |
| Chỉ rà soát giao diện công khai | Trang admin, dashboard và báo cáo có thể render cùng dữ liệu không an toàn | Rà soát mọi consumer của dữ liệu lưu trữ |
| Dùng CSP như biện pháp sửa lỗi | CSP có thể cấu hình sai hoặc không ngăn mọi sink | Sửa source-to-sink và dùng CSP bổ sung |

## 15. Checklist triển khai

- [ ] Liệt kê nguồn tạo dữ liệu và mọi nơi dữ liệu được lưu, sao chép hoặc đồng bộ.
- [ ] Xác định tất cả điểm render: web page, admin, dashboard, email preview, report, widget và API consumer.
- [ ] Validation theo schema nghiệp vụ; không dùng blacklist ký tự như lớp chống XSS tổng quát.
- [ ] Lưu dữ liệu theo ngữ nghĩa, không HTML-encode trước khi lưu cho mọi mục đích.
- [ ] Dùng `textContent`, text node hoặc template auto-escaping cho field văn bản.
- [ ] Tránh DOM sink parse HTML với dữ liệu không tin cậy; rà soát wrapper thư viện và raw template helper.
- [ ] Nếu cần rich HTML, dùng sanitizer parser-based, allowlist thẻ/thuộc tính và chính sách URL.
- [ ] Chỉ dùng HTML đã sanitize tại HTML fragment sink; quản lý phiên bản sanitizer và chính sách.
- [ ] Có kế hoạch rà soát/migration dữ liệu cũ khi phát hiện bypass hoặc thay đổi sanitizer.
- [ ] Bảo vệ dashboard, log viewer, trang quản trị và dữ liệu import giống như giao diện công khai.
- [ ] Kiểm tra quyền tạo/sửa/xem và ranh giới tenant độc lập với encoding.
- [ ] Cân nhắc CSP, Trusted Types, cookie flags và origin isolation như lớp bổ sung.
- [ ] Kiểm thử vòng đời lưu-truy xuất-render, cache/index, role khác nhau và mọi consumer của dữ liệu.
- [ ] Không ghi payload nhạy cảm hoặc nội dung không cần thiết vào log khi điều tra.

Stored XSS không nằm riêng ở nơi nhận dữ liệu hay nơi lưu dữ liệu; nó hình thành trên đường đi từ nguồn không tin cậy đến một sink diễn giải sai context. Hãy giữ dữ liệu ở dạng giá trị trong storage, render text bằng API văn bản, và chỉ cho phép rich HTML qua sanitizer có chính sách. Khi mọi giao diện — đặc biệt admin, dashboard và báo cáo — đều được kiểm tra theo source-to-sink path, dữ liệu lưu trữ lâu dài sẽ không trở thành mã thực thi ngoài dự kiến.
