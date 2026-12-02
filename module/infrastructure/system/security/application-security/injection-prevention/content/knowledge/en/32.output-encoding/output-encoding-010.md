# Không encode sai context: đặt dữ liệu vào đúng ngữ cảnh đầu ra

## 1. Vì sao “đã escape” vẫn có thể bị injection?

**Output encoding** là quá trình biểu diễn một giá trị dữ liệu bằng các ký tự phù hợp để **parser ở đầu nhận không hiểu giá trị đó thành cú pháp điều khiển**. Ví dụ: khi muốn hiển thị ký tự `<` trong một đoạn HTML text, renderer phải tạo text node hoặc biểu diễn phù hợp như `&lt;` thay vì để trình duyệt coi ký tự đó là đầu một thẻ.

**Context** là vị trí dữ liệu sẽ được đặt vào trong một ngôn ngữ: HTML text, thuộc tính HTML, chuỗi JavaScript, giá trị URL, CSS declaration, JSON, XML, SQL và nhiều ngữ cảnh khác. Mỗi parser hiểu dấu nháy, dấu gạch chéo, ký tự đặc biệt và trình tự decode **khác nhau**.

Lỗi **encode sai context** xuất hiện khi một giá trị được xử lý bằng cơ chế dành cho **ngữ cảnh A**, nhưng lại được đưa vào **ngữ cảnh B**. Câu nói “chuỗi này đã HTML-escape” không chứng minh rằng nó an toàn để trở thành JavaScript source, một URL navigation, CSS source, SQL expression hoặc tên thuộc tính HTML.

Ví dụ đơn giản:

```js
const userText = "<b>Xin chào</b>";

// Đúng nếu mục tiêu là hiển thị nguyên văn:
element.textContent = userText;

// Sai nếu muốn hiển thị text thuần:
element.innerHTML = userText;
```

Với `textContent`, trình duyệt tạo nội dung văn bản, không diễn giải chuỗi thành HTML. Với `innerHTML`, cùng một chuỗi đi qua **HTML parser** và có thể trở thành markup. Vấn đề ở đây không nằm ở việc dữ liệu có dấu `<`, mà nằm ở **API sink và parser mà ứng dụng giao quyền cho dữ liệu**.

Bài **“Không encode sai context”**, thuộc chương **Output encoding** của mô-đun **Injection Prevention**, hướng dẫn cách giữ ranh giới dữ liệu/cú pháp cho XSS và HTML injection, đồng thời phân biệt output encoding với các kỹ thuật khác dành cho SQL/NoSQL, OS command, LDAP, XPath, template và prompt injection.

### Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Nhận diện ngữ cảnh **thực tế** mà dữ liệu đi vào, kể cả khi dữ liệu qua nhiều parser.
2. Chọn **textContent/auto-escaping template** cho HTML text và quy tắc phù hợp cho HTML attribute.
3. Phân biệt **URL component encoding** với kiểm tra scheme/origin và HTML attribute encoding.
4. Tránh chèn dữ liệu vào **inline JavaScript, event handler, CSS source, HTML comment và tên tag/attribute**.
5. Hiểu vì sao `JSON.stringify` không tự đủ khi JSON được nhúng trực tiếp bên trong `<script>` của HTML.
6. Tránh double-encoding, double-decoding và second-order XSS qua dữ liệu lưu trữ.
7. Kết hợp validation, output encoding, HTML sanitization, CSP và Trusted Types đúng vai trò.
8. Thiết kế kiểm thử chứng minh payload vẫn là **text/literal value** ở đúng điểm render.

## 2. Muốn encode đúng, phải biết những parser nào tham gia

Một request nhập tên hiển thị có thể đi qua những bước sau:

```mermaid
flowchart TD
    A["Request: giá trị không tin cậy"] --> B["Validation kiểu/độ dài và quyền"]
    B --> C["Storage: dữ liệu chuẩn theo domain"]
    C --> D{"Output sink?"}
    D -->|"HTML text"| E["Template auto-escape hoặc textContent"]
    D -->|"HTML attribute"| F["Attribute API / quoted attribute encoding"]
    D -->|"URL"| G["Validate URL + encode component"]
    D -->|"JavaScript"| H["Tránh inline code; JSON serialization phù hợp"]
    D -->|"CSS"| I["Fixed property + typed/allowlisted value"]
    E --> J["Browser HTML / DOM"]
    F --> J
    G --> J
    H --> J
    I --> J
```

Dữ liệu có thể đi qua **nhiều ngôn ngữ lồng nhau**. Ví dụ:

```text
HTTP JSON response
    -> JavaScript object
    -> template builder
    -> HTML attribute
    -> URL navigation

hoặc

Server-side HTML template
    -> <script> raw-text HTML context
    -> JavaScript parser
    -> chuỗi JS
    -> DOM innerHTML (HTML parser một lần nữa)
```

Một cách encoding chỉ phù hợp với parser đầu tiên có thể không bảo vệ parser tiếp theo. Bởi vậy, cách tiếp cận nên là **giữ dữ liệu có kiểu**, tránh đi qua source-string parser không cần thiết và **xử lý tại sink cuối**.

### Ba câu hỏi trước khi output

1. **Dữ liệu sẽ đi vào API nào?** `textContent`, `setAttribute`, `href`, `innerHTML`, `eval`, `style.cssText` hay một template server?
2. **Parser nào thực sự diễn giải nó?** HTML tokenizer, JavaScript engine, URL parser, CSS parser hay SQL parser?
3. **Ý nghĩa nghiệp vụ là gì?** Text nguyên văn, URL đã xác minh, số pixel, enum lựa chọn, hay HTML được phép có một tập tag nhỏ?

Nếu câu trả lời là **“một chuỗi tùy ý được ghép vào source của ngôn ngữ khác”**, hãy tìm API typed/structured thay vì cố viết một bộ escape chung.

## 3. Bản đồ output context và cách bảo vệ

| Ngữ cảnh đầu ra | API hoặc cơ chế nên ưu tiên | Phương án dễ sai |
| --- | --- | --- |
| HTML text node | `textContent`, `createTextNode`, template auto-escape | Nối vào `innerHTML` |
| Giá trị HTML attribute thông thường | API DOM với **tên attribute cố định**, template quote + escape | Ghép cả attribute name/value thành HTML |
| URL query parameter | `URL` + `URLSearchParams` / `encodeURIComponent` ở component | Gắn raw input vào URL rồi nhét vào HTML |
| URL điều hướng `href`/`src` | Parse, giới hạn scheme/origin/path, dùng DOM property | Chỉ HTML-escape `javascript:...` |
| JavaScript data | External JSON endpoint + `JSON.parse`, hoặc safe data binding | Nội suy vào `<script>` source |
| CSS property value | Fixed property, value có kiểu/allowlist | Nối input thành `style` hoặc `<style>` source |
| CSS selector identifier | API selector hoặc `CSS.escape` theo đúng identifier context | Dùng `CSS.escape` để “sanitize” mọi CSS value |
| HTML rich content | HTML sanitizer cấu hình chặt + safe DOM sink | HTML escape khiến mất markup, hoặc render raw HTML |
| Event-handler attribute | `addEventListener` với function do code định nghĩa | `onclick="...rawInput..."` |
| JSON HTTP response | JSON serializer + `Content-Type: application/json` | Nối JSON string thủ công hoặc gửi như HTML |
| SQL/NoSQL query | Bind parameters, typed query builder | Dùng HTML encoder để “sanitize SQL” |
| OS process | Executable cố định + argument array | Dùng URL/HTML escape rồi nối shell command |
| CSV/spreadsheet cell | CSV serialization + công thức/formula policy | Chỉ HTML escape hoặc chỉ CSV quote |
| Log/terminal | Structured logging + neutralize control chars ở viewer | Tin rằng HTML encoding phù hợp cho terminal |

**Cảnh báo:** bảng trên mô tả cách chọn **cơ chế theo context**. Một thao tác có thể đi qua hơn một context, đặc biệt URL được in trong HTML attribute hoặc JSON được nhúng trong HTML. Khi đó cần thiết kế đường dữ liệu để **mỗi parser không nhận cú pháp ngoài ý định**, thay vì áp ngẫu nhiên nhiều bộ escape.

## 4. HTML text context: encode để ký tự vẫn là ký tự

HTML text là phần giữa các thẻ:

```html
<p>Nội dung hiển thị ở đây</p>
```

Khi viết HTML string ở phía server, các ký tự như `&` và `<` phải được biểu diễn sao cho HTML tokenizer không hiểu thành entity hoặc markup ngoài chủ ý. Bộ template có auto-escape thường thực hiện việc này.

Ví dụ text người dùng muốn hiển thị nguyên văn:

```text
Tôi thích <code> & "ký hiệu"
```

Nếu được biểu diễn đúng trong HTML source, trình duyệt vẫn phải hiển thị đúng ký tự gốc, không tạo thẻ `code` mới.

### 4.1. DOM sink an toàn: textContent

```js
const label = document.querySelector("#comment");
const input = '<img src=x onerror=alert(1)>';

label.textContent = input;
```

`textContent` không parse `input` thành HTML. Đây là thuộc tính đặc biệt quan trọng với dữ liệu từ API, WebSocket, database, user profile hoặc kết quả mô hình AI.

### 4.2. Tạo cấu trúc DOM bằng node APIs

```js
function renderComment(container, author, body) {
  const article = document.createElement("article");
  const heading = document.createElement("h3");
  const paragraph = document.createElement("p");

  heading.textContent = author;
  paragraph.textContent = body;

  article.append(heading, paragraph);
  container.replaceChildren(article);
}
```

Markup cố định do code tạo ra; các giá trị `author` và `body` chỉ trở thành text. Không cần tự chạy hàm `htmlEscape` khi gán vào `textContent`: nếu encode trước thành `&lt;`, user có thể nhìn thấy literal `&lt;` thay vì `<` vì `textContent` không decode HTML entities.

### 4.3. Server template auto-escaping

Ví dụ EJS:

```ejs
<p><%= user.displayName %></p>
```

Trong EJS, `<%= ... %>` tạo output được HTML-escape theo ngữ cảnh thông thường của thư viện; `<%- ... %>` render **unescaped HTML** và không phù hợp với text không tin cậy.

**Không suy ra mọi template engine đều có context-aware escaping đầy đủ** chỉ vì nó có cơ chế autoescape. Cần xem ngữ cảnh cụ thể: HTML text khác URL, JavaScript trong script, CSS hoặc event-handler attribute. Tốt nhất là không nội suy dữ liệu vào các context nguy hiểm đó.

## 5. HTML attribute context: phải cố định tên và quote giá trị

HTML attribute là dữ liệu nằm trong cấu trúc của một thẻ, ví dụ:

```html
<input type="text" title="Giá trị ở đây">
```

Nếu xây HTML string thủ công, **giá trị attribute phải được đặt trong dấu nháy** và encode theo attribute context để dấu nháy/`&`/`<` không làm đổi cấu trúc markup. Trong server template, chỉ dùng API hoặc helper phù hợp, không chỉ escape text theo kiểu tùy hứng.

### 5.1. Cách tốt nhất khi có DOM: setAttribute với tên cố định

```js
function setTooltip(button, rawTooltip) {
  if (typeof rawTooltip !== "string" ||
      rawTooltip.length > 200) {
    throw new Error("INVALID_TOOLTIP");
  }
  button.setAttribute("title", rawTooltip);
}
```

Với tên attribute `title` cố định, `setAttribute` đặt giá trị DOM trực tiếp, không parse nó như HTML source. Không cần HTML-escape `rawTooltip` trước.

**Nhưng `setAttribute` không tự bảo đảm an toàn cho mọi attribute**. Một URL trong `href`, `src`, `formaction` hoặc một event attribute có semantics riêng cần policy bổ sung. Đừng nhận **tên attribute** từ user rồi gọi `setAttribute(userName, userValue)` tùy ý.

### 5.2. Anti-pattern: ghép attribute vào HTML

```js
// KHÔNG AN TOÀN:
container.innerHTML =
  '<button title="' + rawTooltip + '">Xem</button>';
```

Nếu `rawTooltip` chứa ký tự có ý nghĩa kết thúc thuộc tính, parser có thể đọc markup khác với cấu trúc dự định. Gắn thêm double quote bằng string concatenation không làm chuỗi an toàn.

### 5.3. Quy tắc attribute khi buộc server render HTML

- Tên tag và tên attribute do code quyết định; không cho user tạo `on...`, `srcdoc` hoặc attribute bất kỳ.
- Luôn quote giá trị; tránh unquoted attribute context.
- Sử dụng **attribute-escaping của template engine** hoặc DOM API.
- Với boolean attributes và các kiểu đặc biệt, dùng API riêng, không suy từ chuỗi `"false"`.
- Không dùng HTML attribute encoding như một cách kiểm tra **URL scheme**, **CSS value**, **JavaScript code** hoặc quyền truy cập.

Ví dụ `title="&quot;..."` có thể an toàn về **cú pháp HTML attribute**, nhưng nếu nội dung ấy được đọc ra rồi đưa vào `eval`, vẫn phát sinh injection ở parser sau.

## 6. Không phải mọi thuộc tính HTML đều là “text attribute”

Các thuộc tính có semantics đặc biệt cần biện pháp khác nhau.

| Nhóm | Ví dụ | Vì sao chỉ escape HTML chưa đủ? |
| --- | --- | --- |
| URL/navigation | `href`, `src`, `action`, `formaction` | URL scheme như `javascript:` hoặc đích ngoài chính sách |
| Event handlers | `onclick`, `onload`, `onerror` | Giá trị bị diễn giải như JavaScript source |
| HTML source | `srcdoc` | Giá trị là HTML document cần sanitization/isolation |
| CSS | `style` | Giá trị bị CSS parser diễn giải thành declarations |
| Multi-URL | `srcset` | Có grammar chứa nhiều URL và descriptors |
| Namespace/embedding | `xlink:href` trong SVG, embed/object attrs | Có semantics URL hoặc document |
| Dữ liệu bình thường | `title`, `aria-label`, `alt`, `data-*` | Có thể an toàn dưới dạng text nhưng vẫn bị sử dụng sai ở bước sau |

Ví dụ sau không nên dùng:

```html
<!-- KHÔNG AN TOÀN: user không được cung cấp JS source. -->
<button onclick="USER_INPUT">Bấm</button>
```

Thay bằng:

```js
button.addEventListener("click", () => {
  handleApprovedAction();
});

button.setAttribute("aria-label", rawLabel);
```

Handler là function do code định nghĩa. `rawLabel` chỉ là text của `aria-label`. **Không bao giờ lấy label làm code để thực thi**.

## 7. URL context: encode component khác với kiểm tra URL được phép

Một trong những lỗi phổ biến nhất là:

> “Tôi đã dùng `encodeURIComponent` nên URL này an toàn.”

`encodeURIComponent` phù hợp khi mã hóa **một thành phần của URI**, ví dụ query parameter value. Nó **không xác thực** scheme, origin, host, path, redirect, DNS hoặc quyền của người dùng.

### 7.1. Cách tạo query parameter

```js
function makeSearchUrl(rawQuery) {
  if (typeof rawQuery !== "string" ||
      rawQuery.length === 0 ||
      rawQuery.length > 200) {
    throw new Error("INVALID_SEARCH");
  }

  const url = new URL("/search", window.location.origin);
  url.searchParams.set("q", rawQuery);
  return url;
}

const link = document.createElement("a");
link.href = makeSearchUrl('C++ & <SQL>').href;
link.textContent = "Xem kết quả";
```

`URLSearchParams` thực hiện serialization của query component; không cần nối thủ công `?q=` rồi xử lý các dấu `&`, `=` hoặc khoảng trắng.

**Nếu URL sau đó được in vào HTML source ở phía server, vẫn cần encoding phù hợp với HTML attribute**. Cách xây URL có cấu trúc không tự tạo ra chuỗi an toàn để ghép vào HTML source không quote.

### 7.2. Không encode nguyên URL như một component

Nếu truyền cả `https://example.org/path?q=x` vào `encodeURIComponent`, ký tự phân cách của URL cũng bị mã hóa, khiến nó trở thành **một component text**, không còn cấu trúc URL ban đầu. Ngược lại, nối raw query value vào URL có thể làm nó trở thành một parameter mới.

Hãy phân biệt:

- **Tạo cấu trúc URL:** `new URL(...)`.
- **Tạo query/path component:** `url.searchParams.set(...)` hoặc encoder chuyên dụng đúng thành phần.
- **Kiểm tra URL đích:** scheme/host/origin/credentials/port/path theo policy.
- **Đặt URL vào DOM:** `a.href = approvedUrl.href`.
- **Đưa URL vào HTML string:** attribute encoding đúng ngữ cảnh, không tự ghép.

### 7.3. URL hợp lệ cú pháp chưa chắc được phép

Một URL có thể được parser chấp nhận nhưng không phù hợp với ứng dụng: scheme không được duyệt, host ngoài allowlist, embedded credentials, redirect, host gần giống hoặc một path khác quyền.

Ví dụ chỉ cho điều hướng tới **hai origin HTTPS cụ thể**:

```js
const ALLOWED_ORIGINS = new Set([
  "https://docs.example.org",
  "https://help.example.org",
]);

function approvedHelpUrl(rawUrl) {
  if (typeof rawUrl !== "string" ||
      rawUrl.length < 1 ||
      rawUrl.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const value = new URL(rawUrl);

  if (value.protocol !== "https:" ||
      !ALLOWED_ORIGINS.has(value.origin) ||
      value.username !== "" ||
      value.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }

  return value;
}

const approved = approvedHelpUrl(
  "https://docs.example.org/guide"
);

anchor.href = approved.href;
```

`new URL(rawUrl)` ở đây chỉ chấp nhận URL có thể parse dạng absolute; nếu cần relative URLs, phải thiết kế chính sách riêng với base URL trusted, không vô thức coi `//other-host` là relative path nội bộ.

**Đối với backend fetch URL**, kiểm tra origin trên browser chưa đủ để chặn SSRF: phải kiểm soát DNS/IP, redirects, private networks và network egress theo threat model server. URL encoding không thay các bước đó.

## 8. JavaScript context: đừng biến input thành source code

JavaScript string literal, template literal, regex literal và code expression có grammar riêng. HTML escape hoạt động với HTML parser, **không tương đương** với JavaScript string escaping.

### 8.1. Anti-pattern: nội suy vào inline script

```html
<script>
  // KHÔNG AN TOÀN nếu giá trị đến từ template interpolation raw.
  const greeting = "USER_VALUE";
</script>
```

Một giá trị có dấu quote hoặc escape sequence có thể ảnh hưởng cú pháp JavaScript nếu nội suy vào chuỗi theo cách thủ công. Ngay cả khi JS string đã được quote bằng JSON serializer, còn một vấn đề **HTML parser của thẻ `script`** — xem mục 9.

### 8.2. Ưu tiên tách dữ liệu khỏi script

```js
// JavaScript nằm trong file .js do developer kiểm soát.
const response = await fetch("/api/me", {
  headers: { Accept: "application/json" },
});

if (!response.ok) {
  throw new Error("PROFILE_UNAVAILABLE");
}

const profile = await response.json();
document.querySelector("#greeting").textContent =
  profile.displayName;
```

Ở đây:

- Network response được deserialize thành dữ liệu.
- Không có raw value ghép thành JS source.
- Khi render tên, `textContent` không tạo HTML.
- Backend phải trả `Content-Type: application/json` đúng và kiểm soát authorization.
- API vẫn cần validate profile shape/length và bảo vệ các use case khác.

### 8.3. Tự quote bằng dấu nháy là không đủ

Không dùng:

```js
// KHÔNG AN TOÀN:
const source = 'const name = "' + rawName + '";';
eval(source);
```

Vấn đề là `eval` thực thi source string, không phải tên có ký tự đặc biệt. **Đừng dùng `eval`, `new Function` hoặc script generator** khi chỉ cần lưu và hiển thị dữ liệu.

### 8.4. JavaScript template literal cũng là cú pháp

Template literal có backticks, `${...}`, escape sequences và có thể được tagged template xử lý theo quy tắc riêng. Không nội suy raw user string thành **source của template literal** rồi đưa qua compiler/eval. Thay vào đó, dùng biến ở runtime:

```js
// Safe: value là dữ liệu đã có trong biến, không phải JS source.
const message = `Xin chào, ${profile.displayName}`;
heading.textContent = message;
```

Đoạn `${profile.displayName}` trong source do developer kiểm soát là cú pháp nội suy **biến**, không phải code được biên dịch từ nội dung của biến.

## 9. JSON nhúng trong HTML: hai parser hoạt động liên tiếp

Đây là tình huống nhiều đội ngũ mắc lỗi vì nghĩ **`JSON.stringify` tự động đủ an toàn để đặt giữa `<script>...</script>`**.

### 9.1. Nguy cơ `</script>`

Trước khi JavaScript parser đọc nội dung, **HTML parser** xác định điểm kết thúc thẻ `<script>`. Một chuỗi JSON hợp lệ chứa văn bản giống `</script>` có thể tác động tới HTML source nếu được in raw vào thẻ đó.

Ví dụ không nên làm:

```js
// KHÔNG NÊN in trực tiếp kết quả này vào HTML <script>:
const json = JSON.stringify({
  displayName: "</script><p>Markup ngoài dự định</p>",
});
```

`JSON.stringify` đảm bảo chuỗi là JSON hợp lệ, **không nhất thiết biến ký tự `<` thành dạng tránh HTML parser**.

### 9.2. Hướng tốt nhất: trả JSON qua endpoint riêng

```text
GET /app
  -> HTML có script file do app quản lý

GET /api/bootstrap
  -> Content-Type: application/json
  -> JSON serializer

Frontend:
  fetch /api/bootstrap
  -> JSON.parse / response.json
  -> DOM textContent / safe data binding
```

Ở hướng này không có **HTML script raw-text context** chứa giá trị user. Backend vẫn phải kiểm soát quyền, cache policy và dữ liệu JSON response.

### 9.3. Khi buộc phải nhúng bootstrap JSON

Nếu kiến trúc cần in một object JSON vào thẻ `script` có `type="application/json"`, phải xử lý **HTML raw-text boundary**, không chỉ bảo đảm JSON syntax. Một chiến lược là encode mọi ký tự `<` trong JSON thành escape JSON `\u003C`.

```js
function serializeJsonForScriptElement(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003C")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

// Chỉ dùng với value là dữ liệu có schema hợp lệ.
// Đầu ra được đặt làm text của <script type="application/json">
// trong HTML source do server kiểm soát.
const safeJsonText = serializeJsonForScriptElement({
  displayName: rawDisplayName,
});
```

Sau khi template in **`safeJsonText` mà không HTML-escape lần thứ hai** vào đúng vị trí raw-text `script type="application/json"`, client có thể đọc:

```js
const node = document.getElementById("bootstrap-data");
const bootstrap = JSON.parse(node.textContent);
title.textContent = bootstrap.displayName;
```

**Những điều phải làm rõ:**

- `<` được biểu diễn như `\u003C` bên trong JSON text, nên HTML tokenizer không gặp ký tự mở một `</script>` do dữ liệu cung cấp; sau `JSON.parse` giá trị nguyên bản được khôi phục.
- `\u2028`/`\u2029` có thể được escape bổ sung để tương thích với đường xử lý có liên quan JavaScript source; không thay việc xử lý `<` ở HTML parser.
- `script type="application/json"` không tự loại bỏ nguy cơ kết thúc tag; **data vẫn được HTML parser đọc để tìm end tag**.
- Nếu dùng một template engine có autoescape cho HTML text, nó có thể đổi `"` thành `&quot;` trong script raw text, làm JSON text không đúng mong muốn. Cần một **helper chuyên dụng đã review** để serialize đúng chỗ, không tự bật raw output cho mọi giá trị.
- Không dùng mẫu này để in dữ liệu chưa kiểm tra vào một `<script>` JavaScript thực thi, event handler hoặc CSS.
- Cần kiểm soát **CSP, kích thước JSON, parsing errors và quyền truy cập**. Nếu không đủ hiểu biết về chuỗi parser, ưu tiên endpoint JSON riêng.

## 10. CSS context: HTML encoder không phải CSS parser

CSS là một ngôn ngữ có selector, property, function, string, URL và escape rules riêng. Dữ liệu nằm trong HTML attribute `style` còn phải đi qua **HTML parser trước, CSS parser sau**.

### 10.1. Anti-pattern: nối raw CSS source

```js
// KHÔNG NÊN: rawColor có thể mang cả cú pháp CSS.
card.setAttribute(
  "style",
  "background:" + rawColor + "; color:black"
);

// Cũng không nên nhận nguyên cssText từ client.
card.style.cssText = rawCss;
```

HTML-escape các ký tự `<`, `>` hoặc `"` không tự chứng minh `rawColor` là một giá trị CSS được phép. Những property như `background-image` có thể chứa `url(...)`, còn một giá trị không giới hạn có thể gây thay đổi style hoặc fetch resource ngoài ý định.

### 10.2. Dùng property cố định và value có kiểu

```js
function setProgressWidth(element, rawPercent) {
  const value = Number(rawPercent);

  if (!Number.isFinite(value) ||
      value < 0 || value > 100) {
    throw new Error("INVALID_PERCENT");
  }

  // Property cố định. Value là số trong khoảng được duyệt.
  element.style.width = `${value}%`;
}
```

Ở đây **không có CSS source tùy ý** được phép. `width` được code chọn, `value` chỉ là số qua kiểm tra.

Nếu user chọn màu, một **enum palette** thường dễ review hơn một arbitrary CSS expression:

```js
const COLORS = Object.freeze({
  neutral: "#64748b",
  success: "#15803d",
  warning: "#b45309",
});

function setBadgeColor(element, rawChoice) {
  if (typeof rawChoice !== "string" ||
      !Object.hasOwn(COLORS, rawChoice)) {
    throw new Error("UNSUPPORTED_COLOR");
  }

  element.style.backgroundColor = COLORS[rawChoice];
}
```

### 10.3. CSS.escape là cho identifier/selector, không phải mọi CSS value

`CSS.escape` hữu ích khi cần dùng một giá trị như **CSS identifier** trong selector, ví dụ ID:

```js
function findElementById(rawId) {
  // getElementById không cần CSS escaping:
  return document.getElementById(rawId);
}

function findViaSelector(rawId) {
  if (typeof CSS.escape !== "function") {
    throw new Error("CSS_ESCAPE_UNAVAILABLE");
  }

  return document.querySelector("#" + CSS.escape(rawId));
}
```

`CSS.escape` **không phải** bộ sanitizer cho `background: ...`, `url(...)`, CSS declaration list hoặc URL navigation. Nếu chỉ cần tìm một element theo ID, `getElementById` còn đơn giản hơn.

## 11. Những context không nên cố “encode cho qua”

Có các vị trí **không có chiến lược encoding tổng quát** cho raw input tùy ý. Chọn **cấu trúc cố định và allowlist** thay vì tìm hàm escape.

| Vị trí nguy hiểm | Vì sao không nên nội suy raw input? | Thiết kế thay thế |
| --- | --- | --- |
| Tên thẻ HTML | User chọn parser structure | Enum của các tag cho phép hoặc DOM factory |
| Tên thuộc tính HTML | Có thể chọn event/URL/CSS attribute | Attribute name cố định, map enum |
| Event-handler attribute | Parser diễn giải JS source | `addEventListener` với function trusted |
| `<script>` JavaScript source | Dữ liệu có thể ảnh hưởng code và HTML end-tag | External JS + JSON data |
| `<style>`/CSS text | Giá trị có thể thành selector/declaration/rule | Fixed property + typed value |
| `srcdoc` hoặc iframe HTML | Giá trị trở thành cả HTML document | Sanitization nghiêm ngặt, sandbox/isolated origin |
| HTML comment | Chuỗi có thể tác động comment delimiters | Không đặt user input trong HTML comments |
| `javascript:` URL | URL trở thành code execution context | Chỉ allowlist http(s)/relative URLs cần thiết |
| Tên object/property path trong DSL | Có thể thay đổi grammar hoặc prototype path | Typed field enum/registry |
| `eval`/`new Function` | Chuỗi được nâng thành source code | Data structures, handlers cố định |
| Raw template source | Có thể kích hoạt template/expression engine | Template trusted + binding dữ liệu |

Nếu nghiệp vụ **thật sự cần** cho người dùng viết HTML/CSS hoặc một DSL, đó là tính năng có **ngôn ngữ đầu vào được phép riêng**, cần parser/sanitizer/schema, giới hạn tài nguyên và quyền. Không dùng “HTML escape” để vừa giữ toàn bộ cú pháp tùy ý vừa kỳ vọng an toàn.

## 12. Rich HTML: sanitization khác với output encoding

Có những trường hợp người dùng được phép nhập nội dung có định dạng như `<strong>`, `<em>` hoặc liên kết. Nếu encode toàn bộ như HTML text, người dùng sẽ thấy nguyên các dấu `<` và `>`; còn nếu render raw HTML, các tag/attribute nguy hiểm có thể lọt vào DOM.

**HTML sanitization** xử lý một ngôn ngữ markup để tạo một subset được phép, thường bằng cách parse HTML, loại/bỏ hoặc biến đổi các tag/attribute và URL không đạt policy.

### 12.1. Ví dụ với DOMPurify ở client

```js
import DOMPurify from "dompurify";

function renderRichComment(container, rawHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 20_000) {
    throw new Error("INVALID_HTML_SIZE");
  }

  const cleanHtml = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  // Chỉ đưa output đã sanitize bởi policy phù hợp
  // vào một HTML-parsing sink.
  container.innerHTML = cleanHtml;
}
```

### Những giới hạn quan trọng

1. `DOMPurify` phải được duy trì/cập nhật; phần config trên chỉ minh họa **một subset**, không được coi là policy universal.
2. Nếu chạy server-side, cần DOM implementation đáng tin và cập nhật; cấu hình browser và server có thể khác.
3. Cần kiểm tra **URL protocol policy** của sanitizer trên phiên bản dùng, đặc biệt với `href`.
4. Nếu **sửa chuỗi HTML sau khi sanitize** hoặc kết hợp markup không an toàn vào output, có thể tạo lại lỗ hổng.
5. Nếu dùng Trusted Types enforcement, cách truyền kết quả sanitizer vào `innerHTML` cần tương thích với policy/return type được cấu hình.
6. Sanitizer không xác minh authorization, không chặn SSRF ở backend và không thay CSP.
7. Với rich-text editor, có thể ưu tiên **document model có schema** (danh sách node/marks được phép) thay vì nhận raw HTML tùy ý.

**Nếu mục tiêu chỉ là text**, đừng dùng sanitizer và `innerHTML`. `textContent` là đường đơn giản, dễ chứng minh hơn.

## 13. SVG và MathML: không coi mọi markup là HTML text

SVG và MathML có namespace, element, attribute, URL references và khả năng tương tác riêng với browser. Một chuỗi được cho là “chỉ icon SVG” không nên được tin và nối thẳng vào `innerHTML`.

### Nguyên tắc

- Dùng icon asset **do ứng dụng quản lý** hoặc một tập SVG đã được review.
- Nếu nhận SVG ngoài, coi là **document/markup không tin cậy**, qua sanitizer hỗ trợ SVG và policy chặt; cân nhắc **rasterize** hoặc phục vụ dưới cơ chế cô lập tùy nhu cầu.
- Kiểm tra attributes liên quan URL và event; `xlink:href` và các cơ chế tham chiếu cần đánh giá theo môi trường.
- Không đồng nhất với một phép `htmlEscape`.
- Nếu chỉ cần tên icon, dùng enum:

```js
const ICONS = new Map([
  ["info", "/assets/icons/info.svg"],
  ["warning", "/assets/icons/warning.svg"],
]);

function setIcon(image, key) {
  const src = ICONS.get(key);
  if (!src) throw new Error("ICON_NOT_ALLOWED");
  image.src = src;
  image.alt = "";
}
```

Trong ví dụ này, server/app chọn URL từ registry cố định. Caller không điều khiển SVG source hoặc đường dẫn URL tùy ý.

## 14. Framework auto-escaping: biết ranh giới và cách “bypass”

Nhiều UI framework tự động render interpolation như **text**, giúp giảm XSS do chèn chuỗi thành markup. Nhưng auto-escaping không phải lý do cho phép toàn bộ input trở thành URL, script, CSS hoặc dữ liệu đặc quyền.

### 14.1. React/JSX

```jsx
function Profile({ displayName }) {
  // React render string làm text, không thành HTML tag.
  return <h2>{displayName}</h2>;
}
```

Không thay bằng:

```jsx
// KHÔNG AN TOÀN nếu html đến từ user chưa sanitize.
function UnsafeProfile({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
```

Với URL:

```jsx
function HelpLink({ label, approvedHref }) {
  // approvedHref PHẢI được validate scheme/origin
  // theo chính sách trước khi đưa vào href.
  return <a href={approvedHref}>{label}</a>;
}
```

Framework text escaping **không tự cấp policy** cho arbitrary `href`. Không coi React là một sanitizer cho `dangerouslySetInnerHTML`.

### 14.2. Vue

```vue
<template>
  <p>{{ displayName }}</p>
</template>
```

Interpolation thông thường được render như text. `v-html` là đường đưa HTML đã parse vào DOM; chỉ dùng khi **đã sanitize bằng policy phù hợp** và hiểu rủi ro của nội dung rich HTML.

### 14.3. Angular

Angular template interpolation và property binding có các cơ chế bảo vệ theo framework/context. Nhưng những API **bypass sanitization** như `bypassSecurityTrustHtml` (hoặc các bypass tương tự cho URL/resource URL/script/style) bỏ qua một lớp kiểm tra quan trọng; không sử dụng chúng để hợp thức hóa raw input từ user.

### 14.4. Server templates

EJS, Jinja2, Twig, Handlebars và các hệ khác có cơ chế escaping với behavior/config riêng. Cần kiểm tra:

- Autoescape được bật cho template HTML nào?
- Filter có đánh dấu chuỗi là `safe` hoặc `raw` không?
- Helper escape dành cho HTML text hay attribute, hay đơn giản escaping chung?
- Biến được đưa vào inline JS, style, URL hoặc dynamic attribute không?
- Chuỗi có bị HTML-decode hoặc đưa qua `innerHTML` ở bước sau không?

**Tên thư viện/framework không phải bằng chứng sink cuối đã an toàn**. Test cần chạy qua đường render thực của dự án.

## 15. Double-encoding và double-decoding: lưu dữ liệu ở dạng nào?

Một lỗi thiết kế phổ biến là **encode quá sớm ở input rồi encode lần nữa ở output**.

Ví dụ người dùng nhập:

```text
C++ < Java & JavaScript
```

Nếu lưu DB dưới dạng HTML entity:

```text
C++ &lt; Java &amp; JavaScript
```

sau đó đưa chuỗi đó vào template autoescape, nội dung người dùng nhìn thấy có thể trở thành `C++ &lt; Java &amp; JavaScript`, không còn ý nghĩa ban đầu.

### Mô hình nên dùng

```text
Input:
  nhận text, validate type/length/Unicode policy

Storage:
  lưu text mang ý nghĩa domain, không lưu HTML-escaped
  trừ khi định dạng lưu trữ được định nghĩa rõ là HTML

Output HTML text:
  framework autoescape hoặc textContent

Output JSON:
  JSON serializer

Output CSV:
  CSV serializer + formula policy

Output URL component:
  URLSearchParams / encoder cho component
```

**Output encoding nên xảy ra tại điểm output theo đúng context**, khi ứng dụng biết giá trị sắp đi vào parser nào.

### Double-decoding cũng nguy hiểm

Một giá trị được kiểm tra ở dạng `&lt;...&gt;` nhưng lại được HTML-decode trước khi gán vào `innerHTML` có thể đổi từ text thành markup. Tương tự, giá trị URL-encoded có thể được decode sau validation rồi trở thành ký tự có ý nghĩa cấu trúc.

**Quy tắc thiết kế:** xác định rõ mỗi bước nào thực hiện decode/normalize, validate trên **biểu diễn thực sự dùng tại sink**, và không tự decode lần hai ở một tầng khác.

### Không có thứ tự escape chung cho mọi trường hợp

Một số hệ thống cần encode cho các ngôn ngữ lồng nhau, nhưng cách an toàn và dễ bảo trì hơn thường là **tách ngữ cảnh**, dùng structured APIs hoặc loại bỏ source-string interpolation. Đừng áp công thức “HTML escape rồi JS escape” như thuật toán universal; thứ tự và semantics phụ thuộc markup/JS parser cụ thể.

## 16. Stored XSS và second-order context shift

Một chuỗi có thể được lưu vào database ở một nơi rồi hiển thị ở nhiều nơi:

```text
Tên hồ sơ: "Alice <3"

Trang hồ sơ:
  -> HTML text: textContent

Tooltip:
  -> title attribute: setAttribute("title", value)

Email:
  -> HTML email template: autoescape

Export:
  -> CSV cell: CSV + spreadsheet formula policy

Notification:
  -> JSON response: JSON serializer
```

Nếu hệ thống quyết định “đã encode HTML ở lúc lưu”, các đầu ra khác sẽ nhận một biểu diễn không đúng và dễ phát sinh lỗi double decode hoặc double encoding.

**Stored XSS/second-order injection** xảy ra khi dữ liệu ít tin cậy được lưu hoặc truyền qua nhiều thành phần, rồi ở một thời điểm sau được đưa vào **sink có parser nguy hiểm**. Nguồn là database không tự biến nó thành trusted.

### Checklist luồng second-order

1. Dữ liệu được tạo bởi ai và lưu trong trường nào?
2. Các UI/worker/export đọc trường đó và dùng API sink nào?
3. Có bước nào gọi `innerHTML`, `eval`, `document.write`, `style.cssText` hoặc ghép HTML/script source không?
4. Có bước decode HTML entities/percent encoding sau validation không?
5. Có template engine autoescape nhưng helper được đánh dấu `safe` không?
6. Có dashboard/admin screen được xem là trusted nên bỏ encoding không?
7. Có HTML email hoặc PDF generator dùng nội dung người dùng dưới dạng raw HTML không?
8. Có backend khác đọc cùng field rồi truyền sang SQL, CSV, log, XML hoặc shell không?

**Admin UI không phải ngoại lệ an toàn**; chính admin thường có quyền cao nên stored XSS trong trang quản trị có tác động nghiêm trọng.

## 17. HTML encoding không thay được parameterized SQL, shell và CSV policy

Tên chương là *Output encoding* nhưng toàn bộ mô-đun Injection Prevention còn bao gồm những ngôn ngữ khác. Mỗi ngữ cảnh có **cơ chế phòng vệ đặc thù**.

### 17.1. SQL/NoSQL

```js
// KHÔNG AN TOÀN dù rawName đã HTML-escaped:
const sql = "SELECT * FROM users WHERE name = '" +
  escapeHtml(rawName) + "'";
```

HTML entities không phải SQL bind parameters. Dùng:

```js
const result = await db.query(
  "SELECT id, name FROM users WHERE tenant_id = $1 AND name = $2",
  [trustedTenantId, rawName]
);
```

Tương tự, trong MongoDB/NoSQL, không pass một JSON object có các operator từ user trực tiếp làm predicate; dùng typed query builder hoặc dựng object với toán tử cố định.

### 17.2. OS command

HTML hoặc URL encoding không làm một raw shell command an toàn. Ưu tiên executable được allowlist, command argument array và không thông qua shell khi không cần.

### 17.3. CSV/spreadsheet

CSV quoting giữ đúng cấu trúc phân tách cell, nhưng một spreadsheet có thể **diễn giải cell như công thức** khi giá trị bắt đầu bằng một số ký tự đặc biệt, tùy phần mềm/locale/import flow. Vì vậy:

- Dùng thư viện CSV serializer để quote/escape đúng delimiters và quotes.
- Có **formula injection policy** theo spreadsheet consumer đích.
- Không coi HTML escape hay CSV quoting là đủ để ngăn formula execution.
- Kiểm tra việc loại bỏ whitespace/control chars hoặc các bước import thay đổi ký tự đầu cell.
- Với các hệ thống nhiều đích, chọn rõ: export literal text, Excel-specific format hoặc định dạng khác với typed cells.

### 17.4. Log và terminal

Ký tự newline/control trong log có thể làm giả sự kiện hoặc ảnh hưởng terminal viewer. Dùng structured logging, giới hạn độ dài, neutralize control chars theo log sink và render log viewer dưới dạng text đã encode HTML. Một chuỗi “đã escape cho log” không tự an toàn khi dùng làm HTML.

## 18. CSP và Trusted Types: lớp bổ sung, không phải thay encoding

### 18.1. Content Security Policy (CSP)

CSP có thể hạn chế nguồn script, inline script, object embedding và một số cách thực thi không được phép, tùy policy. Ví dụ một định hướng:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Đây **chỉ là ví dụ**; triển khai thực phải xét script nonces/hashes, CDN, module loading, framework behavior, report-only rollout và khả năng tương thích. Không bật một policy khiến ứng dụng cần thêm `unsafe-inline` hoặc `unsafe-eval` mà không đánh giá rủi ro.

**CSP không làm `innerHTML` với dữ liệu raw trở thành thiết kế đúng**. Một XSS có thể có nhiều đường tác động hơn việc chạy inline script, và policy có thể cấu hình thiếu hoặc bị bypass qua nguồn trusted.

### 18.2. Trusted Types

Trong các trình duyệt hỗ trợ, **Trusted Types** có thể yêu cầu một số **DOM XSS sinks** nhận giá trị từ policy/typed wrapper thay vì arbitrary strings. Ví dụ mục tiêu chính sách:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Khi bật enforcement, code dùng `innerHTML` và các sink được kiểm soát phải được điều chỉnh để sử dụng TrustedHTML/TrustedScript/TrustedScriptURL phù hợp từ policy đã review.

**Giới hạn:**

- Hỗ trợ và phạm vi enforcement tùy trình duyệt/phiên bản.
- Một policy Trusted Types cho phép tất cả raw input đi qua vẫn có thể nguy hiểm.
- Trusted Types không thay validate URL, quyền tenant, SQL binding hoặc CSS policy.
- Không “sửa lỗi” bằng policy identity trả lại raw HTML vì cách đó vô hiệu mục tiêu.
- Ưu tiên loại bỏ sink nguy hiểm ngay cả khi đang triển khai Trusted Types.

### 18.3. Phân tầng hợp lý

```text
Typed data / validation
  -> safe output sink (textContent, DOM APIs, JSON serializer)
  -> context-specific validation/sanitization khi cần
  -> CSP / Trusted Types giảm tác động khi có lỗi
  -> test và monitoring
```

**CSP và Trusted Types là defense in depth**, không phải giấy phép để dùng wrong-context encoding.

## 19. Một renderer nhỏ có policy rõ ràng

Ví dụ TypeScript dưới tạo thẻ sản phẩm bằng DOM APIs, tách ba nhu cầu: tên là **text**, trạng thái là **enum**, liên kết là **URL đã phê duyệt**.

```ts
type ProductCardData = {
  name: string;
  status: "available" | "sold_out";
  relativePath: string;
};

const STATUS_TEXT = {
  available: "Còn hàng",
  sold_out: "Hết hàng",
} as const;

function approvedProductPath(rawPath: string): string {
  // Chỉ nhận một ID route segment do hệ thống cấp.
  if (typeof rawPath !== "string" || rawPath.length > 80) {
    throw new Error("INVALID_PRODUCT_PATH");
  }
  const match = /^\/products\/[A-Za-z0-9_-]{1,48}$/.exec(rawPath);
  if (match === null || match[0] !== rawPath) {
    throw new Error("INVALID_PRODUCT_PATH");
  }

  return rawPath;
}

function renderProductCard(
  container: HTMLElement,
  data: ProductCardData
): void {
  if (typeof data.name !== "string" ||
      data.name.length === 0 ||
      data.name.length > 200 ||
      typeof data.status !== "string" ||
      !Object.hasOwn(STATUS_TEXT, data.status)) {
    throw new Error("INVALID_PRODUCT");
  }

  const article = document.createElement("article");
  const heading = document.createElement("h3");
  const status = document.createElement("span");
  const anchor = document.createElement("a");

  heading.textContent = data.name;
  status.textContent = STATUS_TEXT[data.status];
  anchor.textContent = "Xem chi tiết";

  const target = new URL(
    approvedProductPath(data.relativePath),
    window.location.origin
  );
  if (target.origin !== window.location.origin) {
    throw new Error("URL_NOT_ALLOWED");
  }
  anchor.href = target.href;

  article.append(heading, status, anchor);
  container.replaceChildren(article);
}
```

### Phân tích

1. `name` chỉ đi vào `textContent`. Chuỗi trông giống HTML vẫn được hiển thị nguyên văn.
2. `status` là một enum, dùng mapping literal do ứng dụng quản lý.
3. `relativePath` bị giới hạn vào một route với ID đơn giản trước khi parse URL; không cho arbitrary scheme hoặc external origin.
4. Không có `innerHTML`, inline event handler, dynamic CSS source hay `eval`.
5. Giá trị dữ liệu vẫn cần kiểm tra quyền trong API khi lấy sản phẩm; một link nội bộ hợp lệ **không** chứng minh caller có quyền xem product ID đó.
6. Regex `^...$` được dùng cùng phép kiểm tra **độ dài match bằng toàn bộ chuỗi** để không chấp nhận line terminator cuối ngoài contract. Mục 20 giải thích lý do.

## 20. Không chỉ đúng encoder: phải đúng cả validator và phép so khớp

Output encoding ngăn dữ liệu **đổi cú pháp parser đích**, trong khi input validation ngăn dữ liệu **vượt hợp đồng nghiệp vụ**. Hai lớp hỗ trợ nhau nhưng không thay nhau.

Ví dụ URL path ở mục 19 dùng regex kết hợp kiểm tra **phạm vi match bằng toàn bộ chiều dài**. Trong JavaScript, ký tự `$` có thể khớp trước line terminator cuối nên chỉ dùng `pattern.test(rawPath)` có thể chưa đủ. Có thể tách cùng quy tắc này thành một helper dùng lại:

```js
function isExactProductPath(rawPath) {
  if (typeof rawPath !== "string" ||
      rawPath.length > 80) {
    return false;
  }

  const pattern = /^\/products\/[A-Za-z0-9_-]{1,48}$/;
  const match = pattern.exec(rawPath);
  return match !== null && match[0] === rawPath;
}
```

Tương tự, nếu email được kiểm tra bằng regex đơn giản, nó chưa chứng minh email có thật hoặc thuộc caller. Nếu một URL vượt format nhưng trỏ tới host không được phép, URL encoding không giải quyết quyền. Nếu CSS value chỉ gồm chữ cái nhưng caller được chọn property `backgroundImage`, vẫn có nguy cơ fetch tài nguyên ngoài policy.

**Biện pháp đúng nghĩa là kiểm tra kiểu và miền giá trị, rồi đưa giá trị tới sink được thiết kế không diễn giải nó thành syntax ngoài ý định.**

## 21. Kiểm thử theo context: so kết quả DOM, không chỉ output string

Một unit test gọi `htmlEscape` rồi so chuỗi có `&lt;` có thể PASS nhưng ứng dụng thật vẫn gán giá trị đó vào `innerHTML` sau khi decode, hoặc đi qua một JavaScript/string context khác. Phải kiểm tra **đúng đường render** và **DOM/behavior cuối cùng**.

### 21.1. Ma trận kiểm thử

| Bối cảnh / dữ liệu thử | Kết quả kỳ vọng |
| --- | --- |
| HTML text chứa `<b>` | Hiển thị nguyên văn text, không thêm thẻ `b` |
| HTML text chứa `&amp;` | Hiển thị đúng dữ liệu gốc, không double-decode ngoài ý định |
| Text có ký tự `"`, `'` | Không làm hỏng cấu trúc HTML/attribute |
| Tooltip chứa text giống markup | `title` giữ nguyên văn, không tạo attribute mới |
| Query param chứa `&`, `=`, `?` | Một param có giá trị literal đúng sau parse |
| URL có `javascript:` | Bị từ chối theo scheme policy |
| URL dùng `//other-host` | Không lách relative-origin policy |
| URL có username/password | Bị từ chối nếu policy cấm credentials |
| URL có Unicode host | Được normalize và so origin theo URL parser/policy |
| HTML attribute unquoted | Không dùng raw user content trong context đó |
| Tên attribute do client chọn | Bị enum/registry từ chối |
| Event-handler input | Không gán vào `onclick` hay `onerror` |
| Inline script nhận text `</script>` | Không thể đóng script từ dữ liệu; hoặc không có inline JSON |
| JSON bootstrap chứa `<` | JSON trong HTML raw-text được serialize an toàn và parse lại đúng |
| Text chứa emoji, combining marks | Giữ nguyên văn sau render theo policy Unicode |
| CSS width có `10;...` | Bị từ chối vì không phải numeric percent |
| Color ngoài palette | Bị từ chối |
| CSS selector ID có special chars | Dùng `getElementById` hoặc `CSS.escape` đúng context |
| Rich HTML có tag không cho phép | Sanitizer loại/bỏ theo policy |
| Rich HTML có event attribute | Không xuất hiện event handler trong DOM cuối |
| Rich HTML có URL scheme nguy hiểm | Sanitizer/policy không cho hoạt động |
| SVG ngoài registry | Không render raw SVG tùy ý |
| React text interpolation | Trở thành text, không phải child HTML tùy ý |
| Template `raw/safe` bypass | Test/codereview phát hiện sink được phép bypass |
| Stored value render ở admin page | Vẫn dùng safe sink, không tin vì đọc từ DB |
| Double-encoded entity | Không hiển thị `&lt;` sai khi user nhập `<` |
| Encoded input bị decode sau validation | Không biến thành raw HTML/JS source |
| CSV cell mở trong spreadsheet | Formula policy độc lập với HTML escaping |
| JSON trả về HTML content type | Response MIME được sửa thành JSON đúng |
| CSP/Trusted Types enabled | Các sink ngoài policy bị chặn, app vẫn render hợp lệ |
| Backend SQL dùng text đã HTML-escape | Bị sửa thành bind parameter, không dựa vào HTML entities |
| Browser khác / runtime upgrade | Regression render và sanitization ổn định |

### 21.2. Vitest + jsdom: kiểm tra textContent

```js
import { describe, expect, it } from "vitest";

describe("render untrusted text", () => {
  it("không parse markup trong tên sản phẩm", () => {
    const host = document.createElement("div");
    const title = document.createElement("h2");
    const value = "<img src=x onerror=alert(1)>";

    title.textContent = value;
    host.append(title);

    expect(host.querySelector("img")).toBeNull();
    expect(title.textContent).toBe(value);
  });

  it("tooltip không tạo HTML attribute mới", () => {
    const button = document.createElement("button");
    const value = `" autofocus onfocus="example`;

    button.setAttribute("title", value);

    expect(button.getAttribute("title")).toBe(value);
    expect(button.hasAttribute("autofocus")).toBe(false);
    expect(button.hasAttribute("onfocus")).toBe(false);
  });
});
```

Đây là **test DOM semantics**, không phải kiểm chứng XSS toàn hệ thống. Muốn chạy trong Vitest cần environment DOM như jsdom hoặc happy-dom được cấu hình đúng. Không dùng `alert` callback thật như bằng chứng test; có thể chỉ assert không phát sinh element/attribute ngoài cấu trúc.

### 21.3. Kiểm thử URL bằng URL API

```js
import { describe, expect, it } from "vitest";

describe("URL policy", () => {
  it("giữ query value là một component", () => {
    const url = new URL("https://help.example.org/search");
    const raw = "a&b=c";
    url.searchParams.set("q", raw);

    expect(url.searchParams.get("q")).toBe(raw);
    expect([...url.searchParams.keys()]).toEqual(["q"]);
  });

  it("từ chối scheme ngoài allowlist", () => {
    expect(() => approvedHelpUrl("javascript:alert(1)"))
      .toThrow("URL_NOT_ALLOWED");

    expect(() => approvedHelpUrl("http://docs.example.org/"))
      .toThrow("URL_NOT_ALLOWED");
  });
});
```

Trong dự án thật, cần import `approvedHelpUrl` từ đúng module export. Ví dụ test trên là minh họa, không chạy code trong Step 4. Test với URL external redirects, internationalized domains và URL parser thực của runtime cần bổ sung theo threat model.

### 21.4. Test JSON nhúng trong HTML

Một integration test nên:

1. Gọi server render HTML có bootstrap data chứa text đặc biệt trong **fixture giả**.
2. Parse HTML bằng browser/test DOM parser thực.
3. Xác nhận chỉ có một thẻ bootstrap `script type="application/json"` mong đợi, không có markup ngoài ý định.
4. Đọc `textContent`, `JSON.parse` và so với dữ liệu gốc.
5. Kiểm tra không sinh script thực thi, event handler hoặc DOM element bất ngờ.
6. Test dữ liệu chứa `</script>`, dấu quote, backslash, Unicode và những đoạn giống HTML comments.
7. Chạy lại với template engine, serializer và CSP/Trusted Types thực tế.

**Không đánh giá an toàn chỉ bằng cách nhìn chuỗi JSON source**; HTML parser chạy trước JSON parser ở trường hợp nhúng trong HTML.

## 22. Kiểm thử E2E và ranh giới sau khi render

Ngoài unit tests, cần **browser E2E** trên đường dữ liệu thật:

- Tạo comment/profile từ account A, lưu vào database.
- Mở trang xem bởi account B và trong admin UI.
- Đảm bảo các giá trị hiển thị nguyên văn ở text context.
- Kiểm tra DOM tree không có thẻ/attribute bất ngờ.
- Theo dõi browser console, CSP reports và network requests ngoài ý định.
- Kiểm tra tooltip, URL, clipboard, export CSV và email HTML nếu dùng cùng dữ liệu.
- Nếu có chức năng rich text, kiểm tra sanitizer trên browser thật, với các edge cases HTML/SVG/MathML trong **fixture không chứa dữ liệu nhạy cảm**.
- Nếu có service worker/cache/CDN, xác nhận response Content-Type và cache scope phù hợp.
- Nếu UI dùng server-side rendering + hydration, kiểm tra **đúng dữ liệu trước và sau hydration**, không chỉ DOM cuối.
- Thay runtime/template engine/sanitizer, chạy lại regression để phát hiện context hoặc escaping behavior thay đổi.

### Kiểm thử không gây side effect

Chỉ dùng payload minh họa trong môi trường test được phép. Không cần chạy script độc hại hoặc gửi request tới domain ngoài để chứng minh render không an toàn. Kiểm tra cấu trúc DOM, attributes, navigation policy, CSP violations và controlled local fixtures đã đủ phát hiện nhiều lỗi.

**Test phải xác nhận điều kiện bị chặn ở đúng sink**, không chỉ HTTP trả 200 hoặc một hàm encoder cho output trông hợp lý.

## 23. Những hiểu lầm thường gặp

- **“Đã escape một lần thì dùng ở đâu cũng được.”** Context khác nhau có grammar riêng.
- **“HTML-escape là chống XSS trong mọi trường hợp.”** Inline JS, URL navigation, CSS và HTML comments có ranh giới khác.
- **“Đưa dữ liệu qua `textContent` cần HTML encode trước.”** `textContent` đã tạo text node; pre-escape làm mất dữ liệu gốc.
- **“`setAttribute` luôn an toàn.”** Tên attribute và semantics của URL/event/style attributes vẫn quan trọng.
- **“HTML quoted attribute đủ chặn `javascript:`.”** URL policy là vấn đề riêng.
- **“`encodeURIComponent` kiểm tra URL đích hợp lệ.”** Nó chỉ mã hóa một component, không kiểm tra scheme/host.
- **“Cả URL đều cần encodeURIComponent trước khi gán href.”** Dễ biến URL thành component sai; dùng URL API và policy.
- **“`JSON.stringify` đủ để nhúng mọi giá trị vào `<script>`.”** HTML parser có thể thấy `</script>` trước JS parser.
- **“Thẻ `script type="application/json"` không có script execution nên an toàn với raw `</script>`.”** HTML parser vẫn tìm end tag.
- **“HTML entities được decode bên trong script raw text như trong thẻ p.”** Raw-text parsing có behavior khác; không tự HTML-escape JSON.
- **“`CSS.escape` dùng để sanitize CSS value.”** Nó dành cho CSS identifier/selector.
- **“Đặt `style.width` bằng raw string là đã an toàn.”** Property cố định tốt hơn cssText nhưng value vẫn cần schema/range.
- **“Chỉ cần React/Vue/Angular là không còn XSS.”** Bypass/raw HTML/URL và sinks ngoài framework vẫn có rủi ro.
- **“Sanitizer và encoder là một.”** Sanitizer chấp nhận subset markup; encoder giữ dữ liệu là text.
- **“Sanitize xong có thể nối thêm raw HTML.”** Có thể tạo lại markup nguy hiểm sau sanitization.
- **“CSP thay thế output encoding.”** CSP là lớp giảm tác động, không sửa sai context.
- **“Trusted Types cho phép một policy trả lại mọi raw string.”** Policy permissive có thể vô hiệu ý nghĩa enforcement.
- **“Escape dữ liệu trước khi lưu DB là chuẩn.”** Gây double encoding và nhầm context ở nơi xuất khác.
- **“Đã escape cho HTML thì safe cho SQL/CSV/log.”** Mỗi sink có grammar riêng.
- **“Dữ liệu đọc từ DB/admin là trusted.”** Stored/second-order XSS vẫn có thể xảy ra.
- **“Chỉ nhìn vào HTML source đủ biết client có an toàn không.”** DOM rendering và hydration có thể thay đổi sink.
- **“Một unit test của hàm escape chứng minh UI an toàn.”** Cần end-to-end kiểm tra đúng renderer và parser.

## 24. Checklist code review: Không encode sai context

1. Có xác định **sink cuối** của mọi giá trị không tin cậy thay vì chỉ hỏi “đã sanitize chưa” không?
2. HTML text có dùng template autoescape, `textContent` hoặc `createTextNode` không?
3. Có tránh `innerHTML`, `outerHTML` và `document.write` với raw input không?
4. Nếu dùng HTML attribute, tên tag/attribute có cố định và value có được quote + encode/DOM setter đúng cách không?
5. Có cấm raw input thành event-handler attribute hoặc inline JS source không?
6. URL trong `href`/`src`/`action` có parse, validate scheme/origin/credentials/redirect theo policy ngoài HTML encoding không?
7. Query/path components có được tạo bằng `URLSearchParams`/URL builder đúng cấu trúc thay vì ghép string không?
8. JSON HTTP response có serializer và MIME type phù hợp, không tự ghép JSON source không?
9. Nếu bootstrap JSON nhúng trong HTML, có bảo vệ `</script>` ở HTML raw-text boundary và test qua browser parser không?
10. Có ưu tiên external JS/JSON endpoint hơn inline source string interpolation không?
11. CSS property names có cố định, values có typed constraints/allowlist và không nhận raw cssText/style source không?
12. `CSS.escape` có được dùng đúng identifier context, không bị hiểu nhầm thành value sanitizer không?
13. Rich HTML có sanitizer theo tag/attribute/URL policy, version được cập nhật và không sửa raw markup sau sanitize không?
14. SVG/MathML, `srcdoc` và những markup context đặc biệt có được chặn hoặc xử lý bằng policy riêng không?
15. Framework autoescape có được bật đúng nơi; các `raw`/`safe`/`dangerouslySetInnerHTML`/`v-html`/bypass calls có được review không?
16. Có tránh encode HTML lúc lưu text domain và tránh double-encoding/double-decoding ở những renderer khác nhau không?
17. Có kiểm tra những dữ liệu từ DB, queue, profile và admin UI theo **second-order data flow** không?
18. SQL/NoSQL có parameterized query và typed query builder, không dùng HTML escaping như “SQL sanitizer” không?
19. Export CSV/log/terminal/email có chính sách riêng theo consumer không?
20. CSP và Trusted Types có được triển khai như defense in depth, không thay cho safe sinks không?
21. Input validation có bảo vệ kiểu/độ dài/enum và business authorization độc lập với output encoding không?
22. Có kiểm thử data chứa markup-looking text, quotes, ampersand, URL controls, Unicode và `</script>` ở đúng context không?
23. Tests có assert DOM elements/attributes và URL thực tế, không chỉ so kết quả encoder bằng string không?
24. SSR/hydration/client template, HTML emails và admin viewers có được integration/E2E test không?
25. Khi thay framework, sanitizer, template engine hoặc URL/parser runtime, có regression tests cho context semantics không?

**Nguyên tắc cốt lõi:** **không có một kiểu “escape an toàn cho mọi nơi”**. Hãy lưu trữ dữ liệu dưới dạng phù hợp với domain, giữ cấu trúc HTML/JavaScript/CSS/URL do code quyết định và chọn **safe sink hoặc encoding theo đúng parser tại điểm xuất**. HTML text dùng text binding; HTML attribute dùng API/escaping phù hợp; URL cần parse và allowlist; JavaScript nên nhận data tách biệt; CSS dùng property/value đã giới hạn; rich HTML cần sanitization. Khi dữ liệu tiếp tục đi vào SQL, CSV, log hoặc shell, tiếp tục áp phòng vệ đúng ngữ cảnh của sink mới. Điều cần chứng minh bằng kiểm thử là **giá trị vẫn là dữ liệu, không được nâng thành cú pháp ngoài ý định ở bất kỳ bước nào**.
