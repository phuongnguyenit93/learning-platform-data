# CSP không thay thế output encoding

## Mục tiêu

Content Security Policy (CSP) là lớp bảo vệ do browser thực thi, cho phép ứng dụng giới hạn nguồn và cách một số loại nội dung được tải hoặc thực thi. Một CSP chặt có thể giảm tác động của nhiều lỗi cross-site scripting (XSS), nhưng nó không làm cho dữ liệu không tin cậy trở thành HTML, JavaScript, CSS hoặc URL an toàn.

Output encoding xử lý dữ liệu ngay tại nơi đưa dữ liệu vào một ngữ cảnh đầu ra cụ thể. CSP kiểm soát một số hành vi mà browser được phép thực hiện sau khi đã phân tích response. Hai cơ chế bảo vệ ở những lớp khác nhau và bổ sung cho nhau.

Sau bài học này, bạn có thể:

- Giải thích vì sao CSP không thay thế output encoding theo ngữ cảnh.
- Chọn encoding hoặc API an toàn cho HTML text, attribute, JavaScript, URL và CSS.
- Dùng HTML sanitization khi sản phẩm chủ động cho phép một tập con markup.
- Thiết kế CSP theo hướng strict policy với nonce hoặc hash.
- Nhận diện giới hạn của CSP, các directive thường gặp và cấu hình làm suy yếu chính sách.
- Kiểm thử cả output sink lẫn CSP trên browser thực tế.

## 1. Hai lớp bảo vệ giải quyết hai vấn đề khác nhau

Giả sử ứng dụng hiển thị tên người dùng do người dùng tự nhập. Nếu ứng dụng nối tên đó vào HTML mà không encode, chuỗi có thể được browser phân tích thành markup hoặc thuộc tính. Đây là lỗi xử lý output tại sink.

CSP có thể chặn một số cách thực thi script hoặc tải tài nguyên, nhưng browser vẫn phải parse HTML trước khi áp dụng nhiều chính sách thực thi. Markup được chèn có thể thay đổi cấu trúc trang, tạo liên kết giả, thay đổi form, che nội dung, tải tài nguyên hoặc tương tác với các script hợp lệ. Một policy quá rộng hoặc có cấu hình sai còn có thể cho phép payload thực thi.

| Cơ chế | Bảo vệ ở đâu | Mục đích |
| --- | --- | --- |
| Input validation | Khi nhận dữ liệu | Giới hạn kiểu, độ dài, phạm vi và quy tắc nghiệp vụ |
| Canonicalization | Trước khi kiểm tra hoặc so sánh | Chuẩn hóa biểu diễn để tránh các cách hiểu khác nhau |
| Output encoding | Tại output sink | Giữ dữ liệu như dữ liệu trong đúng ngữ cảnh đích |
| HTML sanitization | Trước khi đưa rich HTML vào sink | Chỉ giữ lại markup, thuộc tính và URL nằm trong allowlist |
| CSP | Trong browser khi xử lý nội dung | Giới hạn script, style, frame, kết nối và tài nguyên được phép |
| Trusted Types | Tại một số DOM sink | Kiểm soát nguồn tạo giá trị được đưa vào sink nguy hiểm |

Không cơ chế nào trong bảng thay thế toàn bộ cơ chế còn lại. Ví dụ, validation tên người dùng theo độ dài không ngăn XSS nếu tên vẫn được nối vào HTML; CSP cũng không biến thao tác nối chuỗi đó thành đúng.

## 2. Output encoding bảo vệ dữ liệu tại đúng ngữ cảnh

Output encoding chuyển ký tự có ý nghĩa cú pháp trong ngữ cảnh đích thành biểu diễn mà parser hiểu là dữ liệu. Encoding phải phù hợp với nơi giá trị được chèn vào. Một chuỗi đã HTML-encode không tự động an toàn khi đặt vào JavaScript, CSS hoặc URL.

### 2.1. HTML text context

Khi hiển thị dữ liệu như nội dung văn bản giữa các thẻ, dùng template engine có auto-escaping hoặc API đặt text:

~~~javascript
const name = untrustedName;
document.querySelector("#display-name").textContent = name;
~~~

Nếu dùng template HTML, chọn cơ chế escape mặc định của framework. Không dùng raw HTML helper cho dữ liệu người dùng.

### 2.2. HTML attribute context

Không nối dữ liệu không tin cậy vào chuỗi thuộc tính. Dùng template engine có attribute escaping và chỉ đặt dữ liệu vào thuộc tính phù hợp. Với thuộc tính URL như href hoặc src, HTML attribute encoding chưa đủ: cần parse URL và kiểm tra scheme/host theo policy trước.

~~~javascript
const link = document.createElement("a");
link.textContent = "Mở tài liệu";
link.href = validateAllowedHttpsUrl(untrustedUrl);
container.append(link);
~~~

Không gán dữ liệu người dùng vào event handler attribute như onclick, onerror hoặc onload. Dùng addEventListener với hàm code cố định.

### 2.3. JavaScript context

Tránh nhúng dữ liệu không tin cậy trực tiếp vào source JavaScript, inline script hoặc event handler. HTML escaping không phải JavaScript string encoding. Nếu cần truyền dữ liệu từ server sang client, dùng JSON serializer chuẩn hoặc endpoint JSON riêng rồi parse dữ liệu như data.

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
~~~

Không dùng eval, Function constructor hoặc setTimeout với chuỗi dữ liệu. Không tạo script source bằng cách nối dữ liệu request.

### 2.4. URL context

URL cần được parse và kiểm tra scheme, host, port, path hoặc origin theo mục đích. Sau đó encode từng URL component theo quy tắc URL khi tạo query/path segment. URL encoding không thay thế allowlist đích đến và không làm scheme nguy hiểm trở nên an toàn.

Ví dụ, nếu tính năng chỉ cho phép liên kết HTTPS tới tài liệu của một host, hãy dùng URL parser, xác minh protocol và hostname, rồi dùng URL đã được chuẩn hóa. Không kiểm tra bằng phép tìm chuỗi con như contains("trusted.example").

### 2.5. CSS context

Không đưa dữ liệu không tin cậy vào CSS source, style attribute hoặc selector bằng cách nối chuỗi. Ưu tiên class cố định, enum hoặc giá trị có kiểu đã kiểm tra. Nếu chức năng thật sự cần CSS tùy chỉnh, cần parser và policy CSS chuyên biệt; CSP không phải CSS sanitizer.

## 3. Khi nào cần HTML sanitization

Output encoding phù hợp khi nội dung chỉ cần hiển thị như văn bản. Nếu sản phẩm cho phép người dùng nhập rich text có thẻ đoạn văn, chữ đậm, danh sách hoặc liên kết, ứng dụng cần HTML sanitizer được duy trì với allowlist tối thiểu.

Sanitizer phân tích HTML và loại bỏ hoặc biến đổi phần tử, thuộc tính và URL ngoài policy. Ví dụ, policy có thể cho phép p, strong, em, ul, ol, li và a với href an toàn; đồng thời loại bỏ script, event handler, style tùy ý, iframe, object và SVG nếu không có use case.

Không dùng regex để tự sanitize HTML. Không sanitize xong rồi nối thêm HTML hoặc thuộc tính từ dữ liệu không tin cậy. Hoàn tất Markdown rendering, linkification và mọi transformation trước lần sanitize cuối; sau đó đưa kết quả vào đúng HTML sink đã xác định.

CSP không thay sanitizer. Nếu một thẻ hoặc thuộc tính ngoài ý muốn được giữ lại, CSP có thể chặn một số hành vi nhưng không đảm bảo loại bỏ cấu trúc đó, không ngăn mọi cách điều hướng hoặc giả mạo giao diện, và không sửa được dữ liệu sai tại nguồn.

## 4. CSP là lớp phòng thủ bổ sung

CSP được server gửi bằng response header Content-Security-Policy. Browser áp dụng các directive để kiểm soát loại nội dung hoặc hành động được phép. Một policy có thể hạn chế:

- Script được thực thi.
- Style được tải hoặc áp dụng.
- Nguồn ảnh, font, media và các tài nguyên khác.
- Kết nối từ trang tới API hoặc WebSocket.
- Nội dung nhúng qua frame.
- Form submission và một số hành vi điều hướng.
- Một số DOM sink thông qua Trusted Types trên browser hỗ trợ.

CSP giúp giảm tác động nếu ứng dụng còn một lỗi injection. Tuy nhiên, CSP không bảo đảm mọi payload đều bị chặn. Policy có thể cho phép nhầm nguồn, bị bypass qua script hợp lệ, bị suy yếu bởi nonce/hash lộ ra hoặc không bao phủ loại hành vi cần bảo vệ.

Do đó, mục tiêu là ngăn dữ liệu trở thành cú pháp ngay từ đầu bằng output encoding hoặc sanitization. CSP là lớp bổ sung để hạn chế hậu quả nếu một điểm khác vẫn mắc lỗi.

## 5. Ví dụ CSP theo hướng strict policy

Một CSP chặt thường dùng nonce ngẫu nhiên cho từng response hoặc hash cho inline script tĩnh. Ví dụ minh họa:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; script-src 'nonce-{RANDOM_PER_RESPONSE}' 'strict-dynamic'; style-src 'self'; img-src 'self' https://images.example.com; connect-src 'self' https://api.example.com; form-action 'self'; upgrade-insecure-requests
~~~

Đây là ví dụ định hướng, không phải policy có thể sao chép nguyên trạng cho mọi ứng dụng. Cần thay nonce placeholder bằng giá trị ngẫu nhiên mật mã mới cho từng response HTML, không tái sử dụng nonce cố định và không đưa nonce vào dữ liệu do người dùng kiểm soát.

Các directive trong ví dụ:

| Directive | Ý nghĩa |
| --- | --- |
| default-src 'self' | Giá trị mặc định cho một số loại tài nguyên khi không có directive cụ thể |
| base-uri 'self' | Giới hạn URL cơ sở của phần tử base |
| object-src 'none' | Chặn object/embed/plugin content |
| frame-ancestors 'none' | Không cho trang bị nhúng trong frame |
| script-src nonce và strict-dynamic | Chỉ cho phép script phù hợp với cơ chế nonce và cách tin cậy script được nạp động theo hỗ trợ của browser |
| style-src 'self' | Chỉ cho phép stylesheet từ cùng origin theo policy này |
| img-src | Giới hạn nguồn ảnh |
| connect-src | Giới hạn fetch, XHR, WebSocket và các kết nối tương ứng |
| form-action 'self' | Giới hạn nơi form được gửi |
| upgrade-insecure-requests | Yêu cầu browser nâng các URL tài nguyên insecure phù hợp lên HTTPS |

Directive cụ thể phải được chọn theo kiến trúc. Ứng dụng có thể cần thêm font-src, media-src, worker-src, manifest-src hoặc frame-src. Không thêm nguồn rộng chỉ để làm hết lỗi Console; hãy xác định resource thực sự cần và thêm đúng nguồn.

## 6. Nonce và hash không phải output encoding

### 6.1. Nonce

Nonce là token ngẫu nhiên được sinh cho một response HTML và được dùng trong CSP header cùng thẻ script hợp lệ. Ví dụ:

~~~http
Content-Security-Policy: script-src 'nonce-AbCdEf...'
~~~

~~~html
<script nonce="AbCdEf...">
  initializeApplication();
</script>
~~~

Nonce cần:

- Được sinh bằng bộ sinh số ngẫu nhiên mật mã.
- Khác nhau giữa các response HTML theo thiết kế.
- Không đoán được và không lấy từ dữ liệu người dùng.
- Được gắn chỉ vào script/style thực sự được tin cậy.
- Không bị ghi vào log công khai hoặc đưa vào nơi không cần thiết.

Nonce cho phép browser thực thi script được đánh dấu hợp lệ. Nó không encode dữ liệu chèn vào nội dung script. Nếu ứng dụng đưa chuỗi người dùng vào bên trong script có nonce, script vẫn được phép chạy và có thể thực thi dữ liệu đã bị chèn thành mã.

### 6.2. Hash

Hash cho phép script hoặc style inline có nội dung cố định được chấp nhận khi hash của nội dung khớp giá trị trong policy. Khi nội dung thay đổi, hash phải được cập nhật. Hash phù hợp với block tĩnh, không phù hợp để hợp thức hóa dữ liệu động không tin cậy.

Không tạo hash từ payload người dùng để “cho phép” script đó chạy. Hash chỉ là cơ chế xác định nội dung được duyệt; nó không phải sanitizer hoặc encoder.

## 7. Cấu hình CSP làm suy yếu bảo vệ

Một số directive có thể làm policy rộng hơn dự kiến:

| Cấu hình | Vấn đề |
| --- | --- |
| script-src 'unsafe-inline' | Cho phép nhiều inline script/event handler và làm giảm lợi ích của nonce/hash trong các browser xử lý theo quy tắc tương ứng |
| script-src 'unsafe-eval' | Cho phép các cơ chế đánh giá chuỗi thành code như eval trong các browser áp dụng CSP |
| script-src * | Cho phép script từ tập nguồn quá rộng |
| script-src https: | Có thể cho phép script từ nhiều host HTTPS không được kiểm soát |
| data: trong script-src | Mở thêm nguồn script không cần thiết trong nhiều ứng dụng |
| object-src * | Cho phép plugin/object content từ nguồn rộng |
| frame-ancestors * | Không giới hạn ai được nhúng trang |
| connect-src * | Cho phép trang kết nối tới quá nhiều đích |

Không thêm unsafe-inline hoặc unsafe-eval chỉ để làm ứng dụng chạy mà chưa đánh giá nguyên nhân. Nếu framework cũ cần inline script, hãy xem xét chuyển sang nonce/hash hoặc thay đổi cách khởi tạo script. Nếu phải có ngoại lệ tạm thời, ghi rõ phạm vi, chủ sở hữu và kế hoạch loại bỏ.

Allowlist host rộng cũng có thể nguy hiểm. Một host được phép chứa JSONP endpoint, user-controlled content hoặc script có thể bị thay đổi. CSP dựa trên host allowlist không tự chứng minh mọi script ở host đó đều an toàn.

## 8. CSP không ngăn mọi dạng XSS hoặc injection

CSP có thể giảm khả năng thực thi script, nhưng không phải biện pháp sửa lỗi injection. Một số tình huống CSP không giải quyết đầy đủ:

- HTML injection làm thay đổi nội dung, form, link hoặc bố cục dù script bị chặn.
- URL scheme nguy hiểm hoặc điều hướng ra ngoài policy của ứng dụng.
- Dữ liệu được đưa vào SQL, shell, log hoặc file path; CSP không kiểm soát các sink này.
- Script hợp lệ đọc dữ liệu bị chèn vào DOM rồi xử lý không an toàn.
- Script từ host được allowlist có endpoint hoặc thư viện bị lạm dụng.
- CSP bị cấu hình quá rộng, thiếu directive hoặc không áp dụng trên response cần bảo vệ.
- Payload tác động tới browser feature không được policy cụ thể bao phủ.

Ví dụ, nếu ứng dụng hiển thị một thông báo bằng cách nối raw HTML, CSP có thể chặn một event handler inline nhưng vẫn để lại markup giả mạo hoặc liên kết lừa người dùng. Output encoding bằng textContent giải quyết đúng mục tiêu hiển thị văn bản.

## 9. Trusted Types bổ sung cho bảo vệ DOM sink

Trusted Types có thể buộc một số DOM sink nguy hiểm, chẳng hạn innerHTML, chỉ nhận giá trị được tạo qua policy đã đăng ký trên browser hỗ trợ. CSP có directive require-trusted-types-for để bật cơ chế kiểm soát này.

Ví dụ header:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-rich-html
~~~

Trusted Types giúp tìm và giới hạn đường đưa string vào sink, nhưng không tự làm sạch nội dung. Nếu policy trả lại chuỗi tùy ý mà không gọi sanitizer, ứng dụng vẫn có thể đưa XSS vào DOM dưới một kiểu được đánh dấu tin cậy.

Hãy:

- Tạo policy có tên rõ ràng và số lượng ít.
- Chỉ cho policy gọi sanitizer được duy trì với allowlist phù hợp.
- Không tạo default policy chỉ để chuyển mọi string thành TrustedHTML.
- Dùng textContent và API DOM có kiểu cho dữ liệu văn bản.
- Kiểm thử browser hỗ trợ và fallback của ứng dụng.

Trusted Types, sanitizer, output encoding và CSP giải quyết các phần khác nhau của ranh giới DOM. Không dùng một cơ chế để bỏ qua các cơ chế còn lại.

## 10. Gửi CSP ở đúng response và kiểm tra browser

CSP cần được áp dụng trên response HTML thực tế mà browser tải. Đặt header ở reverse proxy hoặc ứng dụng đều có thể phù hợp, nhưng cần bảo đảm mọi đường response quan trọng đều được bao phủ:

- Trang chính và các route HTML.
- Trang đăng nhập, lỗi và quản trị.
- Response được render bởi server-side framework.
- Các subdomain hoặc ứng dụng có policy riêng.
- Redirect và response sau CDN/gateway.

Header CSP có hiệu lực chính là header browser nhận được. Một cấu hình trong source code không chứng minh header đã tới client; gateway có thể ghi đè hoặc xóa header. Dùng DevTools Network kiểm tra response headers của document HTML.

Nếu dùng nhiều CSP policy, browser áp dụng tất cả policy theo cách có thể làm giới hạn nghiêm ngặt hơn; không giả định policy sau sẽ ghi đè policy trước. Tránh phát nhiều header mâu thuẫn mà không kiểm thử.

Meta element có thể cung cấp một phần CSP nhưng không hỗ trợ đầy đủ mọi directive. Với policy bảo mật quan trọng, ưu tiên response header HTTP và kiểm tra các directive không thể đặt qua meta.

## 11. Report-Only và rollout policy

Content-Security-Policy-Report-Only cho phép quan sát vi phạm mà chưa chặn tài nguyên. Đây là cách hữu ích để tìm script, style, font, API hoặc frame mà ứng dụng đang dùng trước khi bật policy thực thi.

Ví dụ:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
~~~

Tên endpoint và cú pháp reporting cần được cấu hình theo browser/chuẩn mà ứng dụng hỗ trợ. Một số hệ thống còn dùng report-uri cho tương thích; hãy xác nhận hỗ trợ hiện tại và không dựa vào báo cáo từ một browser duy nhất.

Quy trình rollout:

1. Kiểm kê resource và script thực sự cần.
2. Tạo policy ban đầu theo hướng chặt.
3. Bật Report-Only trong môi trường test/staging và thu thập vi phạm.
4. Phân loại vi phạm thật, extension của người dùng, nội dung bên thứ ba và request bất thường.
5. Sửa ứng dụng để dùng nonce/hash hoặc nguồn cụ thể; không mở rộng policy một cách mù quáng.
6. Chuyển sang Content-Security-Policy enforcement.
7. Theo dõi report, kiểm tra browser hỗ trợ và rà soát định kỳ.

Report-Only không chặn payload. Không coi việc không có report là bằng chứng không có XSS hoặc CSP đã đủ chặt; có thể browser không gửi report, endpoint báo cáo lỗi hoặc payload không kích hoạt directive đang theo dõi.

## 12. Ví dụ tổng hợp: sửa lỗi bằng encoding và CSP

Giả sử ứng dụng hiển thị tên hồ sơ:

~~~javascript
// Không an toàn: dữ liệu trở thành HTML source.
profileElement.innerHTML = "<h2>" + profile.displayName + "</h2>";
~~~

Một CSP có nonce có thể chặn một số script inline bị chèn, nhưng thao tác trên vẫn là lỗi vì dữ liệu được parse như HTML. Sửa tại sink:

~~~javascript
const heading = document.createElement("h2");
heading.textContent = profile.displayName;
profileElement.replaceChildren(heading);
~~~

Sau đó, CSP được cấu hình để chỉ cho phép script ứng dụng đã duyệt, ví dụ dùng nonce cho script server-rendered hoặc hash cho script tĩnh. Nếu ứng dụng còn một lỗi khác, CSP có thể giảm khả năng thực thi payload. Nhưng dữ liệu vẫn phải được encode/sanitize đúng ở mọi sink.

Với rich HTML được phép, luồng đúng là:

~~~text
Input không tin cậy
       |
       v
Validation và giới hạn dữ liệu
       |
       v
Transformation cần thiết
       |
       v
HTML sanitizer với allowlist
       |
       v
HTML sink đã xác định
       |
       v
CSP giới hạn script/resource browser được phép thực thi/tải
~~~

CSP đứng ở lớp browser và bổ sung cho quá trình xử lý dữ liệu. Nó không thay bước validation, sanitizer hoặc output encoding.

## 13. Kiểm thử kết hợp output encoding và CSP

Test cần xác nhận cả dữ liệu đầu ra và policy browser:

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| HTML text | Tên có dấu ngoặc nhọn và ký tự đặc biệt | Hiển thị như văn bản, không tạo node HTML |
| Attribute | Dữ liệu chứa dấu nháy | Không thoát khỏi attribute hoặc tạo thuộc tính mới |
| URL | Scheme hoặc host ngoài allowlist | Bị từ chối trước khi gán href/src |
| JavaScript | Dữ liệu chứa dấu nháy hoặc nội dung giống code | Không được nối vào source; parse như data |
| CSS | Giá trị không thuộc enum | Bị từ chối; không tạo CSS source tùy ý |
| Rich HTML | Thẻ, event handler và URL ngoài allowlist | Sanitizer loại bỏ theo policy |
| Post-sanitization | Nối chuỗi hoặc thay đổi DOM sau sanitize | Không có nội dung mới đi vào sink nếu chưa kiểm tra |
| CSP header | Document response thực tế | Browser nhận đúng policy trên Network |
| Nonce | Hai response HTML độc lập | Nonce ngẫu nhiên, phù hợp giữa header và script của từng response |
| Hash | Inline script tĩnh thay đổi | Browser chặn khi hash không khớp policy |
| Inline handler | Event handler không được phép | Browser chặn theo CSP; code vẫn phải loại bỏ handler |
| Unsafe directives | Policy có unsafe-inline hoặc unsafe-eval | Review phát hiện và yêu cầu ngoại lệ có lý do |
| Resource source | Script/font/API từ host ngoài allowlist | Browser chặn và ghi nhận vi phạm |
| Report-Only | Resource chưa được policy cho phép | Có report nếu browser hỗ trợ; request chưa bị chặn bởi Report-Only |
| Trusted Types | String đi thẳng vào innerHTML | Bị chặn trên browser hỗ trợ khi policy yêu cầu trusted value |

Kiểm thử trong browser thực tế, không chỉ unit test string. Mở DevTools Console để xem CSP violation; dùng Network xác minh header, nonce và response cuối. Với test XSS, xác nhận DOM cuối cùng không có node/attribute ngoài allowlist và không có script hoặc request ngoài dự kiến.

## 14. Danh sách rà soát khi triển khai

- Mỗi dữ liệu có được encode tại đúng output context không?
- Có dùng textContent hoặc template auto-escape cho văn bản thuần không?
- Dữ liệu có bị nối vào inline script, event handler hoặc CSS source không?
- URL có được parse và allowlist scheme/host trước khi đưa vào href/src không?
- Rich HTML có qua sanitizer được duy trì với allowlist tối thiểu không?
- Có tránh thay đổi hoặc nối dữ liệu không tin cậy sau sanitization không?
- CSP có được gửi bằng response header trên mọi document quan trọng không?
- Policy có dùng nonce/hash thay vì cho phép inline script tùy ý không?
- Nonce có ngẫu nhiên mật mã, mới theo response và không bị lộ qua dữ liệu không tin cậy không?
- Có tránh unsafe-eval, unsafe-inline và host allowlist quá rộng không?
- base-uri, object-src, frame-ancestors, form-action và connect-src có được xem xét không?
- Trusted Types có được dùng như lớp kiểm soát sink, với policy thật sự sanitize không?
- Report-Only có được dùng để rollout và sau đó chuyển sang enforcement không?
- Có kiểm tra header và DOM cuối trên browser thực tế không?

CSP không thay thế output encoding vì CSP chỉ giới hạn một số hành vi mà browser được phép thực hiện; nó không giữ dữ liệu ở dạng dữ liệu tại từng output sink. Hãy encode theo ngữ cảnh hoặc sanitize HTML theo allowlist trước khi render, rồi dùng CSP strict policy như lớp phòng thủ bổ sung để giảm tác động nếu vẫn còn lỗi injection.
