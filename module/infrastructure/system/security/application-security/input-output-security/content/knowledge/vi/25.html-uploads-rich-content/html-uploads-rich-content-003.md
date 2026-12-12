# Chặn script, event handler và dangerous URL

Nội dung HTML do người dùng tải lên hoặc soạn trong trình biên tập rich text phải được xem là dữ liệu không tin cậy. Một tài liệu có thể chứa phần tử script, thuộc tính xử lý sự kiện, URL kích hoạt hành vi không mong muốn hoặc markup thuộc namespace đặc biệt. Nếu ứng dụng đưa trực tiếp nội dung đó vào DOM, trình duyệt có thể tạo ra các node và liên kết vượt ngoài ý định của sản phẩm, dẫn đến cross-site scripting (XSS), điều hướng độc hại, tải tài nguyên ngoài hoặc rò rỉ dữ liệu.

Cách bảo vệ đáng tin cậy là dùng HTML sanitizer dựa trên parser, áp dụng allowlist phần tử và thuộc tính theo nhu cầu sản phẩm, kiểm tra URL bằng parser URL và chỉ render kết quả đã xử lý tại HTML sink được chỉ định. Xóa riêng thẻ script hoặc tìm chuỗi javascript: bằng regex là không đủ. Cần kiểm soát cả event handler, URL ở mọi thuộc tính được phép, HTML sai cấu trúc, character reference, namespace, nội dung nhúng và cách phục vụ file HTML upload.

Bài học này tập trung vào ba nhóm cần chặn: script và nội dung chủ động, event handler trong attribute, dangerous URL. Nội dung cũng giải thích cách thiết kế sanitizer policy, xử lý HTML upload và rich text, kiểm thử DOM sau browser parse, và vận hành policy khi thư viện thay đổi.

## 1. Ranh giới tin cậy của HTML upload và rich content

HTML là định dạng có khả năng biểu đạt nội dung và cấu trúc tương tác. Một file có đuôi .html không giống một file ảnh hoặc văn bản thuần: khi browser mở nó, markup có thể tạo script, form, link, iframe, resource request và các thành phần tương tác.

Nguồn HTML không tự trở nên đáng tin chỉ vì nó đến từ:

- Người dùng đã đăng nhập.
- Một nhân viên nội bộ hoặc quản trị viên.
- CMS, webhook hoặc dịch vụ đối tác.
- File được lưu trong database hoặc object storage.
- Một file đã qua antivirus hoặc kiểm tra MIME.
- Một nội dung từng được sanitizer ở phiên bản trước.

Cần phân loại nguồn và cách hiển thị:

| Loại nội dung | Ví dụ | Cách xử lý |
|---|---|---|
| HTML tĩnh do ứng dụng viết | Template và component trong source code | Review như code; không nối dữ liệu không tin cậy vào markup |
| Rich text do người dùng nhập | Bài viết, mô tả, bình luận | Sanitize bằng allowlist trước khi render HTML |
| File HTML upload | Tài liệu HTML hoặc bản export từ công cụ khác | Coi là nội dung chủ động; sanitize cho preview hoặc phục vụ tách origin/attachment |
| HTML từ bên thứ ba | CMS, import, webhook | Coi là không tin cậy; xác minh nguồn và sanitize theo cùng policy |
| Plain text | Tên, tiêu đề, ghi chú | Render bằng text sink, không cần HTML parser |

Một file được antivirus quét sạch vẫn có thể chứa HTML hợp lệ nhưng không an toàn để render. Antivirus và MIME sniffing không thay thế HTML sanitization. Tương tự, xác thực người upload không chứng minh nội dung của họ phù hợp với policy hiển thị.

## 2. Ba nhóm nội dung cần chặn

| Nhóm | Ví dụ cấu trúc | Rủi ro |
|---|---|---|
| Script và nội dung chủ động | Phần tử script, iframe, object, embed, nội dung SVG/MathML không được hỗ trợ | Thực thi hoặc nạp nội dung ngoài ý muốn |
| Event handler | Attribute bắt đầu bằng on, ví dụ onclick, onerror, onload | Trình duyệt có thể gọi handler khi sự kiện xảy ra |
| Dangerous URL | URL có scheme không được phép hoặc giá trị bị che giấu qua encoding/whitespace | Điều hướng, thực thi script, tải nội dung hoặc gửi dữ liệu ngoài ý muốn |

Chặn ba nhóm này phải dựa trên cấu trúc đã parse. Không nên tìm các từ như script, onerror hoặc javascript: trong toàn bộ chuỗi rồi kết luận an toàn. Những từ đó có thể xuất hiện trong text hợp lệ; ngược lại, markup có thể được viết hoa/thường, dùng entity, whitespace hoặc dạng cú pháp mà regex bỏ sót.

Một policy thực tế còn cần xác định những phần tử nào được phép xuất hiện. Nếu sản phẩm chỉ cần đoạn văn, danh sách, nhấn mạnh và liên kết, không có lý do cho phép mọi phần tử HTML khác.

## 3. Dùng sanitizer dựa trên parser và allowlist

HTML có grammar phức tạp. Browser có thể sửa markup không hợp lệ, giải mã character reference, chuẩn hóa tên tag/attribute và xử lý namespace. Vì vậy, không tự viết sanitizer bằng regex hoặc chuỗi replace.

Một HTML sanitizer phù hợp nên:

1. Parse input bằng HTML parser phù hợp.
2. Duyệt cây node và áp dụng allowlist phần tử.
3. Kiểm tra attribute theo từng loại element.
4. Kiểm tra URL bằng URL parser và scheme allowlist.
5. Xử lý namespace, node đặc biệt và nội dung lồng nhau.
6. Loại bỏ hoặc unwrap node không được phép theo policy.
7. Serialize cây đã lọc thành HTML.
8. Có bộ regression tests cho browser DOM thực tế.

### Ví dụ policy tối thiểu

Nếu sản phẩm chỉ cần rich text cơ bản, policy có thể bắt đầu với:

| Phân loại | Cho phép | Mặc định loại bỏ |
|---|---|---|
| Văn bản và đoạn | p, br | script, style, template nếu không cần |
| Nhấn mạnh | strong, em, b, i | tag không cần thiết |
| Danh sách | ul, ol, li | phần tử nhúng |
| Tiêu đề | h2, h3, h4 nếu sản phẩm cần | các heading không được duyệt |
| Liên kết | a với href đã kiểm tra và title | event handler, target không được kiểm soát |
| Hình ảnh | img với src đã kiểm tra, alt và kích thước hợp lệ nếu cần | source không rõ, attribute chủ động |
| Namespace | HTML namespace | SVG/MathML/custom namespace nếu không có yêu cầu |

Không sao chép policy này một cách máy móc. Nếu sản phẩm không cần ảnh, bỏ img. Nếu không cần liên kết ngoài, chỉ cho phép URL nội bộ. Mỗi phần tử và attribute được thêm vào đều làm tăng bề mặt cần kiểm thử.

### Pseudocode dùng sanitizer

~~~javascript
const cleanHtml = sanitizer.sanitize(untrustedHtml, {
  allowedTags: [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "a"
  ],
  allowedAttributes: {
    a: ["href", "title"]
  },
  allowedSchemes: ["https", "http", "mailto"]
});
~~~

Tên option chỉ mang tính minh họa; phải dùng API thực tế của thư viện đã chọn. Cấu hình cần được review và kiểm thử với phiên bản cụ thể. Không tự thêm tag, attribute hoặc scheme chỉ để giữ nguyên mọi nội dung gốc.

## 4. Chặn phần tử script và các phần tử chủ động

Nếu rich text không có nhu cầu chạy code hoặc nhúng tài liệu, sanitizer nên loại bỏ các phần tử chủ động khỏi nội dung người dùng. Danh sách cần xem xét tùy policy, thường gồm:

- **script:** nội dung script không được phép trong rich text.
- **iframe:** có thể nhúng một tài liệu hoặc origin khác.
- **object** và **embed:** có thể tải nội dung chủ động hoặc plugin-like content.
- **style** và **link:** có thể nạp stylesheet hoặc thay đổi giao diện ngoài policy.
- **form**, **input**, **button**: có thể tạo giao diện tương tác hoặc gửi dữ liệu.
- **base:** có thể thay đổi cách resolve URL tương đối trong tài liệu.
- **meta:** có thể chứa hành vi refresh hoặc metadata không phù hợp.
- **template:** có thể chứa markup ẩn sẽ được client code clone và chèn về sau.
- **SVG/MathML:** có namespace và thuộc tính riêng; chỉ hỗ trợ nếu có policy và test chuyên biệt.

Không chỉ xóa element mà bỏ nguyên nội dung con trong mọi trường hợp. Policy phải quyết định rõ nên loại bỏ cả subtree hay unwrap để giữ text. Ví dụ, khi bỏ một phần tử định dạng không được phép, có thể giữ text con; với nội dung nhúng hoặc chủ động, loại bỏ cả subtree thường phù hợp hơn. Quyết định này phụ thuộc sản phẩm và phải được kiểm thử.

Không dựa vào việc phần tử script không còn trong chuỗi output. Cần parse output trong browser và kiểm tra DOM cuối cùng, bao gồm element, namespace và node được tạo từ markup lồng nhau.

## 5. Chặn event handler trên mọi element

HTML event handler là các attribute có tên bắt đầu bằng on, không chỉ một vài tên quen thuộc như onclick hoặc onerror. Ví dụ có thể có onload, onfocus, onmouseover hoặc các handler gắn với sự kiện khác. Danh sách sự kiện thay đổi theo loại element và nền tảng, nên blocklist tên handler cụ thể rất dễ thiếu.

Nguyên tắc phù hợp cho rich text là **không cho phép bất kỳ event-handler attribute nào**:

- Loại bỏ mọi attribute có tên bắt đầu bằng on, không phân biệt chữ hoa/thường.
- Áp dụng trên mọi element được phép, không chỉ a hoặc img.
- Kiểm tra tên attribute sau khi parser đã chuẩn hóa.
- Không cho phép event handler trong SVG hoặc namespace khác nếu namespace đó được hỗ trợ.
- Không giữ lại attribute chỉ vì giá trị handler là chuỗi rỗng hoặc trông vô hại.
- Không cho phép ứng dụng nối handler sau bước sanitize.

Ví dụ markup cần bị loại bỏ event attribute:

~~~html
<p onclick="marker">Nội dung</p>
<img src="/media/photo.png" onerror="marker" alt="Ảnh">
~~~

Trong test, marker chỉ là giá trị nhận diện inert. Không cần dùng code thực thi để chứng minh attribute phải bị loại. Sau khi sanitize và browser parse, assertion cần xác nhận không có attribute nào có tên bắt đầu bằng on.

~~~javascript
for (const element of root.querySelectorAll("*")) {
  for (const attribute of element.attributes) {
    assert(!/^on/i.test(attribute.name));
  }
}
~~~

Đây là assertion bổ sung. Nó không thay thế allowlist attribute, bởi một attribute không bắt đầu bằng on vẫn có thể gây rủi ro trong một context cụ thể.

## 6. Không nhầm event attribute với tên thuộc tính dữ liệu

Không phải mọi attribute có chữ on đều là event handler. Ví dụ, attribute dữ liệu do ứng dụng định nghĩa có thể bắt đầu bằng data-. Cần kiểm tra chính xác quy tắc tên attribute và allowlist theo tag, tránh regex rộng loại nhầm dữ liệu hợp lệ hoặc quá hẹp chỉ bắt một vài handler.

Đối với rich text, cách dễ review nhất thường là allowlist theo từng element. Ví dụ, a có thể được phép href và title; img có thể được phép src, alt, width và height sau validation; p có thể không cần attribute nào. Mọi attribute ngoài danh sách đều bị loại.

Không cho phép style, srcdoc, formaction, xlink:href, srcset, action hoặc background theo mặc định. Nếu tính năng thật sự cần một trong số đó, hãy xác định grammar và policy riêng, rồi thêm test cho giá trị và context tương ứng.

## 7. Dangerous URL và scheme allowlist

URL không chỉ là một chuỗi bắt đầu bằng https. Browser phân tích URL theo quy tắc riêng, có xử lý whitespace, character reference, percent-encoding, Unicode và base URL. Một giá trị nhìn có vẻ bình thường trước khi parse có thể có scheme hoặc đích khác sau chuẩn hóa.

Một policy URL cho rich content nên bắt đầu bằng deny-by-default:

- Chỉ cho phép scheme sản phẩm cần, thường là https và http cho liên kết; mailto nếu cần email link.
- Chỉ cho phép URL tương đối nếu ứng dụng có base URL được kiểm soát.
- Loại bỏ scheme không được phép như javascript, vbscript và data theo mặc định.
- Không cho phép file hoặc custom scheme nếu không có yêu cầu và xử lý chuyên biệt.
- Không cho phép URL mơ hồ hoặc không parse được.
- Nếu chỉ cho phép host nội bộ, kiểm tra host sau khi parse và resolve.
- Không dựa vào regex prefix hoặc kiểm tra chuỗi con.

data: không nên được cho phép chung. Nó có thể biểu diễn nhiều loại nội dung và MIME type; nếu sản phẩm có nhu cầu ảnh inline, cần policy riêng giới hạn MIME, kích thước và cách tạo dữ liệu, đồng thời kiểm tra kỹ hành vi browser. Với rich content thông thường, lưu ảnh qua upload pipeline và dùng URL media do ứng dụng cấp là lựa chọn dễ kiểm soát hơn.

blob: cũng không nên được cho phép mặc định trong nội dung được lưu lâu dài. Blob URL có vòng đời và origin context riêng; một URL được tạo trong session hiện tại có thể không hoạt động hoặc không phù hợp khi nội dung được mở lại ở nơi khác.

## 8. Chuẩn hóa URL trước khi quyết định

Kiểm tra URL phải phản ánh cách browser sẽ diễn giải giá trị. Quy trình khái quát:

1. Để HTML parser giải mã character reference trong attribute.
2. Lấy giá trị attribute đã parse từ node.
3. Áp dụng quy tắc loại bỏ hoặc từ chối control character và whitespace bất thường theo policy.
4. Parse bằng URL parser với base URL đáng tin cậy nếu cho phép URL tương đối.
5. Kiểm tra protocol/scheme đã chuẩn hóa.
6. Kiểm tra host, port, username/password và path nếu policy yêu cầu.
7. Ghi lại hoặc xuất giá trị đã chuẩn hóa theo quy tắc của thư viện sanitizer.

Không tự decode percent-encoding nhiều lần. Không tự loại whitespace rồi kiểm tra bằng một regex trong khi browser có thể parse giá trị theo cách khác. Dùng cùng một mô hình parser ở lớp kiểm tra và xác minh lại DOM cuối cùng.

Ví dụ kiểm tra URL trong JavaScript:

~~~javascript
function isAllowedHref(rawValue, baseUrl) {
  try {
    const parsed = new URL(rawValue, baseUrl);
    return ["https:", "http:", "mailto:"].includes(parsed.protocol);
  } catch {
    return false;
  }
}
~~~

Đây là ví dụ khởi đầu. Policy thực tế có thể cần phân biệt URL tương đối với URL tuyệt đối, giới hạn host, từ chối username/password, xử lý mailto riêng và kiểm soát redirect. Nếu sản phẩm chỉ cho phép link nội bộ, allowlist protocol rộng như trên vẫn chưa đủ.

### URL tương đối và base element

URL tương đối được resolve dựa trên base URL của document. Nếu rich HTML có thể đưa vào element base hoặc ứng dụng thay đổi base URL, một liên kết tưởng như nội bộ có thể trỏ sang nơi khác.

Vì vậy:

- Không cho phép element base trong rich HTML.
- Dùng base URL do ứng dụng kiểm soát khi validate URL tương đối.
- Xác minh URL sau khi browser resolve.
- Không lấy base URL từ nội dung upload.
- Nếu chỉ cho phép URL cùng origin, so sánh origin sau khi parse.

### Redirect và liên kết ngoài

Một URL https vẫn có thể dẫn đến website ngoài hoặc endpoint redirect. Nếu sản phẩm chỉ muốn liên kết nội bộ, cần kiểm tra origin/host và cân nhắc redirect endpoint. Nếu cho phép liên kết ngoài, cân nhắc hiển thị trạng thái external link, không tự động tải nội dung và áp dụng rel="noopener noreferrer" khi mở tab mới bằng target blank.

## 9. Kiểm tra URL trên mọi attribute được phép

URL có thể xuất hiện ở nhiều attribute, không chỉ href. Nếu policy cho phép element có URL, cần liệt kê chính xác attribute được kiểm tra.

| Element/attribute | Vai trò | Chính sách mặc định gợi ý |
|---|---|---|
| a[href] | Điều hướng khi người dùng chọn link | Allowlist scheme/host và URL parser |
| img[src] | Tải ảnh | URL media được ứng dụng cấp hoặc host được phép |
| source[src] | Nguồn media | Chỉ cho phép khi sản phẩm cần audio/video |
| video[poster] | Tải ảnh poster | Kiểm soát URL và loại media |
| form[action] | Đích gửi form | Loại bỏ form trong rich text |
| button[formaction] | Đích gửi form riêng cho button | Loại bỏ button/form |
| iframe[src] | Tải tài liệu nhúng | Loại bỏ nếu không có thiết kế sandbox riêng |
| object[data] | Tải nội dung nhúng | Loại bỏ |
| SVG href/xlink:href | Liên kết hoặc resource trong SVG | Loại SVG nếu không có policy chuyên biệt |

Không cho phép một element chỉ vì nó không chứa script. Một img có thể tải resource từ host ngoài; một form có thể gửi dữ liệu tới đích không mong muốn; iframe có thể nhúng một origin khác. Nếu rich text không cần các tính năng này, loại element là lựa chọn an toàn và đơn giản.

srcset là một grammar riêng chứa nhiều candidate URL và descriptor. Nếu không có parser phù hợp và test đầy đủ, hãy loại attribute này. Không coi nó là một URL đơn giản rồi áp dụng kiểm tra href.

## 10. SVG, MathML và namespace

SVG và MathML có quy tắc namespace, element và attribute khác HTML thông thường. Một sanitizer chỉ được cấu hình cho HTML cơ bản có thể không đáp ứng yêu cầu khi cho phép namespace này.

Nếu sản phẩm không cần SVG hoặc MathML trong rich content:

- Loại bỏ element thuộc namespace đó.
- Loại bỏ attribute có namespace đặc biệt.
- Không giữ xlink:href hoặc các reference ngoài policy.
- Không chuyển một node namespace lạ thành HTML trusted mà không kiểm tra lại.
- Kiểm tra DOM cuối cùng bằng namespaceURI, không chỉ localName.

Nếu cần SVG, dùng sanitizer hỗ trợ rõ SVG với policy chuyên biệt. Giới hạn element/attribute rất chặt, kiểm soát URL và resource reference, rồi chạy browser tests. Không tự mở rộng allowlist HTML để bao gồm toàn bộ SVG.

## 11. Sanitization không thay thế output encoding ở sink khác

HTML đã sanitize chỉ được dùng như HTML tại sink được chỉ định. Không lấy chuỗi đó rồi đưa vào JavaScript string, CSS, URL hoặc SQL. Ngược lại, HTML-encoded text không phải rich HTML đã sanitize.

Các representation cần được phân biệt:

| Representation | Mục đích | Cách xuất |
|---|---|---|
| Plain text | Nội dung văn bản không có markup | textContent hoặc template auto-escaping |
| Raw uploaded HTML | Nguồn chưa tin cậy | Không render trực tiếp |
| Sanitized HTML | Rich text đã qua policy | HTML sink được chỉ định |
| URL | Địa chỉ resource hoặc navigation | Parse, kiểm tra scheme/host, rồi gán qua API phù hợp |
| JSON | Dữ liệu có cấu trúc | JSON serializer; client vẫn phải render từng field an toàn |

Không tắt auto-escaping toàn template chỉ để hiển thị rich text. Dùng một field riêng cho sanitized HTML và giữ các field khác ở dạng plain text. Không ghép thêm dữ liệu không tin cậy vào sanitized HTML sau khi sanitizer chạy.

## 12. Phục vụ file HTML upload an toàn

Nếu người dùng tải lên một file HTML hoàn chỉnh, lựa chọn an toàn nhất thường là không phục vụ file đó như một trang cùng origin có quyền truy cập session của ứng dụng.

Các lựa chọn theo nhu cầu:

- **Tải xuống:** phục vụ dưới dạng attachment với Content-Disposition phù hợp, không inline render nếu không cần.
- **Preview plain text:** đọc nội dung và hiển thị qua text sink.
- **Preview rich content:** sanitize bằng policy và render kết quả đã lọc trong một container được kiểm soát.
- **Preview tài liệu HTML gốc:** nếu thực sự bắt buộc, dùng origin riêng biệt không chia sẻ cookie/session với ứng dụng chính, cùng sandbox và chính sách response chặt chẽ.

Một số header hữu ích khi phục vụ file:

~~~http
Content-Disposition: attachment; filename="uploaded-document.html"
X-Content-Type-Options: nosniff
Content-Type: application/octet-stream
~~~

Header cụ thể phụ thuộc cách phục vụ và yêu cầu sản phẩm. nosniff giảm một số trường hợp browser tự suy đoán MIME; nó không biến HTML chủ động thành nội dung an toàn nếu server vẫn phục vụ inline như HTML.

Nếu dùng iframe để preview:

- Dùng sandbox attribute với quyền tối thiểu.
- Không cấp allow-scripts hoặc allow-same-origin nếu không có nhu cầu đã đánh giá.
- Không đặt file không tin cậy cùng origin với ứng dụng có session.
- Không gửi cookie hoặc token tới origin preview.
- Kiểm soát CSP và các response header tại origin preview.
- Không cho nội dung upload tự chọn URL hoặc điều hướng top-level ngoài policy.

Sandbox là một lớp phòng vệ bổ sung. Cấu hình sandbox sai, đặc biệt kết hợp quyền script và same-origin, có thể làm suy yếu cách ly. Nếu chỉ cần preview nội dung rich text, sanitize và render một representation giới hạn thường dễ kiểm soát hơn.

## 13. DOM API an toàn cho nội dung động

Sau khi sanitizer chạy, tránh nối chuỗi không tin cậy vào HTML đã lọc. Nếu client cần tạo link hoặc node động, dùng DOM API và gán text qua textContent.

Ví dụ tạo liên kết từ dữ liệu đã kiểm tra:

~~~javascript
const link = document.createElement("a");
link.textContent = label;

const parsed = new URL(rawUrl, trustedBaseUrl);
if (["https:", "http:"].includes(parsed.protocol)) {
  link.href = parsed.href;
  link.rel = "noopener noreferrer";
  container.append(link);
}
~~~

Đoạn code này minh họa cách tách text label khỏi URL. Cần thêm kiểm tra host/origin nếu policy yêu cầu. Không gán URL tùy ý vào href chỉ vì dùng setAttribute hoặc property API.

Tránh:

- Nối chuỗi vào innerHTML.
- Gán raw HTML từ API vào v-html hoặc dangerouslySetInnerHTML.
- Gán dữ liệu người dùng vào event handler property.
- Dùng document.write với nội dung không tin cậy.
- Dùng URL chưa parse vào src, href, action hoặc poster.
- Dùng javascript: hoặc string code làm callback.

## 14. Kiểm thử sanitizer và browser DOM

Bộ test cần xác minh kết quả sau parse, không chỉ tìm substring trong HTML output.

Các nhóm test tối thiểu:

| Nhóm | Payload marker | Assertion |
|---|---|---|
| Script element | Element script với nội dung marker inert | Không có script element trong DOM cuối |
| Embedded content | iframe, object, embed | Không có element ngoài policy |
| Event handler | onclick, onerror, onload với marker inert | Không có attribute tên bắt đầu bằng on |
| Case variation | Tên tag/attribute viết hoa hoặc hỗn hợp | Policy vẫn áp dụng sau parser normalization |
| URL scheme | javascript, vbscript, data hoặc scheme không cho phép | Attribute bị loại hoặc URL bị từ chối |
| Character reference | Scheme được viết qua entity | Browser DOM không giữ URL ngoài policy |
| Whitespace/control | Khoảng trắng và control ở vị trí bất thường | URL parser và policy từ chối dạng không hợp lệ |
| URL relative | Link tương đối và base URL | Resolve đúng origin dự kiến |
| Duplicate attributes | Nhiều href hoặc thuộc tính lặp | Kết quả xác định và tuân thủ policy |
| Namespace | SVG/MathML khi không được hỗ trợ | Node namespace ngoài policy không xuất hiện |
| Mutation | Serialize/reparse hoặc hydration | DOM vẫn thỏa invariant |
| File upload | File HTML được phục vụ/preview | Không chạy trong origin có session ứng dụng |

Ví dụ kiểm tra DOM sau sanitize:

~~~javascript
const clean = sanitizer.sanitize(untrustedHtml, policy);
const parsed = new DOMParser().parseFromString(clean, "text/html");

assert.equal(parsed.querySelector("script, iframe, object, embed"), null);

for (const element of parsed.body.querySelectorAll("*")) {
  assert(allowedTags.has(element.localName));
  assert.equal(element.namespaceURI, HTML_NAMESPACE);

  for (const attribute of element.attributes) {
    assert(allowedAttributesFor(element.localName).has(attribute.name));
    assert(!/^on/i.test(attribute.name));
  }
}
~~~

Pseudocode cần được điều chỉnh theo policy thật, bao gồm attribute có namespace và URL ở mọi attribute được phép. Nếu policy cho phép img, phải kiểm tra src; nếu cho phép a, phải kiểm tra href. Không chỉ kiểm tra event attribute mà bỏ qua URL.

### Kiểm tra URL sau browser parse

~~~javascript
for (const anchor of parsed.body.querySelectorAll("a[href]")) {
  const url = new URL(anchor.getAttribute("href"), trustedBaseUrl);
  assert(allowedProtocols.has(url.protocol));
}
~~~

Nếu yêu cầu chỉ link nội bộ, assertion cần kiểm tra origin. Nếu cho phép mailto, xử lý riêng vì URL không có host giống http/https. Kiểm tra URL ở browser giúp phát hiện khác biệt giữa giá trị source và cách parser thực tế diễn giải.

Không kích hoạt click, submit hoặc resource load để xác nhận policy. Dùng browser context cô lập và chặn network trong test. Với event handler, marker inert và kiểm tra attribute là đủ.

## 15. Regression, fuzzing và cập nhật sanitizer

HTML sanitizer là một dependency bảo mật quan trọng. Cần cập nhật khi có bản vá, nhưng thay đổi phiên bản có thể làm thay đổi cách parse hoặc serialize markup hợp lệ.

Quy trình regression:

1. Lưu corpus payload có mã test và policy kỳ vọng.
2. Ghi phiên bản sanitizer, parser và browser engine.
3. Chạy unit test trên output sanitizer.
4. Parse output trong browser và kiểm tra DOM invariant.
5. Kiểm tra URL, namespace, event attribute và insertion context.
6. So sánh thay đổi nội dung hợp lệ bị unwrap hoặc loại bỏ.
7. Lưu mọi bypass hoặc lỗi mới thành fixture regression.
8. Review thay đổi policy trước khi cập nhật baseline.

Fuzzing có thể tạo biến thể về tag case, attribute order, entity, malformed nesting, namespace và URL encoding. Giới hạn kích thước input, thời gian và bộ nhớ. Khi gặp crash hoặc kết quả vi phạm policy, rút gọn input và giữ lại seed để tái hiện. Không chạy fuzz không giới hạn trong pipeline mỗi commit nếu ảnh hưởng độ ổn định CI; có thể chạy smoke suite thường xuyên và fuzz sâu theo lịch.

Không tự động chấp nhận snapshot mới chỉ vì sanitizer version đã thay đổi. Snapshot có thể che giấu việc một element, event attribute hoặc URL ngoài policy vừa xuất hiện.

## 16. Quan sát và xử lý lỗi

Khi sanitizer từ chối hoặc loại bỏ nội dung, ứng dụng nên có hành vi rõ ràng:

- Có thể giữ lại text và phần markup hợp lệ nếu policy cho phép.
- Có thể từ chối toàn bộ tài liệu nếu cấu trúc không đáp ứng yêu cầu sản phẩm.
- Có thể báo người dùng định dạng nào không được hỗ trợ.
- Không fallback sang raw HTML khi sanitizer ném lỗi.
- Không lưu sanitized output như trusted nếu quá trình sanitize chưa hoàn tất.

Telemetry nên ghi loại policy, phiên bản sanitizer, loại node/attribute bị loại và mã request. Không ghi nguyên HTML upload, cookie hoặc dữ liệu cá nhân vào log nếu không cần. Giới hạn kích thước log và escape ký tự điều khiển để tránh log injection.

Nếu nội dung cần điều tra, lưu bản gốc trong kho riêng có quyền truy cập và retention phù hợp. Bản gốc vẫn là dữ liệu không tin cậy và không được dùng trực tiếp làm preview.

## 17. Checklist triển khai

- [ ] HTML upload và rich text được coi là dữ liệu không tin cậy.
- [ ] Sanitizer dùng parser HTML được duy trì, không dùng regex làm bộ lọc chính.
- [ ] Policy allowlist nêu rõ element, attribute, namespace và URL scheme.
- [ ] Script, iframe, object, embed và nội dung chủ động bị loại nếu sản phẩm không cần.
- [ ] Mọi event-handler attribute bắt đầu bằng on bị loại, không phân biệt hoa/thường.
- [ ] Attribute được allowlist theo từng element; không cho phép thuộc tính tùy ý.
- [ ] Dangerous URL bị từ chối sau khi parse và chuẩn hóa.
- [ ] Scheme mặc định chỉ gồm những loại sản phẩm cần; data, vbscript, javascript và custom scheme bị từ chối.
- [ ] URL tương đối được resolve bằng base URL do ứng dụng kiểm soát.
- [ ] Element base và resource reference ngoài policy bị loại.
- [ ] SVG/MathML chỉ được hỗ trợ khi có policy riêng và test chuyên biệt.
- [ ] Sanitized HTML chỉ được đưa vào HTML sink được chỉ định.
- [ ] Plain text dùng textContent hoặc template auto-escaping.
- [ ] File HTML gốc không được phục vụ cùng origin có session ứng dụng.
- [ ] Preview upload dùng sanitizer hoặc origin riêng biệt với sandbox phù hợp.
- [ ] Browser tests kiểm tra DOM, attribute, namespace và URL sau parse.
- [ ] Test không cần thực thi payload; browser context cô lập và network bị chặn.
- [ ] Regression suite chạy khi nâng sanitizer, parser hoặc browser.
- [ ] Sanitizer lỗi không dẫn đến fallback render raw HTML.
- [ ] Log được giảm thiểu, giới hạn và không chứa raw upload không cần thiết.

Chặn script, event handler và dangerous URL cần được thực hiện như một policy thống nhất trên cây HTML đã parse. Dùng allowlist cho element và attribute, loại mọi event handler, kiểm tra URL bằng parser và scheme policy, rồi xác minh DOM cuối cùng trong browser. Với file HTML upload, ưu tiên phục vụ dưới dạng attachment hoặc preview đã sanitize; nếu cần mở HTML gốc, cách ly nó khỏi origin có session. Các lớp này giúp rich content giữ được định dạng cần thiết mà không trao cho nội dung không tin cậy quyền tạo hành vi trong ứng dụng.
