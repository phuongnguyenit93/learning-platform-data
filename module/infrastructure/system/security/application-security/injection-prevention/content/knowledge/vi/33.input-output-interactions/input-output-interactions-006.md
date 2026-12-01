# Encode tại sink: chỉ mã hóa dữ liệu khi biết chính xác nơi nó được diễn giải

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa **sink** là điểm dữ liệu được chuyển sang một bộ phân tích cú pháp, cơ chế diễn giải hoặc API có tác dụng; phân biệt sink với source, biến trung gian và storage.
2. Giải thích nguyên tắc **encode tại sink**: giữ dữ liệu ở dạng đúng nghĩa trong luồng xử lý; khi đưa ra **một ngữ cảnh cụ thể**, dùng cơ chế encoding/serialization/parameterization đúng với ngữ cảnh đó.
3. Chứng minh vì sao việc **HTML-encode ngay lúc nhận input** không bảo vệ được các sinks như URL, JavaScript, CSS, SQL, logs hay CSV, đồng thời tạo double encoding.
4. Truy vết một field từ HTTP request → database → API → email/admin/browser/export và chọn cách bảo vệ phù hợp tại **mỗi điểm sử dụng**.
5. Dùng **text sinks** và template auto-escaping thay vì tự lắp HTML strings; nhận diện các sinks phải **loại bỏ hoặc giới hạn theo allowlist** chứ không thể cứu bằng một encoder chung.
6. Phân biệt **validation, canonicalization, authorization, output encoding, sanitization, binding và sandboxing**, hiểu những trường hợp chúng cần phối hợp.
7. Nhận diện lỗi *decode after validation*, *double encode*, *nested context*, *stored XSS*, *unsafe deserialization*, *second-order injection* và những trường hợp ghi nhãn dữ liệu “safe” quá sớm.
8. Thiết kế tests kiểm **vị trí mã hóa**, tính đúng của output, không có parser side effects và không vượt quyền.

Đây là bài **Encode tại sink** thuộc chương **Input và output relationship**, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; phạm vi liên quan SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding và kiểm thử theo ngữ cảnh. Bài này đi vào một nguyên tắc xuyên suốt: **không encode quá sớm, không decode rồi tin quá mức, không tái sử dụng một chuỗi đã encode cho sink khác**.

## 1. Sink là gì trong an toàn ứng dụng?

Một **source** là nơi dữ liệu xuất hiện trong hệ thống: HTTP body, URL query, file upload, webhook, database record, queue event, AI/tool output hoặc dữ liệu đến từ đối tác. Một **sink** là nơi dữ liệu được sử dụng theo semantics của một API, parser hoặc runtime.

Ví dụ:

~~~javascript
const message = req.body.message;      // Source.
const normalized = message.trim();     // Transformation.
await commentsRepo.save(normalized);   // Storage.

const comment = await commentsRepo.load(id);
element.textContent = comment.message; // Text sink.
element.innerHTML = comment.message;   // HTML parsing sink.
~~~

Trong ứng dụng thật, dòng cuối có thể là DOM XSS nếu `comment.message` bị người dùng kiểm soát. `trim()` và việc dữ liệu đi qua database không làm nó thành trusted HTML.

**Không phải mọi sink đều cần một hàm encoder được gọi tường minh.** `textContent`, parameter binding và một template engine auto-escaping đúng ngữ cảnh là những **API đặt dữ liệu vào đúng vai trò**; chúng có thể tránh phải tạo chuỗi cú pháp rồi tự escape.

## 2. “Encode tại sink” nghĩa là gì và không nghĩa là gì?

Nội dung một thông báo có thể là:

~~~text
<b>Khách hàng A</b> & bạn bè
~~~

Đây là **plain text** nếu nghiệp vụ muốn hiển thị nguyên văn các dấu `<`, `>`, `&`. Dữ liệu có thể lưu trong database dưới dạng UTF-8 text nguyên nghĩa. Khi có một **sink cụ thể**:

- HTML text source → dùng HTML text escaping hoặc autoescape.
- DOM text node → dùng `textContent`/text node API, không cần pre-encode.
- JSON API → dùng JSON serializer, không tự HTML-escape mọi field.
- HTML email → dùng template HTML escaping ở vị trí text.
- URL query parameter → dùng URL component serialization.
- CSV cell → dùng CSV serializer và chính sách formula safety theo ứng dụng spreadsheet.

Nguyên tắc **không yêu cầu chờ đến nanosecond cuối mới làm validation**. Kiểm kiểu, độ dài, business domain và quyền có thể cần xảy ra ngay ở ingress và data layer. “Encode tại sink” nói về **chuyển dữ liệu thành representation phù hợp với parser đích**, không phải hoãn tất cả bảo vệ đến lúc render.

## 3. Sơ đồ source → transforms → sinks

~~~mermaid
flowchart TD
    A["Input: form/API/webhook"] --> B["Type/length/business validation"]
    B --> C["Canonical data model"]
    C --> D["Storage/queue"]
    D --> E["Authorization on read/use"]
    E --> F{"Consumer/sink?"}
    F -->|Web HTML| G["Text binding / HTML autoescape"]
    F -->|REST JSON| H["JSON serializer"]
    F -->|Link URL| I["URL policy + URL builder"]
    F -->|Report SQL| J["SQL bound parameters"]
    F -->|Email HTML| K["HTML email template escaping"]
    F -->|CSV| L["CSV cell policy + serializer"]
    G --> M["Browser"]
    H --> N["API client"]
    I --> M
    J --> O["Database"]
    K --> P["Email client"]
    L --> Q["Spreadsheet"]
~~~

Một chuỗi có thể đi qua **nhiều sinks** trong vòng đời. Không có bước “đã sanitize rồi thì dùng ở bất kỳ đâu” nếu output contexts không giống nhau.

### Ba câu hỏi cần trả lời khi review

1. **Ai có thể kiểm soát dữ liệu?** Không chỉ người nhập request hiện tại, mà cả nguồn trước đó trong DB, job hoặc tool.
2. **Điểm đích nào diễn giải nó?** HTML tokenizer, JavaScript parser, SQL engine, shell, URL parser, CSS, CSV viewer hay log reader?
3. **Ý định của ứng dụng là data hay syntax?** Nếu là data, dùng API/encoding để giữ nó ở vai trò data; nếu business thật sự cần syntax do user viết, phải có permission/policy/sandbox phù hợp.

## 4. Contextual encoding và các lớp bảo vệ khác

| Cơ chế | Mục tiêu | Vị trí chính |
|---|---|---|
| Type/format validation | Giá trị đúng hợp đồng? | Ingress, service và trước thao tác |
| Canonicalization | So sánh/nhận dạng giá trị nhất quán? | Theo domain contract |
| Authorization | Caller có quyền xem/thao tác resource? | Trước đọc, sửa, phát hành |
| Output encoding | Dữ liệu không thành cú pháp của output sink? | Tại điểm render/serialize |
| Parameterization | Dữ liệu không thành cấu trúc SQL/LDAP/XPath query? | Khi dựng query/command |
| HTML sanitization | Cho một phần rich HTML, bỏ markup/capabilities không cho phép? | Khi nhập/xuất rich HTML theo policy |
| Sandbox/resource budget | Giới hạn ảnh hưởng khi chạy parser/tool đặc quyền | Execution boundary |
| CSP/Trusted Types | Giảm rủi ro DOM/script sinks trên browser hỗ trợ | Browser response/runtime |

**Không gọi mọi kỹ thuật là output encoding.** SQL prepared statements là **parameterization**; URL scheme allowlist là **validation/policy**; `textContent` là **safe DOM text sink**. Chúng cùng phục vụ mục tiêu giữ dữ liệu không biến thành lệnh, nhưng semantics khác nhau.

## 5. Vì sao HTML-encode khi ghi DB là thiết kế sai trong nhiều hệ thống?

Giả sử API lưu lời nhắn:

~~~javascript
// Phản mẫu: xử lý như thể DB chỉ phục vụ một HTML page.
const encoded = escapeHtmlText(req.body.note);
await notesRepo.insert({ note: encoded });
~~~

Nếu người dùng nhập `<xin chào>`, DB lưu `&lt;xin chào&gt;`. Sau đó:

~~~javascript
// DOM text sink đã tự xử lý raw text.
noteElement.textContent = record.note;
~~~

UI hiển thị nguyên văn `&lt;xin chào&gt;`, không phải `<xin chào>`. Nếu developer sửa bằng `innerHTML = record.note`, hệ thống bắt đầu **dựa vào HTML parser để giải mã dữ liệu**, tạo một con đường XSS khác khi giá trị bị decode hoặc trộn với raw fields.

Ở một output khác như CSV, SMS hoặc JSON, entity-encoded text có thể làm hỏng dữ liệu. Nếu một field text được đưa sang URL query, HTML entities **không bảo vệ URL component semantics**.

### Thay bằng mô hình tốt hơn

~~~javascript
const note = requirePlainText(req.body.note); // Type/length rule.
await notesRepo.insert({ note });            // Lưu text nguyên nghĩa.
~~~

Và tại từng consumer:

~~~javascript
// Browser.
noteElement.textContent = record.note;

// Server HTML template: {{ note }} với autoescape bật.
// JSON API: res.json({ note: record.note }).
// CSV/email: dùng serializer/template của chính output đó.
~~~

**Ngoại lệ cần phân biệt:** nếu ứng dụng **chủ ý lưu sanitized rich HTML như một kiểu dữ liệu riêng** (đã được allowlist và gắn policy version), đó không đơn thuần là “HTML-encode input”. Vẫn phải có quy tắc tiêu thụ đúng HTML fragment sink.

## 6. Thời điểm nào nên encode?

Cách diễn đạt thực hành: **encode càng gần sink càng tốt, khi ngữ cảnh đã xác định và chưa bị biến đổi không kiểm soát trước khi parser đọc**.

Ví dụ một server template:

~~~html
<p>{{ comment.body }}</p>
~~~

Nếu template engine autoescape đúng HTML text context, đó chính là **mã hóa tại render sink**. Không nhất thiết cần thêm hàm `escapeHtmlText` từ controller.

Ví dụ browser:

~~~javascript
const text = await loadCommentText(commentId);
document.querySelector("#comment").textContent = text;
~~~

Không có hàm `escapeHtmlText` nhưng **đã tránh HTML parsing**. Tại đây “encode tại sink” có thể được triển khai dưới dạng **chọn API không diễn giải markup**.

Nếu renderer không có safe API và buộc xây HTML source, cần escape theo **vị trí chèn chính xác**, không theo loại màn hình chung. Một HTML page có thể đồng thời chứa text, attributes, URL, JS source và CSS values.

## 7. Phân loại sinks: data-only, parser và code execution

| Nhóm sink | Ví dụ | Chiến lược |
|---|---|---|
| **Text-only DOM** | `textContent`, `createTextNode` | Truyền text trực tiếp |
| **Safe template text binding** | JSX text interpolation, escaped HTML template | Autoescape đúng context |
| **HTML parser** | `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Tránh với raw text; sanitized rich HTML nếu cần |
| **URL parser/navigation** | `href`, `src`, `location.assign` | URL construction + scheme/destination policy |
| **CSS parser** | `style.cssText`, dynamic CSS text | Typed CSS property/allowlist |
| **JavaScript evaluator** | `eval`, `new Function`, inline handler | Không đưa raw user data thành code |
| **SQL/NoSQL/search/LDAP/XPath** | Query builders và resolver | Parameterization/typed structure |
| **Shell/CLI parser** | `exec("...")`, args tới CLI | Không shell concatenation; argv cố định/allowlist |
| **HTTP header** | `Content-Disposition` | Header builder/encoding đúng header grammar |
| **Spreadsheet** | CSV cells | CSV serialization + formula safety |
| **Log parser/UI** | Structured logs, admin log viewer | Structured fields + encode ở viewer |

**Một hàm `escape` không thể hỗ trợ mọi hàng**. Nếu một sink yêu cầu mã thực thi, tốt nhất tránh đưa dữ liệu tùy ý vào ngữ cảnh đó thay vì cố tìm phép escape hoàn hảo cho chuỗi mã.

## 8. HTML text: encoder chỉ dùng khi thật sự tạo HTML source

Giả sử server phải tạo HTML string:

~~~javascript
function escapeHtmlText(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Expected plain text");
  }
  return raw
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderCommentHtml(comment) {
  return "<p>" + escapeHtmlText(comment) + "</p>";
}
~~~

Input:

~~~text
<strong>An & Bình</strong>
~~~

HTML source:

~~~html
<p>&lt;strong&gt;An &amp; Bình&lt;/strong&gt;</p>
~~~

Browser hiển thị nội dung **như text**. Không tạo `strong` element từ input. Tuy nhiên **đây là HTML text context**, không phải JavaScript, CSS hoặc URL value encoder. Nếu controller không biết template sẽ đặt dữ liệu ở đâu, controller **không nên tự HTML-encode trước**.

## 9. DOM text: không pre-encode trước `textContent`

~~~javascript
function renderPlainText(host, rawText) {
  if (typeof rawText !== "string") {
    throw new TypeError("Expected string");
  }
  host.textContent = rawText;
}

renderPlainText(
  document.querySelector("#preview"),
  '<img src=x onerror=alert(1)>'
);
~~~

Đoạn string được chèn như một **text node**, không tạo một phần tử `img`. Đây là biện pháp đúng khi business cần **plain text**.

Phản mẫu:

~~~javascript
// Sai về hiển thị: browser thấy literal entities.
host.textContent = escapeHtmlText("<b>Xin chào</b>");

// Sai về an toàn khi rawText chưa được kiểm duyệt.
host.innerHTML = rawText;
~~~

`element.innerText` có thể được dùng để làm việc với rendered text nhưng có khác biệt về layout/visibility và có thể kích hoạt layout; không cần nó chỉ để an toàn khỏi HTML parsing. `textContent` hoặc `replaceChildren(document.createTextNode(...))` đơn giản hơn khi hiển thị text.

### Một ngoại lệ quan trọng của `textContent`

Không suy ra việc gán `textContent` luôn an toàn ở **mọi loại element**:

~~~javascript
const script = document.createElement("script");
script.textContent = userControlledJavaScript; // Code sink!
document.head.appendChild(script);             // Có thể thực thi.
~~~

Với `style`, `textContent` cũng có thể tạo **CSS source**. Lập luận text sink áp dụng cho **những elements chỉ hiển thị text thông thường**, không phải các elements có semantics thực thi/stylesheet.

## 10. HTML attribute: xác định tên attribute trước, rồi encode value

Ví dụ server render:

~~~html
<span title="USER_DESCRIPTION">Chi tiết</span>
~~~

Trong **quoted attribute** phải bảo vệ dấu quote có thể kết thúc value và các ký tự HTML đặc biệt. Nếu tạo source HTML bằng string, dùng **attribute-context encoder** có bảo đảm phù hợp; một encoder text tổng quát *có escape cả quotes* có thể đáp ứng cho một quoted textual attribute cụ thể, nhưng không được dùng như validator cho mọi tên attribute.

Nếu có DOM:

~~~javascript
const span = document.createElement("span");
span.title = userDescription;
span.textContent = "Chi tiết";
~~~

`title` là textual attribute. Nhưng:

- `setAttribute("onclick", raw)` đặt nội dung vào **event handler code**.
- `a.href = raw` đặt giá trị vào **URL navigation sink**.
- `element.style.cssText = raw` đặt giá trị vào **CSS parser**.

Do đó **safe insertion API** phải phù hợp cả **attribute name** và **value semantics**. Nếu attribute names do user chọn, ánh xạ một enum sang tập tên cho phép như `title`, `aria-label`; không nhận raw `on*` hoặc `style`.

## 11. URL sink: encoding component và validation của URL đích

Giả sử người dùng nhập chuỗi tìm kiếm `a&b?c#d`. Đầu vào được xem là **query value**, không phải URL source:

~~~javascript
function buildSearchUrl(rawQuery) {
  if (typeof rawQuery !== "string" || rawQuery.length > 200) {
    throw new TypeError("Invalid query");
  }
  const url = new URL("/search", "https://app.example.test");
  url.searchParams.set("q", rawQuery);
  return url;
}

const url = buildSearchUrl("a&b?c#d");
console.log(url.search); // ?q=a%26b%3Fc%23d
~~~

**Encode tại sink** ở đây là dùng `URLSearchParams` khi tạo URL query component, không biến dữ liệu thành percent-encoded string khi nhập form. Nếu đầu vào có `&`, `#`, `?`, bộ dựng URL giữ chúng ở **value** thay vì cho thay cấu trúc URL.

Nếu server tạo HTML source:

~~~html
<a href="URL_DO_BUILDER_TAO_RA">Xem kết quả</a>
~~~

URL vẫn phải được **serialize an toàn vào quoted attribute**. Đây là **ngữ cảnh lồng nhau**: URL structure → HTML attribute. Nếu dùng DOM:

~~~javascript
const link = document.createElement("a");
link.textContent = "Xem kết quả";
link.href = url.href;
~~~

Không cần HTML-escape `url.href` trước khi gán property. **Nhưng URL builder vẫn phải bảo đảm destination hợp lệ.**

### Đường dẫn động và tài nguyên có quyền

~~~javascript
function documentDownloadHref(fileId) {
  if (typeof fileId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(fileId)) {
    throw new TypeError("Invalid file ID");
  }
  return "/files/" + encodeURIComponent(fileId) + "/download";
}
~~~

Một ID đúng format/URL segment không đồng nghĩa được phép tải file. Backend phải kiểm principal, tenant, resource và operation. Không sử dụng raw route strings làm filesystem path nếu có thể; dùng server-issued IDs để tra storage key đã cấp quyền.

## 12. URL scheme là validation, không phải HTML escaping

Với một external link do user nhập, ngay cả khi được HTML-escape đúng attribute:

~~~html
<a href="USER_URL">Website</a>
~~~

thì một URL có **scheme không được cho phép** vẫn có semantics riêng. Cần chính sách kiểu:

~~~javascript
function approvedHttpsLink(rawUrl) {
  if (typeof rawUrl !== "string" ||
      rawUrl.length === 0 ||
      rawUrl.length > 2048) {
    throw new TypeError("Invalid URL");
  }
  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new TypeError("Malformed URL");
  }
  if (url.protocol !== "https:" ||
      url.username ||
      url.password) {
    throw new TypeError("URL not allowed");
  }
  return url.href;
}
~~~

Ví dụ này minh họa **policy link ngoài chỉ cho HTTPS**, không phải một bộ lọc chống SSRF cho backend. Nếu chỉ cho một tập hosts, so sánh hostname theo exact host allowlist đã được duyệt, không dùng `startsWith("https://example.test")`. Nếu server fetch URL, cần thêm network egress restrictions, DNS/redirect/IP rules; HTTPS-only không ngăn SSRF tới nguồn HTTPS nội bộ.

**Bảo vệ ở hai nơi có hai nhiệm vụ khác nhau:** kiểm URL có được phép đi tới đâu (validation/policy), và đặt URL vào DOM/HTML đúng cú pháp (safe sink/attribute serialization).

## 13. JavaScript context: đừng tạo code string từ dữ liệu

Một server-side template có thể có:

~~~html
<script>
  const userName = "USER_NAME";
</script>
~~~

Đây là **HTML script raw-text context** chứa **JavaScript string literal**. Nếu ghép raw input:

~~~javascript
// SAI: tự tạo source JavaScript và HTML bằng raw data.
const html =
  '<script>const userName = "' + rawName + '";</script>';
~~~

thì cần phân tích ít nhất hai parser: HTML tokenizer và JavaScript parser. Dấu quote, backslash, line terminators và chuỗi `</script>` có thể thay đổi cú pháp; **HTML text escaping một mình không phải JavaScript literal escaping**.

### Thiết kế giảm số ngôn ngữ lồng nhau

- Dùng external JS code và tải dữ liệu qua JSON API.
- Nếu SSR phải truyền initial state, dùng **HTML-safe JSON serializer** vào một phần tử `<script type="application/json">` được đặt đúng vị trí.
- Client đọc JSON và đưa giá trị vào safe DOM sinks.
- Không gắn raw input vào `eval`, `new Function`, inline handlers, string timers hoặc JavaScript URL.

### Không nhúng dữ liệu vào event handler attribute

~~~html
<!-- Sai về thiết kế: HTML attribute chứa JS source. -->
<button onclick="showUser(USER_JSON)">Xem</button>
~~~

Thay bằng:

~~~javascript
button.addEventListener("click", () => {
  showUser(userObject);
});
~~~

Không cần tạo một JavaScript literal bằng string rồi đặt vào attribute. Đó chính là cách **loại bỏ một sink**, giảm số cơ chế escaping phải chứng minh.

## 14. JSON API và JSON nhúng HTML là hai sinks khác nhau

HTTP JSON response:

~~~http
Content-Type: application/json

{"message":"<strong>Chào bạn</strong>"}
~~~

Nếu data được xử lý như JSON đúng content type, dấu `<` không tự trở thành HTML tag. Dùng serializer:

~~~javascript
res.json({ message: record.message });
~~~

Không nên pre-encode toàn bộ `record.message` thành HTML entities chỉ vì dữ liệu có thể được hiển thị trên web. **Client mới biết sink cuối cùng**:

~~~javascript
const data = await response.json();
messageElement.textContent = data.message;
~~~

### Nhưng JSON trong HTML `script` khác

~~~html
<script type="application/json" id="initial-state">
  USER_SERIALIZED_JSON
</script>
~~~

Dù `type="application/json"`, HTML tokenizer vẫn có thể nhìn thấy **literal closing script tag** trong JSON string. `JSON.stringify` tạo đúng JSON grammar, **không tự bảo vệ HTML raw-text boundary**.

Một helper minh họa:

~~~javascript
function serializeForHtmlScript(rawData) {
  const json = JSON.stringify(rawData);
  if (typeof json !== "string") {
    throw new TypeError("Not a serializable JSON value");
  }

  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const original = {
  text: "</script><b>test fixture</b>"
};
const serialized = serializeForHtmlScript(original);
console.log(JSON.parse(serialized).text === original.text); // true
~~~

`"\\u003c"` phải tạo **literal backslash-u escape** trong serialized JSON, không phải ký tự `<`. Browser không còn nhìn thấy literal `</script>` trong source, nhưng JSON.parse khôi phục dữ liệu text nguyên nghĩa.

**Không đưa chính string đã HTML-escaped kiểu `&quot;` vào script JSON rồi mong `JSON.parse` hoạt động**. HTML character references không được giải mã như text node trong script raw-text content. Trong ứng dụng thật, ưu tiên helper **framework-specific và đã được kiểm thử** dành cho script data embedding.

## 15. CSS sinks: typed property thay vì raw stylesheet text

Nếu UI chỉ cần màu sắc, chọn một value grammar hẹp:

~~~javascript
function requireHexColor(raw) {
  if (typeof raw !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(raw)) {
    throw new TypeError("Invalid color");
  }
  return raw;
}

function renderLabelColor(label, rawColor) {
  label.style.color = requireHexColor(rawColor);
}
~~~

Đây không phải **CSS escape mọi ngữ cảnh**. Nếu user kiểm soát raw string trong:

~~~javascript
element.style.cssText = userCss;
~~~

thì họ có thể ảnh hưởng tới declaration list, CSS functions, URL-bearing properties và UI behavior theo engine. HTML text escaping **không bảo vệ CSS grammar**.

### Giá trị CSS và CSS identifier khác nhau

`CSS.escape(id)` hỗ trợ khi đưa một **CSS identifier** vào selector:

~~~javascript
const element = document.querySelector("#" + CSS.escape(rawId));
~~~

Nó không phải cách kiểm `color`, `background-image` hoặc `width`. Nếu chỉ tìm theo ID, `document.getElementById(rawId)` tránh cả bước dựng CSS selector.

Với một class/color/font choice từ user, tốt hơn là ánh xạ enum → CSS classes/tokens do ứng dụng sở hữu; không chấp nhận arbitrary stylesheet source nếu nghiệp vụ không cần.

## 16. Sink là SQL/query: tham số hóa tại điểm xây truy vấn

Một API nhận `searchTerm` từ JSON và truy vấn database:

~~~javascript
// SAI: raw value tham gia SQL grammar.
const sql =
  "SELECT id FROM products WHERE name = '" +
  searchTerm +
  "'";
~~~

HTML encoding input trước khi gọi query **không phải SQL injection defense**. Thay bằng **parameterization**:

~~~javascript
const result = await db.query(
  "SELECT id, name FROM products " +
  "WHERE tenant_id = $1 AND name = $2",
  [auth.tenantId, searchTerm]
);
~~~

Ở đây **không có HTML encoder**, vì parser đích là SQL. Parameter binding tách value khỏi SQL source; `tenant_id` từ authenticated context bảo vệ **phạm vi dữ liệu**. Giới hạn length, pagination và rate limits vẫn cần riêng.

Nếu sau đó `result.rows[0].name` được render lên web, **đó là một sink mới**; dùng `textContent` hoặc HTML template autoescaping. SQL parameter binding không biến DB output thành trusted HTML.

### Dynamic identifiers khác parameter values

Một driver thường không cho bind arbitrary `ORDER BY columnName` như value parameter. Nếu UI cần chọn sort field:

~~~javascript
const SORT_COLUMNS = Object.freeze({
  newest: "created_at",
  name: "name"
});

const column = SORT_COLUMNS[userSortKey];
if (!Object.prototype.hasOwnProperty.call(
  SORT_COLUMNS, userSortKey
)) {
  throw new TypeError("Invalid sort option");
}

// column chỉ nhận giá trị từ code allowlist.
const sql =
  "SELECT id, name FROM products " +
  "WHERE tenant_id = $1 ORDER BY " + column;
~~~

**Hạn chế:** đoạn code là minh họa xây cấu trúc SQL từ allowlist, không thay code database-level authorization, limit hoặc total query policy. Không nối raw column string từ request.

## 17. Sink là OS command: argv không phải HTML string

Một worker có thể cần chạy tool xử lý ảnh. Giá trị `fileId` chỉ để tìm một file thuộc quyền:

~~~text
fileId
 -> kiểm principal/tenant
 -> tra server-owned storage path
 -> chọn executable cố định
 -> argv với flags/arguments có cấu trúc
 -> sandbox + resource limits
~~~

Phản mẫu:

~~~javascript
// SAI: tạo command source từ raw filename.
exec("converter " + originalFileName + " output.png");
~~~

Cách gần ranh giới đúng hơn:

~~~javascript
import { execFile } from "node:child_process";

function runConverter(approvedInputPath, approvedOutputPath) {
  return execFile(
    "/usr/local/bin/converter",
    ["--input", approvedInputPath, "--output", approvedOutputPath],
    { shell: false, timeout: 3000 }
  );
}
~~~

`approvedInputPath`/`approvedOutputPath` phải được tạo từ **server-controlled workspace**, sau authz và policy đường dẫn; tên executable và flags là minh họa, cần xác minh CLI thật. `shell: false` không chứng minh tool không có **option injection**, nested parsers hoặc parser bugs. Không dùng HTML escaping cho argument values, vì parser đích không phải HTML.

## 18. Sink là NoSQL, LDAP, XPath hoặc search DSL

Một giá trị GraphQL/REST có thể đã đúng kiểu `String` nhưng sau đó đi vào một bộ parser khác:

~~~text
REST JSON string
 -> server
 -> Mongo filter/aggregation
 -> search DSL
 -> LDAP filter
 -> XPath expression
~~~

Ví dụ không an toàn nếu client gửi raw Mongo operators:

~~~javascript
// SAI nếu rawFilter là untrusted object chứa operators.
await collection.find(rawFilter).toArray();
~~~

Thiết kế tốt hơn là nhận **typed allowed fields** và server tự dựng cấu trúc query, với tenant condition từ context:

~~~javascript
const filter = { tenantId: auth.tenantId };
if (typeof input.status === "string" &&
    ALLOWED_STATUSES.has(input.status)) {
  filter.status = input.status;
}
const items = await collection
  .find(filter)
  .limit(50)
  .toArray();
~~~

LDAP và XPath có parameter/binding hoặc các API/query builders riêng tùy engine. Không tự HTML-encode rồi nối vào filter expression; phải dùng **cơ chế bảo vệ grammar của parser thực sự nhận giá trị**. Nếu business cho phép người dùng nhập DSL như một tính năng, cần restrict grammar/permissions và resource budgets.

## 19. Sink là log: structured fields và escaping tại viewer

Một record từ user có thể chứa newline/control characters hoặc HTML-looking text. Khi ghi log:

~~~javascript
logger.info({
  event: "comment_saved",
  userId: auth.userId,
  commentId,
  preview: note.slice(0, 120)
});
~~~

Structured logging và giới hạn độ dài giúp tránh việc raw string bị xem như **nhiều log records** hoặc gây quá tải. Một log aggregator phải **serialize** fields theo định dạng log thực tế.

Nếu dashboard hiển thị log `preview`, lại có **HTML/DOM sink**:

~~~javascript
logPreview.textContent = logEntry.preview;
~~~

Tránh phản mẫu `logPreview.innerHTML = logEntry.preview` hoặc nối raw fields vào HTML template. Việc log đã đi qua hệ thống nội bộ không làm nó thành trusted HTML. Không log tokens/secrets hay raw user data nhạy cảm chỉ để phục vụ việc render.

## 20. Sink là CSV/spreadsheet: serialization và formula semantics

Một tên khách hàng:

~~~text
=SUM(1,1)
~~~

được hiển thị như text trên web nhưng khi xuất sang CSV rồi mở bằng ứng dụng spreadsheet, ký tự đầu có thể được diễn giải theo **formula semantics** tùy client/thiết lập. CSV quotation giải quyết delimiter/quote/newline, **không phải lúc nào cũng vô hiệu hóa việc thực thi công thức**.

### Các lớp bảo vệ khác nhau

1. Tạo CSV bằng serializer đúng chuẩn CSV, không nối raw fields bằng dấu phẩy.
2. Áp dụng **spreadsheet-safe cell policy** với các chuỗi có thể được xem là công thức, theo các clients được hỗ trợ.
3. Giữ đúng kiểu dữ liệu: một numeric field thực sự nên có schema số, không mặc định là một raw string có dấu `=`.
4. Nếu xuất nhiều output formats, mỗi formatter xử lý theo semantics của format đó.
5. Nếu UI hiển thị nội dung CSV raw trên web, dùng **text sink** ở UI.

**Không dùng HTML-escaped string làm dữ liệu nguồn của CSV.** Nó không bảo vệ formula semantics và làm thay đổi text hiển thị. Với files có khả năng chứa công thức, phải kiểm tải xuống, quyền truy cập và cách ứng dụng spreadsheet tiêu thụ.

## 21. Sink là HTTP header: đừng dùng HTML encoder cho filename

Khi download một file:

~~~http
Content-Disposition: attachment; filename="report.csv"
~~~

Nếu `displayName` có quotes, CR/LF, Unicode hoặc control characters, tự nối raw string vào header có thể tạo lỗi syntax hoặc nguy cơ header splitting/log injection nếu platform không có kiểm soát.

~~~javascript
// SAI: HTML entities không phải grammar Content-Disposition.
const header =
  'attachment; filename="' + escapeHtmlText(displayName) + '"';
~~~

Giải pháp: dùng **HTTP header builder** của framework/thư viện, xử lý cả `filename` và `filename*` khi phù hợp, reject control chars, giới hạn chiều dài và đặt header sau khi kiểm quyền download. Với file storage, lưu **opaque storage key** khác **displayName** để dữ liệu hiển thị không quyết định đường dẫn.

Tại web UI, cùng displayName lại chỉ cần:

~~~javascript
fileNameElement.textContent = record.displayName;
~~~

Hai output consumers dùng **hai representations khác nhau từ cùng một plain text**. Đây là ví dụ đặc trưng cho encode tại sink.

## 22. HTML sanitizer dành cho rich HTML, không phải text encoder

Nếu nghiệp vụ cho phép định dạng như **in đậm, danh sách, liên kết**, dữ liệu đầu vào **không còn là plain text**. Nó có thể là Markdown hoặc HTML fragment.

~~~text
Raw rich content
 -> Parser / structured document model
 -> Allowlist elements, attributes, URLs
 -> Approved HTML fragment
 -> HTML-rendering sink
~~~

### Điều cần tránh

~~~javascript
// SAI nếu rawHtml là input người dùng.
container.innerHTML = rawHtml;

// Không phải sanitizer:
container.innerHTML = rawHtml.replaceAll("<script>", "");
~~~

Sanitizer phải **HTML-aware**, xử lý browser parsing, namespaces, URL-bearing attributes, event handlers, markup nesting và các features thực sự cho phép. Dùng thư viện được duy trì với policy đúng API/version; không chỉ regex cắt chuỗi.

### Pseudocode kiến trúc

~~~javascript
function renderRichHtml(target, rawHtml, sanitizer) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 50_000) {
    throw new TypeError("Invalid rich text");
  }

  const approved = sanitizer.sanitizeForRichText(rawHtml);
  // Chỉ khi sanitizer thực sự enforce allowlist:
  target.innerHTML = approved;
}
~~~

`sanitizeForRichText` là **interface giả định**; không tự tồn tại trong DOM hoặc mọi thư viện. Với CSP Trusted Types trên browsers hỗ trợ, dùng `TrustedHTML` qua một policy chỉ gọi sanitizer đã duyệt, không tạo trust-all policy trả raw input.

### “Sanitize tại lúc lưu” hay “sanitize tại lúc render”?

Có thể lựa chọn tùy data contract, nhưng phải **xác định rõ representation đã lưu**:

- **Plain text**: không HTML-encode khi lưu; text render tại sink.
- **Raw Markdown/rich source**: có parser/sanitizer khi xuất ra HTML; re-evaluate policy khi renderer thay đổi.
- **Sanitized HTML** đã lưu: vẫn gắn với policy/version và chỉ được dùng tại **approved HTML fragment sink**. Nếu sau này HTML được đưa vào JavaScript string/attribute hoặc bị mutate sau sanitize, chính sách cũ không đảm bảo an toàn.

Không vì một field được đặt tên `safeHtml` mà nó tự là **safe URL, safe CSS hoặc safe JavaScript**.

## 23. Framework autoescaping thực chất là encode tại render sink

Nhiều framework tự thực hiện context-safe handling khi đặt dữ liệu vào các vị trí thông thường:

~~~jsx
// React JSX: string được render như text, không phải HTML source.
function Note({ note }) {
  return <p>{note.body}</p>;
}
~~~

~~~vue
<template>
  <p>{{ note.body }}</p>
</template>
~~~

~~~handlebars
<p>{{body}}</p>
~~~

Với HTML templates có **autoescaping bật**, controller/model nên cung cấp **raw text**, và template đảm nhận escaping ở đúng vị trí. Đây là cách tránh encoding quá sớm ở tầng business.

### Bypass APIs cần review riêng

| Framework/engine | Binding cho plain text | Raw HTML/bypass cần cảnh giác |
|---|---|---|
| React | `{string}` trong JSX | `dangerouslySetInnerHTML`, ref DOM `innerHTML` |
| Vue | `{{ value }}` | `v-html`, runtime template compilation |
| Angular | Text interpolation | `bypassSecurityTrustHtml`, native DOM sinks |
| Svelte | `{value}` | `{@html value}` |
| Handlebars | `{{value}}` | `{{{value}}}`, SafeString |
| Jinja2 | `{{ value }}` với HTML autoescape | `|safe`, autoescape disabled |
| Django templates | `{{ value }}` với autoescape | `safe`, autoescape off |
| Thymeleaf | `th:text` | `th:utext` |

Việc framework escape HTML text **không chứng minh mọi URL/style/JS binding đều an toàn**. Kiểm phiên bản và semantics của từng property/template engine. Với một URL, validation về scheme/host vẫn cần ngay khi tạo link.

## 24. Server-side rendering (SSR): dữ liệu qua template, script và hydration

Một trang SSR có thể chứa ba phiên bản của một field:

~~~html
<h1>DISPLAY_NAME_TEXT</h1>
<a href="PROFILE_URL">Hồ sơ</a>
<script type="application/json" id="state">INITIAL_STATE</script>
~~~

Nếu controller pre-encode `displayName` một lần rồi đưa chuỗi đó vào cả ba chỗ, không có lý do gì nó đúng ở mọi context.

### Phân chia trách nhiệm

1. Controller/service trả **typed data** (`displayName: PlainText`, `profileId: OpaqueID`).
2. HTML template dùng **text binding/HTML escaping** cho `h1`.
3. URL builder tạo profile path từ ID; template dùng **safe attribute rendering** cho `href`.
4. Initial state được serialize theo **HTML-safe JSON script data context**, không dùng raw `JSON.stringify` trong `script` element.
5. Client hydrate/parse dữ liệu và dùng safe framework binding; không decode HTML entities rồi đưa vào `innerHTML`.

Hydration có thể tạo một vòng dataflow mới: server render an toàn không bảo vệ `useEffect` hoặc third-party library nếu client sau đó dùng `innerHTML`.

## 25. BFF, REST và microservices: không gắn nhãn “đã escape” xuyên dịch vụ

Một hệ thống gồm browser → BFF → GraphQL → database → email worker:

~~~mermaid
flowchart LR
    A["Browser/API caller"] --> B["BFF"]
    B --> C["GraphQL resolver"]
    C --> D["Database"]
    D --> E["Email worker"]
    D --> F["Admin UI"]
    E --> G["HTML email"]
    F --> H["DOM text/link/rich HTML"]
~~~

Một anti-pattern là API trả:

~~~json
{
  "displayNameHtmlSafe": "&lt;Minh&gt;",
  "website": "https://example.test",
  "commentHtmlSafe": "&lt;b&gt;Hi&lt;/b&gt;"
}
~~~

Tên field `HtmlSafe` chỉ nói về **một representation**, không phải khả năng dùng ở tất cả sinks. Worker email có thể cần HTML text escaping, UI có thể cần textContent, mobile app cần raw Unicode string, exporter PDF cần renderer khác.

### Hợp đồng dữ liệu bền vững

~~~json
{
  "displayName": "<Minh>",
  "websiteUrl": "https://example.test",
  "commentText": "<b>Hi</b>"
}
~~~

API dùng JSON serializer; mỗi client/worker áp dụng output policy. Những consumers cần HTML rich text phải nhận **typed rich-content field riêng** thay vì tự nâng cấp `commentText` thành HTML.

## 26. “Decode rồi validate” khác “validate rồi decode”

Ví dụ một giá trị URL được percent-encode hoặc một record chứa HTML entity:

~~~text
%2e%2e%2f
&lt;script&gt;
~~~

Các chuỗi trên là **text**, có thể được decode khác nhau bởi URL router, framework, parser HTML hoặc một helper của ứng dụng.

### Lỗi thứ tự xử lý

~~~text
Validation(rawText)
  -> decodeURIComponent(rawText)
  -> dùng kết quả đã đổi vào file path/query/URL
~~~

Nếu validation dựa trên giả định dữ liệu không chứa dấu `/`, một percent-encoded slash có thể làm đổi cấu trúc **sau** validation. Mỗi transformation có thể tạo ra một dữ liệu mới mang cú pháp đặc biệt đối với sink kế tiếp.

### Nguyên tắc an toàn

1. Định nghĩa **boundary nào sở hữu việc decode** và mỗi dạng dữ liệu được decode mấy lần.
2. Kiểm **canonical, decoded representation** ở đúng lớp trước khi sử dụng làm path/identifier/URL.
3. Không thực hiện double-decode tùy tiện hay để hai proxies/frameworks hiểu path khác nhau.
4. Với output HTML, đừng HTML-decode chuỗi đã escape rồi cho vào `innerHTML`.
5. Nếu framework tự decode body/query, validation ứng dụng phải dựa trên **giá trị framework đã cung cấp**, không dựa vào phiên bản raw từ nơi khác.

**Canonicalization** phục vụ consistency và validation, không thay **contextual encoding tại output sink**. Mỗi parser có cách decode khác nhau; không dùng một vòng encode/decode tổng quát cho mọi thứ.

## 27. Double encoding: dấu hiệu encoder đặt sai lớp

Input:

~~~text
<i>Lan & Bình</i>
~~~

HTML-encode một lần:

~~~text
&lt;i&gt;Lan &amp; Bình&lt;/i&gt;
~~~

Encode lần thứ hai:

~~~text
&amp;lt;i&amp;gt;Lan &amp;amp; Bình&amp;lt;/i&amp;gt;
~~~

Nếu UI hiển thị `&lt;i&gt;` thay vì `<i>`, nguyên nhân thường là **đã encode trước sink hoặc encode nhiều lần**. Không nên sửa bằng cách “decode một lần cho đẹp” rồi đổ vào một HTML parser. Hãy xác định dữ liệu đầu vào là **plain text hay HTML fragment** và đặt lại phép encoding vào đúng consumer.

### Giới hạn của “idempotent encoder”

Một hàm escape HTML thông thường không được kỳ vọng **idempotent**: chạy hai lần trên một chuỗi đã escape sẽ escape tiếp ký tự `&`. Thay vì viết heuristic “nếu chứa `&lt;` thì không encode”, hãy quản lý **typed data/representation** rõ ràng và chỉ encode **một lần tại đúng sink**.

## 28. Unicode: dữ liệu chính xác và output-safe là hai thuộc tính độc lập

Một tên người dùng có dấu tiếng Việt, emoji, combining marks hoặc ký tự RTL:

~~~text
Nguyễn Lan 🌿
~~~

cần được giữ nguyên ở representation có nghĩa với nghiệp vụ. Không có lý do tự biến mọi ký tự Unicode thành HTML entities hoặc ASCII escape khi lưu. Browser/template renderer có thể hiển thị Unicode như text nếu dùng đúng encoding/charset.

Các vấn đề cần giải quyết riêng:

- **UTF-8/charset handling** trong HTTP, storage và template.
- Unicode normalization/case folding nếu nghiệp vụ cần so sánh IDs/usernames.
- Confusable characters/homoglyphs cho chống giả mạo tên hiển thị.
- Directionality controls trong UI nếu nhận text từ nhiều ngôn ngữ.
- Length limits theo bytes/code points/graphemes tùy trường dữ liệu.

**HTML output encoding không giải quyết toàn bộ Unicode spoofing**; ngược lại, một normalization áp dụng cho định danh không làm text an toàn khi đưa vào HTML parser.

## 29. Tư duy kiểu dữ liệu: không coi mọi giá trị đều chỉ là `string`

Khi một field đã đi qua nhiều services, kiểu `string` không truyền đạt đủ ý nghĩa: `commentText`, `websiteUrl`, `approvedHtml`, `fileId` đều là string nhưng có quyền và parser khác nhau.

Một convention có thể là:

~~~text
PlainText             -> safe DOM text / HTML text template
OpaqueResourceId      -> lookup + authorization, không thành path raw
ApprovedExternalUrl   -> safe URL property, policy về scheme/host
ApprovedColorToken    -> style.color / CSS class
ApprovedRichHtml      -> trusted HTML fragment sink, đúng policy/version
SqlBoundValue         -> DB parameter binding, không nối SQL source
~~~

Điều này không đòi hỏi phải có class riêng cho mọi field. Có thể dùng DTO schemas, TypeScript branded types, constructors đóng trong module hoặc một render service có API hẹp.

### Minh họa render API hẹp

~~~javascript
function renderTitle(host, title) {
  if (typeof title !== "string") {
    throw new TypeError("Title must be text");
  }
  host.textContent = title;
}

function renderExternalLink(anchor, url, label) {
  anchor.href = approvedHttpsLink(url);
  anchor.textContent = label;
  anchor.rel = "noopener noreferrer";
}

function renderColor(label, color) {
  label.style.color = requireHexColor(color);
}
~~~

Không có hàm `renderWhateverAsSafeString` để tránh biến một context-specific requirement thành cờ `isSafe: true` dùng khắp codebase.

### Không tin một `{ value: ... }` object chỉ vì shape

Một codebase TypeScript có `ApprovedUrl` type có thể giúp compiler cảnh báo, nhưng **runtime JavaScript hoặc JSON có thể giả mạo một object giống cấu trúc**. Các trusted wrapper cần được tạo qua code kiểm định và không bị bypass khi dữ liệu đến từ mạng, storage hoặc queue.

## 30. API design: phân biệt các điểm render được phép

Thay vì một hàm render generic:

~~~javascript
// SAI: flag quyết định dùng HTML parser nhưng không có contract rõ.
function render(host, value, isHtml) {
  host.innerHTML = isHtml ? value : escapeHtmlText(value);
}
~~~

Hàm trên luôn đưa dữ liệu qua `innerHTML` và cho caller quyết định khi nào “trusted”. Nếu caller nhầm `isHtml`, dữ liệu raw đi vào parser.

Thiết kế tách API:

~~~javascript
function setPlainText(host, rawText) {
  if (typeof rawText !== "string") {
    throw new TypeError("Expected plain text");
  }
  host.textContent = rawText;
}

function setApprovedRichHtml(host, value, sanitizer) {
  if (typeof value !== "string") {
    throw new TypeError("Expected rich text source");
  }
  // Sanitizer cần là implementation HTML-aware đã được review.
  host.innerHTML = sanitizer.toApprovedHtml(value);
}
~~~

`toApprovedHtml` là interface được ví dụ hóa, **không phải API chung của mọi sanitizer**. Nếu dùng Trusted Types, rich HTML flow có thể trả `TrustedHTML` thay vì string, nhưng policy phải thực sự gọi sanitizer.

### Vì sao không chỉ đặt tên `safeHtml`?

Một chuỗi đã được HTML text-escaped chỉ an toàn khi được parse như **HTML text**. Một chuỗi đã sanitized thành HTML fragment chỉ có thể được render theo **HTML fragment policy**. Nếu đưa cùng string vào JavaScript source hoặc CSS declaration, nhãn `safeHtml` không còn ý nghĩa.

## 31. Một dữ liệu được dùng ở hai sinks trong cùng component

Ví dụ UI có hai vị trí:

~~~html
<h2>USER_NAME</h2>
<a href="USER_WEBSITE">Website</a>
~~~

Không được viết:

~~~javascript
// SAI: cùng một encoder cho text và URL.
const html =
  "<h2>" + escapeHtmlText(userName) + "</h2>" +
  '<a href="' + escapeHtmlText(website) + '">Website</a>';
~~~

Phần `h2` có thể được escape đúng về cú pháp HTML text, nhưng link `website` vẫn cần URL scheme/host/destination policy. Thiết kế DOM:

~~~javascript
function renderProfile(host, profile) {
  const title = document.createElement("h2");
  title.textContent = profile.displayName;

  const link = document.createElement("a");
  link.textContent = "Website";
  link.href = approvedHttpsLink(profile.websiteUrl);
  link.rel = "noopener noreferrer";

  host.replaceChildren(title, link);
}
~~~

**Chúng ta không cần “encode càng nhiều càng tốt”**; chúng ta cần **không nhầm vị trí được phép diễn giải**. Dữ liệu vẫn được giữ nguyên trong model và đi qua hai APIs chuyên biệt.

## 32. Sink ẩn trong third-party components

Không phải lúc nào `innerHTML` nằm trong code của đội ứng dụng. Một widget có thể nhận:

~~~javascript
thirdPartyChart.setTooltipContent(record.description);
markdownRenderer.render(record.markdown);
tableWidget.setCellHtml(record.name);
~~~

Một API tên là `setTooltipContent` có thể dùng `textContent`, tạo một DOM subtree, hoặc dùng `innerHTML`. Không thể suy bằng tên. Khi chọn dependencies:

1. Xác định **data contract**: text hay HTML markup?
2. Kiểm implementation/docs/version của library đang dùng.
3. Nếu library hỗ trợ callbacks tạo DOM nodes, ưu tiên **text node construction** thay raw HTML strings.
4. Nếu buộc nhận HTML, chọn một sanitizer HTML-aware và output policy cụ thể.
5. Nếu library dùng template expressions hay eval, xem đó là một **execution sink**, không chỉ UI text.
6. Có regression test sau mỗi lần nâng version.

### Ví dụ callback tạo node thay HTML source

~~~javascript
function makeTooltipNode(description) {
  const span = document.createElement("span");
  span.className = "tooltip-text";
  span.textContent = description;
  return span;
}
~~~

Nếu widget chỉ nhận HTML string, cần biết contract và giới hạn, không tự chuyển raw data thành HTML rồi tin rằng thư viện sẽ escape.

## 33. Async workers: dữ liệu cũ có thể đi tới sink mới

Một hệ thống nhận `ticket.description`, lưu DB, rồi hôm sau tạo email và CSV report:

~~~text
Ticket API
 -> validate + store plain text
 -> queue event with ticket ID
 -> email worker -> HTML email template
 -> reporting worker -> CSV serializer
 -> admin web -> DOM text
~~~

Lỗi **second-order injection** xảy ra khi dữ liệu được xem là vô hại lúc nhập nhưng trở thành cú pháp tại consumer muộn hơn. Để ngăn:

- Queue nên mang **resource ID** và operation type thay vì một chuỗi HTML source tự do.
- Worker tra dữ liệu theo principal/tenant/permission hiện tại.
- Tại email sink, dùng HTML template autoescaping và URL policies.
- Tại CSV sink, dùng spreadsheet-safe cell policy và CSV serializer.
- Tại admin dashboard, dùng DOM text hoặc approved rich HTML renderer.
- Không đánh dấu record là “trusted output” do nó từng được render ở một màn hình khác.

### Trường hợp quyền thay đổi giữa enqueue và run

Nếu user mất quyền đọc tài liệu sau khi job được enqueue, worker không được dùng tài khoản service admin để gửi nội dung trái quyền chỉ vì task ID còn tồn tại. **Encode tại sink không thay authorization lúc phát hành dữ liệu.**

## 34. SSR streaming, partial templates và boundaries bị chia nhỏ

Một số server render HTML dưới dạng streaming chunks. Dữ liệu user có thể được chèn vào nhiều thời điểm, thậm chí trong các fragments khác nhau:

~~~text
Chunk 1: <div title="
Chunk 2: USER_DATA
Chunk 3: ">...</div>
~~~

Nếu consumer encode theo HTML text thay vì **quoted attribute context đang mở**, ranh giới quote có thể bị phá vỡ. Vì vậy:

1. Dùng template engine/compiler **nắm được toàn bộ output context**.
2. Không để một service trả raw HTML fragment mà caller không biết nó sẽ nối vào text/attribute/script.
3. Không “mã hóa trước” ở service producer rồi cho service consumer ghép tùy ý.
4. Giữ một **type contract cho mỗi fragment**, chẳng hạn plain text, sanitized HTML fragment, URL.
5. Test output sau khi **browser parse toàn bộ response**, không chỉ kiểm từng chunk string độc lập.

Trong streaming SSR, việc một chunk tạm thời chưa khép quote/tag không tự là lỗ hổng; nguy cơ nằm ở cách dữ liệu không đáng tin được nối vào **parser state** và ở việc các layers mất thông tin về context.

## 35. Taint analysis: xác định dataflow tới sink thật

Trong code review hoặc static analysis, đánh dấu source và sink:

~~~text
Source: req.query.name
  -> normalizeName(...)
  -> customerRepo.save(...)
  -> customerRepo.get(...)
  -> renderAdminCustomer(...)
  -> element.innerHTML = customer.name
     ^^^ HTML parsing sink
~~~

Nếu người đọc chỉ grep `req.query.name` hoặc chỉ xem validation ở API nhận input, có thể bỏ sót **stored XSS** sau nhiều bước.

### Hướng phân tích

1. **Sources:** request/user-generated text, webhook, file metadata, DB/queue records, AI output.
2. **Transforms:** trims, decoders, normalizers, serializations, string concatenations, template helpers.
3. **Context changes:** JSON → HTML, URL → HTML attribute, Markdown → HTML, plain text → SQL/CLI, CSV → spreadsheet.
4. **Sinks:** DOM innerHTML, dangerous URLs, script, CSS, SQL string, OS command, response headers, CSV cells.
5. **Guards:** authorization, validation, trusted builders, context encoder, sanitizer, parameterized API.
6. **Evidence:** source code path và tests khẳng định guard nằm **trước sink thực sự**.

### Về “sanitizer” trong static analysis

Không nên cấu hình công cụ coi một `escapeHtmlText` là sanitizer **toàn cục**. Nó chỉ có nghĩa trong HTML text context. Nếu đưa kết quả qua `decodeEntities` hoặc vào URL/SQL/JS, ta phải đánh dấu **context chuyển đổi** và xem xét lại dữ liệu.

## 36. Tên hàm và variable không đủ chứng minh dữ liệu đã an toàn

Những tên sau không mang bảo đảm nếu không có implementation kiểm chứng:

~~~javascript
const safeString = raw;
const sanitized = raw.replace("<script>", "");
const trustedUrl = "https://" + rawHost;
const secureHtml = escapeHtmlText(raw);
~~~

- `safeString` chỉ là tên.
- `replace("<script>", "")` không phải HTML parser/sanitizer.
- `"https://" + rawHost` vẫn chưa kiểm host/URL parser semantics.
- `secureHtml` nếu đúng HTML text escaping cũng chỉ an toàn **trong HTML text context**, không phải trong script hoặc URL.

### Nguyên tắc code review

Đừng hỏi “giá trị đã được sanitize chưa?” mà hỏi:

> “Nó sẽ đi vào parser nào; đã dùng API/context guard nào, tại dòng code nào, và có transformation nào sau guard không?”

Câu trả lời này phải có **đường đi dữ liệu cụ thể**, không chỉ khẳng định chung chung rằng backend đã kiểm input.

## 37. CSP và Trusted Types: bảo vệ bổ sung sát HTML/DOM sinks

Một ứng dụng có thể triển khai **Content Security Policy** để hạn chế inline scripts và sources, kết hợp **Trusted Types** tại browser hỗ trợ để kiểm một số DOM injection sinks.

Ví dụ CSP mang tính khái niệm:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REQUEST_NONCE'; object-src 'none'; base-uri 'self'
~~~

`REQUEST_NONCE` là placeholder: hệ thống thật phải tạo nonce đủ ngẫu nhiên, mới cho mỗi response và cấu hình đúng với scripts được phép. Không copy placeholder làm nonce cố định.

### Những gì các lớp này không thay được

- HTML text vẫn cần safe text rendering.
- URL destination và attributes vẫn cần policy phù hợp.
- Rich HTML vẫn cần sanitizer.
- SQL/OS/NoSQL vẫn cần bảo vệ ở parser riêng.
- User vẫn cần authorization để đọc dữ liệu.

Trusted Types giúp hạn chế một số string-to-DOM sinks nhưng **không tự sanitize**. Policy có thể tạo `TrustedHTML` từ một sanitizer đã kiểm chứng; policy trả raw user HTML chỉ biến lỗi thành một “trusted” value không an toàn. Browser support và CSP enforcement phải được kiểm trong môi trường dùng thực tế.

## 38. Chiến lược test: kiểm cả hiển thị đúng và không có side effect

Một test chỉ assert string `"&lt;...&gt;"` có thể **bỏ qua vấn đề sink thực tế**. Chẳng hạn HTML source đã escape đúng nhưng một script phía client decode rồi gọi `innerHTML`, hoặc một URL attribute chứa scheme không được cho phép.

Chia tests thành các cấp:

| Cấp | Kiểm chứng | Giới hạn |
|---|---|---|
| **Unit encoding** | Ký tự/representation đúng cho một context | Không mô phỏng browser DOM/authorization |
| **Component DOM** | Không tạo thêm DOM nodes/handlers từ plain text | Có thể không kiểm server/DB |
| **Integration source→sink** | Dữ liệu qua API/storage/renderer và tới sink đúng | Cần fixtures và quyền đầy đủ |
| **Browser E2E** | HTML parser, DOM, event behavior, CSP | Chạy trong browser hỗ trợ thực tế |
| **Downstream query tests** | SQL/CLI/NoSQL nhận parameters/argv đúng | Không tự chứng minh mọi authz/resource limit |
| **Authorization tests** | Dữ liệu trái quyền không được đọc/hiển thị/xuất | Cần kiểm data access, không chỉ DOM |

Một input **có dấu `<` hợp lệ** không nên bị làm hỏng chỉ để pass security tests. Tiêu chí đúng là **nội dung hiển thị chính xác, không bị parser diễn giải ngoài ý định**.

## 39. Node.js unit tests: encode HTML source tại sink

Giả định `escapeHtmlText` và `renderCommentHtml` ở mục 8 đã được export từ module ứng dụng.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("HTML source string escapes plain-text comment", () => {
  const raw = '<strong title="a&b">Lan</strong>';
  const html = renderCommentHtml(raw);

  assert.equal(
    html,
    "<p>&lt;strong title=&quot;a&amp;b&quot;&gt;" +
      "Lan&lt;/strong&gt;</p>"
  );
  assert.equal(html.includes("<strong"), false);
});

test("ampersand must be escaped before other characters", () => {
  assert.equal(escapeHtmlText("a&b"), "a&amp;b");
  assert.equal(escapeHtmlText("&lt;"), "&amp;lt;");
});

test("HTML encoder does not coerce arbitrary objects to text", () => {
  for (const value of [null, 42, false, {}, []]) {
    assert.throws(() => escapeHtmlText(value), TypeError);
  }
});
~~~

Các tests xác minh **HTML text source escaping**, không cho phép dùng hàm ấy như URL validator hoặc JavaScript string encoder. Cần bổ sung browser DOM tests ở các vị trí render thực tế.

### Test double encoding như một lỗi dữ liệu

~~~javascript
test("pre-encoded value differs from the canonical text", () => {
  const source = "<i>Mai</i>";
  const htmlEncoded = escapeHtmlText(source);
  const twice = escapeHtmlText(htmlEncoded);

  assert.equal(htmlEncoded, "&lt;i&gt;Mai&lt;/i&gt;");
  assert.equal(twice, "&amp;lt;i&amp;gt;Mai&amp;lt;/i&amp;gt;");
  assert.notEqual(twice, htmlEncoded);
});
~~~

Test này cho thấy encoding **không idempotent**. Không dùng nó làm lý do viết một “smart decoder” bỏ encoding; dùng canonical data và encode tại consumer.

## 40. DOM tests: cùng text, hai sinks cho kết quả khác nhau

Ví dụ chạy trong browser hoặc `jsdom` được cấu hình:

~~~javascript
const host = document.createElement("div");
const raw = '<b title="fixture">Chào bạn</b>';

host.textContent = raw;
console.assert(host.textContent === raw);
console.assert(host.querySelector("b") === null);

// Dùng một host khác chỉ để quan sát parser behavior.
const parserHost = document.createElement("div");
parserHost.innerHTML = raw;
console.assert(parserHost.querySelector("b") !== null);
~~~

Trong ví dụ, `innerHTML` tạo node `b` nhưng không chạy mã độc. **Đó là minh chứng sink khác nhau**, không phải đề xuất dùng `innerHTML` để render user input.

### Một test độc lập cho `textContent`

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("safe text sink does not create HTML elements", () => {
  const element = document.createElement("div");
  const raw = '<img src="invalid" onerror="alert(1)">';

  element.textContent = raw;
  assert.equal(element.textContent, raw);
  assert.equal(element.querySelectorAll("img").length, 0);
  assert.equal(element.childNodes.length, 1);
  assert.equal(element.firstChild.nodeType, Node.TEXT_NODE);
});
~~~

Test này cần DOM environment (browser/jsdom); không phải Node.js `node:test` trần có `document` sẵn. Với browser E2E, test chính trang/route nơi ứng dụng đang dùng dữ liệu.

## 41. Unit tests: URL policy không được thay bằng HTML escaping

Ví dụ với `approvedHttpsLink`, `buildSearchUrl` và `documentDownloadHref`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("HTTPS link policy rejects unwanted schemes", () => {
  assert.equal(
    approvedHttpsLink("https://example.test/docs"),
    "https://example.test/docs"
  );

  for (const invalid of [
    "javascript:alert(1)",
    "data:text/html,fixture",
    "file:///etc/hosts",
    "http://example.test/docs",
    "https://user:pass@example.test/",
    "/relative/path",
    "",
    null
  ]) {
    assert.throws(() => approvedHttpsLink(invalid));
  }
});

test("search URL builder keeps raw text in one parameter", () => {
  const value = 'a&b?c#d "test"';
  const url = buildSearchUrl(value);

  assert.equal(url.pathname, "/search");
  assert.equal(url.searchParams.get("q"), value);
  assert.equal([...url.searchParams.keys()].length, 1);
});

test("file route accepts opaque IDs but not traversal strings", () => {
  assert.equal(
    documentDownloadHref("file_42"),
    "/files/file_42/download"
  );
  for (const raw of [
    "../secret", "..", "a/b", "a%2Fb", "", null
  ]) {
    assert.throws(() => documentDownloadHref(raw));
  }
});
~~~

**Giới hạn:** một HTTPS link có thể vẫn trỏ tới site lừa đảo hoặc domain không được sản phẩm cấp phép; nếu app cần trusted host allowlist, thêm policy và tests riêng. Nếu server fetch URL, cần SSRF controls; encode tại link sink không thay network authorization.

## 42. Unit tests: JSON HTML-safe script data round trip

Giả định `serializeForHtmlScript` ở mục 14:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("script JSON serialization does not expose closing tag", () => {
  const raw = {
    text: "</script><b>example</b>",
    quote: "O'Neil",
    unicode: "\u2028\u2029"
  };

  const serialized = serializeForHtmlScript(raw);

  assert.equal(serialized.includes("<"), false);
  assert.equal(serialized.toLowerCase().includes("</script"), false);
  assert.equal(serialized.includes("\u2028"), false);
  assert.equal(serialized.includes("\u2029"), false);
  assert.deepEqual(JSON.parse(serialized), raw);
});

test("script JSON serializer rejects undefined top level", () => {
  assert.throws(() => serializeForHtmlScript(undefined), TypeError);
});
~~~

Với `<script type="application/json">`, nên có **browser integration test** xác minh HTML parser không làm vỡ element. Test JSON round-trip chỉ xác minh serializer; browser test mới chứng minh việc nhúng vào HTML source không tạo tags ngoài ý muốn.

### JSON response không cần dùng script serializer một cách mù quáng

Nếu dữ liệu được trả qua HTTP `Content-Type: application/json`, JSON serializer là cơ chế đúng. Nếu một client sau đó render JSON value bằng `innerHTML`, việc server đã dùng HTML-safe script serializer **không biến mọi JSON value thành safe HTML**. Tại client sink, chọn `textContent` hoặc approved rich HTML policy.

## 43. Integration test: SQL binding và render text

Một test tích hợp theo chuỗi:

~~~text
POST comment
 -> validate plain text
 -> save raw text via SQL bound parameter
 -> GET comment as JSON
 -> render textContent
~~~

Assertions:

1. DB layer nhận `comment` qua **bound parameter**, không ghép raw text vào SQL.
2. DB lưu đúng chuỗi gốc (không lưu HTML entities).
3. GET API trả `application/json` với field `comment` khôi phục chính xác.
4. Frontend nhận JSON và dùng `textContent`, không tạo HTML element từ text.
5. User khác tenant không lấy được comment ngay từ API, bất kể UI render an toàn.

### Ví dụ spy query có tham số

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("database stores unescaped text as a bound value", async () => {
  let captured;
  const db = {
    query: async (sql, args) => {
      captured = { sql, args };
      return { rowCount: 1 };
    }
  };

  const raw = "O'Neil <b>test</b> & QA";
  await db.query(
    "INSERT INTO comments (tenant_id, body) VALUES ($1, $2)",
    ["tenant-A", raw]
  );

  assert.equal(captured.sql.includes(raw), false);
  assert.deepEqual(captured.args, ["tenant-A", raw]);
});
~~~

Đây chỉ kiểm **cách gọi driver**, không chứng minh một service tự xác thực `tenant-A`; trong ứng dụng thật tenant phải đến từ authenticated context. Một integration test thực sự phải đi qua repository/service dưới test và kiểm quyền của user theo các tenants khác nhau, không chỉ gọi mock `db.query` trực tiếp.

## 44. Playwright E2E: stored text phải đi đến đúng browser sink

Ví dụ với `@playwright/test`; test đầu tiên chỉ chứng minh DOM behavior bằng fixture cô lập:

~~~javascript
import { test, expect } from "@playwright/test";

test("a stored-looking string remains text", async ({ page }) => {
  await page.setContent('<div id="comment"></div>');
  const source = '<img src="invalid" onerror="alert(1)">';

  await page.locator("#comment").evaluate((host, raw) => {
    host.textContent = raw;
  }, source);

  await expect(page.locator("#comment")).toHaveText(source);
  await expect(page.locator("#comment img")).toHaveCount(0);
  await expect(page.locator("#comment script")).toHaveCount(0);
});

test("link label stays text and destination is a URL", async ({ page }) => {
  await page.setContent('<div id="host"></div>');

  await page.locator("#host").evaluate((host) => {
    const link = document.createElement("a");
    link.textContent = "<b>Profile</b>";
    link.href = "https://example.test/profile";
    host.appendChild(link);
  });

  await expect(page.locator("#host a")).toHaveText("<b>Profile</b>");
  await expect(page.locator("#host b")).toHaveCount(0);
});
~~~

### Bài E2E quan trọng hơn fixture

Với sản phẩm thật:

1. Đăng nhập tenant A bằng tài khoản test.
2. Tạo comment thông qua API được cấp quyền với string chứa HTML-looking text.
3. Đọc lại comment qua API: giá trị trả về **giữ nguyên**.
4. Mở comment ở user page, admin dashboard và preview dialog.
5. Kiểm **không sinh HTML nodes/handlers** khi field là plain text.
6. Mở email preview và CSV export fixtures: mỗi output tuân thủ policy riêng.
7. Đăng nhập tenant B: không được nhận dữ liệu tenant A ngay cả qua API.

Không chạy payload hay thao tác gây hại trên production. Assertions về DOM structure và server calls với fixtures do nhóm sở hữu đủ chứng minh ranh giới rendering.

## 45. Ma trận kiểm thử “encode tại sink”

Bảng sau dùng các test inputs **vô hại trong môi trường cho phép**. Kỳ vọng cần được hiểu theo **loại dữ liệu và sink**, không theo một bộ escaping duy nhất.

| ID | Đường dữ liệu hoặc sink | Kỳ vọng |
|---|---|---|
| ES-01 | Plain text `<b>` → DB | DB giữ nguyên dữ liệu có nghĩa |
| ES-02 | Plain text DB → JSON API | JSON serializer giữ đúng string |
| ES-03 | JSON API → DOM `textContent` | Hiển thị `<b>` như text, không sinh element |
| ES-04 | Plain text → HTML template text | Autoescape ở template, không tạo markup |
| ES-05 | Plain text → HTML source string | HTML text encoder bảo vệ `&`, `<` |
| ES-06 | HTML-encoded input → `textContent` | Test phát hiện double-encoded UI |
| ES-07 | Text đã encoded một lần → encode lần nữa | Test phát hiện representation sai |
| ES-08 | Text → `innerHTML` trực tiếp | Đường code bị cấm hoặc dùng safe alternative |
| ES-09 | `textContent` của `script` → attach DOM | Không nhầm là text-display sink |
| ES-10 | `textContent` của `style` | Không nhầm là plain text display sink |
| ES-11 | Quoted `title` attribute có quotes | Không thoát attribute |
| ES-12 | Unquoted HTML attribute với whitespace | Không đưa user value vào unquoted context |
| ES-13 | User chọn attribute name `onclick` | Reject qua exact allowlist |
| ES-14 | Dynamic tag name từ user | Enum/component allowlist |
| ES-15 | Search text có `&`, `?`, `#` → URL query | Một query parameter đúng value |
| ES-16 | URL path segment chứa `/` hoặc `..` | Reject theo ID grammar |
| ES-17 | File ID hợp lệ nhưng tenant khác | Server authz từ chối |
| ES-18 | External URL `https:` hợp lệ | Cho theo policy link |
| ES-19 | External URL `javascript:` | Scheme policy reject |
| ES-20 | External URL `data:` | Reject nếu product không hỗ trợ |
| ES-21 | External URL có username/password | Reject theo policy minh họa |
| ES-22 | URL trusted-prefix lookalike host | Không bypass exact hostname allowlist |
| ES-23 | Server fetch HTTPS nội bộ | SSRF controls chặn nếu không cấp quyền |
| ES-24 | URL trong HTML `href` | URL policy + quoted attribute serialization |
| ES-25 | URL trong `srcset` | Xử lý grammar nhiều candidates riêng |
| ES-26 | User input trong inline `onclick` | Loại bỏ sink, chuyển sang listener |
| ES-27 | User input trong JavaScript source string | Không nối source, truyền data riêng |
| ES-28 | JSON HTTP response có `</script>` | JSON vẫn đúng; consumer render text |
| ES-29 | JSON nhúng trong HTML `script` | HTML-safe JSON serializer bảo vệ closing tag |
| ES-30 | HTML-escaped JSON ở `script` | Test phát hiện JSON.parse sai/representation lỗi |
| ES-31 | JSON script value được parse rồi đưa `innerHTML` | Chặn tại sink mới |
| ES-32 | CSS `color` có hex hợp lệ | Typed property/allowlist chấp nhận |
| ES-33 | CSS `color` có thêm declarations | Reject |
| ES-34 | Raw `style.cssText` từ user | Reject hoặc thay bằng typed properties |
| ES-35 | Dynamic CSS identifier | `CSS.escape` hoặc DOM lookup không dùng selector |
| ES-36 | User input → SQL query | Bind parameters, không nối SQL source |
| ES-37 | SQL result → web | Vẫn cần DOM/text-safe handling |
| ES-38 | Sort column động → SQL | Server-owned identifier allowlist |
| ES-39 | Raw NoSQL operators từ JSON | Không truyền object trực tiếp vào query |
| ES-40 | User string → command line | Không shell concatenation; argv/CLI policy |
| ES-41 | Raw filename → Content-Disposition | HTTP header serializer, không HTML encoding |
| ES-42 | Filename chứa CRLF | Reject/serialize, không header splitting |
| ES-43 | CSV cell giống formula | Spreadsheet-safe policy theo clients |
| ES-44 | Log message chứa CRLF | Structured, bounded logging |
| ES-45 | Log DB field → admin UI | HTML text sink/autoescape |
| ES-46 | Raw Markdown → HTML renderer | Disable/sanitize raw HTML theo policy |
| ES-47 | Markdown link URL không được phép | URL scheme policy |
| ES-48 | Rich HTML hợp lệ có `strong` | Markup được giữ nếu nằm trong allowlist |
| ES-49 | Rich HTML có event handler | Sanitizer loại bỏ handler |
| ES-50 | Rich HTML đã sanitized rồi nối raw markup | Phát hiện bypass sau sanitizer |
| ES-51 | Approved HTML fragment → JavaScript source | Không tái sử dụng trust qua context |
| ES-52 | React JSX plain text | Không tạo markup từ string |
| ES-53 | React `dangerouslySetInnerHTML` | Chỉ được dùng trong rich HTML flow đã review |
| ES-54 | Vue `v-html` | Sanitizer/allowlist trước sink |
| ES-55 | Jinja2 `|safe` với raw text | Không được bypass |
| ES-56 | SSR stream cắt tại HTML attribute value | Template giữ đúng context xuyên chunks |
| ES-57 | Decode URI sau validation | Revalidate transformed value trước sink |
| ES-58 | HTML entity decode rồi `innerHTML` | Không dùng với plain text |
| ES-59 | Stored comment từ phiên bản cũ → admin | Dùng safe sink theo policy hiện tại |
| ES-60 | Queue record → HTML email | Email template autoescape, resource authz |
| ES-61 | Queue record → CSV export | CSV-specific cell policy, không dùng HTML encoding |
| ES-62 | Third-party tooltip API nhận string | Kiểm API dùng text hay HTML sink thực tế |
| ES-63 | Sanitized rich text → link destination | Kiểm href scheme/host policy |
| ES-64 | CSP không cho inline scripts | Browser enforcement như cấu hình |
| ES-65 | Trusted Types trust-all policy | Review từ chối |
| ES-66 | User B xem record Tenant A | Deny trước read/render dù HTML escaped đúng |
| ES-67 | Unicode/emoji plain text → nhiều outputs | Giá trị hiển thị đúng, không bị double-encode |
| ES-68 | Data bị đổi qua nhiều serializer/deserializer | Kiểm round-trip và context ở consumer mới |
| ES-69 | Error message chứa HTML-looking text | Error UI hiển thị như text |
| ES-70 | Fallback renderer khi rich text sanitizer lỗi | Fail closed, không fallback sang raw `innerHTML` |

### Assertions phải thể hiện được nguyên tắc

- **Dữ liệu được bảo toàn:** plain text vẫn có dấu `<`, quotes, `&`, Unicode như nguồn, trừ khi business validation chủ động loại.
- **Không có grammar injection:** browser không tạo nodes/handlers mới; database nhận bind values; shell không nhận raw command source.
- **Bảo vệ ở đúng consumer:** cùng record hiển thị được ở web/JSON/email/CSV mà không dùng lại một HTML-escaped field.
- **Không vượt quyền:** dữ liệu sai tenant/role không tới output dù rendering an toàn.
- **Không có fallback nguy hiểm:** nếu URL/sanitizer/validator lỗi, không âm thầm chuyển sang raw sink.

## 46. Những hiểu lầm thường gặp

| Nhận định sai | Lý do | Hướng sửa |
|---|---|---|
| “Encode càng sớm càng tốt” | Chưa biết context, phá data model | Encode ở sink, validate sớm theo schema |
| “DB lưu `&lt;` nên không XSS” | UI có thể decode rồi parse lại | Lưu text; render bằng safe sink |
| “Một lần HTML escape là dùng mọi nơi” | URL/JS/CSS/SQL khác grammar | Context-specific API |
| “`textContent` luôn safe ở mọi element” | `script`/`style` có semantics code/CSS | Chỉ dùng cho ordinary text elements |
| “`innerHTML = escapeHtmlText(raw)` luôn tốt” | Có thể hoạt động cho HTML text nhưng dùng parser không cần thiết | `textContent` |
| “`setAttribute` luôn không thực thi” | Event handlers/URL/style attributes có semantics riêng | Allowlist name + sink policy |
| “HTML escaping biến URL thành trusted link” | Scheme/destination vẫn nguy hiểm | URL parser + policy |
| “`encodeURIComponent` thay path authorization” | ID vẫn có thể trỏ sai resource | Opaque ID + server authz |
| “`JSON.stringify` là HTML script sanitizer” | `</script>` ở HTML parser boundary | HTML-safe JSON serializer |
| “`&quot;` đủ cho JS string” | HTML entity khác JS literal grammar | Không tạo inline JS code |
| “CSS.escape dùng được cho mọi CSS” | Nó dành cho CSS identifier | Property-specific policy |
| “SQL parameterization bảo vệ HTML output” | Dữ liệu trả về vẫn có thể là markup | Encode tại browser/template sink |
| “HTML encoding ngăn SQL injection” | SQL parser có grammar riêng | Prepared statement/parameters |
| “NoSQL filter JSON là dữ liệu nên khỏi kiểm” | Operators có syntax riêng | Typed fields/query builder |
| “`SafeString` có nghĩa đã sanitized” | Nhiều engines chỉ bỏ escape | Tạo từ approved policy |
| “Dùng một generic `sanitize` helper là đủ” | Không biết parser context | Helper có contract và type riêng |
| “Markdown không có HTML injection” | Renderer có raw HTML/link features | Restrict renderer + sanitize |
| “File từ DB là trusted HTML” | Đã qua storage không đổi quyền điều khiển | Recheck tại consumer |
| “Đã sanitize từ năm trước vẫn hợp lệ mãi” | Policy/browser/library có thể đổi | Version/review/revalidate |
| “Encode trong repository rồi trả `safeHtml`” | API consumer khác có context khác | Repository trả typed canonical data |
| “URL percent decode sau validation không sao” | Transformed string có syntax mới | Decode đúng layer, revalidate |
| “Double encode chỉ ảnh hưởng thẩm mỹ” | Dev có thể decode/bypass để sửa | Sửa data flow, test sink |
| “Snapshot HTML đủ chứng minh không XSS” | Browser parse/DOM mutation có thể khác | E2E DOM assertions |
| “CSP thay contextual encoding” | CSP không sửa data/sink errors | Defense in depth |
| “Trusted Types trả raw string là bảo mật” | Policy trust-all hợp thức hóa input | Sanitizer thực + policy review |
| “Output encoding xác nhận quyền xem dữ liệu” | Encoding không phải authorization | Check field/resource/tenant scope |

## 47. Checklist code review: encoder có thực sự nằm ở sink?

### A. Source, kiểu dữ liệu và thay đổi ngữ cảnh

1. Dữ liệu đến từ user, URL, database, queue, file, partner hay AI/tool output?
2. Ai có thể sửa dữ liệu ở bất kỳ thời điểm nào?
3. Nó là **plain text, raw rich source, sanitized HTML, URL, ID, CSS token, binary data** hay query parameter?
4. Dữ liệu được lưu nguyên nghĩa hoặc có data contract rõ, không bị HTML-escape chỉ để lưu DB?
5. Có lớp nào tự động decode/normalize không? Thứ tự decode và validate có được chỉ rõ?
6. Có chỗ nào dữ liệu đi từ JSON sang HTML, HTML sang JS, URL sang file path, text sang SQL/CSV không?
7. Có consumer mới dùng một field từng được cho là “safe” ở context cũ không?
8. Dữ liệu cũ/legacy/queue có được xét như untrusted tại sink mới không?

### B. DOM/HTML output sinks

9. Với plain text, có dùng `textContent`, text node hoặc template text interpolation không?
10. Có trường hợp `textContent` nằm trong `script`/`style` element không?
11. Có dùng `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` từ user content không?
12. Nếu xây HTML source, encoder có được chọn **dựa trên vị trí chèn thực tế** không?
13. HTML attribute có dùng quotes quanh value và escape quotes không?
14. Có cho input quyết định raw tag names hoặc attribute names không?
15. Có event handler attributes hoặc dynamic code URLs cần loại bỏ không?
16. Autoescaping có bật đúng template/file type và phù hợp parser context không?
17. Có pre-encode data ở controller khiến framework escape lần nữa không?
18. Có workaround decode entities rồi dùng `innerHTML` để sửa UI không?

### C. URL, script, CSS và nested contexts

19. URL query/path values có được dựng bằng component-aware URL API không?
20. `href`, `src`, `formaction`, `srcset` có scheme/destination policy riêng không?
21. Nếu server fetch URL, có SSRF/redirect/egress policy không?
22. URL path IDs có schema hẹp và server resource authorization không?
23. Có ghép user input vào JavaScript source, inline handlers hoặc `eval` không?
24. JSON trong HTML `script` có HTML-safe JSON serialization không?
25. Có kiểm literal closing script sequence và JSON round-trip không?
26. Client sau JSON.parse có render data bằng safe DOM API không?
27. Raw CSS hoặc dynamic property names có bị cấm/allowlist đúng không?
28. Có nhầm `CSS.escape` (identifier) với CSS property value policy không?
29. SSR/streaming templates có giữ đúng parser state xuyên các fragments không?

### D. Frameworks, rich content và libraries

30. Có các bypass như `dangerouslySetInnerHTML`, `v-html`, `{@html}`, triple mustache, `|safe`, `th:utext` không?
31. Những điểm bypass đó có thật sự dùng sanitizer được duyệt và policy rõ không?
32. Sanitizer có hoạt động theo **API/version thật**, không phải config được đoán không?
33. Có nối strings, mutate DOM hoặc decode dữ liệu **sau sanitization** không?
34. Markdown renderer có giới hạn raw HTML và URL schemes không?
35. Third-party chart/editor/tooltips có dùng HTML parsing sink ở phía trong không?
36. Nếu output là uploaded SVG/HTML/iframe, có sandbox hoặc media-specific policy không?
37. Trusted Types policy có thực sự sanitize, không tạo trust-all wrapper không?

### E. Non-HTML sinks và quyền

38. Database query có dùng prepared statements/bind parameters, không HTML encoding không?
39. Với NoSQL/LDAP/XPath/search DSL, có builder/binding theo grammar thật không?
40. OS commands có tránh shell string và dùng argv/executable policy không?
41. HTTP headers có do header serializer tạo, không dùng HTML entity encoding không?
42. CSV có cả serializer và formula-safe cell policy khi cần không?
43. Logs có structured fields, giới hạn length và viewer render text không?
44. Email HTML có context escaping khác email header/plain text không?
45. Có field/resource/tenant authorization **trước khi đọc và xuất dữ liệu** không?
46. Có resource/time/response size budgets cho các output lớn và worker không?

### F. Tests và vận hành

47. Unit tests kiểm đúng representation, không double encode không?
48. Browser/DOM tests kiểm không tạo HTML elements/handlers từ plain text không?
49. URL tests có `javascript:`, `data:`, wrong hosts, encoded separators và credentials không?
50. JSON script tests có kiểm cả HTML parser boundary và round-trip không?
51. Có cross-consumer tests web/JSON/email/CSV với cùng record không?
52. Có tests phát hiện việc decode/sanitization bị bypass ở bước sau không?
53. Có tests cho **stored data** và legacy records sau migrations không?
54. Có tests cho object/field/tenant authorization, không chỉ XSS không?
55. Có tests chứng minh invalid input bị từ chối **trước side effects** không?
56. Khi thay sanitizer/template/framework version, có regression tests cho sinks liên quan không?
57. Nếu policy check fail, có **fail closed** thay vì fallback sang raw HTML/SQL/URL không?
58. Log/metrics có tránh raw PII và dữ liệu có cardinality vô hạn không?

**Kết luận của checklist:** một đoạn code đúng phải có câu trả lời cho **source → các phép biến đổi → consumer → parser/sink → guard → kiểm thử**. “Đã escape rồi” không phải bằng chứng nếu không nêu rõ **escape cho grammar nào, tại vị trí nào**.

## 48. Tình huống tổng hợp: ticket SaaS đa tenant với nhiều output

Một hệ thống hỗ trợ khách hàng có những tính năng:

- Tạo ticket với `title`, `note`, `contactWebsite`, `labelColor`.
- Lưu ticket trong database và cho nhân viên xem trên admin dashboard.
- Gửi email HTML thông báo ticket mới.
- Xuất ticket ra CSV và tải file đính kèm.
- Có một worker tạo báo cáo theo lịch cho từng tenant.

Một khách hàng có thể nhập:

~~~json
{
  "title": "Lỗi <thanh toán> & phụ phí",
  "note": "Nhờ kiểm tra <b>trước 16:00</b>",
  "contactWebsite": "https://docs.example.test/search?q=fee%26tax",
  "labelColor": "warning"
}
~~~

### Thiết kế cũ có vấn đề

~~~javascript
// SAI: encode sớm một số fields, rồi ghép raw fields ở các sinks khác.
async function createTicket(body, repo) {
  return repo.insert({
    title: escapeHtmlText(body.title),
    note: escapeHtmlText(body.note),
    contactWebsite: body.contactWebsite,
    labelColor: body.labelColor
  });
}

function ticketCardHtml(ticket) {
  return (
    "<h3>" + ticket.title + "</h3>" +
    '<a href="' + ticket.contactWebsite + '">Website</a>' +
    '<div style="' + ticket.labelColor + '">' +
    ticket.note + "</div>"
  );
}
~~~

Lỗi không chỉ nằm ở một `<` chưa được escape:

1. `title`/`note` bị **HTML-encode khi lưu**, gây double encoding ở text framework hoặc thay đổi nội dung CSV.
2. `contactWebsite` làm **URL destination**, cần URL policy chứ không chỉ HTML escaping.
3. `labelColor` bị dùng làm raw CSS declaration; business chỉ cần **enum class**.
4. Cùng ticket được render ở **admin web, HTML email, JSON, CSV** nhưng repo đang trả các fields “HTML-safe” gây mơ hồ.
5. `ticketId` hoặc `tenantId` không được dùng làm chứng chỉ quyền; mọi consumer/worker phải kiểm resource authorization.

### Hợp đồng typed data thay thế

~~~json
{
  "ticketId": "ticket_73d2",
  "tenantId": "tenant-A",
  "title": "Lỗi <thanh toán> & phụ phí",
  "noteText": "Nhờ kiểm tra <b>trước 16:00</b>",
  "contactWebsite": "https://docs.example.test/search?q=fee%26tax",
  "labelColor": "warning"
}
~~~

Trong thực tế, `tenantId` thuộc **metadata server-side từ authenticated context**, không nhận từ client để chọn dữ liệu ngoài quyền. Plain text `title`/`noteText` được giữ nguyên trong DB; `contactWebsite` được validate theo URL scheme/host policy khi chấp nhận và kiểm lại khi dùng nếu policy thay đổi. `labelColor` thuộc exact enum.

### API nhận ticket

~~~javascript
const LABEL_COLORS = new Set([
  "default", "warning", "success"
]);

function requirePlainText(raw, maxLength) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > maxLength) {
    throw new TypeError("Invalid text");
  }
  return raw;
}

function parseNewTicket(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new TypeError("Expected object");
  }

  const title = requirePlainText(body.title, 120);
  const noteText = requirePlainText(body.note, 4000);
  const websiteUrl = approvedHttpsLink(body.contactWebsite);

  if (typeof body.labelColor !== "string" ||
      !LABEL_COLORS.has(body.labelColor)) {
    throw new TypeError("Invalid label color");
  }

  return {
    title,
    noteText,
    websiteUrl,
    labelColor: body.labelColor
  };
}
~~~

Trong một production API, cần thêm strict JSON body-size/schema/unknown-fields policy và input validation theo product. `approvedHttpsLink` đã được nêu ở mục 12 và trong ví dụ cho phép mọi HTTPS host; nếu chỉ cho một số đối tác, cần bổ sung hostname allowlist.

### Lưu DB không HTML-encode

~~~javascript
async function createTicket(principal, rawBody, services) {
  if (!principal?.tenantId) {
    throw new Error("Unauthenticated");
  }

  const input = parseNewTicket(rawBody);
  const ticket = await services.tickets.createForTenant({
    tenantId: principal.tenantId,
    actorId: principal.userId,
    title: input.title,
    noteText: input.noteText,
    websiteUrl: input.websiteUrl,
    labelColor: input.labelColor
  });

  return {
    ticketId: ticket.id,
    status: "created"
  };
}
~~~

`services.tickets.createForTenant` là **interface giả định** và phải thực thi đúng tenant scope, SQL parameter binding và business permissions trong data layer. Không đưa raw client HTML vào SQL source hoặc lưu “HTML safe” string.

### Render browser DOM

~~~javascript
const LABEL_CLASSES = Object.freeze({
  default: "label-default",
  warning: "label-warning",
  success: "label-success"
});

function renderTicketSummary(host, ticket) {
  const cls = LABEL_CLASSES[ticket.labelColor];
  if (!cls || !Object.prototype.hasOwnProperty.call(
    LABEL_CLASSES, ticket.labelColor
  )) {
    throw new TypeError("Unsupported label");
  }

  const title = document.createElement("h3");
  title.textContent = ticket.title;

  const note = document.createElement("p");
  note.textContent = ticket.noteText;

  const link = document.createElement("a");
  link.href = approvedHttpsLink(ticket.websiteUrl);
  link.textContent = "Website";
  link.rel = "noopener noreferrer";

  const label = document.createElement("span");
  label.className = cls;
  label.textContent = "Trạng thái";

  host.replaceChildren(title, note, link, label);
}
~~~

Đây là một **consumer**. Các consumers khác cần sinks riêng:

- **Email HTML:** template engine HTML-escape `title`/`noteText` tại đúng text positions, validate `websiteUrl` và quote/serialize `href`.
- **REST JSON:** JSON serializer trả data ở dạng nguyên nghĩa, không tái sử dụng HTML-escaped text từ email.
- **CSV:** CSV serializer và spreadsheet-safe cell policy, giữ đúng tên/note khi mở file.
- **Attachment download:** file ID được kiểm quyền, `Content-Disposition` tạo bằng header builder, không dùng raw filename làm path.
- **Worker báo cáo:** recheck tenant/resource permissions và quotas khi job chạy, không dùng credentials service admin để bypass.

### Test cases cho hệ thống

1. Ticket title chứa `<`, `&`, dấu nháy hoặc Unicode được lưu và trả qua JSON **nguyên văn**.
2. Web UI dùng text node: không tạo `b`, `script`, `img` từ `noteText`.
3. Email HTML encode text nhưng link dùng validated URL + attribute-safe rendering.
4. Website URL có unsafe scheme hoặc host ngoài chính sách bị từ chối.
5. LabelColor là enum, không tạo CSS declarations tùy ý.
6. CSV exporter có formula-safe policy riêng, không sử dụng HTML entities.
7. File download builder không tạo header splitting từ display filename.
8. Stored tickets từ version cũ không được render bằng raw `innerHTML`.
9. Client tenant B không đọc được tickets của tenant A dù đoán đúng ID.
10. Worker bị retry sau khi quyền thay đổi vẫn kiểm authorization.
11. SSR initial data dùng HTML-safe JSON serialization nếu nhúng trong `script`.
12. Tests ở browser kiểm DOM structure và hiển thị text chính xác, không chỉ HTML snapshot.
13. Không có helper generic nhận `isSafe=true` và bypass mọi sink.
14. Khi sanitizer (cho những field rich content khác) lỗi, app **fail closed** thay vì dùng raw HTML.
15. Metrics/logs không chứa raw PII hoặc unbounded user text.

### Tiêu chí hoàn thành

Một lời giải đạt yêu cầu khi **một record được giữ ở dạng dữ liệu chính xác trong storage**, và mọi consumer có **sink-specific serialization** cùng permission checks. Nếu chỉ thêm `escapeHtmlText` trước lúc lưu hoặc ở tầng BFF mà không kiểm URL/CSV/headers/DOM, bài toán vẫn chưa được giải quyết.

## 49. Câu hỏi tự kiểm tra

1. **Source**, **transformation**, **storage** và **sink** khác nhau ở điểm nào?
2. Vì sao một record đã được lưu trong database không tự trở thành trusted HTML?
3. Nguyên tắc **encode tại sink** giải quyết vấn đề gì?
4. Encode tại sink có nghĩa phải trì hoãn **mọi validation** đến khi render không?
5. Vì sao HTML-encode khi nhận input rồi lưu DB thường làm hỏng data contract?
6. Khi nào cần HTML text encoder và khi nào chỉ cần `textContent`?
7. Tại sao pre-encode rồi gán `textContent` có thể làm UI hiển thị literal `&lt;`?
8. Vì sao `textContent` của `script` không phải một ordinary text sink?
9. HTML text và quoted HTML attribute có chung escaping rules không?
10. `setAttribute` có luôn an toàn khi attribute name là `onclick` hoặc `href` không?
11. Khi user chọn dynamic attribute name, nên xử lý thế nào?
12. Vì sao URL query data cần URLSearchParams/URL component encoding?
13. Vì sao HTML-escape URL không tự cấm `javascript:` destination?
14. Vì sao chỉ kiểm HTTPS có thể chưa đủ cho backend fetch URL?
15. URL encoding có thay thế resource authorization của file ID không?
16. JavaScript source trong `<script>` là ngữ cảnh lồng các parser nào?
17. Vì sao `JSON.stringify` không tự đủ để nhúng JSON vào HTML script?
18. Vì sao `</script>` trong JSON text là một vấn đề **HTML parser**?
19. `"\\u003c"` trong HTML-safe JSON serializer có mục đích gì?
20. Sau `JSON.parse`, có thể đưa string tùy ý vào `innerHTML` không?
21. Vì sao nên tránh inline event handler chứa user JSON?
22. CSS `color` value khác CSS selector identifier ở đâu?
23. `CSS.escape` có thay được policy cho `style.cssText` không?
24. Vì sao SQL prepared statements phù hợp với data values hơn HTML escaping?
25. Khi database trả dữ liệu đã qua prepared query, UI có còn cần context-safe rendering không?
26. Dynamic SQL identifiers cần dùng parameter binding hay allowlist?
27. Vì sao các NoSQL operators trong raw JSON filter vẫn cần validation riêng?
28. Khi một filename đi vào OS command, cơ chế nào thay thế HTML escaping?
29. Vì sao HTTP `Content-Disposition` phải dùng header serializer?
30. CSV serialization có tự ngăn spreadsheet formula evaluation không?
31. Một log message chứa newline có thể tác động thế nào tới log storage/viewer?
32. Markdown rendered to HTML tạo trust boundary mới ra sao?
33. Rich HTML sanitizer khác HTML text encoding ở điểm nào?
34. Nếu sanitized HTML được đưa vào JavaScript string, còn bảo đảm gì?
35. Framework text interpolation của React/Vue/Handlebars giúp đặt encoder ở đâu?
36. Các raw HTML bypass APIs cần được review khác gì với text binding?
37. Trong SSR, tại sao cùng một field có thể cần ba cách serialize khác nhau?
38. Client hydration có thể gây DOM XSS dù SSR output ban đầu an toàn không?
39. Vì sao streaming HTML chunks cần giữ thông tin về attribute/text/script context?
40. `decodeURIComponent` sau khi kiểm path string có thể làm thay đổi điều gì?
41. Vì sao một hàm HTML encoder thông thường không idempotent?
42. Làm thế nào tránh double encoding mà không viết bộ “smart decode” heuristic?
43. Một chuỗi đã mang tên `safeHtml` có an toàn khi đặt vào URL/CSS/SQL không?
44. Kiểu dữ liệu hoặc render API hẹp giúp giảm những lỗi context nào?
45. Tại sao tên method `setTooltipContent` không chứng minh third-party widget dùng text sink?
46. Khi worker chạy lại một job sau khi user mất quyền, phải kiểm điều gì ngoài encoding?
47. Taint analysis cần theo dõi những bước nào từ input tới sink?
48. CSP và Trusted Types có thay contextual encoding/authorization không?
49. Test nào chứng minh một HTML-looking string trở thành text chứ không thành DOM markup?
50. Vì sao phải kiểm cả **browser DOM** chứ không chỉ snapshot HTML source?
51. Với cùng một ticket xuất sang web/JSON/email/CSV, nên encode ở đâu?
52. Nếu sanitizer lỗi, vì sao fallback sang raw `innerHTML` là sai?
53. Một resource ID đúng format nhưng thuộc tenant khác có được render không?
54. Nếu một giải pháp chỉ thêm `escapeHtmlText` trong repository, còn những sinks nào chưa được bảo vệ?

## Kết luận

**Encode tại sink** là nguyên tắc bảo vệ ranh giới giữa **dữ liệu** và **ngôn ngữ/cơ chế diễn giải tại nơi dữ liệu được sử dụng**. Input có thể được validate và canonicalize theo nghiệp vụ từ sớm, nhưng **không nên bị HTML-encode khi chưa biết consumer**. Dữ liệu plain text nên được giữ đúng nghĩa trong database, queue và JSON; khi hiển thị thành HTML text, dùng template autoescaping; khi gán DOM text, dùng `textContent`; khi tạo URL, dùng component-aware builder cùng scheme/destination policy; khi vào CSS, dùng property/enum allowlist; khi vào SQL/NoSQL/OS/LDAP/XPath, dùng binding/structured APIs đúng parser. Rich HTML cần sanitizer và policy riêng, không phải HTML text escaping.

Với **một giá trị có nhiều đầu ra**, mỗi consumer phải lựa chọn guard cho sink thực tế của mình. Không tái sử dụng một chuỗi đã mang nhãn `safe` ở HTML text cho CSS, URL hay JavaScript; không double encode và không decode sau validation rồi bỏ qua việc đánh giá lại ranh giới. Trong SSR, browser hydration, third-party components, email workers và legacy data, hãy theo đường **source → transforms → storage → output context → sink**, không chỉ nhìn handler nhận request ban đầu. Encoding cũng không thay **authorization**: trước khi xuất dữ liệu, hệ thống phải xác minh đúng user/tenant/field và giới hạn tài nguyên phù hợp.

Bằng chứng một triển khai đúng không phải “đã gọi hàm escape”, mà là **dữ liệu được giữ chính xác, chỉ được tiết lộ cho người có quyền, và không thể trở thành cú pháp hoặc side effect ngoài ý định tại sink thật**. Cách kiểm chứng là kết hợp **unit tests cho serialization, integration tests cho dataflow và quyền, browser DOM/E2E tests cùng kiểm thử downstream parsers**. Đó là lý do encode **đúng nơi, đúng ngữ cảnh** thường bền vững hơn encode **sớm và chung chung**.
