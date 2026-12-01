# Review encoding sink: Rà soát điểm xuất dữ liệu để phòng injection theo ngữ cảnh

## 1. Review encoding sink là gì?

**Review encoding sink** là hoạt động truy vết dữ liệu từ nơi nó được nhận, lưu hoặc biến đổi đến **điểm cuối cùng mà một interpreter xử lý dữ liệu đó**, rồi kiểm tra xem ứng dụng đã dùng **API an toàn, encoding, validation hoặc sanitization đúng với ngữ cảnh thực tế** hay chưa. Trong bảo mật ứng dụng web, những sink thường gặp gồm HTML text node, HTML attribute, URL attribute, JavaScript code/string, CSS value, DOM insertion API, rich-text renderer và template engine.

Một dữ liệu lành tính về định dạng vẫn có thể trở thành injection nếu nó bị đưa vào **vị trí cú pháp** mà trình duyệt hoặc interpreter diễn giải như mã. Ví dụ một tên hiển thị có ký tự `<` không nguy hiểm khi được dùng làm text, nhưng có thể tạo markup ngoài ý muốn nếu được nối vào `innerHTML`.

Bài thuộc chương **Output encoding** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

**Thông điệp chính:** Không hỏi đơn giản “đã escape input chưa?” mà phải hỏi **“sink thực sự là gì; parser nào tiếp nhận; escape/safe API có đúng vị trí cú pháp ấy không; và dữ liệu có đi qua một interpreter thứ hai không?”**

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **source → transforms → sink → interpreter** trong frontend, backend, templates và APIs.
2. Phân biệt **output encoding, input validation, HTML sanitization, parameterization và authorization**.
3. Nhận biết các ngữ cảnh **HTML text, HTML attribute, JavaScript string, URL, CSS, JSON-in-HTML** và sự khác nhau của chúng.
4. Phân loại DOM sinks an toàn hơn như `textContent` với các sinks cần thận trọng như `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
5. Review đúng cách auto-escaping của React, Vue, Angular, Jinja2 và các template engines khác.
6. Kiểm tra URL schemes, attribute names, rich HTML, CSP và Trusted Types như **các lớp bảo vệ khác nhau**.
7. Phát hiện double encoding, decode sai thứ tự, template trust boundary và stored/second-order XSS.
8. Thiết kế test matrix, code review checklist và tiêu chí nghiệm thu cho một sink.

## 2. Mô hình source → transform → sink

~~~mermaid
flowchart LR
    A["Untrusted source: request, DB, partner, URL, postMessage"] --> B["Transforms: parse, join, format, decode, template"]
    B --> C{"Sink nhận dữ liệu"}
    C --> D["Text node: textContent / template escaped"]
    C --> E["HTML parser: innerHTML / raw template"]
    C --> F["URL parser + navigation/fetch"]
    C --> G["JS parser: inline script / event handler"]
    C --> H["CSS parser: style / stylesheet"]
    D --> I["Dữ liệu được coi là text"]
    E --> J["Cần sanitizer hoặc bỏ HTML parsing"]
    F --> K["Cần scheme/origin/path policy"]
    G --> L["Tránh code context; tách data khỏi source"]
    H --> M["Property/value allowlist và CSSOM"]
~~~

### 2.1. Source là bất kỳ dữ liệu nào chưa được chứng thực về ý nghĩa

Không chỉ form hay query parameter:

- Dữ liệu người dùng lưu trong database (**stored XSS**).
- Tên sản phẩm, review, comment hoặc profile do đối tác gửi.
- API response từ một service có quyền thấp hơn.
- Thông tin URL `location.search`, `location.hash` hoặc `document.referrer`.
- Nội dung `postMessage` từ origin chưa được xác minh.
- Lỗi và log line được đưa lên admin dashboard.
- Template source hoặc HTML fragment lấy từ CMS, plugin hoặc mô hình AI.

**Dữ liệu đã nằm trong database không tự trở thành trusted HTML.** Nguồn ban đầu và quyền chỉnh sửa mới quyết định mức độ tin cậy.

### 2.2. Transform không mặc định làm dữ liệu an toàn

Một trường có thể đi qua `JSON.parse`, `trim`, Unicode normalization, URL decoding hoặc nối chuỗi. Những thao tác này **không tự biến text thành HTML-safe, URL-safe hay JavaScript-safe**. Nếu từng bước đã encode rồi một bước khác decode, data có thể trở lại các ký tự có ý nghĩa cú pháp.

### 2.3. Sink quyết định cách xử lý

Ví dụ cùng một giá trị `displayName`:

~~~javascript
const displayName = profile.displayName;

// Text sink: không parse thành HTML.
document.querySelector("#name").textContent = displayName;

// HTML sink: input có thể bị diễn giải như markup.
document.querySelector("#name").innerHTML = displayName;
~~~

Khác biệt quan trọng không nằm ở nguồn dữ liệu mà ở **API tiếp nhận cuối cùng**.

### 2.4. Sơ đồ taint-flow khi review

~~~text
HTTP body.name
    -> validation length
    -> database users.display_name
    -> GET /profile JSON
    -> frontend state.profile.displayName
    -> template interpolation / DOM API
    -> browser HTML/JS/URL/CSS parser
~~~

Khi review, hãy ghi lại **một câu mô tả sink**: “Giá trị `displayName` cuối cùng được đưa vào `textContent` của một element `span`”, hoặc “Giá trị được nối vào `href` của anchor qua string template”. Hai mô tả đó dẫn tới hai loại bảo vệ khác nhau.

## 3. Encoding, validation, sanitization, parameterization: không đồng nghĩa

| Biện pháp | Tác dụng chính | Không bảo đảm |
| --- | --- | --- |
| **Output encoding** | Biểu diễn ký tự dữ liệu để nó không phá cú pháp trong ngữ cảnh đầu ra nhất định. | Không cấp quyền, không tự hợp lệ URL scheme. |
| **Safe DOM sink** | Đặt dữ liệu như text/value thay vì nguồn HTML/JS. | Không xác nhận URL đích hoặc business permissions. |
| **Input validation** | Từ chối loại/độ dài/giá trị ngoài data contract. | Không thay output encoding ở một sink có markup. |
| **HTML sanitization** | Biến HTML không tin cậy thành một tập markup được phép theo policy. | Không thể dùng như escaping cho SQL/JS/URL bất kỳ. |
| **SQL parameterization** | Tách SQL values khỏi SQL source. | Không tạo HTML-safe text để render ra trang. |
| **URL policy** | Giới hạn scheme/origin/path/resource được phép. | Không thay attribute encoding khi tạo HTML source bằng string. |
| **CSP / Trusted Types** | Bổ sung lớp hạn chế thực thi/đổ dữ liệu vào sinks nguy hiểm. | Không thay việc sửa data flow hoặc authorization. |
| **Authorization** | Quyết định actor có quyền truy cập/thao tác resource. | Không biến dữ liệu hợp lệ thành an toàn ở HTML sink. |

### 3.1. “Escape đầu vào một lần” là sai hướng thiết kế

Một giá trị được lưu trong database có thể được hiển thị trong **HTML text**, **HTML attribute**, **JSON response** và **CSV export**. Nếu encode theo HTML **khi ghi vào DB**, output cho JSON hoặc search có thể bị biến đổi không mong muốn; thêm một layer escaping nữa dễ tạo double encoding.

**Ưu tiên lưu dữ liệu dạng có ý nghĩa nguyên bản**, validate theo domain và **encode khi biết đích cuối cùng**. Những ngoại lệ như lưu HTML đã được sanitize cần hợp đồng rõ, versioned sanitizer policy và không tự cho HTML đó vào mọi sink khác.

### 3.2. Một phép encode chỉ có nghĩa theo một grammar

HTML entity `&lt;` giúp hiển thị dấu nhỏ hơn trong HTML text, nhưng không có ý nghĩa bảo vệ giá trị trước một SQL parser; URL percent encoding cũng không phải JavaScript string escaping. Không gán nhãn `isSanitized` chung cho string rồi cho phép đi mọi nơi.

## 4. Bảng phân loại encoding sink

| Vị trí cuối | Ví dụ | Lựa chọn ưu tiên | Cảnh báo |
| --- | --- | --- | --- |
| HTML text | `<p>TEXT</p>` | Framework auto-escape hoặc `textContent`. | Không nối vào `innerHTML`. |
| HTML attribute đã trích dẫn | `title="VALUE"` | Template attribute encoding hoặc DOM property/attribute API cho tên attr cố định. | Không xây attribute name từ input; tránh event attrs. |
| URL-bearing attribute | `href="URL"` | Parse URL + scheme/origin allowlist, rồi gán DOM property. | HTML encoding **không** chặn `javascript:`. |
| JavaScript string/source | `<script>...VALUE...</script>` | Không nhúng source; chuyển dữ liệu qua JSON/text-safe channel. | JS string escaping một mình không xử lý HTML `</script>`. |
| Event handler attribute | `onclick="CODE"` | `addEventListener` với handler cố định. | Không chèn dữ liệu vào mã handler. |
| CSS value | `style="color:VALUE"` | Property allowlist + typed CSSOM/style property. | CSS value có thể chứa URL hoặc syntax khác. |
| Raw HTML fragment | `innerHTML = VALUE` | Tránh nếu chỉ cần text; sanitizer chuyên dụng nếu cần rich HTML. | Không tin `replace("<", ...)` tự chế. |
| JSON API response | `application/json` | JSON serializer chuẩn, correct Content-Type. | Không tự đưa JSON vào HTML/JS source. |
| SQL query | `WHERE id = VALUE` | Bind parameter. | HTML escaping không ngăn SQL injection. |
| Log/CSV/header | Dữ liệu ở format khác | Encoding/validation riêng theo format. | HTML escaping không chặn CRLF/CSV formula. |

**Lưu ý:** Dùng DOM API thường loại bỏ nhu cầu tự escape **HTML syntax**, nhưng **không bảo đảm ngữ nghĩa của giá trị** an toàn. `anchor.href = userInput` vẫn phải kiểm URL protocol/origin; `setAttribute("onclick", userInput)` vẫn tạo event-handler code ở môi trường hỗ trợ.

## 5. HTML text context: text node là nơi dễ bảo vệ nhất

Mục tiêu ở HTML text node là **hiển thị ký tự nguyên nghĩa**, không cho ký tự do client gửi trở thành tag hoặc entity syntax ngoài ý muốn.

### 5.1. Ví dụ server-side template an toàn

~~~html
<p>Xin chào, {{ displayName }}</p>
~~~

Trong một template engine có **HTML auto-escaping bật** và `{{ displayName }}` thực sự là interpolation vào HTML text, giá trị chứa `<` hoặc `&` được hiển thị dưới dạng text. **Không giả định mọi template engine hoặc mọi file extension đều bật autoescape**.

### 5.2. DOM textContent

~~~javascript
const label = document.querySelector("#welcome-name");
label.textContent = response.displayName;
~~~

`textContent` gán text vào node thay vì yêu cầu HTML parser diễn giải source. Với input chỉ cần text, đây thường là **API đúng nhất**.

### 5.3. Anti-pattern với innerHTML

~~~javascript
const label = document.querySelector("#welcome-name");

// KHÔNG NÊN: untrusted data trở thành HTML source.
label.innerHTML = response.displayName;
~~~

Khi dùng `innerHTML`, trình duyệt parse một HTML fragment. Tùy nội dung, trình duyệt, các tag/attributes và policy, nó có thể tạo DOM ngoài ý định, tải resource hoặc dẫn đến XSS. Không dựa vào nhận định “`<script>` chèn qua `innerHTML` thường không chạy” để kết luận sink an toàn: còn nhiều cơ chế hành vi khác.

### 5.4. HTML text escaping không thay URL policy

Nếu một chuỗi chứa `javascript:...` chỉ được hiển thị trong `<p>`, nó là text. Nếu cùng chuỗi được đưa vào `href`, nó trở thành URL cần validation. **Hành vi phụ thuộc sink, không phụ thuộc chuỗi trông giống payload hay không**.

## 6. HTML attribute context: trích dẫn và attribute names cố định

Attribute values trong HTML source có grammar khác HTML text: dấu nháy, whitespace, dấu bằng và cách parser nhận thuộc tính phụ thuộc **quoted/unquoted context**.

### 6.1. Ưu tiên attribute có quote và template autoescape

~~~html
<img alt="{{ productName }}" src="/assets/default.png">
~~~

Với attribute value được quote và template engine có **attribute-safe HTML escaping**, product name sẽ không kết thúc value để thêm một attribute khác. Không bỏ quotes cho các interpolation do user kiểm soát.

### 6.2. Không đặt value chưa tin trong attribute không có quote

~~~html
<!-- KHÔNG NÊN -->
<div data-note={{ userNote }}></div>
~~~

Whitespace, `=`, backtick, quotes và các ký tự đặc biệt có thể làm thay đổi cú pháp khi không quote. Dùng `data-note="{{ userNote }}"` với autoescape hoặc tạo DOM element rồi gán `dataset.note`.

### 6.3. Tên attribute là cấu trúc, không phải data value

~~~javascript
// KHÔNG NÊN nếu attrName do client chọn.
element.setAttribute(attrName, attrValue);
~~~

Một tên như `onclick`/`onerror` thuộc nhóm event handler và có khả năng diễn giải value như code; những tên khác như `href` hoặc `srcdoc` mang parser/capability riêng. Dùng **allowlist tên attribute do server/developer định nghĩa**.

### 6.4. DOM APIs loại bỏ HTML quote syntax, không loại bỏ rủi ro ngữ nghĩa

~~~javascript
element.setAttribute("title", userNote);
element.dataset.note = userNote;
~~~

Với tên thuộc tính cố định không có khả năng chạy mã, DOM API gán value như data, nên không phải tự escape dấu nháy thành HTML entities. Nhưng:

~~~javascript
// KHÔNG NÊN: value có thể được hiểu là handler code.
element.setAttribute("onclick", userNote);
~~~

Đây là **event-handler sink**, không phải một attribute text thông thường.

### 6.5. Attribute value khác URL attribute

`title` hoặc `alt` thường là text. `href`, `src`, `action`, `formaction`, `poster` và một số SVG attributes có thể điều khiển **navigation/resource loading**. Dù `setAttribute` không cho value phá HTML source, vẫn phải kiểm **scheme, origin, asset ownership và URL policy**.

## 7. URL attribute: encoding phải đi cùng URL validation

Dùng URL do user chọn làm `href` hoặc `src` có thể gây phishing, open redirects, SSRF ở server fetcher, hoặc các hành vi thực thi tùy scheme/context. **URL encoding và HTML attribute encoding không tự cấm một scheme nguy hiểm**.

### 7.1. Anti-pattern

~~~javascript
const a = document.createElement("a");
a.href = profile.link; // Không nên nếu link chưa được kiểm scheme/policy.
a.textContent = "Xem hồ sơ";
~~~

Dòng gán `href` không phải raw HTML injection, nhưng `profile.link` có thể chứa scheme không được phép. Hành vi khi người dùng bấm link phụ thuộc protocol, browser và policy.

### 7.2. Ví dụ URL policy cho external profile links

~~~javascript
function safeExternalProfileUrl(value) {
  if (typeof value !== "string" || value.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    throw new TypeError("Malformed URL");
  }

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported scheme");
  }

  const allowedHosts = new Set([
    "profiles.example.test",
    "community.example.test"
  ]);

  if (!allowedHosts.has(url.hostname)) {
    throw new TypeError("Unapproved host");
  }

  if (url.username || url.password) {
    throw new TypeError("Credentials in URL are not allowed");
  }

  return url.href;
}

function renderProfileLink(anchor, userValue) {
  anchor.href = safeExternalProfileUrl(userValue);
  anchor.textContent = "Mở hồ sơ";
  anchor.rel = "noopener noreferrer";
}
~~~

**Giới hạn ví dụ:** Danh sách hosts chỉ minh họa. Nếu URL được **server fetch**, phải bổ sung DNS/IP range/redirect/network controls và SSRF threat model; browser-link allowlist **không thể dùng nguyên như SSRF defense**. Với links ra ngoài, thiết kế UX, referrer policy, target và phishing controls theo sản phẩm.

### 7.3. Relative URL và origin

Nếu endpoint chỉ muốn một đường dẫn nội bộ, có thể dùng `new URL(value, trustedBase)` nhưng phải **kiểm rằng kết quả vẫn thuộc origin và path prefix được phép**. Đừng giả định “bắt đầu bằng dấu `/`” là đủ: dấu `//` có ý nghĩa network-path reference trong URL parsing; percent-encoding/normalization cũng có thể làm thay đổi path.

### 7.4. Không dùng percent-encoding như sanitizer chung

`encodeURIComponent` hữu ích khi chèn một **data component** vào query string do code tạo:

~~~javascript
const searchUrl =
  "/search?q=" + encodeURIComponent(searchTerm);
~~~

Điều này khác hoàn toàn với việc lấy **một URL hoàn chỉnh** từ user rồi percent-encode nó để dùng làm `href`. Đừng encode cả URL như một query component nếu contract cần URL; parse/validate URL trước.

### 7.5. Data URL, blob URL và SVG

Các schemes như `data:` và `blob:` có nhiều use cases nhưng không nên tự cho phép ở mọi URL-bearing sink. Nếu upload cho phép SVG/HTML, file content có thể trở thành **active document** tùy cách serving/rendering; cần media-type handling, Content-Disposition, sandboxing và sanitization theo threat model. Một allowlist `https:` đơn giản chỉ hợp cho đúng chức năng được thiết kế.

## 8. JavaScript source context: tránh nhúng dữ liệu thành mã

Một HTML template có thể chứa:

~~~html
<script>
  const welcomeMessage = "UNTRUSTED_VALUE";
</script>
~~~

Đây là **hai interpreter lồng nhau**: HTML parser trước, JavaScript parser sau. Một giá trị được escape như HTML text không nhất thiết an toàn như **JavaScript string literal**, và một JSON string hợp lệ không tự an toàn khi chèn trực tiếp giữa `<script>...</script>`.

### 8.1. Không nối input vào JavaScript source

~~~javascript
// KHÔNG NÊN: dữ liệu trở thành mã JavaScript.
const code = 'showMessage("' + userInput + '")';
eval(code);
~~~

Kể cả bỏ `eval`, việc dựng inline handler hay `new Function` từ input vẫn trao quyền cú pháp mã cho data. Thay bằng **hàm cố định và truyền dữ liệu như argument**:

~~~javascript
function showMessage(value) {
  document.querySelector("#status").textContent = value;
}

showMessage(userInput);
~~~

### 8.2. Inline event handlers là JavaScript sinks

~~~html
<!-- KHÔNG NÊN khi userValue được nối vào handler source. -->
<button onclick="showMessage('USER_VALUE')">Xem</button>
~~~

Ưu tiên:

~~~javascript
const button = document.querySelector("#show-message");
button.addEventListener("click", () => {
  showMessage(userValue);
});
~~~

### 8.3. Nếu buộc phải nhúng state từ server, tách khỏi source

Thiết kế ưu tiên là **external JS file + JSON API**, hoặc truyền dữ liệu qua **element text/data attribute** được encode đúng ngữ cảnh. Khi nhúng JSON trực tiếp vào HTML, phải xử lý **HTML script termination** trước khi browser parse; xem mục tiếp theo.

### 8.4. JavaScript escaping không xử lý mọi ngữ cảnh HTML

Một bộ mã hóa literal `"`/`'` cho JS string không tự ngăn chuỗi `</script>` kết thúc thẻ script ở **HTML parser stage**. Không dùng regex tự chế “escape quotes” rồi kết luận script embedding an toàn. Hãy giảm số parser layers và dùng serializer/encoding đã được thiết kế cho **JSON-in-HTML context**.

## 9. JSON nhúng vào HTML: bẫy đóng thẻ script

Một server có thể render dữ liệu khởi tạo (*bootstrap state*) vào một thẻ:

~~~html
<script type="application/json" id="boot-data">JSON_DATA</script>
~~~

`type="application/json"` khiến nội dung không được chạy như JavaScript bởi cách xử lý script data thông thường, **nhưng HTML parser vẫn nhận ra `</script>` như điểm đóng phần tử**. Vì vậy không được chèn raw JSON chứa text chưa kiểm soát mà không xử lý ký tự HTML-sensitive.

### 9.1. Ví dụ serialization dành cho vị trí script data

~~~javascript
function jsonForScriptData(data) {
  // JSON.stringify chuyển object data thành JSON source.
  // Escape dấu < dưới dạng JSON escape để chuỗi không chứa
  // literal "</script" tại tầng HTML parser.
  return JSON.stringify(data).replace(/</g, "\\u003c");
}
~~~

Ví dụ server template dùng **đúng raw output đã qua bộ serialize chuyên dụng cho script data**:

~~~text
HTML source:
<script type="application/json" id="boot-data">SAFE_JSON_TEXT</script>

Browser JS:
const raw = document.getElementById("boot-data").textContent;
const bootstrap = JSON.parse(raw);
~~~

**Quan trọng:** `SAFE_JSON_TEXT` là kết quả của bộ serialize đúng cho JSON-in-HTML, **không phải raw user JSON**. Nếu template engine tự HTML-escape toàn bộ chuỗi JSON, bạn có thể tạo dữ liệu **không parse được**; nên dùng một renderer chuyên dụng có kiểm chứng và tests cho nơi nhúng này. Không bật raw interpolation rộng cho những vị trí khác.

### 9.2. Khi nào cần escape các ký tự khác?

Một số implementations escape thêm `>`, `&`, U+2028/U+2029 hoặc các ký tự đặc biệt khác để tăng khả năng tương thích theo tình huống. Điều bắt buộc là xác định **HTML parser context + serializer + browser/runtime target**; không sao chép một hàm escape chung rồi giả định xử lý được mọi template/JS/CSS context.

### 9.3. Chuyển dữ liệu qua fetch dễ review hơn

Nếu không có ràng buộc hiệu năng buộc nhúng bootstrap state, dùng:

~~~javascript
const response = await fetch("/api/bootstrap", {
  credentials: "same-origin"
});
const bootstrap = await response.json();
renderDashboard(bootstrap);
~~~

Kênh API vẫn cần **authorization, response type và validation**, nhưng không đặt JSON source ngay trong HTML/JS parser boundary.

### 9.4. Content-Type application/json không tự giải quyết HTML embedding

Một JSON response riêng với `Content-Type: application/json` khác với **JSON text đặt trong HTML source**. Khi copy payload từ API vào `<script>`/`innerHTML`, ngữ cảnh đã thay đổi và phải review sink một lần nữa.

## 10. CSS context: thuộc tính và value có semantics riêng

CSS là một ngôn ngữ có grammar và các năng lực như tải resource qua `url(...)`. Không nên cho user quyết định arbitrary stylesheet text hoặc property names chỉ vì data không thể chèn `<script>` trực tiếp.

### 10.1. Anti-pattern dựng style text từ input

~~~javascript
// KHÔNG NÊN: userChoice trở thành CSS source không giới hạn.
node.setAttribute("style", "background: " + userChoice);
~~~

Ở đây không chỉ có HTML attribute context mà còn **CSS parser**. Một value có thể chứa tokens, URLs hoặc nhiều declarations tùy vị trí và API.

### 10.2. Ưu tiên enum và CSSOM property assignment

~~~javascript
const COLORS = {
  ocean: "#135a8c",
  forest: "#216e39",
  sunset: "#a74c12"
};

function setBadgeColor(node, choice) {
  if (!Object.prototype.hasOwnProperty.call(COLORS, choice)) {
    throw new TypeError("Unsupported color");
  }
  node.style.backgroundColor = COLORS[choice];
}
~~~

Không để client gửi arbitrary CSS declaration hay URL; **mapping enum → giá trị cố định** giúp review đơn giản.

### 10.3. CSS custom properties cũng cần validation

~~~javascript
// CSS variable không tự là sanitizer.
node.style.setProperty("--user-theme", untrustedValue);
~~~

Nếu custom property được nội suy vào `background-image: url(...)` hoặc grammar khác trong stylesheet, nó có thể đổi hành vi. Review **nơi variable được tiêu thụ**, không chỉ nơi nó được đặt.

### 10.4. Framework style bindings

Các UI frameworks có thể gán một số style properties qua DOM/CSSOM thay vì nối HTML source. Điều này giảm HTML injection, nhưng **property values như URL/font/resource** vẫn cần policy riêng; không dùng khả năng auto-escape của framework làm lý do nhận arbitrary CSS từ user.

## 11. Bản đồ DOM sinks: safe API không giống raw HTML parsing

Một lượt review frontend nên tìm cả **DOM sinks** lẫn các lớp wrapper do ứng dụng tự viết.

| API hoặc pattern | Parser/sink chính | Review |
| --- | --- | --- |
| `node.textContent = value` | Text node | Ưu tiên để hiển thị text chưa tin cậy. |
| `document.createTextNode(value)` | Text node | Phù hợp cho content dạng text. |
| `input.value = value` | Input control value | Không parse HTML; cần kiểm data contract và các bước dùng tiếp theo. |
| `node.dataset.note = value` | `data-*` attribute | Không tự thành HTML source; review consumer của dataset sau đó. |
| `node.setAttribute("title", value)` | Fixed text attribute | Không cần tự HTML-quote-escape khi dùng DOM API; tên attr phải cố định. |
| `node.href = value` | URL parser/navigation | Kiểm scheme, origin, path và policy. |
| `node.setAttribute("onclick", value)` | Event-handler code | Không dùng input chưa tin cậy. |
| `node.innerHTML = value` | HTML fragment parser | Tránh nếu chỉ cần text; sanitizer/trusted policy nếu cần rich HTML. |
| `node.outerHTML = value` | HTML parser + DOM replacement | Rủi ro như raw HTML insertion. |
| `node.insertAdjacentHTML(..., value)` | HTML fragment parser | Cần policy HTML tương ứng. |
| `new DOMParser().parseFromString(value,"text/html")` | HTML parser | Kết quả parse cần xử lý an toàn; không tự biến untrusted markup thành trusted. |
| `document.write(value)` | HTML document parser | Tránh untrusted input. |
| `iframe.srcdoc = value` | Embedded HTML document | Cần chính sách document/sandbox nghiêm ngặt; không dùng user text trực tiếp. |
| `eval(value)` / `new Function(value)` | JavaScript parser/runtime | Không thực thi dữ liệu chưa tin cậy. |
| `setTimeout(value, ms)` với string | JavaScript execution trong môi trường hỗ trợ | Truyền callback function cố định thay vì source string. |
| `node.style.cssText = value` | CSS parser | Không nhận stylesheet/declarations tùy ý. |
| `node.style.color = approvedValue` | CSS property setter | Chỉ cho values đã validate; giảm bề mặt so với cssText. |

### 11.1. Wrapper an toàn có thể trở thành không an toàn

~~~javascript
function showStatus(value) {
  document.getElementById("status").innerHTML = value;
}

// Call site trông vô hại:
showStatus(apiResponse.message);
~~~

Nếu reviewer chỉ tìm kiếm `innerHTML` tại controller, lỗi nằm sâu trong `showStatus`. Cần **truy vết interprocedural data flow**, kể cả helper như `renderMessage`, `renderMarkdown` hoặc `setTooltip`.

### 11.2. Sink an toàn khi gọi lần đầu có thể bị làm mất tác dụng sau đó

~~~javascript
const el = document.createElement("div");
el.textContent = userText; // Đúng ở bước này.

const serialized = el.innerHTML;
anotherElement.innerHTML = serialized;
~~~

Ở ví dụ, `serialized` là HTML-escaped representation của text được trình duyệt tạo từ element, nhưng **thiết kế hai lần parse/serialize không cần thiết và dễ tạo nhầm lẫn khi thay đổi code**. Không khuyến nghị dùng cơ chế này làm **HTML sanitizer**. Truy vết toàn bộ vòng đời thay vì gắn nhãn “đã escape” cho một biến.

### 11.3. Các API xử lý HTML khác cần review

Không bỏ qua HTML parsing trong **template compilation**, server-side hydration, markdown-to-HTML, dynamic component/render function, tooltip/popper libraries, WYSIWYG editors hoặc third-party widgets. Dù không thấy literal `innerHTML`, một wrapper vẫn có thể gọi parser dưới lớp thư viện.

## 12. React: JSX text interpolation và dangerouslySetInnerHTML

React thường giúp giữ dữ liệu nằm trong **text/attribute values** khi sử dụng JSX interpolation đúng cách, nhưng không phải mọi props hoặc escape hatches đều an toàn trong mọi ngữ cảnh.

### 12.1. Ví dụ hiển thị text

~~~jsx
function ProfileName({ profile }) {
  return <strong>{profile.displayName}</strong>;
}
~~~

Với một string value, React tạo text thay vì xem nó như HTML source. Đây thường là cách đúng để hiển thị dữ liệu từ API.

### 12.2. Escape hatch cần review

~~~jsx
function Comment({ comment }) {
  // KHÔNG NÊN khi comment.html đến từ user chưa được sanitize.
  return (
    <div dangerouslySetInnerHTML={{ __html: comment.html }} />
  );
}
~~~

Tên `dangerouslySetInnerHTML` đã thể hiện đây là **HTML insertion sink**. Nếu sản phẩm thật sự cần rich text, phải dùng sanitizer đã được duyệt theo allowlist và có policy rõ; không đơn giản tin rằng `comment.html` là HTML-safe vì đã qua JSON API.

### 12.3. URL props vẫn cần policy

~~~jsx
function ProfileLink({ profile }) {
  const href = safeExternalProfileUrl(profile.url);
  return <a href={href}>Mở hồ sơ</a>;
}
~~~

Framework có thể xử lý cú pháp DOM property/attribute, nhưng **URL scheme/origin** vẫn là chính sách của ứng dụng. Không đặt `href` từ arbitrary input khi chưa xác minh giá trị có được phép.

### 12.4. JSX không phải SQL query builder

React escaping chỉ áp cho render DOM/HTML theo ngữ cảnh. Nếu dữ liệu của một input được gửi đến backend và backend nối vào SQL, **React không thể sửa SQL injection ở server**. Review theo các interpreter boundaries độc lập.

### 12.5. Spread props trên privileged element

~~~jsx
// Cần review nếu props đến từ client/config chưa tin cậy:
<button {...untrustedProps}>Xác nhận</button>
~~~

Dù React có nhiều giới hạn với event handlers và encoding ở runtime hiện đại, không nên cho dữ liệu chưa tin tự chọn **property names, navigation targets, component behavior hoặc privileged callbacks**. Chọn từng prop được phép:

~~~jsx
<button title={validatedTitle} disabled={isDisabledByServerPolicy}>
  Xác nhận
</button>
~~~

## 13. Vue, Angular và template bindings

### 13.1. Vue: interpolation thường an toàn hơn v-html

~~~html
<!-- Vue template: interpolation dùng text escaping -->
<p>{{ profile.displayName }}</p>

<!-- KHÔNG NÊN với HTML chưa tin cậy -->
<div v-html="comment.content"></div>
~~~

`v-html` đưa giá trị vào HTML rendering path; việc giá trị đến từ một API hoặc database không chứng minh nó đã được sanitize. Nếu cần HTML, sử dụng sanitizer theo policy trước khi truyền vào sink này.

### 13.2. Vue URL/style bindings cần review ngữ nghĩa

~~~html
<a :href="approvedProfileUrl">Xem hồ sơ</a>
<div :style="{ color: approvedColor }">Nội dung</div>
~~~

Bindings giúp tránh việc nối HTML source bằng tay, nhưng `approvedProfileUrl` phải được tạo từ URL policy và `approvedColor` từ allowlist/validator. Không để client gửi arbitrary style object với các keys và values chưa kiểm.

### 13.3. Angular: interpolation và bypass APIs

~~~html
<!-- Angular interpolation text -->
<p>{{ profile.displayName }}</p>

<!-- Kết quả của [innerHTML] thuộc HTML insertion context. -->
<div [innerHTML]="trustedRichHtml"></div>
~~~

Angular có cơ chế sanitization theo các **security contexts** nhất định. Nhưng reviewer vẫn phải xác minh **context thực sự của binding, data source, framework version và các bypass APIs**. Những API kiểu `bypassSecurityTrustHtml`/`bypassSecurityTrustUrl` (nếu được sử dụng) có ý nghĩa **trao quyền tin tưởng** cho value và không được gọi trên input chưa được kiểm soát chỉ để loại bỏ warning.

### 13.4. Template compilation và dynamic expressions

Nếu một ứng dụng cho user chỉnh sửa **template source** rồi compile thành Vue/Angular template có behavior, đây không còn là escaped text interpolation thông thường. Nó là một **template/code compilation trust boundary**; cần tách quyền xây template khỏi quyền nhập dữ liệu, tránh runtime compilation từ nguồn thấp tin cậy.

### 13.5. Không suy diễn từ tên framework

Không phải cứ dùng React, Vue hoặc Angular là mọi sink đều an toàn; những chức năng **raw HTML, dynamic URL, SVG, style, iframe, script embedding và third-party widgets** vẫn cần review. Cần kiểm runtime/version có thật, thay vì dựa trên tên công nghệ.

## 14. Server-side template engines: autoescape và raw blocks

Server-rendered HTML có thể dùng Jinja2, Django Templates, Handlebars, EJS, Twig hoặc engine khác. Chúng không giống nhau về cú pháp, escape defaults, helper behavior và khả năng cho phép raw HTML.

### 14.1. Jinja2: autoescape cho HTML templates

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(["html", "htm", "xml"])
)
template = env.from_string("<p>{{ display_name }}</p>")
html = template.render(display_name=user_supplied_name)
~~~

Đoạn code minh họa **HTML text interpolation** với autoescaping được cấu hình. Nếu application dùng filter hoặc marker như `safe` để bypass escaping, phải review **ai quyết định nội dung “safe” và nó đã được sanitize theo policy nào**.

### 14.2. Jinja2 không thay sanitizer rich HTML

~~~html
<!-- Cần review nếu rich_html chưa thực sự trusted. -->
<div>{{ rich_html | safe }}</div>
~~~

`safe` không phân tích để xóa event handlers hoặc unsafe URLs; nó **đánh dấu** một giá trị được phép đưa vào HTML source mà không escape. Đừng dùng chỉ vì người dùng muốn giữ định dạng.

### 14.3. Handlebars: triple braces

~~~handlebars
<p>{{displayName}}</p>

{{!-- Cần kiểm nguồn/sanitizer khi render raw HTML --}}
<div>{{{commentHtml}}}</div>
~~~

Với Handlebars, dạng triple-stash thường là escape hatch cho raw HTML. Một hệ thống custom helpers hoặc `SafeString` có thể thay đổi behavior; cần audit cả helpers.

### 14.4. EJS và tùy chọn escape

~~~ejs
<p><%= displayName %></p>

<!-- Raw output: không dùng với untrusted HTML -->
<div><%- commentHtml %></div>
~~~

Trong EJS, các form output có escaping và unescaped output semantics khác nhau. Kiểm **cấu hình escape function** của engine/ứng dụng và template context; không copy cú pháp giữa các engines vì nghĩ chúng tương đương.

### 14.5. Template autoescape không xử lý mọi ngữ cảnh

Một template engine có HTML escaping tốt ở **text node** chưa chắc biết rằng interpolation nằm trong **JavaScript string source**, **CSS source** hoặc **URL navigation**. Nếu bắt buộc nội suy vào những vùng đó, cần encoder/context API đúng; an toàn hơn là **tránh lồng ngôn ngữ**.

## 15. Rich HTML: sanitization có chủ đích, không phải regex tự viết

Có những use cases thực sự cần giữ **một tập markup** do người dùng viết: bình luận có liên kết, mô tả bài viết, nội dung WYSIWYG. Đưa toàn bộ thành text có thể không đáp ứng yêu cầu. Khi đó cần **HTML sanitizer** chuyên dụng.

### 15.1. Khác biệt encoding và sanitization

Giả sử input có:

~~~html
<b>Xin chào</b>
~~~

- Nếu dùng **output encoding**, browser hiển thị chính những ký tự `<b>Xin chào</b>`, **không có chữ in đậm**.
- Nếu dùng **HTML sanitizer** với policy cho phép `b`, browser có thể hiển thị chữ in đậm.
- Nếu đưa raw HTML thẳng vào parser mà không có policy, input có thể chứa nhiều cấu trúc, attributes hoặc URL không mong muốn.

### 15.2. Ví dụ policy hạn chế

Cho một ứng dụng comment:

~~~text
Allowed tags: p, br, strong, em, ul, ol, li, a
Allowed attributes: href trên a; không onclick, style, srcdoc
URL schemes: https:, mailto: nếu nghiệp vụ thực sự cần
Allowed link targets: theo sản phẩm; rel bảo vệ external links
No script, iframe, form, svg, math, custom elements
No untrusted styles hoặc CSS resources
Max input length và sanitizer output length
~~~

Đây chỉ là **ví dụ policy**, không phải tập tags/attributes phù hợp mọi ứng dụng. Nếu cần ảnh, videos, embeds hoặc tables, phải mở rộng theo feature và threat model cụ thể.

### 15.3. Dùng sanitizer duy trì tốt

Trong môi trường phù hợp, một thư viện như DOMPurify có thể xử lý HTML với policy cấu hình. Ví dụ minh họa:

~~~javascript
import DOMPurify from "dompurify";

function sanitizeCommentHtml(untrustedHtml) {
  return DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
    ALLOWED_ATTR: ["href"]
  });
}
~~~

**Lưu ý quan trọng:** Đây là minh họa hướng thiết kế, không chứng minh cấu hình production đã chặn mọi URL scheme/edge case. Phải kiểm **library version, môi trường DOM, URI policy, sanitizer hooks và end-to-end output sink**. Với server-side DOM sanitization, chọn DOM implementation được duy trì, cập nhật thường xuyên và test trên phiên bản đang deploy.

### 15.4. Không tự sanitize bằng blacklist regex

~~~javascript
// KHÔNG AN TOÀN: không phải HTML sanitizer.
function removeScripts(html) {
  return html.replace(/<script.*?>.*?<\/script>/gi, "");
}
~~~

HTML parser có nhiều syntactic constructs, encodings, malformed markup và behavioral attributes. Chặn một tag bằng regex **không định nghĩa một policy markup an toàn**.

### 15.5. Sanitization trước khi chèn vào HTML, không sau

Nếu đã chèn raw HTML vào live DOM, các effects như resource load hoặc event-handling có thể đã xảy ra. Sanitize **trước** khi đưa vào HTML parsing sink, hoặc render thành text nếu không cần markup.

### 15.6. Sanitized HTML không phải trusted mọi nơi

Một chuỗi đã được sanitize để render như HTML fragment **không tự an toàn** khi nhúng vào JavaScript source, CSS value, SQL query hoặc HTTP header. Nếu chuyển sang sink khác, review lại từ đầu.

### 15.7. Không sửa markup sau sanitizer theo cách mở lại nguy cơ

Nếu code sanitize HTML rồi **nối thêm raw attributes hoặc làm string replacements** sau đó, bạn có thể làm mất những bất biến sanitizer vừa bảo vệ. Xem sanitizer output là artifact có policy rõ; hạn chế post-processing và test tất cả transformations.

## 16. SVG, MathML và nội dung HTML phức hợp

HTML parser và browser hỗ trợ các **namespaces**/ngữ cảnh như SVG, MathML, templates và foreign content. Một số elements/attributes có khả năng navigation, resource loading hoặc code execution tùy browser/runtime.

### 16.1. Không coi SVG là “chỉ hình ảnh”

Một file SVG có thể được dùng như image resource trong `<img>`, embedded document qua `iframe`/`object` hoặc inline SVG trong DOM; **behavior không giống nhau ở mọi cách embed**. Vì vậy không thể nói “SVG luôn chạy script” hay “SVG luôn vô hại”. Cần quyết định **media type, serving headers, sanitization và embedding context**.

### 16.2. Untrusted SVG markup là một HTML/XML-related sink

~~~javascript
// KHÔNG NÊN nếu svgMarkup từ user chưa được kiểm.
container.innerHTML = svgMarkup;
~~~

Nếu nghiệp vụ chỉ cần icon đã phê duyệt, dùng **asset IDs hoặc static components** thay vì nhận SVG XML markup tùy ý.

### 16.3. MathML/foreignObject có thể mở thêm ngữ cảnh

Một sanitizer cho phép SVG/MathML hoặc `foreignObject` cần hiểu các quy tắc namespacing, URL attributes và HTML nesting. Nếu ứng dụng comment chỉ cần `b`/`i`/`a`, **không bật hỗ trợ SVG/MathML** để tăng linh hoạt không cần thiết.

## 17. iframe, srcdoc và embedded documents

Một `iframe` là môi trường tải hoặc nhúng **một tài liệu khác**. Nếu client được điều khiển `src` hay `srcdoc`, vấn đề không chỉ là text encoding.

### 17.1. srcdoc là HTML document sink

~~~javascript
// KHÔNG NÊN: srcdoc sẽ được xem là HTML source.
iframe.srcdoc = userContent;
~~~

Một iframe có thể bị sandbox theo các quyền cho phép, nhưng sandbox config, origin và permissions phải đúng; **không tự lấy srcdoc do người dùng gửi như một nội dung an toàn**.

### 17.2. External iframe src cần allowlist

`iframe.src` từ URL do user chọn có thể hiển thị nội dung không đáng tin, gây phishing/clickjacking hoặc tương tác ngoài ý định; kiểm origin và sandbox/allow attributes theo use case. Không mở `allow-scripts`, `allow-same-origin` hoặc các permissions khác mà chưa hiểu tổ hợp và hệ quả.

### 17.3. Tránh tự tạo template/source từ user

Nếu cần preview HTML do user viết, sử dụng một hệ thống **preview cô lập**, CSP/sandbox policy và quyền tối thiểu. Với trang chính có dữ liệu nhạy cảm, ưu tiên render sanitized rich HTML ở một container theo policy, hoặc tách site/origin xử lý nội dung không tin.

## 18. Nested contexts: một giá trị có thể đi qua nhiều parser

Một lỗi review phổ biến là áp **đúng một bước encoding nhưng sai lớp parser**.

Ví dụ HTML source chứa JavaScript source, rồi JavaScript tạo HTML:

~~~text
HTTP text
   |
   v
HTML template source
   |
   v
<script> JavaScript literal </script>
   |
   v
JavaScript runtime uses innerHTML
   |
   v
HTML fragment parser again
~~~

Dù dữ liệu được encode ở lớp HTML template, nó có thể bị decode rồi dùng ở `innerHTML` sau đó. **Mỗi lần chuyển sang một parser/sink mới phải xem xét lại trust boundary.**

### 18.1. Không tìm một hàm encode phù hợp tất cả

- HTML text: text escaping.
- Quoted HTML attribute: attribute escaping hoặc DOM API.
- JavaScript string: literal serialization đúng và bảo vệ HTML enclosing context nếu nằm trong script.
- URL component: URL component encoding, cộng URL scheme/origin policy.
- CSS property: typed/allowlisted value; tránh arbitrary CSS text.
- SQL: parameters, không phải HTML escaping.

### 18.2. Encoding thường phải ở bước tạo output cuối

Nếu input được encode theo HTML khi lưu DB, rồi app đưa vào `textContent`, người dùng có thể nhìn thấy các entity strings không mong muốn. Nếu sau đó code gọi HTML decode để “sửa” hiển thị, nó có thể biến dữ liệu thành ký tự có nghĩa cú pháp ở một sink khác.

### 18.3. Không encode một value ở sai ngữ cảnh trước rồi tưởng đã xong

~~~javascript
const htmlEncoded = "&lt;example&gt;";

// Với textContent, chuỗi entity có thể được hiển thị nguyên văn.
node.textContent = htmlEncoded;
~~~

**Không nên cố “fix” bằng cách chuyển sang `innerHTML`** để entity được decode. Giải pháp là giữ **source string nguyên nghĩa** và dùng `textContent`.

### 18.4. Một chuỗi HTML-safe vẫn có thể là URL-unsafe

`javascript:...` không cần dấu `<` để trở thành một URL cần chặn trong `href`. **HTML escaping và URL validation là hai lớp độc lập**.

## 19. Double encoding, Unicode và decode order

### 19.1. Double encoding làm sai hiển thị và gây nhầm trust

Nếu text `<note>` được HTML-encode thành `&lt;note&gt;`, rồi lại HTML-encode, giao diện có thể hiển thị entity strings như `&amp;lt;note&amp;gt;`. Team có thể thêm một bước decode thủ công và vô tình mở lại parser boundary.

### 19.2. Encoding không phải cryptography hoặc canonicalization chung

URL percent encoding, HTML entities, JSON string escapes, CSS escapes và Unicode normalization **khác nhau về grammar**. Một chuỗi chứa percent signs/encoded bytes có thể đổi nghĩa sau một hoặc nhiều bước decode nếu các tầng không cùng hợp đồng.

### 19.3. Decode đúng theo protocol, không lặp đến khi “sạch”

Ví dụ data nhập qua URL có thể đã được framework percent-decode một lần. Nếu code tiếp tục `decodeURIComponent` vô điều kiện, nó tạo một bước diễn giải khác. Sau đó lại HTML parse có thể khiến giá trị đổi ngữ cảnh. Review **chính xác ai đã decode ở tầng nào**.

### 19.4. Unicode và normalization

Một tên người dùng có combining characters, emoji hoặc ký tự tương tự hình dạng không tự là XSS, nhưng nó có thể ảnh hưởng validation/identifier policy. **Không nhầm Unicode normalization với output encoding**: NFC không biến một string thành HTML-safe, và output encoding không kiểm được hai tên account có confusable hay không.

### 19.5. Encode theo sink, không phân loại string “an toàn vĩnh viễn”

Có thể sử dụng **typed wrappers** để ngăn trộn dữ liệu chưa tin với HTML-safe fragments, ví dụ hệ thống `SafeHtml` có thể chỉ được tạo qua sanitizer. Nhưng policy phải kiểm ai có quyền tạo wrapper, không cho user-controlled flag `isSafe=true` trở thành bằng chứng tin cậy.

## 20. Stored XSS: một giá trị, nhiều consumers

Một ứng dụng có thể lưu `user.displayName` rồi sử dụng ở:

1. Trang profile hiển thị text;
2. Email HTML welcome;
3. PDF report được sinh từ HTML;
4. Mobile app WebView;
5. Admin dashboard log viewer;
6. CSV export;
7. JavaScript bootstrap state;
8. Search index hoặc notification template.

**Một lần escape ở consumer A không bảo vệ consumer B**. Consumer nào dùng HTML/parser source phải encode/sanitize theo **đúng sink của consumer đó**.

### 20.1. Dữ liệu từ DB không là HTML trusted

Cột `display_name` có thể chứa dữ liệu do user nhập từ lâu, hoặc được import từ hệ thống khác. Database chỉ cung cấp persistence/integrity theo chính sách DB, không chứng nhận nội dung an toàn cho HTML.

### 20.2. HTML email có context riêng

Nếu tạo email HTML, template phải escape names/fields ở HTML text/attribute, validate link URLs, không chèn raw markup. Email clients có thể chặn active content nhưng **không nên phụ thuộc sự khác nhau giữa clients** để bỏ encoding.

### 20.3. HTML-to-PDF và WebView

Một HTML fragment đi vào renderer PDF/headless browser hoặc WebView vẫn có khả năng tải resources hoặc tương tác với environment tùy cấu hình. Cần **HTML sanitization, network/filesystem restrictions, URL policy và sandboxing** cho conversion service, không coi output là “chỉ PDF nên không thể nguy hiểm”.

### 20.4. Dữ liệu được sanitize trước đây có thể cần tái đánh giá

Nếu policy của sanitizer, browser hoặc cách hiển thị thay đổi, một fragment stored HTML cũ có thể được tiêu thụ khác trước. Cần versioning/re-sanitization strategy khi chuyển CMS nội dung hoặc nâng cấp rich text renderer.

## 21. DOM XSS từ URL, storage và postMessage

Không phải mọi XSS đều đi qua HTML được server render. **DOM-based XSS** xảy ra khi frontend đọc dữ liệu chưa tin, rồi đưa vào sink có khả năng diễn giải mã/markup.

### 21.1. location.search và location.hash

~~~javascript
const params = new URLSearchParams(window.location.search);
const searchTerm = params.get("q") ?? "";

// Đúng: hiển thị như text.
document.querySelector("#query-label").textContent = searchTerm;
~~~

Đừng dùng `innerHTML = searchTerm` hay dựng template source từ `searchTerm`. `URLSearchParams` giúp parse query components; **nó không sanitize HTML**.

### 21.2. Storage là nguồn chưa tin

`localStorage`/`sessionStorage` có thể chứa dữ liệu do script, browser extension hoặc client trước đó ghi. Không tự đánh dấu trusted chỉ vì “được lưu trong browser của người dùng”. Một value từ storage đưa vào `innerHTML` vẫn cần review như dữ liệu ngoài.

### 21.3. postMessage

~~~javascript
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.example.test") return;

  if (!event.data ||
      typeof event.data !== "object" ||
      typeof event.data.label !== "string" ||
      event.data.label.length > 100) {
    return;
  }

  document.querySelector("#widget-label").textContent =
    event.data.label;
});
~~~

Ví dụ thể hiện **origin check + data shape + safe sink**, nhưng production còn phải xác định **source window, expected message type, nonce/session binding** nếu threat model yêu cầu; một origin đáng tin có thể gửi data đã nhận từ user. Không dùng `event.data.html` làm raw markup chỉ vì origin hợp lệ.

### 21.4. DOM clobbering và selector targets

Nếu ứng dụng cho phép user chèn HTML chứa IDs/names không được kiểm, một số DOM lookup hoặc global named properties có thể trỏ đến element ngoài dự kiến. **HTML sanitization policy** nên cân nhắc ID/name attributes, và application không nên dựa vào properties toàn cục được tạo từ DOM names để quyết định quyền/handlers.

## 22. Các ngữ cảnh không nên cố giải quyết bằng output escaping

Một số vị trí cho phép input kiểm soát **syntax structure** thay vì data value. Cách an toàn hơn thường là **không cho input vào vị trí đó**.

### 22.1. Tag name hoặc attribute name

~~~html
<!-- Không cho user chọn HTML tag/attr syntax trực tiếp. -->
<USER_TAG USER_ATTR="value"></USER_TAG>
~~~

Các thành phần này quyết định HTML grammar. Dùng **allowlist component/tag/attribute names** và tạo DOM bằng API với tên cố định.

### 22.2. JavaScript code, property access và dynamic imports

Không coi một function name hoặc module path lấy từ user là string data vô hại nếu app sử dụng nó để **gọi function/import module**. Dùng operation enum/dispatch table do code định nghĩa, không tự build source string.

### 22.3. CSS selectors và stylesheet source

Nếu client chọn arbitrary CSS selector, nó có thể điều khiển những elements bị style hoặc thao tác. Với `querySelector`, strings được phân tích theo CSS selector grammar và có thể gây selector syntax errors hoặc selector scope ngoài ý định. Nếu nghiệp vụ chỉ cần element ID, dùng data lookup/`getElementById` với đúng policy thay vì tạo selector source.

### 22.4. HTML comments

~~~html
<!-- USER_VALUE -->
~~~

Đừng coi comment là một vùng “không thực thi nên an toàn”. Một chuỗi có thể kết thúc comment, thay đổi cấu trúc tài liệu và tạo markup sau đó. Nếu phải chứa untrusted text, dùng text node ở DOM hoặc dữ liệu ngoài HTML source; không nội suy vào comment syntax.

### 22.5. Script templates trong HTML

`<template>` và các thẻ `<script type="text/x-template">` tùy framework vẫn có thể bị parser/renderer khác tiêu thụ sau đó. Không coi “chưa chạy ngay” là bảo đảm an toàn khi một thư viện sau đó compile/render fragment thành live DOM.

## 23. Output encoding khác template injection và code injection

Một ứng dụng có thể an toàn trước **HTML XSS khi hiển thị string**, nhưng vẫn nguy hiểm nếu nó cho user quyết định **template source**.

### 23.1. Data interpolation trong trusted template

~~~text
Trusted template: "Xin chào {{ name }}"
Untrusted data:  name = "An"
Result:          text "Xin chào An"
~~~

Với template engine có escaping phù hợp, data chỉ là một value.

### 23.2. Untrusted template source

~~~text
Untrusted input: template_source
Application:     compile_template(template_source)
Then:            render with privileged application context
~~~

Đây là **server-side template injection (SSTI) / code interpretation boundary** nếu engine expose expressions, objects hoặc functions có năng lực. Output encoding thành HTML **sau khi template đã chạy** không chặn side effects xảy ra trong quá trình render.

### 23.3. Defense đúng ngữ cảnh

- Template definitions chỉ từ developer/admin đã có quyền tạo template.
- Nếu người dùng cần chỉnh nội dung, dùng **limited placeholder DSL** hoặc editor data-only.
- Không expose service objects/secrets vào untrusted template context.
- Giới hạn compute/network/file capabilities và sandbox/isolation nếu một engine cho phép user templates thật sự.
- Sau khi render, vẫn encode/sanitize đúng output sink.

**Injection prevention là chuỗi nhiều ranh giới interpreter**, không phải một lần HTML escaping ở cuối pipeline.

## 24. Content Security Policy (CSP): giảm tác động nhưng không thay sửa sink

**CSP** là chính sách do server gửi cho browser để giới hạn các nguồn script/style/frame/resource và một số hành vi thực thi. Nó có thể giảm mức độ nghiêm trọng của nhiều kiểu XSS khi được triển khai chặt chẽ.

### 24.1. Ví dụ chính sách có nonce (minh họa)

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-EXAMPLE_PER_RESPONSE_NONCE'; object-src 'none'; base-uri 'self'
~~~

**Nonce ở đây chỉ là placeholder.** Trong ứng dụng thật nonce cần sinh ngẫu nhiên, đủ mạnh, **mới cho từng response** và được đặt đúng vào các script elements được server tin tưởng. Đừng dùng literal nonce trong production; kiểm interaction với caching, framework và inline scripts.

### 24.2. Không dùng unsafe-inline để “sửa” lỗi framework

Nếu CSP chặn một inline handler do ứng dụng tạo, đừng vội thêm `'unsafe-inline'` để hết lỗi. Nên thay bằng `addEventListener` hoặc script external/nonce phù hợp, giảm các code sinks và làm rõ quyền thực thi.

### 24.3. CSP không là sanitizer

Một HTML fragment có thể chứa navigation links, forms, resource loads hoặc markup gây phishing mà CSP không nhất thiết chặn hết. CSP không xác định **actor authorization**, không sửa stored HTML và không thay context-aware output encoding.

### 24.4. CSP cần test ở browser thật

Sự tương thích của directives, nonces, hashes và các browser versions có thể khác nhau. Tổ chức nên dùng **Report-Only** khi triển khai để quan sát, sau đó enforce và theo dõi violation reports (có redaction/privacy controls). Không giả định Report-Only là đang chặn được scripts.

## 25. Trusted Types: đặt rào chắn cho HTML/script injection sinks

**Trusted Types** là cơ chế có trong một số browsers giúp yêu cầu các **giá trị đã qua policy đáng tin** khi ứng dụng gán vào những DOM injection sinks được bảo vệ. Cơ chế này giúp review tập trung tại nơi tạo giá trị tin cậy.

### 25.1. Rào chắn cho innerHTML

Trong browsers có hỗ trợ và với CSP tương ứng, `require-trusted-types-for 'script'` có thể giúp chặn việc gán plain string vào một số sinks nguy hiểm.

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Đây là **minh họa chính sách**, không bảo đảm hỗ trợ trên mọi browser. Cần feature detection/fallback, kiểm toàn bộ third-party libraries và tránh đặt một default policy vô điều kiện cho phép mọi string.

### 25.2. Policy phải kiểm nội dung thật

~~~javascript
// Minh họa browser có Trusted Types và sanitizer đáng tin.
const policy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input);
  }
});

const safeHtml = policy.createHTML(userRichHtml);
container.innerHTML = safeHtml;
~~~

Ví dụ giả định `trustedTypes` và `DOMPurify` đã có trong runtime; phải xác minh **sanitizer policy và integration chính xác theo browser/library**. `TrustedHTML` là tín hiệu rằng value đi qua một **policy**, không chứng minh policy đã tốt nếu callback chỉ trả input nguyên vẹn.

### 25.3. Tránh policy quá rộng

~~~javascript
// KHÔNG AN TOÀN: chỉ đánh dấu input là trusted.
const badPolicy = trustedTypes.createPolicy("bad", {
  createHTML: (input) => input
});
~~~

Như vậy Trusted Types mất mục đích chính. Review **ai tạo policy, nó nhận nguồn nào, sanitizer version và những sinks nào dùng policy**.

### 25.4. Trusted Types không bao trùm mọi URL hoặc business semantics

Ngay cả khi một HTML sink yêu cầu TrustedHTML, `anchor.href`, resource URLs, CSS values, server-rendered HTML và các lỗi SQL/NoSQL injection vẫn cần biện pháp đúng ngữ cảnh. Không quảng bá Trusted Types là “XSS đã được giải quyết hoàn toàn”.

## 26. API responses, MIME types và output encoding

Một backend có thể trả cùng dữ liệu ở nhiều formats; review **response type** và cách consumer dùng nó.

### 26.1. JSON response

~~~javascript
// Node/Express minh họa:
res.type("json").json({
  displayName: profile.displayName
});
~~~

JSON serialization đúng cách tách string data khỏi JSON syntax. Tuy nhiên, nếu frontend nhận response rồi chạy `element.innerHTML = data.displayName`, XSS có thể xuất hiện ở **consumer sink**, dù API trả JSON hợp lệ.

### 26.2. HTML response

Nếu endpoint render HTML, template engine cần context-aware escaping và CSP phù hợp. Không gửi untrusted HTML với `text/html` nếu sản phẩm chỉ muốn client tải như text/download; content type và rendering behavior là một phần threat model.

### 26.3. Content-Disposition và file preview

Nếu người dùng upload HTML/SVG, khi download/preview cần policy về `Content-Type`, `Content-Disposition`, domain isolation, sandbox và `X-Content-Type-Options: nosniff` khi phù hợp. Không coi việc đổi extension thành `.txt` tự bảo đảm browser sẽ render như text trong mọi trường hợp.

### 26.4. JSONP và callback names

Một API trả JSONP đưa dữ liệu vào **JavaScript source** và có các rủi ro khác JSON thông thường. Không cho client tùy ý chọn callback name mà không có grammar/allowlist rõ; trong ứng dụng mới, ưu tiên JSON API với CORS và authorization được cấu hình đúng thay vì tạo executable script response.

## 27. Quy trình review encoding sink theo từng bước

Một lượt review có thể tổ chức như một chuỗi truy vết có bằng chứng:

### Bước 1 — Liệt kê sources

Tìm mọi vị trí nhận data: HTTP params/body, database, GraphQL/API, URL fragment, postMessage, storage, admin config và third-party feeds. Ghi **ai có thể điều khiển data**, kể cả ở lần ghi trước.

### Bước 2 — Tìm sink thật

Không dừng ở nơi controller gọi helper. Tìm API/language cuối cùng: `textContent`, JSX interpolation, `innerHTML`, URL navigation, CSSOM, template raw output, HTML-to-PDF, script source hoặc logs.

### Bước 3 — Ghi chính xác ngữ cảnh parser

Ví dụ: “HTML quoted attribute `title`”, “HTML script data inside `<script type=application/json>`”, “CSS background-image value”, “URL in `a.href`”. **Tên ngữ cảnh càng cụ thể, cách bảo vệ càng dễ chứng minh**.

### Bước 4 — Xác định data có cần markup thật không

Nếu chỉ cần text: dùng `textContent`/framework interpolation. Nếu cần rich HTML: chọn sanitizer có allowlist policy. Nếu cần URL: parse và áp scheme/origin policy.

### Bước 5 — Xác minh mọi transforms

Ai decode, normalize, encode, concat hoặc serialize? Có phải sanitizer output lại được nối với raw text? Có một interpreter thứ hai sau bước encode không?

### Bước 6 — Kiểm các bypass escapes

Tìm `dangerouslySetInnerHTML`, `v-html`, `|safe`, triple braces, unescaped EJS, direct DOM HTML APIs, custom render helpers, dynamic stylesheet/template compilation và Trusted Types bypass policies.

### Bước 7 — Kiểm quyền/nguồn của template và asset

Có client nào thay template source, class/function name, file path, URL origin hoặc tenant scope không? Encoding không thay trust policy hoặc authorization.

### Bước 8 — Chọn biện pháp nhỏ nhất đúng chỗ

Ưu tiên **API không parse mã** thay vì thêm sanitizer không cần thiết. Với URL/HTML thật sự cần parser, thêm validator/sanitizer và giới hạn theo use case.

### Bước 9 — Kiểm thử end-to-end với browser/parser thật

Test dữ liệu đặc biệt, context nesting, stored flows và framework-specific behavior. Với lỗi XSS, không cần chạy payload khai thác nguy hiểm: có thể dùng **sentinel text/markup** và assertion DOM để chứng minh nó được hiển thị thành text, không tạo element/handler ngoài ý định.

### Bước 10 — Khóa đường hồi quy

Thêm lint/taint-flow rules, component wrappers và review ownership cho dangerous sinks. Khi migration framework/template engine, chạy lại tests vì output behavior có thể thay đổi.

## 28. Case study: bình luận khách hàng xuất hiện ở ba sink

Một ứng dụng nhận comment từ user. Ban đầu nó lưu raw text vào database, sau đó hiển thị ở trang sản phẩm, dashboard admin và email thông báo.

### 28.1. Luồng cũ có nguy cơ

~~~text
POST /reviews (user-controlled text)
  -> DB reviews.body
  -> API JSON
  -> Product page: component.innerHTML = review.body
  -> Admin dashboard: table renderer raw HTML helper
  -> Email: server template unescaped insertion
~~~

Dữ liệu được parse bằng JSON, thậm chí được giới hạn 2.000 ký tự, nhưng **ba consumers đều có raw HTML paths**. Một lần validate length không giải quyết được việc browser/email client diễn giải markup.

### 28.2. Thiết kế khi comment chỉ cần text

~~~javascript
function renderReview(container, review) {
  container.textContent = review.body;
}
~~~

Trong dashboard dùng JSX/templating escaped tương đương; trong email HTML dùng **autoescaped text interpolation**. Ba consumer render string như text, không cần HTML sanitizer.

### 28.3. Thiết kế khi comment cho rich formatting

Nếu cho phép `strong`/`em`/link, định nghĩa **rich text policy**, sanitize HTML qua thư viện có kiểm chứng, áp URL allowlist và review riêng từng consumer. Có thể lưu source Markdown/data-only structure rồi convert/sanitize khi render, nhưng **Markdown renderer output là HTML sink**, không tự đáng tin.

### 28.4. Test sau khi sửa

- Một comment chứa ký tự `<`, `>`, `"`, `'` và `&` phải hiển thị đúng dạng text nếu contract là plain text.
- Comment chứa một chuỗi trông như HTML tag không được tạo thêm element nếu chỉ là text.
- Link có scheme ngoài policy phải bị từ chối hoặc hiển thị như text.
- Email, admin dashboard và product page phải cho cùng ý nghĩa data theo sink riêng.
- Không thêm `|safe` hoặc raw HTML helper trong một consumer “để khắc phục HTML entities”.

### 28.5. Bài học

**Một dữ liệu stored có thể có nhiều sink khác nhau.** Review phải bao phủ các consumer, không chỉ endpoint nhận input hoặc nơi data được encode lần đầu.

## 29. Ma trận kiểm thử cho encoding sink review

Mục tiêu test không phải “payload trông nguy hiểm có bị thay đổi hay không?” mà là **đầu ra có bị trình thông dịch coi là cú pháp ngoài ý định không**, trong khi các giá trị hợp lệ vẫn được hiển thị hoặc sử dụng chính xác.

| Sink/nguồn | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| HTML text | `<b>Demo</b>` từ API | Hiển thị literal text nếu chỉ là plain text. |
| HTML text | `&`, `"`, `'`, `<`, `>` | Không tạo tag/attribute ngoài ý định; hiển thị đúng. |
| Quoted attr | Giá trị có dấu nháy | Không tạo attribute thứ hai. |
| Unquoted attr | Interpolation trong attr không quote | Review yêu cầu sửa sang quoted attr/DOM API. |
| Attribute name | Client tự chọn `onerror` | Bị từ chối do không thuộc allowlist. |
| Event handler | Value vào `onclick` | Không có đường chèn user data vào handler source. |
| Safe DOM | Dùng `textContent` | Không xuất hiện element được tạo từ input. |
| HTML fragment | Dùng `innerHTML` với plain text | Không được phép; thay bằng text sink. |
| Rich HTML | `<strong>Chữ đậm</strong>` | Sanitizer giữ markup được phép. |
| Rich HTML | Attribute `onclick` trong fragment | Sanitizer loại bỏ theo policy. |
| Rich HTML URL | `href` dùng scheme bị cấm | URL bị từ chối/loại bỏ/đưa thành text theo policy. |
| Script data JSON | JSON chứa literal `</script>` trong string | Script data không bị kết thúc sớm. |
| JS event logic | Callback nhận user string như argument | Không tạo executable source từ string. |
| URL link | HTTPS URL ở approved host | Được dùng sau validation. |
| URL link | Scheme `javascript:` | Bị URL policy từ chối. |
| URL link | Protocol-relative `//other.example` | Không vượt origin/path policy nội bộ. |
| URL link | URL có userinfo/encoded delimiters | URL parser và policy xử lý đúng. |
| CSS value | User chọn enum `forest` | Mapping sang color cố định. |
| CSS value | User chọn arbitrary CSS declaration | Không được đưa vào cssText/style source. |
| SVG upload | Untrusted SVG served/embedded | Media/sandbox policy áp đúng context. |
| iframe srcdoc | Untrusted raw HTML | Không gán trực tiếp vào document sink. |
| React | JSX text interpolation | Không render HTML tag từ string. |
| React | `dangerouslySetInnerHTML` | Chỉ dùng với approved sanitized fragment/policy. |
| Vue | `v-html` | Không nhận raw input trực tiếp. |
| Angular | `bypassSecurityTrustHtml` | Không gọi trên untrusted source để né sanitizer. |
| Jinja2 | `{{ name }}` trong HTML | Autoescape hoạt động. |
| Jinja2 | `|safe` cho user text | Bị loại khỏi data path hoặc có chứng cứ sanitizer. |
| Stored XSS | Cùng value trên web/admin/email | Mỗi consumer bảo vệ theo sink của nó. |
| URL hash | `location.hash` rồi render | Dùng text sink; không parse thành HTML. |
| postMessage | Data từ wrong origin | Bị từ chối trước sử dụng. |
| Nested contexts | HTML template → JS → DOM | Từng parser boundary đều được review. |
| Double encoding | Một text value qua nhiều renders | Không xuất hiện entity strings sai hoặc decode lại mất bảo vệ. |
| CSP | Chèn inline handler không được phép | Policy enforce, không thêm `unsafe-inline` để né lỗi. |
| Trusted Types | Plain string tới protected sink | Bị từ chối nếu policy đang enforce trên browser hỗ trợ. |
| Downstream | String từ JSON vào SQL | SQL được parameterize, không dùng HTML escaping. |
| Error view | Stack trace/error string từ server | Không raw HTML render hoặc lộ secrets. |

### 29.1. Positive tests quan trọng ngang negative tests

Một hệ thống encode quá mức có thể khiến tên khách hàng hiển thị thành `&amp;lt;` hoặc làm links hợp lệ biến dạng. Test cần xác minh **đúng ngữ nghĩa nội dung** với trường hợp hợp lệ, không chỉ xác nhận “mọi tag đều biến mất”.

### 29.2. Test một sink mới với dữ liệu từ nhiều sources

Cùng một `renderComment` có thể nhận dữ liệu từ API, cache, local storage hoặc feature flags. Nếu sink chỉ an toàn với một path, refactor có thể làm lộ vulnerability. Tách source trust và sink contract vào tests.

### 29.3. Test trong browser/runtime tương ứng

Một test so sánh strings không chứng minh browser parser không tạo element/event handler. Dùng **DOM assertions và integration tests** trên browser/renderer phù hợp, kể cả template engine phía server khi có. Không cần thực thi payload khai thác nguy hiểm để chứng minh text không bị parse thành HTML.

## 30. Ví dụ unit tests: text sink và URL policy

Các ví dụ sử dụng JavaScript DOM trong môi trường test có sẵn `document`. Chúng minh họa cách test **DOM structure**, không cần chạy mã tấn công.

### 30.1. Test textContent không tạo HTML element

~~~javascript
function renderLabel(target, value) {
  if (typeof value !== "string" || value.length > 1000) {
    throw new TypeError("Invalid label");
  }
  target.textContent = value;
}

function testTextLabel() {
  const element = document.createElement("div");
  const sample = '<b>Demo & "quote"</b>';

  renderLabel(element, sample);

  // Giá trị vẫn giữ ý nghĩa là text.
  console.assert(element.textContent === sample);
  console.assert(element.querySelectorAll("b").length === 0);
  console.assert(element.childElementCount === 0);
}
~~~

Nếu code đổi từ `textContent` sang `innerHTML`, assertion về `<b>` mới được tạo có thể phát hiện regression.

### 30.2. Test URL policy từ chối scheme không cho phép

~~~javascript
function testProfileUrlPolicy() {
  const allowed = safeExternalProfileUrl(
    "https://profiles.example.test/u/123"
  );
  console.assert(
    new URL(allowed).hostname === "profiles.example.test"
  );

  const invalid = [
    "javascript:void(0)",
    "data:text/html,test",
    "http://profiles.example.test/u/123",
    "https://other.example.test/u/123",
    "//other.example.test/u/123"
  ];

  for (const value of invalid) {
    let rejected = false;
    try {
      safeExternalProfileUrl(value);
    } catch {
      rejected = true;
    }
    console.assert(rejected, "Must reject: " + value);
  }
}
~~~

Những giá trị từ chối được dùng **chỉ trong phép validation**, không đưa vào DOM để click/navigate. Nếu sản phẩm cho phép relative URLs, cần test riêng chức năng và origin constraints của nó.

### 30.3. Test JSON-in-HTML serialization

~~~javascript
function testScriptDataEncoding() {
  const value = { message: "</script><b>demo</b>" };
  const serialized = jsonForScriptData(value);

  console.assert(!serialized.includes("</script>"));
  console.assert(JSON.parse(serialized).message === value.message);
}
~~~

Test này kiểm **đặc tính cơ bản** của serializer ở mục 9; production nên có thêm browser-level integration test với template engine thực tế để xác nhận escaping/raw insertion không bị thay đổi.

### 30.4. Unit test không thay end-to-end sink test

Nếu framework/SSR engine tự động escape thêm, hoặc CDN/browser mang một response type khác, tests hàm đơn lẻ có thể pass nhưng ứng dụng vẫn hiển thị sai. Test **rendered HTML cuối cùng**, DOM và links thực, không chỉ string utilities.

## 31. Static analysis, taint tracking và code-review conventions

### 31.1. Tìm sinks nguy hiểm

Trong code review, có thể bắt đầu bằng các chuỗi:

~~~text
innerHTML
outerHTML
insertAdjacentHTML
document.write
srcdoc
eval
new Function
setTimeout(string)
dangerouslySetInnerHTML
v-html
bypassSecurityTrustHtml
|safe
{{{...}}}
<%- ... %>
style.cssText
setAttribute(dynamicName, ...)
~~~

**Danh sách chỉ mang tính gợi ý**. Thư viện UI có thể ẩn sink bên trong helper, hoặc dùng APIs/framework khác. Code search không thay data-flow analysis và review source.

### 31.2. Taint tracking

Một quy tắc taint-flow có thể mô tả:

~~~text
Sources:
  request fields, API response, location, storage, postMessage

Propagators:
  concatenation, mapping, formatting, JSON parse, database fetch

Dangerous sinks:
  raw HTML, script source, event attributes, CSS source,
  URL navigation, dynamic template compilation

Sanitizers/guards:
  context-specific safe API or validated trusted policy
~~~

Không đánh dấu mọi `escapeHtml` hoặc `sanitize` có tên giống nhau là universal sanitizer. **Guard phải phù hợp chính xác với sink và việc dữ liệu đi qua sau guard**.

### 31.3. Component APIs giúp tránh rủi ro

Thay vì cho mọi developer sử dụng `innerHTML` trực tiếp, có thể xây:

~~~text
renderText(container, rawString)
renderExternalLink(anchor, validatedUrl)
renderRichHtml(container, sanitizedTrustedHtml)
renderBadgeColor(element, approvedColorEnum)
~~~

Thiết kế phải ngăn **raw string được đưa vào `renderRichHtml` mà không qua policy**. Nếu dùng branded types/Trusted Types, constructor phải được kiểm soát, không public-cast tùy ý.

### 31.4. Review framework upgrades và third-party widgets

Một component library upgrade có thể đổi từ text interpolation sang rich HTML để hỗ trợ highlighting, hoặc thêm tooltip sử dụng raw HTML. Đây là **sink change**, nên phải chạy lại kiểm thử với data chưa tin và xem release notes/security guidance của dependency đang dùng.

## 32. Xử lý sự cố khi phát hiện output encoding sai sink

### 32.1. Khoanh vùng data flow

Ghi lại:

1. Source nào có thể bị client/partner chỉnh sửa?
2. Data có được lưu trong DB/cache/queue không?
3. Những consumer nào dùng cùng value?
4. Browser/template/parser nào thực sự nhận value?
5. Có quyền nhạy cảm nào bị lộ hoặc action nào có thể bị thực hiện?
6. CSP/Trusted Types/sanitizer/version hiện tại có giảm tác động không?

### 32.2. Sửa ưu tiên

Nếu nội dung chỉ cần text, đổi raw HTML sink sang **textContent/escaped template interpolation**. Nếu cần rich HTML, thiết kế sanitizer policy, kiểm library version và data ownership. Với URLs, thêm parser + scheme/origin allowlist. **Không chỉ thêm một blacklist ký tự** vào input và cho là hoàn thành.

### 32.3. Stored content và consumers khác

Nếu payload đã lưu, cần tìm những nơi value được render—admin dashboards, emails, exports, mobile clients, headless renderers—và đánh giá có cần **sanitize lại/quarantine dữ liệu lịch sử** theo policy mới không. Không làm mất chứng cứ hoặc sửa nội dung hàng loạt khi chưa hiểu business impact.

### 32.4. Giám sát và bằng chứng

Log **request ID, sink/component, sanitized-policy version và decision codes** phù hợp, không log raw credentials/PII. Với sự cố thật, xem xét browser telemetry/CSP reports và mức quyền của trang bị ảnh hưởng, nhưng không coi absence of CSP reports là bằng chứng không có XSS.

### 32.5. Regression guard

Thêm unit/integration tests với sentinel strings, static checks cho raw sinks và quy định review bắt buộc khi xuất hiện API escape hatch như `dangerouslySetInnerHTML` hay `|safe`. Chỉ đổi một dòng mà không khóa các consumers có thể tạo lại lỗi ở lần refactor sau.

## 33. Những ngộ nhận phổ biến

**“Dữ liệu đã validate theo schema thì không cần output encoding.”** Sai. Tên hiển thị hợp lệ vẫn có thể chứa ký tự HTML-sensitive; ngữ cảnh render quyết định.

**“Escape tất cả input lúc nhận là giải pháp lâu dài.”** Không. Một value có thể đi đến HTML, JSON, CSS, URL và SQL; cần bảo vệ ở sink, giữ semantics của dữ liệu.

**“HTML entity encoding là đủ cho href.”** Không. `javascript:` không cần ký tự HTML tag để trở thành URL cần chặn.

**“setAttribute luôn an toàn.”** Không. Tên thuộc tính như `onclick` và URL-bearing attrs có semantics riêng. Chỉ dùng tên thuộc tính đã được duyệt và áp value policy.

**“Gán textContent và innerHTML là tương đương nếu input không chứa script.”** Không. `innerHTML` parse markup; `textContent` tạo text. Không chỉ xem xét literal `<script>`.

**“JSON.parse xử lý mọi rủi ro frontend.”** Không. JSON parser trả data; consumer có thể dùng data vào `innerHTML` hoặc script source.

**“Cứ JSON.stringify rồi chèn vào script tag là an toàn.”** Không mặc định. HTML parser có thể nhận literal `</script>` bên trong script data; cần JSON-in-HTML serialization đúng context.

**“HTML sanitizer chỉ cần remove thẻ script.”** Không. Event handler attrs, URLs, SVG/MathML, malformed markup và nhiều chức năng khác cần allowlist policy.

**“DOMPurify ở một consumer bảo vệ tất cả consumers.”** Không. Mỗi sink và mỗi transformation sau sanitizer phải được review.

**“Sanitized HTML an toàn khi đưa vào SQL/URL/JS.”** Không. HTML sanitization được thiết kế cho HTML fragment policy, không cho những interpreters khác.

**“Framework X luôn escape mọi thứ.”** Không. Raw HTML escape hatches, URL/style props, template compilation và third-party components đều có phạm vi riêng.

**“Dùng React thì có thể nhận arbitrary href.”** Không. JSX escaping không quyết định protocol/origin hoặc target policy.

**“Angular bypassSecurityTrustHtml chỉ làm hết cảnh báo.”** Không. Nó đánh dấu một value đáng tin theo context, có thể bỏ qua sanitizer; không được dùng tùy tiện.

**“Một chuỗi trong HTML comment không thể ảnh hưởng parser.”** Không. Comment syntax vẫn có thể bị kết thúc bởi input và làm đổi cấu trúc HTML nếu nội suy thẳng.

**“SVG luôn là ảnh tĩnh, không thể có behavior.”** Không thể khẳng định chung. Cách embed/serve SVG và các thuộc tính quyết định capabilities.

**“URL percent-encoding là HTML/JS encoding.”** Không. Nó thuộc URL component grammar và không thay scheme/origin validation.

**“CSP là thay thế cho encoding.”** Không. CSP là defense in depth, không tự phân loại mọi markup, URL hoặc quyền.

**“Trusted Types tự chứng minh sanitizer hoàn hảo.”** Không. Một policy trả input nguyên vẹn có thể phá mục đích bảo vệ.

**“Stored value trong DB mặc định đã an toàn.”** Không. Stored XSS có thể xuất hiện khi một consumer render dữ liệu do user từng gửi.

**“Double encoding càng nhiều càng an toàn.”** Không. Có thể làm sai dữ liệu và thúc đẩy decode thủ công ở downstream.

**“Review một vị trí innerHTML là xong.”** Không. Cần truy vết helpers, framework renderers và các consumers khác dùng cùng source.

**“HTML-to-PDF output không cần review HTML input.”** Không. HTML renderer/headless browser vẫn có thể xử lý markup và tải resources tùy cấu hình.

**“Một test nhìn thấy entity &lt; là bằng chứng an toàn.”** Không. Cần test DOM structure, URL/attribute behavior và exact consumer context, không chỉ so strings.

## 34. Checklist trước khi merge

1. **Source:** Ai có thể kiểm soát dữ liệu ở hiện tại hoặc qua storage trước đó?
2. **Sink:** Đã xác định đúng API/parser nhận data cuối cùng?
3. **Trust boundary:** Có interpreter thứ hai sau bước escaping hiện tại không?
4. **Data-only:** Nếu chỉ cần text, đã dùng `textContent`/escaped interpolation?
5. **HTML text:** Không dùng raw HTML cho plain text?
6. **HTML attrs:** Values được quote hoặc gán qua DOM API với tên attr cố định?
7. **Attribute names:** Client không được chọn event attributes/privileged names?
8. **Event handlers:** Không nối dữ liệu vào inline JS/event code?
9. **URL scheme:** URLs được parse và áp scheme allowlist?
10. **URL origin:** External/internal links tuân origin/path/ownership policy?
11. **Resource URL:** Server fetchers có SSRF controls riêng, không dùng browser-link validator?
12. **JS source:** Không eval hoặc ghép input thành JavaScript/template code?
13. **JSON-in-HTML:** Script data được serialize an toàn cho HTML parser context?
14. **CSS:** Property names/values được giới hạn, không nhận arbitrary cssText?
15. **DOM sinks:** Không có `innerHTML`/`outerHTML`/`insertAdjacentHTML` từ untrusted source?
16. **Framework escaping:** Có dùng raw HTML escape hatch không, và đã chứng minh policy?
17. **Templates:** Autoescape bật ở HTML context, không `|safe`/triple braces bừa bãi?
18. **Rich HTML:** Có sanitizer duy trì tốt, allowlist tags/attrs/URLs?
19. **Sanitizer order:** Không concat/decode/biến đổi sau sanitizer làm mất bất biến?
20. **SVG/MathML:** Không mở khả năng không cần thiết hoặc nhúng user markup trực tiếp?
21. **iframe/srcdoc:** Untrusted documents bị chặn/cô lập theo policy?
22. **postMessage:** Có origin/source/shape checks trước khi dùng?
23. **URL/storage:** `location` và client storage được xem là untrusted sources?
24. **Stored content:** Web, admin, email, PDF, WebView và exports được review riêng?
25. **Decode order:** Không double decode hoặc coi encoded string là trusted mọi sink?
26. **CSP:** Có policy phù hợp và không bật `unsafe-inline` để né lỗi?
27. **Trusted Types:** Nếu dùng, policy thật sự sanitize/validate; không pass-through?
28. **Data integrity:** Output encoding không được dùng thay domain validation/authz?
29. **Downstream SQL/NoSQL:** Values được bind/typed, không dùng HTML escaping làm DB defense?
30. **Header/log/CSV:** Nếu cùng value đi sang format khác, có controls riêng?
31. **Tests:** Có assertions DOM structure, attributes, URLs và positive rendering?
32. **Dependency upgrades:** Renderer/sanitizer/template changes có regression tests?
33. **Telemetry:** Không lộ secrets trong error/log/CSP reports?
34. **Ownership:** Những raw HTML sinks và Trusted Types policies có người chịu trách nhiệm?
35. **Review evidence:** Có ghi rõ source→transforms→sink và lựa chọn protection tại sink?

## 35. Câu hỏi tự đánh giá

**Câu 1.** Review encoding sink khác “escape input” thế nào?

**Trả lời:** Review encoding sink truy vết data đến **đúng interpreter** rồi áp biện pháp theo ngữ cảnh, thường là safe API. Escape input một lần không thể an toàn cho mọi HTML/URL/JS/CSS/SQL sinks.

**Câu 2.** Tại sao `textContent` thường an toàn hơn `innerHTML` cho tên người dùng?

**Trả lời:** `textContent` tạo text; `innerHTML` parse một HTML fragment có thể tạo DOM/attributes ngoài ý định. Plain text không cần raw HTML parsing.

**Câu 3.** Vì sao `setAttribute("href", userValue)` vẫn phải review?

**Trả lời:** DOM API tránh một dạng phá HTML attribute syntax, nhưng URL parser/navigation vẫn nhận user value. Cần kiểm scheme, origin và resource policy.

**Câu 4.** JSON đã được parse an toàn có bảo đảm khi render vào React `dangerouslySetInnerHTML` không?

**Trả lời:** Không. JSON data có thể chứa HTML-like strings; `dangerouslySetInnerHTML` là HTML insertion sink cần sanitizer policy nếu thực sự có rich HTML.

**Câu 5.** Vì sao nội dung `</script>` bên trong JSON string đáng chú ý khi nhúng vào `<script type="application/json">`?

**Trả lời:** HTML parser vẫn nhận được kết thúc thẻ script ở mức HTML source, bất kể type có chạy JS không. Cần serialize đúng JSON-in-HTML context hoặc truyền state qua JSON API.

**Câu 6.** HTML sanitization và HTML encoding khác nhau ở đâu?

**Trả lời:** Encoding hiển thị markup như text; sanitization cho phép một tập markup đã phê duyệt được render thật, đồng thời loại bỏ cấu trúc/attributes/URLs ngoài policy.

**Câu 7.** CSP/Trusted Types có thay output encoding không?

**Trả lời:** Không. Chúng bổ sung cơ chế giới hạn hoặc chặn một số sinks, nhưng source→sink protection và policy đúng ngữ cảnh vẫn cần được áp.

**Câu 8.** Vì sao một cột database đã được HTML-encode trước khi lưu không phải lời giải tốt cho mọi consumer?

**Trả lời:** Data có thể đến JSON, email, CSV, search hoặc URL. HTML entities có thể làm sai semantics, double encode và thúc đẩy decode lại; nên encode đúng ở sink cuối cùng.

**Câu 9.** Một comment hiển thị an toàn trên web chính có bảo đảm an toàn trên admin dashboard không?

**Trả lời:** Không. Dashboard có thể dùng raw HTML helper hoặc third-party widget khác. Mỗi consumer phải được review và test theo sink của mình.

**Câu 10.** Biện pháp nào phù hợp khi user được chọn “màu xanh/rừng/biển” cho badge?

**Trả lời:** Dùng enum/allowlist map tới CSS values cố định rồi gán qua CSSOM/style property. Không nhận arbitrary style source hoặc property names.

**Câu 11.** Vì sao một sanitizer tạo `TrustedHTML` vẫn cần kiểm?

**Trả lời:** Trusted Types chứng minh value được đưa qua một policy, không chứng minh policy loại bỏ nội dung nguy hiểm. Một pass-through policy có thể không bảo vệ gì.

**Câu 12.** Test nào giúp chứng minh không có HTML parsing ngoài ý định?

**Trả lời:** Render một chuỗi sentinel trông giống markup, rồi kiểm `textContent` giữ nguyên và DOM không có element mới; thêm integration tests với framework/template/browser cuối cùng.

## 36. Ghi nhớ

**Review encoding sink là cách kiểm tra liệu dữ liệu chưa tin cậy đã đến điểm có thể bị diễn giải thành cú pháp hoặc hành vi hay chưa và protection có đúng parser context ở điểm đó không.** HTML text, quoted attributes, URL navigation, JavaScript source, CSS values, raw HTML fragments và những đầu ra như email/PDF/WebView là **những sink khác nhau**.

**Thứ tự ưu tiên:** nếu chỉ cần text, dùng **safe DOM API hoặc auto-escaped framework interpolation**; nếu cần URL, áp scheme/origin/resource policy; nếu cần rich HTML, dùng sanitizer allowlist có kiểm chứng; nếu đi qua nhiều languages/parsers, bảo vệ **từng ranh giới**, không tin một encoding chung. CSP, Trusted Types, validation, authorization và kiểm thử là các lớp hỗ trợ, không thay lựa chọn đúng sink.

Bài học này áp dụng nguyên tắc cốt lõi của **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **dữ liệu chưa được tin cậy không được tự trở thành lệnh, truy vấn, cú pháp thực thi hoặc quyền**. Một reviewer chỉ có thể kết luận an toàn khi chứng minh đầy đủ **source → transformations → final sink → interpreter behavior**, bao gồm mọi consumer và những thay đổi ngữ cảnh về sau.
