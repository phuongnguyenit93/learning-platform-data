# Encode theo output context: giữ dữ liệu không tin cậy ở đúng vai trò khi hiển thị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **output encoding** phải phụ thuộc vào **ngữ cảnh đầu ra** (*output context*), không thể dùng một hàm escape chung cho HTML, attribute, URL, JavaScript và CSS.
2. Phân biệt **dữ liệu** với **cú pháp** của bộ diễn giải ở đích (*sink*), từ đó phát hiện nơi dữ liệu có thể vượt ranh giới tin cậy và trở thành markup, lệnh hoặc URL nguy hiểm.
3. Chọn đúng cách xử lý khi dữ liệu được đặt trong **HTML text node, quoted attribute, URL component, JavaScript string, JSON embedded in HTML, CSS value, DOM API** và các template engines.
4. Biết trường hợp phải dùng **allowlist/validation** hoặc **HTML sanitization**, chứ chỉ escape ký tự là chưa đủ; nhận diện các sink không nên cho dữ liệu tùy ý đi vào.
5. Áp dụng cơ chế auto-escaping của React, Vue, Angular, Django/Jinja2, Thymeleaf và Handlebars mà không vô tình tắt bảo vệ.
6. Hiểu các bẫy thường gặp: **encoding sai tầng hoặc sai thứ tự, double encoding, decode sau validation, nested contexts, client-side DOM injection, URL scheme nguy hiểm** và nội dung đã lưu trong database.
7. Kết hợp output encoding với **CSP, Trusted Types, authorization, input validation, parameterization và resource controls**, đồng thời không nhầm vai trò của từng biện pháp.
8. Thiết kế unit/integration/E2E tests để chứng minh dữ liệu được hiển thị đúng và **không trở thành HTML/JavaScript thực thi**.

Bài thuộc chương **Output encoding** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; đồng thời tập trung vào tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm trực tiếp của bài là **Encode theo output context**: chọn cơ chế biểu diễn dữ liệu an toàn **tại đúng nơi dữ liệu được đưa ra**, tùy parser hoặc runtime nào sẽ xử lý nó.

## 1. Vì sao phải encode theo output context?

Một chuỗi như:

~~~text
<b>Xin chào</b>
~~~

có thể là **đoạn văn bản người dùng muốn hiển thị nguyên dạng**, hoặc **HTML markup** mà trình duyệt được yêu cầu tạo thành phần tử `<b>`. Cùng một chuỗi bytes, tác dụng khác nhau chỉ vì **ngữ cảnh mà parser nhìn thấy nó**.

Ví dụ một trang quản trị hiện tên khách hàng:

~~~javascript
const name = '<b>Khách hàng A</b>';

// An toàn: xem name là dữ liệu văn bản.
document.querySelector("#customer-name").textContent = name;

// Không an toàn khi name chưa được tin cậy hoặc sanitize.
document.querySelector("#customer-name").innerHTML = name;
~~~

Trường hợp thứ nhất tạo **text node**, trường hợp thứ hai yêu cầu **HTML parser** diễn giải dữ liệu như markup. Sự khác nhau không nằm ở tên biến, database hay nguồn API; nó nằm ở **sink**.

**Output encoding** là cách biểu diễn những ký tự có ý nghĩa cú pháp trong đích thành dạng **an toàn cho ngữ cảnh cụ thể** để dữ liệu vẫn là dữ liệu. Ví dụ trong HTML text, dấu `<` được biểu diễn thành `&lt;` trong source HTML, và trình duyệt vẫn hiển thị dấu `<` cho người đọc.

Không có một hàm kiểu `sanitizeEverything(value)` bảo vệ mọi ngữ cảnh.

## 2. Sơ đồ nguồn → biến đổi → sink

~~~mermaid
flowchart TD
    A["Form, URL, API, webhook, database, queue"] --> B["Giá trị chưa tin cậy"]
    B --> C["Validation kiểu/nghiệp vụ"]
    C --> D["Business logic + authorization"]
    D --> E{"Output sink / parser đích?"}
    E -->|HTML text| F["HTML text escaping / textContent"]
    E -->|HTML attribute| G["Quoted attribute + attribute encoder"]
    E -->|URL| H["URL construction + allowlisted scheme"]
    E -->|JavaScript| I["Tránh inline JS; serialize an toàn"]
    E -->|CSS| J["Typed CSS property / allowlist"]
    E -->|Rich HTML| K["HTML sanitizer theo policy"]
    F --> L["Browser hoặc downstream consumer"]
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
~~~

**Các nguồn chưa tin cậy** có thể bao gồm:

- User input đang gửi trong request hiện tại.
- Tên sản phẩm/tệp, bình luận, tiểu sử, nội dung ticket đã lưu trong database.
- Metadata từ hệ thống thanh toán, CRM, đối tác hoặc third-party APIs.
- File CSV/JSON/import, markdown, chatbot/AI-generated text.
- Tên resource hoặc error message từ service nội bộ, nếu một người dùng bên ngoài từng có thể ảnh hưởng nội dung.

Một giá trị **không trở thành trusted markup** chỉ vì nó đã đi qua storage, queue, internal API hoặc serializer JSON. Khi được đưa vào HTML/DOM, ngữ cảnh đầu ra lại tạo một **trust boundary mới**.

## 3. Ma trận chọn biện pháp theo ngữ cảnh

| Ngữ cảnh (sink) | Ví dụ | Biện pháp ưu tiên | Tránh |
|---|---|---|---|
| HTML text | `<p>DATA</p>` | Autoescape HTML text hoặc `textContent` | Nối DATA vào `innerHTML` |
| HTML quoted attribute | `title="DATA"` | Attribute encoding, template autoescape đúng ngữ cảnh | Ghép raw vào attribute string |
| Unquoted attribute | `title=DATA` | **Không dùng dữ liệu chưa tin cậy ở đây**; đặt quotes | Dựa vào HTML text encoder |
| HTML `href`/`src` | `href="URL"` | URL scheme/target validation + attribute-safe serialization | Chỉ HTML-escape URL nguy hiểm |
| URL query parameter | `?q=DATA` | `URLSearchParams` hoặc URL component encoding | Nối query raw |
| URL path segment | `/items/DATA` | Component/path-segment encoding + route constraints | Cho DATA mang separators/path traversal |
| JavaScript inline string | `<script>...DATA...</script>` | Tránh inline; data qua JSON/DOM, JS serializer thích hợp | HTML escaping thay JS encoding |
| JSON in HTML `<script>` | `<script type="application/json">JSON</script>` | JSON serialization **và** bảo vệ HTML raw-text closing | `JSON.stringify` rồi chèn trực tiếp |
| CSS property value | `style.color = DATA` | Typed property, allowlist/validation | Đưa raw CSS text vào `style` |
| Dynamic HTML fragment | Rich comment/editor | HTML sanitizer đúng policy + safe sink | Dùng HTML encoding rồi mong giữ markup |
| DOM text node | `element.textContent` | Text sink, không cần thủ công HTML-encode | Encode trước rồi gán textContent |
| SQL/OS/LDAP/XPath | Resolver/worker | Bind/argument separation/context-specific parser API | HTML escaping để ngăn injection khác |

**Quy tắc quyết định:** trước khi chọn encoder, hãy hỏi **bộ parser nào đọc giá trị sau cùng**. Nếu một giá trị đi qua nhiều parser lồng nhau, **mỗi ranh giới phải được phân tích riêng**, và tốt nhất là thay đổi thiết kế để không phải nhúng dữ liệu vào nhiều ngôn ngữ cú pháp.

## 4. Output encoding khác validation, sanitization và parameterization

| Biện pháp | Câu hỏi giải quyết | Ví dụ |
|---|---|---|
| **Input validation** | Giá trị có đúng kiểu, length, miền và nghiệp vụ không? | `pageSize` 1–100; trạng thái là enum |
| **Output encoding** | Hiển thị giá trị dưới dạng dữ liệu, không phải cú pháp của sink? | `<` trong HTML text thành `&lt;` |
| **HTML sanitization** | Nếu người dùng được gửi **một số HTML**, phần nào được phép tồn tại? | Giữ `<strong>`, bỏ script/event handlers |
| **Parameterization/binding** | Tách dữ liệu khỏi cú pháp truy vấn/lệnh khác? | SQL placeholder, XPath variables |
| **Authorization** | User có quyền xem/sửa resource hoặc field không? | Không trả ghi chú admin cho người dùng |
| **CSP/Trusted Types** | Giảm khả năng thực thi khi có bug ở DOM/HTML sink | Chặn inline script, kiểm soát HTML sinks |

Không thể kết luận “đầu vào hợp lệ thì không cần encode”. Một tên hợp lệ có thể chứa dấu nháy, `<`, `&` hoặc dấu tiếng Việt mà người dùng muốn giữ nguyên; nó **vẫn cần safe output handling**.

Tương tự, **HTML encoding không phải HTML sanitization**: nếu yêu cầu cho phép bold/italic/link có kiểm soát, encode toàn bộ sẽ biến markup thành text. Nếu bỏ encoding mà nhận raw HTML, rủi ro XSS quay lại. Cần **sanitizer** có chính sách cụ thể và sau đó dùng đúng sink.

## 5. HTML text context: nơi HTML escaping phát huy tác dụng

Giả sử server render:

~~~html
<p>Xin chào, USER_NAME</p>
~~~

`USER_NAME` nằm trong **HTML text node**, không phải tag, attribute hoặc script. Nếu phải tự tạo HTML string, cần encode tối thiểu các ký tự mang ý nghĩa markup.

| Ký tự dữ liệu | Dạng thường dùng trong HTML source |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `"` | `&quot;` (tùy encoder/context) |
| `'` | `&#39;` (tùy encoder/context) |

Ví dụ:

~~~text
Input:
  <b>Lan & Minh</b>

HTML source sau escaping:
  &lt;b&gt;Lan &amp; Minh&lt;/b&gt;

Text người dùng nhìn thấy:
  <b>Lan & Minh</b>
~~~

**Lưu ý:** trong HTML text node, dấu `<` và `&` là đặc biệt quan trọng. Một encoder tổng quát thường encode thêm `>`, quotes để phòng thủ nhất quán, nhưng không nên tự suy rằng một encoder HTML-text phù hợp cho **JavaScript string, CSS hay URL**.

### Ví dụ encoder minh họa

~~~javascript
function escapeHtmlText(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Expected text");
  }
  return raw
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

const value = '<img src="x"> & friends';
console.log(escapeHtmlText(value));
// &lt;img src=&quot;x&quot;&gt; &amp; friends
~~~

Hàm chỉ dành cho tình huống **tạo HTML source từ string** đã biết chính xác là HTML text context. Trong ứng dụng thật, ưu tiên **template autoescaping** hoặc **DOM text APIs** để khỏi phải tự viết và kiểm phiên bản encoder.

## 6. HTML DOM text sink: `textContent` và `createTextNode`

Khi có quyền thao tác DOM, tránh xây HTML string:

~~~javascript
function showCustomerName(element, name) {
  if (typeof name !== "string") {
    throw new TypeError("Expected name");
  }
  element.textContent = name;
}

const name = '<img src=x onerror=alert(1)>';
showCustomerName(
  document.querySelector("#customer-name"),
  name
);
~~~

Kết quả: trình duyệt tạo **text node**, không tạo thẻ `img` từ chuỗi. Đây là một minh họa input test **không cần thực thi** để chứng minh sự khác biệt giữa text và HTML.

Một lựa chọn tương tự:

~~~javascript
const label = document.createElement("span");
label.appendChild(document.createTextNode(userProvidedText));
container.appendChild(label);
~~~

**Không HTML-encode trước khi gán `textContent`:**

~~~javascript
// Sai về mặt hiển thị: sẽ nhìn thấy literal "&lt;".
element.textContent = escapeHtmlText("<b>Lan</b>");
~~~

`textContent` đã đảm bảo dữ liệu được đưa vào text context qua DOM API, không có bước HTML source parsing. Encode thủ công ở tầng này dễ tạo **double encoding / hiển thị sai**.

## 7. HTML quoted attributes cần attribute encoding và thuộc tính đúng loại

Ví dụ:

~~~html
<input type="text" value="USER_NAME">
<span title="DESCRIPTION">...</span>
~~~

Giá trị nằm trong **double-quoted attribute**. Nếu tạo source HTML bằng nối chuỗi, phải bảo vệ dấu quote có thể kết thúc attribute, cùng các ký tự HTML đặc biệt.

~~~javascript
// Dùng hàm escapeHtmlText minh họa: nó escape cả quotes.
const html =
  '<span title="' +
  escapeHtmlText(description) +
  '">Chi tiết</span>';
~~~

Ví dụ này an toàn về mặt **ranh giới quote attribute** khi attribute `title` được lựa chọn cố định và encoder xử lý đầy đủ. Nhưng:

- Không thể lấy `attributeName` tùy ý từ user để đặt vào `<span ...>`.
- Không thể dùng cùng cách này cho thuộc tính **event handler** như `onclick` vì giá trị attribute sẽ được **JS interpreter** xử lý.
- Với `href`, `src`, `formaction` và nhiều URL-bearing attributes, **attribute encoding không đủ**; phải kiểm URL semantics.
- Với `style`, giá trị đi vào **CSS grammar**, phải xử lý theo CSS/property policy.

### DOM API cho thuộc tính thường

~~~javascript
const input = document.createElement("input");
input.type = "text";
input.value = userProvidedName;

const span = document.createElement("span");
span.title = userProvidedDescription;
span.textContent = "Chi tiết";
~~~

Đặt string vào thuộc tính **textual/không thực thi** bằng DOM API thường an toàn hơn nối HTML source. Nhưng dùng `setAttribute("onclick", raw)` hoặc `element.href = raw` **không bảo đảm an toàn**: mỗi attribute vẫn có semantics riêng.

## 8. Unquoted attributes: tránh thiết kế này thay vì tìm một encoder chung

Không nên:

~~~html
<div data-label=USER_VALUE></div>
~~~

Trong unquoted attribute context, nhiều ký tự như whitespace, `=`, `>`, quotes và backtick có ý nghĩa trong HTML tokenizer. Một encoder chỉ escape `<` và `&` cho HTML text **không đủ** để bảo vệ unquoted attribute.

**Thiết kế nên dùng dấu nháy bao quanh attribute và attribute-safe encoder**, hoặc dùng DOM API:

~~~html
<div data-label="ENCODED_VALUE"></div>
~~~

Nếu dự án có template engine autoescape, đảm bảo template **đang tạo quoted attributes**. Không biến một giá trị trusted HTML string thành raw attribute fragment chỉ vì đã từng escape ở tầng trước.

## 9. Attribute name và dynamic template cấu trúc: dùng allowlist

Output encoding giúp bảo vệ **giá trị** trong attribute đã biết, không phải để cho user quyết định **tên attribute, tag name hoặc fragment HTML**:

~~~javascript
// SAI: rawAttributeName tham gia cú pháp HTML.
const html =
  "<div " + rawAttributeName + '="' +
  escapeHtmlText(rawValue) + '"></div>';
~~~

Nếu UI cần cho một biến thể có thể thay đổi, chọn từ exact allowlist:

~~~javascript
const ATTRIBUTE_NAMES = Object.freeze({
  tooltip: "title",
  label: "aria-label"
});

function assignApprovedAttribute(element, kind, value) {
  if (!Object.prototype.hasOwnProperty.call(
    ATTRIBUTE_NAMES, kind
  )) {
    throw new TypeError("Unsupported attribute");
  }
  if (typeof value !== "string") {
    throw new TypeError("Expected text");
  }
  element.setAttribute(ATTRIBUTE_NAMES[kind], value);
}
~~~

Ở đây attribute names được **code quyết định** và không có handler, CSS hay URL sinks. Không mở rộng allowlist bằng một tên kiểu `onload`, `onclick` hoặc `style` nếu chưa phân tích parser tương ứng. Đối với class names, có thể cho client chọn từ **enum class tokens** đã định nghĩa thay vì ghép toàn bộ raw class string.

## 10. URL query parameter encoding khác HTML attribute encoding

Giả sử ứng dụng cho user tìm một cụm từ chứa `&`, `?`, `#`:

~~~javascript
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", 'a&b?c#d');

console.log(url.pathname); // /search
console.log(url.search);   // ?q=a%26b%3Fc%23d
~~~

`URLSearchParams` xử lý **URL query component** theo semantics của nó; nó không mã hóa HTML attribute để bạn dùng raw URL trong HTML string. Nếu tạo link trong DOM:

~~~javascript
const link = document.createElement("a");
link.textContent = "Xem kết quả";
link.href = url.href;
~~~

Nếu server phải render:

~~~html
<a href="URL_HERE">Xem kết quả</a>
~~~

thì URL được xây từ **trusted origin/path + encoded query components**, rồi **được serialize an toàn vào quoted HTML attribute** bởi template/attribute encoder. Không encode cả chuỗi URL bằng `encodeURIComponent`, vì nó sẽ biến cả dấu `:`, `/`, `?` thành escapes và thay đổi cấu trúc link.

### Đừng nối query raw

~~~javascript
// SAI: query có ký tự đặc biệt có thể đổi cấu trúc URL.
const unsafeUrl = "/search?q=" + rawSearchText;

// Tốt hơn:
const safeUrl = new URL("/search", "https://app.example.test");
safeUrl.searchParams.set("q", rawSearchText);
~~~

**URL encoding** giải quyết việc một giá trị không làm đổi cấu trúc URL component ngoài ý muốn. Nó **không tự quyết định** URL cuối cùng có scheme/host an toàn hay không.

## 11. URL path segment: encoding không thay kiểm đường dẫn

Một ứng dụng có thể tạo link:

~~~text
/files/{fileId}/download
~~~

Nếu `fileId` là một **URL path segment**:

~~~javascript
function fileDownloadPath(rawFileId) {
  if (typeof rawFileId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(rawFileId)) {
    throw new TypeError("Invalid file ID");
  }

  return "/files/" +
    encodeURIComponent(rawFileId) +
    "/download";
}
~~~

Ở đây:

- Allowlist kiểm **schema và cấu trúc định danh**, không cho path separators hoặc các path segments đặc biệt.
- `encodeURIComponent` bảo vệ việc nhúng một giá trị vào **path segment**.
- Resource authorization ở server vẫn phải kiểm owner/tenant và quyền download; định dạng file ID đúng **không phải quyền**.

Không chỉ lấy `encodeURIComponent(raw)` rồi tin rằng mọi chuỗi đều an toàn. Một số thành phần URL/route có thể xử lý dấu chấm, ký tự mã hóa và percent-decoding theo cách khác nhau. Ví dụ `encodeURIComponent("..")` vẫn tạo `".."`; URL normalization hoặc router có thể có semantics traversal. Do đó nên dùng **opaque IDs với grammar hẹp**, và chính sách decode **một lần, tại đúng lớp**.

### Phân biệt URL encoding với path validation

`/files/tenant-A/../../secret` có thể là path traversal khi backend dùng URI path để mở filesystem. URL component encoding chỉ bảo vệ cú pháp URL; backend nên **không dùng raw URL path làm filesystem path**, mà tra storage key từ ID đã cấp quyền.

## 12. URL scheme và destination: `href` có semantics riêng

Giả sử người dùng nhập một website liên hệ. HTML escaping cho:

~~~html
<a href="USER_URL">Website</a>
~~~

không tự bảo đảm URL an toàn. `javascript:...` không cần **thoát khỏi quote attribute** để có thể bị trình duyệt diễn giải như một kiểu navigation có hành vi nguy hiểm. `data:`, `blob:`, `file:` và các scheme khác cần chính sách riêng, không được mặc định cho phép.

### Ví dụ kiểm URL cho external link

~~~javascript
function requireExternalHttpsUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 ||
      raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported URL scheme");
  }
  if (url.username || url.password) {
    throw new TypeError("Credentials are not allowed");
  }
  return url.href;
}

const link = document.createElement("a");
link.textContent = "Website";
link.href = requireExternalHttpsUrl(
  "https://docs.example.test/start"
);
~~~

Ví dụ cho phép **mọi HTTPS host**, phù hợp use case một external link có kiểm soát. Nếu product chỉ cho link đến các domains cụ thể, bổ sung **exact hostname allowlist** dựa trên đối tượng `URL`, không so sánh string bằng `startsWith("https://trusted")`; hostname gần giống có thể đánh lừa kiểm prefix.

**Lưu ý an ninh:** nếu URL được dùng để **backend fetch** thay vì hiển thị link, HTTPS-only không đủ để chống **SSRF**. Cần kiểm host/IP, DNS rebinding, redirects, network egress và URL parser behavior theo threat model.

### `target="_blank"` và `rel`

Nếu link ngoài mở tab mới, dùng:

~~~javascript
link.target = "_blank";
link.rel = "noopener noreferrer";
~~~

Đây là biện pháp chống một số rủi ro tab/opener và privacy, **không** thay URL scheme validation. Không trộn URL validation với HTML string escaping và cho rằng một bước đủ.

## 13. `href`, `src`, `formaction`, `srcset` không giống text attributes

Một số HTML attributes mang **cú pháp URL hoặc danh sách URL**, không chỉ dữ liệu text:

| Attribute | Parser/semantics liên quan | Quy tắc |
|---|---|---|
| `href` | Navigation URL | Scheme/destination policy, safe attribute serialization |
| `src` | Resource URL | Chỉ load media/script theo source policy |
| `formaction` | Form submission destination | Không cho user tự chọn endpoint gửi dữ liệu |
| `srcset` | Nhiều URL candidates và descriptors | Không dùng single-URL encoding cho toàn `srcset` |
| `poster` | Media poster URL | URL policy và serialization |
| `action` | Form submit URL | Server-controlled path/allowed endpoint |
| `data-*` | Dữ liệu text theo app convention | Safe attribute insertion; kiểm khi consumer dùng lại |

Với `srcset`, dấu phẩy và khoảng trắng có ý nghĩa trong grammar của danh sách candidates. Nếu cần cho user chọn ảnh, tốt hơn là **server cấp image asset ID** hoặc xây `srcset` từ một danh sách URLs đã duyệt, chứ không nhận raw `srcset`.

**Quan trọng:** chỉ HTML-escape ký tự `"` không ngăn URL nguy hiểm được điều hướng; gọi `encodeURI` cũng không tự biến URL không được phép thành URL an toàn.

## 14. JavaScript context: tránh nhúng dữ liệu vào source code

Ví dụ server-side rendering:

~~~html
<script>
  const currentUserName = "USER_NAME";
</script>
~~~

Đây là **JavaScript string literal bên trong HTML `<script>` raw-text element**. Không phải HTML text context. Một chuỗi có quotes, backslashes, line terminators hoặc chứa `</script>` có thể làm thay đổi cú pháp JavaScript **hoặc** đóng phần tử `script` ở tầng **HTML parser trước khi JavaScript parser nhận source**.

### Không dùng HTML text encoder cho JS string

~~~javascript
// SAI: không giải quyết cả JS string và HTML script boundary.
const html =
  '<script>const name = "' +
  escapeHtmlText(rawName) +
  '";</script>';
~~~

Trong `<script>`, HTML character references như `&quot;` **không được giải mã như text node**, vì nội dung script là một trạng thái HTML tokenizer khác. Hậu quả có thể là dữ liệu sai hoặc còn vector khi tự nối source.

### Thiết kế nên ưu tiên

1. Server render text/attributes bằng template autoescape đúng ngữ cảnh.
2. Đưa dữ liệu vào **`<script type="application/json">` với HTML-safe JSON serialization**, hoặc gửi qua fetch API và parse JSON tại client.
3. JavaScript runtime lấy dữ liệu rồi gán vào `textContent` hoặc safe DOM APIs.
4. Không tạo JavaScript statement, function body hoặc code fragments từ user input.

Nếu thực sự phải tạo JavaScript literal trong HTML source, cần **serializer được thiết kế cho cả JS literal và HTML script raw-text boundary**, không tự nối string/replace quotes.

## 15. JSON response khác JSON nhúng vào HTML

Một REST API trả JSON trực tiếp:

~~~http
Content-Type: application/json

{"message":"<b>Lan</b>","count":3}
~~~

Ở đây **JSON serializer** tạo đúng cú pháp JSON; ký tự `<` trong JSON string **không tự thành HTML tag** khi được tiêu thụ như JSON. Nếu frontend muốn hiển thị `message`, phải dùng text sink:

~~~javascript
const data = await response.json();
messageElement.textContent = data.message;
~~~

Không cần HTML escaping cho **mọi** JSON string khi lưu/trao đổi dữ liệu. Điều cần bảo vệ là **nơi JSON data được sử dụng lại** như `innerHTML`, `href` hoặc template.

### Khi JSON nằm trong `<script>`, ngữ cảnh thay đổi

~~~html
<script type="application/json" id="initial-data">
  {"message":"..."}
</script>
~~~

Nội dung phần tử `script`, kể cả `type="application/json"`, vẫn được **HTML parser** xử lý như raw text. Một sequence `</script>` nằm trong JSON string có thể kết thúc element trước khi frontend gọi `JSON.parse`.

Vì thế **`JSON.stringify(data)` không đủ** nếu sau đó chèn raw string vào HTML `<script>`. Cần serializer bảo vệ HTML raw-text boundary.

## 16. HTML-safe JSON serialization khi nhúng script data

Ví dụ minh họa cho Node.js server rendering:

~~~javascript
function serializeJsonForHtmlScript(value) {
  // JSON.stringify bảo đảm JSON grammar.
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Expected JSON-serializable value");
  }

  // Thay dấu < bằng escape sequence trong JSON text.
  // Browser không gặp literal "</script" hoặc "<!--".
  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const state = {
  description: '</script><b>test fixture</b>',
  count: 2
};

const safeJson = serializeJsonForHtmlScript(state);

// Server template: chỉ safeJson được đặt ở raw-text <script> element.
// Dùng một helper/template API dành riêng cho JSON script data.
~~~

**Điểm then chốt:** string `"\\u003c"` trong mã nguồn JavaScript trên tạo ra **các ký tự backslash-u** trong JSON text, không phải ký tự `<`. Khi client đọc `textContent` và gọi `JSON.parse`, dữ liệu gốc vẫn được khôi phục thành string có dấu `<`, nhưng HTML parser không gặp literal `</script>` trong source. U+2028/U+2029 cũng được biểu diễn dưới dạng JSON escapes để tăng khả năng tương thích.

Trong codebase thật, nên dùng **helper của framework/template dành riêng cho JSON script embedding** đã được kiểm chứng. Không dùng HTML-escaped JSON với `&quot;` trong `<script type="application/json">` rồi mong `JSON.parse` tự decode: character references không được xử lý như HTML text trong phần tử script.

### Lấy JSON ở phía client

~~~javascript
const element = document.getElementById("initial-data");
if (!element || element.tagName !== "SCRIPT") {
  throw new Error("Missing initial state");
}

const initialState = JSON.parse(element.textContent);
document.querySelector("#description").textContent =
  initialState.description;
~~~

`JSON.parse` không thực thi script từ một string JSON hợp lệ; tuy vậy, các fields của object vừa parse **vẫn là dữ liệu chưa tin cậy** tại các DOM sinks tiếp theo.

## 17. Không nhúng JSON vào event handler attribute

Một thiết kế dễ mắc lỗi:

~~~html
<button onclick="showDetails(USER_JSON)">Xem</button>
~~~

Đây là ngữ cảnh **lồng nhau**: HTML attribute value chứa JavaScript source, JavaScript source chứa một JSON/JS literal. Dùng riêng HTML attribute encoder, riêng JSON.stringify hoặc riêng URL encoding **không đủ** cho mọi ranh giới.

### Thiết kế lại, không cần inline handler

~~~javascript
const button = document.createElement("button");
button.type = "button";
button.textContent = "Xem";
button.addEventListener("click", () => {
  showDetails(approvedData);
});
~~~

Nếu cần liên kết button với record, dùng opaque record ID trong `data-*` attribute rồi resolver/fetch dữ liệu theo ID với authorization. Không serialize object phức tạp vào `onclick` chỉ để tái tạo state.

**Tránh đưa input chưa tin cậy vào các vị trí diễn giải mã** như inline event handlers, `javascript:` URLs, `eval`, `new Function`, string-based timers hoặc dynamic code execution. Ở các sink này, **loại bỏ sink** là lựa chọn tốt nhất thay vì cố encode từng lớp.

## 18. CSS value context: dùng typed property và allowlist

Giả sử UI cho người dùng chọn màu chữ. Không nên nhận một đoạn CSS string tùy ý:

~~~javascript
// Không nên: rawCss mang CSS grammar và có thể là resource reference.
element.setAttribute("style", rawCss);
~~~

CSS có cú pháp riêng: quotes, comments, functions, `url(...)`, escapes, property declarations và các giá trị mang semantics khác nhau tùy property. HTML escaping không biến mọi raw CSS thành an toàn.

### Một hợp đồng đơn giản cho màu hex

~~~javascript
function requireHexColor(raw) {
  if (typeof raw !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(raw)) {
    throw new TypeError("Expected six-digit hex color");
  }
  return raw;
}

function setApprovedColor(element, rawColor) {
  element.style.color = requireHexColor(rawColor);
}
~~~

Giá trị được kiểm theo **grammar hẹp**, rồi truyền vào đúng property qua DOM style API. Nếu cần nhiều lựa chọn, dùng enum semantic `success/warning/default` ánh xạ tới class CSS do ứng dụng sở hữu.

### Mỗi property có semantics riêng

- `color` khác `background-image`.
- `font-size` cần giới hạn kiểu số và đơn vị.
- `background-image` có thể mang `url(...)`; nếu cho URL, áp dụng destination policy độc lập.
- CSS custom properties có thể được sử dụng lại trong nhiều declarations; không coi một `--user-value` tùy ý an toàn chỉ vì tên property bắt đầu bằng `--`.

CSS escaping biểu diễn CSS identifiers/string tokens, **không phải cơ chế cấp phép arbitrary CSS behavior**. Nếu sản phẩm không cần user-authored CSS, đừng mở raw CSS input.

## 19. CSS selectors: `CSS.escape` không thay CSS value validation

Khi giá trị động được dùng như **CSS identifier trong selector**, ví dụ DOM ID:

~~~javascript
const selector = "#" + CSS.escape(rawDomId);
const target = document.querySelector(selector);
~~~

`CSS.escape` biểu diễn dữ liệu thành **CSS identifier token** trong selector. Nó không phải “escape mọi CSS” và không dùng cho một selector source tùy ý:

~~~javascript
// Không nên cho user tự quyết định selector grammar.
const selected = document.querySelector(rawSelector);
~~~

Nếu chỉ tìm theo ID, dùng `document.getElementById(rawDomId)` còn đơn giản hơn: không tự tạo selector grammar.

**Phân biệt:** `CSS.escape` không thay `requireHexColor`, và URL encoding không thay CSS escaping. Mọi dữ liệu phải được xử lý theo **token loại nào của grammar đích**.

## 20. Output encoding đúng thời điểm: tại sink hoặc sát lúc render

Hệ thống có thể lưu:

~~~json
{
  "comment": "<b>Chào bạn</b>"
}
~~~

Nếu product yêu cầu đó là **plain text**, lưu một string đúng nghĩa rồi khi render HTML template, dùng **text escaping**; khi render bằng DOM, dùng `textContent`; khi trả JSON, serialize JSON đúng cách.

**Không lưu HTML-escaped string làm dữ liệu chính chỉ để “an toàn hơn”:**

~~~text
User nhập: <b>Chào bạn</b>
DB lưu sai kiểu: &lt;b&gt;Chào bạn&lt;/b&gt;
~~~

Vấn đề:

- Khi render bằng `textContent`, người dùng thấy literal `&lt;`.
- Khi export CSV, email plain text hoặc mobile API, dữ liệu không còn nguyên bản.
- Khi ứng dụng decode lại entities hoặc thay template, có thể tạo **double decoding/second-order risk**.
- Một string đã escape theo HTML text **không phù hợp** khi đem vào CSS/URL/JavaScript.

Thiết kế đúng là **dữ liệu được phân loại rõ**, encoding theo context **mỗi lần xuất**. Nếu nghiệp vụ lưu rich HTML đã sanitize, cần ghi policy/version và vẫn xem nó là loại dữ liệu có ràng buộc; không mặc định có thể nhúng vào mọi sink.

## 21. Các ngữ cảnh lồng nhau: không “escape một lần là dùng mọi nơi”

Một giá trị có thể được xử lý qua **nhiều bộ parser liên tiếp**:

~~~text
Untrusted text
  -> JSON serializer
  -> HTML script raw-text parser
  -> JavaScript / JSON parser
  -> DOM HTML parser (nếu bị đưa vào innerHTML)
~~~

Hoặc:

~~~text
Untrusted search term
  -> URL query component
  -> HTML attribute
  -> Browser URL parser
  -> Server route
  -> SQL parameter
~~~

Hai luồng có cùng nguồn dữ liệu nhưng cần cơ chế khác nhau tại mỗi bước. Chẳng hạn:

1. Dùng `URLSearchParams` cho **query component**.
2. Dùng template engine autoescape cho **HTML attribute** bao bọc URL.
3. Dùng **URL scheme/host policy** nếu URL destination do user ảnh hưởng.
4. Ở server, kiểm user được đọc resource trước khi truy vấn DB.
5. Dùng **SQL parameterization** khi dữ liệu trở thành SQL argument.

Nếu thay mọi bước bằng một lần `escapeHtmlText` khi dữ liệu vừa nhập, hệ thống vẫn có thể bị lỗi tại các ranh giới khác và dễ **double encoding** ở những nơi chỉ cần plain text.

### Một anti-pattern lồng ngôn ngữ khó bảo vệ

~~~html
<a href="javascript:showData('USER_VALUE')">Xem</a>
~~~

Ở đây value nằm trong **JavaScript string**, được nhúng trong **javascript URL**, được nhúng trong **HTML quoted attribute**. Thay bằng:

~~~javascript
const link = document.createElement("button");
link.textContent = "Xem";
link.addEventListener("click", () => showData(userValue));
~~~

Không cần tự tính ba lớp escaping khi có thể **loại bỏ toàn bộ nested code contexts**.

## 22. React/JSX: text interpolation và những điểm cần chú ý

React thường render một string trong JSX dưới dạng **text**, không diễn giải nó thành HTML markup:

~~~jsx
function CustomerCard({ customer }) {
  return (
    <section>
      <h2>{customer.displayName}</h2>
      <p title={customer.note}>{customer.note}</p>
    </section>
  );
}
~~~

Các giá trị string `customer.displayName` và `customer.note` không bị dùng làm raw HTML source trong những vị trí này. Tuy nhiên:

- **Không cho user tự tạo tag/component type** nếu chưa có allowlist.
- Thuộc tính `href`, `src`, `formAction` vẫn có **URL semantics**. Dùng URL policy, không dựa hoàn toàn vào React version.
- `style` nhận object có CSS property values; không cho user điều khiển mọi property/value nếu nghiệp vụ chỉ cần màu hoặc kích thước.
- Tự tạo `dangerouslySetInnerHTML` bỏ qua cơ chế text escaping. Nội dung phải đi qua trusted HTML sanitization pipeline.
- Refs và `useEffect` có thể gọi DOM APIs trực tiếp; `ref.current.innerHTML = raw` vẫn là DOM XSS sink.
- Một third-party widget/chart/Markdown renderer có thể parse HTML từ string dù JSX cha an toàn.

### Đừng giải quyết bằng encode trước rồi đặt vào JSX

~~~jsx
// Không cần thiết, có thể làm người dùng nhìn thấy "&lt;".
<p>{escapeHtmlText(customer.displayName)}</p>
~~~

React xử lý text node; dữ liệu nên là nguyên bản và được render đúng ngữ cảnh. Nếu server/API đã lưu HTML-encoded string, cần sửa data contract và migration thay vì mặc định decode bằng `innerHTML`.

## 23. React `dangerouslySetInnerHTML` và rich HTML

Khi sản phẩm có editor cho phép rich text, có thể cần hiển thị một phần HTML:

~~~jsx
// KHÔNG AN TOÀN với HTML chưa được sanitize:
function UnsafePreview({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

Một phương án là **sanitize với một library HTML-aware đã được duy trì**, theo allowlist tags/attributes/URL schemes và browser compatibility rồi dùng một rich HTML sink:

~~~jsx
// Pseudocode ứng dụng: sanitizeRichHtml phải là hàm bảo mật
// được triển khai bằng sanitizer đáng tin, không phải regex.
function RichPreview({ submittedHtml, sanitizeRichHtml }) {
  const approvedHtml = sanitizeRichHtml(submittedHtml);
  return (
    <div dangerouslySetInnerHTML={{ __html: approvedHtml }} />
  );
}
~~~

Các yêu cầu còn lại:

1. Không tự viết sanitizer bằng regex hoặc `replace(/<script.../)`.
2. Chọn tags và attributes theo nhu cầu: ví dụ `strong`, `em`, `p`, `ul`, `li`, `a` sau khi kiểm URL.
3. Không mặc định cho `style`, event handlers, `iframe`, scripts, `svg`, `math`, `form` và custom tags.
4. Kiểm `href/src` và các URL-bearing attributes ngay trong sanitizer policy.
5. Không đưa sanitized HTML sang **JavaScript string, CSS, attribute hay URL** và coi nó an toàn ở mọi nơi.
6. Không sửa đổi/concat raw markup **sau khi đã sanitize**; việc nối fragments có thể tạo cấu trúc mới hoặc làm sai giả định của sanitizer.

Nếu sản phẩm không thực sự cần HTML do người dùng viết, **dùng plain text** là lựa chọn giảm rủi ro rõ ràng hơn.

## 24. Vue: interpolation an toàn hơn `v-html` với dữ liệu chưa tin cậy

Vue template:

~~~vue
<template>
  <div>
    <h3>{{ profile.displayName }}</h3>
    <p :title="profile.note">{{ profile.note }}</p>
  </div>
</template>
~~~

Interpolation `{{ ... }}` hiển thị text, không tự biến string thành HTML markup. Binding `:title` thuộc dạng textual attribute, nhưng thuộc tính mang URL/CSS semantics cần được validate theo context.

Ngược lại:

~~~vue
<template>
  <!-- KHÔNG AN TOÀN nếu html chưa sanitize. -->
  <div v-html="userProvidedHtml"></div>
</template>
~~~

`v-html` yêu cầu browser render raw HTML. Không có bảo đảm rằng user content đã an toàn chỉ vì được truyền qua một Vue component hoặc từ một store. Với rich content, dùng sanitizer được duyệt hoặc component model có các nodes/marks đã được giới hạn.

### Dynamic components

Nếu user được chọn layout:

~~~javascript
const APPROVED_COMPONENTS = {
  compact: CompactCard,
  expanded: ExpandedCard
};
~~~

Ánh xạ từ enum sang components đã duyệt. Không compile một Vue template string do user gửi thành runtime template với quyền của ứng dụng: đây là một ngôn ngữ biểu thức khác, không chỉ vấn đề HTML escaping.

## 25. Angular: binding contexts và bypass sanitizer

Angular có các cơ chế template escaping/sanitization cho những contexts nhất định, nhưng **mức bảo vệ phụ thuộc loại binding và API thực tế**:

~~~html
<p>{{ profile.displayName }}</p>
<span [title]="profile.note">Chi tiết</span>
~~~

Với string text, template interpolation sẽ hiển thị text. Đối với các bindings như `[innerHTML]`, Angular có sanitization behavior theo HTML security context; điều này **khác hoàn toàn** với việc đưa trực tiếp chuỗi vào DOM bằng native `innerHTML` hoặc dùng bypass APIs.

### Những thao tác cần review kỹ

- `DomSanitizer.bypassSecurityTrustHtml(...)` **đánh dấu dữ liệu được tin**, không tự sanitize raw user HTML; không gọi với input chưa được duyệt.
- Các APIs tương tự cho URL/resource URL/style có **ngữ cảnh đặc quyền khác nhau**; không dùng bypass để chữa lỗi validation.
- `ElementRef.nativeElement.innerHTML = raw` không có bảo đảm giống Angular template binding.
- Dynamic templates và third-party components có thể thực thi/parse nội dung theo context khác.

Giải pháp ưu tiên là **template binding đúng context**, kết hợp URL policies, structured data và sanitizer thích hợp khi nghiệp vụ thực sự yêu cầu rich HTML. Đừng đặt tên một string là `safeHtml` rồi xem đó là chứng chỉ tin cậy.

## 26. Svelte, Handlebars và các raw HTML escapes

Svelte thường escape strings khi render qua expression:

~~~svelte
<p>{profile.displayName}</p>
~~~

Nhưng Svelte có raw HTML construct:

~~~svelte
<!-- KHÔNG AN TOÀN nếu userHtml chưa sanitize. -->
{@html userHtml}
~~~

Với Handlebars:

~~~handlebars
<p>{{displayName}}</p>
~~~

Mặc định `{{...}}` escape HTML theo thư viện khi nhận string thông thường, trong khi `{{{...}}}` là **unescaped output**:

~~~handlebars
<!-- Chỉ dùng nếu content đã được cấp phép như safe HTML. -->
<div>{{{approvedHtml}}}</div>
~~~

Một số engines cung cấp kiểu `SafeString`, mark-safe hoặc tương tự. Chúng không phải sanitizer; đó là **tuyên bố bỏ qua escape**. Chỉ tạo chúng từ content đã được review theo đúng policy và **đúng context**.

## 27. Server templates: Jinja2/Django/Thymeleaf

Các server template engines có cơ chế escaping và chế độ bypass khác nhau.

### Jinja2

~~~jinja2
<p>{{ user.display_name }}</p>
~~~

Với **autoescape enabled cho HTML template**, string sẽ được escape như HTML text. Nếu dùng `|safe`:

~~~jinja2
{# Chỉ khi approved_html thực sự đã qua trusted HTML policy. #}
<div>{{ approved_html | safe }}</div>
~~~

`|safe` bỏ escaping: không được áp dụng trực tiếp cho user input. Trong Jinja2, hãy xác nhận môi trường thật **đã bật autoescape** cho template liên quan; không giả định mọi extension/file type đều tự động an toàn.

### Django templates

~~~django
<p>{{ user.display_name }}</p>
~~~

Django templates hỗ trợ autoescape và có filter `safe` để đánh dấu trusted HTML. Nếu user input được đánh dấu safe, lớp bảo vệ text escaping bị bỏ qua. Ngoài ra, **HTML autoescape không phải JavaScript string encoder**: khi dữ liệu ở `<script>`, dùng cách serialize JSON/script data thích hợp (ví dụ helper framework chuyên dùng) thay vì tự interpolation.

### Thymeleaf

~~~html
<!-- th:text tạo text đã escape cho HTML output. -->
<p th:text="${user.displayName}">Tên</p>

<!-- Không dùng th:utext với dữ liệu chưa được kiểm duyệt. -->
<div th:utext="${richTextHtml}"></div>
~~~

`th:text` dành cho text output; `th:utext` tạo **unescaped text/HTML**. Nếu sản phẩm phải dùng rich HTML, trước hết cần trusted sanitizer/allowlist. Với JavaScript inlining trong Thymeleaf hoặc các template engines tương tự, sử dụng **cơ chế JS-specific serializer/inliner** được thiết kế cho context thay vì giả định `th:text` giải quyết mọi vị trí.

**Không suy từ tên API “autoescape” rằng nó an toàn trong tất cả parser states.** Một số frameworks có contextual autoescaping mạnh, một số chỉ làm HTML escaping tổng quát; phải kiểm vị trí dữ liệu và thư viện/version thực tế.

## 28. Markdown và rich text: rendering là một trust boundary mới

Markdown là dữ liệu text nhưng có thể **được chuyển thành HTML**:

~~~text
User nhập Markdown
 -> Markdown parser
 -> HTML renderer
 -> DOM/browser
~~~

Tùy thư viện và cấu hình, Markdown có thể hỗ trợ raw HTML, links, images, custom extensions hoặc plugins. Vì vậy “đầu vào là Markdown” không tự chứng minh output an toàn khi được render.

Một cách thiết kế:

1. Nếu chỉ cần **plain text**, hiển thị nguyên văn bằng `textContent`.
2. Nếu cần Markdown formatting, dùng parser/render library được duy trì và **tắt raw HTML passthrough** nếu tính năng không yêu cầu.
3. **Sanitize HTML output** hoặc dùng renderer chỉ sinh các node/marks được duyệt, tùy thư viện và policy.
4. Kiểm/allowlist **link URLs và image sources** theo scheme/host/product policy.
5. Không để plugin Markdown tùy ý thực thi script/template code hoặc tạo iframe từ input chưa tin cậy.
6. Kiểm output cuối cùng trên trình duyệt thật, kể cả link encoding và nested constructs.

### Ví dụ chính sách rich text

| Thành phần | Policy gợi ý |
|---|---|
| Bold/italic/paragraph | Có thể cho phép |
| Heading/blockquote/list | Có thể cho phép theo UX |
| Link `<a href>` | Chỉ http/https hoặc relative link hợp lệ |
| Image | Nếu cho phép, dùng asset ID/proxy đã duyệt |
| Raw HTML tags | Mặc định tắt nếu không cần |
| Event handler attributes | Không cho phép |
| `style` từ user | Không cho phép trừ policy CSS rất hẹp |
| `script`, `iframe`, `object`, `embed` | Mặc định không cho phép |
| SVG/MathML | Cần policy riêng; mặc định tắt ở generic rich text |

Sanitization phải diễn ra theo **HTML parser semantics**, không phải chuỗi regex `replace("<script>", "")`. Trong một số ứng dụng, cấu trúc **rich text JSON AST** của editor có allowlist nodes/marks có thể dễ kiểm soát hơn raw HTML, nhưng renderer cuối cùng vẫn phải tuân thủ safe DOM sinks.

## 29. HTML sanitizer: điều nó làm được và những điều không bảo đảm

Các sanitizer HTML-aware như DOMPurify (khi được cài và cấu hình đúng) có thể loại những tags/attributes/schemes không phù hợp với policy.

Ví dụ kiến trúc:

~~~javascript
// Pseudocode: sanitizeHtml là một sanitizer thật đã được cấu hình.
function renderApprovedRichHtml(container, rawHtml, sanitizeHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 50_000) {
    throw new TypeError("Invalid rich HTML");
  }

  const approved = sanitizeHtml(rawHtml, {
    allowedTags: ["p", "strong", "em", "ul", "li", "a"],
    allowedAttributes: {
      a: ["href", "title", "rel"]
    },
    allowedUrlSchemes: ["http", "https"]
  });

  // Chỉ đúng nếu hàm sanitizeHtml đã thực thi policy thật.
  container.innerHTML = approved;
}
~~~

**Mã trên là interface/pseudocode, không phải API options của một thư viện cụ thể.** Các sanitizer có cú pháp config khác nhau; không copy object config này vào DOMPurify rồi giả định nó được hiểu. Phải đọc API thật và cấu hình tương thích với runtime (browser vs server-side DOM implementation).

Rủi ro còn lại:

- Sanitizer thiếu cập nhật hoặc được cấu hình allowlist quá rộng.
- Rich HTML đã sanitize sau đó bị **DOM mutation, nối raw strings hoặc decode lại**.
- Nội dung được đưa vào **attribute, script, CSS hoặc URL context** thay vì HTML fragment sink.
- Browser/parser mutation tạo cấu trúc khác dự định (*mutation-based XSS*).
- URL policy ở link/image không tương đương với product policy.
- Quyền field/resource hoặc data privacy vẫn chưa được kiểm.

Một sanitizer an toàn trong **HTML fragment context** không trở thành một “chuỗi an toàn tuyệt đối” để dùng ở mọi nơi.

## 30. SVG, MathML, iframe và uploads: đừng coi mọi markup đều là HTML text

SVG và MathML có parsing rules/attributes/namespaces riêng. SVG từ upload có thể được trình duyệt xử lý khác nhau tùy cách nhúng: `<img>`, inline SVG, `<object>`, `<iframe>` hoặc direct navigation.

### Thiết kế giảm rủi ro

- Nếu chức năng chỉ cần hiển thị ảnh, ưu tiên **raster formats** hoặc image proxy/conversion service có sandbox; không nhúng raw SVG như inline HTML mà không có policy.
- Nếu buộc nhận SVG, phải có **sanitizer chuyên cho SVG**, kiểm resource URLs, event handlers, scripts, animation/foreign content và cách browser render.
- Không coi MIME type/extension `.svg` hoặc `image/svg+xml` tự chứng minh file an toàn.
- Với attachments có thể chứa HTML/SVG, cân nhắc phân phối như **download** (`Content-Disposition: attachment`) và đúng `Content-Type`, `nosniff` tùy threat model.
- Nếu phải hiển thị HTML tài liệu chưa tin cậy, dùng **iframe sandbox/isolated origin với capability restrictions** thay vì nhúng trực tiếp vào DOM chính. Sandbox phải được cấu hình theo nhu cầu, không bật `allow-scripts`/`allow-same-origin` tùy tiện.

**Output encoding cho HTML text không phải bảo vệ đầy đủ cho một file/DOM subtree có khả năng chứa ngôn ngữ thực thi.** Khi product cho phép nội dung chủ động (*active content*), cần mô hình cô lập.

## 31. HTTP headers và filename khi tải xuống: context khác HTML

Một API tạo file download:

~~~http
Content-Disposition: attachment; filename="report.csv"
~~~

Nếu dùng raw display name vào response header bằng concatenation, ký tự CR/LF, quotes, backslash, Unicode và độ dài có thể gây lỗi parsing/header injection hoặc tên tải xuống bị thay đổi.

### Không dùng HTML encoder cho header

~~~javascript
// Không phải giải pháp đúng:
const downloadName = escapeHtmlText(rawFileName);
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + downloadName + '"'
);
~~~

HTML entity encoding không tuân theo grammar của `Content-Disposition`. Nên dùng thư viện/builder chuẩn cho header, bao gồm **RFC-compatible filename parameter encoding**, xử lý fallback `filename` và `filename*` khi phù hợp, cùng kiểm control characters, length và filename display policy.

### Tách storage key và tên tải xuống

~~~text
storageKey: tenant-42/objects/2abf0c.bin
displayName: Báo cáo tháng 11.csv
download header: được serializer của HTTP framework tạo an toàn
~~~

Không dùng raw `displayName` làm đường dẫn trên máy chủ, và không xem tên được lấy từ DB là trusted header fragment. Kiểm quyền resource trước khi download; `Content-Disposition` serialization không tự cấp quyền.

## 32. CSV, logs và email: cùng dữ liệu, context khác

Nếu user nhập:

~~~text
=SUM(1,1)
~~~

thì giá trị này có thể được hiển thị an toàn bằng `textContent` trong web, nhưng nếu xuất thành CSV rồi mở trong spreadsheet, nó có thể được diễn giải như **công thức** theo ứng dụng và cấu hình. Đây là ranh giới *CSV/formula injection* khác HTML XSS.

Biện pháp:

- Tạo CSV bằng serializer chuẩn, kiểm dữ liệu cell bắt đầu bằng các dấu công thức theo threat model và spreadsheet clients được hỗ trợ.
- Áp dụng một **CSV/spreadsheet-safe cell policy** phù hợp môi trường; không tự xem quote trong CSV là đủ để ngăn formula evaluation.
- Log bằng structured logger với bounded fields, tránh CR/LF/control characters tạo record giả.
- Với email HTML body, escape dữ liệu theo **HTML context của email template**, không dùng HTML encoding cho plain-text body.
- Với email links, áp dụng URL destination policy; với header `Subject` và addresses, dùng thư viện mail serialization, không concat raw user fields.

Một string “đã HTML-encoded” không bảo vệ CSV formulas, log boundaries hoặc email headers. Mỗi hệ thống downstream có **parser và semantics riêng**.

## 33. Unicode, normalization và entity decoding

Các vấn đề thường gặp:

- Một chuỗi có thể chứa Unicode combining marks, emoji, right-to-left control characters hoặc các dấu nhìn giống ký tự khác (*confusables*).
- HTML character references như `&lt;` được **HTML parser** giải mã trong text/attribute contexts theo các rules cụ thể.
- URL percent-encoding như `%2F` được **URL/router** xử lý, không phải HTML entity decoding.
- JavaScript string escapes như `\\u003c` thuộc **JavaScript/JSON grammar**, không có cùng tác dụng với `&lt;`.
- CSS escapes thuộc **CSS parser**, không phải URL decoding.

### Canonicalization không thay output encoding

Nếu business cần so sánh username/ID theo dạng chuẩn, chọn Unicode normalization policy rõ ràng cho **định danh hoặc so sánh**. Không tự normalize mọi nội dung văn bản người dùng, vì có thể thay đổi ý nghĩa hoặc cách hiển thị.

Không áp dụng một bước `decodeURIComponent` hay HTML entity decode **sau khi đã validate** rồi chuyển kết quả sang sink có parser khác mà không revalidate. Dữ liệu sau biến đổi có thể mang syntax mà validation ban đầu chưa thấy.

### Ví dụ hai dạng encoding không thể hoán đổi

~~~text
HTML text source: &lt;demo&gt;
URL query value:   %3Cdemo%3E
JSON string value: "<demo>"
JS string literal: "\u003cdemo>"
~~~

Những chuỗi trên có thể biểu diễn nội dung liên quan, nhưng **được giải mã bởi những parser khác nhau**. Chúng không phải bộ lọc an toàn có thể dùng thay nhau.

## 34. Double encoding, double decoding và “đã sanitize từ trước”

Nếu dữ liệu đã HTML-escaped một lần:

~~~text
Original: <i>Hi</i>
Encoded:  &lt;i&gt;Hi&lt;/i&gt;
~~~

Đưa nó vào hàm HTML encoder **lần nữa**:

~~~text
&amp;lt;i&amp;gt;Hi&amp;lt;/i&amp;gt;
~~~

Trình duyệt có thể hiển thị `&lt;i&gt;Hi&lt;/i&gt;` thay vì `<i>Hi</i>` theo semantics của text. Double encoding thường làm sai UX/data representation; nếu một downstream developer “sửa hiển thị” bằng cách decode rồi nhúng `innerHTML`, có thể mở lại XSS.

### Một quy tắc pipeline đáng tin

1. **Phân loại dữ liệu** là plain text, URL, rich HTML, CSS token hay structured object.
2. Lưu/trao đổi nó ở dạng đúng của loại đó, không biến mọi value thành HTML-safe string.
3. Mỗi consumer kiểm quyền và **chọn sink/encoder cho context hiện tại**.
4. Không decode kết quả “đã an toàn” theo một grammar khác rồi coi an toàn tiếp.
5. Nếu rich HTML đã được sanitize, gắn policy/version và không tự mutate cấu trúc sau đó.

Đây là lý do **encode tại output** thường đáng tin hơn “sanitize rồi HTML-encode toàn bộ input ngay khi nhận” khi ứng dụng có nhiều loại output (web, JSON, PDF, CSV, mobile).

## 35. Content Security Policy (CSP) là defense in depth, không phải encoder

CSP cho phép ứng dụng khai báo chính sách nguồn mà trình duyệt được phép tải hoặc thực thi. Một cấu hình CSP phù hợp có thể giảm tác động của XSS trong một số ngữ cảnh, đặc biệt khi hạn chế inline scripts, script origins và object embeds.

Ví dụ **khung chính sách minh họa**, không phải một CSP có thể triển khai nguyên xi cho mọi ứng dụng:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REQUEST_NONCE'; object-src 'none'; base-uri 'self'
~~~

`REQUEST_NONCE` phải là nonce đủ ngẫu nhiên, được tạo **mới cho từng response** và được gắn vào các scripts được phép theo chính sách. Nó không phải một string cố định hay placeholder có thể copy vào production.

### CSP giúp gì?

- Hạn chế nguồn script có thể thực thi.
- Chặn nhiều mẫu inline script/event handler không được cấp phép.
- Hạn chế `object` embeds và `base` tag thông qua directives phù hợp.
- Có thể hỗ trợ đánh giá quá trình migrate khỏi các inline JavaScript sinks.

### CSP không giải quyết điều gì?

- Không tự encode data trong HTML text/attribute.
- Không làm `innerHTML = raw` trở thành một API an toàn để render rich text.
- Không thay URL scheme validation, field authorization hay server-side SQL parameterization.
- Không tự chặn tất cả DOM XSS, logic attacks hoặc nội dung độc hại trong một script nguồn đã được cho phép.
- Không thay sanitizer của editor hoặc giới hạn resource/attachment.

**CSP phải được thiết kế theo app và kiểm thử trên browser thật**. Không dùng `unsafe-inline` tùy tiện rồi cho rằng vẫn có bảo vệ tương đương với chính sách dùng nonce/hash phù hợp.

## 36. Trusted Types: kiểm soát một số DOM injection sinks

**Trusted Types** là một browser security feature cho phép yêu cầu ứng dụng truyền các **typed trusted values** vào một số DOM injection sinks thay vì string raw, khi browser hỗ trợ và CSP được cấu hình.

Ví dụ ý tưởng:

~~~javascript
// Pseudocode: policy name và sanitizer phải được security review.
const richTextPolicy = trustedTypes.createPolicy("rich-text", {
  createHTML(input) {
    return approvedHtmlSanitizer(input);
  }
});

const trustedHtml = richTextPolicy.createHTML(rawRichText);
richContainer.innerHTML = trustedHtml;
~~~

Điểm an toàn **không đến từ tên `TrustedHTML` tự nó**, mà đến từ policy `approvedHtmlSanitizer` thực sự hạn chế HTML theo allowlist. Nếu policy đơn giản trả lại raw input, cơ chế type chỉ giúp hợp thức hóa dữ liệu nguy hiểm.

### Khi dùng Trusted Types

1. Liệt kê các sinks như `innerHTML`, `outerHTML`, dynamic script sinks mà feature/browser kiểm soát.
2. Chọn `require-trusted-types-for 'script'` qua CSP khi phù hợp và được hỗ trợ.
3. Quản lý danh sách policy names và code tạo policies.
4. Không tạo generic policy “trust everything” để bỏ qua lỗi.
5. Kết hợp sanitizer, text sinks, CSP, tests và browser support detection/fallback theo threat model.

Trusted Types **không phải một chuẩn output encoding cho mọi API, URL hoặc CSS value**; nó giảm bề mặt truyền string tới một số browser sinks.

## 37. Stored XSS và second-order output encoding

Một chuỗi có thể được lưu như dữ liệu và chỉ trở thành nguy hiểm khi hiển thị ở trang khác:

~~~text
User A gửi comment
  -> API lưu comment trong database
  -> dashboard admin lấy comment qua JSON
  -> frontend dùng innerHTML để vẽ comment
  -> HTML parser diễn giải dữ liệu như markup
~~~

Đây là ranh giới **stored XSS/second-order injection**: không nhất thiết có lệnh thực thi ở thời điểm lưu; nguy cơ xuất hiện khi dữ liệu được đưa vào output sink sau này.

### Không được tin dữ liệu chỉ vì ở DB

Các trường hợp:

- Tên người dùng/nhà cung cấp trong trang admin.
- Dòng trạng thái nhập từ webhook và hiện trong email HTML.
- Stack trace hoặc lỗi backend phản chiếu raw request fields.
- Mô tả attachment trong ticket.
- Báo cáo sinh từ dữ liệu CRM.
- Chuỗi do AI assistant sinh và được hiển thị trong UI.
- Rich text được migrate từ sanitizer policy cũ.

Phải kiểm quyền trước khi lấy dữ liệu và render an toàn **ở mỗi consumer**. Một field chỉ chứa HTML text ở trang A có thể được đưa vào `href` ở trang B; cần **URL policy** tại trang B, không tin rằng trang A đã từng escape HTML.

## 38. Context-aware rendering và quy tắc “typed data”

Một hệ thống lớn có thể giảm nhầm lẫn bằng cách phân loại data types ở tầng ứng dụng:

~~~text
PlainText              -> textContent / HTML text escaping
ApprovedExternalUrl    -> validated URL -> href
ApprovedImageAssetId   -> server URL builder -> src
ApprovedHexColor       -> style.color
ApprovedRichHtml       -> sanitized HTML fragment -> trusted HTML sink
OpaqueFileId           -> authorized storage lookup, not raw file path
~~~

Các “types” này có thể là types/constructors, validators hoặc DTO conventions; chúng không bắt buộc phải là class riêng. Điều quan trọng là **đừng đặt tất cả chúng thành `string` rồi dùng một hàm `escape` chung**.

Ví dụ JavaScript kiểu factory:

~~~javascript
function approvedExternalUrl(input) {
  return Object.freeze({
    value: requireExternalHttpsUrl(input)
  });
}

function renderLink(anchor, approved, label) {
  // Chỉ gọi từ application flow đã kiểm source/authorization.
  anchor.href = approved.value;
  anchor.textContent = label;
}
~~~

Ví dụ chưa phải một **security type system không thể bị giả mạo**: JavaScript có thể tạo một object `{value: ...}` từ nơi khác. Trong codebase thật, dùng module-private classes/brands hoặc validation ngay tại sink để tránh tin chỉ dựa vào shape. Bất kể giải pháp nào, URL policy/field authorization vẫn cần được kiểm.

## 39. Template review: truy vết *source → parser → sink*

Khi review một đoạn code như:

~~~javascript
const html =
  '<a href="' + account.link + '">' +
  account.displayName +
  "</a>";
~~~

đừng trả lời “encode cả hai values bằng `escapeHtmlText`” rồi kết thúc. Hai values có **vai trò khác nhau**:

1. `account.link`: trước tiên phải qua **URL policy** và được serialise trong quoted attribute, hoặc dùng DOM `anchor.href = approvedUrl`.
2. `account.displayName`: hiển thị như **HTML text node**, nên dùng `textContent` hoặc template autoescape.

Thiết kế lại:

~~~javascript
function renderAccountLink(container, account) {
  const a = document.createElement("a");
  a.href = requireExternalHttpsUrl(account.link);
  a.textContent = account.displayName;
  container.replaceChildren(a);
}
~~~

Nếu product không cho link external mà chỉ link tới profile nội bộ, còn tốt hơn:

~~~javascript
function profilePath(profileId) {
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(profileId)) {
    throw new TypeError("Invalid profile ID");
  }
  return "/profile/" + encodeURIComponent(profileId);
}
~~~

**Không đổi bài toán thành một regex chặn các dấu `<`, `>` trong mọi dữ liệu.** Người dùng có thể nhập các ký tự đó hợp lệ trong tên ghi chú, và validation kiểu dữ liệu không thay safe output handling.

## 40. Unit tests: HTML text và DOM text sinks

Các hàm `escapeHtmlText` và `showCustomerName` đã được mô tả ở mục 5–6. Dùng `node:test` và `assert` kiểm HTML escaping:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import { escapeHtmlText } from "./output-context.js";

test("HTML text encoder preserves text while escaping markup", () => {
  const raw = '<b title="a&b">Lan</b>';
  const encoded = escapeHtmlText(raw);

  assert.equal(
    encoded,
    "&lt;b title=&quot;a&amp;b&quot;&gt;Lan&lt;/b&gt;"
  );
  assert.equal(encoded.includes("<b"), false);
});

test("HTML text encoding rejects non-string input contract", () => {
  for (const value of [null, 12, false, {}, []]) {
    assert.throws(() => escapeHtmlText(value), TypeError);
  }
});

test("ampersand is escaped before other replacements", () => {
  assert.equal(escapeHtmlText("&lt;"), "&amp;lt;");
  assert.equal(escapeHtmlText("A&B"), "A&amp;B");
});
~~~

Test `&lt;` thành `&amp;lt;` chỉ chứng minh hàm đang **escape một string nguyên bản** đúng cách, không chứng minh việc encode lặp lại là chiến lược tốt. Ở application flow, không gọi encoder nhiều lần trên dữ liệu đã encoded; dùng plain text + safe DOM APIs nếu có thể.

### Test DOM text sink bằng môi trường DOM

Với `jsdom` hoặc browser test environment:

~~~javascript
// Pseudocode test: document được cấp bởi test DOM environment.
const host = document.createElement("div");
const raw = '<img src="invalid" onerror="alert(1)">';
host.textContent = raw;

console.assert(host.textContent === raw);
console.assert(host.querySelectorAll("img").length === 0);
~~~

Test này chỉ tạo **text node**. Không chạy đoạn mã trong `onerror`; mục tiêu là chứng minh chuỗi không được parse thành element.

## 41. Unit tests: URL, path segment, attribute và CSS

Các functions `requireExternalHttpsUrl`, `fileDownloadPath`, `requireHexColor` là những policy helpers đã trình bày:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("only HTTPS URLs with no credentials pass this policy", () => {
  const approved = requireExternalHttpsUrl(
    "https://example.test/docs?q=a%26b"
  );
  assert.equal(new URL(approved).protocol, "https:");

  for (const value of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///etc/hosts",
    "http://example.test",
    "/relative/path",
    "https://alice:secret@example.test/",
    "not a URL",
    "",
    null
  ]) {
    assert.throws(() => requireExternalHttpsUrl(value));
  }
});

test("query parameter encoding preserves URL structure", () => {
  const url = new URL("/search", "https://example.test");
  const raw = "a&b?c#d";
  url.searchParams.set("q", raw);

  assert.equal(url.pathname, "/search");
  assert.equal(url.searchParams.get("q"), raw);
  assert.equal(url.search, "?q=a%26b%3Fc%23d");
});

test("file ID maps to a single route segment", () => {
  assert.equal(
    fileDownloadPath("file_42"),
    "/files/file_42/download"
  );
  for (const invalid of [
    "../secret", "a/b", "..", ".", "%2F", "/etc/passwd", ""
  ]) {
    assert.throws(() => fileDownloadPath(invalid));
  }
});

test("CSS property policy accepts exact hex color only", () => {
  assert.equal(requireHexColor("#a1B2c3"), "#a1B2c3");
  for (const invalid of [
    "red", "url(https://example.test/x)",
    "#12", "#abc", "blue; position:fixed",
    "", null
  ]) {
    assert.throws(() => requireHexColor(invalid));
  }
});
~~~

**Giới hạn:** đây là policy cho một external link bất kỳ qua HTTPS và một route file ID có grammar hẹp. Nếu app chỉ được link tới trusted domain, thêm **hostname allowlist** và tests cho suffix/prefix confusables. Tests không thay kiểm URL behavior của các HTML attributes khác nhau như `srcset`, `formaction` hoặc `background-image`.

## 42. Unit tests: JSON an toàn khi nằm trong HTML script

Với `serializeJsonForHtmlScript` ở mục 16:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("JSON is round-tripped without literal script end tokens", () => {
  const raw = {
    description: "</script><b>demo</b>",
    angle: "<",
    unicode: "\u2028\u2029"
  };

  const serialized = serializeJsonForHtmlScript(raw);

  assert.equal(serialized.includes("<"), false);
  assert.equal(serialized.toLowerCase().includes("</script"), false);
  assert.equal(serialized.includes("\u2028"), false);
  assert.equal(serialized.includes("\u2029"), false);
  assert.deepEqual(JSON.parse(serialized), raw);
});

test("HTML entity escaping is not JSON script serializer", () => {
  const raw = { text: '<span title="test">hi</span>' };
  const json = JSON.stringify(raw);
  const wronglyEscaped = escapeHtmlText(json);

  // Dữ liệu đã không còn là JSON string hợp lệ trong script raw-text.
  assert.throws(() => JSON.parse(wronglyEscaped));

  const safeJson = serializeJsonForHtmlScript(raw);
  assert.deepEqual(JSON.parse(safeJson), raw);
});

test("script serializer rejects non-serializable top-level value", () => {
  assert.throws(
    () => serializeJsonForHtmlScript(undefined),
    TypeError
  );
});
~~~

**Test quy định riêng việc nhúng JSON vào HTML script context**. Không dùng kết quả `serializeJsonForHtmlScript` để tự động chèn vào HTML text, URL attributes hoặc CSS values. Khi gửi standalone HTTP JSON, `JSON.stringify` hoặc framework JSON serializer phù hợp là ranh giới chính; frontend vẫn phải render dữ liệu vào safe sinks.

### Đừng suy từ `JSON.parse` rằng object an toàn ở mọi nơi

Sau khi parse:

~~~javascript
const state = JSON.parse(serialized);
element.textContent = state.description; // Text sink.
// element.innerHTML = state.description; // Không làm với raw value.
~~~

Giá trị `state.description` được khôi phục nguyên nghĩa và **vẫn chưa tin cậy** nếu sau này được đưa vào HTML parser.

## 43. Unit tests: template autoescape và raw HTML bypass

Các templates có thể được kiểm ở cấp rendering, không chỉ kiểm một helper `escapeHtmlText`.

### Test case mẫu

Input:

~~~text
Tôi thích <strong>HTML</strong> & "quotes"
~~~

Đối với một field **plain text**, assertion phải kiểm:

1. HTML source hoặc DOM text giữ nguyên **nội dung người dùng**.
2. Không tạo element `strong` từ string user.
3. Không tạo `script`, `img` hoặc handler từ data.
4. Không xuất hiện literal `&lt;` trên UI do pre-encode trước text sink.
5. Các template routes khác nhau (admin, email HTML, public profile) đều dùng safe context.

Đối với một field **approved rich HTML**, assertion khác:

1. Những tags được cho phép như `strong`, `em` vẫn có thể render.
2. Event handlers, dangerous URLs, disallowed iframe/SVG/script không còn sau sanitize.
3. Link URLs sau sanitize phù hợp URL scheme/destination policy.
4. Nội dung không bị nối thêm raw HTML sau sanitize.
5. UI không dùng raw HTML field để tạo `onclick`, `style` hoặc JS source.

### Không dùng snapshot làm bằng chứng duy nhất

Snapshot tests có thể bắt regression của HTML output string, nhưng không kiểm thực sự browser parse ra element nào, có side effect nào và CSP/Trusted Types có hoạt động hay không. Kết hợp **DOM assertions** trong browser test và kiểm ở cả những routes dùng cùng dữ liệu.

## 44. Playwright E2E: kiểm DOM thực, không chỉ HTML source

Khi ứng dụng hiển thị dữ liệu lên browser, phải kiểm **DOM structure sau khi parse**. Ví dụ dùng `@playwright/test` trên một fixture page do test sở hữu:

~~~javascript
import { test, expect } from "@playwright/test";

test("untrusted text remains text, not a DOM element", async ({ page }) => {
  await page.setContent('<div id="customer-name"></div>');

  const raw = '<img src="invalid" onerror="alert(1)">';
  await page.locator("#customer-name").evaluate(
    (element, value) => {
      element.textContent = value;
    },
    raw
  );

  await expect(page.locator("#customer-name")).toHaveText(raw);
  await expect(page.locator("#customer-name img")).toHaveCount(0);
  await expect(page.locator("#customer-name script")).toHaveCount(0);
});

test("approved URL is a link, label remains text", async ({ page }) => {
  await page.setContent('<div id="host"></div>');

  await page.locator("#host").evaluate((host) => {
    const a = document.createElement("a");
    a.href = "https://example.test/docs";
    a.textContent = "<b>Docs</b>";
    host.appendChild(a);
  });

  const link = page.locator("#host a");
  await expect(link).toHaveAttribute(
    "href",
    "https://example.test/docs"
  );
  await expect(link).toHaveText("<b>Docs</b>");
  await expect(page.locator("#host b")).toHaveCount(0);
});
~~~

Hai tests này **không cần chạy XSS payload**: chỉ xác minh browser DOM không tạo nodes ngoài mong muốn. Với ứng dụng thật, nên test routes/thành phần đang dùng và cả dữ liệu stored (tạo record bằng API test, đọc lại bằng UI).

### E2E cho JSON embedded script

Trong E2E fixture, tạo HTML có `<script type="application/json">` bằng helper `serializeJsonForHtmlScript`. Kiểm:

1. Sau `page.setContent`, phần tử script vẫn tồn tại và có thể được `JSON.parse(element.textContent)`.
2. Data string vẫn chứa nguyên ký tự `<` và dấu quotes theo nội dung gốc.
3. Không xuất hiện một phần tử `b`/HTML ngoài vùng dữ liệu do literal `</script>` bị parse trước.
4. Client render content vào `textContent`, không biến nó thành HTML.

### E2E cho rich HTML

Nếu product cho phép một số markup, test **đúng loại dữ liệu được cho phép**: bold có thể được hiển thị như markup nhưng `onerror`, scripts, disallowed elements, unsafe href schemes phải bị bỏ/neutralize. Bảo đảm test **kiểm thẳng HTML sanitizer thực tế** chứ không mock bỏ qua lớp cần đánh giá.

**Không thử khai thác lên production**. Dùng test page/fixture cô lập và assertion DOM; nếu đánh giá CSP/Trusted Types, test trong browser/version chính thức hỗ trợ feature và với response headers thực tế.

## 45. Ma trận kiểm thử encode theo output context

| ID | Dữ liệu/ngữ cảnh | Kỳ vọng |
|---|---|---|
| OE-01 | HTML text chứa `<b>` | Người dùng thấy dấu `<`, không tạo `b` element |
| OE-02 | HTML text chứa `&` | Được biểu diễn như dữ liệu, không entity bất ngờ |
| OE-03 | HTML text chứa dấu nháy kép/đơn | Không đổi cấu trúc output |
| OE-04 | `textContent` với HTML-looking text | Không tạo DOM markup |
| OE-05 | `createTextNode` với raw text | Không HTML parsing |
| OE-06 | Pre-encode rồi `textContent` | Test phát hiện double-encoded UI |
| OE-07 | Quoted `title` có dấu `"` | Không thoát attribute |
| OE-08 | `data-*` có newline/Unicode | Safe insertion, downstream consumer kiểm riêng |
| OE-09 | Unquoted attribute với whitespace | Không dùng user content ở unquoted context |
| OE-10 | Dynamic attribute name `onclick` | Reject theo exact allowlist |
| OE-11 | Dynamic tag name từ user | Reject hoặc map enum sang component |
| OE-12 | `href` là HTTPS URL | Chấp nhận theo policy |
| OE-13 | `href` là `javascript:` | Reject dù attribute được HTML-escaped |
| OE-14 | `href` là `data:` | Reject nếu URL policy không cấp |
| OE-15 | URL có credentials | Reject nếu policy không cấp |
| OE-16 | URL trusted-prefix lookalike host | Hostname allowlist phải xử lý đúng |
| OE-17 | URL query chứa `&?=#` | `URLSearchParams` giữ đúng một parameter |
| OE-18 | URL path ID chứa `/`, `..` | Reject theo opaque-ID grammar |
| OE-19 | URL query đã percent-encoded | Không tự decode/encode sai thứ tự |
| OE-20 | `srcset` chứa nhiều candidates | Builder/allowlist cho từng URL, không single-URL sanitizer |
| OE-21 | `formaction` từ user | Không cho tự chọn endpoint ngoài quyền |
| OE-22 | Dynamic `style` raw string | Reject hoặc thay bằng typed property |
| OE-23 | CSS color `#a1B2c3` | Allowlist chấp nhận |
| OE-24 | CSS color kèm declaration khác | Reject |
| OE-25 | CSS selector ID chứa dấu đặc biệt | `CSS.escape` hoặc `getElementById` |
| OE-26 | CSS `url(...)` từ user | URL/property policy độc lập |
| OE-27 | JSON API response chứa `<` | JSON serializer bảo toàn string |
| OE-28 | JSON data đưa vào `textContent` | Không HTML parsing |
| OE-29 | JSON raw chứa `</script>` nhúng `<script>` | HTML-safe JSON serializer bắt buộc |
| OE-30 | HTML-safe JSON đã nhúng | `JSON.parse` khôi phục value chính xác |
| OE-31 | HTML-escaped JSON trong `<script>` | Test phát hiện JSON không parse được/hiển thị sai |
| OE-32 | `onclick="f(USER_DATA)"` | Không nhúng user data vào JS handler |
| OE-33 | `javascript:` href có user input | Không dùng sink này |
| OE-34 | `eval`/dynamic Function với data | Loại bỏ code-evaluation sink |
| OE-35 | React JSX text interpolation | Không tạo HTML tag từ string |
| OE-36 | React `dangerouslySetInnerHTML` với raw user HTML | Không cho raw; sanitizer policy |
| OE-37 | React URL prop từ user | URL scheme/destination policy riêng |
| OE-38 | Vue `{{value}}` | Text escaping hoạt động |
| OE-39 | Vue `v-html` với raw string | Không render raw nếu chưa sanitized |
| OE-40 | Angular `[innerHTML]` và bypass API | Không cấp trust bằng bypass cho raw user HTML |
| OE-41 | Svelte `{@html}` | Rich HTML policy trước khi dùng |
| OE-42 | Handlebars `{{...}}` vs `{{{...}}}` | Không bypass escape ngoài approved HTML |
| OE-43 | Jinja2 `|safe` trên untrusted string | Không sử dụng trực tiếp |
| OE-44 | Django `safe` hoặc autoescape disabled | Review/restore đúng context |
| OE-45 | Thymeleaf `th:text` vs `th:utext` | Chọn đúng loại nội dung |
| OE-46 | Markdown cho raw HTML | Disable passthrough/sanitize output |
| OE-47 | Markdown link dùng unsafe scheme | URL policy của renderer chặn |
| OE-48 | Rich HTML có event handler | Sanitizer loại handler |
| OE-49 | Rich HTML có disallowed iframe/SVG | Sanitizer/sandbox xử lý theo policy |
| OE-50 | HTML đã sanitize rồi bị nối thêm raw markup | Test phát hiện cấu trúc mới ngoài allowlist |
| OE-51 | SVG upload được inline vào DOM | Không làm nếu thiếu SVG-specific policy |
| OE-52 | HTML document chưa tin cậy trong iframe | Sandbox/isolated-origin policy |
| OE-53 | `Content-Disposition` filename chứa CRLF | Header serializer xử lý/từ chối |
| OE-54 | UTF-8 download filename | Serializer tạo đúng header syntax |
| OE-55 | CSV cell bắt đầu như formula | Spreadsheet-safe cell policy |
| OE-56 | Log message chứa newline | Structured bounded logging |
| OE-57 | HTML text được encode hai lần | Test phát hiện double-encoding UI |
| OE-58 | Percent-decoding sau validation | Revalidate/decode đúng lớp |
| OE-59 | Rich HTML trong DB của phiên bản sanitizer cũ | Reassess theo policy khi render |
| OE-60 | Comment hiển thị ở user page và admin dashboard | Mỗi sink dùng đúng encoding |
| OE-61 | CSP không cho inline script | Browser enforcement trong test |
| OE-62 | Trusted Types policy trả raw HTML | Security review từ chối |
| OE-63 | Một string `safeHtml` được dùng trong CSS/JS | Không tái sử dụng trust label xuyên context |
| OE-64 | DB record thuộc tenant khác được render đúng cách | Vẫn phải bị authorization chặn |
| OE-65 | HTML text có emoji/combining marks | Giữ Unicode khi hiển thị an toàn |
| OE-66 | API/HTML payload vượt size limit | Body/response/resource budget áp dụng |

### Cách diễn giải kết quả test

- Với **text output**, kiểm dữ liệu hiển thị **giống giá trị gốc** nhưng không có markup ngoài mong muốn.
- Với **attribute/URL**, kiểm vừa **không có attribute mới** vừa **URL/semantics được cấp phép**.
- Với **rich HTML**, kiểm tags/attributes được phép còn tồn tại và những capabilities không được phép bị loại.
- Với **stored data**, kiểm từng consumer thực sự dùng đúng sink, không chỉ lúc input được lưu.
- Với **CSP/Trusted Types**, kiểm tác động trong browser được hỗ trợ, không chỉ snapshot response header.
- Với **authorization**, không cho dữ liệu trái quyền đi tới trình duyệt dù output encoding có hoàn hảo.

## 46. Những hiểu lầm dễ gây lỗi output encoding

| Hiểu lầm | Vì sao sai | Cách đúng hơn |
|---|---|---|
| “HTML escape là đủ cho mọi thứ” | JavaScript, CSS, URL và headers có grammar khác | Chọn encoder theo output sink |
| “Input đã validated thì không cần encode” | Dữ liệu hợp lệ vẫn chứa ký tự markup | Validation + context-specific output |
| “Cứ encode ngay khi lưu DB” | Nhiều consumers/sinks; double encoding | Lưu typed data; encode lúc render |
| “`innerHTML` tự escape” | Nó yêu cầu HTML parser diễn giải string | `textContent` hoặc trusted sanitizer |
| “`setAttribute` luôn an toàn” | Event/URL/style attributes vẫn có semantics | Chỉ dùng thuộc tính đã duyệt |
| “Escape dấu `<` là đủ trong attribute” | Quotes có thể kết thúc attribute | Quoted attribute + attribute encoder |
| “Quoted attribute giúp mọi URL an toàn” | URL scheme có thể nguy hiểm | URL allowlist/validation |
| “`encodeURI` chống XSS trong `href`” | Không chặn scheme/destination không được phép | URL policy + attribute serialization |
| “`encodeURIComponent` ngăn path traversal” | Dot segments/decoder/filesystem khác | Opaque ID, route/path authorization |
| “`JSON.stringify` đủ cho JSON trong HTML script” | `</script>` kết thúc raw-text element | HTML-safe JSON serializer |
| “HTML entities được decode trong script content” | Script là raw-text parsing context | Dùng JSON/script serializer |
| “JS string escaping xử lý luôn HTML script tag” | HTML parser chạy trước JS parser | Tránh inline JS, HTML script-boundary encoding |
| “Dùng inline `onclick` với JSON stringify là ổn” | Nhiều grammar lồng nhau | `addEventListener` với data riêng |
| “React/Vue/Angular tự chặn mọi XSS” | Có raw HTML/DOM bypass và URL sinks | Framework-safe binding + review bypass |
| “Một string được tên `SafeString` là đã sanitized” | Safe marker thường bỏ escape | Chỉ mark từ trusted policy |
| “Dùng regex xóa `<script>` là sanitizer” | HTML parsing quá phức tạp | HTML-aware sanitizer |
| “Markdown không phải HTML nên an toàn” | Renderer có thể cho raw HTML/links | Markdown policy + sanitizer |
| “SVG là image nên luôn vô hại” | Cách nhúng và active content khác nhau | SVG-specific policy/isolation |
| “CSP thay mọi output encoding” | Không chặn tất cả logic/DOM/sink bugs | Defense in depth |
| “Trusted Types policy nhận raw string vẫn an toàn” | Policy có thể hợp thức hóa dữ liệu nguy hiểm | Dùng sanitizer và policy review |
| “HTML encode bảo vệ CSV formula” | Spreadsheet parser có grammar khác | CSV-specific cell safety |
| “Tên file HTML-escaped an toàn trong header” | HTTP header grammar khác HTML | Header serialization |
| “Đã sanitize rich HTML thì được dùng trong CSS” | Trust chỉ đúng HTML fragment context | Revalidate/convert theo sink mới |
| “XSS không xảy ra nếu dữ liệu đã đi qua database” | Second-order rendering vẫn có sink nguy hiểm | Mọi consumer dùng output policy |
| “Output encoding ngăn user đọc tenant khác” | Nó không kiểm quyền tài nguyên | Authorization riêng |

## 47. Checklist code review: Encode theo output context

### A. Nguồn dữ liệu và data contract

1. Giá trị được lấy từ form, query string, database, webhook, queue, file import hay third-party API?
2. Có ai ngoài server có thể sửa giá trị này lúc đầu hoặc trong vòng đời dữ liệu không?
3. Field này là **plain text, URL, filename, image asset ID, rich HTML, CSS token hay structured object**?
4. Có giữ **dữ liệu gốc** thay vì lưu sẵn một biểu diễn HTML-escaped không?
5. Khi field đi qua DB/cache/queue, có đánh giá lại ranh giới tin cậy tại consumer không?
6. Có giới hạn length, type, format và quyền nghiệp vụ ở các tầng phù hợp không?

### B. Xác định ngữ cảnh output

7. Dữ liệu cuối cùng đi vào **HTML text**, quoted attribute, URL, script, CSS, JSON hay một ngôn ngữ khác?
8. Có đang xây HTML source bằng string concatenation không?
9. Có thể thay string HTML construction bằng **DOM text APIs hoặc framework binding** không?
10. Nếu render text, có dùng `textContent`, `createTextNode` hoặc template HTML autoescape không?
11. Có encode `&`, `<` và những ký tự đặc biệt theo đúng HTML text context không?
12. Nếu output là HTML attribute, có **quotes bao quanh value** và attribute-safe escaping không?
13. Có attribute names/tag names do user quyết định mà thiếu exact allowlist không?
14. Có dùng event handler attributes hoặc `javascript:` URLs như code sink không?
15. Có nhầm `setAttribute` cho URL/JS/CSS với textual attribute không?

### C. URL, CSS và JavaScript

16. `href`, `src`, `action`, `formaction`, `srcset` có **scheme/destination policy** đúng mục đích không?
17. URL query parameters có được xây bằng `URLSearchParams` hoặc component encoding không?
18. URL path segments có định danh grammar, kiểm quyền và encoding riêng không?
19. Có tự encode cả URL bằng `encodeURIComponent` làm hỏng semantics không?
20. Nếu backend fetch URL, có SSRF/network policy ngoài browser URL validation không?
21. Có raw CSS string hoặc `style` từ user mà thiếu property allowlist không?
22. Dynamic CSS selectors có dùng `CSS.escape` đúng vị trí hoặc API không cần selector không?
23. Có dữ liệu trong JavaScript source, `eval`, `Function`, `setTimeout` string, inline handler không?
24. JSON trong `<script>` có được serialize theo **JSON và HTML script raw-text contexts** không?
25. Có `</script>` hoặc HTML comment marker lọt qua serializer JSON embedding không?
26. Sau `JSON.parse`, dữ liệu có được đưa vào safe DOM sinks không?

### D. Framework templates và rich HTML

27. React/Vue/Angular/Svelte template có dùng binding an toàn hay chuyển sang raw HTML bypass?
28. Có `dangerouslySetInnerHTML`, `v-html`, `{@html}`, triple mustache, `|safe`, `th:utext`, native `innerHTML` không?
29. Nếu cho rich HTML, có **sanitizer HTML-aware được duy trì** và allowlist tags/attributes/URLs không?
30. Sanitizer config có thực sự phù hợp **API/version** được sử dụng không?
31. Có dùng sanitizer output trong **đúng HTML fragment context**, không coi nó an toàn trong script/URL/CSS không?
32. Có mutate, append hoặc decode raw markup **sau sanitization** không?
33. Markdown renderer có tắt hoặc lọc raw HTML và unsafe links không?
34. SVG, MathML, iframe, uploaded HTML có được xử lý bằng policy/sandbox phù hợp không?
35. Autoescape có được bật ở mọi server template cần thiết không?
36. Một template “safe” marker có thực sự được tạo chỉ từ trusted sanitizer/policy không?

### E. HTTP, output khác và defense in depth

37. `Content-Disposition`/HTTP headers có được tạo bằng serializer riêng, không HTML escaping không?
38. Nếu xuất CSV, có kiểm spreadsheet formula injection theo client được hỗ trợ không?
39. Nếu xuất logs/email, có encoding/serialization theo grammar của sink mới không?
40. Có cấu hình CSP thích hợp, kiểm nonce/hash đúng cách và hạn chế inline scripts khi phù hợp không?
41. Nếu dùng Trusted Types, policy có sanitize thật, không trả raw string không?
42. Có authorization theo user/tenant/field trước khi render thông tin nhạy cảm không?
43. Có rate/response size/attachment quotas cho những outputs lớn không?
44. Có phân biệt output encoding với SQL/NoSQL/OS/LDAP/XPath parameterization không?

### F. Kiểm thử và vận hành

45. Unit tests có xác minh **giữ nguyên text hiển thị** nhưng không tạo markup ngoài ý muốn không?
46. URL tests có kiểm `javascript:`, `data:`, wrong hosts, relative paths và encoded components không?
47. JSON script tests có kiểm `</script>`, Unicode, round-trip và HTML parser không?
48. Template tests có cover cả safe binding và raw HTML bypass APIs không?
49. E2E có kiểm browser DOM thay vì chỉ snapshot HTML string không?
50. Stored input có được test khi hiển thị qua **nhiều trang/contexts** không?
51. CSP/Trusted Types tests có chạy trên browser được hỗ trợ với response headers thật không?
52. Nếu phát hiện lỗi, việc sửa có loại bỏ sink nguy hiểm hoặc chọn encoder đúng, không chỉ “escape thêm một lần” không?

Checklist này là công cụ truy vết: **source nào, sink nào, parser nào, encoding/validation nào, quyền nào**. Không dùng nó thay cho việc đọc code và chạy tests của chính framework/sanitizer đang triển khai.

## 48. Bài tập tình huống: dashboard hỗ trợ khách hàng nhiều tenant

Một SaaS quản lý ticket và tài liệu. Người dùng có thể:

- Đặt tên và mô tả ticket.
- Nhập một URL website liên hệ.
- Chọn màu nhãn từ bảng màu.
- Viết Markdown cho ghi chú nội bộ.
- Tải tài liệu lên, hệ thống cho phép download.
- Nhận email HTML thông báo; nhân viên hỗ trợ đọc cùng dữ liệu trên admin dashboard.

Backend lưu JSON metadata trong database, worker gửi email và frontend React dùng một thư viện Markdown.

### Thiết kế cũ có vấn đề

~~~javascript
// SAI: trộn các context thành một HTML source string.
function unsafeTicketHtml(ticket) {
  return (
    '<h2>' + ticket.title + '</h2>' +
    '<a href="' + ticket.website + '">Website</a>' +
    '<div style="' + ticket.labelStyle + '">' +
    ticket.markdownHtml +
    '</div>'
  );
}
~~~

Đây không phải **một lỗi duy nhất** mà là nhiều trust boundaries:

1. `title` được dùng như **HTML text**, cần escaping/safe text sink.
2. `website` là **URL trong quoted attribute**, cần URL scheme/destination policy và attribute serialization.
3. `labelStyle` là **raw CSS**, cần thay bằng enum/class hoặc typed property.
4. `markdownHtml` có thể chứa **HTML fragment**, cần Markdown renderer + sanitizer/allowlist theo policy; không được coi là trusted chỉ vì đã được convert.
5. Cùng dữ liệu còn xuất hiện trong **email HTML, admin dashboard và download headers**, mỗi nơi có output rules riêng.
6. Tất cả records phải được **authorization theo tenant/role** trước khi hiển thị.

### Contract dữ liệu đề xuất

~~~json
{
  "ticketId": "ticket_73d2",
  "title": "Ghi chú <hôm nay>",
  "websiteUrl": "https://docs.example.test/guide?q=a%26b",
  "labelColor": "warning",
  "markdownSource": "**Đã xác nhận** & cần xử lý tiếp",
  "attachmentId": "file_f20a",
  "attachmentDisplayName": "Báo cáo tháng 11.csv"
}
~~~

Các fields có nhiệm vụ rõ ràng:

| Field | Loại dữ liệu | Cách sử dụng |
|---|---|---|
| `title` | PlainText | JSX text/`textContent`, email HTML autoescape |
| `websiteUrl` | URL | HTTPS/host validation, `href` binding |
| `labelColor` | Enum | Class mapping từ code |
| `markdownSource` | Markdown text | Markdown parser + trusted HTML policy |
| `attachmentId` | Opaque ID | Authorization + server download URL builder |
| `attachmentDisplayName` | Display filename | Download header serializer, text rendering |

### Frontend React an toàn hơn

~~~jsx
const LABEL_CLASSES = Object.freeze({
  default: "label-default",
  warning: "label-warning",
  success: "label-success"
});

function TicketSummary({ ticket }) {
  const cssClass = LABEL_CLASSES[ticket.labelColor];
  if (!cssClass) {
    throw new TypeError("Invalid label color");
  }

  const websiteHref = ticket.websiteUrl
    ? requireExternalHttpsUrl(ticket.websiteUrl)
    : null;

  return (
    <section>
      <h2>{ticket.title}</h2>
      <span className={cssClass}>Trạng thái</span>
      {websiteHref && (
        <a href={websiteHref} rel="noopener noreferrer">
          Website
        </a>
      )}
      <TicketMarkdown source={ticket.markdownSource} />
      <AttachmentLink fileId={ticket.attachmentId} />
    </section>
  );
}
~~~

`TicketMarkdown` và `AttachmentLink` là **components cần triển khai riêng**. `TicketMarkdown` không được nhúng raw user HTML nếu chưa sanitize; `AttachmentLink` phải tạo URL từ file ID đã kiểm và backend download phải kiểm tenant/permission. `requireExternalHttpsUrl` được định nghĩa trước đó. Nếu product có host allowlist, bổ sung vào helper.

### Email HTML và download header

Với email, template engine phải HTML-escape `title` và bất kỳ text field nào, validate URL trước khi đặt vào `href`, sanitize/render Markdown theo policy email HTML riêng nếu có. Email clients có tập tính năng và CSS support khác browsers; không copy thẳng raw user HTML từ dashboard sang email.

Với download, `attachmentId` trỏ tới object được kiểm quyền. Backend dùng **header builder** tạo `Content-Disposition` từ displayName đã được kiểm length/control chars; không HTML-encode tên rồi nối header string.

### Luồng xử lý được đề xuất

~~~mermaid
flowchart TD
    A["Input ticket + attachment metadata"] --> B["Type/length/schema validation"]
    B --> C["Auth + tenant scope"]
    C --> D["DB lưu typed data"]
    D --> E{"Output consumer?"}
    E -->|Admin web| F["React text + URL policy + Markdown sanitizer"]
    E -->|Email HTML| G["Contextual template escaping + URL policy"]
    E -->|REST JSON| H["JSON serializer"]
    E -->|Download| I["Authorized file ID + header serializer"]
    F --> J["E2E browser tests"]
    G --> K["Email render tests"]
    H --> L["JSON schema/contract tests"]
    I --> M["Header/authz tests"]
~~~

### Bộ kiểm thử bắt buộc

1. `title` chứa `<b>`, `"`, `&` và emoji được hiển thị **nguyên dạng text**, không thành HTML markup.
2. `websiteUrl` với HTTPS hợp lệ được render đúng; `javascript:` hoặc `data:` bị từ chối.
3. URL chứa `&`, `?`, `#` trong query được xây và parse không lệch component.
4. `labelColor` ngoài enum bị từ chối; raw CSS string không được đưa tới DOM.
5. Markdown bold được hiển thị theo policy, raw HTML/event handlers không còn ngoài allowlist.
6. Worker gửi email không chèn raw `title` hay `websiteUrl` vào HTML source sai ngữ cảnh.
7. `attachmentDisplayName` chứa CRLF và quotes không tạo thêm HTTP headers.
8. File ID đúng format nhưng thuộc tenant khác bị từ chối download trước streaming.
9. Record có metadata nhập từ phiên bản cũ vẫn qua safe rendering ở dashboard mới.
10. Admin dashboard không dùng `innerHTML` với plain text từ một API nội bộ.
11. JSON initial state nếu nhúng trong HTML script sử dụng HTML-safe JSON serializer.
12. CSP/Trusted Types policies không bị bypass bằng một generic trust-all helper.
13. E2E tests xác nhận browser DOM không sinh tags ngoài ý muốn từ plain text.
14. Khi cập nhật sanitizer hoặc Markdown renderer, regressions ở link/image/raw HTML được kiểm lại.
15. Logs/metrics không ghi raw HTML/text khổng lồ hoặc dữ liệu riêng tư không cần thiết.

### Tiêu chí đánh giá

Lời giải đúng phải chỉ rõ **dữ liệu nào thuộc loại nào** và **sink nào cần cách xử lý nào**. Không đạt nếu chỉ thêm `escapeHtmlText` vào mọi field, vì URL/Markdown/CSS/HTTP headers vẫn có grammar khác; cũng không đạt nếu dùng một `sanitize` chung rồi đưa kết quả sang `innerHTML` và `href` tùy ý. Bài toán hoàn thành khi mỗi consumer kiểm quyền, xử lý đúng parser context, giữ dữ liệu chính xác và có tests chứng minh không tạo hiệu ứng ngoài ý muốn.

## 49. Câu hỏi tự kiểm tra

1. **Output context** là gì và vì sao một chuỗi có thể an toàn ở text node nhưng nguy hiểm ở HTML parser?
2. Phân biệt input validation, output encoding, HTML sanitization, parameterization và authorization.
3. Vì sao dữ liệu lấy từ database hoặc service nội bộ vẫn phải được xử lý như chưa tin cậy khi render?
4. Các ký tự `&`, `<`, `>`, dấu nháy có ý nghĩa gì trong HTML text và attribute?
5. Vì sao nên dùng `textContent` thay `innerHTML` để hiển thị plain text?
6. Điều gì xảy ra nếu HTML-encode một string rồi gán cho `textContent`?
7. Vì sao không nên dùng unquoted HTML attribute với user input?
8. Quoted attribute encoding có tự bảo vệ `onclick`, `href` và `style` không?
9. Khi user chọn dynamic attribute name, tại sao phải dùng exact allowlist?
10. URL query parameter encoding khác URL path segment encoding thế nào?
11. Khi nào dùng `URLSearchParams` hoặc `encodeURIComponent`?
12. Vì sao không nên `encodeURIComponent` cho **toàn bộ URL**?
13. Tại sao HTML-escaped `href` vẫn có thể mang một scheme nguy hiểm?
14. `https:` validation có đủ để backend fetch một URL an toàn khỏi SSRF không?
15. So sánh `href`, `srcset`, `formaction` về cách browser diễn giải dữ liệu.
16. Vì sao một URL segment `..` có thể nguy hiểm ngay cả khi đã gọi `encodeURIComponent`?
17. Trình duyệt phân tích nội dung `<script>` ở HTML parser trước hay JS parser trước?
18. Vì sao HTML text escaping không phù hợp để tạo JavaScript string literal?
19. `JSON.stringify` có đủ để nhúng arbitrary JSON vào HTML `<script>` không?
20. Tại sao `</script>` trong JSON string có thể kết thúc script element, kể cả `type="application/json"`?
21. Helper HTML-safe JSON serialization thường xử lý dấu `<` theo cách nào?
22. Sau khi `JSON.parse` dữ liệu được khôi phục, có thể đưa nó trực tiếp vào `innerHTML` không?
23. Vì sao không nên nhúng object JSON vào inline `onclick`?
24. Khi nào cần CSS property allowlist thay vì HTML escape?
25. `CSS.escape` dành cho CSS identifier/selector có thay thế validation cho `style.color` không?
26. Trong React JSX, string interpolation khác `dangerouslySetInnerHTML` thế nào?
27. Trong Vue, `{{...}}` và `v-html` khác nhau ở trust boundary nào?
28. Trong Angular, vì sao không được gọi `bypassSecurityTrustHtml` với raw user HTML?
29. Trong Svelte, `{@html}` có những ràng buộc bảo mật nào?
30. Trong Handlebars, `{{...}}` khác `{{{...}}}` như thế nào?
31. `|safe` của Jinja2/Django và `th:utext` của Thymeleaf có ý nghĩa gì?
32. Vì sao không thể viết HTML sanitizer đúng bằng một regex xóa `<script>`?
33. Nếu cho phép rich HTML, các tags/attributes/URL schemes cần policy ra sao?
34. Markdown có tự an toàn khi render thành HTML không?
35. Vì sao SVG upload và iframe phải được xem là những ngữ cảnh riêng?
36. HTTP `Content-Disposition` filename có dùng HTML escaping được không?
37. CSV spreadsheet formula injection khác XSS trong HTML thế nào?
38. Vì sao nên encode dữ liệu ở output sink thay vì lưu sẵn entity-encoded text trong DB?
39. Double encoding gây vấn đề gì về UX, và vì sao việc decode để “sửa” có thể gây rủi ro?
40. Khi Unicode normalization hoặc URL decoding làm thay đổi dữ liệu, cần revalidate ở ranh giới nào?
41. CSP có thể giảm tác động XSS nhưng không thể thay những lớp bảo vệ nào?
42. Trusted Types bảo vệ dạng sink nào và tại sao một trust-all policy không đủ?
43. Stored XSS xảy ra ở bước nhập liệu hay có thể chỉ xảy ra khi trang khác render dữ liệu?
44. Tại sao một string được đặt tên `safeHtml` không tự an toàn khi đưa vào CSS/JavaScript?
45. Nếu UI cần nhận user-defined color, tại sao một enum hoặc hex-color validator phù hợp hơn raw CSS?
46. Test nào chứng minh một chuỗi HTML-looking được hiển thị như text mà không tạo DOM nodes?
47. Test nào chứng minh JSON nhúng vào script được round-trip đúng mà HTML parser không đóng script trước?
48. Vì sao snapshot HTML tests chưa đủ và cần browser DOM/E2E assertions?
49. Nếu cùng một comment hiển thị qua admin dashboard, email HTML và JSON API, mỗi consumer phải làm gì?
50. Một giải pháp mới chỉ thay raw HTML bằng `escapeHtmlText`, nhưng vẫn cho user URL tùy ý và không kiểm tenant, còn những rủi ro nào?

## Kết luận

**Encode theo output context** là nguyên tắc giữ dữ liệu không tin cậy **ở đúng vai trò dữ liệu** khi nó đi qua những bộ diễn giải khác nhau. HTML text, quoted attributes, URL components, URL destinations, JavaScript/JSON trong `<script>`, CSS values, rich HTML, HTTP headers và CSV **không dùng chung một grammar**; vì thế không thể “escape một lần, dùng ở mọi nơi”. Với plain text, ưu tiên **framework autoescaping, `textContent`, `createTextNode`**. Với attributes, dùng **quotes và attribute-safe insertion**; với URLs, kết hợp **component encoding và URL scheme/host/route policy**; với JS source, ưu tiên **loại bỏ inline code sinks**, dùng data qua JSON/DOM và HTML-safe JSON serialization khi phải nhúng script data. Với CSS, dùng **property/enum allowlist**; với rich HTML/Markdown, dùng **sanitizer HTML-aware được kiểm chứng hoặc renderer theo structured content policy**.

Hãy **lưu dữ liệu ở dạng đúng nghĩa, encode tại điểm xuất**, không tự gắn nhãn an toàn vĩnh viễn cho một string đã qua HTML escaping hay sanitizer ở context khác. Rà soát cả **data đã lưu, admin views, email templates, third-party widgets, URL attributes, downloadable files và browser DOM**, vì second-order injection thường xuất hiện ở nơi tiêu thụ sau cùng. Kết hợp output encoding với **authorization, input validation, SQL/NoSQL parameterization, CSP, Trusted Types, quotas và kiểm thử trình duyệt**, nhưng luôn hiểu mỗi lớp bảo vệ giải quyết một ranh giới khác nhau. Bằng chứng đạt yêu cầu là **dữ liệu được hiển thị chính xác, không bị diễn giải thành lệnh/markup ngoài dự định và chỉ được tiết lộ cho người có quyền**, ở mọi output context mà ứng dụng hỗ trợ.
