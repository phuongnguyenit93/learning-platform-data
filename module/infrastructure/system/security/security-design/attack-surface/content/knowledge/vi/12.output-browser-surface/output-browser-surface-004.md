# JavaScript response

JavaScript response (phản hồi JavaScript) là nội dung máy chủ gửi tới trình duyệt với mục đích được trình duyệt hoặc một thành phần JavaScript thực thi. Nội dung có thể là tệp JavaScript tĩnh, bundle được đóng gói khi build, đoạn script sinh động theo request, response JSON được JavaScript đọc hoặc phản hồi theo cơ chế JSONP cũ. Mỗi dạng có cách trình duyệt xử lý và ranh giới bảo mật khác nhau.

Trong output và browser attack surface, JavaScript response là vùng nhạy cảm vì dữ liệu không đáng tin cậy nếu bị đưa vào mã nguồn JavaScript có thể biến thành lệnh được thực thi trong origin của ứng dụng. Lỗi thường xuất hiện khi server nối dữ liệu người dùng vào chuỗi script, khi template render sai ngữ cảnh, hoặc khi code phía client chuyển dữ liệu thành HTML hay JavaScript qua một DOM sink không an toàn.

Cần kiểm kê nơi tạo và phân phối JavaScript, xác định dữ liệu nào đi vào response, hiểu ngữ cảnh mà trình duyệt phân tích, rồi áp dụng cách truyền dữ liệu và API DOM an toàn. Mục tiêu là giữ ranh giới giữa dữ liệu và mã thực thi, giảm nguy cơ cross-site scripting (XSS), bảo vệ nội dung phản hồi và kiểm soát những script được phép chạy.

## 1. Các dạng JavaScript response

JavaScript có thể xuất hiện trong hệ thống theo nhiều cách:

| Dạng | Ví dụ | Đặc điểm bảo mật |
|---|---|---|
| Tệp JavaScript tĩnh | /assets/app.js | Được build và phân phối như tài nguyên tĩnh; cần kiểm soát nguồn, phiên bản và integrity của dependency |
| Bundle frontend | app.bundle.js | Có thể chứa nhiều module; rủi ro từ dependency, build pipeline và source map |
| JavaScript sinh động | Endpoint trả về script có dữ liệu theo tenant hoặc cấu hình | Dữ liệu server đưa vào mã nguồn có thể làm thay đổi cú pháp hoặc hành vi |
| Inline script trong HTML | Script khởi tạo ứng dụng hoặc truyền bootstrap data | Dữ liệu được nhúng trong HTML cần xử lý đúng ngữ cảnh script |
| JSON response | /api/config trả application/json | Nên được xử lý như dữ liệu; không nên đưa thẳng vào HTML hoặc đánh giá như script |
| JSONP | Callback bọc dữ liệu thành lời gọi hàm JavaScript | Có thể khiến dữ liệu từ domain khác được thực thi trong origin của trang |
| Module JavaScript | type="module" hoặc dynamic import | Chịu quy tắc module và CORS; nguồn module và dependency vẫn cần được tin cậy |

Không phải mọi response chứa chuỗi JavaScript đều được trình duyệt thực thi. Việc thực thi phụ thuộc vào cách tài liệu tham chiếu tài nguyên, MIME type, cơ chế tải, chính sách trình duyệt và ngữ cảnh. Tuy nhiên, khi endpoint được dùng như script source hoặc nội dung được đưa vào một điểm thực thi, response phải được xem là mã có đặc quyền trong origin tương ứng.

## 2. Vì sao JavaScript response thuộc attack surface?

JavaScript chạy trong ngữ cảnh trang có thể tương tác với DOM, đọc hoặc thay đổi dữ liệu mà trang được phép truy cập, gửi request dưới danh tính phiên hiện tại và điều khiển giao diện. Nếu attacker khiến dữ liệu của họ được thực thi như script trong origin đáng tin cậy, tác động có thể bao gồm:

- Đọc nội dung trang và dữ liệu mà người dùng hiện tại có quyền xem.
- Thực hiện thao tác thay mặt người dùng qua các API mà phiên hiện tại được phép gọi.
- Thay đổi nội dung, biểu mẫu, liên kết hoặc luồng điều hướng.
- Thu thập dữ liệu người dùng nhập vào trang.
- Lạm dụng quyền của ứng dụng trong cùng origin.
- Tạo request tới dịch vụ nội bộ mà trình duyệt có thể truy cập.
- Duy trì hành vi độc hại trong phiên nếu mã được lưu trữ hoặc được tải lại.

HttpOnly cookie hạn chế JavaScript đọc cookie, nhưng không ngăn script độc hại gửi request bằng cookie tự động đính kèm. Vì vậy, XSS vẫn có thể thực hiện hành động trong phiên của người dùng dù cookie được đặt HttpOnly.

JavaScript response cần được đánh giá cùng endpoint, origin, dữ liệu, CSP, authentication, quyền trình duyệt và dependency. Một script công khai, không có dữ liệu động vẫn có thể là điểm rủi ro nếu build pipeline hoặc dependency bị xâm nhập.

## 3. Lập inventory source-to-sink cho JavaScript

Để tìm lỗi output, cần theo dõi dữ liệu từ nơi tiếp nhận tới nơi trình duyệt diễn giải hoặc thực thi. Nguồn dữ liệu (source) có thể nằm ở server hoặc browser; sink là nơi dữ liệu được phân tích thành mã, HTML, URL hoặc nội dung có thể kích hoạt hành vi.

Các source thường gặp:

- Query parameter, path parameter, header, cookie và request body.
- Dữ liệu hồ sơ, nội dung bài viết, bình luận, tên tệp và trường tùy chỉnh đã lưu trong database.
- Dữ liệu từ API, webhook, đối tác hoặc dịch vụ bên thứ ba.
- Cấu hình tenant, feature flag và nội dung quản trị.
- location.search, location.hash, document.referrer và window.name trong browser.
- postMessage nhận từ cửa sổ hoặc frame khác.
- Dữ liệu từ localStorage, sessionStorage, IndexedDB hoặc service worker.
- Nội dung được lấy từ DOM, thuộc tính HTML hoặc metadata trang.

Các sink cần rà soát:

- innerHTML, outerHTML, insertAdjacentHTML và document.write.
- eval, Function constructor và các API nhận chuỗi như mã thực thi.
- setTimeout hoặc setInterval khi truyền chuỗi thay vì callback.
- Inline event handler hoặc thuộc tính HTML có thể thực thi JavaScript.
- src, href, action, formaction hoặc URL được gán động.
- Script loader, dynamic import và cơ chế tải module.
- Template engine hoặc helper có chế độ render HTML không escape.
- API tạo response JavaScript phía server bằng nối chuỗi hoặc template.

Inventory nên ghi source, sink, endpoint, origin, loại dữ liệu, cách chuẩn hóa, kiểm soát đang áp dụng, owner và test evidence. Với luồng phức tạp, vẽ data flow từ request tới response và từ browser source tới DOM sink.

## 4. XSS và các ngữ cảnh thực thi

Cross-site scripting xảy ra khi dữ liệu không đáng tin cậy được đưa vào một ngữ cảnh mà trình duyệt có thể diễn giải thành mã hoặc markup có hành vi. Ba nhóm thường được dùng để phân loại:

| Loại XSS | Cách hình thành | Ví dụ vị trí |
|---|---|---|
| Reflected XSS | Dữ liệu trong request được phản hồi ngay trong trang hoặc script | Trang tìm kiếm phản chiếu query parameter |
| Stored XSS | Dữ liệu được lưu rồi hiển thị cho người dùng khác | Bình luận, tên hiển thị hoặc nội dung hỗ trợ |
| DOM-based XSS | JavaScript phía client đọc source rồi đưa vào sink không an toàn | Lấy fragment URL rồi gán vào innerHTML |

Một giá trị có thể an toàn trong ngữ cảnh văn bản nhưng nguy hiểm trong ngữ cảnh khác. Ví dụ, quy tắc escape cho HTML text không giống quy tắc cho HTML attribute, JavaScript string, CSS hay URL. Vì vậy, không có một hàm escape chung phù hợp cho mọi vị trí.

Cần xác định chính xác dữ liệu được đưa vào đâu: HTML text node, attribute, JavaScript literal, CSS value, URL hay cấu trúc JSON. Ưu tiên tránh tạo markup hoặc mã động từ dữ liệu; khi cần hiển thị nội dung, dùng API text hoặc template có auto-escaping đúng ngữ cảnh.

## 5. Không nối dữ liệu không tin cậy vào JavaScript source

Một mẫu nguy hiểm là ghép dữ liệu request hoặc database trực tiếp vào script do server sinh:

~~~javascript
const displayName = 'VALUE_FROM_REQUEST';
renderWelcome(displayName);
~~~

Nếu giá trị được chèn vào mà không xử lý đúng cú pháp JavaScript, nó có thể phá vỡ chuỗi và làm thay đổi nội dung script. Việc loại bỏ một vài ký tự hoặc thay dấu nháy thủ công không phải biện pháp đáng tin cậy.

Thiết kế nên ưu tiên truyền dữ liệu riêng khỏi mã thực thi:

- Tạo endpoint JSON riêng và đọc dữ liệu bằng fetch.
- Dùng DOM API để gán dữ liệu vào text node.
- Nếu cần bootstrap data, dùng serializer JSON chuẩn và cơ chế nhúng an toàn cho HTML.
- Không tự tạo serializer JavaScript bằng nối chuỗi.
- Không đặt dữ liệu nhạy cảm hoặc credential trong script được gửi xuống trình duyệt.

Ví dụ dùng API JSON:

~~~javascript
const response = await fetch("/api/profile", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load profile");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
~~~

Server cần trả đúng Content-Type: application/json, kiểm tra quyền truy cập và chỉ cung cấp trường cần thiết. Client vẫn cần dùng API hiển thị an toàn; JSON không tự trở thành an toàn nếu sau đó được đưa vào innerHTML hoặc một sink thực thi.

## 6. Context-aware output encoding

Output encoding chuyển ký tự có ý nghĩa đặc biệt thành dạng dữ liệu phù hợp với ngữ cảnh đích. Quy tắc phải được chọn theo đúng nơi giá trị được đặt.

| Ngữ cảnh | Biện pháp phù hợp |
|---|---|
| HTML text | HTML entity encoding hoặc API gán text |
| HTML attribute | Attribute encoding, quote attribute và dùng template auto-escaping |
| JavaScript string trong HTML | Tránh nhúng nếu có thể; nếu bắt buộc, dùng serializer phù hợp và cơ chế an toàn khi nhúng trong script |
| URL | Parse URL, kiểm tra scheme/host và encode từng thành phần URL theo cấu trúc |
| CSS value | Tránh đưa dữ liệu tự do vào CSS; dùng allowlist cho giá trị hợp lệ |
| JSON response | JSON serializer chuẩn và Content-Type: application/json |
| SQL | Parameterized query ở server; không dùng HTML/JS escaping để bảo vệ SQL |

Encoding cần diễn ra tại điểm xuất ra ngữ cảnh cuối cùng. Không nên encode HTML từ lúc lưu database rồi tiếp tục encode ở mỗi lần hiển thị, vì có thể gây double encoding và làm sai dữ liệu. Cũng không nên lưu một phiên bản đã escape cho một ngữ cảnh rồi dùng lại ở ngữ cảnh khác.

## 7. Nhúng JSON vào HTML an toàn

Một số ứng dụng nhúng dữ liệu khởi tạo trong HTML để frontend đọc khi tải trang. Cách này cần cẩn trọng vì HTML parser xử lý thẻ script trước khi JavaScript đọc nội dung.

Ưu tiên dùng endpoint JSON riêng. Nếu cần nhúng dữ liệu trong HTML, hãy dùng serializer chuẩn, escape các ký tự có thể kết thúc hoặc thay đổi ngữ cảnh của phần tử script (đặc biệt dấu nhỏ hơn), và đọc dữ liệu như JSON thay vì thực thi nó. Có thể dùng phần tử dữ liệu không thực thi với kiểu MIME phù hợp, nhưng nội dung vẫn phải được serialize và escape an toàn cho HTML.

Ví dụ về cách tổ chức dữ liệu khởi tạo:

~~~html
<script id="app-bootstrap" type="application/json">
{"locale":"vi","displayName":"Example"}
</script>
<script type="module" src="/assets/app.js"></script>
~~~

JavaScript đọc phần tử dữ liệu bằng textContent rồi parse JSON:

~~~javascript
const bootstrapNode = document.querySelector("#app-bootstrap");
const bootstrap = JSON.parse(bootstrapNode.textContent);
initializeApp(bootstrap);
~~~

Ví dụ trên chỉ an toàn khi server dùng serializer và quy tắc nhúng JSON phù hợp với HTML, bao gồm xử lý ký tự có thể làm kết thúc thẻ script. Không tự tạo nội dung JSON bằng nối chuỗi. Không đưa secret, access token hoặc dữ liệu không cần thiết vào bootstrap object.

## 8. DOM API an toàn và các sink cần tránh

Khi hiển thị dữ liệu, ưu tiên API tạo node và gán text. Ví dụ:

~~~javascript
const label = document.createElement("span");
label.textContent = userProvidedLabel;
container.append(label);
~~~

textContent coi giá trị là văn bản. Ngược lại, innerHTML yêu cầu trình duyệt phân tích chuỗi thành HTML và có thể tạo ra nội dung có hành vi nếu dữ liệu không được làm sạch theo đúng chính sách.

Các API cần rà soát kỹ:

| API hoặc thuộc tính | Rủi ro | Hướng xử lý |
|---|---|---|
| innerHTML, outerHTML | Parse chuỗi thành markup | Dùng textContent, DOM API hoặc sanitizer phù hợp khi thật sự cần HTML |
| insertAdjacentHTML | Chèn markup từ chuỗi | Tránh dữ liệu không tin cậy; dùng node API |
| document.write | Ghi chuỗi vào parser của document | Tránh sử dụng trong ứng dụng hiện đại |
| eval, Function | Biến chuỗi thành mã thực thi | Dùng cấu trúc dữ liệu, parser hoặc dispatch table |
| setTimeout với chuỗi | Thực thi chuỗi như mã | Truyền callback function |
| setAttribute | Có thể gán vào event handler hoặc thuộc tính nhạy cảm | Chỉ dùng tên attribute cố định và giá trị đã kiểm tra; không tạo event handler từ dữ liệu |
| location hoặc URL sink | Có thể điều hướng tới scheme hoặc host nguy hiểm | Parse và allowlist scheme/host |
| srcdoc | Phân tích chuỗi thành tài liệu HTML trong iframe | Tránh dữ liệu không tin cậy hoặc sandbox và làm sạch theo ngữ cảnh |

Ví dụ thay chuỗi timer bằng callback:

~~~javascript
setTimeout(() => {
  refreshStatus();
}, 1000);
~~~

Không dùng một danh sách ký tự nguy hiểm để quyết định chuỗi nào được phép đưa vào innerHTML. Nếu nghiệp vụ bắt buộc hiển thị HTML do người dùng tạo, phải dùng sanitizer được duy trì, cấu hình allowlist thẻ/attribute/protocol chặt chẽ và kiểm thử kết quả sau sanitize.

## 9. URL, script loader và dynamic import

Dữ liệu không tin cậy có thể ảnh hưởng tới URL của script, module, iframe, image hoặc liên kết. Nếu ứng dụng cho phép người dùng lựa chọn URL rồi tải script từ đó, họ có thể khiến trang thực thi mã từ nguồn ngoài dự kiến.

Các kiểm soát:

- Không cho người dùng cung cấp trực tiếp URL của script hoặc module được thực thi trong origin ứng dụng.
- Dùng mapping từ ID hoặc lựa chọn nghiệp vụ sang URL tĩnh đã được phê duyệt.
- Với URL điều hướng, parse bằng URL API và allowlist scheme, hostname, port và path cần thiết.
- Từ chối các scheme không phù hợp như javascript: ở nơi chỉ mong đợi liên kết web.
- Kiểm soát redirect và URL rút gọn; không chỉ kiểm tra chuỗi bắt đầu bằng hostname mong muốn.
- Dùng CSP để giới hạn script source.
- Cân nhắc Subresource Integrity cho script tĩnh tải từ CDN khi phù hợp.
- Theo dõi thay đổi dependency, bundle và script loader trong pipeline.

Dynamic import nên dùng đường dẫn hoặc module identifier được kiểm soát bởi ứng dụng. Không ghép một chuỗi tùy ý do người dùng gửi vào import() rồi xem đó là cơ chế plugin an toàn.

## 10. Template engine và framework frontend

Framework hiện đại thường tự động escape dữ liệu khi render text, nhưng vẫn có escape hatch cho trường hợp render HTML thô. Các escape hatch đó cần được xem là sink nhạy cảm.

Ví dụ những cơ chế cần review:

- React: dangerouslySetInnerHTML.
- Vue: v-html.
- Angular: các API bypass security trust hoặc binding HTML trực tiếp.
- Template engine server-side: chế độ raw, safe hoặc unescaped output.
- Handlebars hoặc các engine tương tự: helper cho phép xuất HTML không escape.
- Component markdown/rich-text: renderer tùy chỉnh và plugin mở rộng.

Nguyên tắc:

- Ưu tiên binding văn bản và auto-escaping mặc định.
- Không tắt escaping toàn cục để sửa lỗi hiển thị.
- Chỉ dùng raw HTML cho nội dung đã được làm sạch theo policy cụ thể.
- Không tự đánh dấu dữ liệu là trusted chỉ vì nó đến từ database.
- Review helper, directive và component render HTML tùy chỉnh.
- Kiểm thử output thực tế trong browser, không chỉ kiểm tra object đầu vào.

Dữ liệu do quản trị viên nhập cũng có thể bị chiếm quyền hoặc bị nhập sai. Nội dung nội bộ hoặc đã lưu trong database không phải lý do để bỏ qua sanitization khi render như HTML.

## 11. Content Security Policy (CSP)

Content Security Policy là lớp phòng vệ bổ sung giúp giới hạn nguồn script và một số hành vi thực thi trong browser. CSP không thay thế việc sửa XSS, nhưng có thể giảm tác động khi một đường output bị bỏ sót.

Một chính sách hiện đại thường hướng tới:

- Dùng nonce ngẫu nhiên theo từng response hoặc hash cho script inline được phê duyệt.
- Hạn chế script-src vào nguồn cần thiết.
- Tránh unsafe-inline và unsafe-eval nếu ứng dụng có thể vận hành không cần chúng.
- Cân nhắc object-src 'none', base-uri 'self' và frame-ancestors phù hợp.
- Dùng report-to hoặc cơ chế báo cáo tương ứng để quan sát vi phạm.
- Triển khai Content-Security-Policy-Report-Only trước để đánh giá tác động.
- Theo dõi và loại bỏ nguồn script không còn cần thiết.

Ví dụ minh họa một chính sách cần điều chỉnh theo kiến trúc:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'
~~~

Nonce phải khó đoán, được tạo mới cho mỗi response và gắn chính xác với các script được phép. Không dùng một nonce cố định trong cấu hình hoặc tái sử dụng qua nhiều response. Hash chỉ phù hợp khi nội dung script được kiểm soát ổn định.

Không sao chép chính sách mẫu vào production mà không kiểm kê CDN, analytics, identity provider và các script hợp lệ. CSP quá rộng làm giảm hiệu quả; CSP quá chặt nhưng không được kiểm thử có thể làm hỏng chức năng.

## 12. Trusted Types và kiểm soát DOM XSS

Trusted Types là cơ chế của browser giúp ứng dụng giới hạn việc đưa chuỗi thông thường vào một số DOM sink nhạy cảm. Khi bật enforcement, các sink như innerHTML có thể yêu cầu giá trị được tạo qua policy đã đăng ký.

Cách áp dụng:

1. Kiểm kê DOM sink đang dùng.
2. Thay các trường hợp có thể bằng textContent hoặc DOM API an toàn.
3. Với nơi cần HTML, tạo policy tập trung dùng sanitizer được duy trì.
4. Bật Trusted Types ở chế độ report hoặc thử nghiệm trước.
5. Sửa các đường code còn truyền chuỗi trực tiếp vào sink.
6. Bật enforcement và giám sát vi phạm.

Trusted Types giúp giảm lỗi DOM XSS do code vô tình truyền chuỗi vào sink, nhưng không tự làm nội dung an toàn. Một policy cho phép mọi chuỗi hoặc sanitizer cấu hình sai vẫn có thể mở đường cho XSS. Chỉ cấp quyền tạo TrustedHTML cho module có trách nhiệm rõ ràng.

## 13. MIME type, CORS và phân phối script

Server cần trả MIME type phù hợp với loại nội dung. JavaScript thường được phân phối với MIME type JavaScript được đăng ký, còn dữ liệu API nên dùng application/json. Đặt X-Content-Type-Options: nosniff giúp browser không tự suy đoán MIME type trong các trường hợp được hỗ trợ.

Các điểm cần rà soát:

- Endpoint script có trả đúng MIME type không?
- Endpoint JSON có trả application/json và không dùng JSONP không cần thiết không?
- Có kiểm soát CORS cho dữ liệu nhạy cảm không?
- Script cross-origin có dùng integrity khi phù hợp không?
- CDN có thể trả nhầm response cá nhân hóa dưới cache key dùng chung không?
- Response JavaScript có bị cache hoặc chia sẻ giữa tenant không?
- Có kiểm soát phiên bản và rollback cho script bundle không?

CORS không phải cơ chế ngăn mọi cách tải script cross-origin. Chính sách CORS chủ yếu điều khiển việc đọc response trong các ngữ cảnh nhất định; việc một trang có thể tham chiếu script từ nguồn khác phụ thuộc các quy tắc tải script và CSP. Không dùng CORS như biện pháp thay thế cho CSP, kiểm soát script source hoặc output encoding.

## 14. JSONP và các endpoint trả JavaScript động

JSONP là kỹ thuật cũ dùng thẻ script để tải dữ liệu cross-origin bằng cách bọc dữ liệu trong lời gọi callback. Ví dụ hình thức response:

~~~javascript
callbackName({"status":"ok","count":3});
~~~

Vì browser thực thi response như JavaScript, JSONP có rủi ro cao hơn endpoint JSON thông thường. Nếu attacker kiểm soát callback hoặc dữ liệu được bọc không an toàn, response có thể tạo hành vi không mong muốn trong origin của trang tải script.

Ưu tiên thay JSONP bằng CORS được cấu hình đúng và endpoint JSON. Nếu phải duy trì JSONP vì tương thích:

- Chỉ cho phép callback theo cú pháp và allowlist rất chặt.
- Không chèn callback tùy ý vào response.
- Không đưa dữ liệu nhạy cảm vào response có thể được tải như script từ origin khác.
- Kiểm soát cache, authentication và quyền truy cập.
- Có kế hoạch sunset và theo dõi consumer còn sử dụng.
- Kiểm thử response sau khi serialize dữ liệu.

Tương tự, endpoint trả JavaScript theo tenant hoặc người dùng cần được rà soát kỹ. Nếu nội dung chỉ là dữ liệu cấu hình, hãy trả JSON. Không dùng JavaScript response chỉ để tránh viết API dữ liệu có cấu trúc.

## 15. Source map, debug output và thông tin nhạy cảm

Source map giúp developer gỡ lỗi bundle đã minify, nhưng có thể tiết lộ tên file, cấu trúc module, đường dẫn nội bộ, comment và đôi khi cả source code. Debug endpoint hoặc script bootstrap cũng có thể vô tình chứa cấu hình không dành cho client.

Cần kiểm tra:

- Source map có được công khai hay chỉ cung cấp cho hệ thống giám sát lỗi có kiểm soát?
- Bundle có chứa API key, secret, token hoặc thông tin môi trường nội bộ không?
- Debug flag có bật ở production không?
- Error response hoặc stack trace có bị nhúng vào JavaScript không?
- Feature flag hoặc endpoint quản trị có bị lộ không?
- Build artifact có được scan secret trước khi publish không?
- CDN và artifact registry có quyền truy cập phù hợp không?

Mọi dữ liệu gửi xuống browser đều có thể được người dùng xem. Không đặt secret phía server trong JavaScript, kể cả khi file được minify hoặc obfuscate.

## 16. Kiểm thử JavaScript response và browser output

Kiểm thử cần kết hợp review source-to-sink, kiểm tra response, phân tích bundle và xác minh hành vi browser trong môi trường được phép.

Các nhóm kiểm tra:

1. **Response type:** kiểm tra Content-Type, charset, cache header và nosniff.
2. **Reflected data:** xác minh query, path, header và body không thể phá vỡ ngữ cảnh script hoặc HTML.
3. **Stored content:** kiểm tra dữ liệu đã lưu khi hiển thị cho nhiều vai trò và người dùng.
4. **DOM source-to-sink:** rà soát location, storage, postMessage và API response đi tới DOM sink.
5. **Template escaping:** kiểm tra auto-escaping và các điểm dùng raw HTML.
6. **JSON embedding:** xác minh serializer và cách nhúng không cho dữ liệu kết thúc ngữ cảnh script.
7. **Script loader:** xác nhận nguồn script và dynamic import nằm trong allowlist.
8. **CSP:** kiểm tra nonce/hash, báo cáo vi phạm và các directive cần thiết.
9. **Trusted Types:** kiểm tra sink và policy nếu ứng dụng hỗ trợ.
10. **Cache isolation:** xác minh script hoặc bootstrap data theo người dùng/tenant không bị chia sẻ sai.
11. **Dependency integrity:** kiểm tra package, bundle, source map và nguồn phân phối.
12. **Error handling:** bảo đảm response không chứa stack trace, secret hoặc dữ liệu nội bộ.

Kết quả kiểm thử cần ghi endpoint, origin, vai trò, nguồn dữ liệu, sink, điều kiện trước, kết quả mong đợi và bằng chứng. Không kiểm tra trên hệ thống ngoài phạm vi hoặc sử dụng dữ liệu cá nhân thật nếu không cần thiết.

## 17. Ví dụ: trang hồ sơ phản chiếu tên hiển thị

Một trang hồ sơ nhận displayName từ API rồi đưa vào một đoạn HTML tạo động. Tên được lưu trong database nên nhóm phát triển cho rằng dữ liệu đáng tin cậy. Tuy nhiên, người dùng có thể tự thay đổi tên, hoặc dữ liệu có thể được nhập từ một hệ thống bên ngoài.

Luồng source-to-sink:

1. Người dùng cập nhật displayName.
2. Server lưu giá trị vào database.
3. API trả displayName trong JSON.
4. Frontend nhận dữ liệu.
5. Component đưa chuỗi vào innerHTML.
6. Browser phân tích chuỗi thành markup.

Cách gia cố:

- Server kiểm tra kiểu, độ dài và quy tắc nghiệp vụ của displayName.
- API trả dữ liệu dưới dạng JSON với schema rõ ràng.
- Frontend hiển thị bằng textContent hoặc binding text của framework.
- Nếu cần rich text, dùng sanitizer có allowlist và policy riêng.
- Không dùng dữ liệu từ database như HTML đã được tin cậy.
- Bật CSP phù hợp và cân nhắc Trusted Types để giảm sink nguy hiểm.
- Thêm test cho dữ liệu phản chiếu và dữ liệu được lưu trước đó.
- Ghi nhận source, sink, owner và bằng chứng kiểm thử trong inventory.

Điểm sửa chính là giữ displayName ở dạng dữ liệu xuyên suốt luồng. Validation giúp bảo đảm quy tắc nghiệp vụ; cách render an toàn ngăn browser diễn giải chuỗi như markup hoặc mã.

## 18. Quản lý thay đổi và trách nhiệm

JavaScript response thay đổi khi frontend build mới, thêm dependency, thêm template, sửa API bootstrap hoặc thay đổi CSP. Mỗi thay đổi có thể mở thêm source hoặc sink.

Cần kích hoạt review khi:

- Thêm endpoint trả JavaScript hoặc thay đổi JSONP.
- Thêm dữ liệu động vào inline script hoặc HTML template.
- Dùng API DOM mới như innerHTML, srcdoc hoặc dynamic script loader.
- Thêm thư viện render Markdown, rich text hoặc template.
- Thay đổi CSP, nonce, hash hoặc Trusted Types policy.
- Thêm CDN, analytics, tag manager hoặc nguồn script bên ngoài.
- Thay đổi response schema có dữ liệu nhạy cảm.
- Bật source map hoặc debug output trong production.
- Thay đổi origin, CORS hoặc cache policy.

Mỗi luồng cần có technical owner, nguồn dữ liệu, sink, quy tắc output, CSP policy, test coverage và bằng chứng review. Team frontend, backend, platform và security cần phối hợp vì lỗi có thể nằm ở ranh giới giữa response server và cách browser sử dụng dữ liệu.

## 19. Chỉ số theo dõi

Các chỉ số có thể dùng để đánh giá chất lượng quản lý JavaScript response:

- **Tỷ lệ endpoint response được phân loại:** số endpoint có MIME type, origin, owner và loại nội dung được ghi nhận.
- **Tỷ lệ source-to-sink quan trọng được kiểm kê:** các luồng dữ liệu tới DOM hoặc script sink đã được review.
- **Số sink nguy hiểm còn tồn tại:** innerHTML, eval, document.write hoặc raw template chưa có biện pháp được phê duyệt.
- **Tỷ lệ template dùng escaping mặc định:** phản ánh mức độ dựa vào cơ chế an toàn của framework.
- **Tỷ lệ endpoint JSON trả đúng Content-Type:** giúp tách dữ liệu khỏi script response.
- **Tỷ lệ CSP enforcement:** số ứng dụng triển khai CSP thực thi và có giám sát.
- **Số vi phạm CSP và Trusted Types:** phân loại theo nguồn và owner.
- **Tỷ lệ bundle được kiểm tra dependency và secret:** phản ánh kiểm soát chuỗi cung ứng frontend.
- **Thời gian xử lý finding XSS/output encoding:** từ xác nhận tới khi có bằng chứng khắc phục.
- **Tỷ lệ luồng có test regression:** các đường source-to-sink quan trọng được kiểm thử định kỳ.

Không nên dùng số lượng CSP report đơn lẻ để đánh giá mức độ an toàn. Report có thể đến từ browser extension, nội dung hợp lệ hoặc chính sách chưa phù hợp. Cần phân loại và đối chiếu với request, endpoint và owner.

## 20. Sai lầm thường gặp

- **Nối dữ liệu vào JavaScript source:** làm mất ranh giới giữa dữ liệu và mã.
- **Dùng một hàm escape cho mọi ngữ cảnh:** HTML, JavaScript, CSS và URL có quy tắc khác nhau.
- **Tin dữ liệu trong database:** dữ liệu đã lưu vẫn có thể do người dùng hoặc hệ thống ngoài kiểm soát.
- **Dùng innerHTML cho text:** khiến browser parse dữ liệu như markup.
- **Cho URL tùy ý vào script loader:** có thể tải và thực thi mã ngoài dự kiến.
- **Xem JSON là tự động an toàn:** JSON vẫn có thể trở thành XSS khi được đưa vào sink sai.
- **Coi CSP là cách sửa XSS:** CSP là lớp phòng vệ bổ sung, output vẫn phải an toàn.
- **Dùng nonce cố định:** làm mất mục tiêu chống script injection của nonce.
- **Duy trì JSONP không kiểm soát:** biến endpoint dữ liệu thành JavaScript thực thi.
- **Đưa secret vào bundle:** mọi dữ liệu gửi tới browser đều có thể bị người dùng xem.
- **Không kiểm tra raw HTML escape hatch:** bỏ sót đường bypass auto-escaping của framework.
- **Bỏ qua source map và debug output:** làm lộ thông tin nội bộ trong production.

## 21. Checklist thực hành

Khi thiết kế hoặc rà soát JavaScript response, hãy kiểm tra:

- [ ] Đã phân loại tệp script tĩnh, bundle, inline script, JSON và endpoint JavaScript động chưa?
- [ ] Đã xác định source và sink ở cả server lẫn browser chưa?
- [ ] Dữ liệu không tin cậy có được giữ tách biệt khỏi JavaScript source không?
- [ ] API dữ liệu có trả JSON với Content-Type phù hợp thay vì dùng JavaScript/JSONP không cần thiết không?
- [ ] Nếu nhúng JSON trong HTML, serializer và escaping có bảo vệ ranh giới script không?
- [ ] Dữ liệu hiển thị có dùng textContent hoặc binding text an toàn không?
- [ ] Các sink innerHTML, outerHTML, insertAdjacentHTML, eval và document.write đã được loại bỏ hoặc kiểm soát chưa?
- [ ] URL, script loader và dynamic import có allowlist nguồn hợp lệ không?
- [ ] Template engine có auto-escaping và các raw HTML escape hatch đã được review chưa?
- [ ] CSP có nonce/hash theo response và tránh nguồn script quá rộng không?
- [ ] Trusted Types có được cân nhắc cho ứng dụng có DOM sink phức tạp không?
- [ ] Content-Type, CORS, cache và nosniff được cấu hình phù hợp không?
- [ ] JSONP cũ có được thay thế hoặc giới hạn và có kế hoạch sunset không?
- [ ] Bundle, source map, dependency và build artifact có được kiểm tra secret không?
- [ ] Log và error response có tránh dữ liệu nhạy cảm không?
- [ ] Có test reflected, stored, DOM XSS và regression cho các source-to-sink path không?
- [ ] Owner và inventory được cập nhật khi endpoint, template, script hoặc CSP thay đổi không?

JavaScript response là một phần nhạy cảm của output và browser attack surface vì trình duyệt có thể thực thi nội dung trong quyền của origin đang tải nó. Khi dữ liệu được giữ tách khỏi mã, output được encode đúng ngữ cảnh, DOM API an toàn được ưu tiên, nguồn script được giới hạn và các luồng source-to-sink được kiểm thử, tổ chức có thể giảm nguy cơ XSS và hạn chế tác động của lỗi render trong ứng dụng web.
