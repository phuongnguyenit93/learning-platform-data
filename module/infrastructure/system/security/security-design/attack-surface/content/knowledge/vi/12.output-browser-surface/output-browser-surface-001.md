# HTML response

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích HTML response như một phần của bề mặt tấn công trình duyệt, nhận diện dữ liệu và chức năng được đưa vào trang, phân biệt các ngữ cảnh output cần mã hóa khác nhau, đồng thời đánh giá rủi ro XSS, HTML injection, rò rỉ dữ liệu, cache sai và cấu hình header thiếu an toàn. Bạn cũng sẽ biết cách review template và response header, áp dụng CSP và các biện pháp bảo vệ trình duyệt, kiểm tra an toàn trong phạm vi được phê duyệt và theo dõi thay đổi sau phát hành.

## 1. HTML response là gì?

**HTML response** là nội dung HTML mà server hoặc một lớp render trả về cho trình duyệt để tạo trang. Response có thể chứa cấu trúc HTML, văn bản, thuộc tính, form, liên kết, metadata, script, style, dữ liệu khởi tạo ứng dụng và tham chiếu đến các tài nguyên khác.

Một response HTML thường gồm:

- **Document structure:** `doctype`, `html`, `head`, `body` và các phần tử giao diện.
- **Text content:** nội dung trang, thông báo, tên người dùng, dữ liệu sản phẩm hoặc kết quả tìm kiếm.
- **Attributes:** `href`, `src`, `value`, `data-*`, `title`, `class`, `style` và các thuộc tính khác.
- **Forms:** trường nhập liệu, hidden input, action URL và thông tin chống CSRF.
- **Metadata:** title, description, canonical URL, Open Graph và các thẻ meta khác.
- **Executable content:** script inline, module, event handler hoặc mã khởi tạo ứng dụng.
- **Embedded state:** dữ liệu ban đầu được serialize vào trang để framework phía client hydrate ứng dụng.
- **Resource references:** CSS, JavaScript, font, image, iframe và các tài nguyên bên ngoài.

HTML response không chỉ hiển thị dữ liệu. Trình duyệt phân tích nội dung theo quy tắc cú pháp riêng và có thể thực thi script, điều hướng, gửi form, tải tài nguyên hoặc lưu dữ liệu vào cache. Một giá trị không đáng tin cậy được đặt sai ngữ cảnh có thể biến thành HTML hoặc mã thực thi.

HTML response vì vậy là ranh giới giữa dữ liệu ứng dụng và bộ phân tích của trình duyệt. Mọi dữ liệu động được đưa vào response cần được xử lý theo đúng ngữ cảnh, và các chính sách bảo vệ phải được áp dụng nhất quán trên mọi route và loại trang.

## 2. Luồng tạo và phân phối HTML

Một trang có thể được tạo theo nhiều cách: server-side rendering (SSR), static generation, client-side rendering (CSR), hoặc kết hợp SSR với hydration. Dù cách render khác nhau, trình duyệt vẫn nhận HTML hoặc một tài liệu tương đương cần được xử lý an toàn.

```mermaid
flowchart TD
    A[Request từ browser] --> B[Router / controller]
    B --> C[Authentication và authorization]
    C --> D[Load dữ liệu và view model]
    D --> E[Template / rendering engine]
    E --> F[HTML response]
    F --> G[Response headers và cache policy]
    G --> H[Browser HTML parser]
    H --> I[DOM và CSSOM]
    I --> J[Script, form và resource loading]
    J --> K[Client-side behavior]
```

Các điểm cần xem xét:

- Dữ liệu được lấy từ database, API, người dùng, tenant, URL hay hệ thống bên ngoài?
- Quyền truy cập được kiểm tra trước khi dữ liệu được đưa vào view model chưa?
- Template engine có tự động escape theo ngữ cảnh không?
- Có đoạn nào render raw HTML hoặc tắt auto-escaping không?
- Script inline và dữ liệu khởi tạo được serialize như thế nào?
- Response header có đúng content type, charset, CSP và cache policy không?
- CDN, reverse proxy hoặc service worker có thể cache và phân phối lại response cho người khác không?
- Những route lỗi, redirect, trang đăng nhập và trang quản trị có cùng baseline bảo mật không?

Một trang có thể an toàn ở bước render ban đầu nhưng trở nên không an toàn khi JavaScript đọc query parameter rồi cập nhật DOM. Vì vậy, review cần xem cả response ban đầu lẫn hành vi client sau khi trang tải.

## 3. Phân loại dữ liệu được đưa vào HTML

Trước khi đánh giá cách render, hãy xác định nguồn và mức độ tin cậy của dữ liệu.

| Nguồn dữ liệu | Ví dụ | Câu hỏi cần kiểm tra |
|---|---|---|
| Dữ liệu hệ thống | Tên sản phẩm, trạng thái đơn hàng | Có được lọc theo quyền và tenant không? |
| Dữ liệu người dùng | Tên hiển thị, bình luận, địa chỉ | Có thể chứa ký tự đặc biệt hoặc HTML không? |
| Query/path parameter | Từ khóa tìm kiếm, return URL | Có được kiểm tra và mã hóa theo ngữ cảnh không? |
| Dữ liệu bên thứ ba | Nội dung tích hợp, profile từ IdP | Nguồn có thể bị sửa hoặc chứa markup không? |
| Cấu hình tenant | Logo, màu sắc, URL hỗ trợ | Có giới hạn scheme, URL và loại nội dung không? |
| Dữ liệu khởi tạo client | User profile, feature flag, API state | Có chứa secret hoặc dữ liệu vượt quyền không? |
| Thông báo lỗi | Validation message, exception detail | Có tiết lộ stack trace hoặc dữ liệu nội bộ không? |

Không nên xem dữ liệu là đáng tin chỉ vì nó được lưu trong database. Dữ liệu có thể được nhập từ người dùng, đồng bộ từ đối tác hoặc được tạo từ một nguồn đã bị xâm nhập. Khi dữ liệu đi qua nhiều hệ thống, cần giữ thông tin về nguồn và áp dụng xử lý an toàn tại nơi xuất ra HTML.

## 4. Output encoding theo ngữ cảnh

**Output encoding** chuyển các ký tự đặc biệt thành dạng mà trình duyệt diễn giải như dữ liệu trong ngữ cảnh cụ thể. Mục tiêu là giữ nguyên ý nghĩa nội dung mà không cho dữ liệu trở thành cú pháp HTML, thuộc tính, URL, CSS hoặc JavaScript.

Không có một hàm escape duy nhất phù hợp cho mọi vị trí. Cách xử lý phụ thuộc vào nơi giá trị được chèn vào.

| Ngữ cảnh | Ví dụ | Cách xử lý |
|---|---|---|
| HTML text node | `<p>tên người dùng</p>` | HTML text encoding hoặc template auto-escape |
| HTML attribute | `<input value="...">` | Attribute encoding và luôn đặt giá trị trong dấu nháy |
| URL attribute | `<a href="...">` | Parse và allowlist scheme/host, sau đó encode attribute |
| JavaScript string | Script inline chứa dữ liệu | Tránh chèn trực tiếp; dùng serializer an toàn hoặc dữ liệu JSON riêng |
| CSS value | Giá trị động trong style | Tránh ghép CSS; dùng property/value allowlist |
| Rich HTML | Nội dung cho phép định dạng | Sanitizer HTML được duy trì với allowlist rõ ràng |

### 4.1. HTML text context

Khi hiển thị dữ liệu như tên, tiêu đề hoặc thông báo, dùng template auto-escaping hoặc API đặt text. Ký tự như dấu ngoặc nhọn và dấu ampersand phải được biểu diễn sao cho parser xem chúng là văn bản.

Ví dụ an toàn trong JavaScript:

```javascript
const heading = document.querySelector("#welcome");
heading.textContent = userDisplayName;
```

`textContent` đặt nội dung dưới dạng text. Nếu dùng `innerHTML`, trình duyệt sẽ phân tích chuỗi như markup; chỉ dùng khi nội dung đã được tạo từ nguồn tin cậy hoặc được sanitize đúng cách.

### 4.2. HTML attribute context

Giá trị động trong thuộc tính cần được attribute-encode và đặt trong dấu nháy. Không nối chuỗi trực tiếp để tạo thuộc tính hoặc tên thuộc tính. Tránh cho người dùng kiểm soát thuộc tính sự kiện như `onclick`, `onerror` hoặc `onload`.

Giá trị của thuộc tính URL cần thêm bước kiểm tra URL. Attribute encoding không ngăn một scheme nguy hiểm được diễn giải như `javascript:` trong những thuộc tính có thể điều hướng hoặc tải nội dung.

### 4.3. URL context

Khi render `href`, `src`, `action` hoặc URL trong metadata, hãy parse URL bằng thư viện phù hợp, xác minh scheme và host theo nhu cầu, rồi mới encode để đưa vào attribute. Chỉ cho phép các scheme cần thiết, thường là `https` và đôi khi `http` cho trường hợp đã được chấp thuận; từ chối `javascript:`, `data:` hoặc scheme khác nếu không có nhu cầu được đánh giá riêng.

Nếu URL phải trỏ đến domain nội bộ hoặc đối tác, dùng allowlist thay vì chỉ kiểm tra chuỗi bắt đầu bằng một prefix. Xử lý URL tương đối, protocol-relative URL, Unicode hostname, redirect và encoding nhất quán.

### 4.4. JavaScript context

Không nối dữ liệu không đáng tin trực tiếp vào mã JavaScript inline. Dấu nháy, dấu gạch chéo và ký tự xuống dòng có thể làm thay đổi cú pháp; chuỗi JSON thông thường cũng cần được nhúng đúng cách trong HTML script context.

Ưu tiên đặt dữ liệu trong response JSON riêng hoặc dùng cơ chế serialization do framework cung cấp đã được kiểm chứng. Nếu phải nhúng dữ liệu vào `<script>`, cần serializer an toàn cho ngữ cảnh HTML/JavaScript, xử lý các ký tự có thể kết thúc thẻ script và tránh ghép chuỗi thủ công.

### 4.5. CSS context

Không cho người dùng cung cấp một đoạn CSS tùy ý rồi ghép vào `style` hoặc `<style>` nếu chưa có sandbox và policy rõ ràng. Với màu sắc hoặc kích thước tùy chỉnh, dùng allowlist định dạng và map sang property được phép. Tránh đưa dữ liệu tùy ý vào CSS URL hoặc biểu thức có thể kích hoạt tải tài nguyên ngoài dự kiến.

## 5. Template engine và raw HTML

Template engine hiện đại thường hỗ trợ auto-escaping, nhưng hành vi phụ thuộc engine, cú pháp và ngữ cảnh. Một số template có thể tắt escaping bằng filter hoặc cú pháp raw. Những vị trí này cần review kỹ.

Nguyên tắc:

- Bật auto-escaping mặc định cho template HTML.
- Không dùng `safe`, `raw`, `noescape` hoặc cơ chế tương tự cho dữ liệu chưa được sanitize.
- Không tạo HTML bằng nối chuỗi từ input.
- Tách view model khỏi dữ liệu thô và chỉ đưa trường cần thiết vào template.
- Không để tên thuộc tính, tag hoặc cấu trúc HTML do người dùng kiểm soát.
- Kiểm tra các helper, partial và component dùng chung vì một lỗi có thể ảnh hưởng nhiều trang.
- Giữ template và sanitizer được cập nhật; review thay đổi làm tắt escaping.

Auto-escaping không phải lúc nào cũng bảo vệ URL, JavaScript, CSS hoặc rich HTML. Cần hiểu template engine escape theo ngữ cảnh nào và bổ sung validation cho các vị trí đặc biệt.

### 5.1. Nội dung rich text

Một số sản phẩm cho phép người dùng định dạng bài viết hoặc mô tả bằng HTML. Trong trường hợp này, chỉ escape toàn bộ nội dung có thể làm mất tính năng; thay vào đó cần HTML sanitizer có allowlist tag, attribute và URL scheme.

Sanitizer cần loại bỏ script, event handler, thuộc tính hoặc phần tử nguy hiểm, URL không được phép và markup có thể tạo ngữ cảnh thực thi. Không dùng regex tự viết để làm sạch HTML. Cần kiểm tra cấu hình sanitizer, phiên bản thư viện và cách ứng dụng xử lý SVG, MathML, namespace và nội dung được nhúng.

Sau khi sanitize, tránh sửa chuỗi HTML bằng cách nối thêm dữ liệu chưa được xử lý. Nếu nội dung được lưu lâu dài, có thể cần sanitize khi lưu và/hoặc khi render theo policy, đồng thời có quy trình xử lý lại dữ liệu cũ khi sanitizer hoặc policy thay đổi.

## 6. Cross-site scripting và HTML injection

**Cross-site scripting (XSS)** xảy ra khi dữ liệu không đáng tin được đưa vào ngữ cảnh thực thi script trong trình duyệt. Kẻ tấn công có thể làm script chạy trong origin của ứng dụng, từ đó thao tác DOM, thực hiện request trong ngữ cảnh người dùng hoặc đọc dữ liệu mà script được phép truy cập.

Các dạng thường gặp:

- **Reflected XSS:** dữ liệu từ request, thường là query hoặc path parameter, được phản hồi ngay trong HTML mà không xử lý đúng.
- **Stored XSS:** dữ liệu độc hại được lưu trong hệ thống rồi hiển thị cho người dùng khác.
- **DOM-based XSS:** JavaScript phía client đưa dữ liệu không đáng tin vào DOM sink hoặc API thực thi mã.

HTML injection có thể làm thay đổi cấu trúc trang hoặc tạo liên kết, form và nội dung giả ngay cả khi chưa thực thi JavaScript. Nó vẫn có thể hỗ trợ phishing, clickjacking cục bộ hoặc lừa người dùng cung cấp thông tin.

### 6.1. Reflected XSS

Ví dụ một trang tìm kiếm hiển thị lại từ khóa trong tiêu đề. Nếu server ghép từ khóa vào HTML mà không encode đúng ngữ cảnh, nội dung request có thể thay đổi cấu trúc trang. Cách khắc phục là dùng template auto-escaping, xác định đúng context và không đưa giá trị request vào raw HTML.

### 6.2. Stored XSS

Stored XSS thường xuất hiện trong bình luận, tên hiển thị, mô tả sản phẩm, ticket, nội dung hỗ trợ hoặc trường cấu hình. Dữ liệu có thể được nhập ở một chức năng nhưng hiển thị ở nhiều trang khác nhau, do đó cần review tất cả nơi render chứ không chỉ nơi nhập.

Nên lưu dữ liệu theo mô hình nghiệp vụ, không lưu HTML đã ghép từ input. Khi render, encode theo context; nếu cho phép rich text, sanitize bằng policy được quản lý. Phân loại dữ liệu đã sanitize theo policy và phiên bản nếu cần tái xử lý sau này.

### 6.3. DOM-based XSS

DOM-based XSS có thể xảy ra ngay cả khi HTML ban đầu không chứa dữ liệu nguy hiểm. Client script có thể đọc `location.search`, `location.hash`, `postMessage`, storage hoặc response API rồi đưa vào `innerHTML`, `document.write`, `insertAdjacentHTML`, `eval` hoặc API tương tự.

Rà soát mối quan hệ giữa **source** (nguồn dữ liệu) và **sink** (nơi diễn giải dữ liệu). Ưu tiên API text như `textContent`, thuộc tính an toàn và component render có escaping. Với HTML cần thiết, dùng sanitizer đã cấu hình và không sửa kết quả bằng chuỗi chưa xử lý.

### 6.4. Vì sao cookie HttpOnly không giải quyết XSS?

`HttpOnly` ngăn JavaScript đọc cookie qua API thông thường, nhưng script XSS vẫn có thể gửi request từ trang đang đăng nhập, đọc nội dung DOM mà người dùng có quyền xem hoặc thực hiện thao tác thay họ. Phòng chống XSS cần xử lý nguồn dữ liệu, output context, sanitizer, CSP, Trusted Types và dependency script.

## 7. Dữ liệu khởi tạo và hydration state

Ứng dụng SSR thường nhúng dữ liệu ban đầu vào HTML để client hydrate giao diện. Dữ liệu có thể nằm trong script JSON, thuộc tính `data-*`, hidden input hoặc các thẻ chứa trạng thái.

Rủi ro thường gặp:

- Nhúng dữ liệu của người dùng hoặc tenant khác do truy vấn backend thiếu authorization.
- Đưa access token, refresh token, API secret hoặc credential nội bộ vào HTML.
- Serialize chuỗi không đúng context, làm dữ liệu phá vỡ thẻ script.
- Gửi quá nhiều trường dữ liệu vì dùng nguyên database object làm view model.
- Lộ feature flag nội bộ, endpoint quản trị hoặc thông tin triển khai không cần thiết.

Chỉ serialize dữ liệu client thực sự cần. Tạo view model với allowlist trường, kiểm tra quyền trước khi render và dùng serializer an toàn. Không xem hidden input hoặc `data-*` là nơi bí mật; người dùng có thể xem và sửa chúng.

Nếu client cần access token, đánh giá kiến trúc lưu trữ và phạm vi token riêng; không đưa credential vào HTML chỉ vì việc này tiện cho hydration. Ưu tiên cookie HttpOnly hoặc cơ chế phù hợp với mô hình xác thực.

## 8. Response headers và chính sách bảo vệ trình duyệt

HTTP response header có thể hướng dẫn trình duyệt áp dụng các giới hạn bảo mật. Header cần được cấu hình nhất quán ở application, reverse proxy hoặc CDN và kiểm tra trên response thực tế.

| Header | Mục đích | Lưu ý |
|---|---|---|
| `Content-Type` | Xác định loại nội dung và charset | HTML cần `text/html` và charset phù hợp; tránh content sniffing ngoài ý muốn |
| `Content-Security-Policy` | Giới hạn nguồn script, style, frame và các loại tài nguyên | Nên triển khai policy dựa trên nonce/hash và theo dõi report |
| `X-Content-Type-Options: nosniff` | Ngăn một số kiểu MIME sniffing | Cần trả đúng content type cho từng tài nguyên |
| `Referrer-Policy` | Kiểm soát thông tin referrer gửi đi | Chọn policy giảm lộ URL và query nhạy cảm |
| `Strict-Transport-Security` | Yêu cầu trình duyệt dùng HTTPS cho domain | Chỉ bật khi HTTPS đã sẵn sàng trên phạm vi áp dụng |
| `frame-ancestors` trong CSP | Giới hạn site được phép nhúng trang | Dùng để giảm clickjacking; cân nhắc nhu cầu embedding hợp lệ |
| `X-Frame-Options` | Cơ chế tương thích cũ cho hạn chế framing | CSP `frame-ancestors` là lựa chọn hiện đại hơn |
| `Permissions-Policy` | Giới hạn một số API trình duyệt | Chỉ cho phép tính năng ứng dụng thực sự cần |

Không có một bộ header duy nhất phù hợp với mọi ứng dụng. Cần xác định route, tài nguyên và luồng tích hợp. Ví dụ, trang được nhúng hợp lệ trong portal đối tác có thể cần `frame-ancestors` allowlist; trang quản trị thường không cần cho phép embedding.

### 8.1. Content-Type và charset

Trang HTML cần trả đúng `Content-Type: text/html; charset=utf-8` hoặc charset phù hợp. Nếu server trả content type không chính xác, trình duyệt có thể diễn giải nội dung ngoài dự kiến. Không dựa vào browser sniffing để xác định loại response.

Với endpoint trả JSON, hãy dùng `application/json` thay vì `text/html`. Không trả JSON có dữ liệu nhạy cảm dưới dạng HTML chỉ để tận dụng cùng template. Kiểm tra cả response lỗi và redirect vì chúng có thể đi qua middleware khác.

### 8.2. Referrer và URL nhạy cảm

Referrer có thể chứa path hoặc query parameter của trang nguồn. Nếu URL chứa reset token, invitation token hoặc dữ liệu nhạy cảm, cần tránh đặt credential trong URL và cấu hình Referrer-Policy phù hợp. Chính sách referrer không thay thế thiết kế token an toàn.

## 9. Content Security Policy (CSP)

CSP là một lớp phòng thủ giúp giới hạn nguồn mà trình duyệt được phép tải và thực thi script, style, frame, image và các tài nguyên khác. CSP tốt có thể giảm tác động của một số lỗi injection, nhưng không thay thế output encoding hoặc authorization.

Các directive thường gặp:

- `default-src`: nguồn mặc định cho một số loại tài nguyên.
- `script-src`: nguồn script được phép.
- `style-src`: nguồn stylesheet và style.
- `img-src`, `font-src`, `connect-src`: nguồn ảnh, font và kết nối.
- `frame-src` và `frame-ancestors`: kiểm soát frame được tải và site được phép nhúng trang.
- `object-src`: thường đặt `none` nếu không cần plugin object.
- `base-uri`: giới hạn phần tử `base` có thể thay đổi cách diễn giải URL tương đối.
- `form-action`: giới hạn đích gửi form.
- `upgrade-insecure-requests`: hỗ trợ nâng request tài nguyên không an toàn lên HTTPS trong các trường hợp phù hợp.

Ví dụ policy minh họa:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{per-response-random}'; connect-src 'self' https://api.example.com; img-src 'self' data:; style-src 'self'
```

Đây là ví dụ định hướng, không phải policy có thể sao chép nguyên trạng. Ứng dụng cần kiểm kê nguồn tài nguyên thực tế, tích hợp, font, analytics, payment widget và yêu cầu embedding. Nonce phải được tạo ngẫu nhiên cho mỗi response phù hợp, gắn đúng với script được phép và không tái sử dụng cố định.

### 9.1. Nonce và hash

Nonce cho phép một script inline cụ thể được thực thi khi giá trị trong thẻ script khớp policy của response. Nonce cần không thể đoán, không tái sử dụng qua các response và không bị lộ theo cách làm mất ý nghĩa kiểm soát. Nếu response có thể bị cache và phân phối lại, cần bảo đảm nonce và CSP header vẫn khớp với nội dung HTML.

Hash cho phép script có nội dung cố định được thực thi khi nội dung khớp hash trong policy. Khi script thay đổi, hash cần được cập nhật trong quá trình build và phát hành. Không dùng hash của script động thay đổi theo người dùng.

### 9.2. Tránh policy quá rộng

Các nguồn như `*`, `unsafe-inline` và `unsafe-eval` có thể làm suy yếu CSP. Một số ứng dụng cũ cần thời gian chuyển đổi; có thể triển khai report-only trước, thu thập vi phạm, loại bỏ inline handler và chuyển sang nonce/hash. Report cần được lọc và bảo vệ để tránh tạo kênh nhận dữ liệu không mong muốn hoặc bị spam.

## 10. Trusted Types và DOM sink

Trusted Types là cơ chế của trình duyệt giúp hạn chế việc đưa chuỗi tùy ý vào một số DOM sink nhạy cảm, đặc biệt là các API có thể diễn giải HTML hoặc script. Khi bật enforcement phù hợp, ứng dụng cần chuyển qua policy tạo ra giá trị được đánh dấu tin cậy.

Trusted Types không tự sanitize dữ liệu. Policy cần dùng sanitizer được duy trì và có cấu hình phù hợp; nếu policy chấp nhận mọi chuỗi, lớp bảo vệ mất tác dụng. Cần kiểm kê các sink, migrate từng phần, theo dõi vi phạm và kiểm thử tương thích với framework.

Các API cần review gồm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function` và các đường tải script động. Ưu tiên API text hoặc DOM construction an toàn khi có thể.

## 11. Cache, CDN và dữ liệu nhạy cảm trong HTML

HTML có thể chứa tên người dùng, thông tin tài khoản, dữ liệu tenant, CSRF token, nội dung dashboard hoặc dữ liệu khởi tạo. Nếu response bị cache ở browser, proxy hoặc CDN sai cách, dữ liệu của người dùng này có thể được phân phối cho người khác.

Hãy phân loại trang:

- **Public cacheable:** nội dung công khai, giống nhau cho mọi người dùng và không chứa dữ liệu theo phiên.
- **Private user-specific:** trang cá nhân hóa hoặc chứa dữ liệu của người dùng đã xác thực.
- **Sensitive/no-store:** trang chứa dữ liệu đặc biệt nhạy cảm, token hoặc nội dung cần tránh lưu vào cache.

Các nguyên tắc:

- Dùng `Cache-Control: no-store` cho response có dữ liệu nhạy cảm cần tránh lưu cache.
- Dùng `private` khi response chỉ dành cho cache riêng của client và không được chia sẻ qua shared cache.
- Không dựa vào `Vary: Cookie` như biện pháp duy nhất để bảo vệ nội dung cá nhân hóa.
- Cấu hình CDN bypass hoặc cache key phù hợp cho trang đăng nhập và nội dung theo phiên.
- Kiểm tra service worker cache và offline mode.
- Không đưa secret vào HTML, metadata hoặc hidden input.
- Sau khi logout, đánh giá cache và dữ liệu nhạy cảm còn lưu trong browser.

`no-cache` không đồng nghĩa với `no-store`: nó cho phép lưu nhưng yêu cầu revalidation trước khi sử dụng lại. Cần chọn directive theo yêu cầu dữ liệu và hành vi cache mong muốn.

### 11.1. Cache key và nội dung theo người dùng

Nếu CDN cache HTML dựa trên URL mà không phân biệt phiên hoặc tenant, response của một người dùng có thể bị trả cho người khác. Nếu phải cache nội dung cá nhân hóa, cần thiết kế cache key và chính sách purge có kiểm soát, nhưng với dữ liệu nhạy cảm thường nên tránh shared caching.

Kiểm tra cả redirect, response lỗi, fragment và endpoint bootstrap. Một trang chính có `no-store` nhưng API bootstrap hoặc fragment chứa dữ liệu cá nhân lại được cache công khai vẫn có thể gây rò rỉ.

## 12. Form HTML, CSRF và dữ liệu nhạy cảm

HTML form thường gửi dữ liệu đến endpoint xử lý. Cần xem xét method, action, hidden field, token chống CSRF, autocomplete và cách server xác minh request.

Các điểm cần review:

- Form thay đổi trạng thái nên dùng method phù hợp, thường là POST/PUT/PATCH/DELETE qua API; không dùng GET để thay đổi dữ liệu.
- Nếu xác thực bằng cookie, đánh giá CSRF và dùng token hoặc biện pháp phù hợp với kiến trúc.
- Không tin hidden input cho role, tenant, owner, giá tiền hoặc trạng thái quyền.
- Server phải xác thực và phân quyền mọi giá trị gửi lên.
- Dùng HTTPS cho form chứa thông tin đăng nhập hoặc dữ liệu nhạy cảm.
- Không đưa password, token hoặc thông tin nhạy cảm vào URL.
- Dùng autocomplete theo ngữ cảnh; không vô hiệu hóa password manager một cách tùy tiện.
- Validation phía client chỉ hỗ trợ UX; server vẫn phải validate độc lập.

Hidden input không phải bí mật và người dùng có thể sửa bằng Developer Tools. CSRF token cũng không nên được coi là quyền truy cập; nó hỗ trợ xác minh nguồn request trong mô hình cụ thể và phải được gắn với phiên hoặc cơ chế phù hợp.

## 13. HTML comments, metadata và dữ liệu ẩn

Những nội dung không hiển thị trên giao diện vẫn có thể đọc được trong response source hoặc DOM.

Ví dụ:

- HTML comment chứa ghi chú nội bộ, tên môi trường hoặc thông tin debug.
- Hidden input chứa ID, tenant hoặc trạng thái nghiệp vụ.
- Meta tag chứa token, endpoint hoặc dữ liệu không cần công khai.
- `data-*` attribute chứa dữ liệu bootstrap hoặc feature flag.
- Link hoặc form không hiển thị nhưng vẫn có thể gọi trực tiếp.
- Script JSON chứa object đầy đủ hơn dữ liệu được hiển thị.
- Stack trace, build path hoặc phiên bản thư viện trong trang lỗi.

Không đưa thông tin bí mật vào HTML comment hoặc phần tử ẩn. Nếu client cần một ID để gửi request, server vẫn phải xác minh caller có quyền trên đối tượng đó. Nếu client cần feature flag, chỉ gửi flag được phép công khai và không dùng flag để thay thế kiểm soát quyền.

## 14. Error page và redirect response

Trang lỗi là một phần của HTML response surface và thường bị bỏ sót trong review. Exception hoặc lỗi upstream có thể làm lộ stack trace, đường dẫn filesystem, query, hostname, phiên bản framework hoặc dữ liệu request.

Trong production:

- Trả thông báo chung, có correlation ID để hỗ trợ tra cứu.
- Ghi chi tiết kỹ thuật vào log được bảo vệ và giới hạn quyền truy cập.
- Không render exception message trực tiếp vào HTML nếu có thể chứa dữ liệu không tin cậy.
- Không để debug toolbar hoặc profiler hoạt động công khai.
- Dùng cùng header bảo mật và cache policy phù hợp cho trang lỗi.
- Kiểm tra trang 404, 403, 500, trang bảo trì và trang lỗi từ reverse proxy.

Redirect cần kiểm tra destination để tránh open redirect. Nếu redirect URL được lấy từ query hoặc form, chỉ cho phép route tương đối hoặc destination nằm trong allowlist đã định nghĩa. Không phản chiếu URL tùy ý vào `Location` hoặc HTML link mà không xác thực.

## 15. Clickjacking và framing

Clickjacking xảy ra khi trang bị nhúng trong frame của một site khác và người dùng bị lừa tương tác với giao diện thật nhưng bị che phủ hoặc đặt trong ngữ cảnh gây hiểu nhầm.

CSP `frame-ancestors` xác định origin nào được phép nhúng trang. Nếu ứng dụng không cần embedding, có thể dùng `frame-ancestors 'none'`; nếu cần, chỉ allowlist origin đáng tin cậy. `X-Frame-Options` vẫn hữu ích cho tương thích với một số client cũ, nhưng cần hiểu giới hạn của nó.

Không nên cho phép mọi origin chỉ vì một portal nội bộ cần nhúng trang. Xác định chính xác portal và luồng xác thực; kiểm tra cả trang đăng nhập, trang xác nhận giao dịch và trang quản trị.

## 16. Quy trình review HTML response có kiểm soát

Review cần có phạm vi rõ ràng: domain, route, môi trường, loại tài khoản, dữ liệu thử nghiệm và giới hạn thao tác. Có thể kết hợp xem source response, DOM, header và mã template trong repository được cấp quyền.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê domain, route, môi trường và tài khoản thử nghiệm.
2. **Thu thập response:** ghi status, header, content type, cache directive và HTML source cho các route đại diện.
3. **Phân loại dữ liệu:** xác định trường động, nguồn dữ liệu, dữ liệu cá nhân, secret và nội dung theo tenant.
4. **Review context:** xác định mỗi giá trị được đưa vào text, attribute, URL, JavaScript, CSS hay rich HTML.
5. **Review template/client code:** tìm raw HTML, tắt auto-escape, DOM sink, script inline và dữ liệu hydration.
6. **Review header:** kiểm tra CSP, HSTS, MIME, referrer, framing, permissions và cache policy.
7. **Kiểm tra cache:** xác minh response cá nhân hóa không bị shared cache phân phối sai.
8. **Kiểm tra form/error/redirect:** xác minh CSRF, hidden fields, error disclosure và redirect destination.
9. **Xác minh an toàn:** dùng chuỗi kiểm thử vô hại, tài khoản thử nghiệm và dữ liệu giả; không thực hiện hành động ảnh hưởng người dùng thật.
10. **Ghi nhận và retest:** liên kết phát hiện với route, template, response header, owner và bản phát hành sau khắc phục.

```mermaid
flowchart TD
    A[Scope và test account] --> B[Thu thập HTML response]
    B --> C[Phân loại dữ liệu và context]
    C --> D[Review template và DOM sink]
    D --> E[Review headers và cache]
    E --> F[Review form, error và redirect]
    F --> G[Xác minh an toàn]
    G --> H[Finding, owner và remediation]
    H --> I[Retest response sau phát hành]
```

Không cần thử payload thực thi trên production để chứng minh một vị trí phản chiếu dữ liệu. Có thể kiểm tra bằng marker vô hại, review template và xác minh encoder/sanitizer. Nếu cần kiểm thử runtime XSS, dùng môi trường thử nghiệm và payload không gây tác động ngoài phạm vi.

## 17. Ghi nhận phát hiện và ưu tiên xử lý

Một phát hiện HTML response nên nêu route, loại response, nguồn dữ liệu, ngữ cảnh output, header liên quan, tài khoản thử nghiệm và bằng chứng đã che dữ liệu nhạy cảm.

| Phát hiện | Tác động có thể có | Hướng khắc phục |
|---|---|---|
| Dữ liệu người dùng được render raw trong text/attribute | XSS hoặc HTML injection | Contextual encoding và template auto-escape |
| Rich HTML không được sanitize | Stored XSS | Sanitizer có allowlist, review policy và xử lý dữ liệu cũ |
| URL động cho phép scheme không an toàn | Script/navigation ngoài dự kiến | Parse URL và allowlist scheme/host |
| Dữ liệu serialize vào script sai cách | Script injection hoặc lộ dữ liệu | Serializer an toàn, giảm view model và tách JSON |
| CSP quá rộng hoặc không có | Giảm khả năng hạn chế script | CSP nonce/hash, report-only và migration |
| HTML cá nhân hóa bị CDN cache chung | Rò rỉ dữ liệu chéo người dùng/tenant | `private`/`no-store`, cache key và CDN bypass phù hợp |
| Hidden field chứa quyền hoặc tenant | Client sửa giá trị và gửi request ngoài quyền | Tính toán quyền ở server, kiểm tra object/tenant |
| Error page lộ stack trace | Lộ thông tin nội bộ | Error handling chung và log bảo vệ |
| Trang có thể bị nhúng ngoài dự kiến | Clickjacking | CSP `frame-ancestors` và framing policy |
| Form thiếu CSRF protection | Request thay đổi trạng thái ngoài ý muốn | CSRF control phù hợp và kiểm tra server-side |

Ưu tiên dựa trên khả năng thực thi, dữ liệu có thể truy cập, quyền của nạn nhân, phạm vi route và mức phân phối response. Stored XSS trong trang quản trị hoặc trang được nhiều người dùng có quyền cao truy cập thường có phạm vi tác động lớn hơn một lỗi hiển thị chỉ ảnh hưởng nội dung công khai.

## 18. Ví dụ: review trang hồ sơ khách hàng

Giả sử ứng dụng SSR trả trang hồ sơ khách hàng với tên hiển thị, địa chỉ, lịch sử đơn hàng, CSRF token và dữ liệu khởi tạo cho ứng dụng JavaScript.

Nhóm review phát hiện:

| Thành phần | Quan sát | Câu hỏi cần xác minh |
|---|---|---|
| Tên hiển thị | Được đưa vào heading và title | Có auto-escape ở cả hai context không? |
| Mô tả hồ sơ | Cho phép rich text | Có sanitizer allowlist và quy trình xử lý dữ liệu cũ không? |
| Avatar URL | Do người dùng cập nhật | Có kiểm tra scheme và nguồn tải không? |
| Bootstrap JSON | Chứa profile và order summary | Có trường vượt quyền hoặc token không? |
| CSRF token | Được render trong form | Có gắn đúng phiên và không bị cache chung không? |
| Response cache | Trang cá nhân hóa | Có `private` hoặc `no-store` và CDN bypass phù hợp không? |
| CSP | Cho phép script từ nhiều nguồn | Nguồn có cần thiết và có thể chuyển sang nonce/hash không? |

Nhóm dùng tài khoản thử nghiệm thuộc hai tenant và dữ liệu giả. Họ xác minh người dùng tenant A không nhận bootstrap data của tenant B, nội dung rich text được sanitize, avatar URL chỉ dùng scheme được phép và response không bị cache chung. Sau khắc phục, nhóm kiểm tra HTML response, DOM, header và CDN behavior bằng cùng bộ test account.

## 19. Theo dõi thay đổi HTML và browser surface

HTML response thay đổi theo template, framework, component, dữ liệu, feature flag, header và CDN configuration. Những thay đổi này có thể mở thêm ngữ cảnh output hoặc làm mất một lớp bảo vệ.

Nên theo dõi:

- Template mới hoặc thay đổi vị trí render dữ liệu động.
- Đoạn raw HTML, tắt auto-escaping hoặc sanitizer policy thay đổi.
- Script inline, nguồn script hoặc third-party resource mới.
- CSP, HSTS, Referrer-Policy, framing và MIME header thay đổi.
- Response cá nhân hóa đổi cache directive hoặc CDN cache key.
- Trường mới được đưa vào bootstrap state, hidden input hoặc metadata.
- Form mới, action URL, redirect hoặc CSRF flow thay đổi.
- Error page hoặc debug feature được bật trong production.
- Thay đổi sanitizer, framework hoặc template engine.

Có thể đưa template lint, dependency scan, header check và kiểm tra snapshot response vào CI/CD. Snapshot nên loại bỏ dữ liệu cá nhân và token; so sánh cấu trúc, header và trường dữ liệu thay vì lưu toàn bộ response nhạy cảm. Thay đổi có chủ đích cần owner và review.

Một số chỉ số có thể theo dõi:

- Tỷ lệ route HTML có baseline header được xác minh.
- Số vị trí raw HTML hoặc DOM sink chưa có owner/justification.
- Số phát hiện XSS/HTML injection còn mở.
- Tỷ lệ trang cá nhân hóa có cache policy phù hợp.
- Số nguồn script bên thứ ba và tỷ lệ có owner.
- Tỷ lệ template dùng auto-escaping hoặc sanitizer được quản lý.
- Số thay đổi CSP được review và số vi phạm CSP cần xử lý.
- Thời gian từ khi phát hiện thay đổi response bất thường đến khi xác minh.

## 20. Những hiểu lầm thường gặp

- **“Dữ liệu đã lưu trong database là đáng tin.”** Nguồn dữ liệu có thể là người dùng, đối tác hoặc hệ thống đã bị xâm nhập; cần xử lý tại output.
- **“Một hàm escape dùng cho mọi chỗ.”** Text, attribute, URL, JavaScript và CSS cần cách xử lý theo context.
- **“HTML hidden field không ai sửa được.”** Người dùng có thể xem và thay đổi DOM hoặc request; server phải xác minh quyền.
- **“HttpOnly loại bỏ XSS.”** Script vẫn có thể thực hiện request trong ngữ cảnh phiên đăng nhập.
- **“CSP thay thế output encoding.”** CSP là lớp giảm thiểu; dữ liệu vẫn cần encode/sanitize đúng cách.
- **“Tắt source map là đủ bảo vệ mã client.”** Mã đã phân phối vẫn có thể được tải và phân tích; không nhúng bí mật vào HTML hoặc bundle.
- **“no-cache nghĩa là không lưu.”** `no-cache` cho phép lưu nhưng yêu cầu revalidation; `no-store` mới chỉ thị không lưu response.
- **“Trang lỗi không phải bề mặt tấn công.”** Error page có thể lộ stack trace, path, version hoặc dữ liệu request.
- **“Sanitize một lần rồi có thể nối thêm HTML tùy ý.”** Mọi thay đổi sau sanitize có thể tái đưa dữ liệu chưa tin cậy vào markup.
- **“Header bảo mật ở trang chính là đủ.”** Route lỗi, redirect, login, admin và response từ proxy/CDN cũng cần được kiểm tra.

## 21. Checklist HTML response review

- [ ] Đã xác định SSR, CSR, static generation và các route HTML trong scope chưa?
- [ ] Đã lập danh sách dữ liệu động và nguồn của từng trường chưa?
- [ ] Mỗi giá trị được encode theo đúng text, attribute, URL, JavaScript hoặc CSS context chưa?
- [ ] Template auto-escaping được bật và raw HTML có justification/sanitizer chưa?
- [ ] Rich text được sanitize bằng thư viện được duy trì và allowlist rõ ràng chưa?
- [ ] Reflected, stored và DOM-based XSS đã được xem xét chưa?
- [ ] DOM sink và source dữ liệu client đã được rà soát chưa?
- [ ] Bootstrap state, hidden input, metadata và HTML comments không chứa secret hoặc dữ liệu vượt quyền chưa?
- [ ] Content-Type, charset, `nosniff`, CSP, HSTS và Referrer-Policy phù hợp chưa?
- [ ] CSP có nonce/hash đúng cách và tránh nguồn quá rộng không?
- [ ] `frame-ancestors` hoặc framing policy phù hợp với nhu cầu embedding chưa?
- [ ] Trusted Types có được xem xét cho ứng dụng dùng nhiều DOM sink không?
- [ ] Trang cá nhân hóa có cache policy phù hợp ở browser, proxy, CDN và service worker không?
- [ ] Form có CSRF control và server-side validation phù hợp không?
- [ ] Error page không lộ stack trace, debug data hoặc secret chưa?
- [ ] Redirect URL được allowlist và không phản chiếu destination tùy ý chưa?
- [ ] Kiểm thử dùng tài khoản/dữ liệu giả, marker vô hại và nằm trong scope được phê duyệt chưa?
- [ ] Thay đổi template, header, script và cache policy có owner và được theo dõi không?

## Kết luận

HTML response là ranh giới nơi dữ liệu ứng dụng được trình duyệt phân tích thành giao diện, DOM và hành vi có thể thực thi. Khi kiểm kê dữ liệu động, encode theo đúng ngữ cảnh, quản lý template và rich HTML, bảo vệ hydration state, áp dụng header/CSP phù hợp, kiểm soát cache và form, đồng thời review error/redirect response, đội ngũ có thể giảm XSS, HTML injection, rò rỉ dữ liệu và các rủi ro phát sinh từ cách trình duyệt xử lý nội dung.
