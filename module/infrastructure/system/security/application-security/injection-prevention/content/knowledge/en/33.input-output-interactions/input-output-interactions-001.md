# Validation không thay encoding

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **input validation** (kiểm dữ liệu có phù hợp hợp đồng nghiệp vụ) với **contextual output encoding** (biểu diễn dữ liệu sao cho không trở thành cú pháp ở nơi được đưa ra).
- Giải thích vì sao input đã được validate, có allowlist ký tự hoặc đã normalize vẫn có thể gây **HTML injection/XSS, URL injection, SQL/NoSQL injection, command/argument injection, LDAP/XPath injection, CSV formula injection** nếu được đưa vào sink bằng API không phù hợp.
- Nhận diện **source → transformation → sink → parser** và xác định ngữ cảnh chính xác: HTML text, HTML attribute, URL component, JavaScript literal, CSS, HTTP header, JSON body, SQL value/identifier, CLI argument và spreadsheet cell.
- Phân biệt **encoding**, **escaping**, **serialization**, **parameter binding**, **sanitization** và **authorization**; không coi chúng là tên khác nhau của một cơ chế duy nhất.
- Tránh **encode quá sớm**, **encode hai lần**, giải mã sau kiểm tra và tái sử dụng chuỗi “đã sạch” qua nhiều ngữ cảnh.
- Thiết kế output an toàn với DOM API (`textContent`, `setAttribute` có kiểm soát, `URL`), template autoescape, React, JSON serializer và prepared statements.
- Viết test chứng minh dữ liệu là **text tại sink**, không bị browser/DB/shell diễn giải như cấu trúc, đồng thời giữ chức năng của input hợp lệ.

Bài thuộc chương **Input và output relationship** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu các lỗi injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo từng ngữ cảnh. Bài này tập trung vào quan hệ giữa **điều kiện chấp nhận input** và **cách sử dụng/output của chính input đó**. `SPECIAL_NOTE` được truyền rỗng, không có điều kiện bổ sung.

## 1. Cùng một chuỗi có thể an toàn ở đây, nguy hiểm ở nơi khác

Một người dùng đặt tên sản phẩm:

~~~text
Áo thun "Classic" <Mùa hè>
~~~

Tên này có thể hoàn toàn hợp lệ về nghiệp vụ: có chữ Unicode, dấu ngoặc kép và dấu góc. Ứng dụng không cần cấm mọi dấu câu chỉ vì chuỗi đó có thể chạm tới HTML.

Nếu trang web làm như sau:

~~~js
// KHÔNG AN TOÀN: dữ liệu được ghép thành HTML source.
container.innerHTML = "<h2>" + productName + "</h2>";
~~~

thì browser có thể xem các ký tự đặc biệt là markup, không còn đơn thuần là tên sản phẩm.

Nếu dùng API text:

~~~js
const heading = document.createElement("h2");
heading.textContent = productName;
container.appendChild(heading);
~~~

browser nhận được một text node. Không cần thay đổi tên sản phẩm hoặc xóa toàn bộ các dấu đặc biệt.

**Ý chính:** Validation trả lời “tên sản phẩm có hợp lệ không?”, còn cách hiển thị trả lời “browser có được phép diễn giải tên đó thành HTML không?”. Hai câu hỏi khác nhau.

## 2. Định nghĩa input validation

**Input validation** là quá trình xác nhận một giá trị có đáp ứng **hợp đồng dữ liệu và nghiệp vụ** ở ranh giới đầu vào hoặc lúc dùng hay không.

Ví dụ trường `productName` có thể yêu cầu:

- Kiểu dữ liệu là string, không phải object/list.
- Không rỗng sau khi xử lý whitespace theo policy.
- Giới hạn độ dài tính theo ký tự hoặc byte UTF-8.
- Unicode hợp lệ, có quy tắc normalization rõ.
- Không chứa những control characters mà nghiệp vụ không hỗ trợ.
- Không trùng tên theo ràng buộc uniqueness nếu sản phẩm cần.
- Caller có quyền tạo/sửa sản phẩm này.

Validation có thể **reject**, **normalize có chủ đích** hoặc **chuyển thành kiểu dữ liệu mạnh hơn**. Nhưng nó không nên kết luận rằng chuỗi đã “an toàn cho mọi nơi”.

Ví dụ:

~~~js
function validateProductName(value) {
  if (typeof value !== "string") {
    throw new Error("Expected text");
  }

  const normalized = value.normalize("NFC").trim();

  if (normalized.length < 1 || normalized.length > 120 ||
      /[\u0000-\u001F\u007F]/u.test(normalized)) {
    throw new Error("Invalid product name");
  }

  return normalized;
}
~~~

Hàm này kiểm hợp đồng minh họa. **Nó không HTML-escape, URL-encode, SQL-escape hay cho phép gọi một lệnh shell an toàn**.

## 3. Định nghĩa contextual output encoding

**Contextual output encoding** là biểu diễn các ký tự đặc biệt của một giá trị sao cho khi giá trị được đặt vào **ngữ pháp đích**, parser hiểu nó là **dữ liệu**, không phải dấu phân cách hoặc cú pháp điều khiển.

Ví dụ với HTML text:

~~~text
Dữ liệu gốc:
  Áo <Classic> & Friends

Dữ liệu biểu diễn trong HTML source:
  Áo &lt;Classic&gt; &amp; Friends
~~~

Nhưng nếu chuỗi đi vào:

~~~text
HTML attribute value
URL query parameter
JavaScript string literal
CSS property value
SQL query parameter
OS process argv
CSV spreadsheet cell
~~~

thì **cơ chế phù hợp hoàn toàn có thể khác**. HTML entity encoding không tự bảo vệ SQL. URL percent encoding không tự bảo vệ HTML. JSON.stringify không phải một giải pháp đủ cho mọi vị trí trong trang HTML.

Trong nhiều trường hợp, cách tốt nhất không phải tự viết hàm escape mà là dùng một **typed API**: DOM text node, SQL parameter binding, URL builder, JSON serializer, HTTP header builder hoặc CSV writer.

## 4. Sơ đồ: validation và encoding ở hai ranh giới

~~~mermaid
flowchart TD
  S["Untrusted source: HTTP, DB, queue, partner, LLM"] --> P["Parse theo giao thức"]
  P --> V["Validate type, length, schema, domain"]
  V --> A["Authorize principal/resource/action"]
  A --> D["Giữ dữ liệu dưới dạng giá trị"]
  D --> X{"Dữ liệu đi đến sink nào?"}
  X -->|"DOM text"| H["textContent / HTML autoescape"]
  X -->|"URL"| U["URL builder + scheme/origin policy"]
  X -->|"SQL"| Q["Bound query parameters"]
  X -->|"JSON"| J["JSON serializer"]
  X -->|"CLI"| C["argv array + fixed executable/options"]
  X -->|"CSV"| F["CSV writer + spreadsheet-text policy"]
  X -->|"HTML-rich"| R["Trusted sanitizer + controlled rendering"]
  V -. "Không chứng minh safe cho mọi sink" .-> X
~~~

Điểm quan trọng là **mỗi lần một giá trị thay đổi ngữ cảnh**, hệ thống phải đánh giá lại cách nó được đưa vào parser mới. Một chuỗi đã được validate tại HTTP boundary có thể được lưu trong database, trả ra GraphQL, đưa vào React, xuất CSV và gửi trong HTTP header. Cùng một giá trị có **nhiều sink**.

## 5. Source, transformation, sink và parser

| Vai trò | Ví dụ | Câu hỏi bảo mật |
| --- | --- | --- |
| **Source** | Form, URL param, webhook, DB record, queue message | Ai kiểm soát bytes? |
| **Transform** | URL decode, Unicode normalize, trim, cast, concatenate | Giá trị có đổi semantics không? |
| **Validation** | String length, enum, schema, allowlist | Giá trị có đúng contract không? |
| **Authorization** | Principal, tenant, resource, action | Caller có quyền không? |
| **Sink** | `innerHTML`, SQL driver, `href`, process execution, CSV export | Dữ liệu được đưa vào API nào? |
| **Parser** | Browser HTML parser, SQL parser, shell, CSS parser, spreadsheet | Cú pháp nào có ý nghĩa đặc biệt? |
| **Protection** | DOM APIs, context encoder, parameter, sanitizer | Cách tách data/syntax phù hợp? |

**Không gắn nhãn “trusted” vĩnh viễn cho một giá trị** chỉ vì nó đã đi qua database, cache hoặc một bước validation. Giá trị do attacker nhập vẫn là dữ liệu attacker-controlled khi nó được đưa vào parser ở bước sau.

## 6. Vì sao “chỉ cho chữ và số” không phải chiến lược chung

Một regex như:

~~~js
/^[a-zA-Z0-9]+$/
~~~

có thể hợp lệ cho **opaque machine identifier** nhưng không phù hợp cho tên người dùng, họ tên quốc tế, địa chỉ, mô tả sản phẩm hoặc nội dung Markdown.

Vấn đề của cách cấm mọi ký tự đặc biệt:

- Phá dữ liệu hợp lệ và trải nghiệm người dùng.
- Không giải quyết quyền, SQL structure, URL scheme hay DOM API không an toàn.
- Dễ bị bỏ sót bởi Unicode normalization hoặc biến đổi downstream.
- Tạo cảm giác sai rằng dữ liệu đã được “làm sạch”.
- Một số sink chấp nhận cú pháp nguy hiểm **không cần dấu câu** (chẳng hạn một URL scheme hoặc một tên option hợp lệ theo API khác).
- Một ID chỉ gồm chữ/số vẫn có thể tham chiếu resource của tenant khác.

**Validation theo nghiệp vụ**, còn việc tách data khỏi syntax phải theo sink. Có thể dùng strict character allowlist khi business contract thực sự yêu cầu, nhưng đó không phải lý do bỏ output encoding.

## 7. Khi nào validation có thể rất chặt?

Một số trường chỉ có tập giá trị hữu hạn:

~~~json
{
  "sort": "PRICE_ASC",
  "pageSize": 20
}
~~~

Schema có thể yêu cầu:

~~~text
sort ∈ {PRICE_ASC, PRICE_DESC, NEWEST}
1 <= pageSize <= 100
~~~

Nếu code dùng enum `PRICE_ASC` để chọn **một SQL fragment cố định** do developer viết, allowlist đang giải quyết quyền lựa chọn **cấu trúc** SQL. Với `pageSize`, dùng typed integer và bound value.

~~~js
const SORT_SQL = Object.freeze({
  PRICE_ASC: "p.price_cents ASC",
  PRICE_DESC: "p.price_cents DESC",
  NEWEST: "p.created_at DESC"
});

function orderBy(sort) {
  if (!Object.hasOwn(SORT_SQL, sort)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[sort];
}
~~~

Trường hợp này validation/allowlist đóng vai trò quan trọng vì **SQL identifiers/keywords thường không được parameterize như value**. Nhưng không thể suy từ đó rằng một trường nội dung tự do có thể nối raw vào HTML hoặc SQL mà không cần cơ chế output/sink thích hợp.

## 8. HTML text context

Dữ liệu được đưa giữa hai HTML tags phải là **text**, không phải HTML source.

Sai:

~~~js
box.innerHTML = "<p>" + reviewText + "</p>";
~~~

Hướng đúng:

~~~js
const p = document.createElement("p");
p.textContent = reviewText;
box.appendChild(p);
~~~

Với server-side template, sử dụng **autoescape** của framework ở vị trí HTML text:

~~~html
<p>{{ reviewText }}</p>
~~~

Ví dụ trên chỉ an toàn khi template engine **thực sự bật HTML autoescaping** cho `{{ ... }}`. Không coi mọi engine/template syntax đều giống nhau. Một số engine có cú pháp raw/unescaped output; tránh dùng với untrusted data.

Nếu bắt buộc tự tạo HTML source, HTML text encoder phải escape tối thiểu các ký tự đặc biệt theo ngữ cảnh, như `&` và `<`; thường escape thêm `>` để dễ kiểm. Nhưng **DOM APIs/template autoescape** giảm bề mặt do tự viết encoder.

## 9. HTML attribute context khác HTML text context

Ví dụ tạo attribute bằng phép nối:

~~~js
// Không an toàn: string interpolation vào HTML source.
box.innerHTML =
  '<input value="' + inputValue + '">';
~~~

Ký tự `"` có thể kết thúc một quoted attribute. Nếu attribute không có quotes, whitespace và các dấu phân cách khác lại có ý nghĩa.

Hướng ưu tiên:

~~~js
const input = document.createElement("input");
input.type = "text";
input.value = inputValue;
box.appendChild(input);
~~~

Hoặc trong template autoescape **quoted attribute**:

~~~html
<input type="text" value="{{ inputValue }}">
~~~

Cần phân biệt:

- **Normal data attribute** như `title`, `aria-label`, `data-description`: DOM APIs/HTML attribute encoding phù hợp.
- **URL-bearing attribute** như `href`, `src`, `formaction`: còn phải kiểm URL scheme/origin.
- **Event-handler attribute** như `onclick`: là JavaScript source, **không dùng untrusted string**.
- **Style attribute**: đưa dữ liệu vào CSS grammar; cần typed/style APIs và allowlist.

**Attribute encoding không biến một giá trị `javascript:` thành URL an toàn**. Có thể không phá dấu quote nhưng vẫn có semantics nguy hiểm ở nơi browser điều hướng.

## 10. Đừng đặt untrusted input trong inline event handlers

Sai:

~~~html
<button onclick="showMessage('{{ message }}')">
  Open
</button>
~~~

Dù `message` được HTML-escape như một attribute, browser có thể **decode HTML entities** trước khi JavaScript engine phân tích nội dung inline handler. Đây là **ngữ cảnh lồng nhau** (HTML attribute → JavaScript source), dễ phá vỡ bằng cách dùng sai encoder hoặc decode ở tầng sau.

Dùng event listeners và data đi qua runtime:

~~~js
const button = document.querySelector("#openMessage");

button.addEventListener("click", () => {
  showMessage(message);
});
~~~

Lúc này `message` là JS string value, không phải source được biên dịch.

Tương tự, tránh:

- Xây `javascript:` URLs từ input.
- Gắn nội dung chưa tin vào `onerror`, `onload` hoặc các `on*` attributes.
- Dùng `eval`, `new Function` hoặc string-based timers cho user content.
- Ghi dữ liệu raw vào `<script>` bằng HTML interpolation.

**Không có lý do thực tế để dùng inline event handler làm nơi chứa text không tin cậy** khi event listener API có sẵn.

## 11. URL component encoding khác URL policy

Một tham số tìm kiếm:

~~~text
Báo cáo & thuế
~~~

Khi tạo URL query, không nối raw:

~~~js
// Sai: value có thể thay cấu trúc query string.
const href = "/search?q=" + rawSearch;
~~~

Dùng URL builder:

~~~js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", rawSearch);
link.href = url.pathname + url.search;
~~~

`URLSearchParams` serialize dữ liệu thành query parameter thay vì để `&` hoặc `=` trong giá trị biến thành ký hiệu ngăn cách.

Nhưng với một URL đầy đủ do client cung cấp:

~~~text
javascript:...
https://untrusted.example.test/path
~~~

**URL encoding không xác minh scheme, host, origin, redirect target hoặc SSRF policy**. Cần parse URL và kiểm allowlist theo use case: `https:`, trusted hosts, protocol restrictions, credentials, ports, redirects và IP ranges (với server-side fetch). Không dùng `encodeURIComponent` làm biện pháp duy nhất chống open redirect hoặc `javascript:` schemes.

## 12. JavaScript literal trong HTML: serialization có lớp HTML bao ngoài

Một anti-pattern:

~~~html
<script>
  const profileName = "{{ profileName }}";
</script>
~~~

HTML autoescape thường thiết kế cho **HTML text/attribute**, không mặc nhiên cho **JavaScript literal**. Ngay cả khi JSON-serialize một object, nếu đưa trực tiếp vào HTML `<script>` element thì HTML parser vẫn nhìn thấy **cú pháp kết thúc script element**; JS string grammar không kiểm soát hoàn toàn HTML parser.

Hướng thiết kế ưu tiên:

1. Không nhúng untrusted values vào inline scripts nếu có thể.
2. Chuyển dữ liệu qua HTTP JSON endpoint và `fetch()`/client state.
3. Nếu cần bootstrap data trong HTML, dùng **framework helper chuyên dụng** có cơ chế encode cho cả HTML/script embedding, ví dụ escape ký tự `<` thành Unicode escape để HTML parser không nhìn thấy script end tag.
4. Đặt CSP phù hợp để giảm tác động nếu xảy ra XSS; không dùng CSP để thay context encoding.
5. Không dùng `eval` hay `new Function` trên JSON response.

Ví dụ giao tiếp an toàn qua network:

~~~js
const response = await fetch("/api/profile", {
  credentials: "same-origin"
});

if (!response.ok) throw new Error("Profile request failed");

const profile = await response.json();
document.querySelector("#profileName").textContent =
  profile.displayName;
~~~

**JSON.parse/response.json biến bytes thành dữ liệu**; `textContent` giữ dữ liệu như text khi đi vào DOM. Hai bước cùng quan trọng.

## 13. JSON serialization: dữ liệu JSON và HTML embedding khác nhau

Khi API trả JSON riêng:

~~~js
app.get("/api/profile", (req, res) => {
  const data = {
    displayName: profile.displayName
  };

  res.type("application/json");
  res.json(data);
});
~~~

Framework JSON serializer sẽ escape dấu quote, backslash và control characters theo cú pháp JSON. Client dùng `response.json()` để parse dữ liệu. Nhưng hai điểm cần phân biệt:

- **JSON syntax safety** không đồng nghĩa với **HTML/DOM safety** sau khi parse. Gắn `data.displayName` vào `innerHTML` vẫn không an toàn.
- **JSON được nhúng trực tiếp trong HTML script element** không giống response `application/json`. Trình phân tích HTML vẫn có thể nhận diện dấu mở/đóng element trước khi JavaScript parser xử lý string.

Nếu cần bootstrapping JSON trong HTML, hãy dùng công cụ framework đã được thiết kế để serialize đúng cho **script HTML context** và có tests. Tránh tự nối:

~~~js
// KHÔNG AN TOÀN nếu object chứa text không tin cậy.
const html = "<script>window.DATA = " +
  JSON.stringify(data) + "</script>";
~~~

Đừng cho rằng `JSON.stringify` đủ để bảo vệ mọi cách nhúng JSON trong HTML source. Với response API riêng, đặt `Content-Type` chuẩn và không cố chuyển JSON response thành executable JavaScript.

## 14. CSS context không được xử lý bằng HTML encoder

Giá trị CSS có các ngữ nghĩa riêng, chẳng hạn URL functions, identifiers, strings, declarations và selectors. Một đoạn:

~~~js
// Không nên xây style source từ một chuỗi tùy ý.
element.setAttribute("style", rawStyle);
~~~

cho phép caller điều khiển nhiều CSS declarations, có thể làm lộ/sai giao diện, tạo overlay hoặc ảnh hưởng các URL-bearing CSS values tùy tình huống.

Nếu nghiệp vụ chỉ cần màu từ một tập có hạn:

~~~js
const THEMES = Object.freeze({
  light: "theme-light",
  dark: "theme-dark",
  contrast: "theme-contrast"
});

function setTheme(element, themeKey) {
  if (!Object.hasOwn(THEMES, themeKey)) {
    throw new Error("Unsupported theme");
  }

  element.className = THEMES[themeKey];
}
~~~

Với giá trị kiểu dữ liệu đã xác định, dùng DOM/CSSOM API:

~~~js
function setProgress(element, percentage) {
  if (!Number.isFinite(percentage) ||
      percentage < 0 || percentage > 100) {
    throw new Error("Invalid percentage");
  }

  element.style.width = percentage + "%";
}
~~~

`CSS.escape()` được thiết kế cho **CSS identifiers** như tên selector, không phải là universal sanitizer cho arbitrary declarations, URLs hoặc `style` strings. **HTML escaping không thay CSS policy**.

## 15. React/JSX: text rendering an toàn không đồng nghĩa mọi prop an toàn

React thường escape text interpolations:

~~~jsx
function Review({review}) {
  return <p>{review.text}</p>;
}
~~~

Dữ liệu xuất hiện dưới dạng text; không trở thành HTML source. Nhưng:

~~~jsx
function ReviewHtml({review}) {
  return (
    <div
      dangerouslySetInnerHTML={{__html: review.html}}
    />
  );
}
~~~

đã chuyển sang một sink nhận HTML source. Nếu nội dung là rich HTML do người dùng cung cấp, cần sanitizer HTML uy tín và policy đúng use case. **Input validation `typeof html === "string"` không giúp gì ở sink này**.

Các props cũng khác nhau:

- `{value}` trong một text node: rendering engine xử lý như text.
- `href={url}`: cần kiểm URL scheme/target phù hợp.
- `style={{width: numericWidth}}`: typed properties thích hợp hơn string style source.
- `onClick={handler}`: handler là function do code sở hữu, không phải raw code string.
- `dangerouslySetInnerHTML`: yêu cầu chính sách rich content.
- Third-party components: xem chúng có dùng raw DOM HTML sinks bên trong không.

**Framework autoescaping là lớp phòng vệ theo context nó kiểm soát**, không cho phép bỏ mọi validation, URL policy và component review.

## 16. Template engines: autoescape cần có thật và đúng context

Ví dụ Jinja2 với HTML autoescaping được cấu hình:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True
    )
)

template = env.from_string(
    "<p>{{ description }}</p>"
)

html = template.render(
    description='Áo "Classic" <2026>'
)
~~~

Ở đây template engine encode dữ liệu cho **HTML text context**. Nhưng lưu ý:

- Có template engines hoặc file types **không tự bật autoescape**.
- `safe`, `raw`, triple braces hoặc cơ chế tương tự có thể bỏ escape.
- URL-bearing attributes vẫn phải validate URL scheme/origin.
- Inline JavaScript/CSS có ngữ cảnh khác HTML text.
- Tạo HTML bằng phép nối bên ngoài engine có thể bypass autoescape.
- Server-side templating không làm dữ liệu an toàn nếu client JS sau đó dùng `innerHTML` trên một giá trị khác.

**Template source phải do code tin cậy quản lý; user-provided content đi vào template data.** Nếu user kiểm soát template source, đó có thể là **server-side template injection (SSTI)**, không được giải quyết chỉ bằng autoescaping output.

## 17. Escaping và sanitization cho rich HTML khác nhau

Nếu sản phẩm cần người dùng soạn văn bản có link, danh sách, in đậm, dùng `<strong>` hoặc `<a>`:

- **HTML encoding toàn bộ** sẽ làm markup xuất hiện như chữ, phù hợp text-only UI nhưng không đáp ứng rich text.
- **HTML sanitization** phân tích markup, chỉ giữ cấu trúc/attributes/URL schemes được phép và loại những thành phần nguy hiểm.
- **Validation** có thể giới hạn kích thước, MIME, loại nội dung, số nodes, nesting và policy nghiệp vụ.

Một workflow:

~~~text
Untrusted rich text / Markdown
       ↓
Parse sang cấu trúc tài liệu bằng library tin cậy
       ↓
Sanitize rendered HTML theo allowlist tags/attributes/URLs
       ↓
Render qua sink được quản lý
       ↓
CSP/Trusted Types như defense in depth khi phù hợp
~~~

Đặc biệt với Markdown:

1. Raw Markdown **không phải HTML an toàn**.
2. Markdown renderer có thể tạo anchor tags, images và raw HTML tùy configuration.
3. Sanitization thường cần thực hiện trên **HTML output sau render**, theo thư viện/version, và tránh có bước chuyển đổi không an toàn sau sanitizer.
4. Không dùng regex thay HTML parser/sanitizer chuyên dụng.
5. Không đánh dấu user HTML là “safe” vì nó đã đi qua validator ký tự.

Nếu chỉ cần text, **không nhận HTML** là lựa chọn đơn giản hơn.

## 18. SQL: dùng parameter binding, không cố áp HTML encoding

Một tên sản phẩm hợp lệ có thể chứa dấu nháy đơn:

~~~text
O'Reilly guide
~~~

Nếu tạo query bằng phép nối:

~~~python
# KHÔNG AN TOÀN: giá trị trở thành SQL source.
sql = "SELECT id FROM products WHERE title = '" + title + "'"
cursor.execute(sql)
~~~

HTML escape không phải SQL escape. Ví dụ biểu diễn `&apos;` chỉ thay cách browser HTML hiểu dữ liệu; database không có nghĩa vụ diễn giải thực thể HTML theo ý định ứng dụng.

Hướng đúng với DB-API driver hỗ trợ placeholders:

~~~python
cursor.execute(
    "SELECT id FROM products WHERE title = %s",
    (title,)
)
~~~

Placeholder syntax thay đổi giữa drivers; dùng syntax đúng của driver đang chạy. Parameter binding giữ `title` là **value**, không phải SQL expression.

Các điểm quan trọng:

- Không build SQL string từ raw input rồi “sanitize” bằng replace dấu nháy.
- Không URL-encode/HTML-escape input trước khi bind SQL.
- Không encode một lần rồi lưu chuỗi mã hóa thay cho giá trị gốc nếu business không yêu cầu.
- Với table/column names/`ORDER BY`, parameter placeholders thường không thay SQL identifiers. Dùng mapping/allowlist identifiers và query builder API phù hợp.
- Prepared statements **không thay authorization**: cần tenant/owner/resource conditions riêng.

## 19. SQL identifier/ORDER BY là cấu trúc, không phải value

API cho phép chọn sort order:

~~~json
{
  "sort": "NEWEST"
}
~~~

Không dùng:

~~~js
// Sai: sort field do client kiểm soát đi vào SQL source.
const sql = "SELECT id, title FROM products ORDER BY " +
  req.body.sort;
~~~

Dùng một registry:

~~~js
const SORT = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  PRICE_ASC: "price_cents ASC, id ASC",
  PRICE_DESC: "price_cents DESC, id DESC"
});

function sqlOrderBy(sortKey) {
  if (!Object.hasOwn(SORT, sortKey)) {
    throw new Error("Unsupported sort");
  }
  return SORT[sortKey];
}

async function listProducts(db, tenantId, sortKey) {
  const sql =
    "SELECT id, title, price_cents FROM products " +
    "WHERE tenant_id = $1 ORDER BY " +
    sqlOrderBy(sortKey);

  return (await db.query(sql, [tenantId])).rows;
}
~~~

Trong code này, interpolation chỉ chèn **literal SQL fragment từ developer**, không phải raw user bytes. `tenantId` là bound value và phải đến từ trusted authorization context. Đây là trường hợp **input allowlist quyết định một lựa chọn cú pháp có giới hạn**.

**Không dùng một hàm tên `escape()` chung cho cả SQL values và identifiers**; cần API phù hợp semantics từng vị trí.

## 20. NoSQL: JSON hợp lệ vẫn có thể chứa operators

Một parser JSON có thể đọc dữ liệu:

~~~json
{
  "status": "ACTIVE"
}
~~~

nhưng điều đó không chứng minh một object bất kỳ đủ an toàn để đưa thẳng vào MongoDB query hoặc search DSL.

Không nên:

~~~js
// SAI: client quyết định cả query shape/operators.
const results = await collection.find(req.body.filter).toArray();
~~~

Thay bằng typed filter và structured query do code tạo:

~~~js
function buildSafeFilter(input, principal) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid filter");
  }

  const filter = {tenantId: principal.tenantId};

  if (input.status !== undefined) {
    if (!["ACTIVE", "ARCHIVED"].includes(input.status)) {
      throw new Error("Unsupported status");
    }
    filter.status = input.status;
  }

  if (input.minPrice !== undefined) {
    if (!Number.isSafeInteger(input.minPrice) ||
        input.minPrice < 0) {
      throw new Error("Invalid price");
    }
    filter.priceCents = {$gte: input.minPrice};
  }

  return filter;
}
~~~

Ở đây `$gte` là operator **do code định nghĩa**, còn `minPrice` là typed data. Không spread raw input vào filter; thêm kiểm quyền trên fields/operator và tối đa số bản ghi có thể đọc.

**JSON parser là parser dữ liệu**, nhưng khi object JSON được dùng như query document cho database, nó đi qua **ngữ pháp mới** cần allowlist riêng.

## 21. OS command: URL/HTML escaping không thay argv API

Một tên file có dấu cách là hợp lệ:

~~~text
Báo cáo cuối năm.pdf
~~~

Sai:

~~~python
import os

# KHÔNG AN TOÀN: filename trở thành shell source.
os.system("file-tool " + user_filename)
~~~

Đúng hướng:

~~~python
import subprocess

# storage_path do server sinh, không phải raw client filename.
subprocess.run(
    ["file-tool", "--", str(storage_path)],
    shell=False,
    check=True,
    timeout=30
)
~~~

`subprocess.run` với argument list và `shell=False` tránh việc đưa toàn bộ string qua shell parser; tuy nhiên:

- `--` chỉ có ý nghĩa với công cụ có hỗ trợ end-of-options.
- Nếu `filename` bắt đầu bằng `-`, có thể còn **argument/option injection** nếu tool không có boundary.
- Không cho client chọn executable, flags hoặc subcommand.
- `storage_path` phải được server kiểm soát, tránh path traversal/symlink.
- Process permissions, resource limits và content parser security vẫn cần.

**Không có thứ gọi là “HTML escape rồi chạy shell là an toàn”**: hai ngữ pháp hoàn toàn khác.

## 22. LDAP/XPath: escape theo ngữ pháp đích và ưu tiên typed APIs

Đối với LDAP filters, các ký tự có ý nghĩa đặc biệt trong filter grammar như `*`, `(`, `)`, `\` và NUL cần được biểu diễn đúng theo quy tắc filter escaping, nếu dữ liệu được đưa vào filter string.

Ví dụ ý tưởng:

~~~text
Trusted filter template:
  (&(objectClass=person)(uid=<value>))

Untrusted value:
  chuỗi username từ API

Protection:
  dùng LDAP filter-escaping library / structured API
  không tự nối raw uid vào filter
~~~

Phân biệt **LDAP filter escaping** với **DN escaping**: chúng là hai ngữ pháp khác nhau; một hàm không thay được hàm kia.

Với XPath/XQuery, ưu tiên APIs hỗ trợ **variable binding** hoặc cách xây biểu thức cấu trúc; không nối raw string vào predicate XPath:

~~~python
# KHÔNG AN TOÀN: string interpolation vào XPath expression.
expr = "//user[name='" + username + "']"
~~~

Cần lựa chọn API an toàn phù hợp XML/XPath library và version. HTML entity encoding của `username` không phải một biện pháp tổng quát bảo vệ XPath expression.

**Validation đúng schema (ví dụ username là string dài tối đa 64)** vẫn không có nghĩa tự do chèn nó vào grammar LDAP/XPath.

## 23. HTTP header: cần serializer và policy riêng

Một filename gợi ý tải xuống:

~~~text
Báo cáo "Mùa hè".pdf
~~~

Nếu nối raw vào HTTP header source:

~~~js
// KHÔNG NÊN: raw value đi vào HTTP header parameter grammar.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + displayName + '"'
);
~~~

Quotes, CR/LF và Unicode có cách serialize riêng; nhiều runtime hiện đại từ chối CR/LF trong header nhưng điều đó **không thay việc dựng `Content-Disposition` đúng chuẩn**.

Hướng đúng:

- Validate display filename như metadata; không dùng nó làm filesystem path.
- Dùng framework download helper/header builder, hỗ trợ filename/filename* khi cần.
- Không tự serialize nguyên error message hoặc user strings vào header name/value.
- Không để attacker chọn header name hoặc HTTP status line từ dữ liệu ngoài.
- Với redirect header `Location`, ngoài URL serialization còn phải kiểm redirect target/origin policy.

**HTML attribute encoding, URL percent encoding và HTTP header serialization không thể dùng thay nhau**.

## 24. CSV writer khác spreadsheet formula safety

Một tên sản phẩm có thể chứa dấu phẩy, quote hoặc newline:

~~~text
Bàn, ghế "Nội thất"
~~~

Khi xuất CSV, cần CSV writer để bảo vệ **ranh giới cột/hàng**. Không nối:

~~~js
const csvLine = item.id + "," + item.name;
~~~

Một CSV writer sẽ quote/escape theo quy tắc CSV. Nhưng nếu người dùng mở file bằng Excel, LibreOffice hoặc công cụ spreadsheet, một ô bắt đầu bằng các ký tự được hiểu như formula (ví dụ `=`, `+`, `-`, `@`) có thể bị diễn giải thay vì hiển thị text.

Hai lớp khác nhau:

1. **CSV serialization:** bảo toàn field boundaries.
2. **Spreadsheet formula policy:** bảo đảm field nguồn không đáng tin được import như text nếu đó là nhu cầu bảo mật.

Cách xử lý formula khác nhau theo importer, encoding, CSV import settings và phiên bản; không chỉ dựa vào thêm dấu quote CSV. Với file XLSX, có thể đặt **cell type là text** qua library; với CSV, cần chính sách/text escaping được kiểm thử trên phần mềm đích.

**Validation của tên sản phẩm không tự thay CSV quoting hoặc spreadsheet formula prevention**.

## 25. Một dữ liệu đi qua nhiều sink trong cùng chức năng

Xét trường `reportTitle`:

~~~text
Title: Báo cáo "Q4" & Operations
~~~

Nó có thể được dùng ở nhiều nơi:

| Bước | Sink | Phòng vệ tương ứng |
| --- | --- | --- |
| API POST | JSON parser / schema | Parse + validate type/length |
| Database | SQL INSERT value | Parameter binding |
| API GET | JSON response | JSON serializer, content type |
| Web UI | HTML text node | `textContent`/template autoescape |
| Download | `Content-Disposition` filename | Header builder + filename policy |
| Notification | Email HTML | Template autoescape đúng context |
| Export | CSV field | CSV writer + formula policy |
| CLI report builder | Process argv | Fixed executable, argv array, option boundary |
| Search URL | URL query param | `URLSearchParams` |
| Audit log | Structured event | Safe field list/redaction |

**Không có một lần “sanitize ở ingress” nào thay được tất cả các API của bảng trên.** Hãy giữ dữ liệu dưới dạng value gần với ý nghĩa ban đầu, rồi chuyển đổi theo sink tại điểm sử dụng.

## 26. Encode quá sớm có thể phá dữ liệu và che lỗi thiết kế

Một anti-pattern là HTML encode dữ liệu **trước khi lưu vào database**:

~~~text
Input:
  Áo <Classic> & Co.

Stored:
  Áo &lt;Classic&gt; &amp; Co.
~~~

Hệ quả:

- API JSON trả về dữ liệu đã HTML-encoded, dù JSON không cần biểu diễn đó.
- Mobile app hiển thị chuỗi `&lt;` thay vì tên đúng.
- Một template autoescape **mã hóa lần nữa** và hiện `&amp;lt;`.
- Khi cần search/sort, dữ liệu trong DB không còn là giá trị business gốc.
- Developer có thể tìm cách `decode` để khắc phục hiển thị, tạo bước biến đổi nguy hiểm trước một sink khác.
- Tên được encode cho HTML không thể tái sử dụng như SQL value, URL path hay CSV cell an toàn.

Thiết kế tốt:

~~~text
Input validation
    ↓
Store canonical business value
    ↓
Read as typed data
    ↓
Output encoding/serialization theo sink hiện tại
~~~

Một số hệ thống đặc thù có thể cố ý lưu dữ liệu ở representation đã chuyển đổi, nhưng phải định nghĩa **kiểu dữ liệu và contract rõ**, không gọi chung là “sanitized string”. Không lưu HTML entities chỉ để chống XSS khi có thể giữ text và render an toàn.

## 27. Double encoding và hiển thị ký tự thực thể

Ví dụ:

~~~text
Dữ liệu gốc:
  <img>

HTML encoding một lần:
  &lt;img&gt;

Encoding thêm lần nữa:
  &amp;lt;img&amp;gt;
~~~

Nếu người dùng mong nhìn `<img>` như một chuỗi chữ, encode một lần khi tạo HTML source là phù hợp; encode hai lần khiến UI hiện `&lt;img&gt;` thay vì chữ `<img>`.

Ngược lại, nếu developer cố “sửa” double encoding bằng cách decode HTML entities rồi dùng `innerHTML`, dữ liệu có thể lại trở thành markup.

Nguyên tắc:

1. Xác định value đang là **raw business text** hay **encoded representation**.
2. Tránh trộn hai loại trong cùng field.
3. Để template/DOM API encode **một lần tại sink đúng**.
4. Nếu rich HTML đã sanitized, giữ nó trong kiểu/trust boundary riêng với text thông thường.
5. Test round-trip cho `&`, `<`, `>`, quotes, Unicode, dấu `+`, `%` và entities.
6. Không sử dụng “decode cho đẹp” trước HTML/JS sinks mà không xem lại trust boundary.

**Double encoding thường là dấu hiệu encoding đặt sai lớp**, không phải tín hiệu cho phép bỏ encoder.

## 28. Canonicalization và thứ tự các bước rất quan trọng

Cùng một giá trị có thể có các representation khác nhau:

~~~text
Đường dẫn tương đối:
  ../report.txt

URL-encoded:
  %2e%2e%2freport.txt

Double-encoded:
  %252e%252e%252freport.txt
~~~

Nếu hệ thống kiểm một representation nhưng downstream lại decode thêm lần nữa, những điều kiện về path hoặc URL có thể không còn đúng.

Ví dụ luồng yếu:

~~~text
Raw request
    ↓
String blacklist kiểm "../"
    ↓
URL decode lần 1
    ↓
Decode thêm ở router/worker
    ↓
File path được sử dụng
~~~

Không sửa bằng cách “decode mọi thứ cho đến khi không còn dấu `%`”: giải mã nhiều lần không có hợp đồng rõ có thể phá dữ liệu hợp lệ và tạo khác biệt giữa các lớp.

Đúng hướng:

- Parse theo **giao thức thực tế**, xác định bước decode ở router/framework.
- Validate **giá trị canonical được sử dụng** theo đúng contract.
- Không dùng raw URL path làm filesystem path; dùng server-generated file IDs.
- Không có transform không được kiểm sau validation trước sink.
- Với output, serialize qua URL builder/path APIs/typed sinks phù hợp, không nối chuỗi.
- Test nhiều layers: gateway, router, service, worker và OS.

**Input normalization không phải output encoding**; chúng giải quyết hai vấn đề khác nhau.

## 29. Unicode normalization không biến mọi chuỗi thành safe

Unicode có thể có:

- Một ký tự được tạo bằng code point dựng sẵn hoặc chữ + combining mark.
- Confusable characters trông giống nhau nhưng có bytes khác nhau.
- Bidi/RTL controls làm tên hiển thị khác thứ tự thực.
- Zero-width marks hoặc control characters gây khó debug.
- Case folding khác nhau giữa ngôn ngữ và filesystem.

Validation có thể chọn NFC, giới hạn độ dài, từ chối control chars hoặc một số format chars theo nghiệp vụ. Ví dụ:

~~~js
const normalizedName = rawName.normalize("NFC");
~~~

Nhưng một chuỗi Unicode hợp lệ vẫn phải được HTML-escaped nếu đi vào HTML source, SQL-bound nếu dùng làm DB value và URL-encoded nếu đi vào URL component.

Đừng biến `normalize("NFC")` thành security guarantee. Đặc biệt với user IDs, usernames, filesystem names hoặc case-insensitive identifiers, **identity/authorization** không nên dựa vào một so sánh hiển thị mơ hồ.

## 30. Stored XSS: input từng được validate vẫn nguy hiểm khi output đổi

Một luồng:

~~~text
User gửi tên bình luận
     ↓
Backend kiểm độ dài, lưu vào DB
     ↓
Admin dashboard đọc dữ liệu từ DB
     ↓
Admin UI đưa text vào innerHTML
     ↓
Browser diễn giải nó như markup
~~~

Nếu giao diện người dùng ban đầu dùng `textContent` nhưng dashboard admin dùng `innerHTML`, cùng dữ liệu có thể an toàn ở đường đầu và nguy hiểm ở đường sau. Đây là tính chất của **stored/second-order injection**.

Không coi **database** là vùng tin cậy:

- DB có thể chứa dữ liệu do user nhập.
- Webhook hoặc partner data vẫn là untrusted.
- Queue/async worker không đổi bản chất trust của value.
- AI-generated descriptions cũng cần được xem như text từ nguồn ngoài khi đi vào parser.
- Nhân viên admin có thể có quyền cao hơn nên tác động XSS trong admin UI có thể lớn.

Giải pháp: inventory các **output sinks**, không chỉ các ingress validations. Test mọi nơi mà value được render hoặc exported.

## 31. Reflected XSS và DOM XSS: cùng nguyên tắc, khác đường đi

**Reflected XSS** có thể xảy ra khi server đưa request input vào HTML response như markup.

**DOM-based XSS** có thể xảy ra khi browser đọc một nguồn như `location.search`, `location.hash`, `postMessage`, API response rồi chuyển value sang `innerHTML` hoặc executable sink.

Ví dụ sai:

~~~js
const params = new URLSearchParams(location.search);
const value = params.get("message") ?? "";

document.querySelector("#message").innerHTML = value;
~~~

Hướng phù hợp:

~~~js
document.querySelector("#message").textContent = value;
~~~

Ngay cả khi server đã validate query params, một client-side script có thể dùng `location.hash` hoặc `postMessage` mà server không bao giờ thấy. Cần đánh giá **browser source và DOM sink thực**.

Nếu dùng `postMessage`, còn phải xác minh `event.origin`, `event.source`/protocol, schema và authorization riêng; **textContent chỉ giải quyết HTML interpretation** chứ không xác minh quyền gửi message.

## 32. CSP và Trusted Types là defense in depth

**Content Security Policy (CSP)** có thể giới hạn một số nguồn script/style và giảm tác động khi HTML injection xuất hiện. **Trusted Types** (khi browser hỗ trợ) có thể giúp kiểm soát một số DOM sinks cần HTML/script-like values.

Chúng không thay:

- Input schema validation.
- Contextual output encoding/safe DOM APIs.
- HTML sanitization cho rich content.
- URL scheme/origin validation.
- Authorization và safe backend queries.

Ví dụ mục tiêu kiến trúc:

~~~text
Untrusted text → textContent
Rich HTML → policy sanitizer → trusted HTML sink (nếu cần)
CSP → hạn chế khả năng thực thi script ngoài dự kiến
~~~

Không bật Trusted Types rồi lập chính sách “cho mọi giá trị đi qua một wrapper `createHTML` không sanitize”; như vậy chỉ chuyển lỗi vào một hàm khác. Không dựa vào CSP để sửa một API đang chủ động dùng `innerHTML` trên user text.

## 33. Trust boundaries của API và frontend

Một API JSON có thể validate input tốt và trả:

~~~json
{
  "title": "Báo cáo <2026>",
  "downloadUrl": "https://files.example.test/r/123"
}
~~~

Frontend cần xử lý từng field:

~~~js
const title = document.createElement("h1");
title.textContent = data.title;
~~~

Với URL:

~~~js
function allowedDownloadUrl(raw) {
  const url = new URL(raw, "https://app.example.test");
  const allowedOrigins = new Set([
    "https://files.example.test"
  ]);

  if (url.protocol !== "https:" ||
      !allowedOrigins.has(url.origin) ||
      url.username || url.password) {
    throw new Error("Untrusted download URL");
  }

  return url.href;
}

link.href = allowedDownloadUrl(data.downloadUrl);
~~~

Đây là policy **cho download link cụ thể**, không phải hàm URL sanitizer toàn cầu. Một API nội bộ trả URL vẫn có thể bị database poisoning hoặc upstream compromise. Và URL được phép về origin vẫn cần quyền truy cập tới file, kiểm redirect/expiry khi liên quan.

## 34. Encoding có thể làm mất nghĩa nếu dùng sai sink

Ví dụ:

~~~text
Original search term: a+b
URL query encoding:   a%2Bb
HTML source:          a+b
SQL parameter:        "a+b" (bound value)
~~~

Nếu đưa `a%2Bb` trực tiếp vào DB để tìm literal `a+b` thì kết quả có thể sai. Nếu HTML-escape dữ liệu rồi gửi cho CLI, công cụ sẽ nhận chuỗi khác mong đợi.

Với các ngữ cảnh:

- HTML: encode **khi tạo HTML source**.
- URL: encode **URL component** khi serialize URL.
- JSON: serialize khi tạo response JSON.
- SQL: **bind value** thay vì tạo SQL source từ value.
- Shell: **argv array** thay vì tự escape một command string.
- CSV: **CSV writer** và spreadsheet cell policy nếu cần.
- Rich HTML: **sanitize cấu trúc markup** thay vì encode toàn bộ nếu muốn giữ tags.

Đây là lý do không nên đặt tên một hàm chung `sanitizeInput(value)` và tuyên bố output của nó an toàn cho mọi parser.

## 35. Logging là một output sink cần xử lý riêng

Một giá trị đã validate để làm tên sản phẩm có thể chứa newline hoặc text gây nhiễu log nếu được gắn trực tiếp vào log line:

~~~js
// Không nên xây log records bằng raw string concatenation.
logger.info("Product created: " + productName);
~~~

Hướng:

~~~js
logger.info({
  event: "product.created",
  productId: trustedProductId,
  actorId: trustedActorId
});
~~~

Nếu cần ghi product name:

- Chỉ lưu khi có căn cứ vận hành và phân loại dữ liệu.
- Sử dụng structured logging/serializer; giới hạn độ dài.
- Không log raw secrets, tokens hoặc dữ liệu cá nhân ngoài chính sách.
- Khi đưa logs sang HTML dashboard, CSV hoặc alert emails, lại dùng **contextual output handling** cho sink mới.
- Tránh kết luận `JSON.stringify()` sẽ giải quyết mọi log injection nếu pipeline sau có cách render không an toàn.

**Logging không phải vùng “sạch” chỉ vì được tạo ở backend**.

## 36. Những thuộc tính không được dùng làm authority

Một input có thể hợp lệ theo kiểu dữ liệu:

~~~json
{
  "ownerId": "user_B",
  "role": "admin",
  "tenantId": "tenant_B",
  "displayName": "Báo cáo"
}
~~~

Nếu backend dùng `ownerId` hoặc `role` trực tiếp để phân quyền, có thể là **mass assignment/BOLA** dù mọi string đã được HTML-escaped.

Điều cần làm:

- Cho request schema chỉ nhận fields người dùng được quyền chỉnh.
- Lấy owner/tenant/role từ trusted authentication/authorization context.
- Kiểm quyền trên resource và action.
- Chỉ tạo/update fields đã được review.
- Dùng parameter binding ở DB.
- Encode khi trả `displayName` ra HTML/CSV/header.

**Encoding không sửa authorization**, tương tự validation không thay encoding. Security là tổng hợp các bất biến độc lập.

## 37. Quy trình review source-to-sink

Khi xem code có sử dụng một giá trị không tin cậy, lần lượt trả lời:

1. **Nguồn là gì?** Form, URL, JSON, DB, queue, partner API, AI output hay local file?
2. **Ai kiểm soát giá trị?** Anonymous user, authenticated tenant, trusted service hay admin?
3. **Đã parse/decode theo giao thức chưa?** Có thêm transform về sau không?
4. **Business contract là gì?** String, enum, number, URL, file ID, HTML-rich content?
5. **Validation đã đúng schema chưa?** Type, length, range, allowed shape, Unicode?
6. **Có kiểm quyền không?** Principal, tenant, resource và action.
7. **Sink cuối cùng là API nào?** `textContent`, `innerHTML`, `href`, SQL driver, shell, log, CSV, header?
8. **Parser nào sẽ diễn giải bytes?** HTML, JS, CSS, URL, SQL, NoSQL, shell, spreadsheet?
9. **Data và syntax được tách thế nào?** Safe DOM API, template autoescape, bound params, argv, typed builders?
10. **Có ngữ cảnh lồng nhau không?** HTML attribute chứa URL, HTML script chứa JSON, CSS value chứa URL?
11. **Dữ liệu có được tái sử dụng ở sink khác?** API → UI → export → email?
12. **Có defense in depth phù hợp không?** CSP, Trusted Types, content type, rate limits, least privilege?
13. **Test có đánh vào output thật không?** Browser DOM, HTML response, SQL execution, CSV spreadsheet, headers?
14. **Có lỗi double encoding hoặc biến dạng dữ liệu hợp lệ không?** Unicode, dấu câu và `&` vẫn hiển thị đúng?

Một review chỉ đọc validator ở controller mà không xem output sink **chưa chứng minh chức năng an toàn trước injection**.

## 38. Bảng chọn phòng vệ theo sink

| Sink thực | Kiểu dữ liệu | Cách xử lý khuyến nghị | Không được coi là đủ |
| --- | --- | --- | --- |
| HTML text | Text | `textContent`, autoescape | Regex validation |
| Quoted HTML attribute | Attribute text | DOM property/autoescape attribute | HTML text escape ở mọi trường hợp |
| `href`/`src` | URL | URL parser + scheme/origin policy + URL builder | `encodeURIComponent` trên full URL |
| Inline event handler | JavaScript source | Không dùng; `addEventListener` | HTML attribute escape |
| Inline `<script>` | JS/HTML nested | Tránh; specialized safe bootstrap/JSON endpoint | JSON.stringify đơn thuần |
| CSS declaration | Style value | Typed CSSOM/style props + allowlists | HTML escape hoặc `CSS.escape` tổng quát |
| Rich HTML | Markup | HTML sanitizer phù hợp policy + safe sink | String type check |
| JSON response | JSON data | Framework JSON serializer | HTML escape raw payload |
| SQL value | DB data | Prepared statement/bound parameter | HTML/URL encoding |
| SQL identifier/sort | Query structure | Explicit enum-to-literal mapping | Value bind placeholder ở vị trí identifier |
| NoSQL query | Query document | Structured schema/operators do code tạo | Raw JSON.parse |
| OS process | argv | Fixed executable + arguments array + option boundary | Shell string concatenation |
| LDAP filter | Filter expression | LDAP filter escaping/library | DN escape hoặc HTML escape |
| XPath | Expression | Variable binding/typed query API | Nối raw predicate |
| HTTP header | Header value/parameter | Framework builder và validation | HTML encoding |
| CSV export | Delimited text | CSV serializer + spreadsheet formula policy | CSV quote đơn thuần |
| Logs | Event data | Structured minimal logging + masking | Log raw error/input |
| File path | Filesystem resource | Server-generated path + safe file APIs | URL encoding raw filename |

**Không có cột nào ghi “đã validate input là đủ”**, vì validation trả lời một câu hỏi khác với cách parser đích diễn giải dữ liệu.

## 39. Unit test: validation vẫn giữ nguyên dữ liệu có dấu câu

Kiểm với `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("business validation không xóa dữ liệu hợp lệ", () => {
  assert.equal(
    validateProductName('Áo <Classic> & "Co."'),
    'Áo <Classic> & "Co."'
  );
});

test("validation từ chối kiểu sai và controls", () => {
  for (const value of [
    null,
    42,
    {},
    "a\nb",
    "a\u0000b",
    ""
  ]) {
    assert.throws(() => validateProductName(value));
  }
});

test("validation không tự encode HTML", () => {
  const value = validateProductName("<b>text</b>");
  assert.equal(value, "<b>text</b>");
});
~~~

Test này cố ý chứng minh **validation không có trách nhiệm HTML encoding**. Test không cho rằng `<b>text</b>` có quyền được render như HTML; nó được phép tồn tại dưới dạng dữ liệu.

## 40. Integration test: HTML text không trở thành DOM element

Với một test DOM environment như `jsdom` (nếu codebase dùng và đã cài), có thể kiểm:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const {JSDOM} = require("jsdom");

test("textContent không tạo markup ngoài ý định", () => {
  const dom = new JSDOM(
    '<!doctype html><div id="preview"></div>'
  );

  const document = dom.window.document;
  const preview = document.getElementById("preview");

  const value = '<img src="x" onerror="not-executed">';
  preview.textContent = value;

  assert.equal(preview.textContent, value);
  assert.equal(preview.querySelector("img"), null);
});

test("DOM API giữ nguyên dấu câu trong nội dung", () => {
  const dom = new JSDOM(
    '<!doctype html><p id="name"></p>'
  );

  const name = 'O\'Reilly & <Friends>';
  const node = dom.window.document.getElementById("name");
  node.textContent = name;

  assert.equal(node.textContent, name);
});
~~~

`jsdom` dùng để xác minh **DOM shape**, không phải browser security engine hoàn chỉnh. Với các trường hợp liên quan CSP, navigation, URL behavior, Trusted Types hoặc HTML parser/browser differences, cần integration/E2E tests trong browser thật.

Không cần dùng payload khai thác nguy hiểm: chỉ cần xác nhận giá trị thử vẫn là **text node** và không tạo element/attribute ngoài ý định.

## 41. Integration test: values đi vào SQL bằng parameters

Thay vì chỉ tìm một từ `sanitize` trong code, kiểm repository gọi driver với query **tĩnh** và values riêng:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("product name không được ghép vào SQL source", async () => {
  const calls = [];
  const fakeDb = {
    async query(text, values) {
      calls.push({text, values});
      return {rows: []};
    }
  };

  async function findByTitle(db, title, tenantId) {
    return db.query(
      "SELECT id FROM products " +
      "WHERE tenant_id = $1 AND title = $2",
      [tenantId, title]
    );
  }

  const title = "O'Reilly & <Friends>";
  await findByTitle(fakeDb, title, "tenant-1");

  assert.equal(calls.length, 1);
  assert.equal(calls[0].text.includes(title), false);
  assert.deepEqual(calls[0].values, ["tenant-1", title]);
});
~~~

Test với fake driver chứng minh **code path đã truyền value tách khỏi SQL string**, nhưng không chứng minh tất cả DB behavior thực hoặc rằng tenantId đã được xác thực. Cần integration tests với database/test tenant để kiểm quyền, SQL syntax của driver và hành vi query thực.

## 42. Ma trận kiểm thử validation và encoding

| Source/sink | Test input hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| Product name | `O'Reilly & <Friends>` | Validate hợp lệ nếu contract cho phép |
| HTML text | Chuỗi giống tag | Hiển thị nguyên văn, không tạo element |
| HTML attr | Quote và dấu góc | Không tạo attribute khác |
| Event handler | Text từ user | Không đi vào inline handler |
| URL query | `a+b & c=d` | Giữ đúng một query parameter |
| URL navigation | URL với scheme ngoài allowlist | Từ chối theo URL policy |
| JavaScript bootstrap | Text giống HTML script terminator | Không phá HTML/JS boundaries |
| React | JSX text expression | Không thành markup |
| Rich HTML | Link/HTML không được phép | Sanitizer giữ đúng allowlist |
| CSS | Tên theme không thuộc enum | Reject |
| SQL value | Dấu nháy đơn trong tên | Bound value, không đổi query structure |
| SQL sort | Tên cột ngoài enum | Reject |
| NoSQL | Nested object/operator-like key | Không thành query operator |
| CLI | Filename có dấu cách hoặc bắt đầu `-` | Argv không shell; option boundary |
| LDAP | Special filter characters | Filter-escape theo grammar |
| XPath | Value có quotes | Variable binding |
| HTTP header | CR/LF trong filename | Không thể sinh thêm header |
| CSV | Comma/quote/newline | Không đổi số cột/hàng ngoài intended |
| Spreadsheet | Cell formula-looking text | Text policy theo importer |
| Stored value | HTML-looking text ở admin UI | Không tạo markup |
| Double encoding | `&`, `<`, entities | Không hiện entities sai |
| URL decoding | Encoded/double-encoded separators | Không bypass path policy |
| Unicode | NFC/NFD, bidi controls | Schema/presentation policy rõ |
| Cross-tenant | ID hợp lệ thuộc tenant khác | Authorization từ chối |
| API JSON | Dữ liệu chứa ký tự `<` | JSON đúng, UI sink vẫn kiểm |
| Logs | Text có newline/control chars | Structured logging và không lộ secrets |
| Browser E2E | UI components ở nhiều paths | Tất cả render theo context |

Đừng chỉ kiểm HTTP `200`: kiểm **DOM structure, request URL, SQL driver arguments, response headers, spreadsheet import type và quyền** tại các sink tương ứng.

## 43. Những anti-pattern cần tránh

| Anti-pattern | Vì sao không đủ |
| --- | --- |
| “Đã validate input là safe string” | Không xác định safe cho sink nào |
| “Chỉ nhận chữ/số cho mọi field” | Phá dữ liệu hợp lệ, không thay output protection |
| Lưu HTML entities vào database để tránh XSS | Dễ double encoding và sai representation |
| `innerHTML = userText` | Text thành HTML source |
| HTML escape rồi đặt vào `onclick` | Ngữ cảnh HTML attribute + JS nested |
| HTML escape rồi đặt vào `href` | URL scheme vẫn có semantics riêng |
| `encodeURIComponent(fullUrl)` để cho phép redirect | Không validate target/origin |
| Dùng `JSON.stringify` chèn trực tiếp vào `<script>` | HTML parser còn nhận script terminator |
| `CSS.escape(value)` cho mọi style strings | Chỉ giải quyết identifier escaping |
| `dangerouslySetInnerHTML` với string đã validate | Cần HTML sanitization policy |
| HTML escape rồi nối vào SQL | Sai ngữ pháp SQL |
| `escape()` chung cho SQL values/identifiers | Hai dạng context khác nhau |
| `JSON.parse` xong spread vào MongoDB filter | Raw keys thành operators/query semantics |
| Nối tên file vào shell command string | Command/option injection |
| CSV writer mà bỏ spreadsheet formula policy | CSV syntax khác formula interpretation |
| Chỉ encode ở ingress | Không thể dùng lại dữ liệu ở nhiều sinks |
| Decode lại sau validation | Có thể tạo semantics mới |
| Cho rằng DB/cache data mặc định trusted | Có thể chứa stored user input |
| Chỉ CSP để sửa XSS | CSP defense in depth, không thay safe sink |
| Chỉ output encode để sửa BOLA | Authorization là ranh giới riêng |

## 44. Bài tập thực hành

**Bài A — Sửa preview tên sản phẩm.** Cho phép tên `Áo <Classic> & Friends` và hiển thị an toàn.

*Hướng trả lời:* Validator kiểm business contract; giao diện dùng `textContent` hoặc template autoescape để hiển thị đúng nguyên văn.

**Bài B — Xây nút tìm kiếm.** Query string của người dùng chứa dấu `&` và `+`.

*Hướng trả lời:* `URLSearchParams` giữ nó là một parameter; không nối raw. Kiểm `href`/origin nếu URL đích được đưa từ bên ngoài.

**Bài C — Sort dữ liệu.** API nhận `PRICE_ASC`, `PRICE_DESC`, `NEWEST`.

*Hướng trả lời:* Dùng enum allowlist map sang SQL fragment cố định, bind mọi data values. Không nhét sortKey raw vào `ORDER BY`.

**Bài D — Upload filename.** Người dùng đặt tên file có dấu cách, sau đó server gọi converter.

*Hướng trả lời:* Storage path do server sinh, process argv array với executable cố định, option handling thích hợp; display name có thể giữ làm metadata.

**Bài E — Rich Markdown.** Người dùng được tạo đoạn mô tả có link/in đậm.

*Hướng trả lời:* Parse Markdown với cấu hình phù hợp, sanitize rendered HTML theo tag/attribute/URL policies, chỉ render qua sink đã kiểm soát.

**Bài F — CSV export.** Tên hiển thị bắt đầu bằng `=`, nhưng hợp lệ về business.

*Hướng trả lời:* CSV writer cho syntax; thêm spreadsheet text-cell policy để không bị hiểu là formula khi import.

**Bài G — Database record cũ.** Admin UI đọc text từ DB và dùng `innerHTML`.

*Hướng trả lời:* Data vẫn untrusted sau lưu trữ; thay bằng `textContent` hoặc rich HTML sanitizer tùy yêu cầu.

**Bài H — Input đã `escapeHtml()` rồi được encode thêm.**

*Hướng trả lời:* Phân biệt business value với HTML representation; encode tại sink một lần, sửa data flow thay vì decode tùy tiện.

**Bài I — GraphQL field `customerName` trả text.** Client hiển thị trong React.

*Hướng trả lời:* Text expression an toàn cho text context; vẫn cần quyền đọc field, query safety và URL policy nếu dùng dữ liệu ở URL.

**Bài J — Người dùng gửi `tenantId` đúng format nhưng thuộc tenant khác.**

*Hướng trả lời:* Format validation/encoding không chứng minh quyền. Xác minh membership/resource/action bằng trusted auth context.

## 45. Checklist triển khai và code review

- [ ] Input validation dựa vào schema/contract, không dùng một regex chung cho tất cả fields.
- [ ] Phân biệt raw business value, validated value, sanitized rich HTML và encoded representation.
- [ ] Không lưu HTML-encoded text thay dữ liệu gốc nếu không có contract rõ.
- [ ] Không decode thêm một cách ngầm sau validation trước sink.
- [ ] Mỗi source-to-sink path đều được xác định parser và ngữ cảnh đầu ra.
- [ ] HTML text dùng `textContent`/template autoescape.
- [ ] HTML attributes được quote và serialize bằng DOM/template APIs.
- [ ] URL-bearing attributes được parse và kiểm scheme/origin.
- [ ] Không đưa untrusted strings vào inline event handlers hoặc JavaScript source.
- [ ] JSON trong HTML scripts dùng cơ chế embedding chuyên dụng hoặc JSON endpoint riêng.
- [ ] CSS dùng style APIs/typed values và allowlist, không raw style source.
- [ ] Rich HTML/Markdown có sanitizer theo tag/attribute/URL policy.
- [ ] React/third-party components không tự bỏ escape ngoài ý định.
- [ ] SQL values dùng placeholders/binding; SQL identifiers/sort từ allowlist.
- [ ] NoSQL query operators/fields do code quyết định, không spread raw client filter.
- [ ] OS command chạy argv array, executable/options cố định và quyền tối thiểu.
- [ ] LDAP filter/DN và XPath dùng escaping/binding đúng ngữ pháp riêng.
- [ ] HTTP headers/download names dùng framework serializer, không nối raw values.
- [ ] CSV export dùng writer và spreadsheet formula policy theo importer.
- [ ] Logs dùng structured events/redaction và tránh raw secrets.
- [ ] Output encoding không thay principal/tenant/resource authorization.
- [ ] CSP/Trusted Types là defense in depth, không thay bảo vệ ở sink.
- [ ] Có test hợp lệ với Unicode, quotes, dấu `&`, `<`, URLs và filenames.
- [ ] Có test double encoding/decoding, DOM markup, nested contexts và stored data.
- [ ] Có kiểm thử DB parameter binding/SQL identifier mapping/NoSQL operators.
- [ ] Có kiểm thử thực tế CSV import, browser DOM, headers và authorization.
- [ ] Có regression tests khi đổi framework/template engine/library/version.

## 46. Ghi nhớ

- **Validation không thay encoding.** Validation kiểm dữ liệu có phù hợp hợp đồng; encoding/serialization giữ dữ liệu ở vai trò **data** khi nó đi vào một ngữ pháp cụ thể.
- **Không có “safe string” toàn năng.** Một chuỗi hợp lệ có thể đi vào HTML text, attribute, URL, JavaScript, CSS, SQL, shell, CSV hoặc header — mỗi sink cần API/policy khác.
- **Ưu tiên APIs tách data khỏi syntax:** `textContent`, DOM props, autoescaped templates, `URLSearchParams`, JSON serializer, SQL bound parameters, typed NoSQL builders và process argv.
- **Encoding quá sớm, double encoding và decode sau validation** thường tạo lỗi dữ liệu hoặc làm mất trust-boundary protection.
- **HTML sanitization chỉ cần khi chấp nhận rich markup.** Nếu cần text, hiển thị text; nếu cần HTML, dùng sanitizer đáng tin và context phù hợp.
- **Authorization và injection prevention độc lập.** Escape đúng không cho phép user xem/sửa tài nguyên ngoài quyền.
- **Kiểm thử tại sink thực tế** là cách xác minh tốt nhất: DOM nodes, database query arguments, URL/headers, spreadsheet cells, proxy và browser behavior.
- Thiết kế bền vững giữ **typed data + validation theo hợp đồng + contextual output handling + authorization + defense in depth + end-to-end regression tests**.
