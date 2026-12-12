# URL trong CSS cần kiểm tra scheme và context

CSS có thể tải tài nguyên từ URL thông qua các hàm và quy tắc như url(), @import, @font-face và image-set(). URL đó có thể trỏ tới ảnh nền, font, mask, cursor hoặc một stylesheet khác. Khi URL đến từ người dùng, API third-party hay dữ liệu lưu trữ, việc đưa trực tiếp chuỗi vào CSS có thể khiến trình duyệt gửi request ngoài dự kiến, tải nội dung không mong muốn hoặc tạo ra điểm injection trong stylesheet.

URL trong CSS có hai lớp cú pháp cần xử lý: cú pháp CSS và cú pháp URL. Việc đặt chuỗi trong dấu nháy hoặc HTML-escape không tự xác minh scheme, host hay tài nguyên đích. Một URL hợp lệ về cú pháp vẫn có thể trỏ tới domain theo dõi, tài nguyên không an toàn hoặc endpoint không được phép. Ngược lại, một URL được kiểm tra host nhưng được ghép sai vào CSS vẫn có thể làm thay đổi cấu trúc CSS.

Bài học này thuộc phạm vi bảo vệ CSS context trong kiểm soát dữ liệu đầu vào và đầu ra. Mục tiêu là xác định đúng sink, kiểm tra URL theo chính sách, tạo CSS bằng cơ chế an toàn và giới hạn những request mà trình duyệt được phép thực hiện.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Nhận diện các vị trí CSS có thể tải tài nguyên qua URL.
- Phân biệt CSS parsing, CSS string escaping và URL validation.
- Kiểm tra scheme, hostname, port, credentials và đường dẫn theo allowlist.
- Tránh ghép URL không tin cậy trực tiếp vào stylesheet hoặc thuộc tính style.
- Dùng asset identifier và URL cố định khi sản phẩm không cần URL tùy ý.
- Hiểu rủi ro của @import, @font-face, image-set, CSS custom properties và URL tương đối.
- Áp dụng CSP và các chính sách trình duyệt như lớp phòng thủ bổ sung.
- Phân biệt request do trình duyệt thực hiện với SSRF khi server tải CSS hoặc tài nguyên.
- Kiểm thử CSS injection, URL ngoài allowlist và các hành vi tải tài nguyên.

## 1. URL xuất hiện ở đâu trong CSS

CSS có nhiều vị trí nhận URL. Không chỉ background-image mới có thể tải tài nguyên.

| Vị trí CSS | Mục đích | Rủi ro cần xem xét |
|---|---|---|
| background-image | Ảnh nền hoặc nhiều lớp ảnh | Request tới host ngoài, theo dõi người xem, nội dung không mong muốn |
| list-style-image | Ảnh cho marker danh sách | Tải tài nguyên ngoài |
| border-image | Ảnh dùng làm đường viền | Tải tài nguyên và xử lý ảnh |
| mask-image / -webkit-mask-image | Mặt nạ hiển thị | Tải tài nguyên và thay đổi nội dung hiển thị |
| cursor | Hình con trỏ tùy chỉnh | Tải file ngoài, định dạng không phù hợp |
| content | Nội dung ảnh hoặc tài nguyên trong pseudo-element | Tải tài nguyên từ URL |
| @font-face src | Font web | Theo dõi, tải font ngoài và rủi ro từ nguồn không tin cậy |
| @import | Nạp stylesheet khác | Nạp CSS bên ngoài, mở rộng phạm vi CSS được áp dụng |
| image-set() | Chọn ảnh theo độ phân giải hoặc loại hỗ trợ | Có thể có nhiều URL trong cùng một khai báo |

Ví dụ CSS có thể tải tài nguyên:

~~~css
.card {
  background-image: url("/assets/card-background.webp");
}

@font-face {
  font-family: "BrandFont";
  src: url("/assets/brand-font.woff2") format("woff2");
}

@import url("/themes/customer-theme.css");
~~~

Nếu URL là hằng số do ứng dụng quản lý, rủi ro đầu vào thấp hơn. Nếu URL được lấy từ profile, nội dung rich text, API hoặc cấu hình do người dùng chỉnh sửa, phải xem nó là dữ liệu không tin cậy và áp dụng chính sách trước khi đưa vào CSS.

### 1.1 URL trong CSS khác URL trong HTML

Một URL trong thuộc tính href hoặc src của HTML nằm trong HTML attribute context. URL trong CSS nằm trong CSS token hoặc CSS string context, sau đó trình duyệt mới diễn giải nó như URL.

Do đó:

- HTML attribute escaping không phải CSS escaping.
- CSS string escaping không phải URL validation.
- URL encoding không tự bảo đảm scheme hoặc host được phép.
- Một chuỗi được escape trong HTML text không thể được coi là an toàn khi chuyển sang CSS.
- Một URL hợp lệ không tự trở thành giá trị CSS hợp lệ nếu được ghép vào cú pháp sai.

Luôn xác định sink cuối cùng. Nếu dữ liệu đi từ API qua component rồi được đưa vào background-image, biện pháp bảo vệ phải phù hợp với CSS và URL tại điểm đó.

## 2. Phân biệt ba lớp xử lý

Một cách xử lý an toàn cần tách ba câu hỏi:

| Lớp | Câu hỏi | Cơ chế |
|---|---|---|
| URL validation | Tài nguyên đích có được phép tải không? | URL parser, allowlist scheme/host/port/path |
| CSS serialization | Giá trị URL được biểu diễn trong cú pháp CSS như thế nào? | CSSOM hoặc serializer CSS phù hợp |
| Output policy | Trình duyệt được phép tải tài nguyên từ đâu? | CSP và chính sách tải tài nguyên |

### 2.1 URL validation

Parse URL bằng thư viện chuẩn, không dùng regex đơn giản để tìm chuỗi bắt đầu bằng https. Kiểm tra các thành phần sau:

- Scheme: chỉ cho phép scheme phục vụ đúng use case.
- Hostname: chỉ cho phép domain hoặc origin đã được cấu hình.
- Port: chỉ chấp nhận port cần thiết; không cho phép port tùy ý.
- Username/password: từ chối URL có userinfo nếu ứng dụng không có use case rõ ràng.
- Path: giới hạn vào vùng tài nguyên được phép nếu hợp đồng yêu cầu.
- Fragment/query: không cho phép tham số không cần thiết hoặc dữ liệu bí mật.
- Redirect: nếu server tải URL, kiểm tra lại từng redirect; với browser navigation/resource, kiểm soát đích theo chính sách sản phẩm.
- Encoding: từ chối biểu diễn mơ hồ hoặc sai định dạng; không decode lặp.

Scheme thường được kiểm tra theo dạng chuẩn mà URL parser trả về. Không chỉ so sánh tiền tố chuỗi thô vì scheme không phân biệt hoa/thường và URL có thể chứa khoảng trắng, ký tự điều khiển hoặc cách biểu diễn bất thường.

### 2.2 CSS serialization

Sau khi URL đã được chấp nhận, nó vẫn phải được đưa vào CSS đúng cách. CSS có cú pháp riêng cho string, escape sequence, token và hàm url().

Không tự ghép dữ liệu thô vào stylesheet. Ưu tiên:

- Dùng CSSOM hoặc property binding để cập nhật property có tên cố định.
- Dùng URL đã được parse và serialize bởi thư viện chuẩn.
- Nếu cần tạo stylesheet string, dùng serializer CSS đã được kiểm thử cho CSS string/token context.
- Tránh dữ liệu điều khiển tên property, selector, at-rule hoặc dấu ngoặc cú pháp.

CSS.escape() dùng để escape một CSS identifier, chẳng hạn một phần tên selector. Nó không phải hàm escape URL, CSS string hay toàn bộ giá trị của url().

### 2.3 CSP và chính sách tải tài nguyên

CSP giới hạn nguồn tài nguyên mà trình duyệt được phép tải. Ví dụ, img-src kiểm soát nguồn ảnh, font-src kiểm soát font, style-src kiểm soát stylesheet và style block theo chính sách. Nếu không khai báo một directive cụ thể, default-src có thể làm nguồn fallback theo quy tắc CSP.

CSP giúp giảm hậu quả khi một URL hoặc stylesheet vượt qua kiểm tra ứng dụng, nhưng không thay thế URL validation hay CSS serialization. Một host được CSP cho phép vẫn có thể không được phép cho một tính năng cụ thể của sản phẩm.

## 3. Kiểm tra scheme trước khi dùng URL trong CSS

Scheme xác định cách trình duyệt hoặc runtime xử lý URL. Đừng cho phép mọi scheme chỉ vì browser có thể parse nó.

| Scheme | Chính sách thường dùng | Lý do |
|---|---|---|
| https: | Thường được ưu tiên nếu cần tài nguyên ngoài | Kết nối được mã hóa và có xác thực máy chủ |
| http: | Thường từ chối trong ứng dụng HTTPS | Có thể tạo mixed content và bị trình duyệt chặn |
| data: | Mặc định từ chối hoặc giới hạn rất chặt | Có thể nhúng dữ liệu lớn, loại nội dung khó kiểm soát hoặc SVG |
| blob: | Chỉ cho phép nếu ứng dụng tự tạo và quản lý URL đó | URL gắn với object được tạo trong runtime và có vòng đời riêng |
| file: | Từ chối trong ứng dụng web thông thường | Không phải nguồn tài nguyên web phù hợp; có thể tạo khác biệt môi trường |
| javascript: | Từ chối | Không phải nguồn tài nguyên CSS hợp lệ cho use case này; không dựa vào hành vi chặn của browser |
| ftp: và scheme khác | Từ chối trừ khi có yêu cầu rõ | Không cần thiết trong đa số ứng dụng web |

Không nên khẳng định rằng javascript: trong url() sẽ thực thi JavaScript trong mọi trình duyệt. Hành vi phụ thuộc vào ngữ cảnh tải và browser; các trình duyệt hiện đại thường không xử lý nó như script navigation trong CSS resource. Chính sách ứng dụng vẫn nên từ chối scheme này và mọi scheme không nằm trong allowlist thay vì dựa vào hành vi của từng browser.

### 3.1 Không dùng kiểm tra tiền tố đơn giản

Một kiểm tra kiểu startsWith("https://") có thể bỏ qua:

- Hostname không nằm trong allowlist.
- URL có userinfo làm người đọc nhầm host thực.
- Port bất thường.
- Redirect tới host khác nếu server tải tài nguyên.
- URL có encoding hoặc dấu phân cách mơ hồ.
- Hostname quốc tế hóa hoặc dạng IP không được dự kiến.

Hãy parse thành URL object rồi so sánh từng thành phần. Nếu sản phẩm chỉ cần ảnh từ CDN cố định, tốt hơn là kiểm tra origin chính xác thay vì cho phép mọi HTTPS URL.

### 3.2 URL tương đối và base URL

URL tương đối không có scheme. Trình duyệt phân giải nó dựa trên base URL của tài liệu hoặc stylesheet chứa URL. Với CSS file bên ngoài, URL tương đối thường được giải quyết so với vị trí stylesheet; với CSS inline, base URL của tài liệu có ảnh hưởng.

Điều này có thể làm cùng một chuỗi trỏ tới tài nguyên khác nhau khi CSS được chuyển sang CDN, thay đổi đường dẫn hoặc được nhúng vào một trang khác.

Nếu cho phép URL tương đối:

- Quy định base URL rõ ràng.
- Chỉ cho phép path thuộc vùng asset được quản lý.
- Chuẩn hóa và kiểm tra đường dẫn sau khi resolve.
- Không cho phép scheme-relative URL bắt đầu bằng hai dấu gạch chéo nếu host ngoài không được phép.
- Kiểm thử khi stylesheet được phục vụ từ domain hoặc thư mục khác.

## 4. CSS injection và tác động của URL ngoài

CSS injection xảy ra khi dữ liệu không tin cậy có thể làm thay đổi cú pháp hoặc ngữ nghĩa của stylesheet. Nếu người dùng có thể kiểm soát một phần CSS, họ có thể thêm URL tải tài nguyên, thay đổi giao diện, che khuất thành phần hoặc tạo request ngoài dự kiến.

Tác động có thể gồm:

- Trình duyệt gửi request tới máy chủ do bên ngoài kiểm soát.
- Lộ địa chỉ IP công khai, thời điểm truy cập và một số metadata request.
- Tạo tín hiệu theo dõi người xem thông qua URL riêng biệt.
- Tải stylesheet ngoài có thể thay đổi giao diện hoặc tạo thêm request.
- Làm lộ dữ liệu thông qua các hành vi CSS khác nếu ứng dụng có thêm điểm yếu về selector hoặc DOM.
- Tăng băng thông, số request và thời gian tải trang.
- Hiển thị nội dung không phù hợp hoặc làm giảm khả năng đọc giao diện.

Không nên mặc định CSS resource request có thể đọc mọi cookie hoặc response cross-origin. Khả năng truy cập dữ liệu phụ thuộc browser, origin, credential policy, SameSite, CORS và loại tài nguyên. Tuy vậy, chỉ riêng việc tạo request ngoài cũng có thể làm lộ thông tin về người truy cập hoặc trạng thái trang.

### 4.1 @import mở rộng phạm vi stylesheet

@import có thể nạp stylesheet khác, từ đó stylesheet ngoài có thể chứa thêm rule và URL. Nếu URL @import do người dùng điều khiển, ứng dụng có thể vô tình cho phép tải CSS từ domain tùy ý.

Với nội dung người dùng, thường nên loại bỏ @import. Nếu tính năng theme cần nạp stylesheet ngoài, dùng theme ID đã được quản trị và ánh xạ sang URL cố định trong cấu hình server.

### 4.2 @font-face và image-set

@font-face có thể tải font từ nguồn ngoài. image-set() có thể chứa nhiều candidate URL để browser chọn theo độ phân giải hoặc định dạng. Không chỉ kiểm tra URL đầu tiên; mọi candidate phải tuân theo cùng chính sách.

Với font bên ngoài, kiểm tra host, định dạng, kích thước và quyền sử dụng. Với ảnh, cân nhắc proxy hoặc pipeline xử lý ảnh do server quản lý nếu cần kiểm tra nội dung. Không cho phép nội dung CSS tự quyết định danh sách nguồn tài nguyên vô hạn.

## 5. Không ghép URL không tin cậy trực tiếp vào CSS

Mẫu sau nguy hiểm nếu backgroundUrl chịu ảnh hưởng từ người dùng:

~~~ts
element.setAttribute(
  "style",
  "background-image: url('" + backgroundUrl + "')"
);
~~~

Dữ liệu có thể chứa dấu nháy, dấu ngoặc, ký tự escape hoặc phần cú pháp CSS khác. Việc đặt URL trong dấu nháy không tự làm chuỗi an toàn.

Cách tốt hơn là dùng asset ID đã được allowlist, ánh xạ tới URL do ứng dụng kiểm soát:

~~~ts
const approvedBackgrounds = {
  dashboard: "/assets/dashboard-background.webp",
  profile: "/assets/profile-background.webp",
  report: "/assets/report-background.webp"
} as const;

type BackgroundId = keyof typeof approvedBackgrounds;

function setBackground(
  element: HTMLElement,
  rawId: unknown
): void {
  if (
    typeof rawId !== "string" ||
    !Object.hasOwn(approvedBackgrounds, rawId)
  ) {
    throw new Error("Unsupported background");
  }

  const id = rawId as BackgroundId;
  const assetUrl = approvedBackgrounds[id];

  // URL là hằng số do ứng dụng quản lý.
  element.style.backgroundImage = 'url("' + assetUrl + '")';
}
~~~

Trong ví dụ này, người dùng chỉ chọn một asset ID thuộc allowlist. URL thật không đến từ payload và không thể điều khiển cú pháp CSS.

Nếu sản phẩm thực sự cần URL do người dùng cung cấp, cần parse và validate URL theo allowlist trước. Sau đó dùng CSSOM hoặc serializer phù hợp để đưa URL đã kiểm tra vào CSS string context. Không tự viết một hàm escape tổng quát rồi dùng cho mọi URL hoặc CSS property.

### 5.1 Ưu tiên phần tử HTML khi phù hợp

Nếu mục đích là hiển thị ảnh nội dung, dùng img với thuộc tính src và kiểm tra URL theo chính sách thường rõ ràng hơn việc dùng CSS background-image. Phần tử img còn hỗ trợ alt, loading, kích thước và accessibility tốt hơn.

CSS background phù hợp với trang trí giao diện. Không dùng nó làm cơ chế hiển thị dữ liệu ảnh chính nếu phần tử nội dung semantic phù hợp hơn.

## 6. CSS custom properties và giá trị động

CSS custom properties có thể chứa token stream được thay thế khi browser tính toán property. Nếu một biến không tin cậy được đưa vào một custom property rồi sử dụng trong url(), dữ liệu vẫn có thể trở thành một URL.

Ví dụ kiến trúc cần tránh:

~~~css
.user-card {
  background-image: var(--user-background);
}
~~~

Nếu ứng dụng cho phép người dùng điều khiển toàn bộ giá trị của --user-background, họ có thể cung cấp cú pháp CSS ngoài dự kiến.

Không coi custom property là vùng lưu dữ liệu an toàn. Hãy:

- Giới hạn property name và property value theo allowlist.
- Chỉ cho phép các kiểu dữ liệu đơn giản như màu từ palette, số trong miền hợp lệ hoặc asset ID.
- Không cho phép người dùng gửi nguyên CSS declaration.
- Không đưa chuỗi URL chưa kiểm tra vào custom property.
- Tạo token giao diện ở server từ các lựa chọn đã xác thực.

Ví dụ, thay vì nhận backgroundCss, hãy nhận backgroundId và ánh xạ nó tới một giá trị CSS cố định.

## 7. CSS string escaping không thay thế URL validation

Một URL có thể cần được serialize thành CSS string. Dấu nháy, dấu gạch chéo ngược, newline và ký tự điều khiển có ý nghĩa riêng trong CSS string.

Các lỗi thường gặp:

- Dùng HTML entity trong CSS string và nghĩ browser sẽ xử lý như HTML.
- Dùng JSON.stringify như một CSS serializer.
- Dùng CSS.escape() cho URL.
- Chỉ percent-encode toàn bộ URL, khiến scheme hoặc delimiter thay đổi.
- Tự xóa dấu nháy hoặc dấu ngoặc bằng regex.
- Escape chuỗi trước khi parse URL rồi kiểm tra trên một biểu diễn khác.

CSS.escape() được thiết kế cho identifier, không phải URL hoặc CSS string. JSON serialization bảo đảm cấu trúc JSON, không bảo đảm CSS syntax. URL percent-encoding chỉ áp dụng cho thành phần URL theo quy tắc tương ứng, không thay thế kiểm tra scheme và host.

Cách an toàn nhất là tránh tạo CSS source string từ dữ liệu không tin cậy. Dùng CSSOM, property binding và asset mapping. Nếu buộc phải serialize CSS động, dùng thư viện hiểu đúng grammar CSS và kiểm thử trên browser mục tiêu.

## 8. URL ngoài và quyền riêng tư

Khi browser tải tài nguyên CSS từ host ngoài, máy chủ đích có thể nhận một request. Tùy browser và chính sách, request có thể để lộ địa chỉ IP, thời điểm, user agent hoặc referrer đã được giới hạn. URL riêng biệt theo người dùng có thể trở thành một mã theo dõi.

Biện pháp giảm thiểu:

- Chỉ cho phép host cần thiết.
- Không đặt token, email hoặc dữ liệu cá nhân trong URL resource.
- Dùng URL tài nguyên công khai, không nhúng credential trong query string.
- Cấu hình Referrer-Policy phù hợp để hạn chế referrer gửi đi.
- Dùng HTTPS và kiểm soát mixed content.
- Cân nhắc proxy hoặc CDN do tổ chức quản lý khi cần kiểm soát nguồn.
- Theo dõi domain tải tài nguyên và phát hiện host lạ.
- Không để người dùng tự chọn URL theo dõi cho mọi người xem nếu tính năng không cần thiết.

Không phải mọi request ảnh đều gửi cookie hoặc cho phép đọc response. Hãy đánh giá theo loại tài nguyên và browser, nhưng vẫn áp dụng nguyên tắc tối thiểu hóa dữ liệu và nguồn tải.

## 9. CSP cho CSS và tài nguyên được CSS tải

CSP cung cấp các directive riêng để giới hạn nguồn tài nguyên:

| Directive | Vai trò liên quan |
|---|---|
| style-src | Nguồn stylesheet và một số cách áp dụng style |
| img-src | Nguồn ảnh, bao gồm nhiều tài nguyên được CSS tải như background image |
| font-src | Nguồn font được @font-face tải |
| default-src | Nguồn fallback khi directive cụ thể không được khai báo |

Một chính sách khởi đầu có thể giới hạn stylesheet và tài nguyên vào cùng origin hoặc CDN đã chọn:

~~~http
Content-Security-Policy: default-src 'self'; style-src 'self'; img-src 'self' https://static.example.test; font-src 'self' https://static.example.test
~~~

Đây là ví dụ minh họa. Ứng dụng thực tế cần thêm nguồn cần thiết cho script, API, media và các dịch vụ khác; tránh thêm wildcard hoặc unsafe-inline chỉ để làm trang chạy.

Lưu ý:

- img-src giới hạn nguồn ảnh nhưng không thay thế việc kiểm tra URL theo tính năng.
- style-src kiểm soát stylesheet và style theo chính sách CSP; nó không xác thực nội dung URL trong một giá trị CSS.
- default-src chỉ là fallback; khai báo directive cụ thể sẽ quyết định nguồn cho loại tài nguyên đó.
- CSP có thể chặn một request nhưng không sửa dữ liệu đầu vào hoặc loại bỏ CSS injection.
- Thử nghiệm ở chế độ report-only trước khi enforce nếu ứng dụng có nhiều nguồn tài nguyên.
- Theo dõi violation report nhưng không đưa dữ liệu nhạy cảm vào report endpoint.

## 10. Phân biệt browser resource loading và SSRF

Khi CSS được hiển thị trong trình duyệt, URL thường khiến trình duyệt của người dùng gửi request. Đây là client-side resource loading, không tự động là SSRF.

SSRF có thể xuất hiện nếu server hoặc một dịch vụ backend tải CSS hay URL được CSS tham chiếu, ví dụ:

- Server-side rendering hoặc screenshot service tải trang và stylesheet.
- Dịch vụ tạo thumbnail hoặc chuyển đổi tài liệu tải ảnh/font.
- Worker phân tích CSS rồi tải @import hoặc url().
- Proxy hoặc crawler tải nội dung theo URL do người dùng cung cấp.

Trong các trường hợp đó, URL trở thành đầu vào cho một request outbound từ server. Cần áp dụng kiểm soát SSRF riêng:

- Chỉ cho phép hostname và scheme được cấu hình.
- Chặn loopback, private, link-local và địa chỉ metadata theo chính sách mạng.
- Kiểm tra DNS resolution và mọi redirect.
- Giới hạn port, timeout, số redirect và kích thước response.
- Không chuyển credential nội bộ tới host ngoài.
- Chạy renderer hoặc fetcher trong mạng và quyền hạn giới hạn.

Không dựa vào việc URL đã được kiểm tra cho browser để kết luận nó an toàn cho server fetcher. Mỗi môi trường có rủi ro và quyền truy cập khác nhau.

## 11. URL tương đối, redirect và canonicalization

URL có thể có nhiều biểu diễn. Trước khi so sánh, cần parse và canonicalize bằng thư viện chuẩn.

Ví dụ cần kiểm tra:

- Scheme viết hoa/thường.
- Hostname có dấu chấm cuối hoặc IDN.
- Port mặc định và port khác.
- Userinfo trước hostname.
- Percent-encoding trong path.
- Dấu gạch chéo ngược hoặc ký tự điều khiển.
- URL tương đối và scheme-relative URL.
- Redirect từ host được phép sang host không được phép.

Không tự decode URL nhiều lần. Không kiểm tra một chuỗi rồi dùng một chuỗi đã được decode hoặc parse theo cách khác. Giá trị được kiểm tra phải là giá trị được dùng để tạo request hoặc CSS resource.

Với CSS file, URL tương đối được resolve theo base URL của stylesheet. Nếu stylesheet được chuyển từ origin này sang origin khác, cùng một path có thể tải tài nguyên từ nơi khác. Khi triển khai CDN, kiểm thử lại base URL và asset path.

## 12. Sanitization CSS khi cho phép người dùng tùy chỉnh theme

Nếu sản phẩm cho phép người dùng tạo theme, không nên chấp nhận toàn bộ CSS tùy ý rồi chỉ lọc url(). CSS có nhiều cú pháp, at-rule, custom property và cách kết hợp giá trị. Regex không đủ để xác định mọi URL hoặc rule nguy hiểm.

Các lựa chọn theo mức linh hoạt:

1. **Theme token:** người dùng chọn màu, font ID, khoảng cách và asset ID từ danh sách được hỗ trợ.
2. **Schema giao diện:** nhận JSON có các field được định nghĩa, kiểm tra kiểu và miền giá trị, sau đó sinh CSS từ hằng số và token đã kiểm tra.
3. **CSS subset:** nếu cần CSS tùy chỉnh, dùng parser CSS hiểu grammar, chỉ cho phép property, selector, function và at-rule trong allowlist; loại bỏ URL hoặc giới hạn nguồn theo chính sách.
4. **CSS tùy ý:** chỉ cân nhắc khi có threat model, cô lập origin, CSP, kiểm soát tải tài nguyên và kiểm thử chuyên sâu. Không coi regex sanitizer là đủ.

Sanitization CSS cần hiểu cấu trúc CSS và phải xử lý các biến thể escape, comment, function, at-rule và custom property. Sau khi sanitizer xử lý, không nối thêm chuỗi không tin cậy vào kết quả.

## 13. Ví dụ kiểm tra URL theo allowlist

Ví dụ sau kiểm tra một URL ảnh từ CDN đã định trước. Hàm trả về URL đã được parse và serialize; caller chỉ sử dụng kết quả này cho mục đích ảnh đã xác định.

~~~ts
function parseApprovedImageUrl(raw: unknown): URL {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("Invalid image URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    url.hostname !== "images.example.test" ||
    url.port !== "" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new Error("Image URL is not allowed");
  }

  if (!url.pathname.startsWith("/public/")) {
    throw new Error("Image path is not allowed");
  }

  if (url.search !== "") {
    throw new Error("Query parameters are not allowed");
  }

  return url;
}
~~~

Đây là allowlist đơn giản. Trong production, cần xem xét path traversal sau URL parsing, cách CDN xử lý path, redirect, IDN, DNS, giới hạn kích thước và định dạng nội dung. Nếu không cần URL tùy ý, asset ID ánh xạ tới URL cố định vẫn là lựa chọn dễ kiểm soát hơn.

Không đưa trực tiếp URL object hoặc raw string vào CSS source bằng phép nối. Chuyển sang sink qua API/serializer phù hợp hoặc dùng URL cố định được quản lý.

## 14. Kiểm thử URL trong CSS

Kiểm thử cần xác nhận cả việc dữ liệu bị từ chối lẫn việc browser thực sự tải những gì.

### 14.1 Nhóm URL cần thử

- HTTPS host nằm trong allowlist.
- HTTPS host ngoài allowlist.
- HTTP trong ứng dụng HTTPS.
- javascript:, data:, file:, blob: và scheme lạ.
- URL có userinfo, port lạ hoặc hostname giả mạo.
- URL tương đối, scheme-relative URL và path có dot segment.
- Hostname Unicode/IDN và các dạng hostname tương đương.
- URL chứa dấu nháy, dấu ngoặc, backslash, newline và CSS escape.
- URL có redirect hoặc query string ngoài hợp đồng.
- URL dài bất thường hoặc chứa ký tự điều khiển.

Không dùng một danh sách regex đơn giản làm bằng chứng rằng mọi biến thể đã được kiểm tra. Hãy parse bằng cùng thư viện được dùng trong ứng dụng và kiểm tra browser behavior.

### 14.2 Nhóm CSS cần thử

- background-image và nhiều lớp url().
- @import từ host ngoài.
- @font-face src.
- image-set với nhiều candidate.
- CSS custom property được dùng trong url().
- Thuộc tính style động và stylesheet được tạo runtime.
- CSS comment, escape sequence và string delimiter.
- Theme hoặc rich CSS do người dùng cung cấp.

### 14.3 Điều cần xác nhận

- URL không nằm trong allowlist bị từ chối trước khi render.
- Không có request tới host ngoài dự kiến trong network log của browser.
- CSS không thể đóng string hoặc thêm declaration ngoài ý muốn.
- URL tương đối resolve tới base URL đã dự kiến.
- CSP chặn nguồn không được phép.
- Server-side renderer không tải địa chỉ nội bộ hoặc metadata endpoint.
- Không có token hoặc dữ liệu cá nhân trong URL.
- Log và thông báo lỗi không phản chiếu raw URL nhạy cảm.

## 15. Các lỗi triển khai thường gặp

- **Chỉ kiểm tra URL bắt đầu bằng https:** bỏ sót host, port, userinfo và redirect.
- **Cho phép mọi URL có thể parse:** cú pháp hợp lệ không đồng nghĩa nguồn được phép.
- **Nghĩ rằng dấu nháy làm url() an toàn:** CSS escape và URL semantics vẫn cần kiểm tra.
- **Dùng HTML escaping cho CSS:** sai ngữ cảnh.
- **Dùng CSS.escape() cho URL:** hàm này dành cho CSS identifier.
- **Dùng regex để lọc CSS:** dễ bỏ sót escape sequence, comment, function và at-rule.
- **Cho phép @import tùy ý:** có thể nạp stylesheet ngoài và mở rộng phạm vi tải tài nguyên.
- **Chỉ kiểm tra URL đầu tiên trong image-set:** các candidate khác vẫn có thể tải nguồn không mong muốn.
- **Đưa dữ liệu không tin cậy vào custom property:** giá trị có thể được thay thế vào một context URL sau đó.
- **Cho rằng CSP thay thế validation:** CSP chỉ giới hạn nguồn tải, không sửa dữ liệu sai.
- **Nhầm browser request với SSRF:** server-side renderer hoặc fetcher có thể tạo rủi ro SSRF riêng.
- **Kiểm tra một biểu diễn nhưng sử dụng biểu diễn khác:** decode, redirect hoặc base URL có thể làm thay đổi đích.

## 16. Checklist trước khi phát hành

- [ ] Đã liệt kê các CSS property và at-rule có thể tải URL.
- [ ] Dữ liệu URL được parse bằng thư viện chuẩn, không kiểm tra bằng regex tiền tố.
- [ ] Scheme được giới hạn theo allowlist; HTTPS được ưu tiên cho tài nguyên ngoài.
- [ ] Hostname, port, userinfo, path, query và fragment được kiểm tra theo use case.
- [ ] URL tương đối có base URL được xác định và kiểm thử.
- [ ] Không ghép raw URL vào CSS string hoặc stylesheet.
- [ ] Ưu tiên asset ID và URL cố định do ứng dụng quản lý.
- [ ] CSS custom property không nhận CSS hoặc URL tùy ý.
- [ ] @import, @font-face và image-set được kiểm soát đầy đủ.
- [ ] CSS user-authored được parse và giới hạn theo allowlist; không dùng regex sanitizer đơn giản.
- [ ] CSSOM hoặc serializer phù hợp được dùng cho giá trị động.
- [ ] CSP giới hạn style-src, img-src và font-src theo nguồn cần thiết.
- [ ] Không đặt token hoặc dữ liệu cá nhân trong URL tài nguyên.
- [ ] Referrer policy và mixed content được xem xét.
- [ ] Server-side renderer/fetcher có kiểm soát SSRF độc lập.
- [ ] Có test cho URL scheme lạ, host ngoài, CSS escape, redirect, @import và image-set.
- [ ] Browser network log xác nhận không có request ngoài dự kiến.

## Kết luận

URL trong CSS phải được xử lý đồng thời theo cú pháp CSS và quy tắc URL. Hãy parse URL, kiểm tra scheme và host theo allowlist, kiểm soát port/path và dùng CSSOM hoặc serializer phù hợp thay vì nối chuỗi. Với giao diện trang trí, asset ID ánh xạ tới URL cố định thường là lựa chọn an toàn và dễ bảo trì. Kiểm soát @import, @font-face, image-set và custom properties; dùng CSP để giới hạn nguồn tải và kiểm thử request thực tế của browser. Nếu server tải CSS hoặc tài nguyên, áp dụng thêm kiểm soát SSRF. Việc xác minh đúng scheme và context tại sink cuối cùng giúp tránh CSS injection, tải tài nguyên ngoài ý muốn và rò rỉ metadata.
