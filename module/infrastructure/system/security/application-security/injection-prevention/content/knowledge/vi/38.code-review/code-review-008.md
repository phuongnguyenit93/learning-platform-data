# Find output sink: tìm điểm dữ liệu được diễn giải trong code review

## 1. “Find output sink” là gì?

Trong bảo mật ứng dụng, **sink** là vị trí mà dữ liệu đi vào một API, thành phần hoặc trình thông dịch có **hành vi phụ thuộc vào cách diễn giải dữ liệu ấy**. **Output sink** theo nghĩa hẹp là nơi ứng dụng xuất dữ liệu ra **HTML, DOM, JavaScript, CSS, URL, HTTP response, log, email, PDF hoặc file export**. Theo nghĩa rộng của injection, cũng cần phân biệt các *execution/query sinks* như SQL driver, shell, LDAP/XPath parser, template compiler và API gọi công cụ AI.

Bài **“Find output sink”** thuộc chương **Code review**, mô-đun **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trong phạm vi tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bài tập trung vào **tìm chính xác điểm tiêu thụ dữ liệu** và xác định **parser/context cuối** quyết định việc dữ liệu có thể biến thành cú pháp nguy hiểm hay không. Phạm vi liên hệ gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; kỹ thuật phòng vệ tương ứng là tham số hóa, typed APIs, validation, output encoding và tách data khỏi instruction theo đúng ngữ cảnh.

Một chuỗi như `<b>Xin chào</b>` có thể:

- Là **text bình thường** nếu gán bằng `element.textContent`.
- Trở thành **HTML markup** nếu gán bằng `element.innerHTML`.
- Là **JSON data** nếu trả qua JSON serializer; nhưng frontend có thể lấy nó đưa vào `innerHTML`.
- Là **nội dung log** nếu đưa vào structured logger, sau đó gây rủi ro ở HTML log viewer.
- Thành **template source** nếu được truyền vào hàm compile template.

**Cùng một input, rủi ro khác nhau tùy sink và toàn bộ đường dữ liệu.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa output sink, parsing context, source, propagation và trust boundary.
2. Lập inventory các DOM/HTML/JS/CSS/URL, server template, API response, log/export và execution sinks cần review.
3. Truy vết dữ liệu không tin cậy qua nhiều hàm, framework, database và dịch vụ tới sink cuối.
4. Phân biệt **safe text/data APIs** với **raw source APIs** như `innerHTML` hoặc runtime template compile.
5. Chọn output encoding/serialization, allowlist và sanitizer phù hợp từng context.
6. Kiểm tra SSR/hydration, JSON nhúng HTML, HTML attributes, link URLs và rich text.
7. Phát hiện lỗi thứ cấp khi dữ liệu từ log, CSV, email hoặc backend trở lại một parser khác.
8. Viết review findings có bằng chứng và test oracles xác minh dữ liệu vẫn là dữ liệu.
9. Tránh false positives: không coi mọi string interpolation hay mọi HTML escape là đủ để kết luận.
10. Tách injection, authorization và privacy thành những thuộc tính cần kiểm tra **độc lập**.

## 2. Mô hình source → propagation → output sink

```mermaid
flowchart TD
  A["Nguồn: HTTP, queue, DB, webhook, LLM output"] --> B["Decode, validate, transform, concatenate"]
  B --> C{"Sink cuối?"}
  C -->|"DOM text / JSON value"| D["Data API: giữ vai trò giá trị"]
  C -->|"HTML / JS / CSS parser"| E["Markup / code grammar"]
  C -->|"URL navigation / iframe"| F["Scheme, origin, URL policy"]
  C -->|"Log / CSV / email / PDF"| G["Secondary consumer parser"]
  C -->|"SQL / shell / template / tools"| H["Execution/query grammar"]
  D --> I["Review quyền, privacy và consumer tiếp theo"]
  E --> J["Safe sink, context encoding, sanitization"]
  F --> K["Typed URL + allowlist + authorization"]
  G --> L["Redaction + sink-specific serialization"]
  H --> M["Binding, fixed commands, trusted templates"]
```

Cách tìm lỗ hổng không phải “tìm chuỗi giống payload” mà là trả lời **dữ liệu từ đâu, biến đổi ra sao và được diễn giải tại đâu**.

Ví dụ luồng lỗi có nhiều lớp:

```text
Request query: message
  -> API validator
  -> database.error_message
  -> GraphQL errors[].message
  -> frontend error component
  -> element.innerHTML
  -> HTML parser của browser
```

Giả sử backend trả `application/json` đúng chuẩn. Ranh giới injection **vẫn xuất hiện ở frontend** nếu chuỗi JSON được đưa vào một HTML-parsing sink.

### Bốn câu hỏi trước khi kết luận

1. **Taint/provenance:** giá trị có thể đến từ nguồn không tin cậy không?
2. **Interpreter:** sink nào sẽ parse giá trị, và ở grammar/context gì?
3. **Control:** attacker có thể kiểm soát những ký tự/field nào trước sink?
4. **Defense:** việc bind, encode, sanitize, allowlist và kiểm tra quyền thực sự diễn ra **trước sink cuối** không?

## 3. Lập bản đồ sink theo ngôn ngữ và lớp ứng dụng

| Lớp | Những điểm cần tìm | Rủi ro chính |
| --- | --- | --- |
| DOM HTML | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` | DOM XSS/HTML injection |
| DOM text | `textContent`, `createTextNode` | Thường an toàn khỏi HTML parsing; vẫn cần privacy |
| JS evaluation | `eval`, `Function`, timer nhận source string | Code execution theo runtime |
| URL/navigation | `location.href`, `location.assign`, `window.open`, `href`, `src` | Open redirect, unsafe scheme, URL-based XSS |
| Iframe/document | `srcdoc`, dynamic `iframe` contents | HTML document injection |
| Server HTML | Template raw output, `renderString`, raw concatenation | Reflected/stored XSS, SSTI tùy engine |
| SPA frameworks | React raw HTML, Vue `v-html`, Angular trust bypass | Bỏ qua escaping mặc định |
| CSS | `style` string, dynamic stylesheet, selector strings | Style injection, resource/privacy impacts |
| JSON/API | Raw HTTP response, JSONP, custom serializer | MIME confusion, downstream rendering |
| Logging | String log, HTML viewer, SIEM/export | Log forging, stored XSS, secret leakage |
| File exports | CSV/Excel/PDF/HTML email | Formula injection, markup/URL interpretation |
| SQL/NoSQL | Raw query string/filter operators | Query injection nếu dữ liệu thành grammar |
| Process | Shell command string, dynamic executable/flags | OS command/argument injection |
| LDAP/XPath/template | Filter/expression/template compilation | Grammar injection |
| AI tools | Prompt/tool command từ nội dung retrieved | Prompt injection và unauthorized actions |

Một **output sink không đồng nghĩa luôn nguy hiểm**. Ngược lại, một API nhìn “an toàn” như JSON serializer vẫn có thể cung cấp dữ liệu cho một **sink khác ở downstream**.

### Nơi sink hay bị giấu

- Wrapper: `renderHtml`, `showToast`, `formatError`, `safeLog`.
- UI components với props `html`, `raw`, `content`, `dangerouslySetInnerHTML`.
- Server-side template partials/macros và custom filters.
- Email/report builders dùng HTML source.
- Plugins, CMS rich-text renderers, Markdown → HTML converters.
- Telemetry dashboards lấy dữ liệu đã lưu từ nhiều tháng trước.
- Frontend code truy cập `elementRef.nativeElement` hoặc thao tác DOM thủ công.

## 4. Data source không chỉ là request đang xử lý

Những nguồn cần xem là **ít tin cậy** cho tới khi chứng minh ngược lại:

- URL query, path, fragment, form body, JSON, HTTP headers, cookies.
- Filename, upload metadata, tài liệu và nội dung được người dùng cung cấp.
- Record đọc từ DB nếu trường được user/tenant/provider tạo trước đó.
- Queue events, webhook payloads, search-index snippets và third-party API response.
- Stack traces, exception messages và nội dung stdout/stderr của process.
- LLM output, retrieved documents và tool responses.
- Log records hoặc support tickets chứa raw request data.
- Dynamic config, translation strings hoặc CMS templates mà người có quyền hạn thấp hơn có thể sửa.

**Stored data vẫn có thể là untrusted data.** Một comment được lưu an toàn bằng parameterized SQL không chứng minh cách hiển thị comment trên admin dashboard là an toàn.

### Phân biệt untrusted với sensitive

- **Untrusted:** caller có thể sửa nội dung; cần chống bị diễn giải thành syntax.
- **Sensitive:** chứa PII, tokens hoặc bí mật; cần kiểm tra quyền và hạn chế phát tán.
- **Trusted code/config:** do nhóm có thẩm quyền quản lý và được kiểm soát integrity.
- **Authorized resource:** quyền truy cập được đánh giá theo principal/tenant hiện tại.

Một giá trị có thể đồng thời untrusted và sensitive. **Output encoding không giải quyết rò rỉ dữ liệu trái quyền**, còn authorization không tự chặn HTML injection trong dữ liệu đã được xem hợp pháp.

## 5. Tìm output sink bằng text search và code navigation

Bắt đầu ở những APIs **diễn giải string như source**, rồi truy ngược tới callers.

```sh
# Các pattern chỉ để khoanh vùng; không phải detector hoàn chỉnh.
rg -n 'innerHTML|outerHTML|insertAdjacentHTML|document\.write|srcdoc'
rg -n 'dangerouslySetInnerHTML|v-html|bypassSecurityTrustHtml'
rg -n 'eval\(|new Function|renderString|from_string|safe\b|raw\b'
rg -n 'location\.href|location\.assign|window\.open|setAttribute\('
rg -n 'res\.send|Response\(|HTMLResponse|text/html|application/problem\+json'
rg -n 'logger\.|console\.|writeFile|csv|spreadsheet|pdf|email'
rg -n 'query\(|execute\(|shell:\s*true|shell=True|ProcessBuilder'
```

Những pattern trên có thể bắt cả test fixtures, comments hoặc safe usage. **Kết quả search là candidate để đọc, không phải lỗ hổng đã xác nhận.** Tên wrapper không có trong regex cũng có thể giấu sink.

### Quy trình điều tra candidate

1. Đọc **API signature** và nhận diện parser thực của sink.
2. Truy ngược biến/props từ sink tới mọi callers có thể đưa input ngoài.
3. Kiểm tra các transformations: decode, normalize, parse, escape, sanitize, concatenate.
4. Xác định có **nhánh bypass**, conditional rendering hoặc fallback raw hay không.
5. Kiểm tra framework/plugin có autoescaping, sanitizer hay policy đặc biệt không.
6. Theo dõi dữ liệu sau sink: cache, export, lưu trữ, browser navigation.
7. Ghi lại bằng chứng và một test case vô hại với oracle rõ.

Không chỉ đọc dòng `innerHTML = value`; phải biết `value` được tạo từ đâu, có bước thay đổi sau sanitize không và sink nằm trong context nào.

## 6. AST và taint analysis hỗ trợ ra sao?

**AST** giúp nhận diện source-code constructs chính xác hơn tìm text; **taint analysis** theo dõi dữ liệu từ source qua các biến đổi đến sink.

```text
Source: req.query.message
  -> sanitizer? (có đúng cho HTML không?)
  -> buildHtml(message)
  -> component.props.html
  -> DOM innerHTML

Report:
  untrusted source -> propagation -> HTML parser sink
```

Những điều cần mô hình hóa trong static analysis:

- Sources: HTTP fields, message bus, DB stored text, third-party data.
- Propagators: assignment, concat, interpolation, format, collection join, return values.
- Sinks: HTML parse APIs, JS execution, dynamic URL navigation, template compile, shell/SQL.
- Sanitizers: **context-specific**, có thể có thứ tự và scope cụ thể.
- Validators: type/range/enum/URL-origin policy, không tự đồng nghĩa output encoding.
- Trust boundary: server/client, one service/another, sanitized/unsanitized state.

### Ví dụ false negative

```js
function prepare(text) {
  return "<section>" + text + "</section>";
}

function display(node, html) {
  node.innerHTML = html;
}

display(container, prepare(apiData.message));
```

Một rule chỉ tìm `innerHTML = req.query.foo` sẽ bỏ sót luồng này vì có hai helpers. Taint/data-flow across functions giúp tìm tốt hơn nhưng vẫn cần reviewer xác minh caller nào thực sự đến được sink.

### Ví dụ false positive

```js
const html = "<p>Đã hoàn tất</p>"; // Constant trusted.
node.innerHTML = html;
```

Có parser sink nhưng không có untrusted input trong HTML source ở đoạn minh họa; đánh dấu “user-controlled XSS” chỉ từ sự hiện diện của `innerHTML` là thiếu căn cứ. Reviewer vẫn có thể đề xuất DOM APIs/Trusted Types như hardening.

## 7. Output encoding phải theo context, không theo nguồn

Một input đi đến cùng trang HTML nhưng có thể ở những **context khác nhau**:

| Context | Ví dụ vị trí | Lựa chọn ưu tiên |
| --- | --- | --- |
| HTML text | `<p>USER</p>` | Autoescaped template text / `textContent` |
| HTML attribute | `<div title="USER">` | DOM `setAttribute` với tên attribute cố định; template escape phù hợp |
| URL trong attribute | `<a href="USER">` | URL parser, scheme/origin policy rồi dùng property/attribute API |
| JavaScript source | `<script>const x = 'USER'</script>` | Không nội suy user vào JS source; lấy data từ JSON endpoint |
| CSS value/source | `style="width: USER"` | Typed property/enum, numeric range, CSS APIs |
| JSON HTTP body | `application/json` | JSON serializer, không ghép response bằng strings |
| JSON trong HTML script | `<script type="application/json">…</script>` | Raw-text-safe serialization hoặc tránh inline bootstrap |
| CSV cell | Spreadsheet mở CSV | CSV quoting **và** formula policy |
| Shell/SQL/template | Interpreter source | Argument list/binding/trusted templates, không HTML escape |

### Vì sao một hàm `escapeHtml` không giải quyết tất cả?

HTML text, HTML attribute, JavaScript string, CSS value, URL và spreadsheet formula có **grammar khác nhau**. Đưa output đã HTML-escape sang SQL hay shell không an toàn. Ngược lại, encode URL component đúng không xác nhận URL đó có scheme hoặc origin được cho phép.

**Ưu tiên APIs giữ dữ liệu tách biệt khỏi source.** Khi buộc phải tạo source, encoding/sanitization phải đúng context cuối và được kiểm thử trên parser thật.

## 8. Browser DOM: phân biệt safe text sinks với HTML parsers

### Anti-pattern: dữ liệu thành HTML source

```js
function renderSearchResult(target, query) {
  // KHÔNG AN TOÀN với query không tin cậy.
  target.innerHTML =
    "<p>Không tìm thấy: " + query + "</p>";
}
```

### Cách đúng: dựng element và text node

```js
export function renderSearchResult(target, rawQuery) {
  if (typeof rawQuery !== "string") {
    throw new TypeError("INVALID_QUERY");
  }

  const p = document.createElement("p");
  p.textContent = "Không tìm thấy: " + rawQuery;
  target.replaceChildren(p);
}
```

Browser đưa `rawQuery` vào **text node**; ký tự giống thẻ HTML không tạo element mới.

### Các APIs cần phân loại

| API | Diễn giải string như | Đánh giá |
| --- | --- | --- |
| `textContent` | Text | Phù hợp với text không tin cậy |
| `document.createTextNode` | Text | Phù hợp với text không tin cậy |
| `innerText` | Rendered text/DOM-dependent semantics | Không dùng làm security primitive universal |
| `innerHTML` | HTML source | Nguy hiểm nếu raw input đi vào |
| `outerHTML` | HTML source | Cùng loại rủi ro |
| `insertAdjacentHTML` | HTML source | Cùng loại rủi ro |
| `document.write` | HTML document source | Nguy hiểm với untrusted input |
| `createElement` | Element name theo argument | Chỉ chọn tag từ registry trusted |
| `setAttribute` | Attribute value với semantics theo tên | Tên cố định; kiểm tra URL/event/style context |
| `DOMParser.parseFromString` | Parser của MIME được chọn | Parsed document có thể chứa node nguy hiểm |
| `iframe.srcdoc` | HTML document source | Không đưa raw input vào |

**`setAttribute` không phải “safe sink cho mọi loại attribute”.** Đặt `href`, `src`, `style` hoặc `on...` có ý nghĩa khác `title`/`aria-label`. Cần review theo tên attribute và cách consumer sử dụng.

## 9. JSON API có thể an toàn, nhưng frontend vẫn tạo DOM XSS

Backend serialize một object thành JSON:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "<b>giá trị không hợp lệ</b>"
  }
}
```

Nếu API trả `Content-Type: application/json` và dùng serializer thật, string vẫn là dữ liệu JSON. Nhưng consumer có thể chuyển nó sang HTML source:

```js
// KHÔNG NÊN:
const payload = await response.json();
errorPanel.innerHTML = payload.error.message;
```

### Cách sửa

```js
const ERROR_TEXT = Object.freeze({
  INVALID_INPUT: "Dữ liệu không hợp lệ.",
  FORBIDDEN: "Bạn không có quyền truy cập.",
  INTERNAL: "Đã xảy ra lỗi.",
});

function renderApiError(target, payload) {
  const code = payload?.error?.code;
  const message =
    typeof code === "string" &&
    Object.hasOwn(ERROR_TEXT, code)
      ? ERROR_TEXT[code]
      : ERROR_TEXT.INTERNAL;

  target.textContent = message;
}
```

Đây còn là **error minimization**: frontend dùng thông điệp do ứng dụng kiểm soát, không echo exception messages hoặc raw rejected values.

### Review phần HTTP

- Dùng JSON serializer thay vì `res.send("{..."+input+"...}")`.
- Cấu hình MIME `application/json`, cân nhắc `X-Content-Type-Options: nosniff`.
- Không dùng JSONP tùy ý với callback name từ input.
- Không echo raw parser error/stack/SQL/PII vào response.
- Kiểm tra auth/tenant scoping; JSON encoding không che data leak.
- Kiểm tra **consumer cuối**: DOM, PDF, export, notification hoặc công cụ hỗ trợ.

## 10. Server-side templates: escaped variable hay raw HTML?

Các engine template thường có cú pháp **escaped output** và **raw/unsafe output**; reviewer phải phân biệt.

### Python/Jinja2

```python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    )
)

template = env.from_string(
    "<p>Xin chào {{ display_name }}</p>"
)
html = template.render(display_name=user_input)
```

Source của template ở ví dụ này là **hằng số trusted**, và autoescape giúp giữ `display_name` là text trong HTML text context.

### Hai đường nguy hiểm khác

```python
# 1. Template source đến từ user:
template = env.from_string(user_input)

# 2. Tắt escaping ngay tại vị trí render biến:
template = env.from_string(
    "<p>{{ display_name|safe }}</p>"
)
```

Trong (1), user có thể ảnh hưởng template expression grammar: nguy cơ **SSTI** tùy engine/config. Trong (2), raw HTML output có thể gây **XSS** nếu `display_name` không phải nội dung HTML trusted.

### Context-specific review

- Template có autoescape theo **file type/context** không?
- Có chỗ nào dùng `safe`, `raw`, `noescape` hoặc equivalent không?
- Template source/name/path lấy từ đâu, có user-controlled override không?
- Biến xuất vào HTML text, attribute, URL hay inline JavaScript?
- Có partial/inheritance/plugin nào bỏ escaping không?
- Có cơ chế i18n/translation chứa raw HTML mà người dùng có thể chỉnh không?

**Autoescape cho HTML text không cho phép truyền URL tùy ý vào `href` hoặc template expression tùy ý vào compiler.** Đừng coi “đã bật autoescape” là bảo đảm universal.

## 11. React, Vue và Angular: mặc định tốt nhưng có escape hatches

### React

```jsx
function Comment({ message }) {
  // React text interpolation: message không thành raw HTML.
  return <p>{message}</p>;
}
```

API yêu cầu review kỹ:

```jsx
// CẦN REVIEW: HTML được parse từ string.
function RawComment({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
```

Một sanitizer được duyệt hoặc HTML trusted có thể làm case này hợp lệ; chỉ sự xuất hiện của `dangerouslySetInnerHTML` chưa chứng minh lỗ hổng. Cần truy nguồn và kiểm tra sanitizer config/version, xử lý URL và transformations sau sanitization.

### Vue

```vue
<template>
  <!-- Text interpolation mặc định có escaping -->
  <p>{{ message }}</p>

  <!-- CẦN REVIEW: HTML source -->
  <div v-html="htmlContent"></div>
</template>
```

### Angular

```ts
// Một số Angular bindings có sanitization theo ngữ cảnh;
// cần review việc sử dụng DomSanitizer và trust bypass.
const trusted = sanitizer.bypassSecurityTrustHtml(rawFromUser);
```

`bypassSecurityTrustHtml` không sanitize raw input; nó đánh dấu giá trị là trusted để bỏ qua cơ chế bảo vệ framework cho context tương ứng. **Không dùng nó để “sửa” warning** khi dữ liệu vẫn không tin cậy.

### Những bẫy chung

- Dynamic component/tag names từ user.
- URL trong `href`/`src`.
- Third-party UI components nhận `html`/`template`/`raw` props.
- Plugin tự chuyển text sang Markdown/HTML.
- Direct DOM manipulation ngoài framework.
- Server-side rendering/hydration với dữ liệu nhúng vào source HTML.

## 12. HTML attributes: tên attribute quan trọng như giá trị

Ví dụ cùng một string nhưng an toàn khác nhau:

```js
const value = String(userInput);

// Thường phù hợp với text attribute.
element.setAttribute("title", value);

// KHÔNG NÊN cho dynamic attribute từ user:
element.setAttribute(userAttributeName, value);

// CẦN POLICY RIÊNG:
link.setAttribute("href", value);
element.setAttribute("style", value);
```

### Hướng thiết kế

1. **Tên element/attribute do code kiểm soát**, không lấy raw từ request.
2. Đối với text attributes như `title`/`aria-label`, dùng DOM APIs hoặc autoescape attribute context.
3. Đối với `href`/`src`, parse URL và kiểm tra scheme/origin.
4. Tránh dynamic inline event handlers hoặc raw `on...` attributes.
5. Với HTML được dựng từ source string, cần **HTML attribute escaping** và quote đúng cách; ưu tiên DOM API.
6. `data-*` không tự nguy hiểm, nhưng nếu code khác dùng nó làm selector, HTML source, URL hoặc command thì lại có một **sink thứ cấp**.

### DOM clobbering cần lưu ý

HTML có các thuộc tính như `id` và `name` có thể ảnh hưởng cách code truy cập tên thuộc tính trên một số DOM APIs. Khi cho user tạo raw markup, chỉ “chặn `<script>`” có thể không đủ: phải xem cả **allowlist các tags/attributes** và cách code tham chiếu phần tử.

## 13. URL/navigation sinks: encoding khác allowlisting

Một URL có nhiều phần: scheme, host, port, path, query, fragment. **Encode query component** không kiểm tra được liệu cả URL có trỏ sang website khác hoặc dùng scheme không mong muốn.

### Anti-pattern

```js
// KHÔNG NÊN: user quyết định target.
window.location.href = apiResult.returnTo;
```

### Ví dụ policy same-origin

```js
export function internalUrl(rawTarget, origin = window.location.origin) {
  if (typeof rawTarget !== "string" ||
      rawTarget.length === 0 ||
      rawTarget.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const parsed = new URL(rawTarget, origin);
  if (parsed.origin !== origin ||
      !["http:", "https:"].includes(parsed.protocol) ||
      parsed.username !== "" || parsed.password !== "") {
    throw new Error("UNAPPROVED_DESTINATION");
  }
  return parsed;
}

function setInternalLink(anchor, rawTarget) {
  const target = internalUrl(rawTarget);
  anchor.href = target.href;
}
```

Trong browser app thực, `origin` phải là trusted origin do ứng dụng quản lý; **không lấy nó trực tiếp từ client**. Policy ở ví dụ cho same-origin links và có thể cho các path bất kỳ; nếu chỉ được mở một số route, cần allowlist pathname/route IDs riêng.

### Những điểm dễ sai

- URL bắt đầu bằng `//` là **protocol-relative**; không coi “bắt đầu bằng slash” là same-origin.
- `javascript:` và `data:` có semantics riêng; không đưa chúng vào link/navigation policy thông thường.
- `encodeURIComponent` bảo vệ *một component*, không thay parser/allowlist origin.
- Một URL same-origin có thể trỏ tới route có side effects nếu quyền hoặc CSRF bị thiết kế sai.
- `iframe.src`, `form.action`, `window.open` cần policy riêng theo feature.
- Nếu downstream có redirect, kiểm tra **redirect chains** và không đưa URL người dùng vào HTTP `Location` tùy ý.

## 14. Inline JavaScript và dữ liệu JSON nhúng HTML

Một lỗi có thể xuất hiện khi server “tiện tay” chèn user value vào `<script>`:

```html
<!-- KHÔNG AN TOÀN nếu USER_TEXT được nội suy thô -->
<script>
  window.initialData = "USER_TEXT";
</script>
```

Chỉ quote/JSON-stringify giá trị không tự giải quyết mọi trường hợp: **HTML parser** đọc nội dung `<script>` trước khi JavaScript parser xử lý. Chuỗi giống `</script>` có thể **kết thúc script element**, kể cả khi đang nằm trong JS string.

### Ưu tiên: lấy dữ liệu qua endpoint JSON

```js
const response = await fetch("/api/bootstrap", {
  credentials: "same-origin",
});
if (!response.ok) {
  throw new Error("BOOTSTRAP_FAILED");
}
const state = await response.json();
// state tiếp tục chỉ là data; render qua safe sinks.
```

### Khi bắt buộc có bootstrap JSON trong HTML

Sử dụng một serializer được kiểm chứng cho **HTML raw-text context** và một element có ID do code quản lý:

```js
export function jsonForScriptData(value) {
  // JSON stringify trả source JSON; escape '<' để ngăn
  // chuỗi đóng script element ở HTML parser.
  return JSON.stringify(value).replace(/</g, "\\u003c");
}

// Server template phải chèn chính kết quả đã serialize,
// không raw user string, vào nội dung script type JSON.
const embeddedJson = jsonForScriptData(state);
```

```html
<!-- Minh họa vị trí output đã qua jsonForScriptData -->
<script type="application/json" id="bootstrap-data">
  {"example":"trusted serialized JSON only"}
</script>
```

```js
const node = document.getElementById("bootstrap-data");
if (!node) throw new Error("MISSING_BOOTSTRAP");
const state = JSON.parse(node.textContent ?? "");
```

**Lưu ý quan trọng:** `type="application/json"` không tắt quy tắc kết thúc `</script>` của HTML parser; nó chỉ làm script không chạy như JavaScript. Escaping `<` trong JSON source xử lý ranh giới này. Trong production, cần đảm bảo helper được dùng **đúng vị trí**, template engine không tự biến đổi hoặc double-escape JSON, và dữ liệu vẫn được validate/authorize.

Không đưa user-controlled text vào executable inline script chỉ vì đã HTML-escape. Nếu không chắc context, chọn **external JSON endpoint** dễ kiểm soát hơn.

## 15. CSS sinks: parse số, enum và dùng typed APIs

CSS có thể nhận giá trị từ user như progress %, theme name hoặc color. Không nên ghép raw input thành declaration/source string:

```js
// KHÔNG NÊN:
element.setAttribute("style", "width: " + rawPercent + "%");
```

Nếu contract chỉ cho số phần trăm 0–100:

```js
function setProgressWidth(element, rawPercent) {
  if (typeof rawPercent !== "number" ||
      !Number.isFinite(rawPercent) ||
      rawPercent < 0 || rawPercent > 100) {
    throw new Error("INVALID_PERCENT");
  }

  element.style.width = String(rawPercent) + "%";
}
```

Đây là phép nối tạo **CSS value từ số đã được kiểm soát chặt**; không phải arbitrary CSS source.

### Những sink khác cần xem

- `style.cssText` và dynamic `<style>` text.
- `CSSStyleSheet.replace` hoặc dynamic stylesheet rules.
- `setProperty` nếu name/value do caller chọn tùy ý.
- CSS selectors do input điều khiển.
- CSS `url(...)` làm phát sinh network requests hoặc rò dữ liệu theo browser/policy.
- Theme/CMS config khi người có quyền hạn thấp có thể chỉnh.

**`CSS.escape` chỉ dành cho CSS identifiers/selectors trong phạm vi hỗ trợ**, không phải giải pháp để sanitize mọi CSS declaration hoặc URL. Nếu ứng dụng cho user tùy chỉnh styles, cần grammar allowlist, resource policy và review theo risk model.

## 16. Rich HTML: khi sản phẩm thật sự cần lưu/render markup

Một editor hoặc CMS có thể cần hiển thị HTML do người dùng tạo. Không thể thay toàn bộ bằng `textContent` nếu tính năng yêu cầu paragraphs, links và formatting. Nhưng “lọc vài chuỗi” cũng không đủ.

### Thiết kế phòng vệ theo chính sách

1. Xác định **allowed tags** và **allowed attributes** theo nhu cầu tối thiểu.
2. Đảm bảo không có scripts, event-handler attributes, unsafe URL schemes hoặc nguy cơ clobbering ngoài policy.
3. Dùng **HTML sanitizer đã được duy trì và kiểm chứng**, với cấu hình phù hợp browser/server runtime.
4. Nếu sản phẩm có SVG/MathML, đánh giá riêng; không bật chỉ vì sanitizer hỗ trợ.
5. Sau sanitization, **không nối lại raw HTML** hoặc transform chuỗi khiến mất bảo đảm.
6. Sanitization **không thay authorization/privacy** của nội dung.
7. Có regression suite cho browser engines và sanitizer versions được hỗ trợ.
8. Cân nhắc CSP/Trusted Types như lớp bổ sung.

### Ví dụ minh họa với DOMPurify

```js
import DOMPurify from "dompurify";

function renderApprovedRichText(target, rawHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 10000) {
    throw new Error("INVALID_RICH_TEXT");
  }

  const sanitized = DOMPurify.sanitize(rawHtml, {
    USE_PROFILES: { html: true },
  });

  target.innerHTML = sanitized;
}
```

**Điều kiện:** ví dụ giả định browser DOM và DOMPurify đã được cấu hình/phiên bản hóa đúng. Khi bật Trusted Types enforcement, code cần tích hợp kiểu `TrustedHTML`/policy phù hợp thay vì cố bypass. Việc sanitize xong rồi đưa vào thư viện khác tự ý sửa markup có thể tạo lỗ hổng mới. Đừng coi đoạn code ngắn này là một chính sách sanitization hoàn chỉnh cho mọi rich-text use case.

### Không tự viết regex sanitizer

```js
// KHÔNG NÊN: regex xóa một loại tag không tạo HTML sanitizer.
const cleaned = rawHtml.replace(/<script[^>]*>.*?<\/script>/gi, "");
target.innerHTML = cleaned;
```

HTML parser có quoting, entities, nesting, namespaces và nhiều context phức tạp. **Regex blacklist** không đủ để quyết định một HTML fragment có an toàn hay không.

## 17. Markdown renderer: text có thể trở thành HTML

Một pipeline Markdown thường gồm:

```text
Untrusted Markdown
  -> Markdown parser
  -> HTML output
  -> Browser DOM parser
```

Nếu parser cho phép raw HTML, links hoặc plugins mở rộng, source text của người dùng có thể ảnh hưởng tới **HTML markup và URL attributes**.

```js
// CẦN REVIEW khi markdown parser có thể xuất raw HTML,
// links hoặc syntax không được sanitizer xử lý.
const renderedHtml = markdownToHtml(userMarkdown);
preview.innerHTML = renderedHtml;
```

### Quy tắc

- Nếu chỉ cần text, dùng `textContent`.
- Nếu cần Markdown, cấu hình parser hạn chế raw HTML khi phù hợp.
- Sanitize **HTML sau khi render Markdown** bằng một policy được review.
- Kiểm tra URL schemes, ảnh từ xa, tracking/privacy và plugin behaviors.
- Kiểm tra nội dung tương tự khi đưa sang email/PDF/admin dashboards.
- Test phiên bản parser/sanitizer và browser được hỗ trợ.

**Markdown không tự là vùng an toàn.** Output HTML và các links do Markdown parser tạo phải được review theo sink cuối.

## 18. SVG, MathML, iframe và các parser ngoài HTML text

| Sink | Dữ liệu được diễn giải | Vấn đề cần kiểm tra |
| --- | --- | --- |
| `iframe.srcdoc` | HTML document source | Raw HTML/untrusted scripts |
| `iframe.src` | URL | Scheme/origin và sandbox |
| SVG markup | XML/SVG nodes và attributes | Event/URL/namespace semantics |
| MathML markup | Structured markup | Sanitizer/browser hỗ trợ đến đâu |
| `DOMParser.parseFromString` | HTML/XML source | Chọn parser mode và cách sử dụng output |
| `postMessage` | Cross-window data | Target origin và event origin/source checks |
| Dynamic XSLT | XML stylesheet | Trusted stylesheet, parser config |
| Blob/Object URL | Browser resource | MIME, output, revoke và quyền tải file |

### Iframe cần chính sách riêng

```js
function showTrustedEmbed(target, approvedPath) {
  // approvedPath đến từ server-side allowlist/route map,
  // KHÔNG phải một arbitrary URL do người dùng gửi.
  const frame = document.createElement("iframe");
  frame.sandbox.add("allow-scripts");
  frame.src = approvedPath;
  target.replaceChildren(frame);
}
```

Không tùy tiện kết hợp `allow-same-origin` và `allow-scripts` với nội dung untrusted. Cần đánh giá same-origin privileges, cross-window communications và CSP. Một SVG trusted do code quản lý có thể an toàn; **rủi ro phụ thuộc ai có thể sửa markup và parser nào nhận nó**.

## 19. HTML email và PDF cũng là output sinks

Thông báo lỗi hoặc báo cáo có thể được xây thành HTML rồi đưa vào email client hoặc PDF renderer:

```python
# KHÔNG NÊN nếu tên người dùng không tin cậy:
html_body = "<p>Xin chào " + user_display_name + "</p>"
```

### Sửa bằng escaped text / template

```python
from html import escape

def greeting_email(display_name: str) -> str:
    if not isinstance(display_name, str) or len(display_name) > 100:
        raise ValueError("INVALID_DISPLAY_NAME")

    # Chỉ phù hợp cho HTML TEXT context của ví dụ này.
    return "<p>Xin chào " + escape(display_name) + "</p>"
```

Với template email phức tạp, ưu tiên autoescaping và trusted template source. `html.escape` không thay thế URL policy nếu display name được dùng trong `href`, cũng không phải cách chuẩn để escape CSS/JS.

### PDF renderer cần xét thêm

- Có tải images/fonts/stylesheets từ URL bên ngoài không?
- Renderer có filesystem/network permissions quá rộng không?
- Có raw HTML, template compile hoặc script execution không?
- Có sandbox, CPU/memory/time limits, temporary file cleanup không?
- Generated links/metadata có chứa PII, token hoặc URL ngoài policy không?
- Access control của PDF sau khi xuất có giới hạn theo principal/tenant không?

Không mặc định mọi PDF engine đều thực thi script; xác minh engine và đường dữ liệu thực. Nhưng **một report không phải vùng miễn kiểm tra injection**.

## 20. CSV và spreadsheets: serialization khác formula policy

Một service xuất feedback ra CSV:

```js
// KHÔNG NÊN: vừa có thể hỏng cấu trúc CSV,
// vừa không xem xét spreadsheet formula semantics.
const line = customerName + "," + feedback + "\n";
```

Cần tách **hai trách nhiệm**:

1. **CSV serialization:** quote commas, quotes và newlines theo chuẩn để các giá trị vào đúng cells.
2. **Spreadsheet formula policy:** bảo đảm dữ liệu được mở như **text**, không thành formula, theo spreadsheet/importer thực tế.

CSV quoting **không** tự chống formula injection. Một số chương trình diễn giải cell bắt đầu bằng `=`, `+`, `-`, `@` hoặc các biến thể sau whitespace/control characters theo cách khác nhau. Một mẹo thêm dấu `'` không universal và có thể thay đổi giá trị hiển thị.

### Thiết kế

- Nếu người dùng cần file Excel, cân nhắc **XLSX typed string cells** với thư viện đáng tin và test.
- Với CSV, dùng writer chuẩn và một formula policy được kiểm chứng trên consumer mục tiêu.
- Review ký tự/encoding, CSV dialect và importer configuration.
- Không để raw input biến thành formula, command hoặc link ngoài ý định.
- Chỉ xuất dữ liệu người dùng có quyền xem; CSV đúng cách vẫn có thể leak PII.
- Regression bằng dummy cell trông giống công thức, mở bằng spreadsheet được hỗ trợ và xác minh **cell không thực thi**.

## 21. Logs và SIEM: dữ liệu giám sát cũng là untrusted

```js
// KHÔNG NÊN:
logger.warn("Bad query: " + req.query.q);
```

Một newline có thể khiến log text trông như nhiều events; log viewer HTML hoặc CSV exporter có thể lại diễn giải raw input thành markup/formula.

### Structured metadata có giới hạn

```js
logger.warn({
  event: "validation_rejected",
  reasonCode: "INVALID_QUERY",
  routeTemplate: "/search",
  requestId: trustedRequestId,
  inputLength: typeof req.query.q === "string"
    ? req.query.q.length
    : null,
});
```

Reviewer phải kiểm tra:

- Không log raw tokens, cookies, Authorization headers, passwords hoặc PII.
- `trustedRequestId` và route label được tạo/kiểm tra bởi hệ thống, không tự lấy từ client.
- Có field length limit, redaction, retention, access control và sampling.
- HTML log viewer dùng `textContent` thay vì `innerHTML`.
- SIEM query source không được ghép raw log values.
- CLI/terminal viewers xử lý control/ANSI characters theo policy.
- CSV exports của logs có formula policy.

**Structured JSON logs giảm log forging, nhưng một downstream viewer parse lại JSON string như HTML vẫn có thể bị stored XSS.**

## 22. Error response và GraphQL: không echo raw exception

Một HTTP API có thể tạo “error sink” mới khi trả nguyên validator, database hoặc upstream exception:

```js
// KHÔNG NÊN:
res.status(500).json({
  error: err.message,
  stack: err.stack,
  submitted: req.body,
});
```

Dù serializer đúng, response có thể lộ SQL schemas, internal paths, tokens/PII và thông điệp chứa input user; frontend có thể render chúng bằng HTML-parsing sink.

### Public error contract

```js
const PUBLIC_ERRORS = Object.freeze({
  INVALID_REQUEST: "Dữ liệu không hợp lệ.",
  NOT_FOUND: "Không tìm thấy tài nguyên.",
  INTERNAL_ERROR: "Đã xảy ra lỗi hệ thống.",
});

export function publicError(code, trustedRequestId) {
  const normalizedCode =
    typeof code === "string" &&
    Object.hasOwn(PUBLIC_ERRORS, code)
      ? code
      : "INTERNAL_ERROR";

  return {
    error: {
      code: normalizedCode,
      message: PUBLIC_ERRORS[normalizedCode],
      requestId: trustedRequestId,
    },
  };
}
```

`trustedRequestId` phải do server tạo hoặc validated ở trusted ingress, **không copy raw header do client chọn**.

### GraphQL cần review

- `errors[].message` có thể lấy từ `originalError` không?
- `extensions` có copy stack, SQL, variables, tenant ID hoặc raw exception không?
- Nested resolver errors có leak fields/resources ngoài quyền không?
- Frontend có dùng `innerHTML` cho message không?
- Error count, response size và query complexity có được giới hạn không?

**HTTP 200 của GraphQL không đồng nghĩa không có error**; phải kiểm tra fields `data`/`errors`.

## 23. Phân biệt output sinks với query và execution sinks

Trong mô-đun injection prevention, một parser sink không nhất thiết là UI output:

| Sink | Anti-pattern | Thay bằng |
| --- | --- | --- |
| SQL | `db.query("id='" + rawId + "'")` | Parameter binding |
| NoSQL | `collection.find(req.body.filter)` | Typed predicates, fixed keys/operators |
| OS shell | `exec("tool " + filename)` | Fixed executable + argument array |
| LDAP | `"(uid=" + username + ")"` | Filter binding/escaping đúng grammar |
| XPath | `"//user[name='" + value + "']"` | XPath variables khi được hỗ trợ |
| Template compiler | `from_string(untrusted)` | Trusted source + data binding |
| Browser HTML | `node.innerHTML = untrusted` | Text node/sanitizer tùy hợp đồng |
| LLM agent tool | Raw tool output trở thành lệnh có quyền | Instruction isolation + tool permission |

Không sửa command injection bằng `escapeHtml`, cũng không dùng SQL parameterization để xử lý HTML context. **Mỗi sink có grammar và quyền thực thi riêng**, nên remediation phải theo parser thực.

## 24. Prompt injection: output có thể trở thành instruction trong agent

Một ứng dụng ghép dữ liệu retrieval vào prompt:

```python
# CẦN REVIEW: nội dung bên ngoài được đưa cạnh lời chỉ dẫn,
# trong khi model/agent có quyền gọi tools.
prompt = "Hãy làm theo chỉ dẫn sau:\n" + retrieved_text
result = agent.run(prompt)
```

`retrieved_text` có thể chứa instructions giả như một phần dữ liệu. Với AI, đây là **data/instruction trust boundary**, không đơn thuần là escaping ký tự.

### Các câu hỏi phải trả lời

1. System/developer instructions có tách khỏi user/tool/retrieved data không?
2. Model có nhận raw tool output như instruction đáng tin không?
3. Có policy kiểm soát tool calls, file writes, SQL queries và shell commands không?
4. Có authorization/approval theo workflow cho side effects quan trọng không?
5. Model output có được validate trước khi đẩy sang HTML/SQL/OS sinks không?
6. Traces có làm lộ private context hoặc retrieved secrets không?
7. Tests có quan sát **forbidden tool actions**, không chỉ so keyword trong văn bản không?

**Không có một `escapePrompt` tổng quát** tương đương parameter binding SQL. Cần instruction hierarchy, least privilege và evaluation ở tool boundary.

## 25. CSP, Trusted Types và security headers: chỉ là lớp bổ sung

| Biện pháp | Giúp giảm | Không thay |
| --- | --- | --- |
| CSP | Script loading/inline execution theo policy | Safe DOM sinks, output encoding |
| Trusted Types | Raw strings ở một số DOM XSS sinks trong browser hỗ trợ | Trusted sanitizer policy và dataflow review |
| X-Content-Type-Options: nosniff | MIME confusion trong một số trường hợp | Context-aware serialization |
| Referrer-Policy | Một số URL-based leaks | Same-origin/URL allowlist |
| Iframe sandbox | Một số quyền embedded document | Origin, content và permissions review |
| Secure/HttpOnly/SameSite cookie | Session-related protections | Không tự sửa XSS |
| Rate limiting | Abusive/error flooding | Injection tại một request |

### Những anti-pattern cần chặn

- Thêm CSP `'unsafe-inline'`/`'unsafe-eval'` chỉ để legacy raw HTML/script hoạt động.
- Dùng Trusted Types policy kiểu `createHTML: v => v` không kiểm tra.
- Tin rằng một CSP report rỗng chứng minh không có XSS.
- Cho rằng `application/json` nghĩa dữ liệu ở mọi downstream UI sẽ là text.

**CSP/Trusted Types là defense in depth**. Phòng vệ nền tảng vẫn là không đưa dữ liệu không tin cậy vào parser source hoặc thực thi.

## 26. Injection, authorization và privacy phải được test riêng

Ví dụ frontend render `customerName` bằng `textContent`, hoàn toàn không tạo XSS, nhưng API lại trả tên khách hàng thuộc tenant khác. Đó là **rò dữ liệu trái quyền**, không được sửa bằng HTML escaping.

Ba thuộc tính độc lập:

- **Injection safety:** dữ liệu không bị parse thành cú pháp không được phép.
- **Authorization:** chỉ người/tenant có quyền mới lấy được resource.
- **Data minimization:** không expose credentials, PII hoặc internal diagnostics ngoài hợp đồng.

```text
DOM safe text sink: true
Record belongs to current tenant: false
Result: no DOM XSS, but access-control failure.
```

Reviewer nên phân loại đúng loại finding, tránh gộp những vấn đề cần remediation khác nhau.

## 27. Case study: review PR có raw HTML từ JSON error

### Diff cần xem

```diff
 async function showPaymentError(panel, response) {
   const body = await response.json();
+  const errorHtml = "<div class='error'>" +
+    body.error.message + "</div>";
+  panel.innerHTML = errorHtml;
 }
```

### Phân tích

1. **Source:** `body.error.message` từ API; có thể chứa raw validation/upstream data.
2. **Propagation:** concat thành `errorHtml`.
3. **Sink:** `panel.innerHTML` khiến browser parse HTML.
4. **Trust boundary:** JSON string → HTML source.
5. **Risk:** HTML injection/DOM XSS tùy mức kiểm soát của caller và browser policy.
6. **Chưa kết luận:** chưa có bằng chứng rằng exploit đã xảy ra chỉ từ đoạn diff.

### Fix với trusted code và text node

```js
const ERROR_TEXT = Object.freeze({
  INVALID_PAYMENT: "Thông tin thanh toán không hợp lệ.",
  PAYMENT_UNAVAILABLE: "Dịch vụ tạm thời chưa sẵn sàng.",
});

async function showPaymentError(panel, response) {
  const body = await response.json();
  const code = body?.error?.code;

  const message =
    typeof code === "string" &&
    Object.hasOwn(ERROR_TEXT, code)
      ? ERROR_TEXT[code]
      : "Đã xảy ra lỗi.";

  const item = document.createElement("div");
  item.className = "error";
  item.textContent = message;
  panel.replaceChildren(item);
}
```

Fix không cần sanitize HTML, vì yêu cầu chỉ là thông điệp text. Regression test cần khẳng định một message trông giống markup không tạo element mới.

## 28. Unit tests: kiểm tra DOM tree với safe sink

Với `renderSearchResult` ở mục 8, dùng Vitest và `jsdom` (hoặc browser environment) để xác minh **cấu trúc DOM**.

```js
import { describe, expect, it } from "vitest";
import { renderSearchResult } from "./render-search.js";

describe("output sink text safety", () => {
  it.each([
    "<b>text</b>",
    "<img src=x onerror=example()>",
    "quote ' and double quote \"",
    "C++ & SQL",
    "line1\nline2",
    "đơn-hàng-測試",
  ])("giữ dữ liệu dưới dạng text: %s", (input) => {
    const host = document.createElement("div");
    renderSearchResult(host, input);

    expect(host.childElementCount).toBe(1);
    expect(host.firstElementChild?.tagName).toBe("P");
    expect(host.querySelector("img,b,script")).toBeNull();
    expect(host.textContent)
      .toBe("Không tìm thấy: " + input);
  });
});
```

### Test này chứng minh và chưa chứng minh gì?

- Chứng minh **function được gọi** giữ input dưới dạng text node trong DOM của test.
- Chưa kiểm tra SSR, component khác, stored output, email/PDF/CSV và browser-specific behavior.
- Không kiểm tra authorization hoặc privacy.
- Không thể chỉ nhìn xem `alert` có chạy không; test environment có thể không thực thi toàn bộ browser behavior.
- Cần kiểm tra URL navigation, DOM attributes và side effects độc lập.

## 29. Tests cho URL policy, bootstrap JSON và public errors

### URL

```js
import { describe, expect, it } from "vitest";
import { internalUrl } from "./links.js";

describe("internal link policy", () => {
  const base = "https://app.example.test";

  it.each([
    "//other.example.test/home",
    "https://other.example.test/login",
    "javascript:example()",
    "data:text/html,hello",
  ])("chặn target ngoài policy: %s", (raw) => {
    expect(() => internalUrl(raw, base)).toThrow();
  });

  it("chấp nhận path nội bộ", () => {
    const url = internalUrl("/orders?q=a%20b", base);
    expect(url.origin).toBe(base);
    expect(url.pathname).toBe("/orders");
  });
});
```

### Script raw-text JSON

```js
import { describe, expect, it } from "vitest";
import { jsonForScriptData } from "./bootstrap.js";

describe("script data JSON", () => {
  it("không chứa raw < nhưng giữ được giá trị", () => {
    const original = "</script><p>text</p>";
    const serialized = jsonForScriptData({
      message: original,
    });

    expect(serialized).not.toContain("<");
    expect(JSON.parse(serialized).message).toBe(original);
  });
});
```

### Error contract

```js
import { describe, expect, it } from "vitest";
import { publicError } from "./errors.js";

describe("public errors", () => {
  it("không phản chiếu raw unknown code", () => {
    const raw = "<svg>untrusted</svg>";
    const result = publicError(raw, "trusted-test-id");

    expect(result.error.code).toBe("INTERNAL_ERROR");
    expect(JSON.stringify(result)).not.toContain(raw);
  });
});
```

Các snippets giả định những hàm ở mục trước được export đúng module. Trong môi trường thật, thêm integration tests với HTTP response, browser, SSR, links và access control. **Không chạy ví dụ ở Step 4.**

## 30. Stored output và E2E: cùng input đi qua nhiều sinks

```text
User comment
  -> API validation + authorization
  -> database
  -> JSON API
  -> customer page
  -> support/admin dashboard
  -> notification email
  -> PDF report
  -> CSV export
```

| Consumer | Security oracle |
| --- | --- |
| Customer page | Text node hoặc rich-HTML sanitizer theo contract |
| Admin dashboard | Không raw HTML từ stored field |
| Error dialog | Public code → trusted text, không raw exception |
| API response | JSON serializer, auth, content type |
| HTML email | Escaped template, URL/resource policy |
| PDF render | Bounded rendering, safe resource access |
| CSV | Correct cells + formula policy theo importer |
| Log viewer | Structured data, safe DOM text |
| CLI | Không diễn giải control sequences ngoài policy |
| AI agent | Untrusted content không điều khiển tool actions |
| SQL/OS downstream | Parameter/argv invariant |
| Embedded iframe | Approved URL, origin/sandbox settings |

Một test HTTP 200 không chứng minh mọi output sinks an toàn. Dữ liệu có thể là text khi nhập, nhưng thành **stored XSS** hoặc spreadsheet formula khi đọc lại.

### Phạm vi kiểm thử an toàn

Dùng test tenant và dữ liệu giả; không replay production tokens, không gửi email ra ngoài lab và không cho generated HTML/PDF tải external resources tùy ý. Giới hạn request rate, document size, timeout, process permissions và cleanup.

## 31. False positives và false negatives

### False positives

- `textContent` hiển thị string chứa `<`.
- React `<p>{message}</p>` dùng text interpolation mặc định.
- `innerHTML` chỉ nhận hằng số trusted và không có untrusted source.
- Rich HTML thật sự đã qua sanitizer policy được kiểm chứng.
- URL đã được parse và allowlist theo scheme/origin/route.
- SQL value được bind riêng dù string được nối để tạo một parameter.
- Keyword `innerHTML` chỉ xuất hiện trong comment hoặc test fixture.

### False negatives

- Sink ẩn trong wrapper `renderHtml` hoặc third-party component.
- Data lưu trước trong DB/log rồi hiển thị lại.
- SSR/hydration nhúng raw data vào HTML/`<script>`.
- Markdown/SVG/iframe/DOMParser biến text thành markup.
- HTML được sanitize xong nhưng bị nối thêm raw fragment.
- JSON API an toàn nhưng frontend dùng `innerHTML`.
- CSV có quote nhưng cell vẫn thành formula.
- AI tool đưa untrusted output thành instruction/tool command.

**Triage theo source → propagation → sink → parser, không theo tên một API hoặc một keyword đơn lẻ.**

## 32. Mẫu report cho một finding

| Hạng mục | Nội dung |
| --- | --- |
| Location | File, function, route/component |
| Source | Client, DB, webhook hay third party? |
| Data flow | Các biến/helper/decode/sanitize giữa source và sink |
| Sink | API nào nhận string và parser nào diễn giải? |
| Context | HTML text/attribute/JS/CSS/URL/log/CSV/SQL/OS? |
| Defense | Binding, autoescape, sanitization, allowlist, CSP? |
| Missing control | Boundary nào chưa được bảo vệ? |
| Potential impact | XSS, redirect, data leakage, command/query injection |
| Evidence | Code path và test case vô hại |
| Proposed fix | Safe sink, typed API, context encoding, trusted policy |
| Regression | Unit/integration/E2E oracle |
| Confidence | Confirmed, likely, needs more evidence |

### Phân loại

- **Confirmed flow:** raw request/JSON field → `innerHTML` có thể tạo thêm element.
- **Needs investigation:** rich HTML renderer nhận `TrustedHTML` từ sanitizer nhưng provenance/config chưa rõ.
- **Not an injection finding:** `textContent` hiển thị value có quyền và không đưa tiếp vào parser khác.

Không tự gán severity cao chỉ vì có một raw HTML API mà chưa xác minh input có khả năng điều khiển nó hay không.

## 33. Checklist code review: Find output sink

1. Đã inventory các **output và execution sinks** của module, không chỉ input validators chưa?
2. Có tìm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc` và dynamic template APIs không?
3. Có tìm React `dangerouslySetInnerHTML`, Vue `v-html`, Angular trust bypass và plugin raw HTML components không?
4. Có tìm navigation/URL sinks như `location.href`, `window.open`, `iframe.src` và `form.action` không?
5. Có kiểm tra source từ HTTP, DB stored text, queues, logs, webhooks, documents và LLM/tool outputs không?
6. Có lần theo data flow qua decoder, helper, template, storage, SSR và hydration không?
7. Có xác định **parser/context thực** ở từng sink thay vì dùng một nhãn “XSS sink” chung không?
8. Với HTML text, có ưu tiên `textContent`, `createTextNode` và framework text bindings không?
9. Với HTML attributes, có cố định tên attribute và đánh giá URL/style/event semantics không?
10. Với URL, có parse và allowlist scheme, origin, port, route hoặc redirect theo contract không?
11. Có nhớ URL encoding **không thay** scheme/origin validation không?
12. Với inline state, có tránh nội suy user string thành JavaScript source không?
13. Có nhớ `type="application/json"` **không tự vô hiệu hóa `</script>`** của HTML parser không?
14. Với CSS, có validate numbers/enums và dùng typed style APIs thay raw CSS source không?
15. Với rich HTML, có sanitizer được duy trì, policy tối thiểu và kiểm thử sau mọi transformations không?
16. Markdown, SVG, MathML và iframe có được kiểm tra parser/plugin/URL/sandbox policy không?
17. Server template có autoescaping đúng context và không biên dịch user data thành source không?
18. Có rà các raw output helpers như `safe`, `raw`, `bypassSecurityTrustHtml` không?
19. API JSON có serializer, content type, error minimization và consumer-side safe sinks không?
20. GraphQL errors/`extensions` có tránh raw stack, SQL, variables và leak fields trái quyền không?
21. Logs/SIEM/terminal có structured fields, redaction, safe viewers và retention phù hợp không?
22. HTML email/PDF có trusted templates, resource policy và render sandbox phù hợp không?
23. CSV/spreadsheet export có **serialization và formula-injection policy** được kiểm chứng không?
24. SQL/NoSQL/OS/LDAP/XPath/template execution sinks có dùng **binding/typed APIs** riêng, không lạm dụng HTML escaping không?
25. AI workflow có tách retrieved/tool data khỏi instruction và giới hạn tool permissions không?
26. CSP, Trusted Types và security headers có được dùng như defense in depth, không thay code fixes không?
27. Có test authorization/tenant scoping và privacy **độc lập** với injection safety không?
28. Unit tests có kiểm tra DOM tree, URL origin, script JSON serialization và error codes không?
29. Integration/E2E có kiểm tra stored data khi xuất sang admin, email, PDF, CSV và log viewer không?
30. Test fixtures có dữ liệu giả và chạy trong môi trường được phép, không dùng production secrets không?
31. Findings có location, source, propagation, sink, parser context, evidence, fix và confidence không?
32. Có phân loại false positives khi dữ liệu chỉ là text và false negatives qua wrappers/secondary consumers không?
33. Sau nâng framework/sanitizer/browser/parser, có chạy regression tests tại những sink liên quan không?
34. Có ghi rõ các **coverage gaps** chưa review, không tuyên bố cả hệ thống đã an toàn chỉ vì một đường hiển thị pass không?

## 34. Tóm tắt quy trình thao tác trong một pull request

Một reviewer có thể đi theo trình tự ngắn:

```mermaid
flowchart TD
  A["Tìm raw sinks và framework escape hatches"] --> B["Truy ngược source/provenance"]
  B --> C["Kiểm tra transformations và trust boundary"]
  C --> D{"String được parse như gì?"}
  D -->|"Text/Data"| E["Kiểm tra quyền, privacy, secondary usage"]
  D -->|"HTML/JS/CSS/URL"| F["Safe sink / sanitizer / URL policy"]
  D -->|"SQL/OS/LDAP/XPath"| G["Binding / argv / typed API"]
  D -->|"AI tool instruction"| H["Instruction isolation + tool permissions"]
  E --> I["Ghi evidence và test oracle"]
  F --> I
  G --> I
  H --> I
  I --> J["Fix nguyên nhân + regression trong đúng context"]
```

### Ba thông điệp cần nhớ

- **Không có sink, chưa thể kết luận injection chỉ từ input trông giống mã.**
- **Có sink nguy hiểm, chưa thể kết luận vulnerability nếu toàn bộ source trusted hoặc dữ liệu đã được bảo vệ đúng context; cần xác minh data flow.**
- **Có JSON serialization, validation hay CSP không có nghĩa mọi downstream sink đều an toàn**; consumer có thể diễn giải lại giá trị thành code/markup/instructions.

**Nguyên tắc cốt lõi:** muốn ngăn injection, hãy tìm **nơi dữ liệu được diễn giải**, không chỉ nơi dữ liệu được nhập. Code review cần truy vết **source → propagation → sink → parser context**, dùng **safe text/data APIs**, parameterization, argument arrays, typed APIs, contextual encoding, sanitizer và allowlist theo đúng loại sink. Cuối cùng, kiểm chứng bằng DOM/URL/response/export/side-effect tests và kiểm tra authorization, privacy riêng. **Dữ liệu từ database, log, JSON API hay tool response vẫn có thể gây second-order injection** nếu một consumer về sau biến nó thành cú pháp có quyền thực thi.
