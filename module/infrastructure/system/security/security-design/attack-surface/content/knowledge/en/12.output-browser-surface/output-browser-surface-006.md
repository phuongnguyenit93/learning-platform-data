# Reflected output: nhận diện và bảo vệ dữ liệu được phản hồi về trình duyệt

Ứng dụng web thường đưa dữ liệu từ request trở lại response để hiển thị kết quả tìm kiếm, thông báo lỗi, bộ lọc, tên tài khoản, đường dẫn hoặc trạng thái thao tác. Ví dụ, người dùng gửi từ khóa tìm kiếm và trang kết quả hiển thị lại từ khóa đó; một biểu mẫu đăng nhập hiển thị thông báo khi tên tài khoản không hợp lệ; hoặc trang lỗi hiển thị một phần URL đã yêu cầu. Việc phản hồi lại dữ liệu là chức năng bình thường, nhưng nếu dữ liệu không đáng tin được đưa vào HTML hoặc ngữ cảnh thực thi của trình duyệt mà không được xử lý đúng, ứng dụng có thể tạo ra **reflected cross-site scripting (reflected XSS)**.

**Reflected output** là dữ liệu từ request hoặc nguồn bên ngoài được phản chiếu trong response của ứng dụng. Bản thân việc phản chiếu không phải lúc nào cũng là lỗ hổng. Rủi ro xuất hiện khi trình duyệt diễn giải dữ liệu đó như markup, thuộc tính, URL, mã JavaScript hoặc nội dung có thể thực thi thay vì văn bản thuần. Một trang phản hồi dữ liệu độc hại trong ngữ cảnh không an toàn có thể khiến trình duyệt thực hiện hành động dưới origin của ứng dụng, với quyền và phiên của người dùng đang truy cập.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, reflected output cần được kiểm kê như một phần của browser attack surface. Cần xác định nguồn dữ liệu, đường đi qua server và template, ngữ cảnh hiển thị cuối cùng, các DOM sink ở phía client, chính sách bảo vệ trình duyệt và bằng chứng kiểm thử. Mục tiêu là bảo đảm dữ liệu không tin cậy luôn được diễn giải đúng theo ngữ cảnh, đồng thời phát hiện những đường phản chiếu chưa được bảo vệ.

## 1. Reflected output và reflected XSS

Một luồng phản chiếu đơn giản:

1. Người dùng gửi request có tham số, đường dẫn hoặc header.
2. Ứng dụng đọc dữ liệu từ request.
3. Dữ liệu được đưa vào template, thông báo, trang lỗi hoặc response.
4. Trình duyệt phân tích response theo quy tắc HTML, JavaScript, CSS hoặc URL.

Nếu ứng dụng đưa một giá trị không tin cậy vào vùng HTML text và mã hóa HTML đúng cách, trình duyệt hiển thị giá trị đó như văn bản. Nếu ứng dụng ghép giá trị vào HTML thô, một phần dữ liệu có thể bị hiểu thành thẻ hoặc thuộc tính. Nếu dữ liệu được đặt trong một ngữ cảnh JavaScript, CSS hoặc URL, các quy tắc bảo vệ cần khác với HTML text.

**Reflected XSS** là trường hợp dữ liệu do tác nhân kiểm soát được phản chiếu trong response và trình duyệt diễn giải nó thành nội dung thực thi. Tình huống phổ biến là tác nhân tạo một URL chứa dữ liệu đặc biệt rồi dụ nạn nhân mở URL đó. Server phản hồi trang có dữ liệu đã phản chiếu; nếu ngữ cảnh không an toàn, mã có thể chạy trong origin của ứng dụng.

Không phải mọi giá trị được phản chiếu đều là XSS. Một chuỗi hiển thị trong JSON thuần, một đoạn văn bản đã được HTML-encode hoặc một giá trị chỉ xuất hiện trong log server không tự động tạo XSS. Cần xác định trình duyệt có nhận response hay không, parser đang dùng là gì, dữ liệu đi vào sink nào và có thể thoát khỏi ngữ cảnh dữ liệu để trở thành cấu trúc hay không.

### 1.1. Phân biệt reflected, stored và DOM-based XSS

| Loại | Nguồn và vòng đời dữ liệu | Ví dụ khái quát |
|---|---|---|
| **Reflected XSS** | Dữ liệu từ request được phản hồi ngay trong response của request đó | Trang kết quả phản chiếu từ khóa tìm kiếm trong HTML không được encode |
| **Stored XSS** | Dữ liệu được lưu lại rồi hiển thị cho người dùng ở request sau hoặc phiên khác | Nội dung bình luận độc hại được lưu trong database và hiển thị trong trang quản trị |
| **DOM-based XSS** | JavaScript phía client đọc dữ liệu từ nguồn trình duyệt rồi đưa vào DOM sink không an toàn | Script đọc `location.hash` rồi gán trực tiếp vào `innerHTML` |

Các loại có thể kết hợp. Một giá trị từ query string có thể được server phản chiếu vào HTML, sau đó JavaScript phía client tiếp tục xử lý nó. Khi điều tra, phân loại theo đường dữ liệu và sink thực tế thay vì chỉ dựa vào tên endpoint.

## 2. Những nguồn dữ liệu có thể được phản chiếu

Không chỉ query parameter mới là nguồn đầu vào. Bất kỳ dữ liệu nào có thể bị caller hoặc bên ngoài kiểm soát đều cần được xem là không tin cậy cho đến khi được xác minh.

| Nguồn | Ví dụ vị trí xuất hiện | Điều cần kiểm tra |
|---|---|---|
| Query string | Từ khóa tìm kiếm, bộ lọc, tab, thông báo | Có được chèn vào HTML hoặc script không? |
| Path parameter | Slug, tên tài nguyên, route động | Có được dùng trong title, breadcrumb, thông báo lỗi không? |
| Form/body | Tên hiển thị, nội dung nhập, trường tìm kiếm | Có được phản hồi khi validation thất bại không? |
| HTTP header | `User-Agent`, `Referer`, header tùy chỉnh | Trang debug hoặc lỗi có hiển thị header không? |
| Cookie | Tùy chọn giao diện, giá trị trạng thái | Có được dùng trực tiếp để tạo markup không? |
| Dữ liệu bên thứ ba | Tên nhà cung cấp, thông điệp webhook, mô tả API | Có bị coi nhầm là dữ liệu đáng tin do đến từ đối tác không? |
| URL fragment | `location.hash` trong trình duyệt | JavaScript có đọc fragment rồi đưa vào DOM không? Fragment thường không được gửi trong HTTP request đến server |
| Thông tin lỗi | Tên route, tham số, thông điệp từ upstream | Có phản chiếu exception hoặc dữ liệu do người dùng kiểm soát không? |

Nguồn dữ liệu có thể đi qua nhiều bước biến đổi: URL decode, Unicode normalization, parse JSON, nối chuỗi, template rendering hoặc client-side routing. Hãy ghi nhận giá trị tại từng ranh giới quan trọng. Nếu gateway và ứng dụng giải mã hoặc chuẩn hóa khác nhau, một giá trị có thể được hiểu khác giữa các lớp.

## 3. Xác định ngữ cảnh đầu ra trước khi xử lý

Biện pháp an toàn phụ thuộc vào cách trình duyệt diễn giải vị trí dữ liệu. Không có một hàm encode duy nhất phù hợp cho mọi ngữ cảnh. Quy tắc quan trọng là **mã hóa đầu ra theo đúng ngữ cảnh tại thời điểm đưa dữ liệu vào sink**.

Các ngữ cảnh thường gặp:

1. Nội dung văn bản bên trong phần tử HTML.
2. Giá trị của thuộc tính HTML.
3. URL trong `href`, `src`, `action` hoặc thuộc tính điều hướng.
4. Chuỗi hoặc dữ liệu được nhúng trong JavaScript.
5. Giá trị được đưa vào CSS.
6. Dữ liệu JSON được client đọc rồi hiển thị trong DOM.
7. Nội dung HTML có định dạng do người dùng chủ động cung cấp.

Một chuỗi đã được HTML-encode không tự động an toàn khi đưa vào JavaScript hoặc URL. Tương tự, URL encoding không thay thế HTML attribute encoding nếu URL được đặt trong một thuộc tính HTML. Cần xác định parser nào xử lý giá trị tiếp theo và áp dụng quy tắc cho parser đó.

## 4. HTML text context

Khi hiển thị dữ liệu trong nội dung văn bản của một phần tử HTML, các ký tự có ý nghĩa cấu trúc cần được encode thành HTML entities. Tối thiểu cần xử lý `&`, `<` và `>`; khi dùng chung hàm cho nhiều ngữ cảnh, dấu nháy kép và nháy đơn cũng nên được encode.

Ví dụ template không an toàn:

```html
<p>Kết quả tìm kiếm: {{ rawSearchTerm }}</p>
```

Nếu `rawSearchTerm` được chèn nguyên dạng, trình duyệt có thể phân tích các ký tự markup thành cấu trúc HTML. Ví dụ an toàn hơn khi template engine hỗ trợ auto-escaping:

```html
<p>Kết quả tìm kiếm: {{ searchTerm }}</p>
```

Trong ví dụ này, `{{ ... }}` phải là cú pháp auto-escape của engine đang dùng. Cú pháp template khác nhau tùy framework; cần xác minh cấu hình auto-escape thực sự được bật. Không dùng helper `raw`, `safe`, `html` hoặc cơ chế tắt escaping cho dữ liệu không tin cậy.

Nếu tạo DOM bằng JavaScript, ưu tiên `textContent` hoặc `createTextNode`:

```javascript
const message = document.querySelector("#message");
message.textContent = searchTerm;
```

`textContent` đưa dữ liệu vào như văn bản. Tránh gán dữ liệu không tin cậy vào `innerHTML`, `outerHTML`, `insertAdjacentHTML` hoặc `document.write` khi không có nhu cầu tạo markup đã được kiểm soát.

## 5. HTML attribute context

Giá trị trong thuộc tính HTML cần được đặt trong dấu nháy và encode phù hợp. Không tạo thuộc tính không có dấu nháy bằng cách nối chuỗi từ input. Tránh đưa dữ liệu không tin cậy vào thuộc tính sự kiện như `onclick`, `onerror`, `onload` hoặc các thuộc tính có thể thực thi script.

Ví dụ an toàn về cấu trúc template:

```html
<input type="text" name="q" value="{{ searchTerm }}">
```

Điều kiện: template engine phải HTML-attribute-escape giá trị và giữ cấu trúc thuộc tính cố định. Không tạo tên thuộc tính từ dữ liệu caller. Không đặt một chuỗi tùy ý vào thuộc tính sự kiện hoặc thuộc tính có ngữ nghĩa thực thi.

Với DOM API, dùng thuộc tính cụ thể và dữ liệu đã được kiểm tra. Ví dụ đặt giá trị input:

```javascript
const field = document.querySelector("#search-term");
field.value = searchTerm;
```

Nếu cần đặt thuộc tính tùy ý, dùng allowlist tên thuộc tính và kiểm tra giá trị theo semantics của thuộc tính. Không coi `setAttribute` là an toàn cho mọi tên thuộc tính; `setAttribute("onclick", untrustedValue)` vẫn có thể tạo handler nguy hiểm.

## 6. URL context và redirect

URL trong `href`, `src`, `action`, `formaction` hoặc `location` cần được xử lý theo hai bước riêng:

1. **Kiểm tra URL theo mục đích:** scheme, hostname, port, đường dẫn và đích đến có thuộc phạm vi được phép không?
2. **Encode đúng ngữ cảnh:** nếu URL được đặt trong HTML attribute, tiếp tục HTML-attribute-encode toàn bộ giá trị sau khi URL đã được xác thực.

Không chỉ encode chuỗi URL rồi cho rằng nó an toàn. Một URL có thể hợp lệ về cú pháp nhưng dùng scheme không được phép hoặc trỏ đến hostname không tin cậy. Với link điều hướng bên ngoài, thường chỉ cho phép `https` (và `http` nếu sản phẩm thực sự cần). Từ chối các scheme thực thi như `javascript:` và các dạng không được hỗ trợ. Nếu chỉ cho phép một số domain, so sánh hostname đã parse theo allowlist chính xác; không dùng kiểm tra chuỗi con đơn giản như `endsWith` thiếu ranh giới domain.

Ví dụ an toàn về cấu trúc:

```html
<a href="{{ validatedHttpsUrl }}">Mở tài liệu</a>
```

Ở đây `validatedHttpsUrl` phải được parse và kiểm tra scheme/host theo chính sách, sau đó được template engine encode cho thuộc tính HTML. Không lấy URL tùy ý từ request rồi chèn thẳng vào `href`.

Với URL có thành phần động, encode từng thành phần theo đúng vị trí (path segment, query value) bằng API URL chuẩn. Không encode toàn bộ URL một cách mù quáng vì có thể thay đổi dấu phân cách và semantics. Không nối trực tiếp chuỗi người dùng vào hostname, scheme hoặc phần authority.

### 6.1. Reflected output và open redirect

Một tham số `returnUrl`, `next` hoặc `redirect` có thể được phản chiếu vào header `Location` hoặc dùng trong JavaScript điều hướng. Nếu ứng dụng cho phép chuyển hướng đến domain do caller kiểm soát, đây có thể là **open redirect**. Open redirect là vấn đề riêng với XSS, dù cả hai có thể xuất phát từ cùng một trường đầu vào và có thể hỗ trợ phishing hoặc chuỗi tấn công khác.

Để giảm rủi ro, ưu tiên dùng mã đích nội bộ hoặc đường dẫn tương đối đã được kiểm tra. Nếu cần redirect đến domain ngoài, dùng allowlist hostname chính xác và xác minh scheme. Không tự động tin URL chỉ vì nó bắt đầu bằng tên miền của tổ chức; các dạng userinfo, subdomain giả, encoded delimiter và redirect lồng nhau có thể làm kiểm tra chuỗi đơn giản sai lệch.

## 7. JavaScript context

Nhúng dữ liệu không tin cậy trực tiếp vào mã JavaScript là một trong những ngữ cảnh khó bảo vệ nhất. Dữ liệu có thể bị diễn giải thành dấu nháy, dấu phân cách, biểu thức hoặc đoạn mã nếu được nối chuỗi sai cách.

Ví dụ không an toàn:

```html
<script>
  const searchTerm = "{{ searchTerm }}";
</script>
```

HTML escaping thông thường không nhất thiết an toàn cho JavaScript string context. Cách tốt hơn là tránh nhúng dữ liệu vào script inline. Đưa dữ liệu qua một endpoint JSON riêng, sau đó client parse JSON và dùng `textContent` hoặc DOM API an toàn để hiển thị.

Nếu kiến trúc buộc phải nhúng dữ liệu JSON vào HTML, dùng serializer chuyên dụng và cơ chế escaping dành riêng cho embedding trong HTML script context. Đặc biệt cần xử lý ký tự `<` để chuỗi `</script>` không kết thúc phần tử script theo quy tắc HTML parser; tùy triển khai, các ký tự `>`, `&`, U+2028 và U+2029 cũng cần được xử lý theo serializer và ngữ cảnh. Chỉ `JSON.stringify` không phải lúc nào cũng đủ để nhúng an toàn vào thẻ script.

Không dùng `eval`, `new Function`, `setTimeout(string)` hoặc `setInterval(string)` với dữ liệu đầu vào. Dữ liệu JSON nên được parse bằng `JSON.parse` hoặc API chuẩn, rồi được xác thực theo schema trước khi sử dụng.

## 8. CSS context

Không đưa dữ liệu không tin cậy trực tiếp vào CSS, tên selector, khai báo style hoặc URL trong CSS. CSS có cú pháp và cách diễn giải riêng; HTML encoding không bảo vệ mọi vị trí trong style.

Ưu tiên:

- Dùng class CSS cố định và chọn class từ allowlist.
- Với giá trị số như chiều rộng hoặc vị trí, parse thành kiểu số, giới hạn min/max và thêm đơn vị cố định trong code.
- Với màu sắc, chọn từ tập mã màu đã được định nghĩa thay vì chấp nhận chuỗi CSS tùy ý.
- Không ghép dữ liệu vào `<style>`, thuộc tính `style` hoặc CSS `url(...)`.
- Nếu cần hỗ trợ theme tùy chỉnh, dùng cấu trúc dữ liệu giới hạn và ánh xạ sang biến CSS được kiểm soát.

Ví dụ: thay vì đặt `style="color: USER_VALUE"`, xác thực một giá trị enum như `primary`, `warning` hoặc `muted`, rồi ánh xạ sang class CSS cố định.

## 9. JSON response và dữ liệu hiển thị ở client

Một API trả JSON không tự động tạo XSS chỉ vì response chứa chuỗi đặc biệt. Trình duyệt và client cần xử lý response theo đúng media type và API DOM.

Các nguyên tắc:

- Trả `Content-Type: application/json` cho JSON response và dùng serializer chuẩn.
- Không phục vụ JSON nhạy cảm như HTML hoặc JavaScript chỉ để tiện hiển thị.
- Cấu hình `X-Content-Type-Options: nosniff` để giảm việc trình duyệt tự suy đoán kiểu nội dung trong những tình huống hỗ trợ.
- Khi client nhận JSON, parse bằng `response.json()` hoặc parser chuẩn.
- Hiển thị field bằng `textContent`, input `.value` hoặc component framework có escaping mặc định.
- Không chuyển chuỗi JSON hoặc field trong JSON vào `innerHTML` mà không xử lý riêng.

Ví dụ client:

```javascript
const response = await fetch("/api/search?q=" + encodeURIComponent(searchTerm));
const result = await response.json();

document.querySelector("#result-title").textContent = result.title;
```

Việc response là JSON không bảo vệ ứng dụng nếu client sau đó đưa `result.title` vào HTML thô. Rủi ro phụ thuộc vào sink cuối cùng.

## 10. DOM sink và luồng xử lý phía trình duyệt

Ngay cả khi server không phản chiếu dữ liệu trong HTML, JavaScript phía client có thể đọc URL, fragment, `postMessage`, storage hoặc dữ liệu API rồi đưa vào sink nguy hiểm. Khi review browser surface, cần kiểm tra cả server-rendered output và client-side DOM manipulation.

| Sink/API | Cách sử dụng an toàn hơn |
|---|---|
| `textContent` | Hiển thị dữ liệu như văn bản |
| `createTextNode` | Tạo node văn bản thay vì parse HTML |
| `input.value` | Đặt giá trị form control |
| `innerHTML` / `outerHTML` | Tránh với dữ liệu không tin cậy; nếu cần HTML, sanitize bằng thư viện chuyên dụng |
| `insertAdjacentHTML` | Tránh dữ liệu thô; dùng DOM construction hoặc sanitizer |
| `document.write` | Tránh trong ứng dụng hiện đại, đặc biệt với dữ liệu động |
| `eval` / `new Function` | Không dùng với dữ liệu nhận từ request hoặc API |
| `setTimeout` / `setInterval` dạng chuỗi | Dùng callback function thay cho chuỗi mã |
| `location` / `window.open` | Xác thực URL, scheme và đích đến theo allowlist |
| `setAttribute` | Kiểm soát tên thuộc tính và validate theo semantics; tránh event handler |

Các framework hiện đại thường tự escape khi render text, nhưng cơ chế này có thể bị vô hiệu hóa bằng API raw HTML, directive đặc biệt hoặc component tùy chỉnh. Cần xác định rõ thư viện và phiên bản, không chỉ dựa vào tên framework.

### 10.1. Nguồn DOM thường gặp

Các nguồn dữ liệu có thể gồm `location.search`, `location.hash`, `document.referrer`, `window.name`, `postMessage`, `localStorage`, `sessionStorage` và response từ API. URL fragment thường không được gửi lên server trong HTTP request; nếu script đọc fragment rồi đưa vào DOM, đó là đường DOM-based XSS cần review riêng.

Với `postMessage`, kiểm tra `origin` của message sender, cấu trúc message, kiểu dữ liệu và quyền hành động trước khi xử lý. Không tin message chỉ vì nó đến từ một frame hoặc cửa sổ đang mở trong cùng quy trình người dùng.

## 11. Sanitization khi sản phẩm cần cho phép HTML

Một số chức năng cần hiển thị nội dung định dạng do người dùng tạo, như mô tả sản phẩm, bài viết hoặc bình luận có liên kết. Trong trường hợp này, encode toàn bộ HTML sẽ hiển thị markup như văn bản và làm mất định dạng. Có thể cần **HTML sanitization** bằng thư viện chuyên dụng với allowlist element, attribute và URL scheme.

Sanitization khác với output encoding:

- **Output encoding** biến dữ liệu thành văn bản an toàn trong một ngữ cảnh cụ thể.
- **Sanitization** phân tích HTML và loại bỏ cấu trúc/thuộc tính không được phép trong nội dung HTML có chủ đích.

Không tự viết sanitizer bằng regex hoặc thay thế một vài chuỗi. HTML có parser, entity, namespace, attribute và cấu trúc lồng nhau phức tạp. Dùng thư viện được duy trì, cập nhật thường xuyên và cấu hình theo nhu cầu tối thiểu.

Khi dùng sanitizer:

- Chỉ cho phép element cần thiết, ví dụ đoạn văn, danh sách và liên kết.
- Loại bỏ event handler, scriptable URL, embed, form và element không cần thiết.
- Kiểm tra scheme của link và image source.
- Không cho phép style tùy ý nếu sản phẩm không cần.
- Sanitize ở ranh giới trước khi lưu hoặc trước khi render theo kiến trúc đã chọn; tránh biến dữ liệu chưa làm sạch thành “safe” vĩnh viễn nếu policy có thể thay đổi.
- Không tái sử dụng nội dung đã sanitize cho ngữ cảnh khác như JavaScript, CSS hoặc URL.
- Kiểm thử sanitizer khi nâng cấp thư viện và cấu hình.

Nếu không cần HTML do người dùng cung cấp, lựa chọn an toàn và đơn giản hơn là lưu dữ liệu như văn bản và render bằng output encoding.

## 12. Template engine và server-side rendering

Template engine thường có cơ chế auto-escaping, nhưng cách hoạt động phụ thuộc engine, cấu hình và vị trí dữ liệu. Một template có thể tự động escape HTML text nhưng không an toàn nếu dữ liệu được đưa vào JavaScript, CSS hoặc URL.

Khi review:

- Xác minh auto-escape đang bật cho template và file thực tế.
- Tìm API tắt escaping như `safe`, `raw`, `unsafeHTML` hoặc tương đương.
- Không đánh dấu dữ liệu request là “trusted HTML” chỉ để tránh lỗi hiển thị.
- Dùng helper theo đúng ngữ cảnh, không dùng một hàm HTML escape cho mọi sink.
- Kiểm tra layout, partial, component, email template và trang lỗi dùng chung.
- Đảm bảo thông báo từ upstream hoặc exception không được chèn trực tiếp vào template.
- Kiểm thử cả trang SSR và nội dung được hydrate/điều chỉnh sau khi JavaScript chạy.

Đối với ứng dụng đa ngôn ngữ, thông điệp lỗi và nội dung bản địa hóa cũng cần được xem là đầu ra. Chuỗi dịch có thể chứa placeholder; cần bảo đảm dữ liệu thay thế được escape ở nơi render thay vì nối HTML trước khi dịch.

## 13. Security headers và biện pháp phòng thủ nhiều lớp

Output encoding theo ngữ cảnh là biện pháp chính để ngăn dữ liệu bị diễn giải thành mã. Security headers bổ sung một lớp giảm thiểu nếu một đường output bị bỏ sót.

### 13.1. Content Security Policy (CSP)

CSP cho phép website khai báo nguồn script, style, image, frame và các tài nguyên khác được phép tải hoặc thực thi. Một CSP nghiêm ngặt có thể giảm tác động của một số lỗi XSS, đặc biệt khi dùng nonce hoặc hash cho script được phê duyệt và tránh `unsafe-inline`/`unsafe-eval`.

Ví dụ minh họa policy cần được điều chỉnh theo ứng dụng:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'
```

Nonce phải được tạo ngẫu nhiên cho từng response, gắn đúng với script được phê duyệt và không được dùng lại cố định. Ví dụ trên chưa bao gồm mọi directive cần thiết cho mọi ứng dụng; có thể cần `connect-src`, `img-src`, `style-src`, `form-action` hoặc chính sách frame phù hợp. Hãy triển khai ở chế độ Report-Only để quan sát vi phạm trước khi cưỡng chế nếu ứng dụng có nhiều tích hợp.

CSP không thay thế output encoding, sanitization hay kiểm soát DOM sink. Tránh dùng `unsafe-inline` và `unsafe-eval` nếu không có lý do đã đánh giá; các ngoại lệ này làm giảm đáng kể hiệu quả policy.

### 13.2. Các header liên quan

| Header | Mục đích |
|---|---|
| `Content-Type` | Khai báo đúng loại nội dung, ví dụ `text/html; charset=utf-8` hoặc `application/json` |
| `X-Content-Type-Options: nosniff` | Hạn chế trình duyệt tự suy đoán kiểu nội dung trong các tình huống hỗ trợ |
| `Content-Security-Policy` | Giới hạn nguồn và cách thực thi tài nguyên trình duyệt |
| `Referrer-Policy` | Giới hạn thông tin URL được gửi trong `Referer` |
| `Strict-Transport-Security` | Yêu cầu trình duyệt dùng HTTPS cho host theo thời hạn policy |
| `frame-ancestors` trong CSP | Kiểm soát website nào có thể nhúng trang trong frame |

Header `X-XSS-Protection` là cơ chế cũ, không nên dựa vào nó như biện pháp bảo vệ hiện đại. Một số trình duyệt đã bỏ hỗ trợ hoặc không còn khuyến nghị sử dụng. Tập trung vào output encoding, CSP, Trusted Types khi phù hợp và loại bỏ DOM sink không an toàn.

### 13.3. Trusted Types

Trusted Types là cơ chế trình duyệt giúp kiểm soát việc đưa chuỗi vào một số DOM sink nhạy cảm, thông qua policy tạo ra kiểu dữ liệu được tin cậy. Khi được hỗ trợ và cấu hình cưỡng chế phù hợp, cơ chế này giúp phát hiện hoặc ngăn các luồng string không được kiểm soát đi vào sink như `innerHTML`.

Trusted Types không tự sanitize nội dung. Policy phải dùng sanitizer đáng tin cậy và không được tạo một policy “tin mọi chuỗi”. Cần đánh giá hỗ trợ trình duyệt, thư viện và các component hiện có trước khi bật cưỡng chế.

## 14. Xác minh reflected output có kiểm soát

Review nên bắt đầu bằng việc xác định điểm phản chiếu và ngữ cảnh, sau đó kiểm tra cách trình duyệt phân tích response. Chỉ thực hiện trên ứng dụng và môi trường được phép; ưu tiên staging, tài khoản thử nghiệm và dữ liệu không nhạy cảm.

### 14.1. Quy trình review

1. **Xác định phạm vi:** hostname, route, template, API và môi trường thuộc phạm vi kiểm tra.
2. **Lập danh sách nguồn:** query, path, body, header, cookie, dữ liệu upstream và DOM source.
3. **Theo dõi data flow:** tìm nơi đọc, decode, normalize, nối chuỗi, render và đưa vào DOM.
4. **Xác định context:** HTML text, attribute, URL, JavaScript, CSS, JSON hoặc rich HTML.
5. **Kiểm tra encoding/sanitization:** xác minh đúng hàm cho đúng context, auto-escape và các điểm tắt bảo vệ.
6. **Kiểm tra client-side sink:** `innerHTML`, `document.write`, `eval`, `location`, `postMessage` và component raw HTML.
7. **Kiểm tra header:** Content-Type, charset, CSP, Referrer-Policy, nosniff và Trusted Types nếu dùng.
8. **Thử nghiệm an toàn:** dùng marker vô hại có ký tự đặc biệt để xác định cách dữ liệu được phản hồi và parse; không dùng payload đánh cắp cookie hoặc thực hiện hành động thật.
9. **Đánh giá tác động:** người dùng nào có thể bị ảnh hưởng, quyền của origin, dữ liệu và hành động có thể tiếp cận.
10. **Khắc phục và xác minh lại:** áp dụng encoding/sanitization đúng context, loại bỏ sink nguy hiểm và kiểm thử cả chức năng hợp lệ.

### 14.2. Bằng chứng cần thu thập

- Request mẫu đã loại bỏ thông tin xác thực.
- Response header và đoạn response liên quan đã redacted.
- Nguồn dữ liệu và đường đi đến sink.
- Ngữ cảnh parser và hành vi DOM quan sát được.
- Framework/template engine, cấu hình escaping và phiên bản thư viện.
- Security headers có hiệu lực trên response.
- Tài khoản thử nghiệm, môi trường, thời điểm và kết quả kiểm thử.
- Chủ sở hữu route/template và trạng thái khắc phục.

Không lưu URL chứa token thật, cookie, session ID hoặc dữ liệu cá nhân trong báo cáo. Không gửi link kiểm thử có nội dung thực thi đến người dùng hoặc hệ thống ngoài phạm vi.

## 15. Ví dụ: trang tìm kiếm phản chiếu query parameter

Giả sử ứng dụng có trang `/search` nhận tham số `q` và hiển thị tiêu đề “Kết quả cho: ...”. Nếu server nối `q` trực tiếp vào HTML response, dữ liệu có thể bị trình duyệt phân tích như markup. Nếu trang dùng template auto-escape đúng cách, giá trị sẽ được hiển thị như văn bản.

Ví dụ an toàn:

```html
<h1>Kết quả cho: {{ query }}</h1>
<input name="q" value="{{ query }}">
```

Để an toàn, template engine phải escape riêng cho HTML text và HTML attribute theo đúng context. Không dùng raw HTML helper. Nếu trang dùng JavaScript để cập nhật tiêu đề sau khi nhận JSON, hãy đặt `textContent` thay vì `innerHTML`.

Ví dụ client-side:

```javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";

document.querySelector("#search-heading").textContent = `Kết quả cho: ${query}`;
```

Ở đây query string được đọc từ trình duyệt và đưa vào text node. Nếu cùng giá trị được dùng cho URL, thuộc tính HTML hoặc rich text, cần xác thực và xử lý theo ngữ cảnh mới; không tái sử dụng kết quả đã xử lý cho một context khác.

## 16. Kiểm kê reflected output surface

Inventory cần nối nguồn dữ liệu với response và sink. Một bản ghi có thể dùng các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Surface ID | Định danh route, template hoặc component |
| Application/owner | Ứng dụng và nhóm chịu trách nhiệm |
| Source | Query, path, body, header, cookie, upstream hoặc DOM source |
| Endpoint/view | Route, page, component hoặc API response |
| Output context | HTML text, attribute, URL, JavaScript, CSS, JSON hoặc rich HTML |
| Sink | Template variable, DOM API, redirect, script hoặc style insertion |
| Protection | Auto-escape, context encoder, sanitizer, allowlist hoặc Trusted Types |
| Client behavior | Framework, hydration, DOM manipulation và third-party script |
| Headers | Content-Type, CSP, nosniff, Referrer-Policy và các policy liên quan |
| Authentication | Người dùng/role có thể truy cập trang và quyền của origin |
| Data sensitivity | Dữ liệu phản chiếu có chứa thông tin cá nhân, token hoặc dữ liệu nội bộ không |
| Evidence | Request/response redacted, source code reference và test result |
| Remediation | Hành động, owner, trạng thái và ngày xác minh lại |

Không ghi giá trị cookie, session, token hoặc payload nhạy cảm vào inventory. Lưu tên field, context, đường dẫn code và bằng chứng đã redacted là đủ để truy vết trong đa số trường hợp.

## 17. Xử lý khi phát hiện reflected XSS

Khi xác nhận một đường phản chiếu không an toàn:

- Xác định chính xác nguồn, route, template/DOM sink và ngữ cảnh trình duyệt.
- Xác định ai có thể gửi request và nhóm người dùng có thể bị ảnh hưởng.
- Loại bỏ việc nối dữ liệu không tin cậy vào HTML/script/style; dùng text node hoặc template auto-escape.
- Với nội dung HTML có chủ đích, áp dụng sanitizer chuyên dụng theo allowlist.
- Với URL, kiểm tra scheme/host/redirect đích và encode thuộc tính đúng context.
- Kiểm tra mọi bản sao của template/helper/component có dùng chung sink.
- Triển khai CSP và các header phù hợp như lớp giảm thiểu bổ sung.
- Kiểm tra log, báo cáo lỗi và dữ liệu telemetry để xác định có token hoặc dữ liệu nhạy cảm bị lộ không.
- Thêm regression test cho các ký tự đặc biệt, field lạ và các context liên quan.
- Cập nhật inventory, owner và bằng chứng sau khắc phục.

Nếu có bằng chứng XSS đã bị khai thác, xử lý theo quy trình ứng phó sự cố: đánh giá phiên và tài khoản bị ảnh hưởng, thu hồi session/token có nguy cơ, kiểm tra hành động bất thường và thông báo theo chính sách tổ chức. CSP không thay thế bước điều tra này.

## 18. Sai lầm thường gặp

- **Chỉ validate input rồi cho rằng output an toàn:** dữ liệu hợp lệ về định dạng vẫn có thể chứa ký tự cấu trúc nguy hiểm trong context khác.
- **Dùng một hàm encode cho mọi context:** HTML, attribute, URL, JavaScript và CSS có quy tắc khác nhau.
- **Tin template engine tự escape trong mọi trường hợp:** raw helper, component tùy chỉnh hoặc script context có thể bỏ qua auto-escape.
- **Dùng `innerHTML` để hiển thị text:** khiến trình duyệt parse dữ liệu như markup.
- **Cho rằng JSON response luôn an toàn:** client có thể đưa field JSON vào DOM sink nguy hiểm.
- **Chỉ encode URL mà không validate scheme/host:** URL thực thi hoặc redirect ngoài domain vẫn có thể được chấp nhận.
- **Dùng regex tự viết để sanitize HTML:** không xử lý đầy đủ cú pháp và parser của HTML.
- **Tin `HttpOnly` hoặc CSP thay cho output encoding:** đây là lớp bảo vệ khác và không giải quyết mọi đường phản chiếu.
- **Quên header, trang lỗi và giao diện quản trị:** các đường hiển thị ít được chú ý vẫn có thể phản chiếu dữ liệu.
- **Chỉ kiểm tra server response:** DOM-based sink có thể xuất hiện sau khi JavaScript xử lý dữ liệu.
- **Không kiểm tra thư viện bên thứ ba:** widget, analytics hoặc component nhúng có thể tạo thêm DOM sink.
- **Không kiểm thử sau khi nâng cấp framework/sanitizer:** thay đổi cấu hình có thể làm mất auto-escaping hoặc thay đổi hành vi.

## 19. Tự kiểm tra

1. Reflected output khác reflected XSS ở điểm nào? Vì sao không phải mọi dữ liệu phản chiếu đều là lỗ hổng?
2. Vì sao HTML text encoding không thể được dùng thay cho JavaScript hoặc URL encoding?
3. Một giá trị query string được đưa vào `innerHTML` khác gì so với đưa vào `textContent`?
4. Khi đưa URL vào `href`, cần xác minh những thuộc tính nào ngoài việc encode HTML attribute?
5. Vì sao `JSON.stringify` đơn thuần không phải lúc nào cũng đủ để nhúng dữ liệu vào thẻ `<script>`?
6. Khi nào cần HTML sanitization thay vì output encoding? Vì sao không nên tự viết sanitizer bằng regex?
7. CSP và Trusted Types bổ sung cho output encoding như thế nào và giới hạn của chúng là gì?
8. Inventory reflected output cần ghi những thông tin nào để nối source, context và sink?

Khi trả lời được các câu hỏi này, bạn có thể nhận diện dữ liệu được phản chiếu trong response, phân biệt các loại XSS, xác định context mà trình duyệt sẽ phân tích và chọn biện pháp encoding hoặc sanitization phù hợp. Việc duy trì inventory từ source đến sink, kiểm soát DOM API và áp dụng security headers giúp giảm bề mặt tấn công của trình duyệt khi ứng dụng, template hoặc tích hợp thay đổi.
