# Sanitize bằng thư viện duy trì và cấu hình allowlist

## Mục tiêu

Khi sản phẩm cho phép người dùng gửi nội dung giàu định dạng như bình luận có liên kết, bài viết hoặc mô tả sản phẩm, chỉ output-encode toàn bộ nội dung sẽ khiến các thẻ định dạng hiển thị thành văn bản. Nếu ứng dụng đưa HTML thô vào trình duyệt để giữ định dạng, nội dung đó có thể chứa script, event handler, URL nguy hiểm hoặc cấu trúc HTML được trình duyệt diễn giải theo cách không mong muốn.

HTML sanitization giải quyết trường hợp cần chấp nhận một tập con HTML: phân tích nội dung bằng parser HTML và loại bỏ hoặc biến đổi các thành phần nằm ngoài chính sách. Cần dùng thư viện sanitizer được duy trì, cập nhật và cấu hình allowlist rõ ràng. Một bộ lọc tự viết bằng regex hoặc danh sách cấm ngắn thường bỏ sót cú pháp HTML phức tạp và các cách biểu diễn khác nhau.

Sau bài học này, bạn có thể:

- Xác định khi nào cần HTML sanitization và khi nào chỉ cần hiển thị văn bản đã encode.
- Chọn thư viện sanitizer phù hợp với runtime và duy trì phiên bản cập nhật.
- Thiết kế allowlist cho thẻ, thuộc tính, URL scheme và các tính năng được phép.
- Xử lý an toàn liên kết, hình ảnh, SVG, CSS và nội dung nhúng.
- Đặt sanitizer đúng vị trí trong luồng dữ liệu, tránh sửa đổi HTML sau sanitization.
- Kiểm thử cấu hình bằng các trường hợp XSS và cập nhật chính sách có kiểm soát.

## 1. Sanitization khác output encoding như thế nào?

Hai kỹ thuật có mục tiêu khác nhau:

- **Output encoding** giữ toàn bộ nội dung ở dạng văn bản. Các ký tự có ý nghĩa cú pháp HTML được biểu diễn thành dạng hiển thị, vì vậy trình duyệt không tạo thẻ từ chúng.
- **HTML sanitization** cho phép một tập con HTML có cấu trúc, đồng thời loại bỏ các thẻ, thuộc tính hoặc URL không được chính sách chấp nhận.

Ví dụ, nếu người dùng nhập câu `Xin chào <strong>bạn</strong>` và sản phẩm chỉ cần hiển thị văn bản, hãy dùng template auto-escape hoặc `textContent`. Nếu sản phẩm cần giữ chữ đậm, có thể dùng sanitizer cho phép thẻ `strong` và đưa kết quả đã sanitize vào một HTML sink được kiểm soát.

| Nhu cầu | Cách xử lý phù hợp |
| --- | --- |
| Hiển thị tên, tiêu đề, thông báo hoặc văn bản thuần | Output encoding / `textContent` |
| Cho phép một số định dạng như đoạn văn, danh sách, chữ đậm và liên kết | HTML sanitizer với allowlist |
| Cho phép người dùng gửi JavaScript hoặc HTML tùy ý | Không cho phép trong nội dung thông thường; cần môi trường thực thi cách ly riêng nếu có yêu cầu đặc biệt |
| Dùng dữ liệu trong SQL, JavaScript, CSS hoặc shell | Dùng biện pháp dành riêng cho sink đó; HTML sanitizer không áp dụng được |

Không dùng sanitizer để thay thế validation, authorization hoặc output encoding ở các ngữ cảnh khác. HTML đã sanitize vẫn cần được xử lý đúng nếu sau này được đưa vào thuộc tính HTML, JavaScript, CSS, URL hoặc SQL.

## 2. Vì sao phải dùng thư viện sanitizer được duy trì

HTML không phải một định dạng văn bản đơn giản. Trình duyệt có quy tắc phân tích và tự sửa cấu trúc khi gặp markup thiếu, lồng sai hoặc không chuẩn. Có nhiều cách biểu diễn cùng một cấu trúc, thuộc tính có thể không phân biệt chữ hoa/chữ thường, entity có thể mã hóa ký tự và parser có thể chuyển đổi markup lỗi thành cây DOM khác với dự đoán của bộ lọc chuỗi.

Một bộ lọc regex như “xóa mọi đoạn bắt đầu bằng `<script>`” có thể bỏ sót:

- Thẻ hoặc thuộc tính sự kiện được viết với kiểu chữ khác.
- Event handler trên các phần tử khác ngoài `script`.
- URL có scheme nguy hiểm hoặc dạng biểu diễn được mã hóa.
- Markup lỗi khiến trình duyệt tái cấu trúc cây HTML.
- SVG, MathML, namespace và các phần tử nhúng có quy tắc riêng.
- Các tổ hợp thuộc tính và cú pháp mà bộ lọc không dự kiến.

Thư viện sanitizer chuyên dụng dùng parser HTML để hiểu cấu trúc, sau đó áp dụng chính sách trên cây đã phân tích. Thư viện được duy trì còn có thể cập nhật để xử lý lỗi bảo mật mới và thay đổi hành vi parser của trình duyệt.

Khi chọn thư viện, hãy đánh giá:

1. Có được duy trì tích cực, có lịch sử phát hành và quy trình xử lý lỗ hổng rõ ràng không?
2. Có hỗ trợ runtime và phiên bản framework của ứng dụng không?
3. Có dùng parser HTML phù hợp và xử lý markup lỗi theo cách an toàn không?
4. Có allowlist cho thẻ, thuộc tính, URL scheme và cấu trúc cần hỗ trợ không?
5. Có tài liệu về SVG, MathML, CSS, custom element và nội dung nhúng không?
6. Có kiểm thử bảo mật, thông báo advisory và quy trình nâng cấp không?

Ví dụ thư viện thường được dùng trong các hệ sinh thái gồm DOMPurify cho JavaScript/DOM và OWASP Java HTML Sanitizer cho Java. Đây là ví dụ để định hướng lựa chọn, không phải khẳng định rằng mọi phiên bản hoặc mọi cấu hình đều an toàn. Hãy kiểm tra trạng thái bảo trì, advisory, phiên bản runtime và tài liệu chính thức tại thời điểm triển khai.

Không tự viết một sanitizer thay thế thư viện chỉ để xử lý vài payload đã biết. Nếu nền tảng không có thư viện phù hợp, hãy dùng parser HTML có khả năng bảo mật và xây dựng policy có kiểm thử chuyên biệt; việc đó cần được xem là một thành phần bảo mật cần duy trì lâu dài.

## 3. Thiết kế allowlist theo nhu cầu sản phẩm

Allowlist định nghĩa chính xác những gì được phép. Bắt đầu từ chức năng nhỏ nhất mà sản phẩm cần, sau đó chỉ mở rộng khi có yêu cầu cụ thể. Đừng cho phép toàn bộ HTML rồi cố loại bỏ một vài thẻ nguy hiểm.

### 3.1. Allowlist thẻ

Một chính sách cho bình luận có định dạng cơ bản có thể cho phép:

- Đoạn văn: `p`, `br`.
- Nhấn mạnh: `strong`, `em`.
- Danh sách: `ul`, `ol`, `li`.
- Trích dẫn: `blockquote`.
- Nội dung mã: `code`, `pre`.
- Liên kết: `a`.

Các thẻ như `script`, `style`, `iframe`, `object`, `embed`, `form`, `base`, `meta` và các thẻ có thể tải hoặc nhúng nội dung chủ động nên bị loại bỏ nếu chức năng không yêu cầu. Với `svg` và `math`, cần policy riêng vì chúng có tập cú pháp, thuộc tính và khả năng tham chiếu tài nguyên phức tạp. Cách an toàn cho rich text thông thường là không cho phép chúng.

Không cho phép một thẻ chỉ vì tên của nó có vẻ vô hại. Hãy xem xét các thuộc tính, nội dung con và cách trình duyệt xử lý phần tử trong ngữ cảnh thực tế.

### 3.2. Allowlist thuộc tính

Chỉ cho phép các thuộc tính cần thiết trên từng thẻ. Ví dụ:

| Thẻ | Thuộc tính có thể cho phép | Thuộc tính nên loại bỏ trong rich text thông thường |
| --- | --- | --- |
| `a` | `href`, `title` | `onclick`, `onfocus`, `style`, `target` nếu không cần |
| `img` | `src`, `alt`, `width`, `height` nếu có policy ảnh riêng | Event handler, `srcset` chưa được kiểm tra, `style` tùy ý |
| `p`, `strong`, `em`, `li` | Thường không cần thuộc tính | Thuộc tính sự kiện và thuộc tính không có use case |

Thuộc tính bắt đầu bằng `on` thường là event handler và không nên được cho phép. Không cho phép `style` tùy ý trong một policy rich text cơ bản; CSS có ngôn ngữ và rủi ro riêng. Tắt các data attribute nếu sản phẩm không cần chúng, vì ứng dụng hoặc thư viện phía client có thể diễn giải `data-*` thành hành vi.

Allowlist thuộc tính nên gắn với từng thẻ thay vì chỉ một danh sách toàn cục. Ví dụ `href` chỉ có ý nghĩa trên liên kết; cho phép thuộc tính này ở mọi phần tử là không cần thiết.

### 3.3. Allowlist URL scheme và đích đến

Một liên kết có thể không chứa HTML injection nhưng vẫn dẫn người dùng tới scheme nguy hiểm hoặc một đích ngoài chính sách. Sanitizer cần có quy tắc URL phù hợp, thường chỉ cho phép `https:` và có thể `http:`, `mailto:` hoặc `tel:` khi sản phẩm cần.

Không cho phép tùy ý `javascript:`, `data:`, `file:` hoặc custom scheme trong liên kết rich text thông thường. Với ảnh, nếu cần hỗ trợ `data:` thì phải có policy riêng theo MIME type, kích thước và bộ giải mã; không dùng chung allowlist cho `href` và `img src`.

Nếu chỉ cho phép liên kết ngoài tới một số domain, kiểm tra hostname bằng URL parser và allowlist chính xác. Không dùng phép tìm chuỗi con như `contains("trusted.example")`. Cần xem xét URL tương đối, protocol-relative URL, IDN, userinfo và redirect theo policy sản phẩm.

### 3.4. Giới hạn cấu trúc và tài nguyên

Sanitization cũng là một bước xử lý dữ liệu. Hãy giới hạn kích thước đầu vào, số nút, độ sâu, số thuộc tính và thời gian parse theo khả năng thư viện. Một tài liệu rất lớn hoặc lồng sâu có thể gây tiêu thụ CPU/bộ nhớ trước khi được làm sạch.

Nếu nội dung chứa hình ảnh, giới hạn số lượng, kích thước, định dạng và dung lượng tải xuống. Không để sanitizer HTML trở thành cơ chế tải hoặc giải mã tệp tùy ý.

## 4. Ví dụ cấu hình DOMPurify với allowlist

Ví dụ sau minh họa một policy rich text cơ bản trong ứng dụng JavaScript. Tập thẻ và thuộc tính được giới hạn theo chức năng; URL được xử lý theo quy tắc URI an toàn của thư viện và policy sản phẩm cần được kiểm thử thêm nếu yêu cầu host/scheme chặt hơn.

```javascript
import DOMPurify from "dompurify";

const richTextPolicy = {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  FORBID_TAGS: [
    "script", "style", "iframe", "object", "embed",
    "form", "base", "svg", "math"
  ],
  FORBID_ATTR: ["style"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
};

const cleanHtml = DOMPurify.sanitize(untrustedHtml, richTextPolicy);
```

Đây là cấu hình minh họa, không phải cấu hình dùng chung cho mọi ứng dụng. Cần kiểm tra phiên bản DOMPurify đang dùng, môi trường browser/server, mặc định URL scheme và các hook hoặc tùy chọn bổ sung theo tài liệu chính thức. Nếu policy yêu cầu chỉ cho `https:` và `mailto:`, hãy cấu hình và kiểm thử quy tắc URL tương ứng của thư viện; không thêm một regex tự viết sau sanitization để thay thế URL policy.

Không dùng `USE_PROFILES` cùng lúc với `ALLOWED_TAGS` nếu thư viện quy định một tùy chọn profile sẽ ghi đè danh sách thẻ tùy chỉnh. Hãy đọc tài liệu đúng phiên bản để hiểu thứ tự ưu tiên cấu hình.

Sau sanitization, chỉ đưa `cleanHtml` vào sink HTML được thiết kế cho nội dung rich text. Không dùng kết quả này trong JavaScript, CSS, thuộc tính HTML hoặc SQL. Nếu chỉ cần hiển thị văn bản, không cần sanitizer; dùng `textContent` hoặc auto-escape.

## 5. Ví dụ policy phía Java

Trong ứng dụng Java, OWASP Java HTML Sanitizer cung cấp API xây dựng policy theo allowlist. Ví dụ khái quát:

```java
PolicyFactory policy = new HtmlPolicyBuilder()
    .allowElements(
        "p", "br", "strong", "em",
        "ul", "ol", "li", "blockquote", "code", "pre", "a"
    )
    .allowAttributes("href", "title").onElements("a")
    .allowUrlProtocols("https", "mailto")
    .requireRelNofollowOnLinks()
    .toFactory();

String cleanHtml = policy.sanitize(untrustedHtml);
```

Ví dụ thể hiện cách giới hạn thẻ, thuộc tính và scheme URL theo API của thư viện. Hãy xác nhận tên method và hành vi theo phiên bản dependency cụ thể, đồng thời thêm các giới hạn đầu vào và kiểm thử phù hợp với ứng dụng. Nếu sản phẩm cần `http`, `tel` hoặc domain allowlist riêng, điều chỉnh policy có chủ đích.

Không tự thêm `target="_blank"` vào mọi liên kết nếu không cần. Nếu có liên kết mở tab mới, bảo đảm quan hệ `rel` phù hợp như `noopener noreferrer`; sanitizer hoặc bước tạo liên kết phải thực thi chính sách đó nhất quán.

## 6. Đặt sanitizer đúng vị trí trong vòng đời dữ liệu

Một nội dung rich text có thể được nhập, lưu, chỉnh sửa, hiển thị trong nhiều trang và xuất qua nhiều định dạng. Hãy xác định rõ dạng dữ liệu gốc, policy áp dụng và nơi thực hiện sanitization.

### 6.1. Sanitization lúc ghi

Ứng dụng có thể sanitize ngay khi nhận nội dung trước khi lưu. Cách này giúp database giữ HTML theo policy tại thời điểm ghi và giảm nguy cơ một nơi hiển thị quên sanitizer. Tuy nhiên, khi policy thay đổi hoặc thư viện được cập nhật, nội dung cũ có thể cần được xử lý lại.

Nếu lưu kết quả đã sanitize, hãy ghi nhận phiên bản policy hoặc phiên bản sanitizer đã áp dụng để có thể đánh giá và tái xử lý. Không coi dữ liệu đã sanitize từ nhiều năm trước là luôn an toàn với mọi trình duyệt hoặc mọi sink.

### 6.2. Sanitization lúc đọc/hiển thị

Ứng dụng có thể lưu nội dung gốc và sanitize theo policy của nơi hiển thị. Cách này linh hoạt khi cùng dữ liệu được xuất ra nhiều ngữ cảnh, nhưng mọi đường render phải dùng sanitizer trước khi chèn HTML. Cần tránh một endpoint hoặc trang quản trị vô tình hiển thị nội dung gốc bằng raw HTML.

### 6.3. Kết hợp hai thời điểm

Với nội dung quan trọng, có thể kiểm tra/giới hạn đầu vào lúc ghi và sanitize lại trước khi đưa vào HTML sink. Hãy tránh chạy nhiều bộ sanitizer khác nhau với policy không nhất quán. Chọn một policy có phiên bản, dùng thư viện được duy trì và có quy trình tái xử lý dữ liệu cũ.

Không ghi đè dữ liệu gốc nếu sản phẩm cần khả năng khôi phục hoặc thay đổi policy. Có thể lưu nội dung gốc cùng bản đã sanitize, nhưng phải bảo vệ quyền truy cập bản gốc và không bao giờ đưa nó trực tiếp vào HTML sink.

## 7. Không sửa đổi HTML sau khi sanitize

Một lỗi quan trọng là sanitize xong rồi tiếp tục nối chuỗi, thêm thuộc tính hoặc sửa DOM bằng dữ liệu không tin cậy. Thao tác sau sanitizer có thể đưa lại nội dung nguy hiểm mà policy vừa loại bỏ.

Ví dụ không an toàn:

```javascript
const clean = DOMPurify.sanitize(untrustedHtml, richTextPolicy);
container.innerHTML = clean + "<a href='" + request.nextUrl + "'>Tiếp tục</a>";
```

Phần `nextUrl` được nối sau sanitization và không nằm trong policy. Cách an toàn hơn là tách các node:

```javascript
const clean = DOMPurify.sanitize(untrustedHtml, richTextPolicy);
container.innerHTML = clean;

const link = document.createElement("a");
link.href = validateAllowedUrl(request.nextUrl);
link.textContent = "Tiếp tục";
container.append(link);
```

Trong ví dụ này, HTML rich text đã được sanitize theo policy; liên kết mới được tạo bằng DOM API sau khi URL được kiểm tra. Nội dung hiển thị được đặt bằng `textContent`. Không sửa kết quả sanitize bằng regex hoặc nối dữ liệu không tin cậy vào chuỗi HTML sau đó.

Nếu ứng dụng dùng hook của sanitizer để thay đổi node hoặc thuộc tính, hook phải là một phần của policy được rà soát và kiểm thử. Tránh hook tổng quát thêm thuộc tính hoặc cho phép scheme dựa trên chuỗi chưa parse.

## 8. Những nội dung cần policy riêng

### 8.1. Liên kết

Liên kết thường cần `href` và đôi khi `title`. Cho phép scheme theo chức năng; từ chối `javascript:`, `data:` và scheme không cần. Nếu cho phép liên kết ngoài, có thể thêm hiển thị hostname, `rel` phù hợp và cảnh báo khi điều hướng ra ngoài. URL cần được parse theo thư viện chuẩn; HTML attribute encoding vẫn cần thiết ở sink.

### 8.2. Hình ảnh

Nếu cho phép `img`, chỉ cho phép các thuộc tính cần thiết như `src`, `alt`, `width` và `height`; giới hạn scheme và host. Có thể chỉ cho phép ảnh cùng origin hoặc qua dịch vụ proxy ảnh có kiểm tra. Xác minh MIME type và nội dung thực tế ở pipeline upload. Không dựa riêng vào phần mở rộng hoặc `Content-Type` do client gửi.

Không cho phép SVG tùy ý trong policy ảnh cơ bản. SVG là tài liệu XML có khả năng chứa cấu trúc và tham chiếu tài nguyên phức tạp. Nếu cần hỗ trợ SVG, dùng pipeline chuyên biệt có sanitizer phù hợp, loại bỏ tính năng không cần và cân nhắc chuyển sang raster.

### 8.3. CSS và thuộc tính `style`

Không cho phép thuộc tính `style` hoặc thẻ `style` trong policy rich text thông thường. CSS injection có thể thay đổi giao diện, che nội dung hoặc tải tài nguyên. Nếu tính năng cần định dạng màu/kích thước, dùng class cố định hoặc giá trị có kiểu đã kiểm tra. Nếu thực sự cần CSS tùy chỉnh, dùng parser/sanitizer CSS riêng và cách ly nội dung.

### 8.4. SVG, MathML, iframe và nội dung nhúng

SVG, MathML, iframe, object và embed có bề mặt xử lý rộng hơn rich text cơ bản. Không thêm chúng vào allowlist chỉ vì người dùng yêu cầu một biểu tượng hoặc video. Hãy dùng component ứng dụng được kiểm soát, dịch vụ media hoặc iframe có sandbox và allowlist origin khi phù hợp.

### 8.5. Custom element và data attribute

Custom element và `data-*` có thể được JavaScript phía client diễn giải thành hành vi. Nếu một thư viện UI đọc data attribute để kích hoạt plugin hoặc thao tác, việc cho phép các thuộc tính đó trong HTML người dùng có thể mở đường gọi chức năng ngoài dự kiến. Tắt chúng trừ khi use case đã được phân tích và giới hạn rõ ràng.

## 9. Sanitization không thay thế các lớp bảo vệ khác

| Biện pháp | Vai trò | Ví dụ |
| --- | --- | --- |
| Input validation | Kiểm tra kiểu, độ dài và quy tắc nghiệp vụ | Giới hạn nội dung rich text 20 KB |
| Canonicalization | Chuẩn hóa biểu diễn trước khi kiểm tra | Chuẩn hóa Unicode theo policy |
| HTML sanitization | Giữ lại tập con HTML có cấu trúc được phép | Cho phép `p`, `strong`, `a` và `href` an toàn |
| Output encoding | Hiển thị dữ liệu như văn bản trong context đích | Dùng `textContent` cho tên người dùng |
| URL validation | Kiểm tra scheme, host và đích đến | Chỉ cho phép HTTPS tới domain được duyệt |
| CSP | Hạn chế nguồn và cách nội dung chủ động được tải/thực thi | `script-src` với nonce hoặc hash |
| Authorization | Kiểm soát ai được tạo, sửa và xem nội dung | Kiểm tra quyền đối với bài viết và tenant |

Sanitizer chỉ xử lý HTML theo policy. Nó không xác nhận người dùng có quyền đăng nội dung, không ngăn SQL injection trong truy vấn tìm kiếm, không bảo vệ URL redirect và không thay thế CSP. Nếu nội dung sau sanitize được đưa vào JavaScript hoặc CSS, vẫn cần biện pháp riêng cho sink đó.

## 10. Kiểm thử allowlist và thư viện sanitizer

Kiểm thử cần xác nhận cả nội dung được giữ lại và nội dung bị loại bỏ. Đừng chỉ kiểm tra rằng một payload cụ thể đã biến mất; hãy kiểm tra cấu trúc DOM sau sanitization và hành vi của trình duyệt.

| Nhóm kiểm thử | Nội dung thử | Kết quả mong đợi |
| --- | --- | --- |
| Thẻ được phép | `p`, `strong`, `em`, `ul`, `li`, `a` | Định dạng cần thiết được giữ lại |
| Thẻ bị cấm | `script`, `iframe`, `object`, `embed`, `form`, `style` | Bị loại bỏ hoặc xử lý theo policy |
| Event handler | `onclick`, `onerror`, `onload` | Thuộc tính không được giữ lại |
| URL scheme | `https:`, `mailto:`, `javascript:`, `data:`, `file:` | Chỉ scheme được policy cho phép tồn tại |
| Markup lỗi | Thẻ lồng sai, thiếu dấu đóng, entity và comment | Kết quả parse/sanitize vẫn tuân theo policy |
| SVG/MathML | Phần tử và thuộc tính đặc thù | Bị từ chối nếu policy không hỗ trợ |
| CSS | `style`, `url()`, `@import` | Không tồn tại nếu CSS không nằm trong allowlist |
| Data attribute | `data-*` có thể kích hoạt plugin | Bị loại bỏ khi không có use case |
| Mutation sau sanitize | Nối chuỗi hoặc thêm node sau sanitization | Kiểm thử phát hiện đường đưa lại dữ liệu không tin cậy |
| Regression | Bộ mẫu XSS đã biết và lỗi thư viện đã khắc phục | Không tái xuất hiện khi nâng cấp |

Hãy kiểm thử ở cả server và browser nếu sanitizer có thể chạy trong nhiều môi trường. DOM implementation phía server có thể khác browser; cần dùng cấu hình được thư viện hỗ trợ chính thức và kiểm thử kết quả trên trình duyệt thực tế. Nếu sanitizer cập nhật, chạy lại regression suite trước khi phát hành.

## 11. Quản lý phiên bản và cấu hình

Sanitizer là thành phần bảo mật, vì vậy cần được quản lý như dependency quan trọng:

- Pin phiên bản trong lockfile hoặc dependency management của dự án.
- Theo dõi advisory và bản vá của thư viện cùng parser DOM/HTML phụ thuộc.
- Nâng cấp kịp thời khi có bản sửa lỗi; không giữ phiên bản cũ chỉ vì policy hiện tại đang hoạt động.
- Lưu policy ở một nơi có kiểm soát, review thay đổi allowlist như thay đổi bảo mật.
- Viết test cho thẻ, thuộc tính, URL scheme và các tính năng đã cho phép.
- Ghi nhận phiên bản sanitizer/policy nếu nội dung đã sanitize được lưu lâu dài.
- Có kế hoạch tái sanitize dữ liệu cũ khi thay đổi policy hoặc phát hiện lỗ hổng.

Không sao chép cấu hình allowlist từ một ứng dụng khác mà không đánh giá nhu cầu. Mỗi thẻ và thuộc tính được thêm vào làm tăng bề mặt xử lý; thay đổi nhỏ như cho phép `style`, `target`, `srcset` hoặc SVG có thể làm thay đổi đáng kể rủi ro.

## 12. Ví dụ luồng rich text an toàn

Giả sử một hệ thống cho phép người dùng viết mô tả sản phẩm có đoạn văn, chữ đậm, danh sách và liên kết. Luồng xử lý có thể là:

```text
1. Nhận nội dung và xác thực người dùng có quyền sửa sản phẩm.
2. Giới hạn kích thước và kiểu dữ liệu đầu vào.
3. Sanitize bằng thư viện HTML được duy trì với allowlist của mô tả sản phẩm.
4. Kiểm tra policy URL cho liên kết và tài nguyên nếu có.
5. Lưu nội dung gốc và/hoặc bản sanitize theo chính sách lưu trữ đã chọn.
6. Khi render, dùng đúng bản sanitize cho HTML rich text.
7. Với các trường khác như tên sản phẩm hoặc tên người bán, dùng template auto-escape.
8. Không sửa HTML sau sanitization bằng cách nối chuỗi không tin cậy.
```

Tách trường rich text khỏi các trường văn bản thuần giúp code review dễ nhận diện nơi nào được phép đưa HTML đã sanitize vào sink. Không đánh dấu toàn bộ object sản phẩm là “HTML an toàn”; chỉ trường cụ thể và bản nội dung theo policy mới được dùng ở vị trí đó.

## 13. Danh sách rà soát khi triển khai

- Sản phẩm có thật sự cần HTML rich text hay chỉ cần văn bản thuần?
- Thư viện sanitizer có được duy trì, hỗ trợ runtime và cập nhật bảo mật không?
- Allowlist thẻ, thuộc tính, URL scheme và cấu trúc có tối thiểu theo use case không?
- Event handler, `style`, SVG, MathML, iframe, object và embed có bị loại bỏ khi không cần không?
- URL có được kiểm tra theo policy riêng cho liên kết và hình ảnh không?
- Có giới hạn kích thước, độ sâu và tài nguyên xử lý không?
- Kết quả sanitize có chỉ đi vào HTML sink đã xác định không?
- Có tránh sửa đổi hoặc nối dữ liệu không tin cậy sau sanitization không?
- Có phân biệt HTML đã sanitize với văn bản thuần và dữ liệu JSON không?
- Có regression test cho payload XSS, markup lỗi và thay đổi phiên bản không?
- Có kế hoạch nâng cấp thư viện, rà soát policy và tái sanitize dữ liệu cũ không?

Sanitize bằng thư viện duy trì và cấu hình allowlist giúp ứng dụng chấp nhận đúng phần HTML mà sản phẩm cần. Khi policy được giới hạn theo thẻ, thuộc tính, URL và sink, đồng thời được kiểm thử và cập nhật cùng thư viện, nội dung rich text có thể giữ định dạng mà không mở rộng tùy tiện bề mặt XSS.
