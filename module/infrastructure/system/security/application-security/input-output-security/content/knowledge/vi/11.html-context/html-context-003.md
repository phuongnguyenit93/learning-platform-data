# Không chèn dữ liệu vào raw HTML nếu không cần

Raw HTML là chuỗi được đưa cho trình duyệt hoặc HTML parser để phân tích thành phần tử, thuộc tính và nội dung. Khi ứng dụng nối dữ liệu không tin cậy vào chuỗi HTML rồi đưa chuỗi đó vào một sink như `innerHTML`, dữ liệu có thể thoát khỏi vai trò văn bản và trở thành markup hoặc nội dung chủ động. Cách phòng vệ đơn giản và hiệu quả nhất cho phần lớn giao diện là không dựng HTML từ chuỗi: tạo phần tử bằng DOM API và đặt dữ liệu bằng `textContent`.

Trong kiểm soát input/output của ứng dụng, lựa chọn giữa văn bản và raw HTML là một quyết định về ranh giới tin cậy. Nếu chức năng chỉ cần hiển thị tên, mô tả, bình luận hoặc thông báo, dữ liệu nên được xử lý như văn bản. Chỉ khi sản phẩm thực sự cần nội dung HTML có định dạng mới nên cho phép markup, và khi đó phải áp dụng sanitizer HTML theo chính sách được xác định.

## 1. Raw HTML khiến dữ liệu trở thành cú pháp

HTML parser không biết chuỗi nào đến từ người dùng và chuỗi nào do ứng dụng tạo. Khi nhận raw HTML, parser diễn giải toàn bộ chuỗi theo cú pháp HTML. Nếu dữ liệu người dùng nằm trong chuỗi đó, các ký tự như dấu mở thẻ, dấu nháy hoặc thuộc tính sự kiện có thể làm thay đổi cấu trúc dự kiến.

Ví dụ không an toàn:

~~~js
const cardHtml = `<p class="name">${userDisplayName}</p>`;
container.innerHTML = cardHtml;
~~~

Nếu `userDisplayName` chứa markup, trình duyệt sẽ parse markup đó thay vì chỉ hiển thị các ký tự. Khi nội dung chủ động được thực thi trong phiên của người xem, hậu quả có thể là cross-site scripting (XSS).

Vấn đề không chỉ xuất hiện khi input được phản chiếu ngay sau khi gửi. Nội dung có thể được lưu vào database, cache, ticket hoặc hồ sơ rồi được hiển thị cho người dùng khác sau đó. Một giá trị ban đầu trông như dữ liệu bình thường vẫn có thể trở thành stored XSS khi một trang quản trị hoặc trang báo cáo đưa nó vào raw HTML.

## 2. Ưu tiên DOM API để tạo giao diện

Khi cần hiển thị văn bản, hãy tạo phần tử và gán `textContent`. API này tạo text node; trình duyệt hiển thị ký tự thay vì parse chúng thành markup.

~~~js
const paragraph = document.createElement('p');
paragraph.className = 'name';
paragraph.textContent = userDisplayName;
container.replaceChildren(paragraph);
~~~

Có thể tạo cấu trúc phức tạp bằng các phần tử cố định và đặt dữ liệu vào từng node:

~~~js
const item = document.createElement('li');
const title = document.createElement('strong');
const description = document.createElement('span');

title.textContent = product.name;
description.textContent = product.description;

item.append(title, description);
list.append(item);
~~~

Cấu trúc HTML do ứng dụng kiểm soát; các giá trị `product.name` và `product.description` luôn được thêm dưới dạng văn bản. Cách làm này cũng giúp tách logic tạo giao diện khỏi dữ liệu, dễ kiểm tra và bảo trì hơn.

Các API phù hợp khác gồm `document.createTextNode`, `append`, `appendChild`, `replaceChildren` và các thuộc tính form như `input.value`. Với nội dung cần hiển thị nguyên văn, `textContent` thường là lựa chọn rõ ràng nhất.

### Những sink cần nhận diện

| API hoặc mẫu sử dụng | Cách trình duyệt xử lý | Khuyến nghị |
|---|---|---|
| `textContent` | Đặt nội dung dạng text | Ưu tiên cho dữ liệu văn bản |
| `createTextNode` | Tạo text node | An toàn để thêm văn bản vào DOM |
| `innerHTML` | Parse chuỗi thành HTML | Tránh với dữ liệu không tin cậy |
| `outerHTML` | Parse và thay thế phần tử bằng HTML | Không ghép input vào chuỗi |
| `insertAdjacentHTML` | Parse chuỗi thành HTML tại vị trí chỉ định | Tránh nếu không cần markup |
| `document.write` | Ghi chuỗi vào luồng HTML của tài liệu | Tránh trong ứng dụng hiện đại |
| `Range.createContextualFragment` | Parse chuỗi thành fragment theo context | Chỉ dùng với HTML đã được kiểm soát và làm sạch |

Không chỉ tìm đúng tên thuộc tính `innerHTML`. Thư viện giao diện, helper template và wrapper có thể ẩn các sink này bên dưới API cấp cao hơn. Khi review, lần theo dữ liệu tới điểm cuối cùng mà HTML parser nhận chuỗi.

## 3. Thuộc tính DOM cũng cần đúng ngữ nghĩa

Không phải mọi thao tác DOM đều an toàn chỉ vì không dùng `innerHTML`. Cần phân biệt thuộc tính nhận văn bản với thuộc tính có ngữ nghĩa đặc biệt.

- Dùng `textContent` cho nội dung hiển thị.
- Dùng `value` cho giá trị input hoặc textarea.
- Dùng `classList.add/remove/toggle` cho class đã được ứng dụng kiểm soát.
- Dùng `addEventListener` để đăng ký xử lý sự kiện; không tạo thuộc tính `onclick` từ chuỗi.
- Với `href`, `src` hoặc URL điều hướng, parse URL và kiểm tra scheme/host theo chính sách trước khi gán.
- Không cho dữ liệu tùy ý quyết định tên thuộc tính, tên thẻ, event handler hoặc CSS.

Ví dụ đặt liên kết:

~~~js
const link = document.createElement('a');
link.textContent = label;

const target = new URL(userProvidedUrl);
if (target.protocol !== 'https:' || target.hostname !== 'docs.example.com') {
  throw new Error('URL is not allowed');
}

link.href = target.href;
~~~

Việc gán `href` bằng property tránh dựng HTML string, nhưng bản thân URL vẫn phải qua kiểm tra chính sách. HTML encoding không thể biến một scheme nguy hiểm thành URL được phép.

Tương tự, không đưa input vào `style`, CSS selector, thuộc tính sự kiện hoặc các thuộc tính có khả năng kích hoạt tải tài nguyên mà không kiểm soát ngữ nghĩa. Nếu cần chọn một kiểu hiển thị, ánh xạ một giá trị enum đã allowlist sang class CSS cố định.

## 4. Template engine: giữ template cố định, truyền dữ liệu riêng

Server-side template engine thường có cơ chế auto-escaping để mã hóa dữ liệu khi đặt vào HTML text hoặc một số vị trí thuộc tính được hỗ trợ. Hãy dùng chế độ escape mặc định và truyền dữ liệu qua biến template:

~~~text
render('profile-template', {
  displayName: user.displayName
});
~~~

Template do ứng dụng kiểm soát có thể chứa markup cố định, còn `displayName` được engine escape theo context hỗ trợ. Tránh ghép input vào template source rồi biên dịch template đó; khi ấy dữ liệu có thể được diễn giải thành expression hoặc chỉ thị template.

Không tắt auto-escaping chỉ để hiển thị được dấu ngoặc nhọn hoặc thẻ HTML trong một trường. Nếu cần hiển thị văn bản có ký tự đặc biệt, cơ chế escaping mặc định sẽ hiển thị chúng như văn bản. Nếu cần cho phép một phần HTML, hãy dùng sanitizer có chính sách và chỉ đánh dấu kết quả là HTML an toàn tại đúng sink.

Auto-escaping không phải lúc nào cũng hiểu mọi context lồng nhau. Dữ liệu được đặt trong JavaScript, CSS, URL, JSON hoặc một thuộc tính đặc biệt cần cách xử lý riêng. Tránh nhúng dữ liệu trực tiếp vào script nội tuyến; ưu tiên endpoint JSON và API DOM.

## 5. Khi sản phẩm thực sự cần HTML do người dùng cung cấp

Một số chức năng có nhu cầu hợp lệ cho phép định dạng nội dung, chẳng hạn trình soạn thảo bài viết, mô tả có danh sách, hoặc bình luận hỗ trợ liên kết. Khi đó, việc loại bỏ hoàn toàn HTML có thể làm mất chức năng. Cần xác định một tập con HTML cho phép và dùng thư viện sanitizer dựa trên parser HTML để loại bỏ cấu trúc không được phép.

Chính sách sanitizer nên quy định rõ:

- Thẻ được phép, ví dụ `p`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote` và `a`.
- Thuộc tính được phép trên từng thẻ; loại bỏ event handler như `onclick`, `onerror` và các thuộc tính không cần thiết.
- Scheme URL được phép trong `href`; từ chối scheme thực thi hoặc scheme không thuộc chính sách.
- Có cho phép ảnh, iframe, SVG, CSS, nhúng media hoặc form hay không; mỗi loại mở rộng bề mặt tấn công.
- Cách xử lý markup sai cấu trúc, comment, namespace và nội dung lồng nhau.
- Phiên bản thư viện, cấu hình và cách cập nhật khi phát hiện bypass mới.

Không viết sanitizer bằng regex hoặc bằng cách tìm rồi xóa các chuỗi như `script`. HTML có quy tắc phân tích cú pháp, entity, thuộc tính và namespace phức tạp. Một bộ lọc văn bản tự viết thường bỏ sót cách parser diễn giải thực tế.

Ví dụ với DOMPurify:

~~~js
import DOMPurify from 'dompurify';

const cleanHtml = DOMPurify.sanitize(userProvidedHtml, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title']
});

container.innerHTML = cleanHtml;
~~~

Ví dụ minh họa một allowlist nhỏ. Chính sách thực tế cần kiểm tra URL trong liên kết, cấu hình theo phiên bản thư viện và kiểm thử trên các trình duyệt hỗ trợ. Chỉ dùng kết quả sanitizer cho HTML fragment tại sink đã thiết kế. Không tái sử dụng chuỗi đã sanitize như JavaScript, CSS, URL, SQL hoặc shell.

Sanitization không phải output encoding phổ quát. HTML fragment sau khi làm sạch vẫn cần được giữ trong đúng context HTML; nếu đặt nó vào thuộc tính HTML, script hoặc một ngôn ngữ khác, phải áp dụng quy tắc của context mới.

## 6. Lưu dữ liệu theo ngữ nghĩa, xử lý ở điểm xuất

Không nên HTML-encode mọi input ngay khi nhận rồi lưu chuỗi đã escape vào database. Một giá trị có thể được dùng trong HTML, JSON, email, báo cáo hoặc ứng dụng di động; mỗi nơi có context khác nhau. Encode sớm có thể tạo double-encoding, làm tìm kiếm khó khăn và khiến dữ liệu bị trộn với một định dạng đầu ra.

Thông thường, hãy lưu dữ liệu theo ngữ nghĩa nghiệp vụ sau khi parse, canonicalize và validation cần thiết. Khi xuất ra, chọn API hoặc encoder phù hợp với sink:

| Đích sử dụng | Cách xử lý |
|---|---|
| Nội dung HTML dạng text | `textContent` hoặc template auto-escaping |
| HTML fragment có định dạng | Sanitizer HTML theo allowlist, chỉ dùng tại sink HTML fragment |
| JSON response | JSON serializer chuẩn; kiểm soát trường được phép trả về |
| URL query/path | URL API và encoder cho từng component; kiểm tra scheme/host khi là URL đích |
| JavaScript | Tránh ghép chuỗi vào script; dùng dữ liệu JSON qua cơ chế nhúng an toàn hoặc endpoint riêng |
| SQL | Prepared statement hoặc parameterized query |
| Shell | Executable cố định và danh sách đối số riêng; tránh shell command string |

Một chuỗi đã được validation về độ dài hoặc định dạng vẫn không mặc nhiên an toàn cho HTML. Validation xác nhận hợp đồng dữ liệu; DOM API, sanitizer và output encoding giữ dữ liệu ở vai trò phù hợp với context đầu ra.

## 7. XSS có thể xuất hiện ở nhiều thời điểm

Việc tránh raw HTML giúp giảm rủi ro ở cả ba dạng XSS thường gặp:

- **Reflected XSS:** input trong request được phản chiếu ngay vào response HTML. Dùng template auto-escaping hoặc DOM API để hiển thị dưới dạng text.
- **Stored XSS:** input được lưu rồi hiển thị cho người dùng khác. Mọi điểm hiển thị phải dùng sink an toàn, kể cả trang quản trị, dashboard, email preview và báo cáo.
- **DOM-based XSS:** JavaScript phía client lấy dữ liệu từ URL, fragment, storage, message hoặc API rồi đưa vào sink HTML. Tránh `innerHTML` và các API parse HTML với dữ liệu đó.

Một trường đã được làm sạch ở màn hình nhập vẫn có thể trở nên nguy hiểm khi một màn hình khác dùng raw HTML. Kiểm soát cần nằm ở điểm sử dụng cuối, vì ứng dụng có thể có nhiều đường xuất dữ liệu.

## 8. Phòng vệ bổ sung

Các lớp sau giúp giảm tác động nếu một sink HTML không an toàn còn tồn tại:

- **Content Security Policy (CSP):** giới hạn nguồn script và các hành vi script được phép; cấu hình nonce hoặc hash phù hợp với kiến trúc.
- **Trusted Types:** trên trình duyệt hỗ trợ, yêu cầu dữ liệu đưa vào một số DOM XSS sink phải đi qua policy được định nghĩa, giúp phát hiện và kiểm soát việc gán chuỗi HTML.
- **Sandbox và origin isolation:** phục vụ nội dung người dùng có thể chủ động từ origin riêng, giới hạn quyền truy cập cookie và tài nguyên của ứng dụng chính.
- **Dependency hygiene:** cập nhật sanitizer, template engine và thư viện UI; rà soát các helper đánh dấu HTML là “safe”.

Các lớp này bổ sung cho việc dùng API đúng. CSP không làm cho `innerHTML` trở nên an toàn; Trusted Types không thay thế validation hay sanitizer; một sanitizer lỗi thời vẫn có thể có bypass.

## 9. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách làm phù hợp |
|---|---|---|
| Nối input vào template string rồi gán `innerHTML` | Input có thể trở thành markup hoặc nội dung chủ động | Tạo node bằng DOM API và gán `textContent` |
| Dùng `innerHTML` chỉ để cập nhật một đoạn text | Mở parser HTML dù chức năng chỉ cần văn bản | Dùng `textContent`, `value` hoặc `createTextNode` |
| Dùng regex để xóa thẻ hoặc từ `script` | Bỏ sót cú pháp và cách parser diễn giải khác | Dùng sanitizer HTML parser-based với allowlist |
| Tắt auto-escaping trong template | Dữ liệu không tin cậy có thể thành HTML | Giữ auto-escaping; sanitizer nếu thật sự cần rich HTML |
| Tin mọi thuộc tính DOM đều an toàn | `href`, `src`, `style` và event handler có ngữ nghĩa riêng | Dùng property phù hợp, allowlist và kiểm tra URL |
| Sanitize một lần rồi dùng ở mọi nơi | Kết quả chỉ phù hợp với một context HTML cụ thể | Xử lý tại từng sink theo đúng context |
| HTML-encode dữ liệu khi lưu | Double-encoding và trộn dữ liệu với định dạng đầu ra | Lưu theo ngữ nghĩa, encode khi xuất |
| Chỉ kiểm tra trang người dùng cuối | Trang quản trị hoặc tác vụ khác có thể render cùng dữ liệu không an toàn | Rà soát tất cả source-to-sink path |

## 10. Kiểm thử và review

Với mỗi field không tin cậy, lập danh sách nơi dữ liệu được hiển thị. Kiểm tra cả response server-rendered lẫn DOM được tạo ở client, bao gồm các màn hình nội bộ và luồng dữ liệu đã lưu.

Các nhóm kiểm thử hữu ích:

- Văn bản chứa `<`, `>`, `&`, dấu nháy đơn/kép và chuỗi trông giống thẻ HTML phải hiển thị nguyên văn khi chức năng chỉ cần text.
- Nội dung lưu trữ phải tiếp tục hiển thị như văn bản khi mở bằng tài khoản khác hoặc trang quản trị.
- Kiểm tra mọi sink như `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` và wrapper thư viện.
- Kiểm tra URL trong `href`/`src`, event handler, thuộc tính style và tên thuộc tính động theo chính sách.
- Với rich HTML, kiểm thử thẻ, thuộc tính, URL scheme, markup lỗi cấu trúc, entity và nội dung lồng nhau qua sanitizer.
- Kiểm tra template có auto-escaping và không cho input điều khiển template source hoặc helper có quyền cao.
- Kiểm tra CSP và Trusted Types ở chế độ báo cáo/thực thi phù hợp để tìm sink chưa được kiểm soát.

Trong code review, hỏi: chức năng có thật sự cần HTML không? Nếu không, tại sao dùng parser HTML thay vì text API? Nếu có, chính sách markup cho phép những gì, thư viện sanitizer nào chịu trách nhiệm, và kết quả chỉ đi đến sink nào? Câu trả lời phải gắn với từng đường dữ liệu cụ thể.

## 11. Checklist triển khai

- [ ] Mặc định hiển thị dữ liệu không tin cậy bằng `textContent`, text node hoặc template auto-escaping.
- [ ] Tránh ghép dữ liệu vào `innerHTML`, `outerHTML`, `insertAdjacentHTML` và `document.write`.
- [ ] Tạo phần tử và thuộc tính cố định bằng DOM API; không để input quyết định tag, event handler hoặc tên thuộc tính.
- [ ] Kiểm tra scheme/host trước khi gán URL vào `href` hoặc `src`.
- [ ] Giữ template source do ứng dụng kiểm soát và bật auto-escaping.
- [ ] Chỉ nhận rich HTML khi có yêu cầu sản phẩm rõ ràng; dùng sanitizer parser-based với allowlist.
- [ ] Chỉ dùng HTML đã sanitize ở đúng HTML fragment sink; không tái sử dụng nó cho context khác.
- [ ] Lưu dữ liệu theo ngữ nghĩa; encode hoặc sanitize tại điểm xuất phù hợp.
- [ ] Rà soát mọi nơi hiển thị dữ liệu đã lưu, kể cả trang quản trị, email và báo cáo.
- [ ] Cân nhắc CSP, Trusted Types và origin isolation như lớp phòng vệ bổ sung.
- [ ] Kiểm thử các sink, nội dung Unicode/ký tự đặc biệt, stored/reflected/DOM XSS và các biến thể markup.

Khi giao diện chỉ cần văn bản, dùng API văn bản để trình duyệt không phải parse input thành HTML. Khi chức năng thật sự cần rich HTML, giới hạn tập markup và làm sạch bằng sanitizer chuyên dụng. Quyết định này giữ ranh giới rõ ràng giữa dữ liệu và cú pháp, giảm đáng kể bề mặt XSS và giúp mọi điểm xuất dữ liệu có thể được review theo đúng context.
