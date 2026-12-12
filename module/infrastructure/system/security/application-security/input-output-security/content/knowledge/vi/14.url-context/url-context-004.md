# Chặn javascript, data và scheme nguy hiểm khi phù hợp

## Mục tiêu

URL không chỉ là một chuỗi địa chỉ. Scheme ở đầu URL quyết định trình duyệt hoặc ứng dụng sẽ xử lý giá trị theo cách nào. Một liên kết `https:` thường mở tài nguyên web; `javascript:` có thể yêu cầu trình duyệt thực thi mã trong ngữ cảnh trang; `data:` có thể chứa nội dung nhúng; `file:` có thể trỏ tới tài nguyên cục bộ. Nếu ứng dụng nhận URL không tin cậy rồi đưa thẳng vào `href`, `src`, CSS, redirect hoặc API tải tài nguyên, người dùng có thể bị dẫn tới nội dung độc hại hoặc ứng dụng có thể truy cập tài nguyên ngoài chính sách.

Sau bài học này, bạn có thể:

- Giải thích vì sao cần kiểm tra scheme theo ngữ cảnh sử dụng URL.
- Parse URL bằng thư viện chuẩn rồi áp dụng allowlist scheme, host và origin.
- Nhận diện `javascript:`, `data:`, `file:`, scheme cũ và custom scheme cần hạn chế.
- Xử lý URL tương đối, URL quốc tế hóa, redirect và các cách viết dễ vượt qua kiểm tra chuỗi.
- Kết hợp URL validation với HTML attribute encoding, CSP, authorization và kiểm soát tải tài nguyên.

## 1. Scheme quyết định cách URL được diễn giải

URL thường có dạng tổng quát:

```text
scheme:[//authority]path[?query][#fragment]
```

Scheme là phần đứng trước dấu hai chấm đầu tiên. Ví dụ:

| URL | Scheme | Ý nghĩa thường gặp |
| --- | --- | --- |
| `https://portal.example/account` | `https` | Tài nguyên web qua TLS |
| `http://portal.example/help` | `http` | Tài nguyên web không mã hóa bằng TLS |
| `javascript:...` | `javascript` | Nội dung được diễn giải như JavaScript trong một số ngữ cảnh điều hướng |
| `data:text/html,...` | `data` | Nội dung được nhúng trực tiếp trong URL |
| `mailto:support@example.test` | `mailto` | Mở trình xử lý email |
| `tel:+18005550100` | `tel` | Mở trình xử lý cuộc gọi |
| `file:///...` | `file` | Địa chỉ tài nguyên tệp cục bộ |
| `blob:...` | `blob` | URL đại diện cho một Blob được tạo trong môi trường trình duyệt |

Không phải mọi scheme ngoài HTTP/HTTPS đều luôn độc hại. `mailto:` và `tel:` có thể là tính năng hợp lệ của liên kết; `blob:` có thể cần cho việc tải xuống tệp do chính ứng dụng tạo. Ngược lại, một scheme hợp lệ về cú pháp vẫn có thể không phù hợp với sink hiện tại. Vì vậy, chính sách cần dựa vào nơi URL được dùng và chức năng sản phẩm.

## 2. Các scheme cần đặc biệt chú ý

### 2.1. `javascript:`

URL `javascript:` có thể được trình duyệt diễn giải như mã JavaScript khi được dùng trong một số vị trí điều hướng, chẳng hạn `href`. Nếu dữ liệu không tin cậy được đặt trực tiếp vào liên kết, người dùng có thể kích hoạt mã trong origin của trang hiện tại khi bấm vào liên kết.

Ví dụ không an toàn:

```javascript
link.href = request.destination;
```

Nếu `request.destination` là một URL có scheme `javascript:`, việc gán vào `href` có thể tạo liên kết thực thi mã khi người dùng tương tác. Không dùng kiểm tra kiểu `startsWith("http")` như một bộ lọc tổng quát và không giả định rằng việc escape HTML sẽ loại bỏ khả năng thực thi của scheme.

Với liên kết điều hướng thông thường, chỉ cho phép scheme cần thiết, thường là `https:` và có thể `http:` theo yêu cầu sản phẩm. Nếu tính năng không cần URL ngoài, chỉ chấp nhận URL cùng origin hoặc đường dẫn tương đối đã được phân tích và xác minh.

### 2.2. `data:`

`data:` URL nhúng dữ liệu trực tiếp vào URL, thường có dạng:

```text
data:[<media-type>][;base64],<data>
```

Nó có thể dùng cho một số tài nguyên như ảnh nhỏ, nhưng cũng có thể chứa HTML, SVG hoặc nội dung có khả năng thực thi tùy loại tài nguyên và cách trình duyệt xử lý. Không cho phép `data:` một cách tổng quát trong liên kết điều hướng, `iframe`, `object`, `embed` hoặc vị trí có thể diễn giải nội dung chủ động.

Nếu sản phẩm thật sự cần ảnh data URI, hãy tạo một policy riêng cho sink ảnh: chỉ cho phép các MIME type raster cần thiết như `image/png`, `image/jpeg` hoặc `image/webp`; giới hạn kích thước dữ liệu; xác minh nội dung bằng bộ giải mã ảnh; và từ chối SVG nếu pipeline chưa được thiết kế để xử lý SVG an toàn. Chỉ kiểm tra chuỗi bắt đầu bằng `data:image/` là chưa đủ vì MIME type có thể không khớp nội dung thực tế.

### 2.3. `file:` và các scheme cục bộ

`file:` có thể trỏ tới tài nguyên trên hệ thống tệp cục bộ. Hành vi truy cập phụ thuộc trình duyệt, hệ điều hành và ngữ cảnh; trang web thông thường bị giới hạn bởi các chính sách trình duyệt, nhưng việc tạo liên kết hoặc mở tài nguyên cục bộ ngoài nhu cầu vẫn có thể gây nhầm lẫn hoặc rủi ro tích hợp.

Không chấp nhận `file:` trong URL do người dùng cung cấp cho liên kết web, redirect, ảnh hoặc tài nguyên API. Với ứng dụng desktop hoặc môi trường có quyền mở tệp, phải có luồng riêng xác nhận quyền và giới hạn thư mục được phép.

### 2.4. Scheme cũ và custom scheme

`vbscript:` là scheme cũ gắn với môi trường trình duyệt lỗi thời và không nên được chấp nhận trong ứng dụng web hiện đại. Các scheme như `intent:`, `sms:`, `geo:` hoặc scheme do ứng dụng cài đặt đăng ký có thể mở ứng dụng bên ngoài. Chỉ cho phép khi sản phẩm có yêu cầu rõ ràng, đã xác định nền tảng hỗ trợ và đã kiểm tra dữ liệu truyền sang ứng dụng đích.

Không dùng một allowlist toàn cục cho mọi URL. Một `mailto:` có thể hợp lệ trong `href` của liên kết liên hệ nhưng không hợp lệ trong `src` ảnh, URL tải stylesheet hoặc địa chỉ server cần gọi.

## 3. Parse URL trước khi áp dụng policy

### 3.1. Tránh kiểm tra bằng regex hoặc tiền tố chuỗi

Kiểm tra chuỗi bằng `startsWith`, `includes` hoặc regex tự viết dễ bỏ sót cách biểu diễn khác nhau, ký tự điều khiển, dấu phân cách, userinfo và quy tắc phân tích của trình duyệt. Ví dụ:

- `JaVaScRiPt:` khác chữ hoa/thường nhưng scheme được parser chuẩn hóa.
- Khoảng trắng hoặc ký tự điều khiển có thể được xử lý khác nhau giữa các parser.
- `https://trusted.example@attacker.invalid/` có hostname thực là `attacker.invalid`; phần trước dấu `@` là userinfo.
- `//attacker.invalid/path` là URL tham chiếu network-path, có thể trỏ tới host khác khi giải quyết theo base URL.
- URL có Unicode trong hostname có thể được chuyển đổi qua quy tắc IDNA.

Hãy dùng parser URL của nền tảng, ví dụ WHATWG `URL` trong trình duyệt hoặc runtime JavaScript:

```javascript
const parsed = new URL(input, window.location.origin);
```

Parser sẽ tách `protocol`, `hostname`, `origin`, `username`, `password`, `port`, `pathname`, `search` và `hash`. Việc parse thành công chỉ có nghĩa chuỗi có thể được diễn giải thành URL; nó không có nghĩa URL được phép.

### 3.2. Kiểm tra scheme sau khi parse

Ví dụ hàm cho liên kết web ngoài:

```javascript
function parseExternalWebLink(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("Invalid URL input");
  }

  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error("Malformed URL");
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("URL scheme is not allowed");
  }

  if (url.username !== "" || url.password !== "") {
    throw new Error("URL user information is not allowed");
  }

  return url;
}
```

Ví dụ này chỉ minh họa policy cho liên kết web ngoài. Nếu sản phẩm chỉ cho phép HTTPS, bỏ `http:` khỏi allowlist. Nếu cần giới hạn host, hãy so sánh `url.hostname` hoặc `url.origin` với allowlist đã chuẩn hóa; không dùng tìm chuỗi con hoặc so sánh hậu tố tùy tiện.

Không tự giải mã percent-encoding nhiều lần trước khi parse. Việc giải mã lặp có thể làm các tầng ứng dụng diễn giải cùng một URL khác nhau. Dùng parser chuẩn cho đúng giao thức, sau đó kiểm tra các thành phần đã được parse. Nếu policy cần từ chối ký tự điều khiển hoặc đầu vào có khoảng trắng bất thường, kiểm tra riêng trên chuỗi gốc theo hợp đồng và từ chối rõ ràng thay vì tự sửa chuỗi theo cách không nhất quán.

### 3.3. URL tương đối và same-origin

Nếu endpoint chỉ cho phép đường dẫn nội bộ, giải quyết URL tương đối với base URL của ứng dụng rồi kiểm tra origin:

```javascript
function parseInternalPath(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("Invalid path");
  }

  const url = new URL(input, window.location.origin);
  if (url.origin !== window.location.origin) {
    throw new Error("Cross-origin URL is not allowed");
  }

  if (url.username !== "" || url.password !== "") {
    throw new Error("User information is not allowed");
  }

  return url;
}
```

Kiểm tra origin sau khi parse giúp chặn cả URL tuyệt đối và tham chiếu `//host/path` trỏ sang origin khác. Nếu nghiệp vụ chỉ cho phép path nội bộ, có thể giới hạn thêm pathname theo route hoặc prefix được phép. Không kiểm tra bằng `input.startsWith("/account")` rồi bỏ qua việc parse vì các dạng URL và dấu phân cách có thể làm kết quả khác với dự kiến.

## 4. Xây dựng allowlist theo từng sink

Chính sách scheme phải gắn với vị trí sử dụng URL:

| Sink | Policy thường dùng | Điều cần tránh |
| --- | --- | --- |
| Liên kết điều hướng `href` | `https:`; có thể `http:`, `mailto:` hoặc `tel:` nếu tính năng cần | `javascript:`, `data:` tùy ý, `file:` và scheme lạ |
| Ảnh `img src` | URL HTTPS hoặc tài nguyên cùng origin; data URI chỉ khi có policy ảnh riêng | SVG/data URI tùy ý, scheme cục bộ |
| `iframe src` | Origin được cho phép và nội dung cần nhúng | `javascript:`, `data:` HTML và origin không tin cậy |
| Form `action` | Endpoint cùng origin hoặc đích đã xác minh | URL gửi dữ liệu biểu mẫu tới host không được phép |
| CSS `url()` | Tài nguyên cố định hoặc host được cho phép | URL tùy ý, `data:` hoặc `@import` ngoài policy |
| API fetch từ trình duyệt | HTTPS và origin được phép theo thiết kế | Scheme không phải HTTP(S) và URL ngoài allowlist |
| Server-side fetch | HTTPS/HTTP theo yêu cầu, kiểm soát host và IP đích | Scheme cục bộ, private IP và redirect vượt policy |
| Redirect | Đường dẫn nội bộ hoặc host đích trong allowlist | Open redirect tới website tùy ý |

Một URL được phép trong `href` không tự động được phép trong `iframe`, CSS hoặc server-side fetch. Hãy viết hàm policy theo tên sink hoặc theo use case để người gọi phải chọn đúng chính sách.

## 5. Kiểm soát URL khi render HTML

Sau khi URL được parse và policy chấp nhận, vẫn cần output encoding theo ngữ cảnh HTML. Ví dụ:

```html
<a href="{{ validatedUrl }}">Mở tài liệu</a>
```

Template phải escape giá trị thuộc tính. URL validation và HTML attribute encoding bảo vệ hai lớp khác nhau: validation xác nhận scheme/host/đường dẫn được phép; attribute encoding bảo vệ cú pháp HTML. Không đặt URL không tin cậy vào `onclick` hoặc thuộc tính sự kiện.

Với liên kết mở tab mới bằng `target="_blank"`, dùng `rel="noopener noreferrer"` theo policy sản phẩm để trang đích không điều khiển cửa sổ mở liên kết qua `window.opener` và không nhận thông tin referrer. Hiển thị hostname thực tế hoặc cảnh báo khi liên kết dẫn tới domain bên ngoài, đặc biệt với URL do người dùng đăng.

Ví dụ tạo liên kết qua DOM:

```javascript
const url = parseExternalWebLink(request.destination);
const link = document.createElement("a");
link.href = url.href;
link.textContent = "Mở trang ngoài";
link.target = "_blank";
link.rel = "noopener noreferrer";
container.append(link);
```

Không dùng `innerHTML` để tạo liên kết từ dữ liệu. Gán `href` sau khi URL đã được parse và kiểm tra; đặt nội dung hiển thị bằng `textContent`.

## 6. Redirect và open redirect

Open redirect xảy ra khi ứng dụng chuyển hướng người dùng tới URL do request kiểm soát mà không xác minh đích đến. Kẻ tấn công có thể dùng domain đáng tin cậy của ứng dụng trong một liên kết ban đầu rồi chuyển nạn nhân sang trang giả mạo.

Không thực hiện redirect chỉ vì tham số `next`, `returnUrl`, `continue` hoặc `redirect` có vẻ là URL. Các lựa chọn an toàn gồm:

- Chỉ nhận route nội bộ, parse theo base URL và xác nhận cùng origin.
- Dùng mã định danh đích đã định nghĩa ở server rồi ánh xạ sang URL cố định.
- Nếu cần redirect ra ngoài, dùng allowlist hostname/origin chính xác và kiểm tra lại sau khi parse.
- Từ chối userinfo, scheme không được phép và các dạng URL mơ hồ.
- Không tự động theo redirect chain mà không đánh giá đích cuối cùng theo policy.

Ví dụ ánh xạ route nội bộ:

```javascript
const destinations = new Map([
  ["home", "/home"],
  ["settings", "/account/settings"],
  ["orders", "/account/orders"]
]);

const destination = destinations.get(request.returnTo) || "/home";
res.redirect(destination);
```

Nếu server trả redirect tới URL tuyệt đối, cần xác minh host và scheme trước khi gửi header `Location`. Đừng coi việc browser sẽ xử lý URL như thế nào là thay thế cho policy phía server.

## 7. `data:`, `blob:` và URL tạo bởi ứng dụng

### 7.1. Data URI cho ảnh

Nếu chức năng upload hoặc avatar cho phép data URI, tốt hơn nên nhận tệp qua API upload và để server xác minh nội dung, lưu dưới định danh do server tạo rồi trả URL cùng origin. Nếu vẫn phải nhận data URI, giới hạn MIME type, kích thước, định dạng giải mã và nội dung thực tế; không dùng chung policy cho ảnh, HTML và tài liệu.

Không chấp nhận `data:text/html`, `data:image/svg+xml` hoặc media type khác chỉ vì chuỗi bắt đầu bằng `data:`. SVG có thể chứa cấu trúc chủ động và tham chiếu tài nguyên; chỉ hỗ trợ khi pipeline có sanitizer/renderer phù hợp hoặc chuyển đổi sang định dạng raster an toàn.

### 7.2. Blob URL

`blob:` URL thường được tạo bởi `URL.createObjectURL()` từ Blob trong trình duyệt. Đây là URL tạm thời gắn với môi trường tạo ra nó; ứng dụng nên tạo URL từ dữ liệu đã kiểm tra, giữ quyền sở hữu rõ ràng và gọi `URL.revokeObjectURL()` khi không còn sử dụng.

Không nhận một `blob:` URL tùy ý từ người dùng hoặc database rồi tin rằng nó trỏ tới Blob do ứng dụng tạo. Nếu cần mở/tải xuống dữ liệu, tạo Blob URL trong chính phiên ứng dụng từ nội dung đã xác minh và chỉ dùng tại sink cần thiết.

## 8. URL dùng cho server-side fetch và SSRF

URL scheme allowlist là điều kiện cần nhưng chưa đủ khi server gọi URL do người dùng cung cấp. Server-side fetch có thể tạo nguy cơ Server-Side Request Forgery (SSRF), ví dụ truy cập dịch vụ nội bộ hoặc địa chỉ metadata của hạ tầng.

Với chức năng tải nội dung từ URL:

1. Chỉ cho phép scheme cần thiết, thường là HTTPS; không cho `file:`, `data:`, `gopher:` hoặc scheme không cần thiết.
2. Phân tích URL bằng thư viện chuẩn và kiểm tra hostname theo policy.
3. Giải quyết DNS và từ chối địa chỉ loopback, link-local, private, multicast hoặc dải nội bộ không được phép theo môi trường.
4. Chống DNS rebinding bằng cách kiểm tra địa chỉ thực tế tại thời điểm kết nối và ràng buộc kết nối với kết quả đã xác minh.
5. Tắt redirect hoặc giới hạn số lần redirect; xác minh lại scheme, host và IP của từng đích sau redirect.
6. Giới hạn thời gian, kích thước response, loại nội dung và tài nguyên được tải.
7. Thực hiện outbound network filtering ở tầng hạ tầng như lớp phòng vệ bổ sung.

Không dựa vào kiểm tra hostname ban đầu nếu HTTP client tự theo redirect sang host khác. Cũng không chỉ chặn một vài tên host nội bộ; phải đánh giá địa chỉ IP sau phân giải và các dạng biểu diễn IPv4/IPv6. URL parser và scheme allowlist không thay thế kiểm soát mạng dành cho SSRF.

## 9. Chuẩn hóa và những cách kiểm tra dễ bị vượt qua

Trước khi áp dụng policy, hãy parse URL theo đúng chuẩn của môi trường đích. Tránh các bước tự viết như:

- Chuyển toàn bộ chuỗi thành chữ thường rồi so sánh bằng regex.
- Xóa mọi khoảng trắng hoặc ký tự lạ rồi tiếp tục sử dụng.
- Percent-decode nhiều lần cho đến khi không còn ký tự `%`.
- Tách chuỗi tại `:` hoặc `@` bằng phép cắt thủ công.
- Kiểm tra hostname bằng `contains("trusted.example")`.

Những thao tác này có thể tạo ra một cách hiểu khác với parser trình duyệt hoặc HTTP client. Ví dụ, scheme có thể không phân biệt chữ hoa/chữ thường; URL parser có thể loại bỏ một số ký tự điều khiển theo quy tắc chuẩn; userinfo có thể làm hostname thật nằm sau dấu `@`; và IDN có thể chuyển hostname Unicode sang dạng ASCII.

Quy trình nên là:

1. Giới hạn độ dài và kiểu đầu vào.
2. Từ chối ký tự điều khiển hoặc dạng biểu diễn không được hợp đồng chấp nhận.
3. Parse bằng thư viện URL chuẩn với base URL rõ ràng nếu cho phép URL tương đối.
4. Kiểm tra scheme, hostname, origin, port, userinfo và các thành phần cần thiết theo sink.
5. Dùng dạng URL đã parse/serialize để đưa vào sink, rồi output-encode theo ngữ cảnh bao quanh.

Nếu một tầng proxy, backend và browser sử dụng parser khác nhau, hãy kiểm thử cùng một bộ đầu vào qua tất cả các tầng. Tránh decode hoặc serialize lại theo cách làm thay đổi ý nghĩa sau khi policy đã được kiểm tra.

## 10. Ví dụ hàm kiểm tra URL theo use case

Ví dụ sau chỉ chấp nhận liên kết HTTPS tới một trong các hostname được cấu hình:

```javascript
const allowedHosts = new Set([
  "docs.example.com",
  "support.example.com"
]);

function validateHelpLink(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("Invalid link");
  }

  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error("Malformed URL");
  }

  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS links are allowed");
  }

  if (!allowedHosts.has(url.hostname)) {
    throw new Error("Host is not allowed");
  }

  if (url.username || url.password) {
    throw new Error("User information is not allowed");
  }

  return url.href;
}
```

Hostname được so sánh chính xác sau khi parser chuẩn hóa. Nếu policy cho phép subdomain, hãy kiểm tra ranh giới nhãn DNS, ví dụ hostname bằng đúng domain gốc hoặc kết thúc bằng `.` cộng domain gốc; không dùng `endsWith("example.com")` đơn thuần vì có thể khớp `notexample.com`.

Hàm này không phải bộ bảo vệ SSRF hoàn chỉnh. Nếu server dùng URL để tải nội dung, cần kiểm tra DNS/IP, redirect, thời gian và kích thước như phần trước. Nếu URL được đưa vào HTML, template vẫn phải attribute-encode giá trị.

## 11. Kiểm thử URL scheme và sink

Kiểm thử nên bao gồm URL hợp lệ, scheme bị cấm, cách viết bất thường và các ngữ cảnh sử dụng khác nhau:

| Nhóm | Đầu vào thử | Kết quả mong đợi |
| --- | --- | --- |
| Scheme hợp lệ | `https://docs.example.com/guide` | Chấp nhận nếu host và path thuộc policy |
| Scheme không an toàn | `javascript:...` | Từ chối ở sink không hỗ trợ script URL |
| Data URL | `data:text/html,...` | Từ chối; chỉ cho data image nếu policy ảnh riêng cho phép |
| Scheme cục bộ | `file:///...` | Từ chối trong URL web thông thường |
| Scheme cũ/custom | `vbscript:`, `intent:` hoặc scheme lạ | Từ chối trừ khi có use case và allowlist rõ ràng |
| Case variation | `JaVaScRiPt:...` | Vẫn bị từ chối sau khi parse |
| Whitespace/control | Scheme có tab, newline hoặc ký tự điều khiển | Từ chối theo policy; không dựa vào regex tiền tố |
| Userinfo | `https://trusted.example@attacker.invalid/` | Phát hiện hostname thực không được phép và từ chối |
| Network-path reference | `//attacker.invalid/path` | Từ chối nếu policy yêu cầu same-origin |
| IDN | Hostname Unicode tương tự domain tin cậy | So sánh hostname sau IDNA và hiển thị theo policy |
| Redirect | URL ban đầu hợp lệ chuyển tới host ngoài allowlist | Dừng hoặc từ chối sau khi xác minh lại đích |
| HTML sink | URL hợp lệ có dấu nháy hoặc ký tự đặc biệt trong query | URL được kiểm tra và HTML attribute được encode riêng |
| Server fetch | URL phân giải tới private/loopback IP | Từ chối theo SSRF policy |

Kiểm thử cả nơi tạo URL và nơi sử dụng cuối cùng: liên kết, ảnh, iframe, form, CSS, redirect, fetch phía trình duyệt và fetch phía server. Quan sát request thực tế và đích cuối cùng sau redirect; chỉ kiểm tra chuỗi trả về từ hàm validation là chưa đủ.

## 12. Danh sách rà soát khi triển khai

- Đã xác định URL được dùng trong sink nào và policy tương ứng chưa?
- URL có được parse bằng thư viện chuẩn thay vì regex hoặc kiểm tra tiền tố không?
- Scheme có được allowlist chính xác sau khi parse không?
- `javascript:`, `data:`, `file:`, scheme cũ và custom scheme có bị chặn ở nơi không cần không?
- `data:` có policy riêng theo loại tài nguyên, MIME type và kích thước không?
- URL tương đối có được giải quyết với base URL rõ ràng và kiểm tra origin không?
- Hostname, port, userinfo và IDN có được kiểm tra đúng không?
- Redirect có được giới hạn và xác minh lại đích cuối không?
- URL được đưa vào HTML có được attribute-encode sau validation không?
- Server-side fetch có kiểm soát DNS/IP, redirect và tài nguyên để giảm SSRF không?
- Có tránh decode nhiều lần hoặc tự sửa URL theo cách không nhất quán không?
- Bộ kiểm thử có bao gồm scheme variation, userinfo, IDN, redirect và từng sink không?

Chặn `javascript:`, `data:` và scheme nguy hiểm cần được thực hiện theo đúng ngữ cảnh sử dụng. Parse URL bằng thư viện chuẩn, áp dụng allowlist scheme/host/origin cụ thể, kiểm tra lại sau redirect và output-encode khi đặt URL vào HTML giúp dữ liệu chỉ được diễn giải theo chức năng mà ứng dụng cho phép.
