# Sanitize rich text: làm sạch HTML có định dạng để ngăn XSS và HTML injection

Một ứng dụng cho phép người dùng viết mô tả sản phẩm, bình luận, nội dung email, ghi chú hỗ trợ hoặc tài liệu có định dạng thường cần hỗ trợ **in đậm, in nghiêng, danh sách, trích dẫn và liên kết**. Nếu chỉ lưu văn bản thuần, mọi nội dung có thể được hiển thị an toàn bằng text node. Nhưng khi cần rich text, ứng dụng có thể nhận HTML hoặc chuyển Markdown/editor document thành HTML để hiển thị.

HTML không chỉ mô tả hình thức. Một số phần tử, thuộc tính, URL scheme và cách nhúng nội dung có thể kích hoạt JavaScript, tải tài nguyên bên ngoài, thao túng biểu mẫu, thay đổi DOM hoặc ảnh hưởng đến giao diện. Khi HTML do người dùng kiểm soát được đưa vào trang mà không có chính sách xử lý phù hợp, rủi ro thường gặp là **Cross-Site Scripting (XSS)** hoặc **HTML injection**.

**Sanitize rich text** là quá trình phân tích một tài liệu hoặc HTML fragment không tin cậy, **chỉ giữ lại những cấu trúc được cho phép**, loại bỏ hoặc sửa các phần tử, thuộc tính và giá trị nguy hiểm, rồi xuất nội dung đủ an toàn cho **ngữ cảnh hiển thị đã định**.

Bài này thuộc chương **XSS và HTML injection** của module phòng chống injection. Trọng tâm là lựa chọn giữa **plain text, rich-text document model và HTML**, thiết kế **allowlist policy**, sử dụng HTML sanitizer đã được duy trì, quản lý URL/ảnh/CSS, xử lý client-side và server-side, kiểm thử theo ngữ cảnh và các lớp phòng vệ bổ sung như CSP và Trusted Types.

> **Nguyên tắc cốt lõi:** Không dùng chuỗi HTML từ nguồn không tin cậy như DOM có quyền thực thi. Nếu chức năng chỉ cần văn bản, hãy render như văn bản. Nếu chức năng cần định dạng, chỉ cho phép một **tập markup tối thiểu có chủ đích**, sanitize bằng bộ phân tích HTML thật và kiểm tra ở nơi nội dung đi vào HTML sink.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khác biệt giữa **HTML escaping**, **HTML sanitization**, **Markdown rendering**, **URL validation** và **output encoding theo ngữ cảnh**.
- Nhận diện các sink như **innerHTML**, **insertAdjacentHTML**, **document.write**, **dangerouslySetInnerHTML**, **v-html** và các API render HTML khác.
- Xây dựng một **rich-text allowlist** cho tag, attribute, URL scheme, nội dung media và giới hạn kích thước.
- Dùng thư viện sanitizer được duy trì như **DOMPurify** trong đúng môi trường và hiểu các giới hạn của nó.
- Thiết kế pipeline nhận dữ liệu từ editor, Markdown, paste HTML, API, database, queue và email mà không để dữ liệu bị compile hoặc reparse ngoài ý định.
- Phân biệt rủi ro **stored XSS**, **reflected XSS**, **DOM-based XSS**, **mutation XSS**, **DOM clobbering**, **CSS/URL abuse** và **second-order injection**.
- Kiểm thử payload HTML, event handler, URL, SVG/MathML, DOM mutation, Unicode, encoding, liên kết và dữ liệu cross-tenant trên fixture cô lập.
- Kết hợp sanitization với **CSP**, **Trusted Types**, kiểm soát upload, phân quyền, giới hạn tài nguyên và giám sát mà không coi những lớp ấy là thay thế cho sanitizer.

## 2. Rich text là gì và vì sao rủi ro?

**Plain text** là chuỗi ký tự không yêu cầu trình duyệt diễn giải như markup. Ví dụ:

~~~text
Xin chào, <b>Minh</b>!
~~~

Nếu hiển thị bằng **textContent**, toàn bộ ký tự, kể cả dấu nhỏ hơn, sẽ xuất hiện như văn bản.

**Rich text** có thể mô tả nội dung và cách trình bày:

~~~html
<p>Xin chào, <strong>Minh</strong>!</p>
<ul>
  <li>Mục thứ nhất</li>
  <li>Mục thứ hai</li>
</ul>
~~~

Đây là HTML fragment hữu ích cho người dùng. Nhưng khi ứng dụng hỗ trợ tùy ý mọi HTML, dữ liệu có thể chứa cả những khả năng mà chức năng “viết bài có định dạng” không cần, ví dụ script, event handler, frame, form, style hoặc URL nguy hiểm.

### 2.1. Nội dung có định dạng không đồng nghĩa HTML tùy ý

| Nhu cầu người dùng | Khả năng cần thiết | Khả năng thường không cần |
| --- | --- | --- |
| Viết bình luận | Paragraph, strong, em, list | Script, iframe, form, object |
| Viết tài liệu nội bộ | Heading, list, quote, code, link | JavaScript event handler |
| Mô tả sản phẩm | Text formatting, link theo policy | Custom CSS và embedded script |
| Email thông báo | Markup đơn giản từ template tin cậy | Raw HTML do user tự điều khiển |
| Ghi chú hỗ trợ | Inline formatting, code block | Tải file/mạng từ HTML tùy ý |
| Biên tập trang CMS | Rich schema và asset được quản lý | Expose toàn bộ DOM/runtime mặc định |

Nếu nghiệp vụ không có yêu cầu thật sự về custom HTML, **đừng mở khả năng custom HTML**. Một editor có thanh công cụ in đậm và danh sách có thể lưu cấu trúc document thay vì nhận mọi tag HTML.

### 2.2. HTML được lưu trong database vẫn không đáng tin

Một trường **descriptionHtml** trong database có thể có nguồn gốc từ người dùng, partner, webhook hoặc tài liệu import. Việc dùng prepared statement khi lưu chỉ bảo vệ **SQL sink**; nó không làm HTML an toàn khi render về sau.

Ví dụ luồng stored XSS:

~~~text
User tạo bài viết có HTML
  → API lưu chuỗi vào database
  → nhân viên mở trang quản trị
  → frontend đưa chuỗi vào innerHTML
  → trình duyệt diễn giải HTML theo quyền trang
~~~

Đây là **stored XSS** nếu markup có khả năng thực thi JavaScript trong trình duyệt. Dùng từ “đã lưu trong hệ thống” không phải tiêu chí đáng tin cậy.

## 3. Phân biệt sanitize, escape và encode

Ba thao tác này thường bị trộn lẫn trong review bảo mật.

### 3.1. HTML escaping khi không cần định dạng

Nếu một ô chỉ hiển thị tên khách hàng, dùng text node:

~~~javascript
const label = document.querySelector("#customer-name");
label.textContent = customerName;
~~~

Trình duyệt coi **customerName** là văn bản, không parse thành HTML.

Trong React:

~~~jsx
function CustomerName({ name }) {
  return <span>{name}</span>;
}
~~~

React thông thường escape string khi đưa vào JSX text content. Không cần gọi HTML sanitizer cho một trường tên chỉ hiển thị text. Dùng **innerHTML** chỉ để hiển thị tên là tăng bề mặt rủi ro không cần thiết.

### 3.2. HTML sanitization khi cần giữ định dạng

Giả sử nội dung là:

~~~html
<p>Xin chào <strong>Minh</strong>.</p>
~~~

Nếu escape toàn bộ chuỗi, người dùng sẽ nhìn thấy cả dấu **<** và **>**, định dạng bị mất. Với rich text, ứng dụng cần parse HTML và giữ những tag được cho phép.

Một sanitizer phù hợp có thể giữ **p** và **strong**, đồng thời loại bỏ script, event handler, URL nguy hiểm và cấu trúc không được phép.

**Sanitizer không có nhiệm vụ biến mọi input thành chuỗi rỗng hoặc xóa hết markup.** Mục tiêu là giữ tập định dạng mà sản phẩm đã công bố, không trao thêm khả năng thực thi.

### 3.3. Contextual output encoding

Một giá trị có thể đi vào nhiều ngữ cảnh:

| Ngữ cảnh đích | Ví dụ | Xử lý ưu tiên |
| --- | --- | --- |
| HTML text node | Nội dung span hoặc p | **textContent** hoặc template autoescape |
| HTML rich fragment | Nội dung bài viết có tag | HTML sanitizer + sink đã kiểm soát |
| HTML attribute | Giá trị title hoặc data-* | API DOM setAttribute đúng tên và loại attribute |
| URL | Thuộc tính href/src | URL parser, policy scheme/host và encoding phù hợp |
| JavaScript | Dữ liệu trong script | Tránh nội suy; dùng JSON serialization/API an toàn |
| CSS | style hoặc stylesheet | Tránh CSS tùy ý; map lựa chọn sang class |
| SQL | Dữ liệu lưu rich text | Prepared statement/bind value |
| Shell | Tên file của asset | Không dùng shell; argument array và path an toàn |

**Một HTML fragment đã sanitize không tự an toàn trong JavaScript string, CSS, URL, shell hoặc SQL text.** Mỗi sink có ranh giới và phương pháp bảo vệ riêng.

### 3.4. Sanitization không phải validation nghiệp vụ

Một rich-text fragment không có script vẫn có thể quá dài, chứa thông tin ngoài quyền, liên kết giả mạo hoặc spam. Cần thêm:

- Giới hạn độ dài, số node, độ sâu;
- Xác minh người dùng được sửa tài liệu;
- Kiểm tra loại nội dung và vị trí hiển thị;
- Chính sách moderation và liên kết;
- Giới hạn file/media và quota;
- Xử lý output theo từng ngữ cảnh.

## 4. Trust boundary và pipeline rich text

~~~mermaid
flowchart TD
    A["Editor, Markdown, paste HTML,<br/>API, partner hoặc saved content"] --> B["Parse/schema validation<br/>size, type, ownership"]
    B --> C{"Nhu cầu hiển thị?"}
    C --> D["Plain text<br/>textContent / JSX text"]
    C --> E["Rich-text JSON schema<br/>renderer do server/app sở hữu"]
    C --> F["HTML fragment<br/>parse và sanitize allowlist"]
    E --> G["DOM/HTML an toàn theo policy"]
    F --> G
    G --> H["Kiểm tra URL, asset,<br/>context và CSP"]
    H --> I["HTML sink đã kiểm soát<br/>browser/email/PDF"]
    X["Nguy cơ: innerHTML trực tiếp,<br/>reparse/mutate sau sanitize"] -.-> I
~~~

Ở mỗi pipeline, cần hỏi:

1. Ai kiểm soát **source**: người dùng, đối tác, editor, dữ liệu import, AI-generated content hay developer?
2. Content đang ở **text**, **Markdown**, **editor JSON**, hay **HTML**?
3. Có thao tác nào làm nó trở thành HTML **sau** bước sanitize không?
4. Chính sách cho phép tag/attribute/URL gì và vì sao?
5. Sanitizer và HTML parser chạy ở môi trường nào: browser, Node.js, email renderer hay PDF converter?
6. Có helper hoặc plugin editor tự tạo **raw HTML** không?
7. Có **DOM mutation**, string concatenation, link rewriting hoặc syntax highlighting sau khi sanitize không?
8. Dữ liệu có được hiển thị trong tenant hoặc vai trò người dùng khác không?
9. Có thể xảy ra XSS khi ứng dụng nâng cấp thư viện, browser, DOM implementation hoặc sanitizer không?

## 5. Thiết kế chính sách allowlist cho rich text

Cách bảo vệ hiệu quả nhất là chọn **tập khả năng tối thiểu** theo nghiệp vụ, thay vì xóa vài tên tag hoặc attribute thường thấy trong payload.

### 5.1. Một policy tối thiểu

Ví dụ cho ứng dụng ghi chú chỉ hỗ trợ:

| Nhóm | Tag được phép | Ý nghĩa |
| --- | --- | --- |
| Paragraph | **p**, **br** | Đoạn và xuống dòng |
| Inline formatting | **strong**, **em**, **u**, **s** | Đậm, nghiêng, gạch chân, gạch ngang |
| Danh sách | **ul**, **ol**, **li** | List |
| Trích dẫn | **blockquote** | Quote |
| Code | **code**, **pre** | Văn bản mã nguồn không thực thi |
| Liên kết | **a** | Chỉ href theo URL policy |
| Heading | **h2**, **h3** nếu cần | Tiêu đề phụ |

Một whitelist attribute có thể chỉ gồm **href** và **title** cho link. Không cho **style**, **on...**, **srcdoc**, **id/name** hoặc arbitrary custom attributes nếu sản phẩm không cần.

**Lưu ý:** Allowlist tag không tự an toàn nếu attribute vẫn tự do. Ví dụ tag **a** tương đối bình thường nhưng **href** vẫn cần kiểm tra scheme. Một tag hợp lệ cũng không nên có event handler.

### 5.2. Những cấu trúc nên tránh trong rich text thông thường

| Loại cấu trúc | Vì sao thường không cần |
| --- | --- |
| **script** | Có thể thực thi JavaScript |
| **iframe** | Có khả năng nhúng nội dung/nguồn ngoài |
| **object**, **embed** | Nhúng tài nguyên có hành vi phức tạp |
| **form**, **input**, **button** | Có thể tạo tương tác giả mạo, DOM clobbering |
| **style**, **link** | Thay đổi CSS hoặc tải stylesheet ngoài |
| **svg**, **math** | Có grammar/attribute/namespace phức tạp |
| **video**, **audio**, **source** | Có network/media surface lớn |
| **img** | Có request tới tài nguyên ngoài, kích thước/URL/metadata |
| Inline **style** | CSS có khả năng ảnh hưởng bố cục và UI |
| **onload**, **onclick**, các thuộc tính event | Kết nối markup với event handler |
| **srcdoc**, **data:** hoặc URI ngoài policy | Có thể nhúng/tải nội dung ngoài ý định |
| **id**, **name** không kiểm soát | Có thể gây DOM clobbering hoặc xung đột |
| Custom elements | Hành vi phụ thuộc JavaScript của ứng dụng |

Không phải mọi tag trong bảng đều nguy hiểm trong mọi browser/context. Điểm quan trọng là **rich text thông thường không cần những khả năng đó**, nên loại bỏ theo nguyên tắc least capability.

### 5.3. Tag/attribute allowlist khác blacklist

Blacklist kiểu “xóa **script** và mọi chuỗi **onerror**” dễ sai vì HTML parser hỗ trợ encoding, entity, namespace, attribute biến thể, malformed markup và cấu trúc lồng nhau. Một regex đơn giản khó mô phỏng được browser parser.

**Dùng sanitizer có HTML parser thật** và policy allowlist. Kể cả khi code có một regex tìm từ khóa đáng ngờ để ghi telemetry, nó không được xem là lớp bảo vệ chính.

### 5.4. Policy phụ thuộc từng use case

Một forum chỉ hỗ trợ text formatting có thể không cho **img**. Một trình soạn tài liệu cần hình ảnh có thể cho image nhưng chỉ từ **asset IDs** được server cấp, thay vì mở thuộc tính **src** tùy ý.

Một CMS quản trị nội bộ cần custom embed có thể sử dụng thành phần được thiết kế riêng, ví dụ **videoId** từ provider allowlist, render bằng component backend đã kiểm soát. Không có nghĩa tất cả người dùng được tự nhập iframe HTML.

## 6. Ví dụ DOMPurify: sanitize HTML fragment trên trình duyệt

**DOMPurify** là một thư viện HTML sanitizer được dùng phổ biến cho nội dung HTML/SVG/MathML không tin cậy. Trong bài toán này, ta chỉ cho phép một subset HTML rất nhỏ, không bật SVG/MathML và không hỗ trợ CSS tùy ý.

Ví dụ JavaScript:

~~~javascript
import DOMPurify from "dompurify";

const RICH_TEXT_POLICY = Object.freeze({
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "u", "s",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "h2", "h3", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
});

function sanitizeRichHtml(input) {
  if (typeof input !== "string") {
    throw new TypeError("rich text must be a string");
  }
  if (new TextEncoder().encode(input).length > 20_000) {
    throw new RangeError("rich text exceeds input budget");
  }

  return DOMPurify.sanitize(input, RICH_TEXT_POLICY);
}

const rawHtml = '<p>Xin chào <strong>Minh</strong></p>';
const cleanHtml = sanitizeRichHtml(rawHtml);

const container = document.querySelector("#article-content");
container.innerHTML = cleanHtml;
~~~

### 6.1. Tại sao đây là hướng tiếp cận hợp lý?

- **Input có kiểu string**; không nhận object tùy ý hoặc ngầm chuyển giá trị thành source.
- **Input size** được giới hạn trước khi parse để giảm một số rủi ro tài nguyên.
- **ALLOWED_TAGS** chỉ có tag định dạng cần thiết.
- **ALLOWED_ATTR** chỉ giữ thuộc tính của chức năng liên kết, không có event handler hoặc style.
- **DOMPurify** parse markup và xử lý thuộc tính/URL theo các quy tắc sanitizer, thay vì dùng regex tùy biến.
- **innerHTML** chỉ nhận HTML đã sanitize dưới một chính sách cụ thể.

**Hạn chế quan trọng:** Bài này minh họa một cấu hình DOMPurify, không phải chứng nhận mọi HTML đầu vào hoặc mọi phiên bản browser/DOM implementation đều an toàn. Cần sử dụng phiên bản thư viện đang được duy trì, kiểm thử policy và áp thêm kiểm soát theo use case.

### 6.2. Đừng hiểu nhầm ALLOWED_ATTR như danh sách URL policy đầy đủ

Cho phép **href** không có nghĩa mọi giá trị **href** đều hợp lệ. DOMPurify có cơ chế xử lý URI để chặn những scheme không an toàn theo cấu hình mặc định và phiên bản thư viện.

Nếu sản phẩm chỉ cho phép **https://** tới những host cụ thể, phải bổ sung URL policy chặt hơn. Không tùy tiện bật những tùy chọn cho phép toàn bộ URI hoặc nới protocol vì nội dung cũ không render đúng.

**Nên tách yêu cầu:**

- Sanitizer quyết định HTML/attribute nào còn lại.
- URL policy quyết định destination/scheme có hợp lệ với nghiệp vụ không.
- Routing và authorization quyết định user có quyền xem/tạo liên kết tới tài nguyên ứng dụng hay không.

### 6.3. Không thay đổi output bằng nối chuỗi HTML sau khi sanitize

Một anti-pattern:

~~~javascript
const clean = sanitizeRichHtml(userHtml);

// KHÔNG AN TOÀN: chèn thêm dữ liệu chưa kiểm soát
// vào HTML string sau khi đã sanitize.
container.innerHTML = clean + userProvidedFooterHtml;
~~~

Sau khi ghép, output cuối cùng không còn được bảo vệ bởi policy. Nếu phải thêm footer từ user, đưa vào **text node** riêng hoặc sanitize toàn bộ fragment kết quả theo policy cuối cùng.

Một biến thể nguy hiểm khác là dùng thư viện plugin để tự sửa DOM đã sanitize, đưa lại thuộc tính bị cấm hoặc gán HTML từ nguồn mới. Nếu một thư viện xử lý sau sanitization có thể **reparse hoặc mutate markup**, cần đánh giá lại toàn bộ pipeline.

### 6.4. Không lạm dụng DOMPurify hooks

DOMPurify hỗ trợ cấu hình nâng cao và hooks để điều chỉnh quyết định sanitize. Hook có thể hữu ích nhưng cũng có thể làm rộng policy nếu xử lý không đúng.

Nguyên tắc review:

- Chỉ thêm hook khi hợp đồng nghiệp vụ thật sự cần.
- Không dùng hook để tự động đánh dấu raw markup là safe.
- Không cấp lại event handlers hoặc URI scheme nguy hiểm.
- Không thêm hook mang trạng thái tenant/user lên một instance global dùng đồng thời mà thiếu cách ly.
- Test đầy đủ tag, attribute và encoded URL variants.
- Review lại sau khi nâng cấp DOMPurify hoặc DOM implementation.

## 7. Sanitization trên server với DOMPurify và DOM implementation

Một ứng dụng Node.js có thể cần sanitize **trước khi lưu**, **trước khi trả HTML server-rendered** hoặc **trước khi chuyển nội dung sang email/PDF**.

DOMPurify chạy phía server cần một **DOM implementation** tương thích, ví dụ **jsdom**. Đây không chỉ là dependency phụ: bug trong DOM implementation có thể ảnh hưởng kết quả sanitizer.

Ví dụ dùng JavaScript ESM:

~~~javascript
import createDOMPurify from "dompurify";
import { JSDOM } from "jsdom";

const window = new JSDOM("").window;
const purifier = createDOMPurify(window);

const POLICY = Object.freeze({
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "u", "s",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
});

function sanitizeNoteHtml(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("note must be text");
  }
  if (Buffer.byteLength(raw, "utf8") > 20_000) {
    throw new RangeError("note is too long");
  }

  return purifier.sanitize(raw, POLICY);
}

const cleaned = sanitizeNoteHtml(
  "<p>Ghi chú <strong>đã định dạng</strong></p>"
);

console.log(cleaned);
~~~

### 7.1. Các giả định của ví dụ

- **DOMPurify và jsdom đều phải được cập nhật theo security advisories** và tương thích với phiên bản Node.js đang chạy.
- **POLICY** là cấu hình cho use case ghi chú, không áp dụng máy móc cho trang CMS cần media/iframe.
- **jsdom** tạo DOM để sanitizer có thể parse; không nên dùng một DOM implementation không được duy trì hoặc không phù hợp.
- **Input size** được kiểm tra trước khi đưa vào parser, nhưng vẫn cần giới hạn độ sâu/cấu trúc, request size và resource quota ở tầng ứng dụng.
- Code minh họa chỉ trả HTML đã làm sạch; việc **lưu, cache, phân quyền, hiển thị và email/PDF conversion** cần thiết kế thêm.

### 7.2. Server-side sanitization không tự thay client-side safety

Nếu backend trả HTML đã sanitize mà frontend lại ghép thêm chuỗi chưa tin cậy vào HTML hoặc đưa nội dung qua một renderer khác, lỗ hổng có thể xuất hiện trở lại.

Ngược lại, chỉ sanitize ở client có thể khiến dữ liệu không an toàn được lưu và sau đó bị render bởi:

- Email service;
- Admin dashboard khác;
- PDF generator;
- Ứng dụng mobile webview;
- Công cụ tìm kiếm nội bộ;
- Hệ thống tích hợp khác không dùng cùng sanitizer.

**Lựa chọn phòng vệ thường dùng:** kiểm tra đầu vào và sanitize theo chính sách tại điểm ghi hoặc khi chấp nhận rich text, đồng thời bảo đảm **mọi HTML sink cuối** đều dùng dữ liệu phù hợp với context và policy hiện hành. Không giả định chỉ cần một lần sanitize thì mọi downstream sẽ an toàn mãi mãi.

### 7.3. Versioning của sanitizer policy

Một nội dung được sanitize với policy phiên bản cũ có thể cần được render lại theo policy mới. Nếu lưu cả raw và sanitized HTML:

- Raw input phải được giữ ở storage có quyền chặt, không render trực tiếp;
- Mọi render/publication phải qua policy hiện hành;
- Cache key nên gắn với policy/engine version;
- Khi policy thay đổi, invalidate hoặc migrate cached HTML;
- Không tạo fallback “nếu sanitizer lỗi thì trả raw HTML”.

Nếu nghiệp vụ không cần giữ raw, chỉ lưu canonical sanitized representation có thể giảm rủi ro vận hành. Quyết định phải xét yêu cầu chỉnh sửa, tính đúng dữ liệu và quy trình migration.

## 8. React, Vue, Angular và DOM sinks

### 8.1. React: mặc định ưu tiên JSX text

An toàn hơn cho text:

~~~jsx
function CustomerComment({ commentText }) {
  return <p>{commentText}</p>;
}
~~~

Khi cần rich HTML:

~~~jsx
import DOMPurify from "dompurify";

const RICH_TEXT_POLICY = {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "ul", "ol", "li",
    "blockquote", "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false
};

function RichComment({ html }) {
  const safeHtml = DOMPurify.sanitize(
    String(html ?? ""),
    RICH_TEXT_POLICY
  );

  return (
    <article
      className="rich-comment"
      dangerouslySetInnerHTML={{ __html: safeHtml }}
    />
  );
}
~~~

**Lưu ý:** **dangerouslySetInnerHTML** là một **HTML sink**, không phải cơ chế sanitize. Đoạn code an toàn hơn vì gọi sanitizer tại điểm đưa dữ liệu vào sink. Với SSR/hydration, cần xem xét môi trường sanitizer phía server/client và tránh policy khác nhau gây markup bất nhất.

Không dùng **dangerouslySetInnerHTML** chỉ để hiển thị đoạn văn không cần định dạng.

### 8.2. Vue: v-html cần HTML đã sanitize

Trong Vue, **v-html** cho phép chèn raw HTML. Khi value đến từ user, cần sanitize theo policy trước khi đưa vào **v-html**, hoặc dùng component rich-text renderer chỉ tạo các node được cho phép.

Không giả định Vue sẽ tự sanitize mọi nội dung được đưa qua **v-html**. Các interpolation thông thường như **{{ message }}** được xử lý khác raw HTML binding.

### 8.3. Angular: built-in sanitizer có ngữ nghĩa riêng

Angular có cơ chế xử lý một số HTML/URL style security contexts. Tuy nhiên, việc sử dụng API dạng **bypassSecurityTrustHtml** là **khẳng định giá trị tin cậy**, không phải thao tác sanitize. Không gọi bypass với HTML do user kiểm soát chỉ để làm mất cảnh báo.

Cần hiểu **security context** của Angular, sự khác nhau giữa HTML/URL/Resource URL và hành vi của đúng Angular version đang triển khai. Nếu sản phẩm cần policy rich text chặt, áp một sanitizer/renderer phù hợp trước khi đưa dữ liệu vào component.

### 8.4. Các DOM API cần review

| Sink | Ý nghĩa | Lựa chọn ưu tiên |
| --- | --- | --- |
| **textContent** | Hiển thị văn bản literal | Dùng cho plain text |
| **createTextNode** | Tạo text node | Dùng cho dữ liệu đơn giản |
| **innerHTML** | Parse HTML fragment | Chỉ với HTML đã sanitize/trusted |
| **outerHTML** | Thay thế markup node | Tránh với dữ liệu không tin cậy |
| **insertAdjacentHTML** | Parse thêm HTML vào DOM | Chỉ với markup được kiểm soát |
| **document.write** | Ghi HTML vào document | Tránh trong ứng dụng hiện đại |
| **dangerouslySetInnerHTML** | React raw HTML sink | Sanitize + policy rõ |
| **v-html** | Vue raw HTML sink | Sanitize + policy rõ |
| **iframe.srcdoc** | Nhúng document HTML | Không dùng để hiển thị rich text tùy ý |

Cũng cần review các plugin markdown/editor/notification tự gọi raw HTML sink bên trong, dù code chính không xuất hiện chữ **innerHTML**.

## 9. URL trong rich text: protocol, host và đường dẫn

Một URL không chỉ là một chuỗi hiển thị. Khi đặt vào **href**, trình duyệt xử lý URL theo scheme và môi trường duyệt.

### 9.1. Tách link text và link target

Một tài liệu có thể chứa:

~~~html
<a href="https://docs.example.org/guide">Xem hướng dẫn</a>
~~~

**Link text** là nội dung hiển thị. **href** xác định hành động điều hướng. Hai phần cần được kiểm soát riêng.

Policy có thể quy định:

- Chỉ cho phép **http:** và **https:** cho liên kết bên ngoài;
- Có thể cho phép relative URL nội bộ theo một contract riêng;
- Không cho phép những scheme có thể thực thi hoặc truy cập tài nguyên ngoài ý định;
- Không cho phép **data:** hoặc **blob:** đối với link nội dung user nếu sản phẩm không cần;
- Có thể cần allowlist host cho những chức năng đặc biệt;
- Nếu mở tab mới, bảo đảm **rel=noopener noreferrer** phù hợp;
- Tên hiển thị không được tự coi là bằng chứng host đích đáng tin.

### 9.2. Dùng URL parser thay vì startsWith

Một helper kiểm tra link absolute bên ngoài:

~~~javascript
function approvedExternalHttpUrl(value) {
  if (typeof value !== "string" || value.length > 2048) {
    return null;
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    return null;
  }

  if (url.protocol !== "https:" &&
      url.protocol !== "http:") {
    return null;
  }

  if (url.username || url.password) {
    return null;
  }

  return url.href;
}
~~~

Hàm trên **chỉ minh họa URL policy cho liên kết tuyệt đối http/https**. Nó không thực hiện host allowlist, không phân loại địa chỉ nội bộ và không thích hợp làm **SSRF defense** cho helper truy cập URL ở backend.

Đối với link trong rich-text HTML, dùng sanitizer có chính sách URL được kiểm chứng. Nếu sản phẩm yêu cầu host allowlist nghiêm ngặt, cách dễ kiểm soát hơn là để editor lưu **link target như trường có kiểu** rồi renderer tạo attribute **href** từ giá trị đã validate.

### 9.3. Không cho template hoặc sanitizer tự tải URL

Sanitizer HTML có nhiệm vụ kiểm soát markup, không nên mặc định fetch URL để kiểm tra chúng. Nếu backend sau đó tạo preview link hoặc tải ảnh từ URL do user cung cấp, đó là một **SSRF/network boundary** mới.

Một URL có thể an toàn để người dùng click trong browser nhưng không an toàn để server fetch. Hai luồng này phải có chính sách riêng về DNS resolution, IP ranges, redirects, authentication và egress.

### 9.4. URL encoded và entity encoded

Các input có thể biểu diễn giá trị qua HTML entities, whitespace, control characters hoặc dạng encoding khác nhau. Không chỉ tìm chuỗi **javascript:** bằng regex phân biệt chữ hoa/thường.

HTML parser và URL parser sẽ diễn giải nội dung trước khi browser quyết định điều hướng. Sanitizer đã được duy trì cần được cấu hình đúng, và kiểm thử các biến thể encoding. Khi tự viết URL policy cho trường structured data, parse rồi kiểm tra **thuộc tính protocol của URL object** thay vì so khớp chuỗi raw.

## 10. Image và media: chọn asset ID thay vì raw HTML

Hình ảnh là một yêu cầu rich text thường gặp. Việc đơn giản thêm **img** và **src** vào allowlist có thể mở rộng bề mặt nguy cơ:

- Browser tải tài nguyên từ domain ngoài, phát sinh tracking;
- Kích thước ảnh lớn, payload data URL hoặc media phức tạp;
- URL/proxy endpoint bị lạm dụng;
- File upload không được kiểm tra content type;
- SVG được render trong ngữ cảnh không phù hợp;
- Tài nguyên bị thay đổi sau khi bài viết được lưu.

### 10.1. Thiết kế theo asset được quản lý

Một editor có thể lưu:

~~~json
{
  "type": "image",
  "attrs": {
    "assetId": "asset_abc123",
    "alt": "Sơ đồ quy trình"
  }
}
~~~

Backend kiểm tra:

1. User có quyền gắn asset này vào tài liệu không?
2. Asset có thuộc tenant/owner phù hợp không?
3. Media type đã được xác minh, kích thước hợp lệ và có quét/kiểm tra cần thiết chưa?
4. Ảnh có URL do server cấp và chính sách caching phù hợp không?
5. **alt** được render như text/attribute an toàn, không như HTML?
6. Có hạn mức số lượng ảnh và kích thước output không?

Renderer do ứng dụng sở hữu sau đó tạo **img** với **src** đã xác định từ asset ID, thay vì chấp nhận nguyên một thẻ img do user nhập.

### 10.2. SVG và MathML cần policy riêng

SVG và MathML có namespace, thuộc tính và hành vi phức tạp hơn subset HTML cơ bản. Một chính sách chỉ cần paragraph, bold và list không nên bật SVG/MathML.

Nếu nghiệp vụ cần hình vector, cân nhắc chuyển đổi asset sang định dạng raster được kiểm soát hoặc sử dụng pipeline xử lý SVG chuyên dụng, cô lập và kiểm tra kỹ. Không chỉ thêm **svg** vào allowlist vì “đó cũng là ảnh”.

### 10.3. Iframe embed cần component do server sở hữu

Nếu phải nhúng video:

~~~json
{
  "type": "videoEmbed",
  "provider": "approvedProvider",
  "videoId": "exampleVideo123"
}
~~~

Renderer có thể map provider và videoId sang iframe được kiểm soát với host allowlist, sandbox/allow attributes phù hợp và Content Security Policy. Không cho user nhập nguyên iframe hoặc arbitrary URL rồi hi vọng sanitizer sẽ giải quyết mọi rủi ro về quyền và nguồn nội dung.

## 11. CSS và style attribute

CSS không đồng nghĩa JavaScript, nhưng vẫn có thể gây ảnh hưởng bảo mật hoặc UX khi người dùng được điều khiển style tùy ý:

- Che nút hoặc tạo lớp phủ giả mạo;
- Di chuyển/ẩn nội dung quan trọng;
- Tạo bố cục khiến người dùng nhầm lẫn;
- Dẫn tới network requests trong một số cấu trúc CSS;
- Tạo độ phức tạp render lớn;
- Ảnh hưởng tới nội dung khác nếu CSS không được cô lập.

Nếu chỉ cần màu nhấn và alignment, nên dùng enum:

~~~json
{
  "alignment": "center",
  "tone": "neutral"
}
~~~

Renderer map chúng sang class do developer kiểm soát:

~~~javascript
const ALIGN_CLASS = {
  left: "rt-align-left",
  center: "rt-align-center",
  right: "rt-align-right"
};

const TONE_CLASS = {
  neutral: "rt-tone-neutral",
  subtle: "rt-tone-subtle"
};
~~~

Không nhận nguyên **style="..."** từ user để chèn vào DOM. Nếu sản phẩm thật sự cần CSS rich text nâng cao, phải có CSS sanitization riêng, giới hạn property/value và threat model cho khả năng ảnh hưởng layout/network. **HTML sanitizer không tự chứng minh CSS tùy ý là an toàn.**

## 12. DOM clobbering và cấu trúc HTML không có script

**DOM clobbering** là trường hợp phần tử hoặc thuộc tính HTML (như **id**, **name**) ảnh hưởng tới cách JavaScript truy cập các thuộc tính trên document/window hoặc form collections, gây nhầm lẫn với biến/đối tượng mà ứng dụng mong đợi.

Ví dụ một ứng dụng dùng tên biến toàn cục hoặc lookup theo thuộc tính DOM không được kiểm soát. Nếu HTML user được phép tạo phần tử có **id/name** tùy ý, ứng dụng có thể bị tác động dù sanitizer đã loại bỏ **script**.

### 12.1. Giảm bề mặt bằng allowlist

Một rich-text policy không cần **id**, **name**, **form**, **input**, **button** hoặc các thành phần interactive. Loại chúng khỏi policy giúp giảm nguy cơ DOM clobbering và giả mạo giao diện.

Những lớp bảo vệ thêm:

- Không dựa vào global named properties của window/document để lấy object ứng dụng;
- Dùng **querySelector** hoặc refs cụ thể do ứng dụng quản lý;
- Không đưa arbitrary user HTML vào vùng chứa điều khiển nhạy cảm;
- Giữ JavaScript code không tin giá trị từ DOM nếu chưa được validate;
- Cân nhắc cách ly nội dung ở một document/iframe sandbox nếu threat model yêu cầu, với chính sách origin và messaging nghiêm ngặt.

### 12.2. Không hiểu lầm rằng chỉ chặn script là đủ

Một trang web có thể bị thay đổi trải nghiệm mà không thực thi JavaScript. HTML injection có thể tạo nút giả, form giả, che nội dung hoặc tạo link lừa đảo. Một allowlist chỉ có tag định dạng văn bản cũng giảm khả năng UI redressing trong vùng rich text.

## 13. Mutation XSS và thay đổi HTML sau sanitization

**Mutation XSS (mXSS)** liên quan những trường hợp markup trải qua parse, serialize hoặc DOM mutation mà cách diễn giải cuối cùng khác với giả định của lớp sanitizer. Rủi ro phụ thuộc browser, DOM implementation, sanitizer version và cấu trúc đầu vào.

### 13.1. Những dấu hiệu cần review

- Sanitizer chạy với một DOM parser, nhưng output lại được parse trong môi trường khác;
- Một thư viện thêm/sửa attribute sau sanitization;
- Code nối thêm raw HTML vào sanitized string;
- Syntax highlighter hoặc Markdown plugin thay thế nội dung bằng **innerHTML**;
- Renderer chuyển giữa SVG/MathML/HTML namespace;
- Template engine compile lại nội dung sau khi sanitizer trả kết quả;
- HTML fragment được serialize nhiều lần qua các cấu trúc khác nhau.

**Không viết một sanitizer thủ công bằng regex nhằm xử lý mXSS.** Cần thư viện được duy trì và regression tests trên đúng browser/DOM implementation.

### 13.2. Quy tắc thực hành

- Sanitize **ở gần HTML sink cuối cùng** hoặc duy trì hợp đồng rõ rằng output chưa bị thay đổi.
- Không cho phép post-sanitization mutation tự tạo cấu trúc HTML mới từ raw user strings.
- Nếu cần format thêm, sử dụng DOM API với text nodes và attributes được validate, hoặc xây lại markup từ structured document.
- Kiểm thử quá trình parse → sanitize → render → DOM serialization trong môi trường mục tiêu.
- Theo dõi security advisories của browser, sanitizer, jsdom, editor và Markdown renderer.

### 13.3. Browser và server có thể khác nhau

Một đoạn HTML được xử lý bằng jsdom rồi chuyển tới browser có thể trải qua parser semantics khác theo version. Không suy luận an toàn chỉ từ một test unit server. Cần integration test trên browser thực tế cho use case có nguy cơ cao.

## 14. Markdown không tự là định dạng an toàn

Nhiều sản phẩm cho người dùng viết Markdown thay vì HTML. Tuy nhiên, kết quả render Markdown cuối cùng thường là HTML, và một số Markdown parser cho phép raw HTML hoặc các extension về link/image.

### 14.1. Pipeline phù hợp

~~~text
Markdown từ user
  -> giới hạn kích thước và kiểu
  -> Markdown parser với cấu hình hạn chế
  -> HTML fragment
  -> HTML sanitizer theo allowlist
  -> HTML sink đã kiểm soát
~~~

Nếu parser hỗ trợ lựa chọn **disable raw HTML**, nên bật khi nghiệp vụ không cần. Nhưng **chỉ tắt raw HTML vẫn chưa là bằng chứng an toàn tuyệt đối**; vẫn cần kiểm tra link URLs, extensions, parser version và sink.

### 14.2. Không sanitize Markdown source bằng HTML sanitizer rồi coi là xong

Một HTML sanitizer nhận Markdown plain text chưa thấy đầy đủ các tag và attribute mà Markdown renderer sẽ tạo. Nếu chạy sanitizer **trước khi Markdown được chuyển thành HTML**, rồi render Markdown sau đó, output HTML mới có thể chưa qua policy.

**Sanitize ở dạng thực sự được đưa vào HTML sink**, hoặc sử dụng renderer dựa trên AST có allowlist và encoding được chứng minh đầy đủ.

### 14.3. Link/image syntax và plugin

Markdown có cú pháp liên kết và ảnh; plugin có thể thêm HTML tùy ý. Cần test:

- Link với scheme và encoding đặc biệt;
- Image reference và URL outside policy;
- Embedded HTML nếu parser hỗ trợ;
- Fenced code block chứa HTML;
- Tables/footnotes/extensions;
- HTML do syntax highlighter hoặc math renderer phát sinh;
- Copy/paste từ các trình soạn thảo khác.

Một đoạn code mẫu trong Markdown chứa markup phải được hiển thị **như code**, không parse thành HTML chạy trong browser.

## 15. Rich-text JSON/AST: lựa chọn giúp giảm rủi ro

Một số editor như ProseMirror/Tiptap hoặc những hệ thống tương tự có thể lưu **document model có cấu trúc** thay vì HTML tùy ý.

Ví dụ đơn giản:

~~~json
{
  "type": "doc",
  "content": [
    {
      "type": "paragraph",
      "content": [
        { "type": "text", "text": "Xin chào " },
        {
          "type": "text",
          "text": "Minh",
          "marks": [{ "type": "strong" }]
        }
      ]
    }
  ]
}
~~~

Backend có thể kiểm tra schema: chỉ cho paragraph, text, strong, em, list, link, với giới hạn độ sâu, số node và độ dài. Renderer do ứng dụng sở hữu sẽ tạo DOM nodes hoặc HTML đã escape đúng.

### 15.1. Đây không phải bằng chứng tự động an toàn

Một editor JSON có thể chứa custom nodes hoặc attrs như:

~~~json
{
  "type": "rawHtml",
  "attrs": {
    "html": "<div>...</div>"
  }
}
~~~

Nếu renderer tin và chèn nguyên attrs.html vào DOM, lỗ hổng vẫn tồn tại. Cần **allowlist node/mark/attribute**, không tin bất kỳ cấu trúc nào chỉ vì nó là JSON.

### 15.2. Lợi ích của document model

- Dễ giới hạn chức năng rich text theo toolbar thực sự;
- Dễ kiểm tra loại node, độ sâu và số lượng;
- Không phải parse tùy ý mọi HTML trong đường render chính;
- Có thể kiểm soát link URL như dữ liệu có kiểu;
- Media được tham chiếu bằng asset ID thay vì raw HTML;
- Có thể render thành HTML, plain text hoặc định dạng khác với renderer riêng.

Tuy vậy, nếu nhận HTML paste/import để chuyển sang model, **bước import vẫn cần parser và chính sách an toàn**; không mặc định tin nội dung từ clipboard.

## 16. Paste từ Word, email và nguồn ngoài

Paste HTML là luồng đầu vào dễ bị bỏ sót. Trình soạn thảo WYSIWYG có thể cho người dùng dán nội dung từ:

- Website khác;
- Email HTML;
- Microsoft Word hoặc các công cụ văn phòng;
- CMS cũ;
- File HTML;
- Clipboard chứa cả text/html và text/plain.

Nội dung có thể kèm inline styles, class, tracking image, Office-specific markup, HTML entities hoặc các tag không nằm trong schema editor.

### 16.1. Chính sách import

1. Ưu tiên chuyển paste thành **editor document model** có schema.
2. Chỉ giữ các format được công bố, ví dụ bold/list/quote/link.
3. Bỏ style, class, event handlers, arbitrary IDs và markup Office không cần.
4. Chuyển image thành upload flow hoặc asset ID được kiểm soát.
5. Không tự fetch URL trong paste để tạo preview bằng backend nếu chưa có SSRF policy.
6. Khi xuất HTML, sanitizer/renderer cuối cùng vẫn áp policy.
7. Kiểm tra output trên browser, email/PDF nếu nội dung dùng ở nhiều nơi.

### 16.2. Chú ý dữ liệu qua nhiều bước

Một đoạn văn có thể được paste → convert to Markdown → lưu → render to HTML → email → copy sang trang quản trị. Nếu mỗi bước có chính sách khác nhau, một dữ liệu ban đầu vô hại ở ngữ cảnh này có thể trở thành markup ở ngữ cảnh khác.

Cần quy định **canonical representation**, nguồn tin cậy, version và sanitizer policy ở các điểm xuất.

## 17. Sanitization trong HTML email và PDF

Một ứng dụng có thể gửi rich text qua email hoặc tạo PDF từ HTML. Mỗi môi trường có renderer và capability khác nhau so với browser thông thường.

### 17.1. Email HTML

Email clients hỗ trợ HTML/CSS không đồng nhất và có thể xử lý link/image theo cách khác nhau. Nếu nội dung email chứa phần do user nhập:

- Giữ layout/template email do server sở hữu;
- Chèn user text như text hoặc rich fragment đã sanitize riêng;
- Chỉ cho tag/attribute cần thiết;
- Không cho raw iframe/form/script/style tùy ý;
- Cân nhắc tracking pixels, remote images và URL policy;
- Có plain-text alternative khi phù hợp.

Một sanitizer dành cho trình duyệt không tự bảo đảm mọi email client có cùng cách parse. Cần test trên môi trường email mục tiêu và không tạo helper bypass escaping.

### 17.2. PDF generator

Một số thư viện HTML-to-PDF có thể tải remote URLs, mở local files hoặc xử lý CSS, JavaScript và embedded assets tùy cấu hình. Đây là một threat surface mới ngoài XSS.

Một fragment đã sanitize cho browser không tự chứng minh an toàn cho PDF renderer. Nên:

- Tắt JavaScript hoặc external resource loading nếu không cần;
- Dùng asset đã được quản lý;
- Giới hạn kích thước và thời gian render;
- Chạy converter trong worker ít quyền và filesystem/network bị hạn chế;
- Không cho user kiểm soát file path hoặc URL tùy ý;
- Giữ template layout do backend sở hữu;
- Kiểm thử resource exhaustion và tài nguyên được truy cập.

## 18. CSP và Trusted Types là phòng vệ bổ sung

### 18.1. Content Security Policy

**Content Security Policy (CSP)** có thể giảm một số hậu quả của XSS bằng cách giới hạn script, object, resource origins và hành vi nhúng. Nhưng CSP không thay thế HTML sanitizer.

Ví dụ một định hướng policy cần thiết kế phù hợp ứng dụng:

~~~text
Content-Security-Policy:
  default-src 'self';
  script-src 'self';
  object-src 'none';
  base-uri 'self';
  frame-ancestors 'self';
~~~

Đây là ví dụ hướng dẫn, không phải policy đầy đủ cho mọi ứng dụng. Một ứng dụng dùng inline script có thể cần nonce/hash theo thiết kế; không nới policy bằng **unsafe-inline** chỉ để che một lỗi triển khai nếu có thể sửa nguồn.

**CSP hỗ trợ giảm thiểu:** hạn chế khả năng tải/thực thi một số loại resource. Một DOM bị chèn HTML ngoài ý định vẫn có thể giả mạo UI, tạo link độc hại hoặc tiết lộ nội dung theo những cách CSP không giải quyết hoàn toàn.

### 18.2. Trusted Types

**Trusted Types** là cơ chế của browser để yêu cầu một số DOM sink nguy hiểm nhận giá trị được tạo từ policy được công bố, thay vì chuỗi tùy ý. Nó có thể giúp gom các điểm đưa HTML vào DOM và giảm rủi ro do developer quên sanitize.

Tuy nhiên:

- Trusted Types chỉ hiệu quả ở những browser và sink có hỗ trợ;
- Policy **createHTML** phải thực sự sanitize hoặc chỉ chấp nhận trusted markup;
- Tạo một policy trả nguyên input không phải giải pháp bảo mật;
- Không dùng bypass trong những đường render chỉ vì migration khó;
- Cần deployment CSP tương ứng và kiểm thử compatibility.

### 18.3. Ví dụ tích hợp Trusted Types theo nguyên tắc

Một ứng dụng có thể định nghĩa một policy tạo **TrustedHTML** từ DOMPurify, rồi bắt buộc HTML sink sử dụng giá trị qua policy đó. Khi kết hợp DOMPurify và Trusted Types, cần chú ý một số chế độ trả **TrustedHTML** của sanitizer: nếu đang ở callback **createHTML** của một policy, callback cần trả giá trị đúng kiểu mà Trusted Types API yêu cầu, thay vì lồng một TrustedHTML không tương thích.

**Không tự sao chép cấu hình từ ví dụ cũ mà bỏ qua phiên bản browser, DOMPurify và CSP đang dùng.** Cần kiểm chứng trên ứng dụng thực tế và giữ các HTML sinks trong một module được review.

## 19. Authentication và authorization: rich text an toàn vẫn có thể sai quyền

Sanitization bảo vệ **markup**, không xác định người dùng có được đọc, sửa hoặc xuất bản nội dung hay không.

### 19.1. Stored content của tenant khác

Một comment thuộc tenant A có thể là HTML hoàn toàn hợp lệ, không chứa script. Nhưng nếu tenant B đọc được comment này do thiếu authorization, đó là data exposure.

Nên kiểm tra:

- Người gọi có quyền xem/sửa/xóa bài viết không;
- Tenant/owner được lấy từ identity đáng tin;
- Saved fragment và asset thuộc đúng tenant;
- Link nội bộ có được tạo từ resource mà user có quyền xem không;
- Preview/share/export endpoint có dùng cùng policy quyền không.

### 19.2. Quyền publish và quyền edit khác nhau

Một người có quyền tạo draft không nhất thiết có quyền publish trang cho toàn tổ chức. Sanitization không tự cấp quyền kiểm duyệt hoặc phê duyệt nội dung.

Rich text có thể chứa thông tin lừa đảo hoặc rò rỉ PII dù markup đã an toàn. Workflow content moderation, audit và publishing vẫn cần được thiết kế riêng.

### 19.3. Cache và policy giữa các tenant

Nếu ứng dụng cache HTML đã sanitize:

- Cache key cần tính đến document ID, tenant/visibility và policy version khi phù hợp;
- Không cache dữ liệu từ tenant A dưới key chung mà tenant B truy cập được;
- Không trộn context của admin/user trong lúc render;
- Không để một tenant thay đổi sanitizer policy toàn cục cho tenant khác.

## 20. Cấu trúc test cho sanitize rich text

Mục tiêu test không chỉ là “thẻ script bị xóa”. Cần chứng minh:

1. Markup hợp lệ **được giữ theo hợp đồng**.
2. Markup ngoài policy **không tạo capability ngoài dự kiến**.
3. Dữ liệu text **không bị render như HTML** khi không có nhu cầu.
4. URL và media **tuân theo chính sách nghiệp vụ**.
5. Không có post-sanitization mutation làm markup nguy hiểm xuất hiện.
6. Output thực tế trên browser/email/PDF **được kiểm soát**.
7. Không có cross-tenant data exposure.
8. Resource usage nằm trong quota.

### 20.1. Test oracle cho dữ liệu hợp lệ

Với input:

~~~html
<p>Xin chào <strong>Minh</strong>.</p>
<ul><li>A</li><li>B</li></ul>
~~~

Kỳ vọng:

- Paragraph, strong, ul/li còn lại;
- Nội dung text không bị mất hoặc biến đổi ngoài policy;
- Không có attribute lạ;
- Output hiển thị đúng khi được parse vào DOM;
- Không có side effect hoặc external resource load.

Với input chứa một **script element**, kỳ vọng **không còn phần tử script** trong DOM kết quả và không có JavaScript thực thi trong test environment.

### 20.2. Ma trận kiểm thử

| ID | Nhóm | Đầu vào / tình huống | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| RT-01 | Plain text | Chuỗi chứa dấu nhỏ hơn/lớn hơn | Render text, không tạo tag |
| RT-02 | Formatting | Paragraph, strong, em | Giữ đúng markup cho phép |
| RT-03 | Lists | ul/ol/li hợp lệ | Giữ cấu trúc list |
| RT-04 | Code | Text giống HTML trong pre/code | Hiển thị như code, không thực thi |
| RT-05 | Script | HTML có script element | Không có script được thực thi |
| RT-06 | Events | Tag có onload/onclick/onerror | Loại bỏ event handler |
| RT-07 | Form | form, input, button | Loại bỏ theo policy |
| RT-08 | Iframe | iframe/srcdoc | Không còn khả năng embed |
| RT-09 | Object | object/embed | Loại bỏ theo policy |
| RT-10 | SVG | SVG element/namespace | Không có SVG nếu policy chỉ HTML |
| RT-11 | MathML | math namespace | Không có MathML nếu không hỗ trợ |
| RT-12 | Style | style tag và style attribute | Loại bỏ |
| RT-13 | Class/ID | id, name, class chưa được phép | Loại khỏi output |
| RT-14 | Link hợp lệ | href https | Giữ link nếu policy cho phép |
| RT-15 | Link scheme xấu | href chứa script-like scheme | Không giữ URL nguy hiểm |
| RT-16 | URL encoding | URL qua entity/control/whitespace | Không bypass URI policy |
| RT-17 | Link text | Text link chứa HTML đặc biệt | Hiển thị đúng text theo ngữ cảnh |
| RT-18 | Target blank | Link mở tab mới | rel phù hợp hoặc không hỗ trợ target |
| RT-19 | Image | img/src tùy ý | Loại bỏ nếu policy không hỗ trợ ảnh |
| RT-20 | Asset | Image node với assetId hợp lệ | Renderer chỉ dùng URL server quản lý |
| RT-21 | Paste | Nội dung từ Word/email có style | Chuyển thành subset được phép |
| RT-22 | Markdown | Markdown có raw HTML | Raw HTML bị chặn hoặc sanitized sau render |
| RT-23 | Nested markup | Node lồng sâu/malformed HTML | Sanitizer ổn định, không vượt quota |
| RT-24 | Large input | Nội dung vượt byte limit | Từ chối trước parse |
| RT-25 | Long output | Fragment tạo output rất lớn | Chặn theo quota |
| RT-26 | mXSS | Parse/serialize/reparse khác nhau | Không tạo markup ngoài policy |
| RT-27 | Post-mutation | Plugin sửa HTML sau sanitize | Phát hiện và bảo vệ sink cuối |
| RT-28 | Stored content | Rich HTML lưu trong DB | Render theo policy hiện hành |
| RT-29 | Preview | Trang editor preview | Cùng chính sách hoặc boundary rõ |
| RT-30 | Admin | Trang admin render comment của user | Không bỏ sanitizer vì là admin |
| RT-31 | Tenant | Tenant B truy cập content/asset A | Authorization từ chối |
| RT-32 | Email | Rich fragment đưa vào email | Đúng policy HTML email |
| RT-33 | PDF | Renderer có external resource capability | Network/file policy ngăn vượt quyền |
| RT-34 | Browser | Browser thật so với jsdom | Không xuất hiện DOM mutation nguy hiểm |
| RT-35 | Upgrade | DOMPurify/jsdom/browser nâng version | Bộ regression test tiếp tục PASS |
| RT-36 | CSP | HTML sink gặp nội dung ngoài policy | CSP hỗ trợ, không được coi là sanitizer |
| RT-37 | Trusted Types | DOM injection sink ở browser hỗ trợ | Policy bắt buộc sử dụng TrustedHTML phù hợp |
| RT-38 | Link sharing | User chèn link tới record ngoài quyền | Backend kiểm tra quyền khi truy cập record |
| RT-39 | Race/cache | Hai tenant render đồng thời | Không lẫn policy/context |
| RT-40 | Failure | Sanitizer ném exception | Fail closed, không trả raw HTML |

### 20.3. Test với DOMPurify

Ví dụ unit test minh họa:

~~~javascript
import assert from "node:assert/strict";
import createDOMPurify from "dompurify";
import { JSDOM } from "jsdom";

const window = new JSDOM("").window;
const sanitizer = createDOMPurify(window);

const policy = {
  ALLOWED_TAGS: [
    "p", "strong", "em", "ul", "ol", "li", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false
};

function clean(html) {
  return sanitizer.sanitize(html, policy);
}

const valid = clean("<p>Hello <strong>world</strong></p>");
const validHost = window.document.createElement("div");
validHost.innerHTML = valid;

assert.equal(validHost.querySelectorAll("p").length, 1);
assert.equal(validHost.querySelectorAll("strong").length, 1);

const untrusted = clean(
  '<p onclick="notAllowed()">Hello</p>'
);
const unsafeHost = window.document.createElement("div");
unsafeHost.innerHTML = untrusted;

assert.equal(unsafeHost.querySelectorAll("[onclick]").length, 0);

const blocked = clean(
  '<script>notAllowed()</script><p>Text</p>'
);
const blockedHost = window.document.createElement("div");
blockedHost.innerHTML = blocked;

assert.equal(blockedHost.querySelectorAll("script").length, 0);
~~~

**Lưu ý:** Ví dụ dùng tên function giả để mô tả dữ liệu test, không yêu cầu chạy đoạn script độc hại. Unit test chỉ kiểm tra một số hành vi; không chứng nhận sanitizer chống mọi biến thể XSS. Phải test trên đúng browser và phiên bản thư viện trong môi trường mục tiêu.

### 20.4. Test URL

Test link **https** hợp lệ và những trường hợp URI không thuộc policy. Với sản phẩm chỉ cho http/https, các link protocol khác phải bị loại bỏ hoặc vô hiệu hóa.

Không viết test chỉ so sánh chuỗi input và output ký tự một-một nếu sanitizer có thể chuẩn hóa HTML representation; thay vào đó parse output và kiểm tra **DOM tree, tag, attribute và URL protocol** sau sanitize.

### 20.5. Test hiệu năng

Input lớn và malformed markup có thể làm parser/sanitizer tiêu tốn CPU hoặc bộ nhớ. Test:

- Request size;
- Độ sâu node;
- Số lượng attribute;
- Số lượng link;
- Kích thước output;
- Render duration;
- Number of concurrent sanitization jobs;
- Memory usage trong Node.js/browser/worker.

Chạy stress test trong môi trường cô lập với quota. Không dùng một chuỗi tốn tài nguyên cực đoan trên production để chứng minh DoS.

## 21. Những sai lầm thường gặp

### “Chỉ cần dùng regex xóa script và onerror”

Không đủ. HTML là ngôn ngữ có parser, encoding, namespace và semantics phức tạp. Một blacklist bằng regex dễ bỏ sót dạng khác của khả năng thực thi. Dùng HTML sanitizer được duy trì với allowlist rõ.

### “Đã escape HTML thì vẫn giữ được rich text”

Nếu escape toàn bộ fragment, các tag định dạng được hiển thị như text. Với chức năng cần rich HTML, hãy dùng sanitizer phù hợp hoặc document model đã được render qua renderer tin cậy. Với text thuần, escaping/textContent là đúng.

### “Đã sanitize lúc lưu rồi không cần nghĩ thêm ở lúc hiển thị”

Không chắc. Policy có thể thay đổi, nội dung có thể bị sửa, consumer khác có renderer khác, hoặc frontend nối thêm HTML sau sanitize. Cần hợp đồng bảo mật xuyên suốt và kiểm soát HTML sink cuối.

### “DOMPurify cho phép href nên mọi URL đều an toàn”

Không. URI policy phải phù hợp sản phẩm; link điều hướng, redirect, scheme, host và server-side fetch cần được đánh giá riêng. Không tùy tiện nới cấu hình allowed URI.

### “HTML sanitizer cũng ngăn SSRF khi server fetch link”

Sai. Sanitizer xử lý markup được render trong browser, còn SSRF là vấn đề backend truy cập URL hoặc mạng. Một URL có thể phù hợp để click nhưng không nên được fetch từ server.

### “CSP chặn script nên có thể render raw HTML”

Không. CSP hỗ trợ giảm hậu quả nhưng không thay thế sanitation, và HTML injection vẫn có thể giả mạo giao diện, tạo link hoặc ảnh hưởng cấu trúc DOM.

### “React/Vue tự escape mọi thứ kể cả raw HTML sink”

Không. JSX interpolation/Vue interpolation khác với **dangerouslySetInnerHTML** và **v-html**. Khi dùng raw HTML sink, người phát triển phải kiểm soát nguồn markup và sanitizer policy.

### “Angular bypassSecurityTrustHtml là sanitizer”

Không. API bypass thể hiện lời khẳng định nội dung đã đáng tin; dùng nó với HTML chưa kiểm soát có thể làm vô hiệu hóa những hàng rào bảo vệ framework.

### “Markdown an toàn vì người dùng không viết HTML”

Không tự động. Markdown renderer có thể hỗ trợ raw HTML, URL, image hoặc plugins tạo HTML. Cần cấu hình parser và sanitize output hoặc dùng AST renderer với allowlist.

### “HTML chỉ chứa tag vô hại nên không cần kiểm tra thuộc tính”

Không. Một tag bình thường có thể có event handler hoặc URL không phù hợp. Allowlist phải bao gồm cả tag, attribute và value semantics.

### “Không còn script tag thì chắc chắn không có XSS”

Không. Event handlers, URL schemes, mutation, DOM clobbering, SVG/MathML hoặc những sink khác có thể gây rủi ro. Cần chính sách HTML fragment toàn diện và test đúng môi trường.

### “Sanitize trước rồi nối raw HTML sau cũng không sao”

Sai. Bất kỳ chuỗi markup chưa tin cậy được thêm vào sau sanitize đều có thể phá ranh giới. Hãy giữ dữ liệu mới ở dạng text node hoặc đưa toàn bộ fragment cuối qua policy.

### “Rich editor chỉ tạo HTML hợp lệ nên output của nó trusted”

Không. Người dùng có thể can thiệp network request, paste HTML khác hoặc dùng phiên bản editor đã bị thay đổi. Server phải xác minh dữ liệu nhận được, và output sink phải được bảo vệ.

### “Chỉ chạy sanitizer ở client là đủ cho mọi consumer”

Không. Email/PDF/admin/mobile có thể render cùng dữ liệu ở môi trường khác. Chính sách phải được thiết kế cho từng sink; dữ liệu lưu không được mặc định trở thành trusted HTML.

### “DOMPurify trên Node luôn tương đương browser”

Không chắc. Kết quả phụ thuộc DOM implementation và phiên bản thư viện. Cần cập nhật DOMPurify/jsdom, regression test và kiểm tra browser thực tế.

### “Muốn thêm ảnh thì cứ cho img + src tự do”

Đó là mở rộng quyền nội dung. Tốt hơn là upload asset theo policy, lưu asset ID và render bằng URL do ứng dụng quản lý; kiểm tra quyền/size/media type.

### “Nội dung đã an toàn về HTML thì tự động được phép xuất bản”

Không. Còn quy tắc owner, tenant, review, publish, moderation và dữ liệu cá nhân. Sanitization không thay authorization.

## 22. Checklist review pull request

- [ ] Đã xác định trường nào chỉ cần plain text và trường nào thật sự cần rich text.
- [ ] Plain text được render qua textContent/JSX interpolation, không qua innerHTML.
- [ ] Rich text có schema/policy về tag, attribute, URL, media, độ sâu và kích thước.
- [ ] Không nhận arbitrary HTML/CSS/JS nếu nghiệp vụ không cần.
- [ ] Dùng sanitizer dựa trên HTML parser được duy trì, không dùng regex blacklist làm lớp chính.
- [ ] Không cho script, event handlers, arbitrary iframe/form/object/embed/style.
- [ ] SVG/MathML/custom elements bị tắt nếu không cần.
- [ ] URL scheme và link destination tuân theo policy; không coi HTML escaping là URL validation.
- [ ] Link mở tab mới có thuộc tính rel phù hợp nếu sản phẩm hỗ trợ.
- [ ] Image/media được quản lý qua asset ID, upload checks và authorization.
- [ ] Không cho id/name hoặc DOM cấu trúc ngoài nhu cầu để giảm DOM clobbering.
- [ ] Không lạm dụng SafeString, triple-stash, bypassSecurityTrustHtml hoặc raw HTML helpers.
- [ ] Markdown parser, syntax highlighter và rich editor plugins được review như HTML producers.
- [ ] Sanitize sau khi Markdown đã chuyển thành HTML hoặc dùng renderer AST có allowlist.
- [ ] Không nối raw HTML hoặc mutate nguy hiểm sau sanitize.
- [ ] HTML sink cuối được kiểm soát; xem xét CSP/Trusted Types ở browser hỗ trợ.
- [ ] DOMPurify và jsdom được cập nhật đúng phiên bản, có security regression tests.
- [ ] Server/client/SSR/email/PDF policies được xác định rõ và không có fallback trả raw HTML.
- [ ] Có giới hạn byte input, size/depth/node/output và quotas.
- [ ] Dữ liệu từ database, queue, partner, paste/clipboard vẫn là untrusted.
- [ ] Có chính sách lưu raw/sanitized và versioned cache invalidation nếu cần.
- [ ] Authorization được kiểm tra khi xem/sửa/xuất bản tài liệu và gắn asset.
- [ ] Không trộn cache hoặc render context của các tenant.
- [ ] Có unit/integration tests cho event handlers, URL, SVG, HTML malformed, mXSS, DOM clobbering và rendering contexts.
- [ ] Error logs không ghi raw secret hoặc trả stack trace; sanitizer failure xử lý fail closed.
- [ ] Theo dõi thay đổi editor, sanitizer, DOM implementation, browser và HTML-to-PDF renderer.

## 23. Câu hỏi tự đánh giá

**Câu 1.** Khi chỉ cần hiển thị tên khách hàng, nên dùng innerHTML hay textContent?

**Trả lời:** Ưu tiên **textContent** hoặc template escaping mặc định. Tên là text, không cần HTML parser hay sanitizer rich text; dùng innerHTML mở bề mặt XSS không cần thiết.

**Câu 2.** Tại sao không thể chỉ xóa tag script để bảo đảm HTML an toàn?

**Trả lời:** HTML còn event handlers, URL schemes, namespace, DOM mutation, form, style và các cấu trúc khác. Cần sanitizer với allowlist tag/attribute/value theo đúng ngữ cảnh.

**Câu 3.** Sự khác nhau giữa HTML escaping và HTML sanitization là gì?

**Trả lời:** Escaping khiến các ký tự đặc biệt được hiển thị như văn bản, phù hợp plain text. Sanitization parse markup, giữ subset HTML hợp lệ theo policy và loại bỏ những khả năng ngoài policy, phù hợp rich text.

**Câu 4.** Vì sao một Markdown editor vẫn có thể tạo XSS?

**Trả lời:** Markdown renderer có thể chuyển link/image/raw HTML hoặc plugin output thành HTML. Nếu HTML đầu ra không được kiểm soát, browser sẽ parse markup không tin cậy. Cần parser config và sanitizer/AST renderer phù hợp.

**Câu 5.** Một API đã sanitize HTML khi lưu. Frontend lại nối thêm footer lấy từ request rồi gọi innerHTML. Có an toàn không?

**Trả lời:** Không. Footer chưa được sanitize nằm sau boundary và có thể trở thành markup tùy ý. Dùng text node hoặc sanitize fragment cuối cùng theo policy.

**Câu 6.** Vì sao link URL cần chính sách riêng dù tag a đã được allowlist?

**Trả lời:** Thuộc tính href quyết định hành vi điều hướng. Scheme, host và encoding có ý nghĩa bảo mật khác với tên tag. Cần sanitizer có URI policy và validation theo nghiệp vụ.

**Câu 7.** Tại sao một worker tạo PDF từ HTML rich text cần giới hạn file/network access?

**Trả lời:** HTML-to-PDF renderer có thể tải external URLs hoặc mở tài nguyên tùy cấu hình. Browser sanitizer không tự ngăn renderer backend truy cập file/mạng; cần converter sandbox và policy nguồn tài nguyên.

**Câu 8.** Trusted Types có thay thế HTML sanitizer không?

**Trả lời:** Không. Trusted Types yêu cầu một số sink nhận giá trị được tạo qua policy, nhưng policy phải thật sự sanitize/kiểm tra nguồn. Một policy chỉ trả nguyên input vẫn không an toàn.

**Câu 9.** Một rich-text document JSON có tự động chống XSS không?

**Trả lời:** Không. Nó hữu ích vì có schema và renderer kiểm soát, nhưng custom node/attribute như rawHtml hoặc link URL vẫn có thể thành sink nguy hiểm nếu không kiểm tra.

**Câu 10.** Vì sao không nên cho người dùng kiểm soát arbitrary style CSS trong bài viết?

**Trả lời:** CSS có thể thay đổi bố cục, ẩn/che nội dung hoặc tạo tải/remote resource ngoài ý định. Nên map các lựa chọn có kiểu sang class do ứng dụng sở hữu.

**Câu 11.** Điều gì khiến DOM clobbering khác với script tag injection?

**Trả lời:** DOM clobbering có thể lợi dụng các phần tử/thuộc tính như id/name làm thay đổi cách JavaScript truy cập object/DOM, ngay cả khi không có script trong fragment. Rich-text policy nên tránh các cấu trúc không cần thiết và ứng dụng không dựa vào named global properties.

**Câu 12.** Tại sao một bài viết hoàn toàn không có XSS vẫn có thể là vấn đề bảo mật?

**Trả lời:** Bài viết có thể thuộc tenant khác, bị xuất bản không đúng quyền, chứa thông tin cá nhân hoặc liên kết lừa đảo. Sanitization không thay thế authorization, moderation hay publish workflow.

## Kết luận

**Sanitize rich text là kiểm soát ngôn ngữ HTML mà dữ liệu không tin cậy được phép tạo ra, theo đúng ngữ cảnh hiển thị.** Nếu chỉ cần văn bản, hãy dùng **textContent hoặc escaping mặc định**. Nếu cần định dạng, ưu tiên document model có schema hoặc một HTML sanitizer được duy trì với **allowlist tag, attribute, URL và asset** rõ ràng; không tự viết regex sanitizer.

Một pipeline an toàn còn phải giữ **HTML sink cuối** trong tầm kiểm soát, tránh post-sanitization mutation, quản lý các nguồn từ Markdown/editor/paste, cập nhật DOM implementation, kiểm thử trên browser và hạn chế renderer email/PDF. **CSP, Trusted Types, authorization, quota và least privilege** là những lớp phòng vệ bổ sung, không phải lý do để tin raw HTML. Kết quả mong muốn là giữ được nội dung rich text hữu ích mà không trao cho người tạo nội dung quyền điều khiển trình duyệt, backend hoặc dữ liệu ngoài phạm vi.
