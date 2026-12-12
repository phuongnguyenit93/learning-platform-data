# Sanitize rich text trước khi render

Rich text cho phép người dùng tạo nội dung có định dạng như đoạn văn, tiêu đề, danh sách, trích dẫn và liên kết. Khác với văn bản thuần, rich text chứa markup mà trình duyệt sẽ phân tích thành cây DOM. Nếu ứng dụng đưa HTML do người dùng cung cấp vào trang mà không kiểm soát, markup có thể tạo script, event handler, URL nguy hiểm, nội dung nhúng hoặc cấu trúc làm thay đổi giao diện và hành vi của trang.

**Sanitize rich text trước khi render** là quy trình phân tích HTML không tin cậy bằng một HTML parser và chỉ giữ lại phần tử, thuộc tính, URL cùng cấu trúc được chính sách sản phẩm cho phép. Kết quả đã sanitize chỉ được đưa vào HTML fragment sink phù hợp. Nếu nội dung chỉ cần hiển thị như văn bản, dùng `textContent` hoặc auto-escaping của framework sẽ đơn giản và an toàn hơn.

Sanitization là một kiểm soát tại ranh giới diễn giải HTML. Nó không thay thế input validation, authorization, output encoding cho context khác hoặc kiểm soát tài nguyên. Bài học này trình bày cách thiết kế allowlist, chọn thời điểm sanitize, xử lý URL, lưu nội dung, tích hợp renderer và kiểm thử để rich text đáp ứng nhu cầu định dạng mà không mở rộng quyền thực thi trong browser.

## 1. Xác định đúng nhu cầu rich text

Trước khi chọn sanitizer, xác định người dùng thực sự cần những khả năng nào. Một ô bình luận có thể chỉ cần đoạn văn và xuống dòng; trình soạn thảo bài viết có thể cần tiêu đề, danh sách, trích dẫn và liên kết. Việc cho phép HTML tổng quát hoặc CSS tùy ý chỉ vì editor có thể xuất ra chúng sẽ mở rộng bề mặt tấn công và tăng độ khó kiểm thử.

| Nhu cầu sản phẩm | Cách biểu diễn phù hợp | Kiểm soát |
|---|---|---|
| Văn bản thuần | String | `textContent` hoặc template auto-escaping; không cần sanitizer HTML |
| Xuống dòng đơn giản | String với newline hoặc cấu trúc đoạn văn | Chuyển newline thành node/element do ứng dụng tạo; không thay newline bằng HTML nối chuỗi |
| Rich text cơ bản | HTML fragment giới hạn | Parser-based sanitizer với allowlist nhỏ |
| Liên kết trong bài viết | Phần tử `a` với `href` | Sanitizer kiểm tra URL, thêm chính sách scheme/host và thuộc tính điều hướng |
| Ảnh do người dùng chọn | Asset ID hoặc URL qua dịch vụ upload | Kiểm tra file, lưu trữ/proxy riêng và tạo URL do ứng dụng kiểm soát |
| HTML/CSS/SVG tùy ý | Nội dung có khả năng tạo hành vi phức tạp | Cần kiến trúc cách ly riêng; không mở rộng allowlist rich text thông thường |

Một policy tốt chỉ cho phép những gì sản phẩm cần. Ví dụ, nội dung bài viết có thể chỉ cần `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote`, `code` và `a`. Nếu cần bảng, tiêu đề hoặc ảnh, hãy thêm từng loại sau khi xác định thuộc tính và hành vi cần thiết.

## 2. Phân biệt sanitization với validation và output encoding

Ba cơ chế thường được nhắc cùng nhau nhưng giải quyết các câu hỏi khác nhau:

| Cơ chế | Câu hỏi | Ví dụ |
|---|---|---|
| Input validation | Dữ liệu có đúng định dạng, độ dài và miền giá trị nghiệp vụ không? | Tiêu đề tối đa 160 ký tự; ID theo định dạng UUID |
| HTML sanitization | Trong markup, phần tử, thuộc tính và URL nào được phép giữ lại? | Giữ `strong`, `em`, `a`; loại event handler và phần tử nhúng |
| Output encoding | Dữ liệu được biểu diễn an toàn trong context đầu ra nào? | Encode HTML text hoặc attribute; serialize JSON bằng thư viện |

Nếu nội dung là văn bản thuần, output encoding hoặc `textContent` là lựa chọn phù hợp. Nếu nội dung cần giữ một phần HTML, encode toàn bộ chuỗi sẽ làm markup hiển thị như văn bản; sanitizer mới là cơ chế chọn lọc cấu trúc được phép. Ngược lại, sanitizer HTML không làm chuỗi an toàn khi đưa vào JavaScript, CSS, URL, SQL hoặc shell.

Không dùng regex tự viết để xóa `script` hoặc các chuỗi có vẻ nguy hiểm. HTML có quy tắc tokenization, parsing, namespace và error recovery phức tạp. Một regex có thể bỏ sót event handler, URL scheme, markup lỗi hoặc cách browser tái cấu trúc node. Dùng thư viện sanitizer dựa trên HTML parser và được cập nhật thường xuyên.

## 3. Các thành phần HTML cần kiểm soát

Sanitizer cần đánh giá cấu trúc và ngữ nghĩa, không chỉ tên thẻ.

### 3.1. Phần tử

Một allowlist rich text cơ bản có thể bao gồm:

- Cấu trúc: `p`, `br`, `blockquote`.
- Nhấn mạnh: `strong`, `em`, `code`.
- Danh sách: `ul`, `ol`, `li`.
- Tiêu đề: một tập giới hạn như `h2`, `h3` nếu giao diện cần.
- Liên kết: `a` với URL đã kiểm tra.

Mặc định loại bỏ các phần tử không cần thiết như `script`, `iframe`, `object`, `embed`, `form`, `input`, `button`, `base`, `meta`, `template` và các phần tử nhúng nội dung. Nếu sản phẩm không cần SVG hoặc MathML, loại chúng khỏi policy; hai namespace này có bề mặt cú pháp và hành vi riêng.

### 3.2. Thuộc tính

Chỉ cho phép thuộc tính cần thiết trên đúng loại phần tử. Với liên kết, `href` và có thể `title` thường đủ. Không cho phép mọi thuộc tính trên mọi thẻ. Các event handler như `onclick`, `onerror`, `onload` và các thuộc tính `on...` phải bị loại bỏ.

Không cho phép `style` hoặc CSS tùy ý trong rich text thông thường. CSS có nhiều grammar và khả năng tham chiếu tài nguyên; một allowlist HTML đơn giản không phải CSS sanitizer. Nếu cần màu sắc hoặc căn lề, ưu tiên các class do ứng dụng quản lý hoặc một tập lựa chọn có schema riêng.

Các thuộc tính như `srcdoc`, `formaction`, `src`, `srcset`, `xlink:href`, `id`, `name`, `target` và `rel` cần được xem xét riêng vì chúng có thể tạo tài liệu lồng, tải tài nguyên, điều hướng hoặc ảnh hưởng cách ứng dụng truy cập DOM. Chỉ cho phép khi có nhu cầu và policy cụ thể.

### 3.3. URL và scheme

Một thẻ `a` có thể hợp lệ về cú pháp nhưng `href` vẫn dẫn tới scheme hoặc host không được phép. Sanitizer cần loại URL nguy hiểm và ứng dụng có thể cần chính sách chặt hơn cho sản phẩm.

Hãy xác định:

- Scheme được phép, ví dụ `https` và có thể `http`; `mailto` chỉ khi sản phẩm cần.
- URL tương đối được hiểu theo base nào.
- Có giới hạn hostname/origin hay không.
- Có cho phép URL chứa credentials, port hoặc fragment đặc biệt không.
- Có cho phép liên kết mở tab mới không; nếu có, kiểm soát `target` và `rel`.

Không kiểm tra URL bằng `startsWith('https')`, tìm chuỗi `javascript` hoặc regex tự chế. Dùng URL parser và allowlist. Cần nhớ rằng `https://trusted.example@attacker.example/` có hostname thực là `attacker.example`; kiểm tra chuỗi con không đủ.

### 3.4. DOM clobbering và thuộc tính định danh

Các `id` và `name` do người dùng kiểm soát có thể xung đột với tên mà ứng dụng dùng để truy cập DOM hoặc các thành phần biểu mẫu. Một số cách truy cập named property có thể bị ảnh hưởng bởi phần tử được chèn vào document. Nếu không cần ID/name trong rich text, hãy loại bỏ. Nếu cần anchor nội bộ, tạo ID theo quy tắc ứng dụng và tránh dựa vào global named properties.

## 4. Dùng sanitizer dựa trên parser và allowlist

Sanitizer phải parse HTML fragment, áp dụng policy và tạo kết quả mới. Không thực hiện chuỗi thay thế sau khi sanitize theo cách có thể tái tạo markup hoặc attribute nguy hiểm.

### 4.1. Ví dụ với DOMPurify

Ví dụ JavaScript/TypeScript sau minh họa rich text đơn giản. DOMPurify là thư viện sanitizer HTML dựa trên DOM; cần giữ thư viện được cập nhật và kiểm thử trên môi trường browser/server mà ứng dụng sử dụng.

```ts
import DOMPurify from 'dompurify';

const richTextPolicy = {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'blockquote', 'code', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed', 'svg', 'math'],
  FORBID_ATTR: ['style']
};

export function sanitizeRichText(untrustedHtml: string): string {
  return DOMPurify.sanitize(untrustedHtml, richTextPolicy);
}

const cleanFragment = sanitizeRichText(rawHtmlFromEditor);
richTextContainer.innerHTML = cleanFragment;
```

Ví dụ này chỉ là policy khởi đầu. Cần xác minh DOMPurify version và cấu hình đang dùng, đặc biệt cách xử lý URI. Mặc định của thư viện có kiểm tra URI nguy hiểm; nếu sản phẩm yêu cầu allowlist scheme hoặc host hẹp hơn, hãy bổ sung URL policy bằng URL parser/hook được thiết kế và kiểm thử riêng. Không nới `ALLOWED_ATTR` hoặc bật `style` chỉ để giữ lại mọi thứ editor tạo ra.

`innerHTML` trong ví dụ chỉ nhận kết quả sanitizer theo policy dành cho HTML fragment. Không đưa `rawHtmlFromEditor` trực tiếp vào sink. Nếu nội dung chỉ là văn bản, dùng `textContent` và bỏ hẳn đường `innerHTML`.

### 4.2. Kiểm soát URL chặt hơn

Nếu chỉ cho phép liên kết web đến một số origin, có thể xử lý URL trong một bước policy riêng. Ý tưởng là parse bằng URL API, chuẩn hóa theo base URL xác định và so sánh `protocol`/`origin`, thay vì tìm chuỗi trong raw input.

```ts
function isAllowedRichTextHref(rawHref: string, baseUrl: string): boolean {
  try {
    const url = new URL(rawHref, baseUrl);
    const allowedOrigins = new Set([
      new URL(baseUrl).origin,
      'https://docs.example.test'
    ]);

    if (url.protocol !== 'https:' && url.protocol !== 'http:') {
      return false;
    }
    if (url.username !== '' || url.password !== '') {
      return false;
    }
    return allowedOrigins.has(url.origin);
  } catch {
    return false;
  }
}
```

Đây là hàm policy minh họa, chưa tự tích hợp vào DOMPurify. Trong ứng dụng, nối logic tương đương vào sanitizer hook hoặc một bước xử lý cấu trúc trước khi tạo fragment cuối; không chạy regex thay thế trên HTML string. Thay `example.test` và base URL bằng cấu hình thật. Nếu sản phẩm cho phép mọi HTTPS host, hãy ghi rõ quyết định đó và cân nhắc cảnh báo domain đích cho người dùng.

### 4.3. Tránh cấu hình sanitizer dùng chung không rõ context

Một sanitizer instance có thể được dùng bởi nhiều tính năng với nhu cầu khác nhau. Nếu một màn hình nới allowlist cho ảnh hoặc style, màn hình khác có thể vô tình nhận cùng policy rộng hơn. Tạo policy riêng theo loại nội dung và context, đặt tên rõ ràng, kiểm thử từng policy và hạn chế nơi có thể gọi API trả HTML đã sanitize.

Không tạo hàm tổng quát như `sanitize(value, mode)` mà mode có thể do client chọn. Tốt hơn là API theo mục đích, ví dụ `sanitizeArticleBody()` hoặc `sanitizeCommentRichText()`, mỗi API có allowlist cố định ở phía server.

## 5. Chọn thời điểm sanitize và quản lý nội dung đã lưu

Có hai cách phổ biến: sanitize khi nhận/lưu nội dung hoặc sanitize khi đọc/render. Mỗi cách có trade-off riêng; điều quan trọng là raw HTML không bao giờ được render trực tiếp và mọi HTML sink phải nhận kết quả từ policy hiện hành.

| Chiến lược | Ưu điểm | Điều cần kiểm soát |
|---|---|---|
| Sanitize khi ghi | Có thể lưu representation đã giới hạn; nhiều renderer dùng lại kết quả | Policy/version phải được ghi nhận; cần tái xử lý khi sanitizer có bản vá hoặc allowlist đổi |
| Sanitize khi render | Có thể áp dụng policy mới cho nội dung cũ; giữ raw input cho audit nếu cần | Mọi sink phải gọi cùng sanitizer; tránh endpoint render quên bước |
| Lưu raw và sanitized riêng | Hỗ trợ audit và tái sanitize | Raw content phải được bảo vệ, phân quyền và không bao giờ render trực tiếp |

Nếu lưu bản đã sanitize, hãy lưu metadata phiên bản sanitizer và policy để biết nội dung được xử lý bằng quy tắc nào. Khi phát hiện lỗ hổng trong thư viện hoặc thay đổi allowlist, có thể chạy lại từ raw content nếu được phép lưu. Nếu không lưu raw, hãy đánh giá tác động trước khi thay đổi policy vì không thể tái tạo các phần đã bị loại bỏ.

### 5.1. Không tin dữ liệu đã sanitize từ nguồn khác

HTML lấy từ database, cache, CMS, message queue hoặc service nội bộ vẫn có thể bắt nguồn từ người dùng. Việc dữ liệu được lưu hoặc truyền qua một hệ thống nội bộ không làm nó trở nên an toàn. Nếu một service upstream khẳng định nội dung đã sanitize, consumer cần biết policy, phiên bản, context và tính toàn vẹn của representation trước khi dựa vào khẳng định đó.

Không dùng cờ `trusted=true` trong JSON/XML hoặc một cột database làm bằng chứng đủ. Trusted marker nên được tạo trong process có kiểm soát sau khi sanitizer phù hợp đã chạy. Nếu nhiều service chia sẻ HTML, xác định service nào sở hữu policy và cách consumer xác minh kết quả.

### 5.2. Không biến đổi sau sanitization

Các bước sau có thể làm mất bảo đảm của sanitizer:

- Nối thêm chuỗi chưa sanitize vào fragment.
- Decode entity hoặc percent-encoding theo một cách làm thay đổi cấu trúc.
- Thay thế `href`, `src`, `style` hoặc attribute bằng string operation.
- Chuyển fragment qua parser/serializer khác có hành vi khác.
- Chèn dữ liệu mới vào HTML string sau khi đã sanitize.

Nếu phải biến đổi nội dung, hãy thao tác trên DOM có cấu trúc bằng API an toàn rồi sanitize lại toàn bộ fragment cuối trước khi render. Không xem một chuỗi đã từng sanitize là trusted vĩnh viễn sau mọi phép biến đổi.

## 6. Render kết quả trong đúng HTML context

Kết quả sanitizer được tạo cho HTML fragment context. Hãy đưa nó vào một container chuyên biệt, không đặt nó trong JavaScript string, CSS, URL, HTML attribute hoặc một context khác.

Với React, có thể đóng gói sink trong component riêng:

```tsx
type SanitizedRichTextProps = {
  html: string; // Giá trị chỉ được truyền từ sanitizer nội bộ.
};

function SanitizedRichText({ html }: SanitizedRichTextProps) {
  return <div className="rich-text" dangerouslySetInnerHTML={{ __html: html }} />;
}
```

TypeScript `string` trong ví dụ chưa tự chứng minh giá trị đã sanitize. Trong codebase lớn, nên dùng wrapper/type brand như `SanitizedHtmlFragment`, chỉ tạo được qua module sanitizer. Tuy vậy, type brand là hỗ trợ compile-time; vẫn cần kiểm soát runtime và code review.

Với template server-side, giữ autoescape bật cho mọi biến thông thường. Chỉ dùng cú pháp raw/safe tại vị trí render fragment đã sanitize. Không tắt autoescape toàn template hoặc toàn ứng dụng để hỗ trợ một trường rich text.

### 6.1. Không tái sử dụng HTML fragment ở context khác

Không đưa fragment đã sanitize vào:

- JavaScript hoặc inline event handler.
- CSS declaration, selector hoặc stylesheet.
- URL, redirect hoặc HTTP header.
- SQL, shell command hoặc log.
- HTML attribute như `title`, `data-*` hoặc `srcdoc`.

Nếu cần dùng một phần nội dung như label, trích text bằng API DOM rồi hiển thị qua text sink. Nếu cần URL, lấy giá trị URL riêng và validate bằng URL parser. Mỗi output context có policy riêng.

### 6.2. Liên kết mở tab mới

Nếu policy cho phép `target="_blank"`, ứng dụng nên kiểm soát `rel` phù hợp, thường gồm `noopener` và có thể `noreferrer` theo yêu cầu riêng tư. Không cho rich text tự quyết định mọi thuộc tính điều hướng. Một lựa chọn khác là loại `target` khỏi allowlist và để ứng dụng quyết định hành vi mở liên kết.

## 7. Ảnh, media và tài nguyên ngoài

Ảnh và media làm rich text phức tạp hơn vì chúng có thể tải tài nguyên từ domain ngoài, tiết lộ IP/referrer hoặc đưa nội dung không mong muốn vào trang.

Nếu cần ảnh trong bài viết, cân nhắc quy trình upload riêng:

1. Nhận file upload qua endpoint có giới hạn kích thước và loại file.
2. Kiểm tra nội dung file bằng signature/content inspection, không chỉ tin extension hoặc `Content-Type` do client gửi.
3. Decode và re-encode ảnh bằng thư viện phù hợp; loại metadata không cần thiết.
4. Lưu ảnh trong object storage hoặc origin riêng với quyền và content type kiểm soát.
5. Tạo asset ID/URL do server quản lý; sanitizer chỉ giữ tham chiếu ảnh thuộc nguồn được phép.

Không cho phép `iframe`, `object`, `embed`, SVG tùy ý hoặc `srcdoc` chỉ vì editor hỗ trợ embed. Nếu sản phẩm thực sự cần video/iframe, dùng provider allowlist, origin riêng, sandbox, CSP và một component nhúng do ứng dụng tạo. Không để HTML raw quyết định mọi quyền của iframe.

## 8. Phòng vệ bổ sung

Sanitizer cần kết hợp với các lớp phòng vệ khác:

- **Autoescaping:** giữ mặc định cho dữ liệu text ở các template.
- **CSP:** giới hạn nguồn script, style, image, frame và các tài nguyên; tránh `unsafe-inline` khi có thể. CSP không thay thế sanitizer.
- **Trusted Types:** trên browser hỗ trợ, yêu cầu kiểu trusted ở sink như `innerHTML`; policy tạo kiểu phải gọi sanitizer đáng tin cậy.
- **Origin isolation:** phục vụ nội dung upload hoặc nội dung nhúng phức tạp từ origin riêng nếu cần giảm tác động khi có lỗi.
- **Authorization:** kiểm tra ai được tạo, sửa, xem và xuất bản nội dung; quyền biên tập không thay thế sanitizer.
- **Resource limits:** giới hạn kích thước HTML, độ sâu node, số phần tử và thời gian xử lý để tránh tiêu thụ tài nguyên quá mức.
- **Dependency maintenance:** cập nhật sanitizer và parser, theo dõi advisory, chạy regression trước khi triển khai.

Không dùng CSP, Trusted Types hoặc quyền quản trị làm lý do để đưa raw HTML vào DOM. Mỗi lớp bảo vệ một phần rủi ro khác nhau.

## 9. Kiểm thử sanitizer và renderer

Kiểm thử phải xác minh DOM cuối cùng và hành vi của browser, không chỉ tìm chuỗi `script` trong output. Một sanitizer có thể loại bỏ chuỗi nhìn thấy nhưng vẫn để lại event handler, URL hoặc cấu trúc nguy hiểm khác.

### 9.1. Bộ ca kiểm thử nội dung

| Nhóm | Input/điều kiện | Kết quả mong đợi |
|---|---|---|
| Markup hợp lệ | Đoạn văn, nhấn mạnh, danh sách, trích dẫn | Giữ cấu trúc được allowlist và render đúng |
| Phần tử bị cấm | Script, iframe, object, embed, form, style | Bị loại bỏ hoặc xử lý theo policy; không tạo hành vi ngoài ý muốn |
| Event handler | Thuộc tính `on...` trên phần tử | Thuộc tính bị loại bỏ |
| URL scheme | Scheme thực thi, URL lỗi, URL có credentials | Không giữ URL ngoài policy |
| URL host | Host không được phép hoặc redirect ngoài dự kiến | Bị từ chối hoặc xử lý theo chính sách điều hướng |
| Malformed HTML | Tag lồng sai, comment, entity, attribute trùng | Kết quả DOM vẫn tuân thủ allowlist |
| Namespace | SVG/MathML khi không được hỗ trợ | Không tạo node/attribute ngoài policy |
| DOM clobbering | ID/name trùng với định danh ứng dụng | Không ảnh hưởng cách truy cập DOM của ứng dụng |
| Mutation sau sanitize | Nối chuỗi hoặc thay attribute sau sanitize | Test phát hiện thay đổi và yêu cầu sanitize lại |
| Stored content | HTML đọc từ database/CMS/cache | Luôn đi qua policy hiện hành trước khi render |
| Resource loading | Image/font/frame URL ngoài allowlist | Không phát sinh request ngoài dự kiến |
| Resource exhaustion | HTML quá lớn hoặc lồng quá sâu | Bị giới hạn hoặc từ chối an toàn |

### 9.2. Kiểm thử tích hợp browser

Với mỗi fragment:

1. Sanitize bằng đúng policy production.
2. Render vào đúng HTML fragment sink.
3. Đọc DOM tree sau khi browser parse.
4. Kiểm tra danh sách tag và attribute còn lại có nằm trong allowlist.
5. Kiểm tra URL sau khi parse và không có scheme/host ngoài policy.
6. Theo dõi console, DOM mutation và network requests.
7. Chạy trên browser engine/phiên bản trong ma trận hỗ trợ.

Đặc biệt kiểm thử parser edge cases và mutation XSS: browser có thể chuẩn hóa hoặc sửa markup lỗi theo cách khác với kỳ vọng của code xử lý. Dùng test suite của sanitizer và bổ sung regression cases từ các lỗi đã từng gặp.

### 9.3. Kiểm soát thay đổi policy

Khi thay đổi allowlist hoặc nâng cấp sanitizer:

- Review diff cấu hình như một thay đổi bảo mật.
- Chạy lại toàn bộ corpus rich text cũ và test XSS.
- So sánh DOM đầu ra trước/sau để phát hiện markup được phép bị mất hoặc nội dung nguy hiểm được giữ lại.
- Xác định có cần tái sanitize dữ liệu đã lưu không.
- Theo dõi lỗi render và request tài nguyên ngoài dự kiến sau triển khai.

## 10. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Render HTML thô từ editor | XSS qua phần tử, thuộc tính hoặc URL độc hại | Sanitize bằng parser và allowlist trước khi render |
| Dùng regex để xóa tag | Bỏ sót parser edge cases và event handler | Dùng sanitizer HTML được duy trì |
| Allowlist quá rộng | Tăng bề mặt XSS, resource loading và DOM manipulation | Chỉ cho phép markup sản phẩm cần |
| Cho phép `style`/SVG/iframe tùy ý | Thêm grammar và hành vi phức tạp ngoài policy cơ bản | Loại bỏ hoặc thiết kế policy/cách ly riêng |
| Chỉ kiểm tra thẻ `script` | Bỏ sót event handler và URL nguy hiểm | Kiểm tra tag, attribute, URI và namespace |
| Tin HTML từ database/CMS | Nội dung lưu trữ vẫn có thể bắt nguồn từ người dùng | Sanitize tại ranh giới render hoặc lưu bản có version policy |
| Nối chuỗi sau sanitization | Kết quả cuối chứa nội dung chưa được kiểm tra | Dựng fragment có cấu trúc hoặc sanitize lại toàn bộ |
| Dùng HTML sanitizer cho JavaScript/URL | Sai context, không ngăn injection ở parser khác | Dùng serializer/encoder/validator đúng context |
| Không cập nhật sanitizer | Lỗi đã biết tiếp tục ảnh hưởng nội dung cũ | Theo dõi advisory, cập nhật và regression |

## 11. Checklist triển khai

- [ ] Đã xác định rõ trường nào là text và trường nào thực sự cần rich HTML.
- [ ] Văn bản thuần dùng `textContent` hoặc template autoescaping.
- [ ] Rich HTML được parse và sanitize bằng thư viện được duy trì.
- [ ] Allowlist chỉ gồm phần tử và thuộc tính cần thiết cho sản phẩm.
- [ ] Event handler, phần tử nhúng và CSS tùy ý bị loại bỏ nếu không có policy riêng.
- [ ] URL được kiểm tra bằng parser và scheme/host allowlist theo yêu cầu.
- [ ] Không dùng regex để sanitize HTML.
- [ ] Kết quả sanitizer chỉ đi vào HTML fragment sink phù hợp.
- [ ] Không nối, decode hoặc biến đổi nội dung sau sanitization mà không xử lý lại.
- [ ] Raw content từ database/CMS/cache vẫn được coi là không tin cậy.
- [ ] Có version policy và kế hoạch tái sanitize khi thư viện hoặc allowlist thay đổi.
- [ ] Upload/media dùng pipeline kiểm tra file và origin/resource policy riêng.
- [ ] CSP, Trusted Types và origin isolation được dùng như lớp bổ sung khi phù hợp.
- [ ] Có test cho malformed HTML, event handler, URL nguy hiểm, mutation XSS và resource loading.
- [ ] Log không chứa toàn bộ rich text hoặc dữ liệu nhạy cảm không cần thiết.

Sanitize rich text trước khi render là bước bắt buộc khi sản phẩm muốn trình duyệt diễn giải một tập HTML do nguồn không tin cậy cung cấp. Hãy dùng parser-based sanitizer, allowlist nhỏ theo nhu cầu, kiểm tra URL và thuộc tính, giữ kết quả trong đúng HTML fragment sink và quản lý vòng đời policy. Với văn bản thuần, tiếp tục dùng text sink/autoescaping. Sự phân biệt này giúp ứng dụng hỗ trợ nội dung có định dạng mà vẫn kiểm soát được XSS, tải tài nguyên và các thay đổi DOM ngoài dự kiến.
