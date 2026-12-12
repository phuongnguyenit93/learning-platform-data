# Không cho phép nội dung thay đổi sau sanitize mà không kiểm tra

## Mục tiêu

HTML sanitizer phân tích nội dung không tin cậy rồi loại bỏ hoặc biến đổi các thành phần nằm ngoài allowlist. Kết quả chỉ được xem là phù hợp với policy tại thời điểm sanitizer xử lý, theo đúng thư viện, cấu hình và ngữ cảnh HTML đã chọn. Nếu ứng dụng tiếp tục nối chuỗi, thêm thuộc tính, thay URL, chuyển đổi markup hoặc parse lại nội dung sau bước này, những thay đổi mới có thể đưa cú pháp nguy hiểm trở lại.

Vì vậy, kết quả sanitize không phải một chuỗi “an toàn vĩnh viễn”. Mọi thay đổi cấu trúc hoặc thuộc tính sau sanitization đều cần được kiểm tra theo policy. Cách dễ kiểm soát nhất là hoàn tất các bước biến đổi nội dung trước, sanitize bản cuối cùng, rồi đưa kết quả vào đúng HTML sink mà không sửa đổi thêm.

Sau bài học này, bạn có thể:

- Giải thích vì sao sanitization chỉ bảo vệ nội dung tại một thời điểm và một ngữ cảnh cụ thể.
- Nhận diện các bước hậu xử lý có thể tái đưa XSS sau sanitization.
- Thiết kế pipeline biến đổi trước, sanitize cuối và render đúng sink.
- Kiểm tra các thay đổi DOM bằng allowlist, validation và API DOM có kiểu.
- Hiểu mutation XSS, parser khác nhau và rủi ro serialize rồi parse lại HTML.
- Viết regression test kiểm tra DOM cuối cùng thay vì chỉ kiểm tra chuỗi đầu ra.

## 1. Kết quả sanitize gắn với nội dung và policy cụ thể

Sanitizer thường áp dụng một policy gồm các thẻ, thuộc tính, URL scheme và cấu trúc được phép. Ví dụ, một policy rich text có thể cho phép `p`, `strong`, `em`, `ul`, `li` và `a`, nhưng loại bỏ `script`, event handler, `style` và URL scheme không được hỗ trợ.

Kết quả sanitize chỉ có ý nghĩa trong phạm vi các điều kiện đó:

- **Nội dung đầu vào:** chính xác chuỗi hoặc cây DOM đã được xử lý.
- **Thư viện và phiên bản:** parser, sanitizer và các dependency đang sử dụng.
- **Cấu hình:** allowlist thẻ, thuộc tính, URL, hook và tùy chọn parser.
- **Ngữ cảnh:** HTML fragment, phần tử đích, namespace và cách trình duyệt parse kết quả.
- **Thời điểm:** trước mọi thay đổi tiếp theo đối với nội dung.

Nếu một trong các yếu tố thay đổi, ứng dụng phải đánh giá lại kết quả. Ví dụ, nội dung đã sanitize với policy chỉ cho phép `a[href]` không tự động được phép đưa vào JavaScript string, CSS hoặc thuộc tính HTML khác. Tương tự, kết quả được sanitize trước khi thêm URL mới không bảo vệ URL được thêm sau đó.

Không gắn nhãn một trường dữ liệu là `safeHtml` rồi cho phép mọi thành phần trong hệ thống sử dụng tùy ý. Nếu cần biểu diễn kiểu dữ liệu đã sanitize, hãy gắn rõ policy/version và chỉ cho phép dùng tại HTML sink đã định nghĩa.

## 2. Những thay đổi sau sanitize có thể tái đưa rủi ro

Một pipeline thường có nhiều bước sau khi sanitizer chạy: thêm liên kết, gắn thuộc tính, highlight code, chuyển đổi Markdown, chèn nội dung từ template hoặc cập nhật DOM. Các thao tác này có thể phá vỡ bảo đảm trước đó.

| Thay đổi sau sanitize | Rủi ro |
| --- | --- |
| Nối thêm chuỗi HTML | Đưa thẻ, thuộc tính hoặc nội dung mới vào mà sanitizer chưa kiểm tra |
| Gán `href` hoặc `src` từ dữ liệu request | Thêm URL scheme hoặc đích đến ngoài policy |
| Thêm `onclick`, `onerror` hoặc thuộc tính sự kiện khác | Tạo lại điểm thực thi JavaScript |
| Thêm `style` hoặc sửa CSS | Tái đưa CSS injection, tải tài nguyên hoặc giả mạo giao diện |
| Chạy linkifier hoặc Markdown renderer sau sanitize | Công cụ biến đổi có thể sinh markup mới hoặc thuộc tính không nằm trong allowlist |
| Decode HTML entity hoặc unescape | Biến chuỗi vốn được biểu diễn như văn bản thành cú pháp được parser diễn giải |
| Thay thế chuỗi bằng regex | Làm thay đổi cấu trúc, ranh giới thẻ hoặc giá trị thuộc tính |
| Serialize rồi parse lại trong ngữ cảnh khác | Parser có thể tái cấu trúc HTML hoặc tạo ra DOM khác với kết quả đã kiểm tra |
| Thêm node từ dữ liệu không tin cậy | Nội dung mới không nằm trong lần sanitize trước |

Ví dụ, sanitizer có thể loại bỏ `href` nguy hiểm. Một bước linkifier chạy sau đó lại tạo anchor từ URL nguyên bản. Khi đó, phần URL mới chưa được kiểm tra bởi sanitizer ban đầu.

## 3. Hoàn tất biến đổi trước khi sanitize

Với rich text, hãy tổ chức pipeline để mọi thao tác có thể tạo markup xảy ra trước bước sanitization cuối cùng:

```text
Nội dung gốc không tin cậy
          |
          v
Kiểm tra kích thước, kiểu và quyền
          |
          v
Chuyển đổi nghiệp vụ cần thiết
(Markdown, linkify, highlight, template)
          |
          v
Sanitize toàn bộ HTML cuối bằng allowlist
          |
          v
Đưa kết quả vào HTML sink đã xác định
          |
          v
Không nối hoặc sửa markup bằng dữ liệu không tin cậy
```

Ví dụ, nếu sản phẩm nhận Markdown, hãy chuyển Markdown thành HTML trước rồi sanitize HTML được tạo ra. Không sanitize văn bản trước, sau đó chạy renderer có thể sinh thêm thẻ và thuộc tính.

```javascript
const generatedHtml = markdownRenderer.render(untrustedMarkdown);
const cleanHtml = DOMPurify.sanitize(generatedHtml, richTextPolicy);

// Đây là sink HTML dành riêng cho rich text đã sanitize.
richTextContainer.innerHTML = cleanHtml;
```

Ví dụ này giả định `richTextPolicy` được định nghĩa và kiểm thử theo nhu cầu sản phẩm, thư viện được cập nhật và sink chỉ dùng để hiển thị rich text. Không gọi thêm linkifier, template raw hoặc hàm nối chuỗi lên `richTextContainer.innerHTML` sau bước này.

Nếu nội dung chỉ là văn bản, không cần renderer HTML hoặc sanitizer. Dùng `textContent` hoặc template auto-escape để tránh tạo markup ngay từ đầu.

## 4. Ví dụ lỗi: nối HTML sau khi sanitize

Đoạn code sau tạo ra một ranh giới bảo mật sai:

```javascript
const clean = DOMPurify.sanitize(untrustedHtml, richTextPolicy);

// Không an toàn: request.nextUrl được nối sau lần sanitize.
container.innerHTML = clean +
  "<a href='" + request.nextUrl + "'>Tiếp tục</a>";
```

Sanitizer chỉ kiểm tra `untrustedHtml`. Giá trị `request.nextUrl` được thêm sau đó và có thể chứa URL hoặc ký tự làm thay đổi cấu trúc thuộc tính. Việc biến `clean` thành một chuỗi mới không giữ lại bảo đảm của lần sanitize trước.

Một lỗi tương tự xảy ra khi ứng dụng sanitize xong rồi dùng `replace()`, template interpolation hoặc một hàm helper để chèn nội dung khác vào chuỗi HTML. Mọi đoạn markup mới đều phải được xử lý theo policy trước khi đến sink.

## 5. Hai cách xử lý thay đổi hậu sanitization

### 5.1. Cách ưu tiên: tạo nội dung hoàn chỉnh rồi sanitize lại

Nếu thao tác hậu xử lý tạo hoặc thay đổi HTML, hãy thực hiện thao tác đó trước lần sanitize cuối. Nếu thứ tự xử lý của hệ thống bắt buộc phải sanitize sớm, sau khi biến đổi hãy sanitize lại toàn bộ kết quả cuối cùng bằng policy phù hợp trước khi render.

```javascript
const firstPass = DOMPurify.sanitize(untrustedHtml, initialPolicy);
const transformed = trustedHtmlTransform(firstPass);

// Lần sanitize cuối kiểm tra toàn bộ markup sau biến đổi.
const finalHtml = DOMPurify.sanitize(transformed, renderPolicy);
container.innerHTML = finalHtml;
```

Ví dụ này chỉ phù hợp khi `trustedHtmlTransform` là thành phần được kiểm soát và output của nó vẫn được xem là không tin cậy cho tới khi qua `renderPolicy`. Không xem lần sanitize đầu là lý do để bỏ qua lần cuối. Nếu không có lý do cần sanitize hai lần, hãy đơn giản hóa pipeline thành biến đổi trước và sanitize một lần ở cuối.

### 5.2. Thay đổi DOM bằng API có kiểu và kiểm tra từng giá trị

Một số thao tác giao diện có thể thực hiện sau khi render mà không tạo chuỗi HTML mới. Ví dụ, thêm class cố định do ứng dụng kiểm soát hoặc thêm một liên kết bằng DOM API sau khi URL đã được parse và allowlist:

```javascript
function validateHelpUrl(input) {
  const url = new URL(input);
  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS links are allowed");
  }
  if (url.hostname !== "docs.example.com") {
    throw new Error("Host is not allowed");
  }
  return url.href;
}

const link = document.createElement("a");
link.href = validateHelpUrl(request.helpUrl);
link.textContent = "Tài liệu trợ giúp";
link.classList.add("rich-content__help-link");
container.append(link);
```

Trong ví dụ này:

- URL được parse và kiểm tra scheme/host trước khi gán vào `href`.
- Nội dung liên kết dùng `textContent`, nên được coi là văn bản.
- Class là hằng số do ứng dụng kiểm soát.
- Không có chuỗi HTML mới được nối vào `innerHTML`.

DOM API không tự động làm mọi giá trị an toàn. `setAttribute("href", value)` vẫn cần URL validation; `style.setProperty()` vẫn cần kiểm tra kiểu và miền giá trị; `classList.add()` vẫn nên nhận class từ allowlist. Mỗi thuộc tính cần policy phù hợp với cách trình duyệt diễn giải nó.

## 6. Không decode hoặc unescape sau sanitization

Một chuỗi có thể chứa ký tự được biểu diễn bằng HTML entity. Sanitizer có thể giữ lại entity đó như văn bản. Nếu ứng dụng decode entity sau sanitization rồi đưa chuỗi đã decode vào HTML parser, các ký tự vừa được giải mã có thể trở thành cú pháp markup.

Các thao tác cần rà soát:

- HTML entity decoding hoặc unescape.
- Percent-decoding URL sau khi URL đã được kiểm tra.
- Unicode normalization hoặc thay thế ký tự làm thay đổi ranh giới token.
- Chuyển đổi dấu nháy, dấu gạch chéo hoặc ký tự escape bằng helper tổng quát.
- Chuyển đổi HTML thành Markdown rồi lại render thành HTML.

Không có quy tắc rằng mọi phép chuẩn hóa đều nguy hiểm. Vấn đề là phép biến đổi có thể làm thay đổi ý nghĩa cú pháp sau lần kiểm tra. Nếu cần canonicalization, hãy thực hiện trước validation/sanitization theo đúng loại dữ liệu, rồi kiểm tra kết quả cuối. Tránh decode lặp hoặc dùng một hàm unescape chung cho nhiều ngữ cảnh.

## 7. Mutation XSS và parser khác nhau

Mutation XSS (mXSS) là nhóm vấn đề trong đó nội dung được xử lý hoặc serialize qua parser có thể biến đổi thành cấu trúc DOM khác khi trình duyệt parse lại. Một chuỗi có thể trông vô hại ở một biểu diễn trung gian nhưng được parser HTML tái cấu trúc khi đưa vào ngữ cảnh khác.

Rủi ro có thể xuất hiện khi:

- Sanitizer dùng parser hoặc DOM implementation khác với môi trường render.
- HTML fragment được sanitize trong một context rồi được chèn vào context khác, chẳng hạn bên trong phần tử có quy tắc parsing đặc biệt.
- Nội dung đi qua serialize/parse nhiều lần.
- SVG, MathML, namespace hoặc markup lỗi được xử lý bởi các parser khác nhau.
- Framework tự sửa DOM hoặc chuyển đổi markup trong hydration.

Biện pháp giảm rủi ro:

- Dùng sanitizer được duy trì và parser được thư viện hỗ trợ chính thức.
- Cập nhật cả sanitizer lẫn DOM implementation phía server nếu sử dụng server-side sanitization.
- Sanitize theo đúng loại nội dung và ngữ cảnh fragment sẽ render.
- Tránh serialize rồi parse lại không cần thiết.
- Không tự sửa HTML đã sanitize bằng regex hoặc parser không tương thích.
- Kiểm thử DOM cuối cùng trong các browser được hỗ trợ.

Không giả định rằng một chuỗi đã sanitize ở server sẽ giữ nguyên cấu trúc khi được chuyển qua mọi framework hoặc mọi context. Nếu ứng dụng dùng server-side rendering, hydration hoặc DOM virtualization, cần kiểm thử đường đi thực tế từ server tới browser.

## 8. Trusted Types và ranh giới HTML sink

Trusted Types có thể giúp kiểm soát việc đưa chuỗi vào một số DOM sink nguy hiểm như `innerHTML`. Ứng dụng có thể yêu cầu các giá trị đi vào sink phải được tạo qua policy được khai báo. Tuy nhiên, Trusted Types không tự sanitize nội dung.

Nếu policy Trusted Types trả lại chuỗi không tin cậy mà không gọi sanitizer phù hợp, sink vẫn nhận nội dung nguy hiểm dưới một kiểu được đánh dấu tin cậy. Vì vậy:

- Policy phải gọi sanitizer được duy trì với allowlist rõ ràng.
- Không tạo default policy chỉ để chuyển mọi chuỗi thành `TrustedHTML`.
- Không coi `TrustedHTML` là an toàn cho JavaScript, CSS, URL hoặc thuộc tính bất kỳ.
- Kiểm soát số lượng nơi có quyền tạo trusted value.
- Dùng CSP `require-trusted-types-for 'script'` ở những trình duyệt hỗ trợ và triển khai theo lộ trình kiểm thử.

Trusted Types là lớp kiểm soát sink; sanitizer xác định nội dung HTML được phép. Hai cơ chế bổ sung nhau và không thay thế validation dữ liệu hoặc authorization.

## 9. Lưu trữ nội dung đã sanitize và thay đổi policy

Nếu ứng dụng lưu nội dung đã sanitize, cần biết kết quả được tạo từ nội dung nào và policy nào. Một bản ghi có thể lưu metadata như:

| Metadata | Mục đích |
| --- | --- |
| Content hash/version | Xác định nội dung đã thay đổi kể từ lần xử lý trước |
| Sanitizer library/version | Biết parser và thư viện đã tạo kết quả |
| Policy version | Biết allowlist và quy tắc URL đã áp dụng |
| Sanitized timestamp | Biết thời điểm xử lý |
| Processing state | Phân biệt raw, pending, sanitized, rejected hoặc cần reprocess |

Khi người dùng chỉnh sửa nội dung, kết quả cũ không còn đại diện cho phiên bản mới. Đánh dấu trạng thái cần sanitize lại; không giữ cờ `sanitized=true` qua các thay đổi mà không xác minh.

Khi nâng cấp sanitizer hoặc thay đổi allowlist, đánh giá nội dung đã lưu theo policy mới. Có thể tái sanitize từ bản gốc được bảo vệ hoặc từ nội dung hiện có theo quy trình đã định nghĩa. Không tự động mở rộng allowlist để giữ lại mọi markup cũ; policy mới cần được review và kiểm thử.

Nếu lưu cả bản gốc và bản sanitize, bản gốc phải có kiểm soát truy cập chặt chẽ và không được đưa trực tiếp vào HTML sink. Bản sanitize cũng chỉ được sử dụng trong ngữ cảnh đã xác định.

## 10. Kiểm thử nội dung sau mọi biến đổi

Test không nên chỉ kiểm tra output string ngay sau sanitizer. Cần kiểm tra trạng thái cuối cùng sau renderer, linkifier, DOM mutation, framework hydration và browser parsing.

| Giai đoạn | Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Trước sanitize | Markdown hoặc rich text sinh HTML | Renderer có thể tạo markup nhưng chưa được coi là an toàn |
| Sanitizer | Thẻ, thuộc tính và scheme ngoài allowlist | Bị loại bỏ hoặc biến đổi theo policy |
| Sau sanitize | Nối chuỗi hoặc template interpolation | Không có dữ liệu không tin cậy được thêm mà chưa kiểm tra |
| URL mutation | Thay `href`/`src` sau sanitize | Scheme, host và giá trị được kiểm tra theo policy |
| Attribute mutation | Thêm event handler hoặc thuộc tính mới | Bị từ chối; không xuất hiện trong DOM cuối |
| CSS mutation | Thêm `style`, selector hoặc custom property | Chỉ giá trị có kiểu/allowlist được chấp nhận |
| Decode/unescape | Decode entity rồi parse lại HTML | Không tạo node hoặc thuộc tính ngoài allowlist |
| Serialize/reparse | Chuyển qua parser/framework khác | DOM cuối vẫn tuân thủ policy |
| Hydration | Client framework cập nhật server-rendered HTML | Không tái đưa markup không tin cậy |
| Policy upgrade | Nâng sanitizer hoặc thay allowlist | Regression suite xác nhận hành vi mới |

Các assertion nên kiểm tra:

- Không có phần tử ngoài allowlist trong DOM cuối.
- Không có thuộc tính sự kiện hoặc thuộc tính không được phép.
- Mọi `href`, `src` và URL-bearing attribute đều tuân thủ scheme/host policy.
- Không có `style`, `srcdoc`, `srcset` hoặc custom attribute nếu policy không cho phép.
- Văn bản người dùng được giữ như text, không trở thành node hoặc attribute.
- Không có request tài nguyên ngoài dự kiến sau khi browser render.
- Mọi thay đổi nội dung đều làm mất trạng thái sanitize cũ cho tới khi được xử lý lại.

## 11. Ví dụ pipeline rich content hoàn chỉnh

Giả sử ứng dụng nhận nội dung Markdown, hỗ trợ liên kết và hiển thị trong trang bài viết. Pipeline có thể được tổ chức như sau:

```javascript
function prepareRichContent(untrustedMarkdown) {
  if (typeof untrustedMarkdown !== "string" ||
      untrustedMarkdown.length > MAX_CONTENT_LENGTH) {
    throw new Error("Invalid content");
  }

  // Bước tạo markup: output vẫn được xem là không tin cậy.
  const generatedHtml = markdownRenderer.render(untrustedMarkdown);

  // Bước cuối: kiểm tra toàn bộ markup và thuộc tính theo allowlist.
  return DOMPurify.sanitize(generatedHtml, richTextPolicy);
}

const finalHtml = prepareRichContent(request.body.content);
articleContent.innerHTML = finalHtml;
```

Trong triển khai thực tế, `MAX_CONTENT_LENGTH`, `markdownRenderer` và `richTextPolicy` phải được cấu hình theo sản phẩm. Renderer không được xem là sanitizer; output của nó vẫn không tin cậy. Sau khi gán `finalHtml` vào sink, không nối thêm chuỗi hoặc thay thuộc tính từ request. Nếu giao diện cần thêm nút hoặc metadata, tạo node riêng bằng DOM API và kiểm tra mọi giá trị theo kiểu và policy tương ứng.

## 12. Danh sách rà soát khi triển khai

- Có bước nào chạy sau sanitizer và làm thay đổi HTML, URL, thuộc tính hoặc cấu trúc DOM không?
- Markdown renderer, linkifier, syntax highlighter và template transform có chạy trước lần sanitize cuối không?
- Nếu có DOM mutation sau sanitize, mọi giá trị được thêm có được validation/allowlist theo đúng property không?
- Có tránh nối chuỗi, decode entity, unescape hoặc thay thế regex sau sanitization không?
- Kết quả sanitize có được dùng duy nhất tại HTML sink đã xác định không?
- Có tránh serialize/reparse hoặc chuyển fragment sang context parser khác không cần thiết không?
- Sanitizer và DOM implementation có được duy trì, cập nhật và cấu hình theo policy không?
- Trusted Types policy có thực sự gọi sanitizer và không tin cậy mọi chuỗi tùy ý không?
- Nội dung thay đổi có làm mất trạng thái sanitized/version cũ không?
- Test có kiểm tra DOM cuối cùng sau browser parsing và hydration không?
- Có kiểm tra URL, CSS, event handler và tài nguyên tải ngoài sau mọi bước biến đổi không?

Không cho phép nội dung thay đổi sau sanitize mà không kiểm tra là nguyên tắc bảo toàn ranh giới bảo mật của rich content. Hoàn tất biến đổi trước lần sanitize cuối, kiểm tra riêng mọi thay đổi DOM có kiểu và xác minh DOM sau khi trình duyệt parse giúp tránh việc một bước hậu xử lý vô tình đưa XSS trở lại.
