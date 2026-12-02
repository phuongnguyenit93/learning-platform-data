# HTML encoder — mã hóa đầu ra HTML đúng ngữ cảnh để ngăn dữ liệu trở thành mã thực thi

> **Chương:** Output encoding  
> **Bài học:** HTML encoder  
> **Phạm vi:** Application Security — Injection Prevention  
> **Trọng tâm:** Dữ liệu không tin cậy phải được xuất ra như **văn bản hoặc giá trị thuộc tính**, không được tự trở thành cấu trúc HTML, thuộc tính sự kiện hay mã JavaScript.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **HTML encoding**, input validation, URL encoding, JavaScript string encoding và HTML sanitization.
2. Nhận diện **ngữ cảnh đầu ra (output context)** khi dữ liệu đi vào text node, thuộc tính có dấu nháy, URL, CSS, JavaScript hoặc một DOM sink.
3. Hiểu vì sao cần mã hóa `&`, `<`, `>`, `"`, `'` đúng ngữ cảnh và vì sao **HTML entity encoding không phải bộ lọc XSS vạn năng**.
4. Dùng API/template có cơ chế escaping phù hợp trong **JavaScript, React, Vue, Angular, Python, Django/Jinja, PHP, Java, .NET và Go**.
5. Thiết kế đường đi dữ liệu **untrusted input → validate → lưu dạng dữ liệu → encode tại output sink** mà không tạo double encoding.
6. Kiểm tra các trường hợp **stored/reflected/DOM XSS**, nhập URL độc hại, dynamic attribute names, event handlers, Markdown/HTML preview và rich-text sanitization.
7. Viết unit/integration/browser tests để chứng minh input được **hiển thị như text**, không tạo phần tử hoặc xử lý sự kiện ngoài dự kiến.
8. Dùng CSP, Trusted Types, sandbox/iframe và content policies như các lớp hỗ trợ, không thay output encoding đúng ngữ cảnh.

## 1. HTML encoder là gì?

**HTML encoder** biến những ký tự có ý nghĩa cú pháp trong HTML thành **entity references** hoặc dạng mã hóa tương đương, để browser diễn giải chúng thành **dữ liệu hiển thị**, không thành phần tử/thuộc tính của document.

Ví dụ một người dùng nhập:

```text
<b>Xin chào</b>
```

Nếu ứng dụng ghép chuỗi đó trực tiếp vào HTML:

```html
<div class="message"><b>Xin chào</b></div>
```

browser tạo một phần tử `b`, mặc dù ứng dụng có thể chỉ muốn hiển thị nguyên văn đoạn text.

Nếu encoder xử lý input trước khi đưa vào **HTML text context**:

```html
<div class="message">&lt;b&gt;Xin chào&lt;/b&gt;</div>
```

browser hiển thị đúng chuỗi `<b>Xin chào</b>` như văn bản.

**Bất biến:** Người dùng được quyết định **nội dung** hiển thị nhưng không được tự quyết định **cấu trúc HTML hoặc hành vi thực thi** của trang.

## 2. Vì sao HTML encoding nằm trong phòng chống injection?

Lỗ hổng injection xuất hiện khi dữ liệu từ nguồn ít tin cậy được một bộ diễn giải coi là lệnh, truy vấn hoặc cú pháp có đặc quyền.

Với HTML:

- **Nguồn:** Form input, comment, profile, API, webhook, database, CMS, filename, kết quả tìm kiếm hoặc dữ liệu từ AI.
- **Điểm biên:** Template renderer, server-side HTML builder, DOM API hoặc web component.
- **Interpreter:** Browser HTML parser, DOM và các bộ xử lý liên quan.
- **Tác động:** Thay đổi cấu trúc trang, thêm event handler hoặc dẫn đến **cross-site scripting (XSS)** nếu dữ liệu được dùng trong context nguy hiểm.

HTML encoder là một dạng **output encoding**, không phải sanitizer chung. Nó đặc biệt hữu ích khi mục đích nghiệp vụ là **hiển thị text thuần**.

### Ví dụ đơn giản

```javascript
// KHÔNG AN TOÀN: userText không được trusted.
container.innerHTML = userText;

// AN TOÀN cho việc hiển thị text.
container.textContent = userText;
```

Khi dùng `textContent`, browser xây một text node, không parse `userText` thành HTML. Đây thường là cách tốt hơn việc tự viết encoder rồi ghép chuỗi HTML ở phía client.

## 3. Luồng dữ liệu và vị trí encoder

```mermaid
flowchart LR
    A[Untrusted input / stored data] --> B[Type + business validation]
    B --> C[Store as data]
    C --> D{Output context}
    D -->|HTML text| E[Text-node API / HTML text encoder]
    D -->|Quoted attribute| F[Safe attribute API / attribute encoder]
    D -->|URL attribute| G[URL policy + quoted attribute]
    D -->|JavaScript/CSS| H[Không dùng HTML encoder đơn lẻ]
    E --> I[Browser DOM]
    F --> I
    G --> I
    H --> J[Context-specific safe API]
    J --> I
```

Hai thời điểm cần phân biệt:

1. **Input boundary:** Kiểm tra kiểu, độ dài, hình dạng và quy tắc nghiệp vụ; không cho giá trị bất hợp lệ đi sâu.
2. **Output boundary:** Biết giá trị được đặt vào **ngữ cảnh nào**, rồi chọn encoder/API tương ứng.

**Không nên HTML-encode mọi giá trị trước khi lưu database.** Cách đó trộn dữ liệu nghiệp vụ với trình bày, dễ bị double encoding và không bảo vệ nếu dữ liệu được dùng trong JSON, SQL, JavaScript hoặc URL.

## 4. HTML parser có nhiều ngữ cảnh, không chỉ một

Một string có thể xuất hiện ở nhiều vị trí:

```html
<p>TEXT</p>
<input value="ATTRIBUTE_VALUE">
<a href="URL_VALUE">LINK_TEXT</a>
<script>JAVASCRIPT_SOURCE</script>
<style>CSS_SOURCE</style>
<div style="CSS_PROPERTY_VALUE"></div>
```

Mỗi vị trí có **cú pháp và rủi ro riêng**.

| Vị trí | Cách xử lý ưu tiên | HTML encoder đơn thuần đủ không? |
| --- | --- | --- |
| **HTML text node** | `textContent`/auto-escaping template | Có, nếu dùng đúng HTML text context |
| **Thuộc tính text có dấu nháy** | API thuộc tính an toàn hoặc attribute encoder | Có cho việc giữ value là dữ liệu, không cho mọi attribute |
| **`href`/`src`** | Validate URL scheme/destination + attribute escaping | Không |
| **`onload`/`onclick`** | Không đưa user string vào event handler source | Không |
| **`style`/CSS** | Typed CSS API + allowlist values | Không |
| **`<script>`** | Không chèn untrusted data vào script source | Không |
| **`srcdoc`/HTML fragment** | Tránh hoặc sanitize trong sandbox phù hợp | Không |
| **HTML comment** | Tránh chèn untrusted text trực tiếp | Không |
| **Rich HTML** | HTML sanitization theo allowlist | Encoder thuần sẽ hiện markup dưới dạng text |

**Context quyết định encoder**, không phải đuôi file, tên biến hay việc dữ liệu “đã đi qua một bộ escape” ở nơi khác.

## 5. Các ký tự thường được HTML-encode

Những ký tự cần cân nhắc gồm:

| Ký tự gốc | Entity thường gặp | Tại sao cần chú ý |
| --- | --- | --- |
| `&` | `&amp;` | Bắt đầu character references |
| `<` | `&lt;` | Bắt đầu HTML tag/markup |
| `>` | `&gt;` | Kết thúc tag; thường được escape phòng vệ |
| `"` | `&quot;` | Đóng thuộc tính bao bởi double quotes |
| `'` | `&#39;` hoặc `&#x27;` | Đóng thuộc tính bao bởi single quotes |

Trong **HTML text context**, tối thiểu `&` và `<` là đặc biệt quan trọng để tránh thay đổi cú pháp; encode thêm `>` thường được các thư viện hỗ trợ. Trong **attribute context**, ký tự quote đúng loại bao quanh giá trị phải được encode.

**Không cần và không nên tự tạo một bảng thay thế như giải pháp production.** Sử dụng encoder được duy trì hoặc API/template thực thi đúng context.

### Ví dụ output

```text
Input:     5 < 7 & "A" > 'B'
Encoded:   5 &lt; 7 &amp; &quot;A&quot; &gt; &#39;B'
Displayed: 5 < 7 & "A" > 'B'
```

Dạng encode cụ thể có thể khác theo thư viện, chẳng hạn dùng `&#x27;` thay `&#39;`. **Đánh giá theo tính an toàn và kết quả DOM**, không bắt buộc tất cả encoder tạo cùng một chuỗi bytes.

## 6. Vì sao `&` cần được encode?

Giả sử dữ liệu gốc chứa:

```text
&copy; và <b>in đậm</b>
```

Nếu ứng dụng muốn hiển thị chính xác những ký tự này dưới dạng text, encoder cần bảo đảm dấu `&` không mở một entity do input tạo ra, còn `<` không mở một tag.

Kết quả HTML text được mã hóa có thể là:

```html
&amp;copy; và &lt;b&gt;in đậm&lt;/b&gt;
```

Browser hiển thị `&copy; và <b>in đậm</b>` như những ký tự literal.

Nếu tự viết encoder theo nhiều bước mà mã hóa `&` **sau cùng**, có thể vô tình biến `&lt;` thành `&amp;lt;` (double encoding) khiến UI hiển thị `&lt;` thay vì `<`.

**Không lấy ví dụ về thứ tự replace làm lý do tự viết encoder.** Thư viện đúng chuẩn xử lý vấn đề này, bao gồm quotes và Unicode behavior, với phạm vi context rõ ràng.

## 7. HTML text context: cách dùng đơn giản nhất

Ví dụ template:

```html
<p>Xin chào, USER_NAME</p>
```

Nếu `USER_NAME` là dữ liệu do client điều khiển, nó phải được đưa vào như text:

- **Server template:** Interpolation có HTML auto-escaping bật.
- **Client DOM:** `textContent` hoặc `document.createTextNode`.
- **Frontend framework:** Cú pháp binding text mặc định (nếu framework làm text escaping).

JavaScript:

```javascript
const userName = "<i>Lan</i>";

const paragraph = document.createElement("p");
paragraph.textContent = "Xin chào, " + userName;

document.querySelector("#profile").append(paragraph);
```

Kết quả DOM là một phần tử `p` với text; **không tạo phần tử `i`**.

### Một trường hợp đặc biệt

Bên trong `textarea` hoặc `title`, HTML parser sử dụng trạng thái **RCDATA**, khác một text node thường. Hãy dùng API/template chuẩn thay vì đoán encoder thủ công; không ghép literal `</textarea>` do user tạo vào HTML response.

## 8. Thuộc tính HTML: luôn bao giá trị trong dấu nháy

Một input được đặt trong:

```html
<input value="USER_VALUE">
```

phải được mã hóa cho **quoted HTML attribute value**. Nếu không, dấu `"` trong input có thể đóng value sớm.

Ví dụ input:

```text
Lan" data-test="unexpected
```

Không được nối trực tiếp:

```javascript
// KHÔNG AN TOÀN:
const html = '<input value="' + userValue + '">';
```

Hướng ưu tiên ở phía browser:

```javascript
const input = document.createElement("input");
input.type = "text";
input.value = userValue;
```

Hướng server rendering:

```html
<!-- TEMPLATE: dùng attribute encoder/autoescape đúng framework -->
<input value="{{ user_value }}">
```

Dòng template là ký pháp minh họa cho template engine có autoescape phù hợp, **không phải lời khẳng định mọi `{{ }}` trên mọi framework tự an toàn**. Phải xác minh đúng engine/config và không tắt escaping.

**Dấu nháy là bắt buộc trong mẫu thiết kế an toàn.** Không thiết kế unquoted attribute values cho dữ liệu ngoài.

## 9. Unquoted attributes: một thiết kế cần tránh

Ví dụ:

```html
<input value=USER_VALUE>
```

Trong unquoted attribute context, khoảng trắng, `=`, `>`, dấu nháy, dấu backtick và các ký tự cú pháp có thể làm thay đổi cách parser tách thuộc tính, dù một encoder text escape một số ký tự.

**Không cố sửa bằng một danh sách ký tự cấm ad hoc.** Đổi template thành:

```html
<input value="ENCODED_ATTRIBUTE_VALUE">
```

rồi dùng **HTML attribute encoder** hoặc framework safe binding.

### Không nhầm giữa escape quote và URL/JS safety

Một giá trị đã được giữ nguyên trong thuộc tính vẫn có thể nguy hiểm nếu chính thuộc tính là:

```html
<a href="...">...</a>
<button onclick="...">...</button>
<div style="..."></div>
```

Quoted attribute encoding ngăn **phá cấu trúc thuộc tính**, không quyết định giá trị đó có phải URL hay code được phép hay không.

## 10. Dynamic attribute names không được lấy từ user

Một ứng dụng có thể ghép:

```javascript
// KHÔNG AN TOÀN: user chọn tên thuộc tính.
const html = "<div " + userAttributeName + '="' +
  encodedValue + '"></div>';
```

Ngay cả khi `encodedValue` được mã hóa hoàn hảo, **tên thuộc tính** có thể mang ý nghĩa đặc biệt: event handler, `style`, `srcdoc`, URL-bearing attribute, v.v.

Hướng đúng:

- Tên thẻ và tên thuộc tính được **ứng dụng sở hữu**.
- Nếu cần tùy biến, map một input enum sang tên thuộc tính đã duyệt.
- Dùng DOM API với **allowlist attribute names** và field-specific validation.
- Không cho untrusted data tạo `on*` event handler names.
- Không cho client tạo tùy ý `href`/`src`/`srcdoc`/`style`.
- Với CSS classes, dùng enum/class mapping phù hợp thay vì raw class logic có đặc quyền.

**HTML encoding xử lý dữ liệu trong attribute value, không bảo vệ trường hợp attacker quyết định chính cấu trúc HTML.**

## 11. Event handler attributes là JavaScript context

Ví dụ:

```html
<button onclick="DO_SOMETHING">Gửi</button>
```

Nội dung `onclick` được browser xử lý theo quy tắc JavaScript handler. Vì thế:

```javascript
// KHÔNG AN TOÀN:
const html =
  '<button onclick="' + encodeHtml(userCode) + '">Gửi</button>';
```

không trở thành an toàn chỉ vì `encodeHtml` escape dấu quote hoặc `<`. Browser có thể decode entities thành giá trị thuộc tính rồi thực thi như event handler source.

**Không dùng inline event handler chứa user data.** Dùng một function do code ứng dụng sở hữu:

```javascript
const button = document.createElement("button");
button.textContent = "Gửi";

button.addEventListener("click", () => {
  submitFormSafely();
});
```

Nếu handler cần một value, hãy giữ value ở biến/state và chuyển thành **tham số**, không biến value thành nội dung JavaScript source.

## 12. URL attributes: encoding không đánh giá scheme

Ví dụ:

```html
<a href="USER_URL">Xem tài liệu</a>
```

Một URL có thể không chứa `<`, `"` hay `'` nhưng vẫn không phù hợp chính sách liên kết, ví dụ dùng scheme khác HTTP(S) hoặc chuyển hướng đến host không được phép.

**Cần hai bước độc lập:**

1. **URL policy:** Parse URL, cho phép scheme/host/path theo nghiệp vụ, ngăn điều hướng không mong muốn.
2. **HTML attribute safety:** Đưa URL đã được phép vào quoted attribute qua DOM API/template encoder.

Ví dụ JavaScript:

```javascript
function approvedExternalLink(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  const parsed = new URL(rawUrl);
  if (!["https:", "http:"].includes(parsed.protocol)) {
    throw new TypeError("Unsupported URL scheme");
  }

  // Nếu sản phẩm chỉ chấp nhận một đối tác, thêm host allowlist
  // thay vì cho mọi HTTP(S) URL.
  return parsed.href;
}

const anchor = document.createElement("a");
anchor.textContent = "Xem tài liệu";
anchor.href = approvedExternalLink(userSuppliedUrl);
anchor.rel = "noopener noreferrer";
anchor.target = "_blank";
```

**Ví dụ chỉ xử lý scheme policy**, chưa có allowlist host, redirect/callback policy hoặc SSRF controls. Với server-side fetch, còn phải kiểm tra DNS/IP/redirect/network egress theo SSRF threat model; HTML encoder không làm việc đó.

## 13. JavaScript source: HTML encoder không đủ

Chèn dữ liệu vào `<script>` là một ngữ cảnh nguy hiểm:

```html
<script>
  const name = "USER_NAME";
</script>
```

Nếu user data được ghép vào JavaScript source, ứng dụng phải giải quyết **hai tầng parser**: HTML parser nhận ra thẻ `script` và JavaScript parser diễn giải nội dung bên trong.

Ngay cả sử dụng JSON serialization cho string cũng không được coi là đủ để nhúng tùy ý vào script trong HTML, vì **HTML parser có thể nhận ra `</script>` trong raw script content** trước khi JavaScript chạy.

**Ưu tiên:** Không chèn untrusted data vào JavaScript source. Gửi dữ liệu bằng JSON API và đọc như value, hoặc đặt text vào DOM bằng safe APIs.

Ví dụ client:

```javascript
const response = await fetch("/api/profile", {
  credentials: "same-origin"
});
if (!response.ok) throw new Error("Profile request failed");

const profile = await response.json();
document.querySelector("#name").textContent = profile.displayName;
```

Nếu server render dữ liệu initial state trong script là yêu cầu bắt buộc, cần dùng **serializer chuyên cho HTML-embedded JSON/JavaScript context** của framework đã review, xử lý cả HTML end-tag/parser hazards và CSP. Không dùng `JSON.stringify` đơn lẻ rồi ghép vào HTML string.

## 14. CSS context không được coi như HTML text

Một value trong:

```html
<div style="USER_STYLE"></div>
```

được browser diễn giải theo CSS parser. HTML attribute escaping có thể giữ dấu quote nhưng không hạn chế CSS properties, URL functions hoặc những cách ảnh hưởng giao diện/hành vi khác.

**Không chấp nhận raw CSS declarations do user cung cấp** chỉ vì đã HTML-encode. Với nhu cầu đơn giản, validate typed values và chọn property được application sở hữu.

```javascript
const size = Number(userPreferredSize);
if (!Number.isInteger(size) || size < 12 || size > 24) {
  throw new TypeError("Invalid font size");
}

element.style.fontSize = size + "px";
```

Hướng khác: map `theme = "light" | "dark"` sang các CSS class constants. `CSS.escape` được thiết kế cho một số trường hợp escape **CSS identifiers/selectors**, **không phải** sanitizer cho raw style declarations hoặc URL policy.

## 15. HTML comment, `srcdoc` và raw HTML fragment

Các context sau cần review riêng:

```html
<!-- USER_TEXT -->
<iframe srcdoc="USER_HTML"></iframe>
<template>USER_CONTENT</template>
```

- **HTML comment:** Dữ liệu có dấu kết thúc comment có thể làm thay đổi parser state; không đưa raw input vào comment vì “không hiển thị”.
- **`iframe srcdoc`:** Giá trị được hiểu như **một tài liệu HTML bên trong**, không phải text thuần. Outer attribute encoder không tự biến inner document thành an toàn.
- **`template`:** Nội dung được parse thành DOM subtree; nó có thể trở nên nguy hiểm khi ứng dụng lấy ra và chèn/activate qua logic không an toàn.
- **Raw fragment:** `innerHTML`, `outerHTML` và `insertAdjacentHTML` là các HTML parsing sinks; không đưa raw untrusted strings vào đó.

**Đơn giản nhất:** Nếu chỉ cần text, dùng text node; nếu cần cấu trúc, dựng DOM bằng createElement/append; nếu thực sự cho rich HTML, cần sanitizer và chính sách khác.

## 16. HTML encoding, sanitization, validation và CSP khác nhau

| Lớp | Mục đích | Ví dụ |
| --- | --- | --- |
| **Validation** | Chỉ chấp nhận giá trị đúng nghiệp vụ | ID ≤ 64 ASCII, URL HTTPS đúng host |
| **Encoding** | Đưa dữ liệu vào **đúng output context** | `&lt;` trong HTML text |
| **Sanitization** | Cho phép **một tập HTML markup** đã được kiểm soát | Chỉ `p`, `strong`, `a` có safe href |
| **Safe DOM/template API** | Tránh ghép chuỗi tạo cú pháp HTML | `textContent`, autoescape |
| **CSP** | Giảm khả năng chạy script ngoài chính sách | Nonce/hash, hạn chế script sources |
| **Trusted Types** | Ràng buộc một số DOM sinks trên platform hỗ trợ | Policy cho `innerHTML` |
| **Sandbox/origin isolation** | Giảm blast radius khi render nội dung phức tạp | Iframe sandbox/host riêng |

**Không có lớp nào thay thế tất cả các lớp khác.** Một input ngắn và hợp lệ có thể gây XSS nếu được đặt trực tiếp vào HTML source; CSP không sửa data-binding unsafe; sanitizer không thay kiểm tra URL/authorization ở backend.

## 17. Encoding tại lúc xuất, không lưu entity-encoded data làm nghiệp vụ

Giả sử người dùng nhập:

```text
Tom & Jerry
```

Nếu ứng dụng lưu `Tom &amp; Jerry` vào database, mọi nơi tiêu thụ field đều phải biết nó đã được encode cho HTML:

- API JSON có thể trả `Tom &amp; Jerry`, sai ý nghĩa chuỗi gốc.
- Email plain text hiển thị entity thô.
- HTML template autoescape lại thành `Tom &amp;amp; Jerry`.
- Search/index so sánh không đúng.
- Một chỗ decode rồi đưa vào `innerHTML` có thể tạo XSS.

**Lưu dữ liệu nguyên nghĩa** theo business policy, có normalization hợp lệ nếu cần. Tại từng output sink, chọn **context encoder hoặc safe API** đúng nhu cầu.

```mermaid
flowchart TD
    A[User input: Tom & Jerry] --> B[Type/length/business validation]
    B --> C[DB: Tom & Jerry]
    C --> D[JSON API: JSON serializer]
    C --> E[HTML: text encoder / textContent]
    C --> F[SQL: bound parameter]
    C --> G[Log: structured serializer]
    C --> H[CSV: CSV escaping + formula policy]
```

Đây là quy tắc **encode for the sink**, không phải “đã encode một lần là dùng ở mọi nơi”.

## 18. Reflected, stored và DOM XSS có cùng gốc ở output context

Ba nhóm thường gặp:

- **Reflected XSS:** HTTP input được phản hồi ngay vào HTML mà không xử lý đúng.
- **Stored XSS:** Dữ liệu được lưu (bình luận, tên hồ sơ, mô tả, filename…) rồi render không an toàn ở lần đọc sau.
- **DOM-based XSS:** JavaScript phía client lấy value không tin cậy và đưa vào DOM parsing/execution sink.

Ví dụ rủi ro phản chiếu:

```javascript
// KHÔNG AN TOÀN:
res.send("<p>Kết quả: " + req.query.term + "</p>");
```

Ví dụ stored:

```text
Người dùng A lưu comment
→ Database chứa comment
→ Người dùng B mở dashboard
→ Template chèn comment bằng raw HTML
→ Browser diễn giải comment thành markup
```

Ví dụ DOM:

```javascript
// KHÔNG AN TOÀN:
const raw = new URLSearchParams(location.search).get("message");
document.querySelector("#message").innerHTML = raw ?? "";
```

**Cách sửa đều bắt đầu từ việc biết sink context**, không phải từ việc comment có đến từ database, một API nội bộ hay một đường URL có vẻ đáng tin.

## 19. JavaScript DOM: chọn API không parse HTML

Khi mục tiêu là hiển thị nội dung từ người dùng, ưu tiên dựng DOM bằng **constant element names** và text node:

```javascript
function renderComment(container, comment) {
  if (typeof comment !== "string" || comment.length > 2_000) {
    throw new TypeError("Invalid comment");
  }
  const article = document.createElement("article");
  const paragraph = document.createElement("p");
  paragraph.textContent = comment;
  article.append(paragraph);
  container.replaceChildren(article);
}
```

- `article` và `p` do application quyết định, không từ user.
- `comment` được gán vào `textContent`, không bị HTML parser diễn giải.
- `replaceChildren` nhận nodes thay vì markup string.
- Length limit bảo vệ tài nguyên, **không phải lớp chống XSS chính**.

**Không phải mọi DOM property là safe sink cho mọi dữ liệu.** `textContent`/`input.value` là text; `href`, `onclick`, `style.cssText`, `innerHTML` và `srcdoc` có semantics khác.

## 20. Node.js/Express: HTML text encoding ở server

Khi buộc phải xây HTML string ở backend, dùng encoder được duy trì, ví dụ package `escape-html`:

```javascript
import express from "express";
import escapeHtml from "escape-html";

const app = express();
app.get("/greeting", (req, res) => {
  const name = typeof req.query.name === "string"
    ? req.query.name
    : "";
  if (name.length > 100) {
    return res.status(422).send("Invalid name");
  }
  res.type("html").send(
    "<!doctype html><p>Xin chào, " + escapeHtml(name) + "</p>"
  );
});
```

Ở đây `escapeHtml` dùng cho **HTML text context**. Package phải được cài đặt/kiểm soát version. Đây là ví dụ minh họa, không phải server đã có AuthN/CSRF/rate limits.

Nếu output chứa thuộc tính:

- Dùng attribute encoder đúng context và **bao value trong quotes**.
- Tag name/attribute name phải là constants/allowlist.
- `href`/`src` cần URL policy.
- Không dùng text encoder cho JS/CSS source.
- Không encode dữ liệu nghiệp vụ trước khi lưu DB.

Với project lớn, ưu tiên server template **autoescaping** thay vì nối HTML string.

## 21. React: interpolation trong JSX và raw HTML escape hatch

Trong React, giá trị được render trong JSX bình thường là dữ liệu:

```jsx
function Profile({ user }) {
  return (
    <section>
      <h2>{user.displayName}</h2>
      <p>{user.biography}</p>
    </section>
  );
}
```

Nếu `user.biography` chứa `<b>Lan</b>`, output xuất hiện như text, không tạo thẻ `b`.

**Không đưa raw user HTML vào `dangerouslySetInnerHTML`:**

```jsx
// KHÔNG AN TOÀN khi user.biography chưa được sanitize.
function BadProfile({ user }) {
  return <div dangerouslySetInnerHTML={{ __html: user.biography }} />;
}
```

Nếu thật sự có tính năng rich text, dùng sanitizer có allowlist rõ:

```jsx
import DOMPurify from "dompurify";

function RichBiography({ user }) {
  const safeHtml = DOMPurify.sanitize(user.biography, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"]
  });
  return <div dangerouslySetInnerHTML={{ __html: safeHtml }} />;
}
```

Phải chạy sanitizer đúng runtime/version, kiểm soát URL schemes và không nối lại raw content sau bước sanitize. Nếu không cần rich HTML, **render JSX text bình thường**.

Ngay cả JSX `href={user.link}` cũng cần validate URL; autoescaping không phải allowlist URL.

## 22. Vue: `v-text` khác `v-html`

Vue text binding:

```html
<template>
  <div>
    <p>{{ profile.displayName }}</p>
    <p v-text="profile.biography"></p>
  </div>
</template>
```

`{{ }}` và `v-text` dùng cho text. Ngược lại:

```html
<!-- KHÔNG NÊN với raw untrusted content -->
<div v-html="profile.biography"></div>
```

`v-html` đưa markup vào HTML context, nên chỉ dùng khi có nội dung rich HTML đã được sanitize và kiểm soát.

Binding URL như `:href="profile.websiteUrl"` cần URL scheme/destination policy riêng.

## 23. Angular: interpolation và security contexts

Angular hỗ trợ text interpolation và property binding:

```html
<p>{{ profile.displayName }}</p>
<input [value]="profile.displayName">
```

Angular có cơ chế sanitization theo một số security contexts, gồm HTML binding như:

```html
<div [innerHTML]="profile.richDescription"></div>
```

Tuy nhiên:

- Nếu chỉ cần text, ưu tiên interpolation.
- Không xây template source động từ untrusted strings.
- Không dùng `bypassSecurityTrustHtml` hoặc các `bypassSecurityTrust...` để bỏ qua sanitizer cho dữ liệu user.
- URL/resource URL contexts có rủi ro và policy khác.
- Kiểm thử thực tế theo framework version/config và escape hatches.

**Angular sanitization không thay authentication, authorization và URL allowlisting.**

## 24. Python: `html.escape`

Python standard library:

```python
from html import escape

user_name = '<b>Lan & "Bạn"</b>'
encoded = escape(user_name, quote=True)

assert encoded == "&lt;b&gt;Lan &amp; &quot;Bạn&quot;&lt;/b&gt;"
```

`quote=True` encode quote characters, phù hợp khi đưa data vào text hoặc attribute **có quotes và tên thuộc tính constant**.

```python
def render_name(name: str) -> str:
    if not isinstance(name, str) or len(name) > 100:
        raise ValueError("Invalid name")
    return "<p>" + escape(name, quote=True) + "</p>"
```

Không dùng `html.escape` thay URL policy, SQL binding, CSS/JS protection. Khi đã có template autoescape, không pre-encode để tránh double encoding.

## 25. Django templates: autoescaping và `format_html`

Trong cách dùng Django templates thông thường, interpolation được autoescape:

```django
<p>Xin chào, {{ user.display_name }}</p>
<input type="text" value="{{ user.display_name }}">
```

Cần audit `{% autoescape off %}`, filter `|safe` và Python `mark_safe(...)`: chúng có thể bypass escaping, không được áp raw user input.

```python
from django.utils.html import format_html

def profile_label(display_name):
    return format_html(
        '<span class="name">{}</span>',
        display_name
    )
```

`format_html` escape arguments nhưng **format string phải do developer sở hữu**. Attribute values vẫn có quotes; JS/CSS/URL contexts cần xử lý riêng.

## 26. Jinja2: cấu hình autoescape và `safe`

Jinja2 cho phép cấu hình HTML autoescape:

```python
from jinja2 import Environment, select_autoescape

environment = Environment(
    autoescape=select_autoescape(["html", "htm", "xml"])
)
template = environment.from_string("<p>{{ name }}</p>")
result = template.render(name="<b>Lan</b>")
assert "&lt;b&gt;Lan&lt;/b&gt;" in result
```

Không dùng:

```jinja2
{# KHÔNG NÊN với raw user data #}
{{ biography | safe }}
```

`Markup` từ MarkupSafe và `|safe` là **trust assertions**, không tự sanitize. Không tạo template source/format string từ user.

## 27. PHP: `htmlspecialchars`

Ví dụ PHP:

```php
<?php
function renderDisplayName(string $raw): string {
    if (mb_strlen($raw, "UTF-8") > 100) {
        throw new InvalidArgumentException("Name too long");
    }
    $safe = htmlspecialchars(
        $raw,
        ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5,
        "UTF-8",
        true
    );
    return "<p>" . $safe . "</p>";
}
```

- `ENT_QUOTES` encode single/double quotes.
- `ENT_SUBSTITUTE` thay invalid sequences theo policy; strict rejection cần check riêng.
- `ENT_HTML5` định nghĩa doctype behavior.
- `double_encode=true` phù hợp khi nguồn là dữ liệu gốc (kể cả entity-like text).
- `mb_strlen` cần mbstring extension.

Không dùng `htmlspecialchars` cho SQL/shell/URL policy hay JavaScript source. `htmlentities` không tự “an toàn hơn cho mọi context”.

## 28. Java: OWASP Java Encoder

OWASP Java Encoder có APIs theo HTML context:

```java
import org.owasp.encoder.Encode;

public final class ProfileHtml {
    public static String paragraph(String rawText) {
        return "<p>" + Encode.forHtmlContent(rawText) + "</p>";
    }
    public static String textInput(String rawValue) {
        return "<input value=\"" +
            Encode.forHtmlAttribute(rawValue) +
            "\">";
    }
}
```

- `forHtmlContent` dành cho HTML text.
- `forHtmlAttribute` dành cho HTML attribute value.
- Tag/attribute names và quote delimiters do code quyết định.
- `Encode.forHtml` cũng tồn tại, nhưng chọn API rõ context giúp audit.
- URL-bearing attributes cần URL policy trước khi encode.
- Không chuyển HTML-encoded text thành JS/CSS source.

## 29. ASP.NET Core/Razor: encoding mặc định và `Html.Raw`

Razor thông thường HTML-encode giá trị string khi render bằng biểu thức:

```cshtml
@model ProfileViewModel

<h2>@Model.DisplayName</h2>
<input type="text" value="@Model.DisplayName" />
```

Nếu `DisplayName` đến từ client, Razor encode value thay vì đưa raw markup vào HTML. Escape hatch cần review:

```cshtml
@* KHÔNG NÊN với raw user biography *@
<div>@Html.Raw(Model.Biography)</div>
```

`Html.Raw` tin string là HTML, **không tự sanitize**.

### Khi cần mã hóa từ .NET code

```csharp
using System.Text.Encodings.Web;

string raw = "<b>Lan & Bạn</b>";
string encoded = HtmlEncoder.Default.Encode(raw);
```

`HtmlEncoder` dùng cho HTML context; không thay URL validation hoặc JavaScript/CSS protection. Không pre-encode dữ liệu trước rồi lại để Razor autoencode vì sẽ double encoding.

Với `IHtmlContent`/raw markup helpers, cần xác định nguồn tin cậy. **“Đã đánh dấu HTML safe” không đồng nghĩa người dùng được quyền chọn markup.**

## 30. Go: `html/template` có contextual escaping

Package `html/template` hỗ trợ HTML output với contextual escaping, khác package `text/template` dành cho text tổng quát:

```go
package render

import (
    "html/template"
    "io"
)

var profileTemplate = template.Must(
    template.New("profile").Parse(
        "<h2>{{.DisplayName}}</h2>" +
        "<input value=\"{{.DisplayName}}\">",
    ),
)

type ProfileData struct {
    DisplayName string
}

func RenderProfile(w io.Writer, name string) error {
    return profileTemplate.Execute(w, ProfileData{
        DisplayName: name,
    })
}
```

`html/template` xử lý các context HTML/attribute/URL/JS/CSS mà nó hỗ trợ. Tuy vậy:

- Không dùng `template.HTML`/`template.JS` hay trusted typed wrappers để bọc raw user input.
- URL schemes/destinations vẫn cần business policy.
- Template source phải do developer sở hữu.
- Không concat raw HTML sau khi `Execute`.
- Không đổi sang `text/template` rồi tưởng `{{.Name}}` vẫn được HTML-escape.
- Vẫn phải kiểm soát input length, authentication và authorization.

## 31. Thymeleaf và Twig: text escaped khác unescaped

Nhiều template engines có APIs riêng cho text vs raw markup:

- Thymeleaf: `th:text` escape text, `th:utext` xuất markup không escape.
- Twig: `{{ displayName }}` được escape trong HTML templates khi autoescape bật; `|raw` bỏ qua escaping.

Ví dụ Twig:

```twig
<p>{{ displayName }}</p>
```

Rủi ro:

```twig
{# KHÔNG NÊN với raw user content #}
<div>{{ biography | raw }}</div>
```

Trong Thymeleaf, một fragment dùng `th:utext` cũng cần trust/sanitization policy. Nếu chỉ cần text, dùng `th:text`.

**Đừng giả định mọi template engine bật autoescape trong mọi template type.** HTML template, JavaScript template và plaintext template có thể cần behavior khác.

## 32. `data-*` và `aria-*`: giá trị có thể được diễn giải lại ở sink khác

Các thuộc tính text/metadata có thể được thiết lập bằng DOM APIs:

```javascript
const card = document.createElement("article");
card.setAttribute("aria-label", userLabel);
card.dataset.label = userLabel;
```

Với tên thuộc tính cố định, chúng không yêu cầu tạo markup string. Nhưng dữ liệu đọc lại vẫn là untrusted:

```javascript
const label = card.dataset.label ?? "";

// KHÔNG AN TOÀN: second HTML interpretation.
otherElement.innerHTML = label;

// ĐÚNG khi chỉ hiển thị text.
otherElement.textContent = label;
```

**Một lần nằm trong attribute không làm string trở thành trusted HTML.** Mỗi lần dữ liệu bước vào interpreter mới lại cần chọn đúng sink policy.

## 33. Rich text: khi nào encode, khi nào sanitize?

Hai tính năng khác nhau:

**A. Comment thuần text**

```text
Input:  <strong>Quan trọng</strong>
Output: Hiển thị nguyên chuỗi có dấu < >
```

→ HTML text encoding hoặc `textContent`.

**B. Rich-text description**

```text
Input:  <strong>Quan trọng</strong>
Output: Chữ được hiển thị đậm
```

→ HTML sanitization theo tag/attribute/URL allowlist.

| Nhu cầu | Hướng xử lý |
| --- | --- |
| Tên, label, error message | Text binding/encoding |
| Bình luận chỉ có text | Text binding/encoding |
| Markdown | Markdown parser + sanitizer/content policy |
| Rich text editor | HTML allowlist sanitizer |
| HTML email của app | Template autoescape cho dữ liệu ngoài |
| Preview HTML tài liệu bên thứ ba | Origin/sandbox riêng |
| Arbitrary HTML không giới hạn | Không chấp nhận nếu không có trust boundary phù hợp |

**Encoder giữ data thành text** và có thể làm mất rich formatting. **Sanitizer giữ một tập markup hợp lệ**, nhưng cần cấu hình/kiểm thử cẩn thận.

## 34. Sanitization dùng parser và allowlist, không chỉ regex

Một sanitizer rich HTML nên:

1. Parse HTML bằng thư viện được duy trì.
2. Chỉ giữ tags/attributes hợp lệ; không chỉ loại `script`.
3. Chặn event handler attributes `on*`.
4. Kiểm tra URL schemes/destinations cho `href`/`src`/`srcset` nếu có.
5. Hạn chế `style`, SVG/MathML/foreign content nếu không cần.
6. Định nghĩa iframe/form/embed/object/media policy.
7. Chèn output tại sink có chủ đích.
8. Không nối raw input trở lại **sau** sanitize.
9. Test browser parsing edge cases và URLs.
10. Cập nhật thư viện; xem xét re-sanitize stored content khi policy đổi.

```mermaid
flowchart LR
    A[Raw rich HTML] --> B[Input size limits]
    B --> C[HTML parser + allowlist sanitizer]
    C --> D[Policy-controlled HTML fragment]
    D --> E[Controlled DOM insertion]
    F[URL/content policy] --> C
```

**Không viết regex tìm/xóa `<script>` làm HTML sanitizer.** Browser HTML parser có nhiều context và trạng thái, không thể được thay bằng vài chuỗi replace.

## 35. Markdown có thể trở thành HTML

Markdown thường hỗ trợ links, images, code fences và đôi khi raw HTML:

```markdown
**Quan trọng**: Xem [tài liệu](https://example.test/docs).
```

Khi chuyển Markdown do người dùng cung cấp thành HTML:

- Disable raw HTML nếu không cần.
- Sanitize rendered HTML theo policy.
- Validate link/image schemes và destinations.
- Giới hạn input/rendered size và nesting.
- Test code fences phải hiện code literal, không chạy scripts.
- Review plugins như syntax highlighting, autolinkers.
- Nếu preview dùng iframe, áp origin/sandbox policy.
- Không copy rendered HTML giữa các hệ thống rồi coi nó trusted.

**Markdown-to-HTML là bước chuyển interpreter.** Escape toàn input trước parser có thể đổi semantics; dùng một pipeline parse/sanitize/render rõ ràng hơn.

## 36. HTML email, PDF, WebView và preview là những sinks độc lập

Cùng một `displayName` trong DB có thể được đưa vào:

- HTML email.
- PDF generator dùng HTML template.
- Admin dashboard.
- Helpdesk/ticketing viewer.
- Mobile WebView.
- Export HTML.
- Third-party CMS.

```text
DB: displayName = "<b>Lan</b>"
    ↓
HTML email template có autoescape
    ↓
Email client hiển thị nguyên chuỗi như text
```

**Không copy raw HTML fragments giữa hệ thống rồi giả định cùng policy.** WebView/PDF renderer có thể hỗ trợ script/network/file access khác nhau và cần isolation/resource controls riêng.

## 37. Quoted attribute encoding bảo vệ cú pháp, không bảo vệ ý nghĩa

Một số thuộc tính vẫn có rủi ro dù value đã quote/encode đúng:

| Thuộc tính | Vấn đề còn lại |
| --- | --- |
| `value` trong input text | Có thể làm lộ PII trái quyền |
| `title`/`aria-label` | Misleading UI/privacy |
| `href` | URL scheme/host/redirect policy |
| `src`/`srcset` | Resource destinations, tracking |
| `class` | UI logic/class names có thể bị lợi dụng |
| `id`/`name` | DOM collisions và DOM clobbering |
| `style` | CSS parser/value policy |
| `onclick` | JavaScript source; không chấp nhận raw user data |
| `srcdoc` | Inner HTML document |
| `formaction` | URL/action semantics |

**DOM clobbering** có thể xuất hiện nếu user được quyền tạo elements và đặc biệt là IDs/names ảnh hưởng lookup trong DOM/window/form collections. HTML attribute encoding **không ngăn** user chọn cấu trúc DOM được phép. Dùng trusted markup, constant selectors và sanitizer phù hợp.

## 38. Entity decoding và second-order DOM XSS

Giả sử server trả một attribute được encode đúng:

```html
<div data-label="&lt;b&gt;Lan&lt;/b&gt;"></div>
```

Khi HTML parser xử lý, `dataset.label` trả về giá trị text `<b>Lan</b>`. Nếu một component sau đó đưa nó vào `innerHTML`, text lại bị parse thành markup.

```javascript
const label = document.querySelector("div").dataset.label;

// KHÔNG AN TOÀN: parse lần hai.
target.innerHTML = label;

// ĐÚNG khi chỉ hiển thị text:
target.textContent = label;
```

**Encoding không gắn nhãn an toàn vĩnh viễn lên string.** Mỗi khi nó được decode/đưa qua một parser mới, phải đánh giá lại trust boundary và sink.

## 39. JSON trong HTML: `<script type="application/json">` vẫn có HTML parser

Một số SSR frameworks nhúng initial state:

```html
<script type="application/json" id="initial-state">
  USER_JSON_DATA
</script>
```

Dù `type="application/json"` khiến đoạn script thường không được thực thi như JavaScript, **HTML parser vẫn nhận biết điểm kết thúc `</script>`**. Nếu ghép raw `JSON.stringify(object)` vào HTML, JSON có thể chứa chuỗi làm thay đổi HTML document structure.

Hướng ưu tiên:

1. Gửi dữ liệu qua JSON API và đọc bằng `fetch`/`response.json()`.
2. Nếu SSR hydration bắt buộc, dùng serializer được framework thiết kế cho **HTML-embedded JSON**.
3. Kiểm tra parser hazards như dấu `<` và script end-tag; không chỉ escape quotes theo JSON.
4. Không viết inline JS code bằng raw user string interpolation.
5. Không đưa secrets/authorization-only data vào initial state.
6. Test page render với dữ liệu chứa text giống HTML end-tag.
7. Áp CSP và caching/privacy policy phù hợp.

**JSON serialization bảo vệ cú pháp JSON; đưa JSON vào HTML tạo thêm một lớp HTML parser.** HTML encoder thông thường cũng không thể được dùng tùy ý trong JavaScript source mà giữ đúng dữ liệu/thực thi.

## 40. CSP và Trusted Types: phòng vệ nhiều lớp

**Content Security Policy (CSP)** có thể hạn chế nguồn script và execution behaviors bằng HTTP response header. Một chính sách có nonces/hashes thích hợp cho inline scripts do app sở hữu có thể giúp hạn chế XSS.

**Trusted Types** trên browser hỗ trợ có thể yêu cầu ứng dụng sử dụng trusted typed values tại một số DOM injection sinks, giảm khả năng chuyển string tùy ý thành HTML/script source.

Nhưng:

- CSP không sửa việc một component dùng `innerHTML = untrusted` thành thiết kế đúng.
- CSP `Report-Only` **chỉ báo cáo**, không enforce.
- `unsafe-inline`/wildcard hoặc các chính sách quá rộng giảm hiệu lực.
- Trusted Types policy **không tự sanitize**; nếu policy tạo trusted HTML từ raw user input, vẫn nguy hiểm.
- Browser support và framework integration khác nhau; không dựa vào Trusted Types làm lớp duy nhất.
- Một default policy quá permissive có thể vô hiệu hóa mục tiêu.
- CSP không ngăn mọi dạng UI redress/data exposure nếu app cố tạo markup sai.

### Thứ tự triển khai khuyến nghị

1. Loại bỏ các đường ghép HTML/JS source không cần thiết.
2. Dùng autoescape/template và safe DOM APIs.
3. Nếu cần rich HTML, sanitizer có allowlist.
4. Bổ sung CSP, Trusted Types, sandbox/origin isolation theo threat model.
5. Test browser thực tế và theo dõi violation reports.
6. Không log secrets/raw payload chỉ vì CSP báo vi phạm.

## 41. Khi dùng HTML encoder thủ công, xác định contract của helper

Một helper nội bộ tên `escape` dễ gây hiểu nhầm:

```typescript
function escape(value: string): string {
  // ...không rõ dành cho HTML, SQL, URL hay JS?
}
```

Khi review, phải hỏi:

- **Context:** HTML text hay quoted attribute?
- **Encoding:** UTF-8/Unicode và lỗi malformed được xử lý thế nào?
- **Entity handling:** Dữ liệu đã có `&lt;` được coi là raw hay pre-encoded?
- **Null/type:** `null` có bị chuyển thành chuỗi "null" ngoài ý định không?
- **Markup trust:** Helper trả plain string hay một safe-HTML wrapper?
- **Next sink:** Có bị decode/reinsert vào HTML parser không?
- **Library version:** Đang dùng encoder nào, có regression suite không?
- **Attribute semantic:** Có xử lý URL, event handler, CSS? Nếu không, caller phải làm gì?

Đặt tên hàm rõ hơn, chẳng hạn `encodeHtmlText` hoặc `encodeHtmlAttributeValue`, và **không hứa an toàn cho mọi sink**.

### Ưu tiên API hơn helper

```javascript
// Thường tốt hơn xây fragment string:
node.textContent = untrustedText;

// Thay vì phải nhớ encoder nào:
node.innerHTML = '<span>' + encodeHtmlText(untrustedText) + '</span>';
```

Lựa chọn đầu giảm số lần chuyển đổi qua HTML parser và dễ kiểm thử.

## 42. Taint tracking: dữ liệu đi qua DB không tự trusted

Một chuỗi có thể đi qua:

```mermaid
flowchart TD
    A[External input] --> B[Validation]
    B --> C[Database]
    C --> D[REST/GraphQL API]
    D --> E[Browser component]
    E --> F{Sink}
    F -->|textContent| G[Text node]
    F -->|innerHTML| H[HTML parser]
    I[Safe HTML encoder / sanitizer] --> H
    J[Source provenance + review] --> F
```

Dữ liệu trong DB có thể được tạo bởi người dùng khác, webhook hoặc integration bị compromise. **Source provenance và validation tại input không cấp quyền markup tại output**.

Cần xem:

- Raw text đã lưu có được HTML-encode tại template không?
- Một API trả JSON rồi client gán field vào `innerHTML` không?
- Admin dashboard có bypass escaping để xem “đầy đủ” không?
- Email/report exports có một renderer khác?
- Dữ liệu có được đưa vào URL/CSS/JS contexts mà không policy không?
- Một sanitizer output có bị ghép thêm raw content ở hậu xử lý không?

**Mỗi đường đi tới HTML sink phải có kiểm soát tương ứng**. Không kết luận an toàn chỉ vì một trang đã sửa.

## 43. Test encoder: kiểm tra DOM behavior, không chỉ chuỗi entity

Khi test output encoding, có thể assert:

1. Người dùng nhập `<b>Lan</b>` thì UI hiển thị đúng text.
2. DOM **không có** phần tử `b` mới được tạo từ input.
3. Một chuỗi chứa `&` không bị mất hoặc đổi nghĩa.
4. Single/double quotes không phá quoted attribute.
5. Entity-like text `&lt;` vẫn xuất hiện nguyên nghĩa khi yêu cầu.
6. Text có Unicode/emoji và combining characters được giữ.
7. Text có newline được xử lý đúng chính sách hiển thị.
8. Field bị `null`/missing có fallback không tạo raw markup.
9. Cùng dữ liệu qua server render, client hydration và export không có sink thiếu encoding.
10. Không có code path khác dùng raw HTML helpers.

Một unit test chỉ so encoded output `"&lt;"` có thể giúp bắt regression, nhưng **chưa đủ chứng minh DOM không tạo node/event handler**. Dùng DOM test hoặc browser integration test cho các trường hợp quan trọng.

## 44. Vitest + jsdom: input được render như text

Ví dụ unit test dưới môi trường jsdom:

```javascript
// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

function renderComment(container, comment) {
  const paragraph = document.createElement("p");
  paragraph.textContent = comment;
  container.replaceChildren(paragraph);
}

describe("safe text rendering", () => {
  it("giữ markup-like input là text, không tạo elements", () => {
    const root = document.createElement("div");
    const input = '<span id="unexpected-element">Lan</span>';

    renderComment(root, input);

    expect(root.textContent).toBe(input);
    expect(root.querySelector("#unexpected-element")).toBeNull();
    expect(root.querySelectorAll("span")).toHaveLength(0);
  });

  it("giữ ampersand và entity-like text nguyên nghĩa", () => {
    const root = document.createElement("div");
    const input = "Tom & Jerry &lt;3";
    renderComment(root, input);
    expect(root.textContent).toBe(input);
  });

  it("giữ quotes và Unicode trong text", () => {
    const root = document.createElement("div");
    const input = 'Lan "A" & bạn 😀';
    renderComment(root, input);
    expect(root.textContent).toBe(input);
  });
});
```

**Giới hạn:** jsdom không phải browser engine đầy đủ; test này chứng minh behavior của `textContent` và DOM structure. Browser E2E vẫn cần cho template render, URL handling, sanitizer và CSP policies.

## 45. Test server HTML encoding bằng Python

Với `html.escape`:

```python
from html import escape

def render_paragraph(value: str) -> str:
    return "<p>" + escape(value, quote=True) + "</p>"

def test_html_text_encoding():
    value = '<em title="hello">Lan & bạn</em>'
    output = render_paragraph(value)

    assert "<em" not in output
    assert "&lt;em" in output
    assert "&amp;" in output
    assert "&quot;" in output

def test_entity_like_input_is_not_pre_trusted():
    output = render_paragraph("&lt;script&gt;")
    assert "&amp;lt;script&amp;gt;" in output
```

Test này kiểm tra HTML output string, không chứng minh cách một browser khác xử lý đầy đủ DOM. Với Django/Jinja/Flask, thêm integration test trên **template engine thật**, vì config autoescape và `safe` flags có thể khác unit helper.

### Test quote trong attribute

Nếu dùng attribute encoder, nên render:

```text
Input:    Lan" data-extra="unexpected
Expected: value vẫn là một attribute duy nhất
```

**Không chỉ assert encode quote theo bytes**: parse kết quả bằng HTML parser trong test và chứng minh không tạo `data-extra` attribute ngoài ý định.

## 46. Java/.NET/Go/PHP: kiểm tra đúng encoder trong runtime

Một test matrix theo stack:

| Runtime | API cần kiểm thử | Bất biến |
| --- | --- | --- |
| Java | `Encode.forHtmlContent` | Input không tạo tag HTML |
| Java | `Encode.forHtmlAttribute` | Không thoát ra khỏi quoted attribute |
| .NET | `HtmlEncoder.Default.Encode` | Raw text không trở thành markup |
| ASP.NET Razor | `@Model.DisplayName` | Autoencoding còn bật |
| Go | `html/template.Execute` | Contextual encoding hoạt động |
| PHP | `htmlspecialchars` + flags | Quotes/ampersand/less-than được encode |
| Django | Template interpolation | Không có `safe`/`autoescape off` ngoài ý muốn |
| Jinja | HTML autoescape | Đúng environment/template type |

Ví dụ ngắn trong Go:

```go
package render

import (
    "bytes"
    "strings"
    "testing"
)

func TestRenderProfileEscapesMarkup(t *testing.T) {
    var out bytes.Buffer
    raw := "<strong>Lan</strong>"

    if err := RenderProfile(&out, raw); err != nil {
        t.Fatal(err)
    }

    if strings.Contains(out.String(), "<strong>") {
        t.Fatal("untrusted markup became raw HTML")
    }
    if !strings.Contains(out.String(), "&lt;strong&gt;") {
        t.Fatal("expected escaped markup text")
    }
}
```

**Test code này giả định import `RenderProfile` từ cùng package với mục 30.** Không cần một bypass payload lớn; ký tự markup đơn giản đã đủ phân biệt text với tag.

## 47. Browser E2E: chứng minh không có node ngoài ý định

Ví dụ Playwright với test app đã seed sẵn một comment marker:

```javascript
import { test, expect } from "@playwright/test";

test("comment markup is displayed as text", async ({ page }) => {
  // Fixture: một comment có literal content
  // '<span id="injected-marker">demo</span>'.
  await page.goto("/comments/test-fixture");

  const comment = page.locator("[data-testid='comment-content']");
  await expect(comment).toContainText(
    '<span id="injected-marker">demo</span>'
  );

  await expect(page.locator("#injected-marker")).toHaveCount(0);
});
```

Test này cần fixture/database và `baseURL` của ứng dụng. Với content thay đổi theo người xem, chạy lại dưới role thường/admin và trên đường email/preview nếu những renderer đó độc lập.

### Những gì E2E phải quan sát

- Nội dung có hiển thị nguyên nghĩa không?
- DOM có phát sinh element/attribute ngoài dự kiến không?
- URL-bearing elements có giữ scheme/host policy không?
- Có CSP violations hoặc errors vì escaping sai không?
- Server render và client hydration có mismatch không?
- Rich text sanitization có giữ formatting được phép nhưng bỏ unsafe attrs không?
- Người không có quyền có thấy dữ liệu riêng tư không?

**Không coi “không chạy alert” là đủ**: ứng dụng có thể bị DOM structure injection hoặc data leakage mà test chỉ nhìn execution indicator sẽ bỏ qua.

## 48. Ma trận kiểm thử theo ngữ cảnh output

| Trường hợp | Output sink | Kết quả mong đợi |
| --- | --- | --- |
| `<b>Lan</b>` trong displayName | HTML text | Hiển thị text, không tạo `b` |
| `Tom & Jerry` | HTML text | Giữ dấu `&` |
| `&lt;` là input literal | HTML text | Hiển thị đúng `&lt;`, không bị decode thành markup ngoài ý định |
| Quotes `"` và `'` | Quoted attribute | Không đóng attribute sớm |
| Input có dấu `=`/space | Unquoted attribute | Không dùng unquoted layout cho data |
| Dynamic attribute name | HTML builder | Không cho client quyết định tên |
| Event handler-like input | `onclick` | Không ghép vào handler source |
| URL scheme ngoài allowlist | `href` | Từ chối hoặc fallback policy |
| HTTPS URL tới host không được phép | `href` | Reject khi có host allowlist |
| URL có query chứa `&` | `href` | URL policy rồi attribute encoding |
| CSS declaration do client gửi | `style` | Không dùng raw CSS string |
| CSS size số 12–24 | `element.style.fontSize` | Áp typed range, constant property |
| Raw HTML trong comment | `innerHTML` | Không chèn; chuyển sang textContent |
| HTML-like text trong `data-label` | `dataset` | Có thể lưu text; dùng text sink khi đọc lại |
| `</script>` trong initial JSON | HTML-embedded JSON | Serializer chuyên dụng hoặc JSON API |
| String trong `<script>` source | JS context | Không dùng HTML text encoder làm bảo vệ |
| Raw HTML trong iframe `srcdoc` | Inner HTML | Policy/sandbox/sanitization riêng |
| HTML comment chứa marker kết thúc | HTML comment | Tránh chèn raw untrusted data |
| SVG/MathML trong rich content | HTML sanitizer | Từ chối nếu không cần |
| `on*` event attributes trong rich content | Sanitizer | Loại theo allowlist policy |
| Markdown raw HTML | Markdown renderer | Disable/sanitize theo policy |
| Markdown URL scheme nguy hiểm | Link renderer | Không tạo active URL |
| React ordinary JSX text | Browser DOM | Text được escape |
| React `dangerouslySetInnerHTML` raw | DOM parser | Bị chặn trong code review/test |
| Vue `v-html` với raw input | DOM parser | Không dùng nếu chưa sanitize |
| Django `|safe` trên user data | Server template | Không được đánh dấu trusted |
| Razor `Html.Raw` trên user data | Server template | Không bypass encoding |
| Go `template.HTML` trên user data | Server template | Không bypass contextual escaping |
| External HTML email template | Email renderer | Data được autoescape đúng |
| Preview/WebView | Rich HTML renderer | Origin/sandbox/content policy |
| Stored comment từ tenant khác | Admin UI | Vẫn encode, không tin DB |
| Input quá dài | Validation | Reject/cap theo business, không thay output encoding |
| CSP policy permissive | Browser defense | Không dùng CSP như giải pháp duy nhất |
| Entity bị double encode | UI regression | Hiển thị đúng literal data |
| Output được decode rồi reinsert | DOM sink | Re-evaluate context, không raw innerHTML |

**Ma trận phải được áp cho các renderer thực của sản phẩm**: một giá trị có thể an toàn ở trang profile nhưng lỗi ở email, notification, PDF hoặc admin dashboard.

## 49. Canonicalization, entity decoding và double encoding

### Không tự decode “cho dễ hiển thị”

Giả sử dữ liệu gốc của user là:

```text
&lt;script&gt;
```

Nếu ứng dụng lưu nguyên chuỗi này, khi hiển thị như text phải cho ra **chính ký tự literal `&lt;script&gt;`**, không tự decode thành cấu trúc markup.

Khi render bằng template autoescape, dấu `&` được encode:

```html
&amp;lt;script&amp;gt;
```

Browser hiển thị nguyên chuỗi mà user đã gửi.

Nhưng nếu một middleware gọi entity decoder trước khi gán `innerHTML`, nó có thể biến text thành markup. Vì vậy:

- Xác định khi nào entity decoding/HTML parsing diễn ra.
- Không decode input một cách nhiều lần không có contract.
- Không HTML-encode dữ liệu trước DB rồi lại template-encode.
- Không dùng `html.unescape`, `decodeEntities` hoặc tương đương như một bước “vệ sinh dữ liệu”.
- Nếu phải nhận legacy data đã encode sẵn, đặt **migration/canonicalization policy** rõ, không âm thầm đoán từng value.
- Test round trip: input → storage → API → HTML text → browser textContent.

**Double encoding thường gây sai hiển thị; double decoding hoặc unsafe re-parsing có thể tạo lỗ hổng.** Cần phân biệt hai hiện tượng.

## 50. Những anti-pattern cần tìm khi review code

Dấu hiệu rủi ro ở frontend:

```javascript
// KHÔNG NÊN với raw untrusted strings.
element.innerHTML = userDescription;
element.outerHTML = userDescription;
element.insertAdjacentHTML("beforeend", userDescription);
document.write(userDescription);
```

Dấu hiệu ở templates:

```text
React: dangerouslySetInnerHTML với raw user data
Vue: v-html với raw user data
Angular: bypassSecurityTrustHtml không có trust boundary
Jinja: |safe, Markup(raw_input)
Django: |safe, mark_safe(raw_input), autoescape off
Razor: Html.Raw(raw_input)
Twig: |raw
Thymeleaf: th:utext
Go: template.HTML(raw_input)
Server string building: "<div>" + raw_input + "</div>"
```

**Không phải mọi lần xuất hiện API này chắc chắn là bug.** Có thể output là HTML fragment do developer sở hữu hoặc đã đi qua sanitizer. Reviewer phải trace nguồn và kiểm chứng policy, không tự động kết luận dựa trên tên hàm.

Những câu hỏi cần hỏi ngay:

1. Value đến từ đâu và có thể bị user/tenant khác điều khiển không?
2. Nó đang được đặt vào text, attribute, URL, JS, CSS, comment hay rich HTML?
3. Có qua encoder đúng context không? Có bị decode/re-parsed sau đó không?
4. Có dùng helper đánh dấu “safe” để bypass escaping?
5. Có dùng CSP/Trusted Types như cái cớ chèn raw HTML không?
6. Cùng field xuất hiện ở những trang/email/export khác không?
7. Có test DOM structure và không chỉ test “không alert” không?

## 51. Case study: bình luận và thông báo trên nền tảng đa tenant

Một nền tảng học tập cho người dùng tạo bình luận, hiển thị tên bài học, gửi email thông báo và cho quản trị viên xem audit dashboard.

### Thiết kế cũ

- API chỉ kiểm tra comment không quá 2.000 ký tự.
- DB lưu nguyên comment.
- Trang bài học dùng `innerHTML` để hiển thị comment.
- Admin dashboard dùng template `|safe` để “giữ định dạng”.
- Email HTML ghép comment vào chuỗi thủ công.
- Một component copy `data-comment` vào `innerHTML` khi mở modal.
- `Content-Security-Policy` có cấu hình nhưng cho phép quá nhiều inline scripting.
- Test chỉ xem comment có được lưu và trả API JSON không.

Rủi ro:

- **Stored XSS** ở trang bài học hoặc dashboard.
- **DOM XSS** khi modal diễn giải lại data.
- HTML email khác nhau về renderer, dễ hỏng layout/hiển thị dữ liệu ngoài ý muốn.
- Multi-tenant exposure nếu authorization cũng thiếu.
- Length validation không ngăn markup injection.

### Thiết kế cải tiến

1. **Input:** `comment` là text thuần, có type/length/business policy rõ.
2. **Storage:** Lưu text nguyên nghĩa, không HTML-encode trước.
3. **API:** Dùng JSON serializer đúng chuẩn, không đưa HTML entity vào payload mặc định.
4. **Trang bài học:** React JSX text hoặc `textContent`; không `innerHTML`.
5. **Admin dashboard:** Server template autoescaping; không `|safe`.
6. **Modal:** Đọc data và gán `textContent`, không HTML parsing.
7. **Email:** HTML template engine có autoescape cho comment.
8. **Rich formatting:** Nếu sản phẩm mở rộng sang Markdown, thêm parser/sanitizer pipeline riêng thay vì đổi toàn bộ sang raw HTML.
9. **Links:** URL attributes có scheme/host policy và proper attribute handling.
10. **Authorization:** Tenant/user được phép đọc comment theo resource, độc lập với output encoding.
11. **Defense-in-depth:** CSP và Trusted Types khi hỗ trợ, không làm mất safe APIs.
12. **Testing:** Test input giống markup, quote, ampersand, entity-like text, Unicode; test tất cả renderer và admin path.

```mermaid
flowchart TD
    A[User comment] --> B[Validation + AuthZ]
    B --> C[Store plain data]
    C --> D[JSON API]
    C --> E[Email template autoescape]
    D --> F[React JSX text / textContent]
    D --> G[Admin template autoescape]
    F --> H[Safe browser rendering]
    G --> H
    E --> I[Email client]
    J[Rich HTML optional] --> K[Parser + sanitizer + policy]
    K --> H
```

**Kết quả:** Một comment có text nhìn giống HTML vẫn hiển thị nguyên văn ở mọi nơi; không có path nào cho phép nó trở thành markup/handler source ngoài thiết kế.

## 52. Encoding không thay authentication, authorization hay privacy policy

Một giá trị có thể được HTML-encode hoàn hảo nhưng **vẫn không nên được gửi tới người xem**.

Ví dụ:

```json
{
  "email": "private@example.test",
  "salary": "confidential"
}
```

Nếu user khác tenant không có quyền nhận những fields này, encode chúng thành text không sửa được lỗi lộ dữ liệu.

Các lớp riêng:

- **AuthN:** Caller là ai?
- **AuthZ:** Caller có quyền với object/field không?
- **Validation:** Value có đúng type/length/grammar không?
- **Output encoding:** Data có được browser coi là data thay vì markup/source không?
- **Logging privacy:** Có lộ data qua log/analytics/telemetry không?
- **CSP/sanitization:** Có giảm tác động khi cần render rich content không?

**Một security review tốt không chỉ tìm `innerHTML`**, mà còn xem caller có quyền xem dữ liệu được đưa vào trang hay không. XSS và data exposure là các trục bảo mật liên quan nhưng độc lập.

## 53. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Chỉ cần validate input không có `<script>`.” | XSS phụ thuộc output context; input filter không thay encoder. |
| “HTML encoder dùng được cho JavaScript/CSS/URL.” | Mỗi interpreter có syntax/policy riêng. |
| “Đã escape dấu `<` là đủ.” | Ampersand, quotes và context-specific syntax cũng quan trọng. |
| “Unquoted attributes được encoder tự cứu.” | Dùng quoted attribute values và correct encoder. |
| “Đã escape attribute nên `onclick` an toàn.” | Browser vẫn xử lý handler value như JavaScript source. |
| “`href` đã encode là URL được phép.” | Cần scheme/host/destination policy. |
| “Một string đã đi qua DB là trusted.” | Stored data vẫn có thể từ user ngoài. |
| “JSON.stringify bảo vệ initial state trong HTML.” | Còn HTML script end-tag/parser hazards. |
| “HTML-encode trước khi lưu là đúng.” | Dễ double encode, sai APIs và không bảo vệ sink khác. |
| “Có `innerHTML` là luôn bug.” | Có thể dùng với HTML từ nguồn đã tin/sanitize; phải kiểm tra provenance/policy. |
| “Sanitizer chỉ cần xóa thẻ script.” | Còn event attrs, URL schemes, SVG/MathML và markup phức tạp. |
| “Markdown là plain text.” | Parser có thể tạo HTML và links/resources. |
| “React JSX mặc định nguy hiểm như innerHTML.” | Interpolation thông thường là text escaping; raw HTML API mới cần review. |
| “Angular bypassSecurityTrustHtml là sanitizer.” | Đây là trust bypass, không tự làm raw string an toàn. |
| “Django `|safe` làm dữ liệu sạch.” | Nó đánh dấu safe, không sanitize. |
| “Razor `Html.Raw` chỉ bỏ encode một lần, vô hại.” | Có thể đưa markup do user chọn vào HTML parser. |
| “Go `text/template` tự HTML-escape như `html/template`.” | Hai packages có security contracts khác nhau. |
| “CSP đã chặn mọi XSS nên không cần escaping.” | CSP defense-in-depth, có cấu hình/hỗ trợ/bypass riêng. |
| “Trusted Types tự làm sạch HTML.” | Policy tạo trusted values phải an toàn. |
| “Không có popup/alert nghĩa đã an toàn.” | DOM structure injection/data leak không cần popup. |
| “Encoded text vào `data-*` là trusted cho mọi use.” | Khi đọc lại và đưa vào sink mới, phải kiểm soát lại. |
| “Trả text an toàn nghĩa có quyền xem nó.” | AuthZ độc lập với output encoding. |

## 54. Checklist review HTML encoder

- [ ] Đã xác định mọi output contexts nơi untrusted strings được hiển thị?
- [ ] Có phân biệt HTML text, quoted attribute, URL, JS, CSS, comments, raw HTML và srcdoc?
- [ ] Mọi HTML text được render qua template autoescape hoặc text DOM API?
- [ ] Attribute values luôn có quotes và attribute encoder/binding đúng?
- [ ] Tag names và attribute names do app sở hữu, không từ raw user input?
- [ ] Không ghép raw user text vào inline event handler attributes?
- [ ] `href`/`src`/`formaction` có URL policy ngoài HTML escaping?
- [ ] Không đưa untrusted strings vào `style` declarations hoặc raw CSS source?
- [ ] Không chèn raw user strings vào `<script>`/HTML-embedded JSON bằng `JSON.stringify` đơn lẻ?
- [ ] Không dùng HTML text encoder như bộ chống SQL, command, LDAP, XPath hoặc prompt injection?
- [ ] Dữ liệu lưu trong DB còn giữ ý nghĩa gốc, không bị HTML-encode tràn lan trước khi lưu?
- [ ] Có phát hiện và tránh double encoding/decode rồi parse lại ở sink khác?
- [ ] Frontend không gán raw untrusted values vào `innerHTML`/`outerHTML`/`insertAdjacentHTML`?
- [ ] DOM code ưu tiên `textContent`/`createTextNode`/constant element names?
- [ ] Dữ liệu trong `data-*`/`aria-*` khi dùng lại vẫn được coi là untrusted?
- [ ] React không dùng `dangerouslySetInnerHTML` cho raw user data?
- [ ] Vue không dùng `v-html` với raw untrusted data?
- [ ] Angular không dùng bypassSecurityTrust APIs cho user strings?
- [ ] Django/Jinja/Twig không dùng `safe`/`raw`/`autoescape off` ngoài trust policy?
- [ ] Razor không dùng `Html.Raw` để chèn user string?
- [ ] Go HTML output dùng `html/template` và không cast user input sang `template.HTML`?
- [ ] PHP dùng `htmlspecialchars` với flags/encoding rõ, không bỏ quotes?
- [ ] Java dùng HTML text/attribute encoder đúng context?
- [ ] Nếu cho rich HTML, có HTML sanitizer được duy trì, tag/attribute/URL allowlist và tests?
- [ ] Markdown render có raw HTML/link/image policy và sanitization phù hợp?
- [ ] SVG/MathML/iframe/srcdoc/HTML email/WebView có threat model và origin/sandbox policy?
- [ ] CSP và Trusted Types chỉ là phòng vệ bổ sung, không thay escaping?
- [ ] Có test cả reflected, stored và DOM paths, không chỉ request hiện tại?
- [ ] Test DOM có chứng minh không sinh element/attribute mới từ input?
- [ ] Test entity-like input, ampersand, quotes, Unicode, newline và long values?
- [ ] Browser E2E kiểm tra trang public, admin, email/preview nếu có?
- [ ] Có test cùng dữ liệu qua SSR, hydration, API JSON và DOM re-render?
- [ ] Không log raw payload độc hại/secrets vào validation errors, audit hoặc analytics?
- [ ] Field/object authorization vẫn được áp trước khi xuất thông tin riêng tư?
- [ ] Khi thêm component/template mới, có regression tests và code review các raw HTML escapes?

## 55. Ghi nhớ

**HTML encoder** giúp browser hiểu dữ liệu từ nguồn không tin cậy là **văn bản hoặc giá trị thuộc tính**, thay vì cú pháp tạo markup/hành vi. Hiệu quả của nó phụ thuộc vào **context đầu ra**.

Tám nguyên tắc quan trọng:

1. **Biết đúng context:** HTML text, quoted attribute, URL, JavaScript, CSS, comment và rich HTML khác nhau.
2. **Ưu tiên safe APIs:** `textContent`, JSX interpolation và framework/template autoescaping giảm việc phải tự chọn encoder.
3. **Giữ HTML attributes an toàn:** Quote values, tên thuộc tính cố định, encoder đúng context.
4. **Không coi URL/JS/CSS là HTML text:** Chúng còn có semantics và policies khác; event handler source không chứa untrusted text.
5. **Encode khi xuất:** Lưu dữ liệu nghiệp vụ như dữ liệu; tránh pre-encoding, double-encoding và unsafe re-decoding.
6. **Rich HTML cần sanitizer:** Cho phép tập markup có kiểm soát; không tự viết bộ lọc `script` bằng regex.
7. **Phòng vệ nhiều lớp:** CSP/Trusted Types/sandbox, input limits và authorization là lớp bổ sung chứ không thay output encoding.
8. **Kiểm thử theo DOM và mọi đường xuất:** Stored/reflected/DOM, admin UI, email, preview, JSON hydration, browser E2E và multi-tenant.

**Bất biến quan trọng nhất:** **Người dùng được quyền cung cấp nội dung dữ liệu theo hợp đồng nhưng không được tự biến dữ liệu đó thành HTML syntax, JavaScript/CSS source, URL có quyền ngoài chính sách hoặc một chỉ thị thực thi trong trình duyệt.**









