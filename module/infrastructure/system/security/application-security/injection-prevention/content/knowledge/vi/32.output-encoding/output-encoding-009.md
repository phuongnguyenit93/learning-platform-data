# Encoding order: thứ tự giải mã, chuẩn hóa, kiểm tra và mã hóa tại điểm xuất

## 1. Vấn đề cốt lõi: đúng encoder nhưng sai thời điểm vẫn nguy hiểm

**Encoding order** là cách quyết định **khi nào** dữ liệu được giải mã (*decode*), chuẩn hóa (*canonicalize*), kiểm tra (*validate*), làm sạch nội dung có cấu trúc (*sanitize*) và mã hóa/escape để hiển thị (*output encode*). Trong bảo mật ứng dụng, một giá trị có thể đi qua nhiều parser, mỗi parser hiểu những ký tự và biểu diễn khác nhau. Nếu developer đặt encoding ở sai thời điểm hoặc dùng kết quả đã encode ở ngữ cảnh khác, dữ liệu có thể bị:

- **Diễn giải thành cú pháp** thay vì văn bản, ví dụ HTML/XSS hoặc JavaScript.
- **Đổi nghĩa qua nhiều lần decode**, gây bypass validation, path/URL confusion hoặc lỗi nghiệp vụ.
- **Encode hai lần**, khiến giao diện hiển thị `&lt;` như chữ thay vì dấu `<`, làm hỏng tìm kiếm và dữ liệu.
- **Trộn lẫn các ngữ cảnh**, như dùng HTML escaping cho một JavaScript string, rồi tưởng script đã an toàn.
- **Làm sai danh tính dữ liệu**, ví dụ encode chuỗi trước khi tính chữ ký, so sánh username hoặc truy vấn cơ sở dữ liệu.

Trong chương **Output encoding** của module **Injection Prevention**, trọng tâm là: **giữ dữ liệu ở dạng có ý nghĩa nghiệp vụ trong phần lớn pipeline; khi đưa dữ liệu tới interpreter/renderer, áp phép bảo vệ đúng cho ngữ cảnh đầu ra cuối cùng**.

Không có một hàm `escape()` chung cho HTML, URL, CSS, JavaScript, SQL, command line, JSON và template. **Thứ tự biến đổi phải xuất phát từ đường parse thực tế**, không từ danh sách kỹ thuật ghi nhớ máy móc.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **transport decoding, Unicode normalization, validation, HTML sanitization và output encoding**.
2. Xác định thứ tự phù hợp khi dữ liệu đi vào **HTML text, HTML attribute, URL, JavaScript, JSON, DOM và CSS**.
3. Giải thích tại sao **encode càng sớm càng tốt** không phải nguyên tắc phòng XSS đúng.
4. Hiểu tại sao **inner context trước, outer context sau** chỉ là quy tắc có điều kiện khi không thể tránh các ngữ cảnh lồng nhau.
5. Tránh **double encoding, double decoding, decode-after-validation** và serialize-sanitize-mutate sai thứ tự.
6. Sử dụng **API an toàn theo cấu trúc** thay vì tự lắp ghép chuỗi cho interpreter.
7. Viết unit/integration tests chứng minh dữ liệu được hiển thị đúng mà không bị thực thi.

## 2. Một đường dữ liệu có nhiều parser

Một trường tên hiển thị có thể đi theo pipeline:

```text
HTTP bytes → URL/JSON parser → string trong ứng dụng → database
           → template engine → HTML parser trong browser → DOM
           → JavaScript đọc textContent/dataset → render tiếp
```

**Mỗi mũi tên có thể đổi representation**. Ví dụ raw query có `%3C` có thể được URL parser biến thành ký tự `<`. Tại HTML text sink, ký tự `<` phải được hiển thị như dữ liệu, không được tạo tag HTML. Khi browser parse `&lt;` trong HTML source, DOM text node lại chứa ký tự `<` bình thường — đó là **kết quả mong đợi**, không phải một lần “decode đáng ngờ” tự nó.

### Sơ đồ ranh giới

```mermaid
flowchart TD
    A["Transport bytes chưa tin cậy"] --> B["Parser/decoder theo giao thức"]
    B --> C["Canonical value theo data contract"]
    C --> D["Type/shape validation + quyền nghiệp vụ"]
    D --> E["Lưu/truyền dữ liệu theo cấu trúc"]
    E --> F{"Đưa tới sink nào?"}
    F -->|"HTML text/attribute"| G["HTML contextual encoding / safe templating"]
    F -->|"DOM text"| H["textContent / createTextNode"]
    F -->|"URL component"| I["URL APIs + component encoding + policy"]
    F -->|"JSON response"| J["JSON serializer + đúng MIME"]
    F -->|"Rich HTML"| K["HTML sanitizer theo policy"]
    G --> L["Browser HTML parser"]
    H --> M["DOM"]
    I --> N["URL parser / navigation"]
    J --> O["JSON parser của client"]
    K --> L
```

**Lưu ý:** chữ “canonical value” chỉ có nghĩa đã áp những biến đổi **được hợp đồng dữ liệu cho phép**. Không tự động URL-decode một JSON string, NFKC mọi tên người, hoặc unescape HTML entities nhiều lần. Với một trường username, biến đổi identity phải được định nghĩa rõ để tránh collisions.

## 3. Năm loại thao tác: mục tiêu khác nhau, thời điểm khác nhau

| Thao tác | Để làm gì? | Ví dụ | Không được nhầm với |
| --- | --- | --- | --- |
| **Decode** | Đọc representation của giao thức thành giá trị | URL `%3C` → `<` khi parse query | “Làm sạch” đầu vào |
| **Canonicalize/normalize** | Chọn biểu diễn chuẩn cho nghiệp vụ | Unicode NFC cho một identifier có policy | Universal sanitizer |
| **Validate** | Xác nhận kiểu, grammar, giới hạn, quyền | Order ID thuộc format và tenant được phép | HTML/SQL escaping |
| **Sanitize** | Loại/biến đổi **cấu trúc nội dung được cho phép** | HTML rich text chỉ cho một số tag/attribute | Encode mọi text thành entity |
| **Output encode/escape** | Giữ một **giá trị dữ liệu** khỏi trở thành cú pháp của sink | `<` → `&lt;` trong HTML text source | Xác thực nguồn hoặc phân quyền |

### Không có trình tự toàn cầu bất biến

Đối với một trường **text thông thường** được hiển thị trong HTML, thường là:

```text
Parse → validate/canonicalize có chủ đích → store as data
      → HTML text encoding tại render → browser parse → text node
```

Đối với **rich HTML được phép**, có thể là:

```text
Parse input format → validate quotas → HTML sanitizer policy
      → lưu phiên bản đã sanitize hoặc sanitize khi render
      → chèn bằng sink dành cho safe HTML, không double encode toàn bộ markup
```

Đối với một **URL nằm trong HTML attribute**:

```text
Parse/validate URL policy → encode các URL components theo cấu trúc
      → serialize URL → HTML attribute encoding khi tạo HTML source
```

Đối với **JSON API**, dùng JSON serializer và đúng `Content-Type`; **không HTML-encode mọi JSON string** chỉ vì response có thể được một trình duyệt đọc. Một trường `"<b>Lan</b>"` trong JSON có thể là dữ liệu hợp lệ. Khi client đưa trường ấy vào HTML, trách nhiệm HTML-safe rendering nằm ở **sink của client**.

## 4. Quy tắc vàng: encode tại output sink, theo context của sink

Giả sử server nhận một tên:

```text
Tên logic: A&B <C>
```

Muốn render tên này làm **HTML text**:

```html
<p>A&amp;B &lt;C&gt;</p>
```

Sau khi browser parse, người dùng nhìn thấy:

```text
A&B <C>
```

Đó là **một lần HTML text encoding đúng ngữ cảnh**, không phải “đưa entity vào database”.

### Vì sao không encode ngay lúc nhận request?

Nếu ứng dụng lưu `A&amp;B &lt;C&gt;` trong database thay cho tên gốc:

- Giao diện sử dụng autoescaping sẽ xuất `A&amp;amp;B &amp;lt;C&amp;gt;` trong HTML source, khiến màn hình hiển thị entities như văn bản.
- Search, uniqueness, sorting hoặc export có thể dùng một representation không còn phản ánh dữ liệu nghiệp vụ.
- Các sink khác như JSON, log, URL, PDF hoặc email sẽ phải đoán dữ liệu **đã được encode cho HTML hay chưa**.
- Một developer có thể thử “decode ngược trước khi hiển thị”, tạo thêm một boundary dễ lỗi.

**Khuyến nghị:** lưu dữ liệu theo **data contract**, không lưu bản HTML-escaped chỉ để dùng lại. Nếu phải lưu HTML an toàn có cấu trúc, hãy quản lý rõ nó là **rich HTML đã sanitize theo policy/version**, khác với plain text.

### Không encode cả template/document

```text
Sai ý tưởng: HTML-encode toàn bộ "<p>" + name + "</p>"
Đúng: trusted "<p>" + encodeHtmlText(name) + trusted "</p>"
Tốt hơn: template engine autoescape hoặc DOM text APIs
```

Nếu encode cả template, tag `<p>` cũng bị biến thành văn bản. Nếu chỉ encode một phần dữ liệu nhưng sau đó cho dữ liệu đi qua một context khác, phải xét lại từ sink mới.

## 5. HTML text context: dữ liệu không được tạo tag

HTML text xuất hiện giữa các element tags:

```html
<div class="customer-name">UNTRUSTED_TEXT_HERE</div>
```

Các ký tự quan trọng khi serialize HTML text là `&` và `<`; nhiều encoders cũng encode `>`, dấu nháy đơn/đôi để nhất quán và dùng chung một số API.

### Ví dụ một encoder nhỏ để minh họa

```js
function encodeHtmlText(value) {
  const entities = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#x27;",
  };
  return String(value).replace(/[&<>"']/g, ch => entities[ch]);
}

console.assert(
  encodeHtmlText('A&B <C>') === "A&amp;B &lt;C&gt;"
);
```

Đây là **ví dụ diễn giải phép biến đổi**, không khuyến khích tự tạo một HTML library trong ứng dụng lớn. Ưu tiên autoescaping của template engine hoặc **`textContent`**. Phải biết giá trị có thật sự là string; không tự ép `null`/object thành string trong một API nhạy cảm nếu data contract không cho.

### API DOM thường dễ kiểm soát hơn

```js
const name = "A&B <C>";
const element = document.querySelector("#customer-name");
element.textContent = name;
```

`textContent` không parse dữ liệu thành HTML markup. Nếu muốn tạo text node mới, dùng `document.createTextNode(name)`. **Không tự HTML-encode chuỗi trước khi gán `textContent`**: ký tự `&lt;` sẽ được hiển thị nguyên như văn bản entities, vì API này đã giữ value ở vai trò text.

### Anti-pattern: innerHTML

```js
// Sai nếu userName là chuỗi không tin cậy.
element.innerHTML = userName;

// Đúng khi chỉ cần text.
element.textContent = userName;
```

Không dùng `innerHTML` chỉ vì đã xóa một số từ như `script` hay vài dấu ngoặc. HTML parser có nhiều element/attribute/namespace và khả năng event handlers; **blacklist không phải HTML sanitization**.

## 6. HTML attribute context: quote và escape đúng nơi

HTML attribute là một context khác với HTML text:

```html
<input value="UNTRUSTED_VALUE_HERE">
```

Nếu server tạo **HTML source bằng string**, phải quote attribute value và áp HTML attribute escaping theo loại dấu nháy được dùng; các thư viện thường encode `&`, `<`, `>`, `"` và `'`.

```js
function encodeHtmlAttribute(value) {
  return encodeHtmlText(value); // Minh họa: encode đủ 5 ký tự trên.
}

const label = 'Lan" autofocus data-x="1';
const html = '<input value="' + encodeHtmlAttribute(label) + '">';
// Dấu quote từ data được đưa thành &quot;, không đóng value attribute.
```

**Không tự bỏ dấu nháy** quanh attribute value vì tưởng đã encode `<`. Trong unquoted attributes, whitespace, `=`, backtick và một số ký tự khác có quy tắc riêng; rủi ro cao hơn và dễ thiếu sót.

### URL, event handler và style attribute không phải thuộc tính text thuần

Ngay cả khi HTML attribute escaping đúng, các attributes như `href`, `src`, `onload` hoặc `style` còn mang **ngôn ngữ con/semantics riêng**:

- `href`: có URL parser, scheme và navigation policy.
- `onload`/`onclick`: JavaScript source; **không đưa untrusted text vào đây**.
- `style`: CSS syntax và URL-valued properties; cần API/allowlist riêng.
- `srcdoc`: chứa một HTML document khác; cần chính sách HTML sandbox/sanitization.

**HTML attribute escaping chỉ bảo vệ ranh giới cú pháp HTML**, không xác nhận URL là HTTPS hoặc JavaScript source là an toàn.

## 7. Quy tắc đa tầng: xác định parser bên trong, rồi parser bên ngoài

Khi thật sự phải serialize một giá trị nằm trong **hai context lồng nhau**, việc escape có thể cần diễn ra **từ context trong ra context ngoài**, vì browser sẽ parse lớp **ngoài** trước rồi chuyển nội dung cho parser **trong**.

Ví dụ URL query value nằm trong HTML attribute:

```text
Value logic:       "red & blue"
URL component:     red%20%26%20blue
URL query:         /search?q=red%20%26%20blue&sort=new
HTML source attr:  href="/search?q=red%20%26%20blue&amp;sort=new"
Browser URL:       /search?q=red%20%26%20blue&sort=new
URL query parser:  q = "red & blue"; sort = "new"
```

Ở đây **URL component encoding được thực hiện trước**, rồi **HTML attribute encoding cho chuỗi URL cuối cùng**. Hai thao tác không thể đổi chỗ tùy ý: encode HTML trước có thể làm `&amp;` bị percent-encode như một phần giá trị URL, khiến query có nghĩa khác.

### Quy tắc không phải giấy phép nhét dữ liệu vào executable context

Đôi khi tài liệu mô tả “JavaScript string escaping rồi HTML attribute escaping” cho giá trị nằm trong một inline event handler. Dù về mặt parser layers có thể mô tả như vậy, **không nên thiết kế event handler attribute từ untrusted data**. Cách bền vững hơn là **bỏ inline JavaScript** và dùng `addEventListener` với dữ liệu ở text/attribute an toàn.

**Tóm lại:** thứ tự **inner first, outer last** dùng để **phân tích serialization của context lồng nhau**, không thay thế việc chọn **safe sink** hoặc policy về loại URL/code/style được phép.

## 8. URL component encoding phải đi cùng URL policy

URL encoding, thường được gọi là *percent-encoding*, có mục đích biểu diễn một **component** trong cú pháp URL, không phải biến mọi URL thành “an toàn”. Ví dụ, khi user tìm kiếm chuỗi `A&B`:

```js
const queryValue = "A&B";
const encoded = encodeURIComponent(queryValue);
console.assert(encoded === "A%26B");
```

Nếu ghép raw value vào query string, ký tự `&` có thể được URL parser hiểu là **phân tách parameters**. Nhưng nếu encode toàn bộ URL một cách không phân biệt thành phần, dấu `:`, `/` hoặc `?` cần thiết cho URL cũng có thể bị thay đổi ý nghĩa.

### Ưu tiên URL API xây cấu trúc

```js
function buildSearchUrl(query) {
  if (typeof query !== "string" || query.length > 200) {
    throw new Error("INVALID_QUERY");
  }
  const url = new URL("/search", "https://app.example.test");
  url.searchParams.set("q", query);
  url.searchParams.set("sort", "recent");
  return url;
}

const url = buildSearchUrl("A&B <C>");
console.assert(url.searchParams.get("q") === "A&B <C>");
```

`URLSearchParams` đảm nhận escaping theo ngữ nghĩa query parameters. Không tự HTML-encode query **trước** `searchParams.set()`; nếu làm vậy, query parser của server có thể nhận chuỗi chứa ký tự `&amp;` thay vì `&` ban đầu.

### Khi render URL thành HTML source

```js
const destination = buildSearchUrl("A&B <C>");
const markup =
  '<a href="' + encodeHtmlAttribute(destination.href) + '">Tìm kiếm</a>';
```

Ở đây **URL object được xây trước**, rồi serializing URL vào **quoted HTML attribute** cần HTML attribute escaping. Nếu dùng DOM API, không cần tự serialize HTML:

```js
const link = document.createElement("a");
link.href = buildSearchUrl("A&B <C>").href;
link.textContent = "Tìm kiếm";
document.body.append(link);
```

### URL encoding không chặn URL scheme nguy hiểm

```text
Untrusted URL → encodeURIComponent(url) ≠ kiểm tra được destination/scheme
```

Một URL do client cung cấp cần được parse và áp policy như `https:`, hostname/origin đáng tin và những hạn chế redirect/network khác khi cần. HTML attribute escaping cho `href="..."` **không ngăn** một URL có scheme bị cấm. Nếu server fetch URL, còn phải xét **SSRF**, DNS/IP ranges, redirects và network privileges.

## 9. Kiểm tra URL **sau khi parse**, trước khi sử dụng

Ví dụ chức năng chỉ cho phép liên kết đến một miền tài liệu:

```js
function approveDocsUrl(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("INVALID_URL");
  }

  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error("INVALID_URL");
  }
  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.test" ||
      url.port !== "" ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}

const safeHref = approveDocsUrl(
  "https://docs.example.test/start?topic=A%26B"
);
```

Điểm quan trọng về **thứ tự**:

1. Không dùng regex như `startsWith("https://docs.example.test")` để kết luận hostname hợp lệ.
2. Để `URL` parser xác định hostname/scheme/port/credentials.
3. Kiểm tra **các thành phần đã parse** theo business allowlist.
4. Chỉ sau đó mới gán vào `href`/DOM property hoặc encode theo HTML attribute nếu serialize markup.

Một hostname nhìn giống nhau do Unicode/punycode hoặc có dạng tương đồng vẫn cần chính sách rõ nếu sản phẩm cho phép miền quốc tế. **Không percent-decode toàn bộ URL nhiều lần** rồi mới parse; browser, proxy và backend có thể có semantics khác nhau.

### Path segments không giống full path

Nếu user chỉ được điều khiển một **path segment** như `documentId`, nên xây URL từ các segments có grammar hẹp hoặc dùng URL API phù hợp. `encodeURIComponent("a/b")` tạo `a%2Fb`, nhưng **downstream server/router có thể xử lý encoded slash khác nhau**. Đừng dựa vào percent-encoding duy nhất để chứng minh path không vượt root: path traversal phải được kiểm soát ở filesystem/resource authorization boundary.

### Fragment và query không phải “vô hại theo mặc định”

Fragment có thể được client JavaScript đọc làm source cho DOM; query có thể đi vào SQL, template hoặc redirect logic. URL parsing/encoding chỉ bảo vệ **cú pháp URL**, không xác minh cách từng giá trị được sử dụng **sau khi parse**.

## 10. JSON escaping không phải HTML escaping

JSON có một parser và escape syntax riêng: chuỗi có thể chứa dấu nháy, backslash, control characters ở dạng đã escape. Dùng JSON serializer:

```js
const payload = {
  customerName: 'A&B <C> "D"',
  note: "dòng một\ndòng hai",
};

const jsonBody = JSON.stringify(payload);
const parsed = JSON.parse(jsonBody);
console.assert(parsed.customerName === payload.customerName);
```

Trong JSON response thuần (với `Content-Type: application/json`), **không nên HTML-encode toàn bộ string values trước `JSON.stringify`**. Nếu làm vậy, client sẽ nhận entities thay vì dữ liệu gốc.

### Phân biệt escape dành cho representation

| Context | Ví dụ biến đổi có mục đích |
| --- | --- |
| HTML source text | `<` → `&lt;` |
| JSON string literal | `"` → `\\"` bên trong JSON source |
| URL query component | `&` → `%26` |
| JavaScript string literal | Các ký tự quote/backslash/control theo JS grammar |
| SQL value | **Bind parameter**, không tự escape bằng HTML/JSON |
| Process argv | Truyền một array arguments, không ghép shell source |

### JSON API có thể bị render sai ở client

```js
// Client nhận JSON đúng schema nhưng lại đưa text thành HTML source:
const name = apiResponse.customerName;
element.innerHTML = name; // Sai nếu là plain text chưa tin cậy.

// Đúng:
element.textContent = name;
```

**JSON parser không có trách nhiệm làm value an toàn cho HTML DOM.** Ngữ cảnh mới phát sinh **sau khi parse JSON** phải được bảo vệ tại sink mới.

### Đúng Content-Type và browser behaviors

API trả JSON nên dùng MIME `application/json` cùng các HTTP security controls thích hợp. Không trả JSON có dữ liệu người dùng dưới `text/html` rồi dựa vào việc chuỗi đã được JSON-escape để chống HTML parser. `X-Content-Type-Options: nosniff` có thể giúp giảm MIME confusion trong những tình huống được hỗ trợ, nhưng **không thay việc sử dụng parser/sink đúng**.

## 11. JavaScript string context: escaping khác HTML và JSON

Nếu code tạo ra **JavaScript source** bằng cách nối user input:

```js
// Anti-pattern khái niệm:
const scriptSource = "const name = '" + untrustedName + "';";
```

Một ký tự dấu nháy hoặc backslash trong input có thể thay đổi ngữ nghĩa JavaScript. HTML encoding không phải bộ escape đúng cho JavaScript string literal, và `encodeURIComponent` cũng không phải JS escaping.

### Giải pháp tốt nhất: không tạo JavaScript source động

```js
function greet(name) {
  const message = document.createElement("span");
  message.textContent = name;
  document.querySelector("#greeting").replaceChildren(message);
}

// name là dữ liệu được nhận qua fetch/JSON/data attribute.
greet(apiResponse.customerName);
```

Một script **tĩnh** nhận data qua JSON API, runtime state hoặc DOM attribute là cấu trúc dễ review hơn việc server template chèn dữ liệu vào source code.

### JSON.stringify không tự đủ khi nhúng vào HTML script

Một pattern tưởng an toàn:

```text
<script>
  const initialState = JSON_STRINGIFY_RESULT;
</script>
```

`JSON.stringify` bảo vệ cú pháp **JSON/JavaScript string**, nhưng browser sẽ **parse HTML trước JavaScript**. Một chuỗi có trình tự đóng `</script>` trong dữ liệu có thể được HTML parser xem là điểm kết thúc script element **ngay cả khi nó xuất hiện bên trong JavaScript string literal**.

Vì vậy nếu buộc nhúng JSON data vào script element, cần một **HTML-script-safe JSON serializer** xử lý ký tự đặc biệt của HTML parser (đặc biệt `<` và trình tự đóng script), thay vì chỉ gọi `JSON.stringify` thô. Giải pháp ưu tiên vẫn là **fetch JSON riêng** hoặc framework API đã thiết kế sẵn cơ chế nhúng an toàn.

## 12. JSON trong script element: thứ tự hai parser và ví dụ an toàn có điều kiện

Giả sử server phải nhúng state để client bootstrapping:

```html
<script id="initial-data" type="application/json">SAFE_JSON_HERE</script>
```

**Cảnh báo:** Dù `type="application/json"` làm nội dung không được chạy như JavaScript code, **HTML parser vẫn nhận diện closing `</script>`**. Do đó raw `JSON.stringify` chưa đủ nếu một string có chứa `<`.

### Serialize JSON rồi escape cho HTML-script context

```js
function jsonForHtmlScript(value) {
  return JSON.stringify(value).replace(/</g, "\\u003C");
}

const source = {
  name: 'A&B <C>',
  note: '</script><span>data only</span>',
};

const safeSerialized = jsonForHtmlScript(source);
console.assert(!safeSerialized.includes("<"));
console.assert(JSON.parse(safeSerialized).note === source.note);
```

Khi đặt vào HTML script element **đúng như text**:

```html
<script id="initial-data" type="application/json">
{"name":"A&B \u003CC>","note":"\u003C/script>\u003Cspan>data only\u003C/span>"}
</script>
```

Phần HTML trên chỉ minh họa việc **trình tự `</script>` không còn xuất hiện trong HTML source**; khi thực sự render, serializer phải tạo toàn bộ bytes và đặt đúng giá trị đã escape **một lần**. Chuỗi `\u003C` trong JSON source sẽ được `JSON.parse` khôi phục thành ký tự `<` của dữ liệu gốc.

### Lấy dữ liệu ra bằng textContent rồi JSON.parse

```js
const node = document.getElementById("initial-data");
const initialData = JSON.parse(node.textContent);

// Không dùng node.innerHTML để trích JSON, cũng không HTML-unescape thủ công.
const nameNode = document.getElementById("name");
nameNode.textContent = initialData.name;
```

**Không gọi HTML entity decoder thủ công** trước `JSON.parse` nếu representation được đặt dưới dạng script text đã xử lý đúng; làm vậy có thể thay dữ liệu hoặc tạo parser mismatch. Tránh chèn markup bổ sung vào script content **sau khi** serializer bảo vệ nó.

### Lưu ý về template engine và escaping mặc định

Một template engine có thể tự HTML-encode output `safeSerialized` thành entities, làm JSON không parse được hoặc khiến backslash/ampersand thay nghĩa. Trong trường hợp nhúng JSON, dùng **helper chính thức của framework** cho script-safe JSON và kiểm thử HTML source cuối cùng. Không tắt autoescape trên toàn template để “sửa lỗi JSON”, vì các vị trí HTML khác vẫn cần escaping.

## 13. HTML parsing khác JavaScript parsing: thứ tự gây hiểu nhầm

Browser nhận HTML source rồi xây DOM. Với `<script>`, HTML parser xác định nội dung script element **trước khi** JavaScript engine phân tích cú pháp script. Vì vậy:

1. **Outer HTML context** quyết định vị trí kết thúc script element.
2. **Inner JavaScript/JSON context** quyết định cách nội dung bên trong được parse.
3. Escaping chỉ theo bước 2 không thể tự bảo đảm dữ liệu không làm đổi bước 1.

Tương tự, với inline event handler `onclick="..."`, HTML parser giải HTML entities để tạo attribute value trước khi trình duyệt xử lý giá trị đó như JavaScript source. Một encoded entity không phải **lớp cô lập source code đáng tin**.

### Vì sao không tự lắp chuỗi cho onclick?

```html
<!-- Anti-pattern: dữ liệu không được nội suy vào JavaScript source -->
<button onclick="handleUserValue('UNTRUSTED_DATA')">Gửi</button>
```

Thay bằng:

```js
const button = document.querySelector("#submit-button");
const userValue = apiResponse.userValue;

button.addEventListener("click", () => {
  handleUserValue(userValue);
});
```

Với cách này, dữ liệu nằm trong một **JavaScript variable**, không được JS parser phân tích như một đoạn source mới. Nếu `handleUserValue` sau đó đưa giá trị vào `innerHTML`, `eval` hoặc dynamic SQL thì phải bảo vệ tiếp tại **sink mới**.

## 14. Dùng DOM attribute/property API để bỏ một tầng escaping

Nếu code xây một element bằng DOM, hãy dùng **property/attribute APIs** thay vì serialize raw HTML:

```js
const name = 'A&B "Lan" <C>';
const input = document.createElement("input");
input.type = "text";
input.value = name;
input.setAttribute("aria-label", name);
document.querySelector("#form").append(input);
```

DOM API giữ value ở vai trò attribute/property mà không phải tự viết entity escapes cho HTML source. Trình duyệt có thể serialize DOM về HTML sau này bằng encoding thích hợp.

### Không hiểu nhầm thành “mọi setAttribute đều an toàn”

```js
// Cần URL scheme policy, không chỉ API:
link.setAttribute("href", userSuppliedUrl);

// Không chuyển user input thành code:
element.setAttribute("onclick", untrustedJavaScript);
```

`setAttribute` ngăn **breakout khỏi cú pháp attribute source** khi không tự tạo HTML string, nhưng **attribute value vẫn có semantics riêng**. Với URL, gọi parser/allowlist trước; với event handlers, không gán raw code; với style, dùng CSS property API và giá trị đã kiểm soát.

### Dataset và render lần hai

```js
button.dataset.label = userValue;

// Sau đó đọc data:
const label = button.dataset.label;
target.textContent = label; // Đúng cho text.
// target.innerHTML = label; // Sai nếu chưa sanitize rich HTML.
```

**Dữ liệu đi qua `dataset` không được “rửa sạch”**. Nếu lấy ra và đưa sang một interpreter khác, phải xác định lại context và bảo vệ tại sink ấy.

## 15. Template engine autoescaping: tin cơ chế mặc định, không đánh dấu safe bừa bãi

Template engines như Jinja2, Django templates hoặc Thymeleaf thường cung cấp cơ chế escape phù hợp cho HTML text và nhiều attribute values thông thường. Nên ưu tiên cú pháp render **giá trị dữ liệu** và tránh cú pháp raw HTML khi không cần.

### Python/Jinja2

```python
from jinja2 import Environment, select_autoescape

env = Environment(autoescape=select_autoescape(
    enabled_extensions=("html", "xml"),
    default_for_string=True,
))

template = env.from_string("<p>{{ display_name }}</p>")
result = template.render(display_name='A&B <C>')
assert "&amp;" in result and "&lt;C&gt;" in result
```

**Không HTML-escape `display_name` trước khi gọi `render`** nếu template đã autoescape. Khi giá trị chứa entity text `&lt;` như dữ liệu thật, autoescape phải bảo toàn nó thành văn bản trên màn hình, chứ không nên thử “decode một lần cho đẹp”.

### `|safe` và đánh dấu Markup

```jinja2
<!-- Nên dùng cho plain text -->
<p>{{ display_name }}</p>

<!-- KHÔNG dùng cho untrusted text -->
<p>{{ display_name | safe }}</p>
```

`safe`/`Markup` về bản chất là tuyên bố rằng nội dung đã được bảo đảm an toàn cho HTML context liên quan. **Nó không thực hiện việc sanitize dữ liệu**. Chỉ dùng khi nội dung là markup do code quản lý hoặc kết quả từ sanitizer đã được xác minh, và phải hiểu safe marking có thể lan truyền qua string operations.

### Không render template source từ input

```python
# Anti-pattern:
# env.from_string(user_template_source).render(context)

# Khuyến nghị:
template = env.get_template("profile.html")  # Template source do code quản lý.
html = template.render(display_name=user_display_name)
```

Output encoding chống dữ liệu **đổi thành HTML syntax** tại render; nó không ngăn **server-side template injection (SSTI)** nếu user được quyền điều khiển **template source**. Vì vậy trust boundary phải được bảo vệ trước khi compiler của template engine phân tích cú pháp.

## 16. Django templates, Java/Thymeleaf và server-side HTML

### Django template

```django
<p>{{ user_display_name }}</p>
```

Trong cấu hình mặc định autoescape của Django template, value được escape khi xuất ra HTML. Không dùng `|safe` hoặc `{% autoescape off %}` cho untrusted content chỉ để tránh biểu tượng `&lt;` hiển thị trong source.

Nếu sản phẩm cần hiển thị đoạn HTML do user cung cấp, hãy thiết kế sanitizer/policy riêng thay vì globally disabling escaping.

### Thymeleaf/Spring

```html
<!-- Render text đã escaped theo HTML output -->
<span th:text="${profile.displayName}"></span>

<!-- Rủi ro với untrusted rich HTML -->
<div th:utext="${profile.bioHtml}"></div>
```

`th:text` thường render escaped text, còn `th:utext` tạo unescaped HTML. Không đưa plain untrusted input tới `th:utext`. Nếu cần rich HTML, dùng sanitizer được duy trì, policy rõ cho tags/attributes/URL, đồng thời kiểm tra framework version và output context.

### JSP và `c:out`

Ở những hệ thống JSP cũ, các cơ chế xuất đã escaping như JSTL `<c:out>` có thể phù hợp cho HTML text:

```jsp
<c:out value="${user.displayName}" />
```

Trong JSP/EL và template engines, không nên suy rằng **mọi interpolation syntax** đều tự escape. Phải biết **directive/tag cụ thể** và version/config của engine, thay vì áp một quy tắc chung cho mọi template.

### Không giả định autoescape bao phủ JS/CSS/URL semantics

Nếu một template chèn data vào `<script>`, `style`, `href` hay inline event handler, HTML autoescaping thường **không đủ** để kiểm soát ngôn ngữ con. Tách data ra khỏi executable contexts hoặc dùng APIs chuyên dụng.

## 17. React, Vue, Angular, Svelte: framework giúp gì và không giúp gì?

Các frontend frameworks thường tự escape **plain text interpolations** theo cách an toàn hơn viết `innerHTML` thủ công. Tuy nhiên, escape chỉ áp cho những **API/sink cụ thể**.

### React: children text so với raw HTML

```jsx
function Profile({ displayName }) {
  return <p>{displayName}</p>; // Dữ liệu được render thành text.
}

// Cần sanitizer nếu HTML thật sự được nghiệp vụ cho phép:
function UnsafeBio({ bio }) {
  return <div dangerouslySetInnerHTML={{ __html: bio }} />;
}
```

React không tự biến raw HTML được cung cấp qua `dangerouslySetInnerHTML` thành nội dung an toàn. Tương tự, `href={userUrl}` cần URL scheme/origin policy theo use case; không suy rằng JSX text escaping thay URL validation.

### Vue: interpolation và v-html

```vue
<template>
  <p>{{ displayName }}</p>
  <!-- Chỉ dùng khi richHtml đã qua HTML sanitizer theo policy -->
  <div v-html="richHtml"></div>
</template>
```

Vue interpolation cho text khác với `v-html`. `v-html` cho phép HTML markup đi vào DOM; chỉ dùng cho nguồn được tin hoặc kết quả sanitization phù hợp và không xử lý bất kỳ binding/script đặc quyền nào từ user data.

### Angular: binding và bypass APIs

Angular có **contextual sanitization** cho một số bindings như HTML và URL, nhưng khi dùng các API `bypassSecurityTrust...`, developer chủ động **bỏ qua** cơ chế đó cho loại value tương ứng. Không gọi bypass APIs với raw untrusted input hoặc dùng `ElementRef.nativeElement.innerHTML` như cách thoát khỏi template rules.

### Svelte và raw HTML

```svelte
<p>{displayName}</p>

<!-- Chỉ dành cho richHtml đã sanitize phù hợp -->
{@html richHtml}
```

Svelte interpolation bình thường khác với `{@html}`. Trong mọi framework, các extensions/widgets hoặc direct DOM libraries có thể dùng raw HTML sink mà không qua cơ chế escaping mặc định.

### Quy tắc xuyên framework

**Mặc định render plain text qua text binding.** Chỉ cho rich HTML ở một API **được đánh dấu rõ và kiểm soát**, kiểm tra URL schemes/attributes, không tạo inline handlers hoặc dynamic script source từ raw input.

## 18. Rich HTML cần sanitizer, không phải encode mọi thứ

Một ứng dụng forum/CMS có thể cho phép người dùng gửi:

```html
<p>Xin chào, <strong>mọi người</strong>!</p>
```

Nếu encode toàn bộ markup như plain text, giao diện sẽ hiển thị literal `<p>` và `<strong>` — có thể không đúng yêu cầu. Nhưng nếu đưa raw HTML vào `innerHTML`, attacker có thể cố chèn elements/attributes/URL ngoài policy.

**HTML sanitization** là bước khác output encoding: dùng một **HTML parser và sanitizer được duy trì** để loại bỏ hoặc biến đổi các cấu trúc không được phép.

### Một policy ví dụ

| Loại | Cho phép (ví dụ) | Không cho phép (ví dụ) |
| --- | --- | --- |
| Tags | `p`, `strong`, `em`, `ul`, `li`, `a` | `script`, `iframe`, `object`, `form` tùy use case |
| Attributes | `href` cho `a` theo URL policy, một số `aria-*` cần thiết | `onload`, `onclick`, arbitrary `style` |
| URL schemes | `https:`, có thể `mailto:` theo sản phẩm | Những schemes/protocols ngoài allowlist |
| Media | Có thể không cho, hoặc chỉ image proxy/CDN | Raw external embed hoặc arbitrary SVG khi không kiểm soát |
| CSS | Không cho inline style, hoặc một tập rất hẹp nếu cần | Arbitrary CSS syntax |

**Danh sách ở đây chỉ minh họa**. Sanitizer cần hiểu HTML parsing rules, entity decoding, namespaces (SVG/MathML), URL canonicalization, malformed markup và mutation behavior của browser. Không viết một regex như `/<script.*?>.*?<\/script>/` rồi coi đó là HTML sanitizer.

### Thứ tự khi có rich HTML

```text
Raw rich HTML input → HTML parser/sanitizer theo policy
                   → safe HTML representation
                   → dùng sink dành cho HTML markup đúng contract
```

Đừng chạy một phép **unescape, template replacement, linkification hoặc DOM mutation không được kiểm soát sau sanitizer**. Nếu một transform tạo thêm HTML/URL syntax, kết quả sau transform có thể phải được **sanitize lại đúng policy**.

### Nếu có Markdown

Markdown text có thể được chuyển thành HTML qua renderer. Vị trí sanitizer thường là **sau khi Markdown renderer tạo HTML** (và sau những transformations sinh markup đã được dự kiến), trước khi đưa vào HTML sink:

```text
Untrusted Markdown → Markdown renderer → HTML sanitizer → HTML sink
```

Không được mặc định Markdown renderer chặn mọi raw HTML, protocol links, images hoặc plugins nguy hiểm. Khi policy cần **không cho HTML raw**, có thể cấu hình renderer để tắt raw HTML, rồi vẫn áp sanitizer nếu có đường tạo HTML khác.

## 19. Sanitization order và nguy cơ mutation XSS

**Mutation XSS (mXSS)** là loại vấn đề khi sự khác biệt giữa cách sanitizer, serializer và browser parse/normalize HTML dẫn đến DOM cuối chứa cấu trúc không được sanitizer dự kiến.

Một nguy cơ khác thường gặp hơn là **biến đổi HTML sau khi sanitize**:

```text
Untrusted rich HTML → sanitizer PASS
                  → helper nối raw user string như markup
                  → innerHTML/render
```

Sanitizer có thể hoàn thành đúng phần việc của nó, nhưng đoạn transform sau đó **làm mất đảm bảo**. Việc gọi `sanitize()` ở một thời điểm không tạo “nhãn safe vĩnh viễn” cho mọi biến đổi tiếp theo.

### Nguyên tắc điều phối

1. Xác định **pipeline duy nhất** có quyền tạo HTML được cho phép.
2. Dùng sanitizer parser-aware được duy trì, pin/version và cập nhật theo advisories.
3. Chỉ đưa kết quả vào đúng HTML sink; không giải HTML entities rồi lại đưa vào raw HTML.
4. Nếu editor/renderer tiếp tục rewrite anchors, images hoặc markup, kiểm tra output **sau bước rewrite**.
5. Tránh chuyển một sanitized fragment thành **template source** hoặc executable content.
6. Khi có DOM-specific policies, test **DOM cuối** thay vì chỉ so sánh HTML strings.

### CSP và Trusted Types hỗ trợ nhưng không thay sanitizer

Content Security Policy (CSP) có thể hạn chế nguồn script và nhiều kiểu thực thi. Trusted Types trong các browsers hỗ trợ có thể buộc một số DOM injection sinks nhận dữ liệu từ policies được kiểm soát. **Cả hai là defense in depth**; nếu policy tự bọc raw input như “trusted HTML”, hoặc CSP cho phép inline script quá rộng, lỗi nền vẫn tồn tại.

## 20. Double encoding: cùng giá trị bị encode nhiều lần

Giả sử dữ liệu gốc là ký tự `<`. Một lần HTML encoding:

```text
<  →  &lt;
```

Nếu encoder xử lý chuỗi **đã encode** lần nữa:

```text
&lt;  →  &amp;lt;
```

Khi browser parse `&amp;lt;` như HTML text, text node sẽ chứa văn bản `&lt;` chứ không phải dấu `<`. User nhìn thấy entity text. Double encoding thường gây **lỗi hiển thị và chất lượng dữ liệu**, nhưng cũng có thể trở thành vấn đề bảo mật khi hệ thống sau đó **decode thêm** rồi đưa giá trị vào interpreter.

### Ví dụ không nên thực hiện

```js
const original = "<b>Lan</b>";
const htmlEncoded = encodeHtmlText(original);
const encodedAgain = encodeHtmlText(htmlEncoded);

console.assert(htmlEncoded === "&lt;b&gt;Lan&lt;/b&gt;");
console.assert(encodedAgain === "&amp;lt;b&amp;gt;Lan&amp;lt;/b&amp;gt;");
```

### Vì sao không tự động decode để “sửa hiển thị”?

Một developer có thể thấy entity text rồi gọi HTML entity decoder trước `innerHTML`. Điều này có thể tạo **HTML syntax** từ một giá trị vốn được coi là text. Cách sửa bền vững là **làm rõ data representation và bỏ bước encode thừa**, không thử decode ngược vô điều kiện.

### Khi lưu dữ liệu đã entity-encoded là hợp đồng có chủ đích

Một số legacy systems lưu HTML-safe fragments. Nếu không thể thay đổi ngay, cần **đánh dấu format rõ trong schema/contract**, biết phiên bản policy và chỗ nào value được dùng như plain text vs sanitized markup. Khi migrate, phải chuyển đổi bằng một pipeline có kiểm thử, không đoán số lần `html.unescape` cần chạy.

## 21. Double decoding: một lớp sau diễn giải lại dữ liệu đã kiểm tra

Double decoding xảy ra khi cùng một encoding layer được **giải mã nhiều lần** mà contract không yêu cầu. Ví dụ percent encoding:

```text
Raw value:     %253C
Decode lần 1: %3C
Decode lần 2: <
```

Nếu một validator thấy chuỗi literal `%3C` sau lần decode 1 rồi cho phép, nhưng một service khác decode lần 2 và đưa `<` vào raw HTML, phép kiểm tra trước đó không còn áp dụng cho **giá trị thực dùng ở sink**.

### Kiểm chứng với JavaScript

```js
const raw = "%253C";
const once = decodeURIComponent(raw);
const twice = decodeURIComponent(once);

console.assert(once === "%3C");
console.assert(twice === "<");
```

**Không có quy tắc “hãy decode cho tới khi hết dấu %”.** Với phần lớn APIs, **mỗi parser chỉ nên decode lớp mà nó sở hữu**, theo giao thức được công bố. Ứng dụng phải hiểu framework đã parse/URL-decode query/path **trước khi** controller nhận data hay chưa.

### Decode-after-validation là một ranh giới sai

```text
Validate(rawRepresentation) → decode → useDecodedValue
```

Nếu decoder làm thay đổi tập ký tự hoặc cấu trúc, validator đã kiểm tra một value **khác với value được sử dụng**. Với path/file system, URL, template selector và identity fields, lỗi này đặc biệt dễ gây bypass.

### Nhưng “luôn decode trước validation” cũng cần hiểu đúng

Không được tự áp **URL decoding** lên một JSON string chỉ vì string chứa `%xx`. Một field `productCode="X%20Y"` có thể có dấu % là dữ liệu hợp lệ. Chỉ decode khi **field contract** nói rằng value được URL-encoded, hoặc parser giao thức đã giải mã representation đó.

**Câu hỏi đúng:** “Đâu là representation canonical đã được hợp đồng chấp nhận, và liệu chính value đó được đưa vào sink hay không?”

## 22. Unicode normalization, charset và thứ tự kiểm tra

Unicode có nhiều cách biểu diễn chuỗi trông tương đương. Ví dụ chữ có dấu có thể được biểu diễn bằng một code point đã kết hợp hoặc một chữ cái kết hợp với combining mark.

```python
import unicodedata

decomposed = "e\u0301"
composed = unicodedata.normalize("NFC", decomposed)

assert decomposed != composed
assert len(decomposed) != len(composed)
```

Điều này không phải lỗ hổng XSS tự thân. Nhưng nếu một ID được **validate theo dạng A** rồi normalize/case-fold thành **dạng B** sau đó, những phép so sánh quyền, uniqueness hoặc đường dẫn file có thể bị thay đổi.

### Chọn chính sách theo loại dữ liệu

| Loại dữ liệu | Cách tiếp cận |
| --- | --- |
| Opaque technical ID ASCII | Giữ grammar rõ, không tự NFKC nếu không có lý do |
| Username dùng cho identity | Quy định normalization/case policy, unique index và collisions |
| Tên người/địa danh | Cho phép Unicode phù hợp, không ép ASCII chỉ để “chống XSS” |
| File/path | Parser/platform-specific canonicalization, path confinement và quyền |
| Plain HTML text | Encode tại render theo HTML context, độc lập với việc tên có dấu |
| URL hostname | Dùng URL parser/IDN handling, scheme/host policy trên giá trị đã parse |

**NFC và NFKC không thể thay thế tùy ý.** NFKC có compatibility mappings có thể hợp nhất những ký tự khác nhau về ý nghĩa trình bày. Trên những fields đóng vai trò identity, cần migration/collision policy và DB comparison tương thích với logic app.

### Không lấy encoding làm Unicode validator

`html.escape` hoặc template autoescaping không tự xác nhận chuỗi đã đạt chính sách Unicode, UTF-8 validity hoặc length. Nếu nhận raw bytes, cần decoder đúng charset, error policy rõ (reject vs replacement character) và field quotas. **Encoding ở output** bảo vệ parser HTML; **decode/normalize ở input** thuộc data contract.

### Đơn vị độ dài không đồng nhất

Với JavaScript, `string.length` đếm UTF-16 code units; trong Python, `len(str)` thông thường đếm Unicode code points; với UTF-8 bytes, mỗi ký tự có thể dùng nhiều bytes. Grapheme clusters lại gần với ký tự người dùng nhìn thấy. Giới hạn body bytes, string length và visual characters là **ba quyết định có thể khác nhau**.

## 23. Thứ tự sai giữa gateway, framework và backend

Một request có thể đi qua WAF/CDN, reverse proxy, API gateway, web framework và service:

```mermaid
flowchart LR
    A["Raw HTTP request"] --> B["CDN/WAF URL parser"]
    B --> C["Reverse proxy path routing"]
    C --> D["Web framework decoding"]
    D --> E["Application validation"]
    E --> F["DB / URL / HTML sink"]
    B -.-> G["Không được kiểm tra một representation rồi dùng representation khác"]
    E -.-> H["Không tùy ý decode thêm lần nữa"]
```

### Một tình huống

Gateway check raw path trước khi URL decode, trong khi framework decode encoded delimiters thành path components ở bước sau. Kết quả là gateway và application có thể **không đồng ý** request đang nhắm tới resource nào.

**Phòng vệ:** xác định rõ component nào parse/canonicalize URL/path, loại bỏ các biểu diễn ambiguous theo contract, và test **end-to-end** qua đúng proxy/router topology. Không thể sửa mọi parser mismatch bằng cách thêm `html.escape` tại controller.

### Hai nguyên tắc quan trọng

1. **Cùng một giá trị được kiểm tra và được sử dụng**: nếu input có thể biến đổi giữa hai bước, phải áp policy sau bước biến đổi hoặc thay cấu trúc pipeline.
2. **Không decode tùy tiện sau authorization**: một path, tenant slug hoặc redirect URL thay nghĩa sau khi quyền đã được kiểm tra có thể mở tài nguyên khác.

### Không nhầm WAF với bảo vệ sink

WAF signatures có thể nhận diện một số dấu hiệu, nhưng parser khác nhau và encoding variations khiến nó không thể thay HTML contextual encoding, SQL parameterization hoặc URL validation. Hãy dùng WAF như lớp phụ trợ, không như nơi “encode đầu vào cho an toàn”.

## 24. CSS context: CSS escaping không đồng nghĩa CSS value validation

Nếu dữ liệu được đặt trong CSS text hoặc `style` attribute, cú pháp CSS có escaping và parser riêng. Tuy vậy, **cho phép untrusted CSS source** là một thiết kế rủi ro, ngay cả khi HTML attribute value được quote/escape đúng.

### Chọn giá trị từ allowlist thay vì nhận arbitrary CSS

```js
const COLOR_BY_CHOICE = Object.freeze({
  normal: "#334155",
  warning: "#b45309",
  success: "#15803d",
});

function setStatusColor(element, choice) {
  if (!Object.hasOwn(COLOR_BY_CHOICE, choice)) {
    throw new Error("COLOR_NOT_ALLOWED");
  }
  element.style.color = COLOR_BY_CHOICE[choice];
}
```

Ở đây client chỉ chọn **business key**, và code quyết định CSS property/value literal. Không cần HTML/CSS-escape raw CSS declaration vì không nhận raw declaration.

### CSS.escape chỉ áp cho CSS selector identifiers

```js
const selector = "#" + CSS.escape(userProvidedElementId);
const element = document.querySelector(selector);
```

`CSS.escape` giúp biểu diễn dữ liệu dùng như một **CSS identifier/selector component**. Nó không chứng minh chuỗi an toàn cho `style` property value, `url(...)` hoặc CSS stylesheet source. Khi dùng dynamic selectors, còn phải áp các giới hạn/logic quyền khác nếu selector dùng để thao tác phần tử nhạy cảm.

### CSS URL properties

Nếu business cho user chọn background image, URL phải qua **URL scheme/origin/host policy**, đồng thời property được phép phải có ranh giới rõ. Cấm arbitrary `style` strings từ user thay vì hy vọng một bộ HTML encoder sẽ xử lý CSS URL functions.

### Tránh `<style>` source từ input

Không ghép raw user data vào `<style>...</style>` hoặc CSS file rồi xem HTML text escaping là đủ. Nếu một tính năng editor cần CSS tùy biến, đó là **ngôn ngữ có cấu trúc**, cần parser/sandbox và policy riêng; tránh đưa vào same-origin DOM có quyền cao khi không cần.

## 25. SQL, NoSQL, command line và LDAP: output encoding không thay APIs an toàn

Một sai lầm là HTML-encode input để “chống mọi injection”, sau đó đưa giá trị đã encode vào SQL hoặc shell. Những parser này không hiểu HTML entities theo nghĩa an toàn và không có cùng grammar.

### SQL: bind values

```js
// Anti-pattern: HTML escaping không bảo vệ SQL parser.
// const sql = "SELECT * FROM users WHERE name='" + encodeHtmlText(name) + "'";

// Đúng cho một value trong PostgreSQL:
const rows = await db.query(
  "SELECT id, name FROM users WHERE name = $1",
  [name]
);
```

Sau khi lấy `name` từ DB và render trong HTML, **mới áp HTML contextual encoding** hoặc text binding. Nếu lấy `name` để xuất JSON response, dùng JSON serializer.

### NoSQL: typed query object và operator policy

```js
// Anti-pattern nếu user kiểm soát toàn bộ filter object:
// await collection.find(req.body.filter).toArray();

// Ý tưởng: schema chỉ cho text value và code chọn field/query operator.
const docs = await collection.find({
  customerName: validatedName,
}).toArray();
```

Validation của `validatedName` phải đảm bảo type và contract. Nếu nhận regex pattern hoặc operators như `$ne`/`$where` từ user, đó là **query structure control**, không thể chữa bằng HTML escaping.

### Shell: fixed executable + argv

```python
import subprocess

subprocess.run(
    ["/usr/bin/tool", "--input", trusted_input_path],
    shell=False,
    check=True,
    timeout=10,
)
```

Path/argument còn cần option/filename semantics và filesystem authorization; `shell=False` + argv tránh một lớp shell parsing nhưng không tự chặn **argument injection** vào chính tool. Không HTML-escape argument trước khi truyền vì có thể làm hỏng filename thực.

### LDAP, XPath và expression languages

Các parser có escaping/parameterization đặc thù. LDAP filter encoding khác LDAP DN escaping; XPath query building và template/expression evaluation phải dùng API/DSL có tách source/data. **Không sử dụng HTML encoding làm generic escape**. Khi giá trị sau truy vấn được đưa ra HTML, encoding cho HTML vẫn diễn ra ở **đầu ra đó**.

## 26. Ngữ cảnh email, CSV và log: cùng một giá trị, khác sink

Một customer name có thể được dùng trong HTML email body, plain-text email, CSV export và application log. Không thể lưu một bản HTML-escaped rồi phát lại vào mọi nơi.

| Sink | Cơ chế cần dùng | Không nên dùng |
| --- | --- | --- |
| Plain-text email body | Xây text body theo định dạng, không coi như HTML | HTML entities để “escape email” |
| HTML email body | HTML contextual encoding/sanitizer cho rich HTML | Raw untrusted HTML body |
| Email header | Mail library encode/validate headers theo chuẩn, ngăn CRLF/header injection | Nối raw name/subject thành SMTP header |
| CSV cell | CSV writer quoting; thêm chính sách chống formula injection khi mở trong spreadsheet | HTML escaping hoặc chỉ thay dấu phẩy |
| Structured JSON log | Structured logger/JSON serializer, giới hạn/ẩn secrets | Ghép raw user text vào plain log line |
| Plain log line | Escape control chars/newlines và cố định event metadata | Xem log input là trusted syntax |

### CSV formula injection tách khỏi CSV quoting

CSV writer đặt dấu nháy và escape separators giúp file **đúng định dạng CSV**, nhưng một spreadsheet viewer có thể hiểu cell bắt đầu bằng các tiền tố như `=`, `+`, `-` hoặc `@` là công thức theo ứng dụng. Nếu dữ liệu được export và mở trong spreadsheet, cần **text-cell/formula policy** riêng và kiểm thử với phần mềm mục tiêu. Đây không phải lỗi HTML escaping hay JavaScript encoding.

### Log forging

Một tên khách hàng chứa newline có thể làm rối logs nếu ghi kiểu `logger.info("User: " + name)` trong hệ thống log line-oriented. Structured logging, redaction và control-character handling giúp giảm rủi ro. **Không HTML-encode tên trong DB** chỉ để tránh log forging; bảo vệ tại logging sink.

## 27. Encode không thay authentication, authorization hoặc semantic validation

Giả sử user gửi tên document `report-A`, đã được HTML-encoded đúng và render thành text, nhưng backend lại cho họ tải document của tenant khác. Output encoding hoàn toàn **không tham gia quyết định quyền**.

### Những câu hỏi riêng biệt

1. String có đúng **data type, length và grammar** không?
2. Người gọi có **quyền đối với object/tenant/operation** không?
3. Interpreter đầu ra có được giữ ở **data role** không?
4. URL/path/source identifier đã được chọn từ **nguồn tin cậy** chưa?
5. Response hoặc stored content có bị thay semantics do encode/decode không?

### Ví dụ business ID

```python
def get_order(order_id: str, principal, repository):
    if not valid_order_id(order_id):
        raise ValueError("INVALID_ORDER_ID")
    order = repository.find_for_tenant(order_id, principal.tenant_id)
    if order is None or not can_read_order(principal, order):
        raise PermissionError("NOT_ALLOWED")
    return order
```

Sau khi lấy `order.customer_name`, nếu render vào HTML thì escape trong template. **Không thay `valid_order_id` hoặc `can_read_order` bằng `html.escape`**: những hàm đó trả lời các câu hỏi khác nhau.

### “Đã sanitize rồi” cũng không có nghĩa có quyền

Một rich HTML document đã qua sanitizer vẫn có thể chứa thông tin tenant khác hoặc links đến internal resources. Sanitization kiểm soát HTML semantics, không cấp quyền xem nội dung và không xác minh object ownership.

## 28. Ma trận chọn thứ tự encoding theo điểm xuất

Mỗi dòng dưới đây mô tả một **đường dữ liệu điển hình**, không phải công thức thay cho việc xem toàn bộ parser pipeline. Các bước **parse/validate** luôn phải áp theo hợp đồng dữ liệu và mức độ tin cậy của nguồn.

| Đầu vào logic | Sink cuối | Thứ tự chính | Lỗi thường gặp |
| --- | --- | --- | --- |
| Customer name | HTML text | Parse → validate → HTML text encoder/autoescape → render | HTML-encode khi lưu DB, rồi autoescape lần hai |
| Search term | DOM text | JSON parse → `textContent` | HTML-encode trước khi gán `textContent` |
| Form value | HTML quoted attribute | Validate → HTML attribute escape → HTML parser | Dùng unquoted attribute hoặc không escape dấu nháy |
| Query string value | URL query parameter | Validate → `URLSearchParams`/component encoding | Ghép raw `&` hoặc encode cả URL như một component |
| URL trong HTML `href` | HTML URL attribute | Build/parse URL → allow scheme/origin → serialize URL → HTML attribute escape | Chỉ HTML-escape `javascript:` URL |
| Link qua DOM API | `link.href` | Parse URL → policy → set DOM property | Tưởng `setAttribute` tự validate scheme |
| JSON response | Client JSON parser | Data schema → JSON serializer → `application/json` | HTML-encode JSON string values |
| JS runtime text | `textContent` từ JS data | Parse JSON → JS variable → `textContent` | Nối vào `innerHTML` hoặc `eval` |
| Initial state trong `script` | HTML parser rồi JSON parser | JSON serializer → HTML-script-safe escape → script text → JSON.parse | Dùng raw `JSON.stringify` trong HTML source |
| Raw inline event handler | JavaScript parser bên trong HTML attribute | **Không cho untrusted value đi vào source**; thay bằng `addEventListener` | Chỉ escape HTML attribute |
| Rich text HTML | HTML markup sink | HTML parse/sanitize theo policy → safe HTML sink | Regex strip script hoặc mutate sau sanitizer |
| Markdown từ user | Rendered HTML | Markdown parser → HTML sanitizer → HTML sink | Sanitize Markdown source trước khi renderer sinh HTML mới |
| CSS color lựa chọn | DOM style property | Enum → trusted CSS literal → `element.style.color` | Nhận arbitrary `style` string |
| CSS selector ID | `querySelector` | Validate scope → `CSS.escape` cho identifier → selector | Dùng CSS escape cho URL hoặc CSS value |
| SQL value | DB statement | Schema validation → parameter binding | HTML/JSON escaping thay prepared statement |
| SQL sort key | SQL identifier | Enum → mapped SQL literal/query builder | Bind tên cột như value hoặc raw concatenate |
| Process argument | CLI argv | Validate value/tool policy → array argv | HTML escape rồi ghép shell string |
| CSV report | Spreadsheet cell | Typed data → CSV writer → text/formula policy | Chỉ quote CSV, bỏ qua formula semantics |
| Application log | Structured logger | Data minimization/redaction → structured serialization | Raw newline vào plain line hoặc HTML-encode mọi dữ liệu |

### Một chuỗi data có thể cần nhiều bộ mã hóa khác nhau theo hai output paths

```text
                           ┌─> HTML template → HTML escape
Customer name ở DB ────────┤
                           ├─> JSON API → JSON serializer
                           └─> CSV export → CSV writer + cell policy
```

Không tạo một cột database `name_html_escaped` và dùng làm nguồn cho cả JSON/CSV. Nếu một sản phẩm cần pre-rendered HTML cho performance, hãy coi đó là **derived artifact có context, sanitizer/version và cache invalidation policy**, không thay giá trị gốc.

## 29. Unit tests JavaScript: một lần HTML encoding, không double encode

Ví dụ dùng `node:test` và `node:assert/strict`. Các hàm `encodeHtmlText`, `jsonForHtmlScript` và `buildSearchUrl` đã định nghĩa trong các phần trước; ở project thật, import **chính implementation production** để test không tạo bản sao khác.

```js
import assert from "node:assert/strict";
import test from "node:test";

test("HTML text encoding giữ nguyên nội dung khi browser parse", () => {
  const raw = 'A&B <C> "D"';
  const encoded = encodeHtmlText(raw);
  assert.equal(
    encoded,
    "A&amp;B &lt;C&gt; &quot;D&quot;"
  );
});

test("Không encode dữ liệu HTML hai lần", () => {
  const original = "<profile>";
  const once = encodeHtmlText(original);
  const twice = encodeHtmlText(once);
  assert.equal(once, "&lt;profile&gt;");
  assert.equal(twice, "&amp;lt;profile&amp;gt;");
  assert.notEqual(twice, once);
});

test("URL query value không đổi nghĩa của query params", () => {
  const url = buildSearchUrl("A&B <C>");
  assert.equal(url.searchParams.get("q"), "A&B <C>");
  assert.equal(url.searchParams.get("sort"), "recent");
});

test("HTML-script-safe JSON không chứa tag-opening delimiter", () => {
  const input = {
    name: '</script><img src="x">',
    notes: "A&B <C>",
  };
  const safe = jsonForHtmlScript(input);
  assert.ok(!safe.includes("<"));
  assert.deepEqual(JSON.parse(safe), input);
});

test("Đúng loại dữ liệu khi qua JSON serializer", () => {
  const original = { label: "<tag> & text" };
  assert.deepEqual(JSON.parse(JSON.stringify(original)), original);
});
```

**Giới hạn của unit test:** so sánh string không chứng minh HTML parser hoặc browser DOM cuối cùng đã xử lý đúng. Với những ngữ cảnh nested, cần **browser integration tests** và kiểm tra DOM/runtime side effects, không chỉ `encoded.includes("<")`.

### Negative tests cho URL scheme

```js
test("Chỉ nhận URL từ miền được duyệt", () => {
  assert.equal(
    approveDocsUrl("https://docs.example.test/start"),
    "https://docs.example.test/start"
  );

  for (const url of [
    "https://docs.example.test.evil.test/",
    "http://docs.example.test/start",
    "https://other.example.test/",
    "javascript:alert(1)",
    "https://user@docs.example.test/",
  ]) {
    assert.throws(() => approveDocsUrl(url));
  }
});
```

Kết quả này chỉ xác nhận **policy của function minh họa**. Với tính năng cho redirect hoặc server-side fetch, cần test redirects, DNS/IP policy, browser navigation và network egress riêng.

## 30. Python tests: HTML escaping và representation qua các lớp

Python stdlib có `html.escape` để biểu diễn plain text trong HTML, và `html.unescape` để chuyển HTML character references thành ký tự. **Chúng có mục đích khác nhau**.

```python
from html import escape, unescape

raw = "A&B <C>"
encoded = escape(raw, quote=True)

assert encoded == "A&amp;B &lt;C&gt;"
assert unescape(encoded) == raw

# Hai lần encode làm thay đổi representation:
assert escape(encoded, quote=True) == "A&amp;amp;B &amp;lt;C&amp;gt;"
```

**Không dùng `unescape` trong code chỉ vì dữ liệu chứa `&lt;`.** Ví dụ giá trị gốc của một bài viết kỹ thuật có thể thực sự là văn bản `"&lt;"`; tự unescape sẽ biến nội dung mà người dùng nhập thành ký tự khác.

### Test với Jinja2 autoescape

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ value }}</p>")

assert template.render(value="<b>Lan</b>") == (
    "<p>&lt;b&gt;Lan&lt;/b&gt;</p>"
)

already_encoded = "&lt;b&gt;Lan&lt;/b&gt;"
assert template.render(value=already_encoded) == (
    "<p>&amp;lt;b&amp;gt;Lan&amp;lt;/b&amp;gt;</p>"
)
```

Test thứ hai **không khẳng định Jinja bị lỗi**: Jinja đã làm đúng nhiệm vụ khi nhận input là một chuỗi text chứa literal entities. Vấn đề cần xử lý ở **data contract của caller**: caller đã đưa một representation HTML-escaped đến nơi chỉ nhận plain text.

### Test một lần vs hai lần URL decoding

```python
from urllib.parse import unquote

raw = "%253C"
once = unquote(raw)
twice = unquote(once)

assert once == "%3C"
assert twice == "<"
```

Đây là test **giải thích khác biệt representation**, không phải lời khuyên decode hai lần. Trong API thật, phải xác định giao thức chỉ cần mấy bước decode và cấm transformer làm thay đổi giá trị sau authorization.

## 31. Kiểm thử end-to-end: quan sát DOM cuối và side effects

Một test chỉ so sánh HTML source có thể bỏ sót: trình duyệt decode HTML entities khi parse, JavaScript sau đó đọc dataset rồi đưa vào `innerHTML`, hoặc một renderer mutate markup sau sanitizer.

### Luồng tích hợp cần kiểm tra

```mermaid
flowchart LR
    T["Test input: <, &, quote, URL, Unicode"] --> A["API parser / schema"]
    A --> B["DB hoặc message store"]
    B --> C["Server template / JSON API"]
    C --> D["Browser HTML/JSON parser"]
    D --> E["DOM / client-side rendering"]
    E --> F["Assert text, links, elements, events"]
    B -.-> G["Kiểm tra dữ liệu logic không bị encode sớm"]
    E -.-> H["Không có script/event side effects ngoài ý định"]
```

### Test assertions hữu ích

- Text hiển thị **đúng nguyên nội dung logic**, bao gồm `<`, `&`, quotes và Unicode, không hiển thị `&amp;lt;` nếu người dùng nhập `<`.
- DOM không có thêm tags/attributes do input tạo ra ngoài policy.
- Dữ liệu user không tự kích hoạt event handler hoặc script; dùng **counter/spy vô hại** trong lab.
- `href`/`src` cuối cùng thuộc allowed URL schemes/origins, kể cả khi input có percent encoding.
- Chuyển input qua HTML attribute → `dataset` → text render **không trở thành markup**.
- HTML từ Markdown/rich editor sau sanitize vẫn tuân thủ allowed tags/attributes/URL.
- JSON API trả về **giá trị gốc theo schema**, không là text đã HTML-escaped.
- CSV/log/output khác dùng **chính sách riêng**, không phụ thuộc HTML representation.
- Nội dung vượt size/depth limits bị từ chối trước khi chạy parser/renderer tốn tài nguyên.
- Những trường hợp request bị reject không tạo side effect nghiệp vụ hoặc tiết lộ dữ liệu ngoài quyền.

### Browser test minh họa bằng Playwright (ý tưởng)

```ts
import { test, expect } from "@playwright/test";

test("display name là text, không tạo markup", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/profile-test");
  await page.locator("#name-input").fill("<strong>Lan</strong>");
  await page.locator("#save").click();

  const rendered = page.locator("#profile-name");
  await expect(rendered).toHaveText("<strong>Lan</strong>");
  await expect(rendered.locator("strong")).toHaveCount(0);
});
```

Đây là **test schematic**: URL/page/IDs phải tồn tại trong fixture của dự án. Nó kiểm tra plain text binding, không dùng payload gây phá hoại. Cần chạy trên browser/runtime chính thức và verify data state/service behavior nếu test này là một phần security release gate.

## 32. Tình huống tự đánh giá: lỗi thứ tự biến đổi trong thực tế

### Tình huống A — HTML-encode tên khi đăng ký

Backend nhận tên `"A&B"`, đổi thành `"A&amp;B"` rồi lưu trong bảng `users`. Template Jinja2 bật autoescaping; trang cá nhân hiển thị `A&amp;B` dưới dạng văn bản.

**Phân tích:** Đây là **double encoding**. Cần lưu tên theo data contract, để template tự HTML-encode tại render. Không sửa bằng cách globally tắt autoescape hoặc unescape ngược trong UI.

### Tình huống B — Dữ liệu đã qua JSON.stringify được nhúng vào script

Server gọi `JSON.stringify({name: userName})` rồi nối trực tiếp vào HTML giữa `<script>` và `</script>`.

**Phân tích:** JSON serialization không giải quyết HTML parser boundary. Cần dùng **HTML-script-safe JSON serialization** hoặc, ưu tiên hơn, một JSON API riêng. Test với dữ liệu chứa chuỗi trông như closing script tag và xác minh DOM/script không bị thay đổi.

### Tình huống C — Tên được đặt vào dataset rồi sang innerHTML

Frontend an toàn khi gán `element.dataset.name = userName`. Một component khác đọc `dataset.name` rồi gọi `innerHTML = name`.

**Phân tích:** Dataset không biến input thành “trusted HTML”. Mỗi lần value đổi sink phải áp policy mới. Nếu là plain text, dùng `textContent`; nếu là rich HTML được phép, phải có sanitizer thích hợp.

### Tình huống D — URL query được HTML-encode trước khi tạo URL

Ứng dụng đổi `"A&B"` thành `"A&amp;B"` trước khi gọi `URLSearchParams.set("q", ...)`.

**Phân tích:** Query value nay không còn là dữ liệu gốc; URL parser sẽ nhận `A&amp;B` làm text. Tạo URL query từ **giá trị logic** qua URL API, rồi HTML attribute-encode toàn URL chỉ khi serialize nó thành HTML source.

### Tình huống E — href được escape nhưng scheme không được kiểm tra

Backend tạo `<a href="...">` từ raw user URL, đã HTML-escape dấu nháy và `&`. Người review kết luận mọi link đều an toàn.

**Phân tích:** Attribute syntax có thể được bảo vệ, nhưng URL có thể mang scheme hoặc host ngoài policy. Parse/validate protocol/host/origin **trước** khi đặt vào `href`. Nếu backend fetch URL, còn cần SSRF policy.

### Tình huống F — Nút bấm dùng inline onclick

Trang tạo `onclick="show('...')"` với userName và chỉ HTML-escape userName.

**Phân tích:** HTML parser sẽ decode entities trước khi giá trị attribute được diễn giải như JavaScript source. Không xem HTML escaping là bảo vệ JS grammar. **Bỏ inline event handler**, đăng ký sự kiện bằng `addEventListener` và truyền data qua closure hoặc state.

### Tình huống G — Markdown được sanitize rồi mới render

Một hệ thống chạy HTML sanitizer trên **raw Markdown text**, rồi dùng Markdown renderer sinh HTML và chèn qua raw HTML sink.

**Phân tích:** Sanitizer chưa nhìn thấy HTML elements/attributes cuối cùng, nên không bảo đảm output HTML. Thiết kế pipeline **Markdown render → HTML sanitizer → HTML sink**, hoặc dùng renderer chính sách chặt và test mọi plugin.

### Tình huống H — Đã sanitize HTML nhưng plugin linkify thêm markup

Input rich HTML qua sanitizer thành công. Sau đó một plugin tự động thay URL text bằng raw `<a>` string do nó nối với input và gắn vào DOM.

**Phân tích:** Các biến đổi **sau sanitization** có thể tạo markup mới ngoài policy. Cần bảo đảm plugin dùng DOM safe APIs hoặc tái sanitize **final HTML** trước HTML sink; review toàn bộ transform chain.

### Tình huống I — Reverse proxy decode path khác backend

Gateway áp regex lên raw `%25...`, application framework lại decode path ở nhiều giai đoạn và dùng kết quả khác để chọn file.

**Phân tích:** Đây là **parser/canonicalization mismatch**, không thể sửa bằng output HTML escaping. Cần contract decoding thống nhất, kiểm tra trên canonical resource representation và filesystem authorization.

### Tình huống J — React render text nhưng link chưa được phê duyệt

Component React render `{displayName}` an toàn như text, đồng thời dùng `href={userProvidedUrl}` không qua URL allowlist.

**Phân tích:** Text context và URL semantics là **hai sink khác nhau**. Render text đúng không chứng minh navigation URL hợp lệ. Dùng URL parser/scheme policy, không chỉ tin React text escaping.

### Tình huống K — Trước khi tìm trong DB, app HTML-encode query

Search API nhận tên `A&B`, đổi thành `A&amp;B` rồi bind SQL parameter.

**Phân tích:** SQL parameterization đã tách value khỏi SQL grammar; HTML encoding lúc này **làm sai giá trị tìm kiếm**. Bind original/canonical search value, rồi HTML-encode khi render kết quả.

### Tình huống L — Giá trị CSS được “escape HTML”

App nhận một chuỗi CSS declaration từ client, HTML-escape dấu ngoặc và nối vào `style="..."`.

**Phân tích:** CSS vẫn có grammar, functions và URL semantics riêng. HTML encoding không xác nhận CSS value được phép. Sử dụng enum hoặc CSS style API với properties/values được kiểm soát.

### Tình huống M — CSV export chỉ dùng HTML escaping

Một trường text bắt đầu bằng ký hiệu mà spreadsheet có thể nhận là công thức. Backend dùng `&amp;` và `&lt;` trước khi ghi CSV, nhưng không có chính sách cell type.

**Phân tích:** HTML entities không giải quyết CSV grammar hay **spreadsheet formula interpretation**. Dùng CSV writer và formula/text-cell policy riêng cho ứng dụng mục tiêu, giữ HTML encoding tại HTML output.

### Tình huống N — Username chuẩn hóa sau khi check quyền

API kiểm tra quyền trên string username trước khi Unicode normalize, nhưng repository dùng normalized form để tìm account.

**Phân tích:** Application đã **authorize một identity, sử dụng một identity khác**. Chọn canonicalization contract, xử lý collisions và dùng **cùng representation** cho identity lookup, uniqueness, authorization và persistence.

### Tình huống O — CSP được bật nên bỏ mọi escaping

Team bật CSP và cho rằng có thể đưa raw user text vào `innerHTML` vì inline script có thể bị chặn.

**Phân tích:** CSP là defense in depth; còn nhiều dạng markup injection, dữ liệu bị trình duyệt hiểu sai và chính sách CSP có thể thay đổi. Dùng safe sink và contextual encoding/sanitizer ngay cả khi có CSP.

### Tình huống P — JSON entity decoder được gọi “để thống nhất”

Backend trả JSON value là văn bản `"&lt;script&gt;"` theo dữ liệu user nhập. Client sau khi `JSON.parse` lại gọi HTML entity decoder rồi đưa giá trị vào `innerHTML`.

**Phân tích:** Decoder tự biến một representation text thành ký tự có thể mang HTML syntax; raw HTML sink làm lỗi nặng thêm. Đối với plain text, giữ value và dùng `textContent`. Không áp HTML entity decoding nếu data contract không nói input là HTML entity encoded text.

## 33. Checklist code review cho Encoding order

### Xác định dữ liệu và parser

1. Có truy dấu **nguồn input**, mọi parse/decode steps và **sink thực** không?
2. Có phân biệt URL-encoded representation, JSON strings, HTML entities, Unicode normalization và raw bytes không?
3. Có xác định **component nào sở hữu mỗi lần decode**, tránh decode lại sau parser không?
4. Validation có áp lên **giá trị cuối cùng được dùng** chứ không phải một raw representation khác không?
5. Có chính sách Unicode normalization/case folding theo **loại dữ liệu**, không áp NFKC tùy tiện không?
6. Type/length/schema/authorization có được tách khỏi output escaping không?
7. Có tránh HTML-encode plain text **ngay lúc lưu DB** chỉ để dùng lại ở mọi output không?
8. Nếu lưu sanitized HTML/derived markup, có schema/metadata nhận biết format và policy version không?

### HTML/DOM

9. Plain text có đi qua template autoescaping hoặc `textContent`/`createTextNode` không?
10. Quoted HTML attributes có được encode đúng, không sử dụng raw unquoted interpolation không?
11. `href`/`src` có áp URL scheme/host/origin policy **ngoài HTML escaping** không?
12. Có tránh inline event-handler attributes và dynamic script source từ raw input không?
13. Có nơi nào dùng `innerHTML`, `outerHTML`, `insertAdjacentHTML` hoặc raw HTML APIs với untrusted text không?
14. HTML autoescaping có đang bị tắt bởi `safe`, `th:utext`, `v-html`, `dangerouslySetInnerHTML`, `{@html}` hoặc bypass sanitizer APIs không?
15. Khi dùng DOM `setAttribute`, có kiểm tra semantics của attributes mang URL/JS/CSS không?
16. Dữ liệu qua `dataset` hoặc attributes khi đưa sang sink mới có được kiểm soát lại không?

### Nested contexts

17. Có tránh nhúng JSON/JS vào HTML script element nếu có thể dùng JSON API riêng không?
18. Nếu bắt buộc nhúng JSON, serializer có xử lý HTML parser delimiters như `<` và closing script sequence không?
19. Có tránh HTML-escape/URL-escape theo thứ tự tùy tiện khi URL nằm trong HTML attribute không?
20. URL query values có được encode như **components** bằng URL APIs, không encode toàn URL như một component không?
21. Có tránh dùng HTML escaping làm JavaScript/CSS/SQL/shell/LDAP escaping không?
22. Với CSS, có dùng enum/properties/`CSS.escape` đúng ngữ cảnh selector/value không?

### Rich HTML và transformations

23. Nội dung rich HTML có qua **parser-based sanitizer** với tag/attribute/URL policy rõ không?
24. Nếu nguồn là Markdown, có sanitize **HTML sau rendering** hoặc dùng một pipeline cuối đã kiểm chứng không?
25. Có transformations nào **sau sanitizer** tạo thêm HTML/URL markup mà chưa được kiểm tra không?
26. Có test malformed HTML, namespaces, entity representations và sanitizer version phù hợp không?
27. CSP và Trusted Types có được xem là **defense in depth**, không thay sanitizer/contextual encoding không?

### Dữ liệu, lỗi và vận hành

28. JSON API có dùng JSON serializer và MIME đúng, không HTML-encode JSON fields không?
29. SQL values có parameter binding, SQL identifiers có allowlist/query-builder policy không?
30. Process/shell calls có structured argv/command policy, không dựa vào HTML escaping không?
31. CSV writer, spreadsheet formula policy, email headers và logs có riêng cơ chế bảo vệ đúng sink không?
32. Error/log outputs có tránh lộ raw input/secrets và không bị CRLF/newline làm sai framing không?
33. Request size, Unicode byte/character length và parser resource quotas có áp theo data contract không?

### Kiểm thử

34. Unit tests có ký tự `&`, `<`, `>`, quote, apostrophe, slash, backslash, percent và Unicode không?
35. Có test **double encoding** để phát hiện entity hiển thị literal không?
36. Có test **double decoding** và “decode after validation” theo đúng router/gateway topology không?
37. Có test URL query parsing khi data chứa `&`/`=`/spaces và scheme/origin policy không?
38. Có test JSON nhúng trong `script` để HTML parser không thấy closing delimiter do input tạo không?
39. Browser integration tests có assert **DOM cuối và side effects**, không chỉ HTML source strings không?
40. Có test rich HTML/Markdown sau mọi transformations và khi nâng version sanitizer/renderer không?
41. Có test cùng một giá trị đi ra **HTML, JSON, CSV và log** không bị encode cho nhầm context không?
42. Có kiểm tra object/tenant authorization và business state thay vì kết luận “encoded rồi nên an toàn” không?
43. Khi thay parser/proxy/framework version, có chạy regression tests cho decoding order, charset và unsafe sinks không?

## 34. Cách tìm và sửa lỗi thứ tự encoding trong hệ thống

Khi phát hiện dữ liệu hiển thị sai hoặc một input có thể trở thành executable syntax, không sửa bằng việc **thêm escape không rõ context**. Hãy xây một bản đồ các biến đổi:

```text
Raw input
   ↓  [transport parser? URL/JSON/form]
Application value
   ↓  [normalize? validate? authorize?]
Stored/processed value
   ↓  [render/serialize? template/URL/JSON]
Output source
   ↓  [browser HTML/URL/JS parser]
DOM/runtime sink
```

### Quy trình chẩn đoán

1. **Lấy một giá trị kiểm thử không phá hoại** như `A&B <C> "D"`; ghi nhận representation ở từng boundary mà không log dữ liệu nhạy cảm.
2. Xác định input **thực sự được decode bao nhiêu lần** và parser nào sở hữu thao tác đó.
3. Xác định có bước normalization, sanitizer hoặc encoder nào làm thay **dữ liệu logic** trước khi lưu/so sánh không.
4. Chỉ ra **sink cuối** (HTML text, attribute, JavaScript, URL, CSS, JSON, SQL, shell...).
5. Ưu tiên **safe structured API**: text binding, URL API, JSON serializer, parameterized query, argv; tránh xây source strings.
6. Nếu buộc serialize nested contexts, chứng minh **thứ tự inner → outer**, policy cho từng parser và test HTML/DOM cuối.
7. Kiểm tra có **double encoding** khi cả service lẫn framework cùng encode không; sửa ở ranh giới representation chứ không tắt autoescaping bừa bãi.
8. Nếu một decoder chạy **sau validation/authorization**, thiết kế lại để dùng cùng canonical value, không thêm blacklist payload.
9. Với rich HTML, kiểm tra sanitizer có được chạy **sau các transformations tạo HTML cuối** và không bị bypass không.
10. Thêm regression test ở **đường thực**, bao gồm DB store, reverse proxy, template engine, browser, client-side rendering và side effects.

### Phân biệt lỗi hiển thị và lỗi thực thi

| Quan sát | Khả năng nguyên nhân | Kiểm tra trước |
| --- | --- | --- |
| UI hiện `&lt;b&gt;` thay vì `<b>` | Double encoding hoặc dữ liệu vốn là entity text | Data contract/DB value/template autoescape |
| UI tự tạo tag ngoài dự kiến | Raw HTML insertion/incorrect sanitization | DOM sink và HTML source |
| URL mất dấu `&` hoặc query đổi nghĩa | URL encoding/HTML attribute order sai | `URLSearchParams`/DOM `href` sau browser parse |
| JSON API trả `&amp;` thay cho `&` | HTML encoding trước JSON serializer | API data representation |
| Một query tìm không ra tên có `&` | HTML encoding trước SQL value binding | Value được truyền qua parameter |
| WAF pass nhưng backend chọn path khác | Double decoding/parser mismatch | Gateway/proxy/framework path parsing |
| Rich HTML sau sanitizer vẫn có unsafe element | Transform sau sanitizer hoặc sanitizer policy thiếu | Final HTML/DOM và sanitizer configuration |
| CSP chặn một script nhưng markup bị thay | Unsafe HTML sink dù có CSP | Contextual encoding/sanitizer và source of markup |

### Sửa theo nguyên nhân, không theo biểu hiện

Đừng thay **một lỗi encode sớm** bằng giải pháp decode muộn, vì nó có thể ảnh hưởng identity và trust boundary. Đừng thay **raw HTML injection** bằng regex blacklist một vài tags. Và đừng thay **URL scheme failure** bằng HTML escaping. Mỗi lỗi cần được sửa ở **component chịu trách nhiệm cho parser boundary** của nó.

## 35. Tổng kết

**Encoding order là thứ tự áp dụng những phép biến đổi có mục đích khác nhau để cùng một giá trị không bị đổi nghĩa khi đi qua nhiều parser.** Nếu encode quá sớm, dữ liệu có thể bị lưu sai hoặc encode hai lần. Nếu decode sau validation/authorization, ứng dụng có thể sử dụng một giá trị khác với giá trị đã được kiểm tra. Nếu encode sai context, input có thể trở thành HTML, JavaScript, CSS, URL hoặc cú pháp khác ngoài ý định.

Một pipeline đáng tin cậy cần:

1. **Parse/giải mã theo giao thức đúng một cách có chủ đích**, không tùy tiện decode thêm.
2. **Canonicalize theo data contract**, validate type/limits và kiểm tra quyền trên representation sẽ dùng thật.
3. **Giữ plain data ở dạng logic** trong database, service và JSON API; không HTML-encode sớm để “đề phòng”.
4. **Chọn safe sink cho context cuối**: template autoescape, DOM text APIs, URL APIs, JSON serializer, CSS property policy, parameterized SQL hoặc argv.
5. **Nếu có context lồng nhau**, đánh giá từng parser, áp transformations theo hướng **inner trước, outer sau** khi thật sự cần, và ưu tiên tái cấu trúc để bỏ executable string contexts.
6. **Nếu nội dung phải giữ markup**, dùng HTML parser/sanitizer và không phá đảm bảo bằng transformations thiếu kiểm soát sau đó.
7. **Kiểm thử DOM và side effects thực tế**, không chỉ so sánh một đoạn encoded source; duy trì regression tests khi đổi framework/proxy/parser.

**Ghi nhớ:** *Encoding không phải một trạng thái “đã làm sạch” gắn vĩnh viễn với chuỗi.* Nó là **phép biểu diễn theo đúng parser và output context tại một ranh giới cụ thể**. Dữ liệu có thể đi qua HTML, JSON, URL hay DOM nhiều lần; mỗi lần đổi ngữ cảnh cần xác định lại **ai parse dữ liệu, parse theo ngôn ngữ nào, và liệu giá trị còn được sử dụng đúng vai trò data hay không**.
