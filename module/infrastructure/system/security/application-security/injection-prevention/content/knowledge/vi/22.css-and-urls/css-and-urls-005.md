# data scheme: Hiểu và kiểm soát `data:` URL trong CSS và các ngữ cảnh web

## 1. Vì sao một URL có thể chứa ngay nội dung của tài nguyên?

Trong phần lớn giao diện web, thuộc tính `src` hoặc cú pháp CSS `url(...)` trỏ đến tài nguyên qua một địa chỉ như `https://cdn.example.com/icon.png`. Tuy nhiên, URL không nhất thiết trỏ đến một máy chủ. **`data:` scheme** cho phép biểu diễn **nội dung tài nguyên ngay bên trong URL**.

Ví dụ một ảnh PNG rất nhỏ có thể được biểu diễn theo dạng:

```text
data:image/png;base64,<chuỗi base64 của dữ liệu PNG>
```

Khi được gán vào CSS:

```css
.badge {
  background-image: url("data:image/png;base64,iVBORw0KGgo...");
}
```

trình duyệt có thể giải mã nội dung URL để tạo một tài nguyên ảnh cho thuộc tính `background-image`. Phần `iVBORw0KGgo...` chỉ là đoạn minh họa đã rút gọn, **không phải ảnh PNG hoàn chỉnh**.

Cơ chế này hữu ích cho icon nhỏ, hình ảnh được nhúng cố định trong CSS và một số tài nguyên độc lập. Nhưng nó cũng tạo ra một **ranh giới tin cậy khác thường**: một chuỗi được gọi là “URL” có thể mang **HTML, SVG, JavaScript, CSS, font hoặc dữ liệu nhị phân**, không chỉ một địa chỉ điều hướng.

Nếu ứng dụng cho phép người dùng nhập tùy ý URL rồi đặt nó vào `href`, `src`, `iframe` hoặc CSS, câu hỏi không chỉ là **“URL được escape đúng chưa?”**, mà còn là **“scheme này chứa kiểu nội dung gì, và trình duyệt sẽ xử lý nó ở sink nào?”**

Bài thuộc chương **CSS và URL** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, với các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **`data:` scheme**, đặc biệt khi nó được sử dụng trong **CSS `url(...)`**, và những hệ quả về XSS, HTML injection, tài nguyên, Content Security Policy (CSP) cùng thiết kế URL an toàn.

### Mục tiêu học tập

Sau bài, người đọc có thể:

1. Đọc đúng cấu trúc `data:` URL và phân biệt **media type**, `;base64`, dấu phẩy phân tách và payload.
2. Giải thích vì sao **Base64 không phải mã hóa bảo mật**, và MIME type tự khai báo không chứng minh nội dung đáng tin.
3. Phân biệt cách trình duyệt tiêu thụ `data:` trong CSS image, font, link, iframe, script và SVG.
4. Giải thích vì sao **HTML escaping, CSS escaping, URL validation và CSP** có nhiệm vụ khác nhau.
5. Thiết kế chính sách **từ chối `data:` theo mặc định**, chỉ mở cho trường hợp được định nghĩa rõ.
6. Xây pipeline nhận ảnh phù hợp: xác thực dữ liệu, giới hạn byte/pixel, chuẩn hóa hoặc tái mã hóa và cấp URL/asset nội bộ.
7. Viết unit/integration tests kiểm tra scheme, MIME, size, cấu trúc CSS/HTML, CSP và quyền truy cập.

## 2. Cú pháp `data:` URL

Dạng tổng quát thường được mô tả:

```text
data:[<media-type>][;base64],<data>
```

Các thành phần:

- `data:`: scheme cho biết đây là URL chứa dữ liệu.
- `<media-type>`: kiểu nội dung theo cú pháp MIME, ví dụ `image/png`, `text/plain`, `text/html`.
- `;base64`: marker tùy chọn cho biết phần data được mã hóa Base64.
- `,`: dấu phân cách giữa metadata và payload; là một phần của cú pháp.
- `<data>`: nội dung được biểu diễn dưới dạng phù hợp, có thể dùng percent-encoding hoặc Base64.

Ví dụ minh họa:

```text
data:,Hello%20world
data:text/plain,Hello%20world
data:text/plain;charset=UTF-8,Ch%C3%A0o
data:image/png;base64,<dữ liệu PNG Base64 đầy đủ>
data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%3E...
```

Hai ví dụ cuối chỉ biểu thị cấu trúc, chưa phải payload hoàn chỉnh. Khi không khai báo media type, quy ước mặc định của `data:` là `text/plain;charset=US-ASCII`. Không nên dựa vào giá trị mặc định nếu ứng dụng đang xử lý ảnh hoặc nội dung nhạy cảm theo media type.

### 2.1. Base64 không phải encryption

Base64 là **cách biểu diễn bytes bằng ký tự văn bản**, không phải thuật toán giữ bí mật. Bất kỳ người nào đọc được URL đều có thể giải mã phần data mà không cần khóa.

Một URL như:

```text
data:text/plain;base64,SGVsbG8=
```

mang nội dung `Hello`. Việc nhìn thấy chuỗi Base64 khó đọc hơn văn bản gốc **không giúp bảo vệ secret, token hay dữ liệu khách hàng**.

Không đặt access token, credential, session secret hoặc hồ sơ riêng trong `data:` URL rồi coi nó an toàn vì đã Base64. Nếu URL được ghi vào HTML, CSS, log, analytics, snapshot hoặc email, **payload cũng có thể bị sao chép và giải mã**.

### 2.2. Media type không chứng minh nội dung đã được kiểm tra

Ví dụ chuỗi bắt đầu bằng:

```text
data:image/png;base64,...
```

chỉ thể hiện **loại nội dung mà người tạo URL khai báo**. Nó không chứng minh payload thật sự là một ảnh PNG hợp lệ, không vượt kích thước hoặc không chứa dữ liệu sai cấu trúc.

Tương tự, `data:image/svg+xml,...` không đồng nghĩa nội dung SVG đã được sanitize. **Kiểm tra định dạng phải dựa trên bytes được giải mã và một pipeline xử lý phù hợp**, không chỉ dựa vào prefix hoặc đuôi tệp.

### 2.3. Percent-encoding khác Base64

Với payload văn bản, một số bytes/ký tự có thể được percent-encode, ví dụ dấu cách thường biểu diễn bằng `%20`. Với payload Base64, dấu `+`, `/` và `=` là những ký tự của bảng chữ cái Base64 chuẩn.

Không được áp dụng quy tắc query string kiểu `application/x-www-form-urlencoded` một cách tùy tiện cho toàn bộ payload Base64. Trong query form, `+` có thể được diễn giải thành dấu cách; trong chuỗi Base64 chuẩn, `+` lại là dữ liệu có nghĩa. **Parser được dùng phải phù hợp chính xác với thành phần và ngữ cảnh URL**.

Khi tạo `data:` URL, nên dùng **serializer hoặc hàm tạo theo định dạng cố định** thay vì ghép dữ liệu thô từ nhiều nguồn không tin cậy.

## 3. Cùng một `data:` URL có thể khác rủi ro theo sink

Một URL không tự “thực thi” hoặc “không thực thi”. Ý nghĩa thực tế phụ thuộc **cách trình duyệt hoặc ứng dụng sử dụng URL**.

| Sink / cách sử dụng | Vai trò của `data:` | Câu hỏi an toàn |
| --- | --- | --- |
| CSS `background-image: url(...)` | Dữ liệu được tải như ảnh nền | Có kiểm soát loại ảnh, CSS parser, size và CSP? |
| HTML `img[src]` | Tài nguyên được xử lý trong image context | Nội dung có đúng là ảnh hợp lệ và nguồn được phép? |
| CSS `@font-face src: url(...)` | Dữ liệu font được đưa vào font parser | Có cần font từ user không; đã giới hạn dữ liệu? |
| CSS `@import url(...)` | Tải stylesheet theo khả năng của browser | Có cho user điều khiển CSS source không? |
| HTML `a[href]` | Đích điều hướng khi người dùng kích hoạt link | Có cho phép scheme/data document này không? |
| HTML `iframe[src]` | Nạp một document vào frame | Nội dung có thể là HTML/script và chịu policy nào? |
| HTML `script[src]` | Tải nội dung như script nếu được phép | Không để user quyết định code source |
| HTML `object[data]` / `embed[src]` | Nhúng tài nguyên theo ngữ nghĩa riêng | Có được CSP chặn và sandbox hóa thích hợp? |
| JavaScript `fetch(...)` | Dữ liệu URL được API xử lý theo semantics fetch | Có giới hạn protocol, type, size và cách dùng kết quả? |
| Server-side fetch | Backend tiêu thụ URL | Chính sách URL, tài nguyên và network khác browser |

**Không có quy tắc “`data:` lúc nào cũng gây XSS” hoặc “`data:` lúc nào cũng là ảnh vô hại”.** Cần xác định **media type, consumer, quyền, chính sách trình duyệt và đường sử dụng tiếp theo**.

Đặc biệt, một SVG được tải dưới dạng ảnh bằng `<img>` thường chịu **image-document restrictions** và không thực thi script như khi SVG được mở/nạp dưới dạng document hoạt động. Không vì vậy mà cho phép cùng dữ liệu SVG tùy ý trong iframe, object hoặc navigation. Độ an toàn phải được xác minh theo **sink thực tế**.

## 4. Cách xuất hiện trong CSS `url(...)`

CSS hỗ trợ các giá trị URL cho nhiều thuộc tính. Ví dụ với icon PNG cố định:

```css
.small-icon {
  background-repeat: no-repeat;
  background-position: center;
  background-size: contain;
  background-image: url("data:image/png;base64,iVBORw0KGgo...");
}
```

Trong biểu thức này có **hai ngôn ngữ**:

1. CSS parser hiểu `background-image` và cú pháp `url(...)`.
2. URL parser / resource loader tiêu thụ URL có scheme `data:` để lấy ảnh.

Nếu CSS được viết vào HTML `style="..."`, còn có **HTML attribute parser** ở ngoài. Khi một biến từ HTTP đi qua các lớp này, một encoder của URL không tự bảo vệ lớp CSS hoặc HTML.

### 4.1. Mẫu sai: ghép raw URL thành CSS source

```javascript
// KHÔNG AN TOÀN khi rawBackground đến từ request hoặc CMS.
const cssText =
  ".banner { background-image: url(" + rawBackground + "); }";

styleElement.textContent = cssText;
```

Dữ liệu đang được nối **trực tiếp vào nguồn CSS**. Nếu đầu vào chứa ký tự có nghĩa đối với CSS grammar, cấu trúc `url(...)` và các khai báo CSS khác có thể bị thay đổi. Ngay cả khi không làm vỡ cú pháp, người dùng vẫn có thể chọn một URL hoặc loại tài nguyên ngoài chính sách.

**Cách sửa tốt nhất:** đừng cho người dùng chọn nguồn CSS; cho họ chọn **asset ID hoặc mã giao diện** được server ánh xạ tới CSS/URL cố định.

### 4.2. Mẫu tốt: class và asset được định nghĩa trước

```css
.banner--plain {
  background-image: none;
}

.banner--brand {
  background-image: url("/assets/brand-banner.png");
}

.banner--neutral {
  background-image: url("/assets/neutral-banner.webp");
}
```

```javascript
const ALLOWED_CLASSES = new Map([
  ["plain", "banner--plain"],
  ["brand", "banner--brand"],
  ["neutral", "banner--neutral"],
]);

function applyBannerTheme(element, rawTheme) {
  const selected = ALLOWED_CLASSES.get(rawTheme);
  if (!selected) throw new TypeError("Unsupported theme");

  for (const className of ALLOWED_CLASSES.values()) {
    element.classList.remove(className);
  }
  element.classList.add(selected);
}
```

Người dùng chỉ được chọn từ khóa `plain`, `brand` hoặc `neutral`. Họ **không có quyền tạo CSS source hoặc chọn toàn bộ URL**. Khi đủ cho nghiệp vụ, đây là phương án đơn giản và dễ kiểm thử nhất.

### 4.3. Khi bắt buộc dùng ảnh `data:` động

Nếu một chức năng thật sự cần ảnh nhúng `data:`, hãy kiểm soát nó **trước khi chạm CSS parser**. Ví dụ chỉ chấp nhận một `data:image/png;base64,...` đã được backend tạo sau khi decode/kiểm tra/tái mã hóa ảnh.

```javascript
function setTrustedPngBackground(element, approvedDataUrl) {
  // approvedDataUrl phải đến từ đường cấp asset đáng tin
  // hoặc đã đi qua validator đầy đủ theo chính sách.
  element.style.backgroundImage =
    'url("' + approvedDataUrl + '")';
}
```

**Đoạn trên không phải sanitizer.** Nó chỉ minh họa cách gán CSS property. Nếu `approvedDataUrl` do user quyết định, dữ liệu vẫn có thể ảnh hưởng CSS grammar và URL semantics. Cần một **contract đầu vào chặt**: chỉ PNG Base64 canonical do pipeline đáng tin tạo, không có dấu nháy/backslash/semicolon tùy ý, đã giới hạn kích thước và được kiểm tra bytes.

Một đường an toàn hơn nữa là **không cần CSS URL động**: server lưu ảnh thành asset và cho client dùng một HTTPS URL đã được cấp quyền.

## 5. Phân biệt CSS escaping, URL encoding và HTML escaping

Xét một style attribute:

```html
<div style="background-image: url('DATA_URL_HERE')"></div>
```

Nếu `DATA_URL_HERE` chưa tin cậy, có nhiều cấp parsing:

```mermaid
flowchart TD
    A["Nguồn dữ liệu: URL hoặc ảnh tải lên"] --> B["Validate scheme, MIME, bytes, size và quyền"]
    B --> C["URL serializer: tạo URL đúng cấu trúc"]
    C --> D{"Sử dụng như thế nào?"}
    D -->|"CSS source"| E["Giá trị theo grammar CSS và cú pháp url()"]
    D -->|"HTML style attribute"| F["CSS grammar + HTML attribute escaping"]
    D -->|"DOM style property"| G["CSSOM property setter"]
    E --> H["CSS parser"]
    F --> H
    G --> H
    H --> I["URL/resource loader"]
    I --> J["Image/font/document parser theo sink"]
```

Các quy tắc quan trọng:

- **URL percent-encoding** bảo vệ các thành phần URL, không tự quote/escape CSS `url(...)`.
- **HTML escaping** bảo vệ khi đưa một chuỗi vào **HTML source**, không làm URL có scheme nguy hiểm trở thành được phép.
- **CSS escaping** phải phù hợp **CSS string/identifier/URL syntax**; không dùng chung một bộ escape HTML cho CSS.
- `CSS.escape()` là API phục vụ escape **CSS identifier** (chẳng hạn khi xây selector), **không phải** bộ sanitize URL hay biểu thức CSS `url(...)`.
- Gán `element.style.backgroundImage` tránh việc tự dựng toàn bộ chuỗi HTML, nhưng **giá trị vẫn được CSS parser xử lý**.
- Nếu chỉ cần một ảnh được quản lý, **dùng URL asset cố định** hoặc class allowlist an toàn và dễ hiểu hơn việc tự viết nhiều lớp escaping.

### Bảng so sánh

| Dữ liệu | Vị trí đích | Biện pháp chính |
| --- | --- | --- |
| Tên theme `brand` | Chọn CSS class | Exact-match allowlist |
| Mã ảnh `IMG-42` | Chọn asset trong kho | Tra ID, kiểm tra quyền, trả URL cố định |
| Giá trị query trong HTTPS URL | Query component | URLSearchParams/urlencode |
| Cả URL ảnh do người dùng gửi | `img[src]` hoặc CSS image URL | Scheme/host/type policy và xử lý asset |
| `data:image/png` do backend tạo | CSS `url(...)` | Bytes/type/size validation trước khi dựng CSS |
| Chuỗi CSS chưa tin | `style` attribute | Tránh CSS source; nếu buộc cần parser/sanitizer đúng CSS |
| Nội dung HTML chưa tin | HTML document | HTML sanitizer hoặc xuất như text, không phải URL encoder |
| Link do người dùng gửi | `a[href]` | Parse scheme/origin, dùng DOM hoặc HTML attribute escape |

## 6. Các loại `data:` khác nhau về tính chủ động

### 6.1. `data:image/png`, `data:image/jpeg`, `data:image/webp`

Các định dạng ảnh raster là trường hợp thường thấy cho icon nhúng, nhưng vẫn cần:
- Kiểm tra đúng media type.
- Xác nhận bytes giải mã là ảnh hợp lệ, không chỉ tin MIME.
- Giới hạn kích thước bytes, kích thước pixel và tài nguyên xử lý ảnh.
- Không cho phép nguồn từ người dùng trở thành CSS source.
- Dùng trình xử lý ảnh/decoder được cập nhật; cân nhắc tái mã hóa ảnh trước khi lưu/phát.
- Kiểm soát nơi đầu ra được sử dụng: `img[src]`, CSS background, nội dung tải xuống.

**Ảnh không có JavaScript source** không có nghĩa decoder không thể có lỗi hoặc không thể gây DoS nếu input quá lớn. Đây là những bề mặt riêng so với XSS.

### 6.2. `data:image/svg+xml`

SVG là định dạng ảnh dựa trên XML có khả năng biểu diễn cấu trúc phức tạp. Nó có thể được xử lý dưới nhiều chế độ:

- **SVG trong image context** (như `img[src]` hoặc CSS image) thường chịu những hạn chế khiến script và một số tương tác bị vô hiệu.
- **SVG dưới dạng document hoạt động** (ví dụ được điều hướng hoặc nhúng theo cách cung cấp document context) có những khả năng và chính sách khác, phụ thuộc browser và chế độ nạp.
- SVG còn có thể chứa liên kết, reference, CSS hoặc nội dung gây chi phí xử lý; các hạn chế cụ thể phải được kiểm tra trên nền tảng mục tiêu.

Đừng kết luận “SVG luôn thực thi script” khi làm `background-image`; cũng đừng kết luận “SVG luôn an toàn” rồi dùng lại cùng bytes ở iframe hoặc object. **Ranh giới là ngữ cảnh render**.

Nếu nhu cầu chỉ là avatar/logo do user upload, hướng đơn giản là **không chấp nhận SVG tùy ý**; chỉ chấp nhận raster đã được decode và tái mã hóa trong pipeline phù hợp. Nếu sản phẩm thực sự cần SVG, hãy có **sanitizer chuyên dụng, chính sách upload/origin/CSP và kiểm thử browser**; không chỉ lọc chuỗi `<script>`.

### 6.3. `data:text/html`

Một `data:text/html,...` mang nội dung HTML. Khi được xử lý như **document**, HTML parser có thể tạo DOM và những hoạt động khác tùy browser, CSP, sandbox và chính sách điều hướng.

Không đặt URL kiểu này vào một link/iframe từ user rồi kỳ vọng **HTML escaping của thuộc tính** ngăn mọi rủi ro. Nội dung HTML bên trong `data:` không được chuyển thành văn bản vô hại chỉ vì nó đi qua một URL.

Các trình duyệt hiện đại có thể **hạn chế điều hướng top-level tới `data:` URL** trong nhiều trường hợp. Đây là cơ chế bảo vệ bổ sung, **không phải lý do để cho phép tùy ý `data:text/html`** ở các sink khác hoặc giả định mọi browser/webview có chính sách giống nhau.

### 6.4. `data:text/javascript` và script resource

Nếu một `data:` URL chứa JavaScript được gắn vào sink **tải script**, hậu quả phụ thuộc vào việc browser có chấp nhận resource như script hay không, MIME checking và CSP.

**Không bao giờ cấp quyền cho người dùng cấu hình `script[src]` hoặc module source bằng `data:` URL tự do.** Đó là quyền chọn mã chạy trong browser, chứ không phải chỉ quyền chọn ảnh.

### 6.5. `data:font/...` và tài nguyên khác

Font có thể được nhúng qua CSS `@font-face`:

```css
@font-face {
  font-family: "TrustedIconFont";
  src: url("data:font/woff2;base64,...") format("woff2");
}
```

Đây là ví dụ cú pháp rút gọn. Font thường không mang HTML script, nhưng font parser vẫn phải xử lý dữ liệu nhị phân và có thể chịu chi phí bộ nhớ/CPU. Nếu cho người dùng upload font, phải kiểm tra định dạng, giới hạn tài nguyên, bản quyền và nguồn phân phối theo nghiệp vụ. **CSP `font-src` riêng** có thể áp dụng.

Không mở toàn bộ `data:` ở mọi resource sink chỉ vì một tính năng cần font icon nhúng.

## 7. Tại sao `data:` không phải một “trusted origin”?

Với URL mạng, ứng dụng có thể kiểm soát đích bằng `https://cdn.example.com` hoặc một origin được allowlist. `data:` không có host tương đương để so sánh. Nó mang dữ liệu nội tuyến.

Trong mô hình trình duyệt hiện đại, **document được điều hướng tới `data:` URL thường được cấp một unique opaque origin** thay vì thừa hưởng origin của trang tạo URL. Đây là cơ chế cách ly quan trọng, nhưng nó **không phải giấy phép bỏ qua kiểm tra dữ liệu**:

- Không lấy giá trị `origin` kiểu `"null"` làm bằng chứng một document đáng tin.
- Không dùng `data:` để né authorization hoặc đưa secret cho một frame.
- Không suy rằng sandbox/CSP của document cha tự động giải quyết mọi loại nhúng.
- Không coi một `data:` URL là đường dẫn nội bộ thuộc app origin để cấp quyền truy cập API.

Trong các API dùng `postMessage`, việc kiểm tra `event.origin` và `event.source` phải được thiết kế riêng cho các frame có opaque origin. **Không cho phép mọi message có origin `"null"` thực hiện thao tác nhạy cảm**.

## 8. Content Security Policy: cấp quyền `data:` theo đúng loại tài nguyên

**Content Security Policy (CSP)** cung cấp các directives để hạn chế loại tài nguyên mà browser được tải hoặc thực thi. Một scheme source `data:` có thể được liệt kê trong một directive phù hợp.

Ví dụ chính sách minh họa cho website cần hiển thị một số ảnh PNG nhúng và ảnh từ chính origin:

```http
Content-Security-Policy: default-src 'self'; img-src 'self' data:; script-src 'self'; style-src 'self'; font-src 'self'; object-src 'none'; frame-src 'none'; base-uri 'self'
```

Giải thích:

- `img-src 'self' data:`: cho phép ảnh từ origin và `data:` ở **image resource sink** chịu directive này.
- `script-src 'self'`: không chủ động cho `data:` trong danh sách nguồn script.
- `style-src 'self'`: không chủ động cho data stylesheet source; chính sách về inline style còn phụ thuộc chi tiết `style-src-elem`/`style-src-attr` và browser.
- `font-src 'self'`: không cho dữ liệu font `data:` theo chính sách minh họa.
- `object-src 'none'` và `frame-src 'none'`: hạn chế các đường nhúng không cần thiết.
- `base-uri 'self'`: giới hạn tác động của base URL động.

**Đây là một chính sách mẫu, không phải cấu hình CSP copy-paste phù hợp cho mọi website.** Nó có thể chặn stylesheet/script/iframe hợp lệ của ứng dụng; phải điều chỉnh theo nhu cầu và test thực tế.

### 8.1. `img-src data:` không có nghĩa `script-src data:`

Một nhầm lẫn là cho phép ảnh nhúng rồi tưởng rằng browser cho phép cùng URL ở script context. CSP có **các directive theo loại tài nguyên**.

Ngược lại, cấu hình quá rộng:

```http
Content-Security-Policy: default-src * data:; script-src * data: 'unsafe-inline'
```

không phải hướng phòng vệ phù hợp cho một ứng dụng muốn chống XSS. Việc mở `data:` và inline script ở context thực thi mã tạo bề mặt nguy hiểm hơn rất nhiều. Cú pháp và hiệu lực thực tế còn phụ thuộc chính sách đầy đủ cùng browser, nhưng **nguyên tắc là không cấp scheme ở nơi không cần**.

### 8.2. CSP không phải URL sanitizer

Ngay cả khi CSP chặn một số tài nguyên `data:`, ứng dụng vẫn cần:
- Không đưa dữ liệu user vào raw HTML/CSS source.
- Validate URL scheme/host/type theo sink.
- Kiểm soát quyền tài nguyên và dữ liệu được phép xuất.
- Giới hạn kích thước/chi phí xử lý.
- Test ở browser/webview mục tiêu.
- Không dựa vào CSP làm bằng chứng duy nhất khi nội dung đi qua email renderer, PDF renderer hoặc những consumer không thực thi CSP giống browser.

CSP có thể giúp giảm tác động **khi một ranh giới khác thất bại**. Nó không tự biết sản phẩm có cho một user dùng avatar của tenant khác hay không.

### 8.3. Cho phép `data:` chỉ ở `img-src` vẫn là một quyết định chính sách rộng

`img-src data:` cho phép **các ảnh inline thuộc sink đó**, không tự phân biệt “PNG do server tạo” với “image data URL do người dùng dán vào”. Nếu tính năng chỉ cần hai icon cố định, tốt hơn dùng file asset `/assets/icon.png` và **không cần `data:` trong `img-src`**.

Nếu có yêu cầu hiệu năng/nhúng ảnh, hãy giới hạn đầu vào ở **application layer** và không xem CSP như trình xác thực MIME hoặc kích thước ảnh.

## 9. Thiết kế chính sách URL theo loại trường

Cùng là string “URL”, nhưng nghiệp vụ có thể cần những quy tắc khác nhau.

### 9.1. Link website cá nhân

Người dùng được phép cung cấp website công khai:

```text
Hợp đồng: HTTPS URL với host phù hợp chính sách.
Dùng ở: a[href].
Không cần: data:, javascript:, file:, blob:.
```

Ví dụ validator JavaScript:

```javascript
function parsePublicWebsite(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }
  let u;
  try {
    u = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }
  if (u.protocol !== "https:" ||
      u.username !== "" ||
      u.password !== "") {
    throw new TypeError("Unsupported destination");
  }
  return u.href;
}
```

Nếu sản phẩm cần host allowlist, thêm so sánh `hostname`/`origin` sau parse. Mẫu trên chỉ hạn chế scheme và userinfo; nó **không xác nhận mọi HTTPS site là đáng tin** hoặc loại bỏ redirect/phishing.

### 9.2. Avatar hoặc ảnh sản phẩm

Người dùng có thể upload ảnh, nhưng **không nhất thiết được đưa một URL bất kỳ vào CSS**. Hợp đồng phù hợp hơn:

```text
Input: mã asset / upload bytes
Server: xác thực owner, định dạng, size, pixel
Storage: cấp asset ID nội bộ
Output: URL HTTPS do server/CDN quản lý
Dùng ở: img[src] hoặc background-image
```

Nếu UX cho phép paste `data:` URL, hãy xem nó như **một container chứa bytes chưa tin**, decode rồi đưa qua đúng pipeline ảnh upload. Không đơn giản lưu nguyên URL và phát lại trong HTML/CSS.

### 9.3. Icon tĩnh của ứng dụng

Nếu icon là asset do developer tạo và được build vào CSS, `data:image/png` có thể hợp lý. Tập nguồn ở đây đã được kiểm soát trong quy trình triển khai; **không có người dùng tác động vào URL**.

Ngay cả vậy, cần cân nhắc CSP, kích thước CSS/HTML, cache và chi phí parse. Icon dùng nhiều lần có thể hiệu quả và dễ bảo trì hơn khi được lưu thành file riêng trên CDN.

### 9.4. URL chuyển hướng

Một URL `data:` không nên được đưa vào trường `next` hoặc `returnUrl` chỉ vì parser `URL` chấp nhận nó. Redirect cần chính sách **same-origin, path allowlist** hoặc một đích ngoài đã được duyệt.

**URL parser parse được không đồng nghĩa destination được phép.**

## 10. Hạn chế rủi ro bằng cách dùng asset ID, không dùng raw data URL

Một pipeline an toàn hơn cho avatar:

```mermaid
flowchart TD
    A["User upload bytes hoặc ảnh từ form"] --> B["Kiểm tra auth và quyền upload"]
    B --> C["Giới hạn request byte và số file"]
    C --> D["Decode bằng thư viện ảnh đáng tin, có quota"]
    D --> E{"Định dạng/kích thước/pixel hợp lệ?"}
    E -->|"Không"| F["Từ chối"]
    E -->|"Có"| G["Chuẩn hóa và tái mã hóa thành PNG/WebP"]
    G --> H["Lưu với storage key do server tạo"]
    H --> I["Cấp asset ID + ACL"]
    I --> J["Trả HTTPS asset URL theo chính sách"]
    J --> K["Gán img.src hoặc CSS class/property"]
```

Ưu điểm:

- Không đưa nội dung tùy ý vào CSS source.
- Tách tên gốc/metadata của upload khỏi đường dẫn và URL phục vụ.
- Có chỗ kiểm tra **MIME thật, byte size, pixel count, metadata và lỗi decoder**.
- Có thể dùng **origin/CDN riêng** cho nội dung upload để giảm tác động nếu file bị xử lý sai.
- Có thể thu hồi/xóa asset, kiểm tra owner và kiểm soát cache.
- Có thể chặn hoàn toàn `data:` ở URL do client cung cấp mà vẫn hỗ trợ upload ảnh.

### 10.1. Quyền truy cập và dữ liệu riêng tư

Ảnh người dùng không mặc nhiên public. Nếu ảnh chứa nội dung riêng hoặc nằm trong kho tài liệu nội bộ, server phải kiểm tra principal/tenant/ACL khi cấp và tải URL. Với signed URL, token có thể là **bearer capability** cần scope, thời hạn và kênh phân phối phù hợp.

**Một asset URL đã encode đúng không thay thế authorization.** Cũng không nên nhúng nội dung riêng vào `data:` URL trong HTML nếu không muốn người nhận HTML có thể đọc toàn bộ dữ liệu ảnh.

## 11. Python: tạo `data:image/png` từ PNG đáng tin

Nếu thực sự cần nhúng một **asset tĩnh do ứng dụng kiểm soát**, có thể dựng URL từ bytes thay vì ghép dữ liệu người dùng:

```python
import base64
from pathlib import Path

MAX_ICON_BYTES = 16 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

def trusted_png_to_data_url(asset_path: Path) -> str:
    # asset_path phải được chọn từ một allowlist assets thuộc deployment,
    # không phải đường dẫn do HTTP request tự tạo.
    payload = asset_path.read_bytes()

    if not payload.startswith(PNG_MAGIC):
        raise ValueError("Not a PNG asset")
    if not (0 < len(payload) <= MAX_ICON_BYTES):
        raise ValueError("Icon size outside policy")

    encoded = base64.b64encode(payload).decode("ascii")
    return "data:image/png;base64," + encoded
```

Đoạn ví dụ **chỉ dành cho file PNG đáng tin do deployment quản lý**. Kiểm tra magic bytes **không chứng minh** một upload không tin cậy là PNG an toàn hoặc file có kích thước pixel phù hợp. Nếu bytes đến từ user, phải decode/validate/re-encode bằng một pipeline ảnh được kiểm soát như mục tiếp theo.

### 11.1. Trường hợp input là upload không tin cậy

Một hướng xử lý bằng Python và Pillow (thư viện ngoài) có thể:

```python
from io import BytesIO
from PIL import Image, UnidentifiedImageError

MAX_INPUT_BYTES = 512 * 1024
MAX_PIXELS = 2_000_000
MAX_OUTPUT_BYTES = 512 * 1024

def reencode_upload_as_png(raw: object) -> bytes:
    if type(raw) is not bytes:
        raise ValueError("Image bytes required")
    if not (1 <= len(raw) <= MAX_INPUT_BYTES):
        raise ValueError("Image input exceeds budget")

    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"}:
                raise ValueError("Unsupported image type")

            width, height = image.size
            if width < 1 or height < 1 or width * height > MAX_PIXELS:
                raise ValueError("Image dimensions exceed budget")

            # Decode ảnh; chỉ giữ pixel và loại metadata không cần.
            converted = image.convert("RGBA")
            out = BytesIO()
            converted.save(out, format="PNG")
            png_bytes = out.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Invalid image") from exc

    if len(png_bytes) > MAX_OUTPUT_BYTES:
        raise ValueError("Encoded image exceeds budget")
    return png_bytes
```

Sau khi tái mã hóa, ứng dụng có thể **lưu `png_bytes` thành asset** và trả một URL nội bộ. Nếu tuyệt đối cần `data:` URL, ứng dụng có thể gọi `base64.b64encode(png_bytes)` và tự tạo **prefix `data:image/png;base64,` cố định**.

**Giới hạn quan trọng:** đây là đoạn minh họa, không phải một dịch vụ xử lý ảnh hoàn chỉnh. Cần đặt timeout, memory/CPU quota, số frame, concurrency, khả năng có ảnh nhiều frame/animation, giới hạn metadata/decoder và cập nhật thư viện. Pillow có cơ chế cảnh báo decompression bomb theo ngưỡng pixel, nhưng không thay thế kiểm tra tài nguyên ở tầng runner. Production có thể cần xử lý lỗi ảnh rút gọn, quản lý color mode, policy EXIF/ICC, kiểm tra pixel trước/sau decode và cô lập image decoder.

### 11.2. Tại sao không nên chỉ kiểm tra prefix?

Mẫu dễ sai:

```python
def looks_safe(raw_url: str) -> bool:
    return raw_url.startswith("data:image/png;base64,")
```

Một input có prefix trên vẫn có thể chứa:
- Payload Base64 sai định dạng.
- Bytes không phải PNG hoặc PNG lỗi.
- Dữ liệu cực lớn gây chi phí decode/parse.
- Hình ảnh có pixel count cao bất thường.
- Nội dung khiến bước chuyển mã/metadata xử lý ngoài mong đợi.
- Chuỗi không phù hợp khi được nối vào CSS source.

**Prefix chỉ kiểm tra một phần khai báo**, không thay thế xác nhận dữ liệu/chi phí và không cho quyền sử dụng URL ở mọi sink.

## 12. JavaScript/Node.js: khi cần parse `data:` URL từ bên ngoài

Nếu một API thực sự nhận một **`data:image/png;base64,...`** từ client, hãy coi nó như **một container bytes chưa tin cậy**, không như một link đã được cấp phép.

Ví dụ một validator bước đầu trong Node.js:

```javascript
const PNG_SIGNATURE = Buffer.from([
  0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a,
]);

const MAX_INPUT_BYTES = 256 * 1024;

function parseCandidatePngDataUrl(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected data URL string");
  }
  if (value.length > 400_000) {
    throw new TypeError("Data URL too long");
  }

  // Chính sách CỐ TÌNH hẹp: chỉ nhận PNG + Base64 canonical.
  const match = /^data:image\/png;base64,([A-Za-z0-9+/]+={0,2})$/.exec(value);
  if (!match) {
    throw new TypeError("Unsupported data URL syntax");
  }

  const encoded = match[1];
  const maxEncodedLength = 4 * Math.ceil(MAX_INPUT_BYTES / 3);
  if (encoded.length > maxEncodedLength) {
    throw new TypeError("Image payload too large");
  }

  const bytes = Buffer.from(encoded, "base64");
  if (
    bytes.length === 0 ||
    bytes.length > MAX_INPUT_BYTES ||
    bytes.toString("base64") !== encoded ||
    !bytes.subarray(0, 8).equals(PNG_SIGNATURE)
  ) {
    throw new TypeError("Invalid PNG candidate");
  }

  return bytes;
}
```

Đây chỉ là **bước lọc định dạng bề ngoài, kích thước và signature PNG**. Nó **không xác minh ảnh PNG hoàn chỉnh hoặc khả năng decode an toàn**; bytes phải đi tiếp tới pipeline decode/re-encode đáng tin cậy và có quota. Không trả lại nguyên URL client đã gửi để đặt ngay vào CSS hoặc HTML.

Một số điểm thiết kế:

- Regex cố ý yêu cầu **chính xác `data:image/png;base64,...`**, không nhận tham số MIME tùy ý.
- Dùng size limit **trước và sau** khi decode.
- Round-trip Base64 giúp từ chối dạng không canonical mà `Buffer.from` có thể xử lý khá rộng.
- Kiểm tra signature chỉ là sàng lọc; **không là chữ ký số hoặc bằng chứng file an toàn**.
- Một URL parse được bằng `new URL(value)` không phải bằng chứng MIME/bytes đáng tin.
- Sau khi kiểm tra, tốt hơn chuyển thành **storage asset** và cấp ID; không xem client-supplied data URL là kết quả cuối.

### 12.1. Không dùng `new URL` như một sanitizer

```javascript
const u = new URL("data:text/html,Hello");
console.log(u.protocol); // "data:"
```

`new URL` phân tích cú pháp URL; nó **không đánh giá nội dung an toàn hay không**. Nếu logic chỉ kiểm tra “parser không throw”, `data:text/html` vẫn có thể được chấp nhận dù nghiệp vụ chỉ muốn một HTTPS image URL.

Ngược lại, nếu chỉ cho upload ảnh bằng bytes, không cần chấp nhận URL đầu vào ở mọi trường hợp; thiết kế API theo **blob/file upload** có thể rõ ràng hơn.

## 13. Browser DOM: đặt ảnh an toàn mà không dựng HTML/CSS source từ user

Ví dụ sản phẩm trả một URL ảnh HTTPS do server tạo:

```javascript
const img = document.createElement("img");
img.alt = "Ảnh sản phẩm";
img.src = "/assets/products/IMG-42.webp";
document.querySelector("#product").appendChild(img);
```

Cách này không cần HTML string concatenation.

Nếu ảnh nền là một trong các asset cố định:

```javascript
const imageByTheme = new Map([
  ["plain", null],
  ["soft", "/assets/backgrounds/soft.webp"],
  ["contrast", "/assets/backgrounds/contrast.png"],
]);

function applyBackground(element, rawTheme) {
  if (!imageByTheme.has(rawTheme)) {
    throw new TypeError("Invalid theme");
  }

  const url = imageByTheme.get(rawTheme);
  element.style.backgroundImage = url
    ? 'url("' + url + '")'
    : "none";
}
```

Ở đây mọi URL đều là **hằng số trong code**, không có URL/CSS fragment của client. Nếu cần nhận URL từ backend, phải kiểm tra provenance và định dạng; nếu cần nhận URL từ người dùng, dùng chính sách theo sink như mục 9.

**DOM API không tự chặn scheme nguy hiểm.** Gán `img.src` hoặc `element.style.backgroundImage` bằng chuỗi chưa được xác minh không biến chuỗi ấy thành dữ liệu an toàn. DOM API chỉ giúp tránh một số lỗi **HTML source concatenation**.

## 14. HTML attribute `style` và sự nhập nhằng của nhiều parser

Một trang server-rendered có thể có:

```html
<div style="background-image: url('data:image/png;base64,...')">
  Nội dung
</div>
```

Nếu code lắp một chuỗi `style="..."` từ giá trị chưa tin cậy, phải đối mặt đồng thời với:
- HTML attribute quoting/escaping.
- CSS declaration syntax.
- CSS `url(...)` syntax.
- URL/data scheme semantics.
- Resource parser của ảnh/font/stylesheet.

**Không có một hàm `htmlEscape` chung giải quyết đủ năm lớp**. Với dữ liệu do người dùng điều khiển, ưu tiên để template chỉ render **class name allowlist** hoặc asset URL do server tạo; không cho user cung cấp raw CSS.

Ví dụ với template Jinja2:

```jinja2
{# class_name chỉ được chọn từ mapping trong code server. #}
<div class="{{ class_name }}">Nội dung</div>
```

Một class name được autoescape đúng vẫn không đủ nếu server cho raw input lựa chọn nhiều class tùy ý hoặc đưa CSS giá trị tự do. **Allowlist nghiệp vụ** giúp loại bỏ nhu cầu escape CSS grammar.

### 14.1. Vì sao `CSS.escape` không phù hợp cho raw URL?

`CSS.escape` giúp xây một **CSS identifier** an toàn (ví dụ tên class/ID trong selector). Nó không parse `data:`, không xác minh MIME, không giới hạn size, và không bảo đảm URL được đặt an toàn trong CSS `url(...)`.

Không dùng nó làm phương án thay thế cho:
- Asset ID allowlist.
- CSS property contract.
- URL scheme/type policy.
- Image decode/re-encode pipeline.
- CSP theo loại tài nguyên.

## 15. Khi CSS chứa URL tới mạng ngoài

Không phải mọi CSS URL đều là `data:`. Nếu attacker được phép sửa **toàn bộ CSS**, họ có thể tìm cách yêu cầu trình duyệt tải những tài nguyên ngoài qua `url(...)`, `@import` hoặc những vị trí hỗ trợ resource fetching.

Rủi ro có thể gồm:
- Tải tài nguyên ngoài chính sách, ảnh hưởng riêng tư.
- Tracking người xem qua các request.
- Gây nhiều request/ảnh hưởng hiệu năng.
- Trong một số cấu hình, lạm dụng selectors và resource loading để suy đoán dữ liệu có sẵn trong trang.

**Điểm quan trọng:** cho phép người dùng chọn một `data:image/png` đã được kiểm tra **khác** cho phép họ viết **toàn bộ CSS source**. Việc đánh giá nguy cơ phải đúng với quyền mà user thực sự có.

`data:` không tự thực hiện network fetch tới một origin ngoài cho payload chính, nhưng **nội dung/consumer hoặc những URL khác trong CSS** có thể có ngữ nghĩa riêng. Đừng dùng “không có network URL ở prefix” làm chứng minh tuyệt đối rằng mọi thứ trong chuỗi CSS/HTML đều an toàn.

## 16. Sự khác nhau giữa `data:`, `blob:` và HTTPS asset URL

| Loại URL | Nguồn dữ liệu | Ưu điểm | Điều cần kiểm soát |
| --- | --- | --- | --- |
| `data:` | Payload chứa ngay trong URL | Tự chứa, tiện cho asset rất nhỏ | MIME, payload, size, sink, CSP |
| `blob:` | Blob/object URL do môi trường tạo | Dùng cho dữ liệu nhị phân trong phiên | Quyền tạo, loại blob, vòng đời và revoke |
| HTTPS asset URL | File/resource trên server/CDN | Caching/ACL/revocation, dễ phân phối | Auth/ACL, host/origin policy, upload processing |
| HTTPS third-party URL | Tài nguyên ở máy chủ ngoài | Không cần lưu dữ liệu nội bộ | Destination policy, privacy, redirect, content trust |

**`blob:` không phải `data:`**, và cũng không phải scheme mặc định đáng tin. Một Blob có thể chứa HTML/SVG hoặc file nhị phân; rủi ro phụ thuộc sink, quyền tạo blob và origin semantics. Nếu nhu cầu là preview ảnh local, việc dùng `URL.createObjectURL(blob)` có thể phù hợp, nhưng phải kiểm tra loại file, giới hạn resource và gọi `URL.revokeObjectURL` khi không cần.

Với asset được sử dụng nhiều lần, một file HTTPS thường dễ cache, audit và thu hồi hơn một `data:` URL nhúng lặp trong CSS/HTML. Không mặc định “inline luôn nhanh hơn”.

## 17. Tác động hiệu năng và giới hạn tài nguyên

Một `data:` URL rất lớn có thể:
- Tăng kích thước HTML/CSS và thời gian truyền tải.
- Tăng chi phí parse, decode và cấp phát bộ nhớ.
- Gây duplication khi nhiều trang hoặc thành phần sử dụng lại cùng payload.
- Giảm hiệu quả cache độc lập so với asset URL.
- Tạo output/log/trace lớn bất thường nếu ứng dụng ghi nguyên URL.
- Tăng nguy cơ decoder bị quá tải khi kích thước pixel lớn hơn nhiều so với byte nén.

Cần phân biệt:

- **Giới hạn kích thước URL theo ký tự/byte.**
- **Giới hạn bytes giải mã.**
- **Giới hạn dimensions và tổng pixels.**
- **Giới hạn thời gian CPU, RAM, số job và output.**
- **Giới hạn số lượng tài nguyên nhúng trên một trang.**

Base64 thường có độ dài lớn hơn dữ liệu bytes gốc, vì thế cân nhắc kích thước payload trước khi quyết định inline. Không dùng một ngưỡng size quá lớn với mục tiêu “cho phép mọi data URL” nếu nghiệp vụ chỉ cần icon vài kilobyte.

### 17.1. Decode ở đâu?

Không nên đẩy toàn bộ việc xác minh sang browser nếu dữ liệu được upload rồi hiển thị cho nhiều người khác. Việc server kiểm tra/tái mã hóa giúp người nhận không cần trực tiếp xử lý mọi loại dữ liệu tùy ý mà attacker cung cấp. Tuy nhiên, image processing trên server cũng có bề mặt parser/DoS; cần bảo vệ bằng quota, cập nhật thư viện và cách ly phù hợp.

### 17.2. Log không nên chứa toàn bộ data URL

Một chuỗi `data:` có thể rất dài và chứa dữ liệu riêng tư. Thay vì log raw URL:

```text
bad:  background_url=data:image/png;base64,<hàng trăm KB dữ liệu>
good: asset_id=IMG-42, mime=image/png, bytes=12345, status=accepted
```

Với log bảo mật, ghi metadata đủ điều tra nhưng không làm lộ ảnh riêng hoặc tạo log-amplification. Không ghi full payload vào telemetry/tracing hay exception message.

## 18. Canonicalization: cùng nội dung có thể có nhiều biểu diễn

Những đầu vào khác nhau có thể giải mã ra cùng dữ liệu hoặc được parser hiểu theo những quy tắc tương tự:

- Scheme thường **không phân biệt chữ hoa/chữ thường** theo URL semantics, nhưng ứng dụng có thể cố ý chỉ nhận một dạng canonical.
- Media type và tham số có quy tắc so sánh riêng; không dùng kiểm tra chuỗi hời hợt để xác minh định dạng.
- Payload có thể dùng percent-encoding hoặc Base64.
- Base64 có các cách trình bày với/không padding trong một số parser; validator phải xác định **dạng được chấp nhận**.
- HTML entity parsing, CSS string parsing và URL decoding có thể xảy ra ở **nhiều lớp**.
- Một chuỗi được kiểm tra trước khi decode có thể đổi nghĩa sau lần decode tiếp theo.

**Không áp dụng “decode đến khi hết ký tự percent”** rồi xem là chuẩn hóa an toàn. Hãy xác định rõ một parser chịu trách nhiệm cho mỗi lớp, validate trên dữ liệu đã decode đúng hợp đồng, và sử dụng **kết quả đã kiểm tra** chứ không quay lại chuỗi raw.

### 18.1. Anti-pattern prefix-based policy

```javascript
// KHÔNG AN TOÀN: mọi data URL có prefix hợp dạng đều được tin.
function isImage(raw) {
  return raw.startsWith("data:image/");
}
```

Hàm trên:
- Có thể chấp nhận nhiều image subtypes mà ứng dụng không muốn.
- Không giới hạn payload hoặc xác minh bytes.
- Không xác minh ảnh có thực sự decode được.
- Không xác minh URL thích hợp khi đưa vào CSS source.
- Không kiểm soát việc tái sử dụng cùng URL trong iframe/link/document.

**Allowlist phải mô tả chính sách thực**, ví dụ PNG/JPEG/WebP đã đi qua image processing và được phục vụ bằng asset HTTPS, không chỉ chứa chuỗi `image/`.

## 19. CSS data URL và HTML XSS: không nên trộn hai vấn đề

Cần phân biệt các lỗi:

| Tình huống | Loại vấn đề chính | Phòng vệ |
| --- | --- | --- |
| User đưa raw string vào `style="..."` | CSS/HTML injection | Không nối source; class/asset allowlist |
| User cung cấp `data:text/html` cho iframe | HTML document injection | Không cho data HTML tùy ý; frame policy/sandbox |
| User cung cấp `data:text/javascript` cho script | Script loading/injection | Không cho user chọn script source; CSP |
| User cung cấp SVG ngoài cho CSS background | Image/XML parsing + sink semantics | Policy SVG/decoder, kiểm tra browser |
| User đưa URL HTTPS ngoài vào CSS | Resource loading/tracking | Origin/host policy, CSP |
| User nhúng ảnh dung lượng rất lớn | Availability/DoS | Size/pixel/CPU quota |
| User dùng URL ảnh của tenant khác | Authorization | ACL/owner kiểm tra server |
| Data URL chứa secret được hiển thị | Information disclosure | Không đưa secret vào output |
| User đưa dữ liệu HTML vào `innerHTML` | DOM XSS | `textContent`/DOM APIs hoặc sanitizer |
| Server fetch URL do user nhập | SSRF nếu đến đích không phép | Network/DNS/IP/redirect policy |

Kỹ thuật **URL encoding** giải quyết một kiểu ranh giới cú pháp, **CSP** giải quyết một tập resource policy, **authorization** giải quyết quyền truy cập và **image processing** giải quyết cấu trúc bytes. Không một trong số đó thay thế tất cả những lớp còn lại.

## 20. Kiểm thử: chứng minh `data:` chỉ được sử dụng ở đúng context

### 20.1. Ma trận thử nghiệm

| Đầu vào/tình huống | Đích hoặc ranh giới | Kết quả mong đợi |
| --- | --- | --- |
| PNG Base64 do build pipeline tạo | CSS image | Hiển thị đúng nếu policy cho phép |
| HTTPS asset URL nội bộ | CSS image | Hiển thị khi asset được phép |
| `data:text/plain,...` | Chỉ cho image/png | Từ chối |
| `data:text/html,...` | Link/iframe | Từ chối theo chính sách |
| `data:image/svg+xml,...` | Upload avatar | Từ chối nếu chỉ cho raster |
| `data:text/javascript,...` | Script URL | Không được cấp quyền |
| `data:image/png;base64,....` sai Base64 | Decoder | Từ chối |
| Prefix PNG đúng nhưng bytes sai | Image pipeline | Từ chối sau decode |
| Data URL quá dài | Boundary validation | Từ chối trước khi decode lớn |
| Ảnh nén nhỏ nhưng pixels cực lớn | Image decoder budget | Từ chối |
| Raw URL chứa dấu nháy/CSS delimiter | CSS source | Không thành CSS code |
| User nhập theme ngoài allowlist | CSS class selection | Từ chối |
| `img-src` cho phép data, `script-src` không cho | CSP | Chỉ ảnh phù hợp được nạp |
| Font data URL khi `font-src` không cho | CSP | Bị chặn theo directive |
| URL từ DB được render lại | Second-order flow | Kiểm tra lại tại sink |
| User A tham chiếu asset riêng của B | Authorization | Không đọc được |
| Data URL có dữ liệu nhạy cảm | Output/log | Không được phát hoặc ghi raw |
| `data:` làm redirect target | URL policy | Từ chối |
| SVG ở `img` vs iframe | Browser sink difference | Không suy kết quả một sink cho sink khác |
| Ảnh bị xóa/thu hồi | Asset lifecycle | Không còn truy cập theo chính sách |
| Browser/CSP nâng phiên bản | Regression | Chạy lại test resource loading |

### 20.2. Unit tests Node.js cho validator bước đầu

Với hàm `parseCandidatePngDataUrl` ở mục 12:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("rejects unsupported data URL content types", () => {
  const inputs = [
    "data:text/html,Hello",
    "data:image/svg+xml,%3Csvg%3E",
    "data:text/javascript,hello",
    "data:application/octet-stream;base64,AA==",
    "https://cdn.example.com/picture.png",
  ];
  for (const input of inputs) {
    assert.throws(() => parseCandidatePngDataUrl(input));
  }
});

test("rejects malformed base64", () => {
  assert.throws(() =>
    parseCandidatePngDataUrl("data:image/png;base64,not-base64!")
  );
});

test("rejects bytes that are not PNG", () => {
  const data = Buffer.from("not an image").toString("base64");
  assert.throws(() =>
    parseCandidatePngDataUrl("data:image/png;base64," + data)
  );
});

test("rejects oversized string before decoding", () => {
  assert.throws(() =>
    parseCandidatePngDataUrl("data:image/png;base64," + "A".repeat(400001))
  );
});
```

Những test này **không** chứng minh một PNG có signature hợp lệ là ảnh an toàn. Cần integration test image decoder/tái mã hóa và kiểm tra kích thước pixel, quota, storage ACL.

### 20.3. Test CSS class allowlist

Với `applyBannerTheme` ở mục 4:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("known theme becomes fixed class", () => {
  // DOM test environment được chuẩn bị bởi test runner.
  const el = document.createElement("div");
  applyBannerTheme(el, "brand");
  assert.equal(el.classList.contains("banner--brand"), true);
});

test("arbitrary CSS value is rejected", () => {
  const el = document.createElement("div");
  assert.throws(() => applyBannerTheme(el, "url(data:text/html,hello)"));
});
```

Đoạn unit test này cần **DOM test environment** (ví dụ browser runner) vì Node.js thuần không có global `document`. Bản thân cách chọn class không dùng URL/CSS source từ input, nên những ký tự đặc biệt không thể chuyển thành khai báo CSS qua nhánh này.

### 20.4. Integration tests với browser/CSP

Cần kiểm tra:

1. Một icon PNG được build sẵn dùng `data:image/png` thực sự hiển thị theo policy `img-src`/CSS của ứng dụng.
2. URL `data:text/html` không được phép xuất hiện ở `iframe[src]` hoặc `a[href]` khi chính sách không cho.
3. CSP chặn những loại resource không được cấp, không chỉ được khai báo trong header.
4. Khi user nhập raw CSS-like text, DOM thực tế **không xuất hiện style rule hoặc attribute ngoài ý định**.
5. Nếu cho phép SVG, test riêng **image context** và những document contexts được cho phép/không cho phép.
6. Không có secret hoặc nội dung riêng bị đưa thành Base64 trong HTML/CSS/network logs.
7. Kích thước HTML/CSS, thời gian render và memory không vượt ngưỡng.
8. Renderer email/PDF/WebView nếu được dùng có chính sách riêng; không mặc định nó giống Chrome.
9. Khi thay đổi browser, framework, sanitizer hoặc CSP, chạy regression tests.
10. Lưu ý output, log, trace và cache có thể chứa URL inline dù browser không cho resource load.

**Kiểm thử trong môi trường có quyền và dữ liệu giả**, không dùng tài liệu riêng hoặc secret thật làm payload kiểm tra. Xác minh quyền qua các đối tượng test khác tenant.

## 21. Second-order data URL injection: dữ liệu lưu rồi mới đưa vào CSS

Một chuỗi URL có thể đến từ bản ghi DB hoặc CMS:

```text
1. Tenant admin lưu avatar_url vào DB.
2. Backend trả avatar_url trong API.
3. Frontend gán avatar_url vào CSS background-image.
4. Một widget khác dùng lại avatar_url trong <a href>.
```

Nếu bước 1 chỉ kiểm tra “chuỗi bắt đầu bằng `data:image/`”, dữ liệu này có thể được tái sử dụng tại **sink khác có ngữ nghĩa khác**. Ngay cả khi hình ảnh đã được duyệt cho image context, dùng lại nguyên URL trong link/iframe không tự được cấp phép.

Chính sách tốt hơn:
- Lưu **asset ID và metadata đã kiểm tra**, không lưu raw URL làm “giấy phép dùng mọi nơi”.
- Khi frontend nhận dữ liệu, ràng buộc field với mục đích: `avatarAssetId` khác `externalWebsiteUrl`.
- Giao diện chỉ lấy URL từ endpoint/serializer dành riêng cho ảnh.
- Khi render HTML/CSS, dùng sink phù hợp và encoding đúng lớp.
- Kiểm tra lại quyền tài nguyên khi đọc/tải và khi chia sẻ.
- Không phát một URL có thể được tiêu thụ như document/script nếu chỉ muốn ảnh.

Đây là ví dụ **second-order injection**: input không gây lỗi ở nơi lưu, mà khi được một consumer khác giải mã hoặc xử lý như cú pháp.

## 22. Trường hợp cần giữ `data:` trong CSS: quy trình review

Nếu nhóm sản phẩm quyết định dùng inline PNG icon trong CSS, có thể đặt các điều kiện rõ ràng:

1. **Nguồn:** bytes chỉ từ thư mục asset do developer/build pipeline quản lý.
2. **Định dạng:** PNG được xác minh và không cho chuyển tùy ý sang SVG/HTML.
3. **Giới hạn:** chỉ icon nhỏ; có trần bytes và pixel.
4. **Serialization:** data URL do build script tạo với prefix cố định, không lấy từ request.
5. **CSS:** cấu trúc `url("...")` do developer viết; không nối raw CSS.
6. **CSP:** `img-src` chỉ mở `data:` nếu thực sự cần; không mở `script-src data:`.
7. **Không chứa secret:** asset là nội dung có thể công bố.
8. **Cache/hiệu năng:** cân nhắc số icon được inline và khả năng tái sử dụng.
9. **Testing:** browser thực sự hiển thị, no-executable-sink regressions và CSP hoạt động.
10. **Ownership:** nguồn icon hoặc bộ build không cho bên ít tin cậy thay thế.

Nếu nhu cầu không đáp ứng các điều kiện này, một **HTTPS asset URL nội bộ** hoặc CSS class allowlist thường là lựa chọn rõ ràng hơn.

## 23. Anti-patterns và cách thay thế

| Anti-pattern | Vì sao sai? | Thay bằng |
| --- | --- | --- |
| Chấp nhận mọi URL bắt đầu `data:` | Mở nhiều MIME/content types | Scheme policy theo sink, mặc định từ chối |
| Chấp nhận mọi `data:image/` | Có thể mở SVG hoặc loại ảnh ngoài policy | MIME allowlist và pipeline ảnh |
| Chỉ kiểm tra `data:image/png;base64,` | Không xác minh bytes/pixel/size | Decode/re-encode có quota |
| Coi Base64 là mã hóa secret | Dễ giải mã, vẫn lộ trong source/log | Không đưa secret vào URL |
| Ghép raw URL vào CSS `url(...)` | CSS parser vẫn diễn giải dữ liệu | Asset URL/class allowlist |
| Chỉ HTML-escape raw `style` | Không bảo vệ toàn bộ CSS grammar | Tránh raw style, dùng property/class |
| Dùng `CSS.escape` để sanitize URL | Escape identifier, không phải URL | Policy URL/asset riêng |
| Bật CSP `data:` ở mọi directive | Mở các sink không cần | Chỉ cho đúng loại tài nguyên |
| Cho user đặt `data:text/html` vào iframe | Document có thể có nội dung hoạt động | Không cho data HTML; frame policy |
| Cho user chọn script data URL | User được chọn mã chạy | Script source do deployment quản lý |
| Tin mọi SVG vì “nó là ảnh” | SVG có nhiều ngữ cảnh thực thi | Phân biệt image/document, sanitize hoặc rasterize |
| Dùng nguyên data URL trong DB cho mọi field | Consumer khác nhau có quyền khác nhau | Field chuyên biệt + asset ID |
| Chấp nhận ảnh rất lớn vì URL không có request mạng | Decode/parse vẫn tốn tài nguyên | Size/pixel/CPU/RAM quota |
| Tin URL đã encode nên có quyền xem | Encoding không phải authorization | ACL theo asset/tenant |
| Log nguyên data URL | Rò dữ liệu và làm phình log | Log metadata tối thiểu |

## 24. Tình huống vận dụng: avatar của người dùng trong dashboard

Một dashboard có chức năng cho người dùng thay avatar và chọn cách dùng avatar làm ảnh nền của thẻ cá nhân.

### 24.1. Thiết kế ban đầu có rủi ro

Frontend nhận:

```json
{
  "avatar": "data:image/svg+xml,<svg ...>",
  "theme": "custom"
}
```

rồi làm:

```javascript
card.style.backgroundImage =
  "url(" + response.avatar + ")";
```

Những vấn đề:
- Client chưa biết bytes ảnh đã được kiểm tra hay chưa.
- `avatar` là dữ liệu chưa tin, được lắp vào CSS `url(...)` source.
- Không có MIME/type policy, size/pixel budget hoặc quyền asset.
- Nếu nơi khác dùng lại `avatar` cho `iframe[src]` hoặc `a[href]`, ngữ cảnh tiêu thụ thay đổi.
- Có thể xảy ra log/data leakage nếu lưu nguyên Base64 trong analytics.
- Không thể dựa vào cấu hình `img-src data:` để coi mọi dữ liệu avatar là an toàn.

### 24.2. Thiết kế phù hợp hơn

Backend upload:

```text
POST /api/avatar
  -> xác thực user
  -> giới hạn upload bytes
  -> decode/re-encode PNG/WebP
  -> giới hạn pixels và metadata
  -> lưu asset với owner/tenant
  -> trả {"assetId":"IMG-42"}
```

Frontend nhận asset ID và URL chỉ từ hệ thống:

```javascript
function avatarUrl(assetId) {
  if (typeof assetId !== "string" ||
      !/^IMG-[0-9]{1,10}$/.test(assetId)) {
    throw new TypeError("Invalid asset ID");
  }

  // Endpoint /assets/... kiểm tra quyền nếu tài nguyên riêng tư.
  return "/assets/avatars/" + encodeURIComponent(assetId);
}

function renderAvatar(img, assetId) {
  img.src = avatarUrl(assetId);
  img.alt = "Avatar";
}
```

Với ảnh nền, có thể gán CSS property bằng URL **do code dựng**, không phải raw data URL:

```javascript
function renderAvatarBackground(card, assetId) {
  const approvedPath = avatarUrl(assetId);
  card.style.backgroundImage = 'url("' + approvedPath + '")';
}
```

Nếu avatar cần quyền truy cập, endpoint ảnh phải xác minh **principal/ACL hoặc capability**. Ví dụ `IMG-42` chỉ là định dạng ID giả định; **không vì ID đúng regex mà có quyền đọc ảnh**.

### 24.3. Nếu cần offline preview dưới dạng `data:`?

Có thể tạo một **preview local có thời hạn** từ bytes đã được client chọn. Điều đó vẫn là dữ liệu chưa tin trước khi server xử lý. Tránh lưu URL preview như một quyền sử dụng vĩnh viễn và tránh cho người dùng tự gửi data URL của người khác vào mọi sink.

Sau khi upload được xác minh, server cấp asset ID/URL ổn định. Phân biệt:
- Preview chưa được duyệt, chỉ dùng tạm trong phạm vi UI đã kiểm soát.
- Asset chính thức đã kiểm tra định dạng, quyền, size và storage.
- Link chia sẻ hoặc URL công khai cần chính sách riêng.

## 25. Câu hỏi tự đánh giá

1. `data:` URL khác URL HTTPS ở điểm nào về nơi chứa nội dung?
2. Vì sao `data:image/png;base64,...` chưa đủ để chứng minh một tệp là PNG hợp lệ?
3. Base64 có bảo vệ ảnh riêng tư hoặc API key không? Vì sao?
4. Cùng một SVG, vì sao dùng trong `<img>` và trong iframe có thể có ngữ nghĩa khác nhau?
5. Khi `data:` được đặt trong CSS `url(...)`, ít nhất những parser nào có thể tham gia?
6. Vì sao `CSS.escape` không phải bộ validate/sanitize data URL?
7. Nếu CSP cho `img-src data:` nhưng không cho `script-src data:`, khác biệt nào được tạo?
8. Nếu trang chỉ cần icon do developer cung cấp, tại sao CSS class hoặc HTTPS asset thường dễ kiểm soát hơn nhận raw URL?
9. Tại sao `data:text/html` không nên được chấp nhận cho link ngoài dù HTML attribute đã escape?
10. Một data URL có ảnh nén rất nhỏ nhưng kích thước pixel rất lớn có thể gây rủi ro gì?
11. Vì sao lưu raw data URL trong DB rồi dùng lại ở widget khác có thể tạo second-order injection?
12. Tại sao file có đúng media type vẫn phải qua decoder và giới hạn tài nguyên?
13. Khi một data URL được đưa vào log, Base64 có ngăn lộ dữ liệu không?
14. Với avatar thuộc tenant khác, URL encoding hay CSP có thể thay thế ACL không?
15. `blob:` khác `data:` và HTTPS asset URL như thế nào về lifecycle và quyền sử dụng?

## 26. Checklist code review

Khi thấy một trường hoặc đường code dùng `data:` scheme, hãy kiểm tra:

1. **Nguồn:** developer asset, upload, request, CMS, DB, email, LLM output hay webhook?
2. **Sink:** CSS image, `img[src]`, font, link, iframe, script, stylesheet hay backend fetch?
3. **Có thật cần `data:` không?** Dùng asset URL hoặc CSS class được không?
4. **Scheme policy:** chỉ cho scheme cần thiết, không chấp nhận URL chỉ vì parse thành công?
5. **MIME:** có allowlist loại nội dung và loại bỏ SVG/HTML/script khi không cần?
6. **Payload:** có giới hạn trước/sau Base64 decode và validate bytes?
7. **Decoder:** có kiểm tra kích thước pixel, khả năng xử lý file lỗi, tái mã hóa?
8. **CSS:** có nối raw input thành `url(...)` hoặc style source không?
9. **HTML:** có attribute escaping và tránh `innerHTML` không?
10. **CSS escape:** có nhầm `CSS.escape` hoặc HTML escape là URL sanitizer không?
11. **CSP:** `data:` chỉ nằm trong directive cần thiết, đặc biệt không mở script source?
12. **Browser:** có test các sink khác nhau và giới hạn navigation/document không?
13. **SVG:** có phân biệt image mode với document mode và renderer khác browser không?
14. **Network:** có URL outside/host fetch hoặc resource loader cần chính sách riêng không?
15. **Authorization:** user được quyền dùng/đọc asset, đúng tenant và thời hạn không?
16. **Secrets:** payload có chứa thông tin riêng được đưa vào HTML/CSS/log/email không?
17. **Storage:** có dùng asset ID và filename nội bộ thay raw data URL khi phù hợp không?
18. **Resource bounds:** byte, pixel, CPU, RAM, output, concurrency có hạn mức không?
19. **Second-order:** URL lấy từ DB/cache/queue có được kiểm tra lại ở consumer không?
20. **Testing:** có unit tests validator và browser integration/CSP regression tests không?
21. **Lifecycle:** quyền, thu hồi, xóa asset hoặc revoke blob URL có được quản lý không?
22. **Production parity:** browser, PDF/email renderer, CSP, sanitizer và decoder đã được kiểm tra trên phiên bản thật chưa?

Mục tiêu code review không chỉ hỏi **“URL có bắt đầu bằng `data:image/` không?”** mà phải xác định **ai đã tạo payload, nó là dữ liệu gì, được xử lý ở sink nào và ai được phép xem kết quả**.

## 27. Tổng kết

**`data:` scheme** cho phép nhúng payload trực tiếp trong URL. Trong CSS, nó thường xuất hiện ở `background-image: url("data:image/...")` hoặc `@font-face`, có thể hữu ích cho asset nhỏ do developer kiểm soát. Nhưng cùng scheme cũng có thể mang HTML, SVG, JavaScript hoặc dữ liệu nhị phân; **rủi ro thay đổi theo media type và ngữ cảnh tiêu thụ**.

Không có một hàm escape duy nhất bảo vệ đầy đủ. **URL encoding** giữ cấu trúc URL; **HTML/CSS escaping** giữ đúng cú pháp ở lớp bao ngoài; **validation** xác định scheme/MIME/nguồn được phép; **CSP** giới hạn resource sinks; **authorization** quyết định ai được xem và sử dụng dữ liệu; **quota/decoder** giới hạn lỗi và DoS.

Thiết kế ưu tiên **không nhận raw `data:` URL từ người dùng để đưa thẳng vào CSS/HTML**. Với ảnh upload, hãy decode, xác minh, tái mã hóa và phục vụ qua **asset ID/HTTPS URL do server quản lý**. Chỉ dùng data URL inline khi có nhu cầu được định nghĩa rõ, nguồn tin cậy và giới hạn byte/type/sink tương ứng.

Câu hỏi quan trọng nhất: **“Chuỗi `data:` này chỉ là một ảnh được kiểm soát trong CSS image context, hay chúng ta đang trao cho dữ liệu không tin cậy khả năng quyết định nội dung và cách browser sẽ diễn giải tài nguyên?”**
