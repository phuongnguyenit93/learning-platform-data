# CSP bổ trợ nhưng không thay thế sanitizer

Content Security Policy (CSP) và HTML sanitizer đều giúp giảm rủi ro cross-site scripting (XSS), nhưng chúng giải quyết hai vấn đề khác nhau. Sanitizer phân tích nội dung HTML không tin cậy và loại bỏ hoặc biến đổi cấu trúc không được phép trước khi ứng dụng đưa nội dung vào DOM. CSP là policy do trình duyệt thực thi để giới hạn những nguồn tài nguyên và hành vi mà trang được phép sử dụng, chẳng hạn script nào được chạy, frame nào được nhúng hoặc nơi form được gửi đến.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **HTML upload và rich content** và tập trung vào ranh giới giữa hai lớp bảo vệ. Khi sản phẩm cho phép tải lên hoặc hiển thị rich HTML, ứng dụng vẫn phải sanitize theo allowlist và output context. CSP bổ sung một lớp hạn chế tác động nếu một lỗi khác lọt qua; CSP không làm cho HTML độc hại trở thành HTML an toàn và không loại bỏ các node, attribute hoặc URL nguy hiểm khỏi nội dung.

## 1. Hai cơ chế, hai mục tiêu

| Cơ chế | Câu hỏi mà nó trả lời | Phạm vi chính |
|---|---|---|
| HTML sanitizer | Nội dung HTML nào được phép tồn tại trong kết quả? | Tag, attribute, namespace, URL, cấu trúc và markup được giữ lại. |
| Content Security Policy | Trình duyệt được phép tải hoặc thực thi những gì trên trang? | Script, style, image, frame, connection, form destination, object và các capability khác. |

Sanitizer hoạt động trên dữ liệu trước khi đưa vào HTML sink. CSP được gửi qua HTTP response header hoặc meta policy và được browser áp dụng khi xử lý tài liệu. Sanitizer thay đổi nội dung; CSP giới hạn hành vi của tài liệu trong browser.

Ví dụ, sanitizer có thể loại bỏ một event-handler attribute khỏi rich text. CSP với script-src không cho phép inline script có thể chặn một số inline event handler còn sót lại. Nhưng nếu ứng dụng chỉ bật CSP mà vẫn đưa raw HTML vào innerHTML, DOM vẫn có thể chứa markup ngoài ý muốn: liên kết giả mạo, form, nội dung nhúng, thuộc tính điều hướng hoặc cấu trúc gây nhầm lẫn. Policy có thể chặn một số hành vi thực thi nhưng không biến DOM đó thành nội dung đúng theo nghiệp vụ.

**Quy tắc thiết kế:** sanitize nội dung theo allowlist trước khi dùng HTML sink; dùng CSP như defense-in-depth để giới hạn khả năng thực thi và tải tài nguyên nếu một lớp khác có lỗi.

## 2. Vì sao CSP không thay thế sanitizer?

CSP không phải một HTML parser hoặc bộ làm sạch markup. Nó không duyệt từng node để quyết định tag nào hợp lệ với tính năng rich text. Một CSP tốt có thể ngăn script không được phép chạy, nhưng không nhất thiết ngăn:

- Một phần tử HTML giả mạo giao diện hoặc nội dung trong trang.
- Một liên kết điều hướng người dùng đến website không đáng tin.
- Một form được tạo ngoài ý muốn nếu policy form-action chưa giới hạn.
- Nội dung nhúng hoặc frame nếu frame/object policy chưa chặt.
- Hình ảnh hoặc tài nguyên ngoài ý muốn nếu img-src cho phép nguồn rộng.
- Rò rỉ dữ liệu qua navigation, URL, form hoặc endpoint được policy cho phép.
- HTML sai cấu trúc hoặc markup làm thay đổi layout và trải nghiệm người dùng.
- Một lỗ hổng DOM XSS ở sink khác mà CSP không bao phủ hoặc policy có ngoại lệ.

Ngược lại, sanitizer cũng không thay thế CSP. Sanitizer có thể có lỗi parser, cấu hình allowlist quá rộng hoặc bị bỏ qua ở một call site. CSP giới hạn một số đường thực thi ngay cả khi markup không an toàn lọt vào DOM.

Hai lớp có thể bổ sung nhau, nhưng không cộng gộp thành một bảo đảm tuyệt đối. Cần xác định threat model, các sink thực tế và policy của browser hỗ trợ.

## 3. Sanitizer bảo vệ nội dung rich HTML như thế nào?

Khi sản phẩm cần cho phép định dạng như đoạn văn, danh sách, liên kết hoặc nhấn mạnh, dùng sanitizer HTML chuyên dụng dựa trên parser. Policy nên cho phép đúng những cấu trúc mà tính năng cần, ví dụ:

- Tag văn bản như p, br, strong, em, ul, ol và li.
- Một số heading nếu sản phẩm cần cấu trúc tài liệu.
- Link với href được kiểm tra scheme và thuộc tính bổ sung theo policy.
- Các attribute trình bày thật sự cần thiết, không giữ mọi attribute từ nguồn.

Mặc định loại bỏ script, event handler, các tag nhúng không cần thiết, attribute có thể thực thi và namespace không được hỗ trợ. Nếu sản phẩm không cần SVG, MathML, iframe, style hoặc custom elements, đừng đưa chúng vào allowlist.

Ví dụ minh họa với DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "ul", "ol", "li", "a"
  ],
  ALLOWED_ATTR: ["href", "title"]
});

richContentContainer.innerHTML = cleanHtml;
~~~

Đây là cấu hình mẫu cho một tính năng rich text đơn giản, không phải cấu hình phù hợp với mọi sản phẩm. Cần xác minh URL policy của thư viện, phiên bản sanitizer, DOM implementation và browser mục tiêu. Nếu tính năng cần thêm tag hoặc attribute, bổ sung từng mục sau khi đánh giá semantics và có regression test. Không nới allowlist chỉ để một nội dung cũ hiển thị giống trước.

### 3.1. Sanitizer phải chạy đúng vị trí trong pipeline

Một luồng an toàn có thể gồm:

1. Nhận nội dung upload hoặc rich text với giới hạn kích thước.
2. Decode theo encoding đã công bố và từ chối dữ liệu malformed.
3. Kiểm tra định dạng và quy tắc nghiệp vụ.
4. Sanitize bằng thư viện được duy trì, theo allowlist của sản phẩm.
5. Lưu nội dung gốc ở vùng không được render trực tiếp nếu nghiệp vụ cần giữ bản gốc; lưu sanitized representation hoặc tạo lại từ bản gốc bằng phiên bản sanitizer hiện hành.
6. Khi hiển thị, bảo đảm kết quả cuối vẫn đi qua đúng pipeline và được đưa vào đúng HTML context.

Không sửa chuỗi sau sanitize bằng cách nối raw markup, thay thế text thành HTML hoặc thêm attribute tùy tiện. Nếu nội dung được chuyển đổi sau bước sanitize, thay đổi đó có thể làm mất bảo đảm của sanitizer. Khi cần bổ sung cấu trúc, tạo DOM node bằng API an toàn hoặc chạy lại sanitizer trên toàn bộ kết quả theo policy.

### 3.2. Sanitizer không phải encoder cho mọi context

Sanitizer HTML chỉ phù hợp khi sản phẩm cần cho phép một tập HTML cụ thể. Không dùng kết quả sanitizer để:

- Nội suy vào JavaScript string hoặc script source.
- Đặt vào CSS hoặc style string.
- Dùng làm SQL, shell command hoặc header value.
- Bỏ qua URL validation ở navigation hoặc server-side fetch.
- Đưa vào attribute khác với context mà thư viện hỗ trợ.

Nếu nội dung chỉ cần hiển thị như văn bản, dùng textContent hoặc template auto-escaping; không cần sanitizer rồi innerHTML. Nếu URL được tạo từ nội dung, parse và áp dụng allowlist scheme/origin riêng. Mỗi sink cần cách xử lý đúng semantics của nó.

## 4. CSP giới hạn hành vi của tài liệu

CSP là một tập directive. Mỗi directive kiểm soát một nhóm resource hoặc hành vi. Policy nên được gửi bằng HTTP response header vì cách này áp dụng sớm trong quá trình xử lý tài liệu và hỗ trợ đầy đủ hơn meta policy. Meta CSP có một số giới hạn và không hỗ trợ mọi directive; nếu có thể, cấu hình tại server hoặc edge.

Một số directive thường dùng:

| Directive | Mục đích |
|---|---|
| default-src | Nguồn mặc định cho các directive fetch chưa được chỉ định riêng. |
| script-src | Nguồn script và các điều kiện cho phép script thực thi. |
| script-src-elem / script-src-attr | Policy riêng cho script element và event-handler attribute khi browser hỗ trợ. |
| style-src | Nguồn stylesheet và inline style theo policy. |
| img-src | Nguồn hình ảnh. |
| font-src | Nguồn font. |
| connect-src | Nguồn cho fetch, XHR, WebSocket, EventSource và một số kết nối khác. |
| frame-src | Nguồn frame mà trang được phép tải. |
| frame-ancestors | Những origin được phép nhúng trang hiện tại. |
| object-src | Nguồn object/embed; thường đặt none nếu không cần. |
| base-uri | Hạn chế URL cơ sở mà phần tử base có thể thiết lập. |
| form-action | Đích mà form trên trang được phép gửi đến. |
| upgrade-insecure-requests | Yêu cầu browser nâng các URL HTTP phù hợp lên HTTPS. |

Directive không được chỉ định có thể chịu ảnh hưởng của default-src tùy loại directive; một số directive như base-uri, form-action và frame-ancestors cần được cấu hình riêng. Không giả định default-src 'self' đã bao phủ mọi hành vi quan trọng.

### 4.1. Ví dụ CSP cơ bản

Một policy khởi đầu cho ứng dụng không cần plugin hoặc inline script có thể là:

~~~http
Content-Security-Policy:
  default-src 'self';
  base-uri 'self';
  object-src 'none';
  frame-ancestors 'none';
  form-action 'self';
  img-src 'self' data:;
  style-src 'self';
  script-src 'self';
  connect-src 'self'
~~~

Đây là ví dụ để minh họa các nhóm directive, không phải policy có thể sao chép nguyên trạng vào mọi sản phẩm. Ứng dụng có thể cần CDN, API origin khác, font hoặc image service; hãy khai báo nguồn chính xác cần thiết. Tránh thêm wildcard hoặc scheme source rộng chỉ để hết lỗi console. Đặt frame-ancestors theo nhu cầu nhúng thực tế; nếu sản phẩm cần được nhúng bởi một portal, allowlist origin cụ thể thay vì mở cho mọi site.

### 4.2. Nonce và hash cho script

Với ứng dụng cần script inline, CSP có thể cho phép script cụ thể bằng nonce ngẫu nhiên cho từng response hoặc hash của nội dung script tĩnh. Nonce phải được sinh bằng nguồn ngẫu nhiên mật mã, thay đổi theo response và không thể đoán; cùng nonce được đặt trong header policy và script element do server tạo.

Ví dụ dạng policy:

~~~http
Content-Security-Policy: script-src 'nonce-{random-per-response}' 'strict-dynamic'; object-src 'none'; base-uri 'self'
~~~

Chuỗi placeholder ở trên phải được thay bằng nonce thực được tạo cho response; không dùng một nonce cố định trong source code hoặc cấu hình dùng chung. Nonce không phải cách đánh dấu HTML do người dùng gửi là đáng tin. Chỉ script do ứng dụng kiểm soát mới được gắn nonce. Không lấy nonce từ input, database hoặc rich content.

Hash phù hợp với script inline tĩnh, có nội dung ổn định. Khi nội dung thay đổi, hash phải được cập nhật. Không dùng unsafe-inline như cách giải quyết nhanh nếu mục tiêu là chặn inline script và event handler.

### 4.3. Tránh policy quá rộng

Các nguồn như unsafe-inline, unsafe-eval, wildcard host hoặc scheme rộng làm giảm đáng kể hiệu quả CSP. Một số ứng dụng legacy cần ngoại lệ trong giai đoạn chuyển đổi; hãy đo lường, lập kế hoạch loại bỏ và giới hạn ngoại lệ vào phạm vi nhỏ nhất có thể.

Không đưa domain CDN vào script-src chỉ vì trang đang tải một ảnh từ CDN. Mỗi directive cần đúng nguồn theo loại tài nguyên. Nếu script bên thứ ba được phép, đánh giá supply chain, quyền của script và khả năng script đó tải thêm script khác. Dùng Subresource Integrity cho tài nguyên tĩnh bên thứ ba khi phù hợp, cùng với CSP nguồn cụ thể.

## 5. CSP và rich content: một lớp bổ sung

Khi render rich HTML do người dùng gửi, CSP của trang chính có thể giới hạn script và resource, nhưng nội dung vẫn ở cùng DOM và cùng origin với ứng dụng. Nếu sanitizer có bypass, một node không mong muốn có thể ảnh hưởng giao diện hoặc tương tác với các chức năng khác dù CSP chặn một số script.

Với nội dung có mức rủi ro cao hoặc cần hỗ trợ HTML rộng, cân nhắc cô lập nội dung:

- Phục vụ nội dung trên một origin riêng không chia sẻ cookie hoặc quyền xác thực với ứng dụng chính.
- Dùng iframe sandbox với quyền tối thiểu; chỉ bật capability thực sự cần thiết.
- Không đặt allow-same-origin cùng allow-scripts một cách tùy tiện vì kết hợp này có thể làm giảm đáng kể isolation tùy cấu trúc origin.
- Áp CSP riêng cho origin nội dung, với script-src 'none', object-src 'none' và các directive khác phù hợp nếu nội dung chỉ cần hiển thị.
- Đặt X-Content-Type-Options: nosniff và Content-Disposition phù hợp cho loại file upload không cần render inline.
- Không cho nội dung upload truy cập API nội bộ bằng cookie hoặc credential của ứng dụng chính.

Iframe sandbox và origin isolation là biện pháp kiến trúc bổ sung. Chúng không thay thế sanitizer nếu sản phẩm muốn hiển thị nội dung ngay trong DOM của ứng dụng chính. Nếu nội dung được render trong iframe, vẫn cần kiểm tra URL, sandbox flags, postMessage origin và dữ liệu trao đổi giữa frame với parent.

## 6. CSP không bảo vệ mọi dạng injection hoặc rò rỉ

CSP tập trung vào hành vi của browser, nhất là tải và thực thi resource. Nó không phải biện pháp chung cho mọi injection:

- Không ngăn SQL injection, shell injection hoặc template injection phía server.
- Không xác thực dữ liệu nghiệp vụ hoặc quyền truy cập object.
- Không ngăn path traversal hoặc file overwrite trên server.
- Không tự kiểm tra URL redirect hoặc SSRF khi backend fetch URL.
- Không loại bỏ nội dung giả mạo, link lừa đảo hoặc markup gây sai giao diện.
- Không thay thế output encoding trong HTML, attribute, JavaScript, URL hoặc JSON.
- Không ngăn mọi cách rò rỉ dữ liệu qua URL, form, image hoặc endpoint được policy cho phép.

Ví dụ, form-action 'self' giới hạn nơi form gửi dữ liệu, nhưng không xác nhận người dùng có quyền thực hiện hành động hoặc dữ liệu form hợp lệ. connect-src giới hạn kết nối từ browser, nhưng không thay thế kiểm tra authorization của API. CSP cần được xem là policy browser, không phải policy nghiệp vụ.

## 7. Cấu hình CSP cho rich-content và upload delivery

Nội dung rich HTML trong trang chính và file upload được tải trực tiếp có thể cần policy khác nhau:

| Tình huống | Cách xử lý |
|---|---|
| Rich text hiển thị trong trang ứng dụng | Sanitize bằng allowlist nhỏ, sau đó dùng HTML sink có kiểm soát; áp CSP nghiêm cho trang ứng dụng. |
| Nội dung HTML cần preview | Ưu tiên origin riêng và iframe sandbox; sanitizer vẫn áp dụng theo policy preview. |
| Tệp HTML người dùng tải lên nhưng không cần preview | Phục vụ như attachment hoặc qua origin riêng; không render inline trong origin ứng dụng. |
| Hình ảnh upload | Kiểm tra định dạng và kích thước; phục vụ qua image pipeline/origin phù hợp, CSP img-src chỉ cho nguồn cần thiết. |
| SVG upload | Xử lý như active content nếu có thể; rasterize hoặc phục vụ cô lập theo policy, không mặc định tin là ảnh vô hại. |
| PDF hoặc tài liệu có nội dung active | Dùng viewer/sandbox hoặc download attachment theo threat model; không dựa riêng vào CSP của trang cha. |

Không cho phép browser render mọi file upload trong cùng origin với ứng dụng đã đăng nhập. Một file HTML được phục vụ cùng origin có thể có quyền truy cập tài nguyên của origin đó tùy cách triển khai. Tách origin và cookie scope là lớp bảo vệ quan trọng cho nội dung upload.

## 8. Triển khai CSP theo giai đoạn

Một CSP quá nghiêm có thể làm hỏng ứng dụng hợp lệ; một CSP quá rộng có thể gần như không giảm rủi ro. Triển khai có đo lường:

1. Kiểm kê script, style, image, font, frame, API connection và form destination mà ứng dụng thật sự cần.
2. Tạo policy ban đầu với nguồn cụ thể; tránh wildcard và ngoại lệ rộng.
3. Triển khai Content-Security-Policy-Report-Only để thu thập vi phạm mà chưa chặn, nếu môi trường hỗ trợ.
4. Phân loại report: code hợp lệ, dependency bên thứ ba, inline script cũ, nội dung không tin cậy hoặc report giả.
5. Sửa code để dùng external script, nonce/hash, safe DOM API và resource origin được quản lý.
6. Kiểm thử staging và các luồng sản phẩm quan trọng.
7. Chuyển dần sang enforcing policy; theo dõi lỗi và có kế hoạch cập nhật khi dependency thay đổi.

Report-Only không thực thi việc chặn. Nó giúp phát hiện nơi policy sẽ ảnh hưởng trước khi enforce, nhưng báo cáo có thể chứa URL hoặc dữ liệu nhạy cảm; endpoint nhận report phải được bảo vệ và giới hạn kích thước/tần suất. Không dựa hoàn toàn vào report vì không phải mọi browser hoặc mọi đường chạy đều gửi báo cáo.

### 8.1. Đọc CSP violation report

Khi nhận report, cần xác định:

- Directive nào vi phạm, ví dụ script-src, img-src hoặc connect-src.
- Resource hoặc inline action nào bị chặn.
- Trang/route và release đang chạy.
- Nguồn vi phạm có thuộc ứng dụng, dependency hay nội dung không tin cậy không.
- Vi phạm là behavior hợp lệ cần policy cụ thể hay một đường tải không được phép.

Không thêm nguồn vào allowlist chỉ để làm report biến mất. Xác minh chủ sở hữu resource và lý do cần thiết; sau đó chọn directive tối thiểu. Tránh log nguyên report không giới hạn vì report có thể chứa URL dài hoặc thông tin nhạy cảm.

## 9. Ví dụ kết hợp sanitizer và CSP

Một trang rich text có thể dùng hai lớp theo thứ tự:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

preview.replaceChildren();
const template = document.createElement("template");
template.innerHTML = clean;
preview.append(template.content.cloneNode(true));
~~~

Trong ví dụ, sanitizer tạo HTML theo allowlist; template/DOM API dùng kết quả đã sanitize để dựng preview. Ứng dụng vẫn cần CSP được cấu hình ở response header, ví dụ script-src với nonce/hash hoặc external script được kiểm soát, object-src 'none', base-uri và frame policy phù hợp. CSP không được đặt trong đoạn JavaScript này; nó là response policy của tài liệu.

Nếu preview không cần tương tác, cân nhắc render trong iframe sandbox trên origin riêng. Nếu rich text chỉ cần hiển thị, không cần tạo HTML thì dùng textContent thay vì sanitizer và HTML parser. Mục tiêu là giảm số nơi ứng dụng phải diễn giải nội dung không tin cậy.

## 10. Kiểm thử hai lớp độc lập

Test sanitizer và test CSP cần có tiêu chí riêng:

| Lớp | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| Sanitizer | Tag, attribute, namespace và URL ngoài allowlist | Không xuất hiện trong sanitized DOM. |
| Sanitizer | Nội dung rich text hợp lệ | Tag/attribute được phép vẫn hiển thị đúng. |
| Sanitizer | Mutation qua browser parse/serialize | DOM cuối vẫn tuân thủ allowlist. |
| Sanitizer | Nâng cấp thư viện hoặc đổi cấu hình | Regression suite phát hiện behavior thay đổi. |
| CSP | Inline script/event handler không được phép | Browser chặn theo enforcing policy. |
| CSP | Script hợp lệ có nonce/hash hoặc external source được phép | Chạy đúng theo policy. |
| CSP | Image, frame, connection và form đến nguồn ngoài allowlist | Bị chặn theo directive tương ứng. |
| CSP | Report-Only | Có report nhưng không chặn; dữ liệu report được bảo vệ. |
| Kết hợp | Sanitizer fixture chứa cấu trúc ngoài allowlist trong trang có CSP | Sanitizer loại bỏ cấu trúc; CSP tiếp tục hạn chế hành vi còn sót. |
| Kết hợp | Giả lập một call site bỏ qua sanitizer trong môi trường cô lập | CSP giảm một số đường thực thi; test vẫn đánh dấu call site là lỗi cần sửa. |
| Isolation | Preview trong iframe/origin riêng | Không truy cập cookie/API của origin ứng dụng ngoài capability được cấp. |

Kiểm tra DOM thực tế trong browser, không chỉ so sánh chuỗi. CSP test phải chạy trên response có header thực tế; meta tag trong fixture không đại diện đầy đủ cho policy production. Kiểm thử các browser được hỗ trợ và xác minh behavior của directive đang sử dụng.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ bật CSP rồi đưa raw HTML vào innerHTML | Markup không mong muốn vẫn tồn tại; một số hành vi khác CSP không chặn vẫn có thể xảy ra. | Sanitize theo allowlist trước sink. |
| Sanitizer xong nhưng không có CSP | Một bypass hoặc sink khác có thể còn đường thực thi. | Thêm CSP nghiêm làm defense-in-depth. |
| Dùng unsafe-inline để hết lỗi | Cho phép nhiều inline script/event handler, giảm hiệu quả chống XSS. | Refactor sang external script, nonce hoặc hash. |
| Cho phép wildcard trong script-src | Mở rộng đáng kể nguồn script được tin. | Allowlist origin cụ thể và kiểm soát dependency. |
| Cho rằng default-src kiểm soát mọi directive | Một số directive cần cấu hình riêng. | Đặt base-uri, form-action, frame-ancestors và các directive cần thiết. |
| Dùng sanitizer HTML cho URL/JavaScript/CSS | Sai context và có thể tạo lỗ hổng ở sink khác. | Dùng parser/validator/encoder đúng context. |
| Cho file HTML upload chạy cùng origin ứng dụng | Nội dung upload có thể có quyền cùng origin. | Download attachment hoặc dùng origin riêng và sandbox. |
| Dùng Report-Only như thể đã chặn | Browser chỉ báo cáo, không enforce. | Chuyển sang enforcing sau khi phân loại và kiểm thử report. |
| Coi Trusted Types hoặc CSP là sanitizer | Policy không tự làm sạch dữ liệu. | Giữ sanitizer và safe sink; policy chỉ bổ sung. |

## 12. Checklist thiết kế và review

1. Nội dung rich HTML có thật sự cần render như HTML hay có thể dùng textContent?
2. Sanitizer có parser được duy trì, allowlist tag/attribute/namespace rõ ràng và URL policy không?
3. Có call site nào bypass sanitizer hoặc dùng raw HTML API không?
4. Có bước biến đổi hoặc nối markup sau sanitize làm mất bảo đảm không?
5. CSP có được gửi bằng response header và có directive riêng cho script, object, base, frame, form và resource cần thiết không?
6. Script policy có tránh unsafe-inline/unsafe-eval và dùng nonce/hash hoặc external source được quản lý không?
7. Nonce có ngẫu nhiên theo từng response và chỉ gắn cho script do ứng dụng kiểm soát không?
8. CSP có được triển khai Report-Only để đo lường trước khi enforce, và report endpoint có được bảo vệ không?
9. File HTML/SVG/PDF upload có được phục vụ qua attachment, origin riêng hoặc sandbox phù hợp không?
10. Preview iframe có sandbox tối thiểu, origin isolation và postMessage validation không?
11. Test sanitizer có xác minh DOM cuối; test CSP có chạy trên response header thực tế không?
12. Có theo dõi dependency, CSP violation và thay đổi browser/framework sau deploy không?

Sanitizer quyết định markup nào được phép tồn tại; CSP giới hạn hành vi và resource mà browser được phép thực thi hoặc tải. Khi xử lý upload và rich content, hãy sanitize theo allowlist trước khi dùng HTML sink, giữ dữ liệu gốc tách khỏi bản render, và áp CSP nghiêm như một lớp giảm tác động nếu có lỗi. Với file active hoặc rich HTML cần nhiều quyền, ưu tiên origin riêng và sandbox. Không dùng CSP để hợp thức hóa raw HTML; hai lớp chỉ có hiệu quả khi mỗi lớp thực hiện đúng trách nhiệm của mình.
