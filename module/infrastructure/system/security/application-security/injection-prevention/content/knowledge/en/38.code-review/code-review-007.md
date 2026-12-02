# Find reflection input — tìm luồng dữ liệu đầu vào bị phản chiếu khi code review

> **Chương:** Code review  
> **Chủ đề:** Find reflection input  
> **Mô-đun:** Application Security — Injection Prevention  
> **Trọng tâm:** Truy vết dữ liệu chưa tin cậy từ request hoặc dữ liệu bên ngoài tới response, DOM và các interpreter; xác định **đầu vào được phản chiếu ở ngữ cảnh nào**, có bị diễn giải thành cú pháp hay không và kiểm soát nào thực sự có hiệu lực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **reflected input** là gì và phân biệt **reflected XSS**, **DOM-based reflection**, **stored/second-order injection** và **runtime reflection** của ngôn ngữ.
2. Tìm các **sources** mà attacker có thể kiểm soát: query, route parameters, body, headers, cookies, fragment, postMessage, webhook và dữ liệu lấy từ DB/API.
3. Tìm các **sinks** khiến input thành HTML/JavaScript/CSS/URL/HTTP header, SQL/NoSQL, shell, template, LDAP/XPath, CSV/log hoặc tool instruction.
4. Vẽ đường **source → transformations → sink**, kể cả middleware, helper, serializer, template, ORM, SPA state và async job.
5. Phân biệt **data được phản chiếu nhưng an toàn** với **input được diễn giải thành code/markup** bằng output context và safe APIs.
6. Tìm pattern qua code search, call graph, data-flow/taint analysis và kiểm tra false positives.
7. Review theo framework: Express/React, Vue/Angular, Python/Jinja/Django, Java/Spring, ASP.NET Razor, Go và các DOM APIs.
8. Thiết kế regression tests kết hợp **response assertion**, DOM inspection, taint/provenance instrumentation, permissions và sink behavior.
9. Viết phát hiện có bằng chứng, sửa đúng ranh giới và tránh “fix” bằng một regex hoặc encoding sai context.
10. Xác định trường hợp **không đủ bằng chứng** và đưa ra giả thuyết/next checks thay vì kết luận có XSS hoặc injection.

## 1. “Reflection input” nghĩa là gì?

Trong ngữ cảnh review ứng dụng web, **reflected input** là dữ liệu từ một nguồn đầu vào được đưa trở lại đầu ra theo cùng request hoặc một luồng phản hồi gần nó, thường là HTTP response hay DOM.

Ví dụ một API tra cứu nhận `q`:

```text
GET /search?q=apple
      ↓
Server đọc query.q
      ↓
Trang kết quả hiển thị: “Kết quả cho apple”
```

Điều này **tự nó không phải lỗ hổng**. Vấn đề nằm ở cách `q` được chèn vào kết quả: text an toàn, hay markup/script/URL/command source không kiểm soát?

Một đoạn server dễ gây lỗi:

```javascript
app.get("/search", (req, res) => {
  const q = String(req.query.q ?? "");
  res.type("html").send("<h1>Kết quả cho " + q + "</h1>");
});
```

Vì `q` được nối trực tiếp vào **HTML source**, browser có thể diễn giải một phần input như markup thay vì text. Với cùng giá trị nhưng render bằng template autoescape đúng, có thể an toàn.

**Mục đích của bài “Find reflection input” là tìm và phân loại đường đi từ đầu vào đến nơi bị diễn giải**, không chỉ tìm chuỗi giống payload tấn công.

## 2. Phân biệt bốn thuật ngữ dễ bị nhầm

| Thuật ngữ | Mô tả | Ví dụ |
| --- | --- | --- |
| **Input reflection** | Giá trị từ nguồn ngoài xuất hiện lại ở output | Query `q` trong kết quả tìm kiếm |
| **Reflected XSS** | Input từ request được phản chiếu thành HTML/JS có thể bị browser thực thi | Server concat `q` vào HTML |
| **DOM-based XSS** | Client JS lấy untrusted URL/state/message rồi đưa vào DOM sink nguy hiểm | `location.hash → innerHTML` |
| **Stored/second-order injection** | Dữ liệu được lưu/truyền trung gian rồi bị diễn giải về sau | Comment lưu DB rồi đưa vào HTML; filter lưu rồi ghép SQL |
| **Runtime reflection** | API như `Class.forName`, `getattr` hoặc method lookup động | Tên class/method bị client chọn |

**Runtime reflection** không đồng nghĩa **reflected XSS**. Tuy nhiên, nếu input không tin cậy điều khiển tên class/method cần gọi, runtime reflection có thể là một **dynamic-dispatch/injection-like sink** cần review riêng.

## 3. Tại sao “tìm nguồn phản chiếu” quan trọng với injection prevention?

Nhiều lỗi injection không bắt đầu tại hàm thực thi mà bắt đầu tại **lỗi nhận diện dữ liệu chưa tin cậy**.

Những giả định nguy hiểm:

- “Giá trị này được API đọc từ query rồi trả về nên chỉ là text.”
- “Dữ liệu đã qua JSON serialization nên có thể đưa thẳng vào HTML.”
- “Field lưu trong database nên đã sạch.”
- “Một middleware từng escape nên mọi component sau đều an toàn.”
- “Đây là trang admin nên không cần encode.”
- “Input được hiển thị trong log, không phải website.”
- “Value đã validate length nên không thể thành JavaScript/SQL.”
- “Code dùng framework tự động escape nên mọi raw escape hatch cũng an toàn.”

Code review phải xác định **đúng thứ tự biến đổi, interpreter cuối và nguồn có quyền hay không**. Sự phản chiếu dữ liệu trở thành lỗ hổng khi data được trao quyền trở thành cú pháp không mong muốn.

## 4. Mô hình source → transform → sink

```mermaid
flowchart LR
    A[Untrusted source] --> B[Parse / decode]
    B --> C[Validate / normalize]
    C --> D[Service / state / storage]
    D --> E{Output sink}
    E --> F[HTML / DOM]
    E --> G[URL / header / CSS / JS]
    E --> H[SQL / NoSQL / shell]
    E --> I[Template / LDAP / XPath]
    E --> J[CSV / log / AI tool]
    K[Trust/provenance + AuthZ] --> C
    L[Context-specific encoding / safe APIs] --> E
```

**Source** là giá trị có thể bị attacker kiểm soát hoặc ảnh hưởng.

**Transformation** là parse, decode, validation, conversion, sanitization, business logic hoặc kết hợp giá trị.

**Sink** là API/ngữ cảnh có thể diễn giải giá trị như một ngôn ngữ khác, hoặc nơi xuất giá trị ra ngoài phạm vi tin cậy.

**Kiểm soát** có thể nằm ở đầu vào, tại sink hoặc cả hai. Kiểm tra an toàn phải dựa trên **control đang bảo vệ đúng sink**, không chỉ thấy có hàm `sanitize` hay `escape` đâu đó.

## 5. Source inventory ở HTTP server

Một checklist đầu vào thường gặp:

| Nguồn | Ví dụ framework | Rủi ro khi phản chiếu |
| --- | --- | --- |
| Query params | `req.query.q` | Search/results/debug pages |
| Route/path params | `req.params.slug` | Titles, breadcrumbs, redirects |
| JSON body | `req.body.message` | Validation errors, previews |
| Form fields | `request.form["name"]` | Form re-render after error |
| Cookies | `req.cookies.theme` | HTML class/URL/client state |
| HTTP headers | `User-Agent`, `Referer` | Error pages, logs, audit dashboard |
| Client-provided IDs | `X-Request-ID` | Header reflection, DOM IDs, trace joins |
| Uploaded filename | `originalname` | Download name, notifications, HTML |
| Webhook content | JSON/XML fields | Email, support/admin previews |
| GraphQL variables | `variables.search` | Errors, custom resolvers |
| Multipart metadata | `filename`, field names | Storage keys, log messages |
| URL fragment | `location.hash` | Client-only DOM-based reflection |
| Window messages | `message.data` | Cross-origin DOM and tool actions |

**Không coi một header là trusted chỉ vì browser gửi nó.** Một client có thể tạo request trực tiếp; proxy headers cần cấu hình trusted proxy chain và nguồn gốc rõ.

## 6. Source inventory ở client-side JavaScript

Ngoài dữ liệu server trả về, frontend có các nguồn:

```javascript
const query = new URLSearchParams(location.search).get("q");
const fragment = location.hash;
const referrer = document.referrer;
const incomingMessage = event.data; // Trong message event handler.
const responseBody = await fetch("/api/search").then(r => r.json());
```

Nguồn không tin cậy có thể đến từ:

- URL/query/hash, kể cả deep links.
- Local/session storage nếu từng được ghi bởi dữ liệu ngoài hoặc script khác.
- Cross-window `postMessage` (phải kiểm tra `event.origin` và protocol/schema).
- API response chứa dữ liệu do tenant khác nhập.
- WebSocket/SSE messages.
- Browser extension/content scripts ở một số môi trường.
- External widgets hoặc analytics integrations.
- DOM attributes như `data-*` sau khi browser decode entity references.

**Source không nhất thiết cùng request hiện tại.** Ví dụ comment từ DB là **stored source** dù frontend thấy nó là JSON từ “API nội bộ”.

## 7. Những dấu hiệu phản chiếu thường nằm trong error handling

Một validation error có thể vô tình echo dữ liệu:

```javascript
// KHÔNG AN TOÀN nếu client nhận nội dung raw dưới dạng HTML.
res.status(400).type("html").send(
  "<p>Giá trị không hợp lệ: " + req.query.sort + "</p>"
);
```

Ngay cả khi trả JSON:

```javascript
res.status(400).json({
  code: "INVALID_SORT",
  rejectedValue: req.query.sort
});
```

JSON serialization **không tự là XSS**, nhưng `rejectedValue` vẫn chưa tin cậy. Nếu client dùng `innerHTML` để hiển thị nó, có thể tạo DOM XSS.

Thiết kế thường tốt hơn:

```javascript
res.status(400).json({
  code: "INVALID_SORT",
  field: "sort",
  allowedValues: ["created_at", "updated_at"]
});
```

Không echo raw input khi không cần, tránh leak PII và làm giảm các đường dữ liệu phải encode về sau.

## 8. Phản chiếu qua redirect, headers và file download

Không chỉ HTML body mới có sink.

| Đích phản chiếu | Input có thể tới | Rủi ro |
| --- | --- | --- |
| `Location` | `next`, `returnUrl` | Open redirect, URL scheme/protocol confusion |
| `Content-Disposition` | Tên file tải | Invalid header/CRLF, filename grammar |
| Custom response headers | Client-provided diagnostics | Header injection nếu framework/API không kiểm soát |
| `Set-Cookie` | Theme/session metadata | Cookie value policy, scope, trust |
| Cache headers/keys | Path/query | Cache poisoning và phân tách tài nguyên |
| Report/export name | Search/filter term | CSV/sheet/file naming risk |
| HTML link attributes | Redirect URL, `href` | Unsafe scheme, phishing, XSS |

**HTML escaping không bảo vệ `Location` hoặc server-side HTTP client.** URL phải được parse/canonicalize rồi áp scheme/host/path policy tương ứng. Header phải được ghi bằng framework API với field-specific validation.

## 9. Chuỗi phản chiếu trực tiếp không tự là XSS

Một API JSON:

```javascript
res.json({ query: req.query.q ?? "" });
```

Nếu trả `Content-Type: application/json` đúng và client chỉ dùng JSON làm data, không có HTML interpretation ở response này. Tuy nhiên:

- Một browser/frontend khác có thể dùng giá trị đó tại `innerHTML`.
- Một API gateway có thể ghi body vào error page.
- JSON được nhúng vào HTML/JS initial state sai cách.
- Content sniffing hoặc cách serve JSON sai `Content-Type` tạo rủi ro theo môi trường.
- Viewer/log/export có thể đưa string qua interpreter khác.

**Reviewer cần phân biệt “giá trị được echo” và “giá trị được thực thi”.** Report một finding chỉ nên khẳng định sink có thể diễn giải input và những điều kiện cụ thể tạo ra lỗi.

## 10. Ngữ cảnh HTML text và thuộc tính

Ví dụ an toàn với framework autoescape:

```html
<p>Search: {{ query }}</p>
```

Trong template engine có autoescape HTML đang bật, `query` được encode cho HTML text. Nhưng cùng placeholder trong một số contexts khác có thể cần xử lý bổ sung.

**Text context** thường được bảo vệ bằng HTML text escaping.

**Quoted attribute context** cần attribute-value encoding và tên attribute được ứng dụng kiểm soát:

```html
<input value="{{ query }}">
```

Các ngữ cảnh không thể bảo vệ chỉ bằng generic HTML encoding:

- Event handler attributes như `onclick`.
- URL attributes `href`/`src`/`formaction` (cần URL policy).
- CSS `style` attribute (cần property/value policy).
- `srcdoc` (một inner HTML document).
- Raw script hoặc style blocks.
- Dynamic tag name/attribute name.
- Raw HTML fragments cố ý không encode.

**Đúng encoder phải gắn với đúng nơi parser sẽ diễn giải**, không chỉ với ngôn ngữ lập trình đang dùng.

## 11. Bảng sink để review input reflection

| Sink / context | API hoặc mẫu thường gặp | Điều cần xác minh |
| --- | --- | --- |
| HTML text | Template interpolation, `textContent` | Autoescaping/text node |
| HTML raw markup | `innerHTML`, `Html.Raw`, `|safe` | Trusted source hoặc sanitizer |
| HTML attribute | `setAttribute`, template attributes | Attribute names cố định, attribute/URL semantics |
| JavaScript source | Inline `<script>`, `eval` | Không ghép user string thành code |
| CSS source | `style` string, stylesheet builder | Property enum/value grammar |
| URL | `href`, redirects, fetch destinations | Scheme/host/port/path/redirect policy |
| HTTP header | `Location`, `Content-Disposition` | Header syntax và CRLF |
| SQL | Raw string query, dynamic identifiers | Bound values, allowlisted structure |
| NoSQL | Query object, operator keys | Typed schema, operator allowlist |
| OS process | Shell command, dynamic argv | Fixed executable, argv, option allowlist |
| LDAP/XPath | Filter/expression concat | Contextual encoding/binding |
| Template | `render_string`/compile-source | Trusted template source |
| CSV/XLSX | Cell values | CSV encoding + spreadsheet formula policy |
| Log viewer | Text log/HTML dashboard | Structured log, safe DOM rendering |
| AI tool | Prompt/retrieval/tool invocation | Data/instruction separation + backend AuthZ |
| Runtime reflection | `getattr`/`Class.forName` | Constant dispatch map và permissions |

Một sink có thể tồn tại **sau nhiều tầng lưu trữ**. Tìm source reflection không chỉ dừng tại dòng `res.send`.

## 12. Xây source-to-sink trace có bằng chứng

Một reviewer cần ghi lại:

```text
Source:
  GET /search?q=...
  req.query.q

Transformations:
  String(...)
  trim()
  service.search(...)
  template locals: searchTerm

Sink:
  HTML template interpolation

Security controls:
  framework autoescape: enabled?
  raw HTML escape hatch present?
  output context: HTML text, not JS/URL?

Conclusion:
  Reflected data exists; XSS only if escaping is absent/bypassed.
```

Phải chỉ ra **đường thực thi có thể tới sink**. Một dòng dangerous API đứng cạnh source chưa chắc có quan hệ.

### Bản ghi review ngắn

| Thông tin | Điều ghi |
| --- | --- |
| Entry point | Route, HTTP method, field |
| Data owner | User/tenant/external integration |
| Parse/normalization | String/JSON/URL decode, Unicode |
| Propagation | Functions, state, queue, DB |
| Sink | API, parser context và line |
| Guardrails | Validation, serializer, sanitizer, AuthZ |
| Reachability | Preconditions, role, feature flag |
| Expected behavior | Dữ liệu hiển thị/được sử dụng như thế nào |
| Actual behavior | DOM/query/response thực |
| Impact/evidence | Có thao tác trái quyền hay chỉ phản chiếu vô hại |
| Regression | Test để ngăn lỗi tái diễn |

## 13. Taint: dấu “chưa tin cậy” không biến mất khi gán biến

Một ví dụ:

```javascript
const raw = req.query.name;
const displayName = String(raw ?? "").trim();
const context = { title: displayName };
res.render("profile", context);
```

`String` và `trim` không làm `displayName` trở thành trusted markup. Taint có thể lan qua:

- Assignment, destructuring, object spread.
- String concatenation và template interpolation.
- JSON encode/decode.
- Mapping/filtering arrays.
- Function return values.
- Promise/async callback.
- State management/store.
- Database/cache/queue readback.
- Third-party SDK wrapper.

Một số phép biến đổi có thể **giảm nguy cơ tại một context**, ví dụ HTML encoder cho HTML text. Nhưng tính an toàn đó **không áp sang SQL/URL/JS/shell** và có thể mất sau decode/reparse.

## 14. Phân loại transformation: data conversion, validation, encoding, sanitization

| Loại | Ví dụ | Có loại bỏ taint tổng quát không? |
| --- | --- | --- |
| Cast/coerce | `String(v)`, `Number(v)` | Không; type có thể giảm một số rủi ro cụ thể |
| Trim/lowercase | `trim()`, `toLowerCase()` | Không |
| Decode | `decodeURIComponent`, HTML entity decoder | Không; có thể tạo cú pháp mới |
| Normalization | NFC, casefold | Không; phải kiểm consistency |
| Input validation | Allowlist token grammar | Hữu ích trong phạm vi grammar, không cho mọi sink |
| Contextual encoding | HTML text/attribute encoder | Bảo vệ đúng output context |
| Parameter binding | SQL prepared query | Bảo vệ query values không thành SQL syntax |
| Sanitization | Allowlist rich HTML sanitizer | Cho phép subset markup theo policy |
| Authorization | Verified principal/resource access | Quyết định ai được làm gì, không biến text thành code |
| Logging | Structured JSON | Bảo vệ framing JSON, không bảo vệ HTML viewer |
| Storage | `INSERT`/`SELECT` | Không tự đổi trust của giá trị |

**Reviewer phải xác định hàm đang làm gì**, không suy từ tên như `sanitizeInput`, `clean`, `escape` hay `safeValue`.

## 15. Reflected, stored và DOM paths trong một sơ đồ

```mermaid
flowchart TD
    A[HTTP query/body] --> B[Server handler]
    B --> C[HTML response]
    C --> D[Browser parser]
    A --> E[Database / queue]
    E --> F[Admin / email / report]
    F --> D
    G[URL hash/postMessage] --> H[Client JS]
    H --> I[DOM sink]
    I --> D
    J[JSON API] --> H
    B --> J
    K[Contextual safe API] --> C
    K --> F
    K --> I
```

**Reflected XSS:** thông thường dữ liệu trong request được trả ngay trong response có khả năng thực thi.

**Stored XSS:** dữ liệu được lưu trước khi xuất hiện ở output có khả năng thực thi.

**DOM XSS:** code client xử lý input và đưa tới DOM sink, có thể xảy ra không cần server echo trực tiếp.

Những loại này không loại trừ lẫn nhau. Một query được server phản chiếu vào JSON rồi frontend chèn vào `innerHTML` là một đường từ **server reflection** tới **DOM-based XSS**.

## 16. Express: xác định reflected HTML được nối chuỗi

Một route ngắn đủ để cho thấy vấn đề:

```javascript
import express from "express";
const app = express();

app.get("/hello", (req, res) => {
  const name = String(req.query.name ?? "khách");
  res.type("html").send("<p>Xin chào " + name + "</p>");
});
```

**Source:** `req.query.name`. **Transform:** `String(...)`. **Sink:** HTML string qua `res.send`. `String` không phải HTML encoder; browser có thể diễn giải input thành markup.

### Khi chỉ cần text

Dùng template engine có HTML autoescape, chẳng hạn EJS:

```ejs
<p>Xin chào <%= name %></p>
```

EJS `<%= ... %>` là escaped interpolation, còn `<%- ... %>` chèn raw/unescaped markup. Xác minh engine version, template type và cấu hình.

Hoặc dùng JSON API:

```javascript
app.get("/api/hello", (req, res) => {
  res.json({ name: String(req.query.name ?? "khách") });
});
```

Tuy nhiên frontend nhận JSON **vẫn phải render như text**, không dùng `innerHTML`.

Không sửa bằng regex thay `<script>`. HTML có nhiều ngữ cảnh, ký tự đặc biệt và parser error-recovery; hãy **đổi cách xuất dữ liệu**.

## 17. Express: error handler có thể là reflected sink vô tình

Đường nghiệp vụ có thể reject input đúng, nhưng đường lỗi lại phản chiếu nguy hiểm:

```javascript
app.get("/reports", (req, res) => {
  const rawSort = req.query.sort;

  if (!["created_at", "updated_at"].includes(rawSort)) {
    return res.status(400).type("html").send(
      "<h2>Invalid sort: " + rawSort + "</h2>"
    );
  }

  return res.json({ ok: true });
});
```

Value bị reject không đến DB nhưng vẫn được đưa vào HTML. Một API error hợp lý hơn:

```javascript
if (!["created_at", "updated_at"].includes(rawSort)) {
  return res.status(422).json({
    code: "INVALID_SORT",
    field: "sort",
    allowedValues: ["created_at", "updated_at"]
  });
}
```

Checklist bổ sung:

- `errorHandler` có in `err.message`/`stack` ra HTML?
- Development/debug error page có public?
- Parser error có echo raw JSON/XML fragment?
- Reverse proxy/custom error template có chèn raw URL?
- Client nhận lỗi JSON có dùng `innerHTML`?
- Log viewer/incident email có render raw exception text?

**Đường lỗi phải được review như đường source→sink độc lập**, không chỉ xác minh happy path.

## 18. React: JSX text khác `dangerouslySetInnerHTML`

Interpolation thông thường:

```jsx
function SearchHeading({ query }) {
  return <h2>Kết quả cho {query}</h2>;
}
```

React render string `query` như text, không parse raw HTML. Không cần HTML-encode trước JSX text interpolation; pre-encoding dễ làm UI hiển thị entity strings.

Ngược lại:

```jsx
function UnsafeHeading({ query }) {
  return <div dangerouslySetInnerHTML={{ __html: query }} />;
}
```

Khi gặp `dangerouslySetInnerHTML`:

1. Trace nguồn `__html`: constant HTML hay user data?
2. Nếu rich HTML, sanitizer nào và allowlist gì?
3. Có nối raw user text **sau sanitizer** không?
4. Có URL-bearing attributes, SVG/MathML, iframe hoặc CSS không?
5. Output có xuất hiện trong admin UI/tenant khác?
6. Có test DOM structure và allowed markup không?

**Raw HTML API cần có trust/sanitization contract**. Có thể hợp lệ với markup do developer sở hữu; không tự kết luận dựa trên tên API.

## 19. Vue: moustache text khác `v-html`

Vue text interpolation:

```vue
<template>
  <p>Xin chào {{ displayName }}</p>
</template>
```

được escape. `v-html` lại render raw HTML:

```vue
<template>
  <!-- CẦN REVIEW nếu displayName từ user -->
  <div v-html="displayName"></div>
</template>
```

Reviewer cần:

- Tìm `v-html` và các wrapper tự tạo HTML.
- Trace props từ API, query, local/session storage, store.
- Xác minh sanitizer trước raw HTML sink, kể cả hydration.
- Với `:href`/`:src`, kiểm URL scheme/host policy.
- Không cho user input tự chọn template source hoặc privileged component.
- Xem admin, email preview và các output channels khác.

**Autoescape của Vue không bao phủ `v-html`**.

## 20. Angular: interpolation, `innerHTML` và trust bypass

Angular text interpolation:

```html
<h2>Kết quả cho {{ query }}</h2>
```

được escape. Angular có sanitization behavior cho một số DOM bindings như `[innerHTML]`, nhưng phải review theo phiên bản, policy và dữ liệu thực.

Đặc biệt:

```typescript
// KHÔNG NÊN với raw user HTML.
const trusted = sanitizer.bypassSecurityTrustHtml(userHtml);
```

`bypassSecurityTrustHtml` đánh dấu giá trị là trusted, **không tự sanitize**. Hỏi:

- Có bypass APIs cho HTML, URL, resource URL, script, style?
- Input lấy từ request, tenant hoặc DB?
- Dữ liệu đã qua sanitizer nào với policy gì?
- Có direct DOM API `innerHTML` bỏ qua template checks?
- Binding có chứa URL điều hướng hay resource tải xuống không?

**Framework protection không phải cam kết khi ứng dụng cố tình bypass**.

## 21. DOM APIs: source và sink quyết định

Ví dụ DOM-based reflection:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";

// KHÔNG AN TOÀN:
document.querySelector("#result").innerHTML = q;
```

Đổi sang:

```javascript
const result = document.querySelector("#result");
result.textContent = q;
```

Các sinks cần đặc biệt review: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, API nhận HTML string, custom renderers, framework raw-HTML escape hatches.

Các APIs thường phù hợp với text: `textContent`, `createTextNode`, `createElement` với tag cố định, ordinary framework text interpolation.

**Không suy mọi `setAttribute` là an toàn:** `href`/`src`/`style`/`on...`/`srcdoc` có parser/semantics riêng. Tên thuộc tính phải do code sở hữu, không nhận arbitrary key từ request.

## 22. DOM reflection từ `location.hash` và `postMessage`

URL fragment (`#...`) thông thường không gửi lên server; chỉ grep backend `req.query` sẽ bỏ lỡ path này:

```javascript
const fragment = location.hash.slice(1);
document.querySelector("#preview").innerHTML = fragment;
```

Một message event:

```javascript
window.addEventListener("message", event => {
  const value = event.data;
  document.querySelector("#output").innerHTML = value;
});
```

Cần **hai lớp kiểm soát**:

1. Verify `event.origin`/source và schema/type/range của message.
2. Render dùng safe DOM API/encoder theo sink.

Origin được phép không chứng minh nội dung không do user cuối điều khiển. **Nguồn gửi hợp lệ không làm raw markup an toàn**.

## 23. Django templates: autoescape, `safe` và `mark_safe`

Django template HTML text thường autoescape:

```django
<h2>Kết quả cho {{ query }}</h2>
```

Nhưng:

```django
{# KHÔNG NÊN với dữ liệu request #}
<h2>{{ query|safe }}</h2>
```

Hoặc:

```python
from django.utils.safestring import mark_safe
html = mark_safe(request.GET.get("q", ""))
```

`safe`/`mark_safe` đánh dấu raw HTML, không sanitize.

Cách thường phù hợp:

```python
from django.shortcuts import render

def search(request):
    query = request.GET.get("q", "")
    return render(request, "search.html", {"query": query})
```

Template:

```django
<h2>Kết quả cho {{ query }}</h2>
```

Tại `href`/redirect/SQL query/permission checks, cần **các chính sách khác**. HTML autoescaping không thay AuthZ hoặc SQL bind values.

## 24. Flask/Jinja2: template data khác template source

Với trusted template file:

```python
from flask import Flask, request, render_template

app = Flask(__name__)

@app.get("/search")
def search():
    q = request.args.get("q", "")
    return render_template("search.html", query=q)
```

Template HTML có autoescape:

```jinja2
<h2>Kết quả cho {{ query }}</h2>
```

Rủi ro khi tạo **template source** từ raw input:

```python
from flask import render_template_string, request

@app.get("/unsafe")
def unsafe():
    q = request.args.get("q", "")
    return render_template_string("<h2>" + q + "</h2>")
```

Tại đây `q` không chỉ là HTML output mà có thể bị interpreter Jinja xử lý như cú pháp template. Hãy review nguồn template, `|safe`, `Markup(raw)`, autoescape, các helper/function capabilities và sandbox khi user-authored templates được hỗ trợ.

**Không phải mọi lần dùng `render_template_string` đều lỗi** nếu template source là constant do code tạo và input chỉ là parameters. Source-to-sink data flow mới quyết định.

## 25. Java/Spring: response writer và Thymeleaf `th:text`

Ví dụ Servlet writer:

```java
String q = request.getParameter("q");

// KHÔNG AN TOÀN: HTML source concatenation.
response.setContentType("text/html;charset=UTF-8");
response.getWriter().write("<h2>Search: " + q + "</h2>");
```

Với Spring MVC:

```java
@GetMapping("/search")
public String search(@RequestParam(defaultValue = "") String q,
                     Model model) {
    model.addAttribute("query", q);
    return "search";
}
```

Trong Thymeleaf template:

```html
<h2>Kết quả cho <span th:text="${query}"></span></h2>
```

`th:text` xuất escaped text; `th:utext` xuất markup unescaped. Xác minh template source là trusted và URL attributes/SQL còn có policy riêng.

**Spring validation và Thymeleaf autoescaping là hai lớp khác nhau**; nếu `q` dùng trong repository query vẫn cần prepared queries/typed API.

## 26. ASP.NET Core Razor: interpolation và `Html.Raw`

Razor thường encode string:

```cshtml
<h2>Kết quả cho @Model.SearchTerm</h2>
```

Escape hatch:

```cshtml
@* KHÔNG NÊN với raw query value *@
<h2>@Html.Raw(Model.SearchTerm)</h2>
```

`Html.Raw`/`IHtmlContent` là trusted markup pathways, không tự sanitize. Với rich HTML, cần policy/sanitizer được duy trì.

Không lưu HTML-encoded text vào DB rồi bypass Razor; có thể tạo double encoding/unsafe re-decoding ở renderer khác. Với inline JS/URL/CSS contexts cũng cần đúng syntax/policy, không coi “Razor đã encode” là bảo vệ đa ngữ cảnh.

## 27. Go: `html/template` khác `text/template`

Go `html/template` hỗ trợ contextual escaping cho HTML output:

```go
package render

import (
    "html/template"
    "io"
)

type SearchData struct {
    Query string
}

var tmpl = template.Must(
    template.New("search").Parse(
        "<h2>Results for {{.Query}}</h2>",
    ),
)

func RenderSearch(w io.Writer, q string) error {
    return tmpl.Execute(w, SearchData{Query: q})
}
```

`text/template` không có bảo đảm HTML contextual escaping tương ứng. Review đặc biệt:

```go
// KHÔNG NÊN nếu userSupplied là raw input.
trusted := template.HTML(userSupplied)
```

`template.HTML` là trusted marker, **không phải sanitizer**. URL destinations, AuthZ và file/export contexts vẫn cần business policy.

## 28. JSON nhúng trong HTML có hai lớp parser

Một số trang SSR tạo initial state:

```html
<script type="application/json" id="bootstrap">
  USER_JSON_DATA
</script>
```

Nối `JSON.stringify` trực tiếp vào HTML có thể không đủ vì **HTML parser nhận script end-tag** dù nội dung có `type="application/json"`.

Review:

1. Data ở JSON API riêng hay embedded HTML?
2. Serializer có contract bảo vệ **HTML-embedded JSON**?
3. Có xử lý `<` và script end-tag hazards không?
4. Có inline executable JS từ raw values không?
5. Initial state có secret/field ngoài quyền không?
6. Hydration có đưa value vào `innerHTML`/`v-html` không?
7. CSP có enforce và chỉ là defense-in-depth không?

**JSON encoding bảo vệ cú pháp JSON, không tự bảo vệ HTML parser hoặc JS source.**

## 29. URL reflection cần URL policy, không chỉ escaping

Một route:

```javascript
app.get("/go", (req, res) => {
  const next = String(req.query.next ?? "/");
  res.redirect(next);
});
```

có thể là open redirect hoặc destination-policy violation.

Một thiết kế chỉ cho phép routes cố định:

```javascript
const ALLOWED_NEXT = new Set([
  "/dashboard", "/profile", "/settings"
]);

app.get("/go", (req, res) => {
  const next = String(req.query.next ?? "/dashboard");
  if (!ALLOWED_NEXT.has(next)) {
    return res.status(400).json({ code: "INVALID_DESTINATION" });
  }
  res.redirect(302, next);
});
```

Nếu cần URLs ngoài, parse và kiểm scheme/host/port/credentials/redirects theo policy. Server-side fetch còn cần SSRF controls ở DNS/IP/network layer. **Một URL được parse đúng chưa hẳn là đích được phép.**

## 30. HTTP header reflection và CRLF

Tên file/redirect/custom header có thể phản chiếu input. Những nguy cơ:

- Quotes và backslashes trong `Content-Disposition` không đúng grammar.
- CR/LF nếu API không tự reject có thể tạo header injection.
- Unicode filenames cần standards-compatible encoding.
- Filename/path có ký tự cấm hoặc PII.
- Proxy/cache diễn giải header khác với ứng dụng.

Sử dụng framework header helpers đã được duy trì, tên header cố định, validate value theo header contract, safe filename fallback và tests với controls/quotes/Unicode.

**Header injection, open redirect và reflected XSS là ba lỗi khác nhau** dù tất cả có thể bắt đầu từ dữ liệu request được phản chiếu.

## 31. Cách bắt đầu code review: tìm sink trước, rồi lần ngược source

Một quy trình hiệu quả khi codebase lớn là **sink-first triage**:

1. Liệt kê APIs có thể diễn giải input thành markup/lệnh/truy vấn.
2. Tìm nơi các APIs được gọi trực tiếp hoặc qua wrapper.
3. Với mỗi callsite, truy ngược arguments qua helper/service/state tới source.
4. Xác minh transformations và guards ở **mọi nhánh điều khiển**.
5. Đánh dấu các đường từ user-controlled source tới sink nguy hiểm mà không có control phù hợp.
6. Kiểm tra runtime context qua test nhỏ có kiểm soát.
7. Ghi bằng chứng/độ tin cậy, ưu tiên theo reachability và impact.
8. Thêm regression test và sửa tại boundary phù hợp.

Đừng chỉ search chuỗi `"req.query"` rồi bỏ qua service/helper nhận `param` đã được truyền qua nhiều lớp. Taint analysis hoặc call graph có thể giúp nối quan hệ này.

### Sơ đồ triage

```mermaid
flowchart TD
  A[Identify source and sink catalog] --> B[Search high-risk sinks]
  B --> C[Inspect argument construction]
  C --> D[Trace source through call graph]
  D --> E{Trusted provenance and correct guard?}
  E -->|Yes| F[Record safe justification]
  E -->|Unknown| G[Targeted test / investigate]
  E -->|No| H[Confirm context and reachability]
  H --> I[Finding + minimal repro]
  G --> H
  I --> J[Fix + regression test]
```

## 32. Code search: truy vấn có mục tiêu, không chỉ grep “XSS”

Các chuỗi gợi ý nên search theo ngôn ngữ/framework:

| Ngôn ngữ / stack | Source/sink candidates |
| --- | --- |
| Node/Express | `req.query`, `req.params`, `req.body`, `res.send`, `res.redirect` |
| JS/TS DOM | `location.search`, `location.hash`, `postMessage`, `innerHTML` |
| React | `dangerouslySetInnerHTML`, dynamic JSX props, URL destinations |
| Vue | `v-html`, dynamic `:href`, component/templates |
| Angular | `bypassSecurityTrust*`, direct DOM, `[innerHTML]` |
| Django | `request.GET`, `request.POST`, `|safe`, `mark_safe` |
| Flask/Jinja | `request.args`, `request.values`, `render_template_string`, `Markup` |
| Java/Spring | `getParameter`, `@RequestParam`, `getWriter`, `th:utext` |
| .NET | `Request.Query`, `Request.Form`, `Html.Raw`, `Content` |
| Go | `r.URL.Query`, `FormValue`, `template.HTML`, `fmt.Fprintf(w, ...)` |
| Cross-stack | `eval`, `exec`, raw SQL builders, shell APIs, dynamic template compiler |

Ví dụ lệnh tìm **ứng viên** bằng ripgrep (chạy ở root source code khi có quyền):

```bash
rg -n 'innerHTML|outerHTML|insertAdjacentHTML|document\.write' src/
rg -n 'dangerouslySetInnerHTML|v-html|bypassSecurityTrust' src/
rg -n 'Html\.Raw|mark_safe|render_template_string|template\.HTML' src/
rg -n 'req\.(query|params|body)|request\.(GET|POST|args)' src/
rg -n 'res\.(send|redirect)|getWriter|fmt\.Fprintf' src/
```

**Không áp lệnh y nguyên nếu cấu trúc repo khác**; đây là chiến lược tìm candidates, không phải bằng chứng lỗ hổng. Từ kết quả phải đọc function body, aliases, routes, templates, configuration và call chain.

## 33. Search theo source: tìm chỗ input ra khỏi handler

Trong codebase service-oriented, source có thể bị đổi tên:

```typescript
function routeHandler(req, res) {
  const value = String(req.query.q ?? "");
  return reportService.preview(value).then(html => {
    res.type("html").send(html);
  });
}
```

Giả sử `preview` tạo raw HTML:

```typescript
async function preview(value: string) {
  return "<div>" + value + "</div>";
}
```

Source và sink nằm hai file. Một search chỉ tìm `req.query` chưa phát hiện sink, còn search `res.send` có thể trông như nhận biến tên `html` “đáng tin”.

Reviewer cần:

1. Follow call đến `reportService.preview`.
2. Xem return value/sanitization policy.
3. Xác minh `html` được build từ data hay trusted fragment.
4. Review exceptions/alternate code paths.
5. Nếu cần, dùng static taint engine cho interprocedural flows.

**Tên biến `html`, `safe`, `sanitized` không phải chứng nhận an toàn.**

## 34. Search theo sink: phân biệt trực tiếp, wrapper và virtual dispatch

Một sink có thể ẩn trong helper:

```javascript
function renderHtml(res, fragment) {
  res.type("html").send("<main>" + fragment + "</main>");
}
```

Hàng trăm handlers gọi `renderHtml`, trong đó có một handler truyền query value. Chỉ tìm `res.send(req.query.q)` sẽ bỏ sót.

Cách xử lý:

- Tạo danh mục wrapper sinks: `renderHtml`, `setContent`, `unsafeMarkup`, `htmlResponse`.
- Tìm mọi callers của wrapper.
- Phân biệt trusted/static HTML fragment với user data.
- Kiểm tra generic helpers vô tình nhận both data và markup cùng type `string`.
- Dùng type system: `PlainText` và `TrustedHtml` tách biệt khi kiến trúc cho phép.
- Xác định policy tạo trusted HTML, tránh “cast raw string cho qua”.
- Xem implicit conversions và custom serializers.

**Bản chất của wrapper không làm sink biến mất; nó chỉ thay nơi reviewer phải theo dõi**.

## 35. Static analysis: source/sink/sanitizer model

Một công cụ taint analysis thường cần mô hình:

```text
Sources:
  HTTP query/body/headers/cookies
  browser URL/hash/message
  external service/storage values

Propagators:
  assignments, String(...), concat, return, map, JSON parse,
  service calls, state, DB readback

Sinks:
  HTML/JS source, raw DOM HTML
  SQL concat, shell string, template compiler
  LDAP/XPath expression, URL/header, log/CSV/AI tool

Guards/sanitizers:
  context-specific encoders
  parameter binding, typed APIs
  allowlist identifiers/options
  trusted source markers with reviewed creation policy
```

Một engine cần biết **helper nào là encoder cho context nào**. Không có một `sanitize(anyString)` đáng tin cho mọi sink.

### Control-flow matters

```javascript
if (isTrustedHtml(html)) {
  output.innerHTML = html;
} else {
  output.textContent = html;
}
```

Reviewer phải xác minh `isTrustedHtml` thực sự có thể đánh giá provenance/approved policy, chứ không chỉ kiểm `typeof html === "string"`. Nếu guard chỉ là một boolean do user kiểm soát, nó không chặn taint.

## 36. Semgrep: rule candidate cho raw HTML sink

Một rule YAML có thể tìm callsite dùng `innerHTML` trong JavaScript/TypeScript. Ví dụ **candidate rule**, không suy ra mọi match đều là XSS:

```yaml
rules:
  - id: review-raw-inner-html
    message: "Review HTML source and untrusted data flow at innerHTML."
    languages:
      - javascript
      - typescript
    severity: WARNING
    patterns:
      - pattern: $ELEMENT.innerHTML = $VALUE
```

Nó có thể match cả HTML constant hợp lệ và không bắt các aliases/wrappers khác. Dùng kết quả để **triage thủ công**:

- Value `$VALUE` là request-derived hay static?
- Có sanitizer đúng policy cho rich content?
- HTML text có thể thay bằng `textContent` không?
- Có data flow qua JSON/DB/helper/async?
- Có CSP/Trusted Types constraints nhưng không thay fix không?

Một scan không có findings **không chứng minh không có reflection**. Rule phải được test với positive/negative fixtures và mở rộng cho framework sinks khác khi cần.

## 37. CodeQL: phân tích đường dữ liệu và hiển thị trace

CodeQL có thể biểu diễn queries theo kiểu **taint tracking** dựa trên language libraries và frameworks. Cách triển khai phụ thuộc phiên bản pack/API; không nên copy một đoạn query dựa trên API cũ rồi cho rằng dùng được.

Một workflow phù hợp:

1. Tạo CodeQL database/scan trong CI của repo được phép.
2. Chọn query packs có nguồn gốc đáng tin và version pinning.
3. Bật analyzers/queries liên quan XSS, injection và unsafe output.
4. Xem data-flow path **source→sink** thay vì chỉ title/severity.
5. Nếu có custom framework/wrapper, model additional sources/sinks.
6. Xác định các transformations/sanitizers theo **context**, không blanket-disable taint.
7. Reproduce selected high-confidence paths trong test.
8. Triaging false positives và điều chỉnh query theo evidence.
9. Thêm query/fixture regression khi xuất hiện sink mới.
10. Không đưa secrets/user data vào analyzer artifacts.

**CodeQL là công cụ hỗ trợ reasoning về data flow**. Nó không tự biết mọi runtime guard, deployment policy hay các path qua database và browser nếu chúng không được mô hình hóa.

## 38. TypeScript: branded types giúp phân biệt plain text và trusted HTML

Một hướng kiến trúc là tránh API nhận mọi thứ dưới dạng `string`.

```typescript
type TrustedHtml = string & {
  readonly __trustedHtmlBrand: unique symbol;
};

function renderPlainText(node: Element, value: string): void {
  node.textContent = value;
}

// Chỉ module sanitizer/markup builder đã review
// mới được tạo TrustedHtml.
function renderApprovedHtml(
  node: Element,
  fragment: TrustedHtml
): void {
  node.innerHTML = fragment;
}
```

**Không coi branded type là security boundary runtime**. TypeScript types bị xóa khi chạy và có thể bị bypass bằng type assertions. Nó hữu ích cho code review/API design khi:

- Construction của `TrustedHtml` được giới hạn.
- Runtime sanitizer/approved builder có tests.
- Không export hàm cast raw strings trực tiếp.
- Không có alternative raw HTML helper vượt policy.
- Taint của JSON/DB không tự biến thành trusted brand.

Nếu product không cần rich HTML, **loại bỏ raw-HTML API** và dùng text binding là cách đơn giản hơn.

## 39. Search form validation: value bị từ chối vẫn có thể bị phản chiếu

Form thường hiển thị lại input sau lỗi:

```text
POST /signup
  → validate email/username
  → render form with previous fields
```

Điểm cần review:

- HTML text/attribute encoding ở error page.
- `value="..."` có quoted attribute và escaping?
- Fields nhạy cảm (password, OTP, token) có bị echo không?
- Error messages có chứa raw invalid value không?
- Server/framework đã normalize input trước trả về chưa?
- Có một “safe” HTML helper được dùng ở form component không?
- Cùng dữ liệu vào confirmation email/admin notification không?
- Response cache có vô tình chia sẻ form data giữa users không?

**Validation rejected** không có nghĩa input đã biến mất; chính đường “hiển thị lại để sửa” thường là reflective sink.

## 40. Reflection trong search, filter và sorting

Search UI thường phản chiếu:

- Search query vào heading.
- Filter labels/badges.
- Sort field trong URL hoặc breadcrumb.
- Current page title/description.
- Dynamic chart labels.
- “No results for ...” error text.

Những field này cũng có thể đi vào **database query**.

Tách hai ranh giới:

```text
raw query data
  → validate search grammar / length
  → SQL/NoSQL query via typed API
  → returned results (authz scoped)
  → render heading/results as text
```

Nếu `sort` quyết định SQL `ORDER BY`, parameter binding cho values chưa đủ để bind identifiers. Map input enum sang constants:

```javascript
const SORT_COLUMNS = new Map([
  ["newest", "created_at"],
  ["edited", "updated_at"]
]);

const rawSort = req.query.sort;
const key = typeof rawSort === "string" ? rawSort : "";
const sortColumn = SORT_COLUMNS.get(key) ?? "created_at";
// SQL identifier chỉ đến từ trusted constants;
// query values vẫn phải parameterized.
```

Dùng `Map` như ví dụ hoặc kiểm tra `Object.hasOwn` nếu sử dụng object để tránh lấy nhầm thuộc tính kế thừa/prototype; cần code rõ về key policy. Review cả output heading và DB sink, không chỉ một bên.

## 41. Reflection input tại SQL/NoSQL/API query sinks

Một giá trị không cần xuất ra HTML mới tạo injection.

Ví dụ SQL sai:

```javascript
// KHÔNG AN TOÀN:
const sql = "SELECT id FROM users WHERE name = '" + req.query.name + "'";
await db.unsafeQuery(sql);
```

Dùng bound parameters hoặc query-builder typed API:

```javascript
const sql = "SELECT id FROM users WHERE name = ?";
await db.execute(sql, [String(req.query.name ?? "")]);
```

Cú pháp placeholder phụ thuộc driver; ví dụ này **chỉ minh họa API binding**, cần dùng đúng DB adapter. Thêm tenant/permission filters server-side.

Với NoSQL, một raw object có thể chứa operator keys; schema validation phải định nghĩa field types/operators được cho phép. **Đừng biến toàn `req.body` thành query object** rồi cho rằng JSON parser đã làm sạch.

Tại code review, phân biệt:
- **Reflection into response:** data được trả ra browser.
- **Propagation into interpreter:** data được gửi vào SQL/NoSQL query.
- **Shared source:** một field có thể tham gia cả hai; cần review **hai sinks** độc lập.

## 42. Runtime reflection: Java, Python, .NET và dynamic dispatch

Trong một số tài liệu, “reflection input” có thể chỉ **đầu vào chi phối reflection API** thay vì “reflected user input”. Đây là mối quan tâm bổ sung, không trùng reflected XSS.

Ví dụ Python:

```python
def call_action(handler, action_name, payload):
    # KHÔNG NÊN nếu action_name do client tự chọn:
    operation = getattr(handler, action_name)
    return operation(payload)
```

Ví dụ Java:

```java
// CẦN REVIEW nếu className từ request:
Class<?> chosen = Class.forName(className);
Object instance = chosen.getDeclaredConstructor().newInstance();
```

Tương tự, `Activator.CreateInstance`/.NET reflection, JavaScript dynamic method lookup và plugin loaders có thể được input ảnh hưởng.

**Rủi ro:** Cho phép user lựa chọn chức năng/constructor/class ngoài danh sách nghiệp vụ, kể cả khi không có shell hoặc SQL injection. Không suy cứ gọi reflection API là unsafe; vấn đề là **source authority và target allowlist**.

### Dispatch an toàn hơn

```python
ALLOWED_ACTIONS = {
    "preview": lambda service, p: service.preview(p),
    "summary": lambda service, p: service.summary(p),
}

def call_action(service, action_name, payload):
    if action_name not in ALLOWED_ACTIONS:
        raise ValueError("Unsupported action")
    # Authorization cho action/resource vẫn phải chạy.
    return ALLOWED_ACTIONS[action_name](service, payload)
```

Action names là trusted constants. **Authorization vẫn bắt buộc**: được phép biết một action tồn tại không đồng nghĩa mọi user được gọi nó.

## 43. JavaScript object property lookup không phải authorization

Đoạn sau cho user chọn method:

```javascript
const handler = service[req.body.action];
await handler(req.body.payload);
```

Ngay cả khi property lookup không tạo code mới, attacker có thể ảnh hưởng **method dispatch**. Với dynamic object keys còn có các thuộc tính kế thừa/prototype-related cases tùy object.

Một thiết kế explicit:

```javascript
const ACTIONS = new Map([
  ["preview", async (principal, input) =>
    previewService.runAuthorized(principal, input)],
  ["summary", async (principal, input) =>
    summaryService.runAuthorized(principal, input)]
]);

const rawAction = req.body.action;
if (typeof rawAction !== "string" || !ACTIONS.has(rawAction)) {
  return res.status(422).json({ code: "INVALID_ACTION" });
}

const result = await ACTIONS.get(rawAction)(req.auth, req.body.payload);
return res.json({ result });
```

`runAuthorized` là interface của ứng dụng, phải kiểm principal/tenant/resource thật. Input payload vẫn cần validate type/length và bảo vệ ở các interpreter downstream. **Allowlist dispatch chỉ giới hạn tên action**, không tự giải quyết injection trong action.

## 44. Stored input có thể bị phản chiếu trong admin UI về sau

Một comment:

```text
POST /comments → DB → GET /admin/comments → HTML viewer
```

không phải reflected-XSS theo nghĩa hẹp nếu qua storage; nó là **stored XSS candidate**. Nhưng cách review **find reflection input** vẫn phải lần cùng data flow:

1. Source `req.body.comment`.
2. Schema/length validation.
3. DB column `comment`, không HTML-encode trước storage.
4. Service trả JSON hoặc template data.
5. Admin UI render bằng `innerHTML` hay text?
6. Có sanitizer/rich-text contract không?
7. Tenant/role AuthZ đủ để người xem truy cập record không?
8. Có email/report/log/CSV consumer thứ hai không?

**Một field “nội bộ” trong database có thể là untrusted data từ người dùng bên ngoài**, và quyền admin càng khiến stored XSS cần chú ý.

## 45. Client hydration có thể biến reflection an toàn thành lỗi

Một trang SSR có autoescape:

```html
<div id="preview" data-note="&lt;b&gt;Hello&lt;/b&gt;"></div>
```

Khi browser parse HTML, DOM attribute `data-note` trở thành text `<b>Hello</b>`. Nếu client:

```javascript
const preview = document.getElementById("preview");
const raw = preview.dataset.note;

// KHÔNG AN TOÀN: parse lại thành markup.
preview.innerHTML = raw;
```

Thay:

```javascript
preview.textContent = raw;
```

Bất biến review: **Mỗi lần một chuỗi đi vào interpreter mới, đánh giá lại sink**. HTML encoding ở SSR không gắn nhãn “safe HTML” vĩnh viễn cho dữ liệu.

Tương tự với JSON→DOM, DB→email, log→HTML viewer, Markdown→HTML và CSV→spreadsheet.

## 46. Log, CSV, Markdown và AI cũng là nơi dữ liệu bị phản chiếu

Một input có thể không đi vào HTML response ngay, nhưng xuất hiện ở:

- Log message hoặc exception.
- Security audit metadata.
- Alert/ticket do SIEM tạo.
- CSV/XLSX export.
- Markdown comment được render thành HTML.
- HTML email.
- AI prompt context hoặc incident summarizer.
- Tool execution plan/job description.

Từng nơi có interpreter riêng:

| Nơi dùng lại | An toàn khi | Rủi ro khi |
| --- | --- | --- |
| Log | Structured serialization, field allowlist, redaction | Raw CRLF làm giả bản ghi, lộ token |
| CSV | CSV writer + spreadsheet formula policy | Cell text thành công thức |
| Markdown | Parser + sanitization, URL policy | Raw HTML hoặc unsafe links |
| HTML email | Template autoescape, URL policy | Markup/URL injection |
| AI context | Document là untrusted data | Text được xem thành instructions có quyền |
| SQL report | Prepared queries/typed API | Raw text thành query fragment |
| Shell replay | Fixed executable/argv | Log field thành shell source |

**Review một field tới cuối các nơi nó được tái sử dụng**, không chỉ nơi đầu tiên nó được ghi vào DB/API. Nếu một response được cho là an toàn nhưng một log viewer dùng `innerHTML`, vẫn có stored/second-order injection.

## 47. Bảo vệ theo từng HTML output context

Không có một `escapeUserInput` chung đủ cho mọi sink.

| Output context | Cơ chế ưu tiên | Không được suy rằng |
| --- | --- | --- |
| HTML text | Framework autoescape, `textContent` | HTML entity encoder bảo vệ JS |
| Quoted HTML attribute text | Attribute binding/encoder | Cho phép user chọn attribute name |
| URL attribute | Attribute handling + URL policy | HTML encoding cho phép mọi scheme |
| Inline event handler | Không ghép untrusted input vào source | Escaped quotes khiến JS source an toàn |
| `<script>` source | Tránh inline source; contextual serializer nếu cần | `JSON.stringify` là đủ cho HTML |
| CSS style | Fixed property + typed value validation | `CSS.escape` sanitize stylesheet |
| `srcdoc` | Coi như HTML document riêng, sandbox/policy | Chỉ escape dấu nháy là đủ |
| HTML comment | Không chèn raw untrusted text | Comment không có parser edge cases |
| Raw rich HTML | Sanitizer có allowlist, trust/provenance | Regex loại `script` là sanitizer |

### Chọn cách sửa theo nhu cầu

**Nếu chỉ hiển thị văn bản:** Chuyển sang safe text sink.

**Nếu sản phẩm cần rich formatting:** Dùng HTML parser/sanitizer được duy trì, tag/attribute/URL allowlist, test browsers và nguồn markup rõ ràng.

**Nếu value là một URL:** Parse và kiểm policy trước khi bind attribute.

**Nếu value là JavaScript/SQL/template source:** Cố gắng **loại bỏ việc build source**, thay bằng data binding/typed API.

### Không double-encode tùy tiện

Dữ liệu text nên được lưu theo ý nghĩa gốc trong DB và encode khi xuất. Pre-encoding rồi autoescape lần hai có thể hiển thị `&lt;` thay vì dấu `<`; về sau một ai đó có thể decode rồi parse lại, tạo lỗi thứ cấp.

## 48. Các false positives khi review reflected input

Một số kết quả search trông đáng ngờ nhưng có thể an toàn:

1. `res.json({q})` với content type JSON, không có unsafe downstream sink.
2. React `<h2>{q}</h2>` render text.
3. Django template autoescape bình thường, không có `safe`.
4. `innerHTML` chỉ nhận constant markup do developer sở hữu.
5. HTML fragment đến từ sanitizer được duy trì, với policy đã được kiểm chứng.
6. Query `q` được bind làm SQL parameter, không điều khiển cấu trúc query.
7. Dynamic method dispatch lấy tên từ enum server-owned và có AuthZ.
8. Log structured serializer encode control characters, không ghi secrets và viewer safe.
9. Request field bị reject trước khi đến sink, đường lỗi cũng không phản chiếu nguy hiểm.
10. Một taint path chỉ tồn tại trong dead/test code không reachable trên deployment.

**Không dùng “có encoder” như cách dismiss nhanh.** Cần xác minh encoder áp cho **đúng context**, không bị bypass hoặc reparse, và route thực sự dùng code path đó.

### Những kết quả không rõ

Nếu không biết template autoescape bật hay không, đừng kết luận `SAFE` hay `VULNERABLE` tùy cảm giác. Ghi **NEEDS VERIFICATION**, chỉ ra config/test cần kiểm.

## 49. Xếp mức độ ưu tiên của finding

Một phương pháp triage có thể dùng các tiêu chí:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Reachability | Attacker thực sự có thể kiểm soát field và gọi route? |
| Execution context | HTML text, JS, CSS, URL, SQL hay tool authority? |
| Authentication | Public, logged-in user, privileged operator? |
| Victim scope | Chỉ attacker thấy hay user/admin khác có thể thấy? |
| Defense effectiveness | Correct contextual encoding, CSP, sanitizer, AuthZ? |
| Data scope | Có PII/secrets/tenant data ở response? |
| Side effects | Chỉ DOM structure hay command/database mutation? |
| Exploit prerequisites | Có cần role/quyền hoặc một bước user interaction? |
| Reproducibility | Kết quả được test trong môi trường phù hợp? |
| Uncertainty | Dynamic feature flags, browser policy, build version? |

Một value “reflected” nhưng được xử lý như text thường không phải security finding. Một raw DOM sink reachable từ untrusted query có thể là security issue; mức độ nghiêm trọng phụ thuộc victim scope, khả năng kích hoạt và mitigation thực tế.

**Không gắn nhãn Critical chỉ vì thấy `innerHTML`**, và không xem CSP là lý do duy nhất bỏ qua root cause.

## 50. Viết báo cáo code-review finding có thể kiểm chứng

Một báo cáo tốt nên có:

```text
Finding ID: INPUT-REFLECT-007
Title: Untrusted search term enters raw HTML response

Source:
  GET /search?q=...
  req.query.q at route handler

Propagation:
  String() → concatenate HTML fragment → res.send()

Sink:
  HTTP 200 text/html, HTML text region

Missing/ineffective control:
  No context-appropriate HTML escaping or safe template

Observed evidence:
  In isolated test, markup-like input creates a DOM element
  instead of being displayed literally as text

Impact statement:
  Reflected HTML injection/XSS candidate, depending on browser
  execution restrictions and triggering conditions

Recommended fix:
  Use autoescaped template or safe text DOM API.
  Add regression test for literal text and no new DOM nodes.

Verification:
  Test route + browser DOM + applicable response headers.
```

**Không đưa real user records, tokens hoặc bí mật hệ thống vào báo cáo.** Dùng dữ liệu giả và repro tối thiểu. Với quyền khác nhau, chỉ dùng accounts/tenants được ủy quyền để test.

## 51. Vitest/jsdom: chứng minh reflected text không tạo node

Một unit test cho safe DOM sink:

```javascript
// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

function renderSearchTerm(container, query) {
  const heading = document.createElement("h2");
  heading.textContent = "Kết quả cho " + query;
  container.replaceChildren(heading);
}

describe("reflected query as text", () => {
  it("giữ HTML-like input là literal text", () => {
    const root = document.createElement("div");
    const query = '<span id="unexpected-node">demo</span>';

    renderSearchTerm(root, query);

    expect(root.textContent).toBe("Kết quả cho " + query);
    expect(root.querySelector("#unexpected-node")).toBeNull();
  });

  it("giữ dấu &, quotes và Unicode", () => {
    const root = document.createElement("div");
    const query = 'Tom & Jerry "bạn" 😀';

    renderSearchTerm(root, query);
    expect(root.textContent).toBe("Kết quả cho " + query);
  });

  it("entity-like text không bị diễn giải thành markup", () => {
    const root = document.createElement("div");
    const query = "&lt;strong&gt;hello&lt;/strong&gt;";

    renderSearchTerm(root, query);
    expect(root.textContent).toBe("Kết quả cho " + query);
    expect(root.querySelector("strong")).toBeNull();
  });
});
```

Test này minh họa **textContent**. Nó không kiểm backend HTML template, CSP hoặc browser integration. Một E2E test với route thật vẫn cần nếu sản phẩm kết hợp SSR/hydration.

## 52. Supertest: route error không echo raw query trong response

Một test Node/Express dùng body JSON được phép:

```javascript
import express from "express";
import request from "supertest";
import { describe, expect, it } from "vitest";

function makeApp() {
  const app = express();

  app.get("/reports", (req, res) => {
    const allowed = new Set(["created_at", "updated_at"]);
    const sort = req.query.sort;

    if (typeof sort !== "string" || !allowed.has(sort)) {
      return res.status(422).json({
        code: "INVALID_SORT",
        field: "sort"
      });
    }

    res.json({ sort });
  });

  return app;
}

describe("safe validation reflection", () => {
  it("không trả raw invalid value", async () => {
    const app = makeApp();
    const input = '<span id="user-markup">demo</span>';

    const response = await request(app)
      .get("/reports")
      .query({ sort: input });

    expect(response.status).toBe(422);
    expect(response.body.code).toBe("INVALID_SORT");
    expect(JSON.stringify(response.body)).not.toContain(input);
    expect(response.headers["content-type"])
      .toMatch(/application\/json/);
  });

  it("đúng values được trả trong JSON", async () => {
    const response = await request(makeApp())
      .get("/reports")
      .query({ sort: "created_at" });

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ sort: "created_at" });
  });
});
```

**Không echo raw value là một lựa chọn API design**, không phải yêu cầu mọi JSON endpoint phải loại input trong mọi trường hợp. Nếu app cần echo value, phải bảo vệ **downstream sink**. Test cần chạy trong middleware stack thật với error handling/caching đúng production.

## 53. Playwright E2E: server reflection và DOM behavior

Fixture test có route HTML hoặc frontend hiển thị query string:

```javascript
import { test, expect } from "@playwright/test";

test("search term remains text in UI", async ({ page }) => {
  const input = '<em id="user-markup">demo</em>';

  await page.goto(
    "/search?q=" + encodeURIComponent(input)
  );

  const heading = page.locator(
    "[data-testid='search-heading']"
  );

  await expect(heading).toContainText(input);
  await expect(page.locator("#user-markup"))
    .toHaveCount(0);
});
```

**E2E ưu tiên quan sát DOM structure**, không chỉ xem response chứa chuỗi hay “không có alert popup”.

Bổ sung khi phù hợp:

- SSR initial HTML và sau hydration.
- Error route, redirect, deep link/hash.
- Modal, notification, search badge, admin page.
- Thay query qua client-side navigation không full page load.
- Browser variants và CSP/Trusted Types policy.
- Console/CSP violations được phân loại theo source.
- Data đã lưu từ user A và được xem bởi authorized user B.

Tất cả fixtures phải dùng accounts/tài nguyên giả, không gửi payload tới site ngoài phạm vi.

## 54. Django test client: HTML autoescape và response body

Ví dụ giả định route `search` trong `urls.py` trả template `search.html` như mục 23.

```python
from django.test import TestCase
from django.urls import reverse

class SearchEscapingTests(TestCase):
    def test_markup_like_input_is_escaped(self):
        raw = '<span id="unsafe-node">demo</span>'
        response = self.client.get(
            reverse("search"), {"q": raw}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "&lt;span")
        self.assertNotContains(response, '<span id="unsafe-node">')

    def test_ampersand_is_encoded(self):
        response = self.client.get(
            reverse("search"), {"q": "A & B"}
        )

        self.assertContains(response, "A &amp; B")
```

Các assertions trên kiểm server HTML output string; **không thay browser DOM test** nếu client JavaScript còn xử lý response. `search` route/URL name/template phải tồn tại trong dự án test.

Nếu template được render trong HTML attribute, kết luận phải dựa trên parser/attribute structure, không chỉ tìm `&lt;`.

## 55. Property-based testing: giữ ranh giới DOM cho nhiều strings

Một property phù hợp khi UI chỉ hiển thị text:

```javascript
// @vitest-environment jsdom
import { it, expect } from "vitest";
import fc from "fast-check";

const samples = [
  "a", "<", ">", "&", '"', "'",
  "/", "=", " ", "\n", "é", "😀"
];

it("mọi input bounded được giữ như text", () => {
  const corpus = fc.array(
    fc.constantFrom(...samples), {
      minLength: 0,
      maxLength: 40
    }
  ).map(parts => parts.join(""));

  fc.assert(
    fc.property(corpus, value => {
      const root = document.createElement("div");
      renderSearchTerm(root, value);

      expect(root.textContent).toBe("Kết quả cho " + value);
      expect(root.querySelectorAll("*")).toHaveLength(1);
    }),
    { numRuns: 150 }
  );
});
```

Ví dụ này cần `renderSearchTerm` được import từ helper mục 51; assertions dựa vào việc helper tạo **một heading h2**, còn raw text không tạo node khác.

**Giới hạn fuzzing:** Chỉ dùng domain và example count có giới hạn; property test không thay quyền truy cập backend, template sanitizer hay HTTP header tests.

## 56. Python test: runtime reflection không được gọi method ngoài allowlist

Với `call_action` ở mục 42, có thể test dispatch bằng test double:

```python
import pytest

class FakeService:
    def __init__(self):
        self.calls = []

    def preview(self, value):
        self.calls.append(("preview", value))
        return {"preview": value}

    def summary(self, value):
        self.calls.append(("summary", value))
        return {"summary": value}

    def privileged_delete(self, value):
        self.calls.append(("privileged_delete", value))
        return {"deleted": True}

def test_allowlisted_action_invokes_only_approved_method():
    service = FakeService()
    result = call_action(service, "preview", {"id": "demo"})

    assert result == {"preview": {"id": "demo"}}
    assert service.calls == [("preview", {"id": "demo"})]

@pytest.mark.parametrize("action", [
    "privileged_delete", "__class__", "__dict__",
    "missing_method", "clear_all"
])
def test_unapproved_action_does_not_run(action):
    service = FakeService()

    with pytest.raises(ValueError):
        call_action(service, action, {"id": "demo"})

    assert service.calls == []
```

**Mẫu này chứng minh action-name allowlist**, chưa test AuthZ cho thao tác được phép. Nếu `preview` đọc dữ liệu thuộc tenant khác, phương thức vẫn phải kiểm tra authenticated principal/resource.

Đừng đưa arbitrary `getattr`/`Class.forName` source vào security-critical path chỉ vì client-side dropdown chỉ có hai lựa chọn: client có thể gửi request tùy ý.

## 57. Redirect và response headers: test chính sách, không chỉ chuỗi

Với `/go` dùng allowlist ở mục 29, các trường hợp nên test:

| Input `next` | Kỳ vọng theo policy mẫu |
| --- | --- |
| `/dashboard` | 302 đến `/dashboard` |
| `/profile` | 302 đến `/profile` |
| `https://example.test` | 400 |
| `//example.test` | 400 |
| `javascript:...` | 400 |
| `/dashboard?extra=1` | 400 nếu không nằm trong allowlist |
| Percent-encoded path khác | Chấp nhận/từ chối theo parse contract, không tự double-decode |
| Chuỗi chứa CR/LF | Reject hoặc normalize theo header API policy, không tạo header thứ hai |
| Unicode/long input | Reject hoặc xử lý theo length/format policy |

Ví dụ Supertest:

```javascript
import request from "supertest";
import { expect, it } from "vitest";

it("rejects external destination", async () => {
  const response = await request(app)
    .get("/go")
    .query({ next: "https://example.test/" });

  expect(response.status).toBe(400);
  expect(response.headers.location).toBeUndefined();
});

it("redirects to approved route", async () => {
  const response = await request(app)
    .get("/go")
    .query({ next: "/dashboard" });

  expect(response.status).toBe(302);
  expect(response.headers.location).toBe("/dashboard");
});
```

`app` là Express app export từ route mẫu; trong dự án thực cần import app và middleware/routing phù hợp.

**Không coi một redirect ngoài allowlist là reflected XSS theo mặc định**; phân loại đúng open redirect/URL policy. Nếu scheme hỗ trợ script execution trong browser, cần đánh giá cụ thể platform/browser behavior và đường điều hướng.

## 58. Stored reflection: test cả quyền người xem và DOM sink

Một user tạo comment, sau đó admin đọc lại. Test cần hai lớp:

1. **Authorization:** Admin được quyền đọc record theo tenant/scope; user ngoài quyền không được đọc.
2. **Output:** Nội dung comment là text, không markup trừ khi tính năng rich HTML có sanitizer.

Một integration scenario:

```text
Given tenant-A user can create comment C
And comment body is literal "<em id='foreign-node'>demo</em>"
When authorized tenant-A moderator opens admin comment page
Then rendered text equals original input
And no DOM element id='foreign-node' exists
When tenant-B moderator requests comment C
Then access is denied or hidden per application policy
And tenant-B cannot infer protected content through preview/export
```

**Stored reflection là một chuỗi khác reflected XSS trực tiếp**, nhưng cùng phương pháp tìm source/sink. Code review cần nhìn cả DB field owner, serializer, HTML render và AuthZ.

### Kiểm tra output khác

- Email nội bộ thông báo comment mới.
- CSV export của moderators.
- Audit viewer.
- Search index preview.
- Slack/ticket integration nếu có.
- Mobile WebView.
- CMS/rich text preview.

Một fix ở một component không chứng minh mọi nơi hiển thị cùng field đã an toàn.

## 59. CSP và Trusted Types: lớp bổ sung, không thay sửa sink

**Content Security Policy (CSP)** có thể giới hạn nguồn script, inline script và cung cấp báo cáo vi phạm nếu được cấu hình phù hợp. **Trusted Types** trên browsers hỗ trợ có thể hạn chế việc truyền raw strings vào một số DOM injection sinks.

Reviewer phải biết:

- CSP `Report-Only` **không enforce**.
- CSP có `unsafe-inline` hoặc policy quá rộng giảm hiệu lực.
- CSP không sửa `innerHTML = untrusted` thành code review good practice.
- Trusted Types không tự sanitize: policy tạo trusted value phải được kiểm toán.
- Có browser support/feature differences và third-party libraries phải được xem xét.
- Escape hatches kiểu `trustedHTML(raw)` có thể triệt tiêu lợi ích của enforcement.
- Các loại injection khác như SQL/OS/LDAP/XPath không được CSP bảo vệ.

### Hướng review đúng

1. Đánh giá data flow và context.
2. Loại bỏ raw HTML/JS source khi có thể.
3. Nếu rich markup cần, dùng sanitizer/allowlist.
4. Bổ sung CSP/Trusted Types/sandbox phù hợp.
5. Test cả browsers/hydration/third-party integration.

**Defense-in-depth không thay root-cause fix**.

## 60. Quy trình review thực tế cho một pull request

Giả sử PR thay trang tìm kiếm, một reviewer có thể thực hiện:

1. **Xác định phạm vi:** Route/component/template mới, backend và frontend liên quan.
2. **Liệt kê sources:** `q`, `sort`, `next`, error messages, API results.
3. **Liệt kê sinks:** HTML text, `href`, redirect, SQL search, CSV export, log.
4. **Tìm raw escape hatches:** `innerHTML`, `dangerouslySetInnerHTML`, `Html.Raw`, `|safe`.
5. **Truy vết data flow:** Props, state, helpers, services, typed API, storage.
6. **Đọc config:** Template autoescape, serializers, CSP, trusted proxies, content types.
7. **Kiểm AuthN/AuthZ:** Ai thấy trang, có dữ liệu tenant khác không?
8. **Kiểm output context:** Text, attribute, JS, URL, CSS, HTML fragment?
9. **Kiểm sink API:** Parameter binding, argv, safe URL/HTML API.
10. **Chạy static findings với triage:** Không gắn lỗi từ một grep line đơn lẻ.
11. **Thiết kế minimal tests:** Reflected text, DOM structure, error path và redirects.
12. **Ghi kết luận:** Safe với lý do/needs verification/finding kèm repro.
13. **Sửa phù hợp:** Tại sink hoặc contract/trust boundary, không regex chữa triệu chứng.
14. **Theo dõi downstream consumers:** Admin/export/log/email/AI nếu field còn được dùng.
15. **Đảm bảo regression CI:** Test chạy tự động và reviewer khác hiểu invariant.

Một quy trình có thể mở rộng bằng taint analysis, code ownership và security review automation, nhưng **không được bỏ bước xác minh runtime context** khi kết luận một lỗ hổng cụ thể.

## 61. Case study: search query bị phản chiếu tại đường lỗi

### Thiết kế cũ

Một trang tìm kiếm có template autoescape cho kết quả bình thường, nhưng khi `sort` không hợp lệ backend tạo HTML error string bằng nối chuỗi.

```text
Request: GET /search?sort=<untrusted-text>
  ↓
Validation: sort not in allowlist
  ↓
Error path: res.send("<h2>Invalid: " + sort + "</h2>")
  ↓
HTML parser reads raw source
```

### Review phát hiện

- Query `sort` là source chưa tin cậy.
- Validation reject **không kết thúc data flow**.
- Sink nằm ở `res.send` với content type HTML.
- Không có contextual encoding.
- Code ở happy path lại an toàn, nên test chỉ xem kết quả bình thường không bắt lỗi.

### Sửa

Trả JSON typed error với field/reason code, hoặc render error template qua autoescape. Không echo raw `sort` khi không cần.

### Regression

- Query value trông giống HTML phải bị xử lý như data.
- Đường lỗi không tạo DOM node/attribute mới.
- HTTP status/error code đúng contract.
- Không log raw query hoặc PII.
- Route valid vẫn dùng query builder có allowlist sort field.

**Bài học:** Luồng phản chiếu có thể tồn tại chỉ trong nhánh lỗi, và input đã bị validation reject vẫn cần safe output.

## 62. Case study: response JSON an toàn, modal DOM không an toàn

### Thiết kế cũ

Backend trả:

```json
{
  "note": "<strong>Xin chào</strong>"
}
```

`application/json` là biểu diễn data hợp lệ. SPA sau khi fetch:

```javascript
const note = await fetch("/api/note/1").then(r => r.json());
modal.innerHTML = note.note;
```

### Review phát hiện

- Source thật là user note từ DB/API.
- JSON serialization không phải HTML sanitizer.
- `modal.innerHTML` là nơi browser parse HTML.
- Đây là **DOM-based, có thể là stored injection** nếu note đã được lưu.
- Một scanner chỉ xem backend response content type sẽ bỏ lỡ sink client.

### Sửa

```javascript
modal.textContent = note.note;
```

Nếu nghiệp vụ cần formatting, có rich HTML policy và sanitizer trước raw DOM insertion.

### Regression

- API fixture note có markup-like text.
- DOM modal hiển thị nguyên text.
- Không có unwanted nodes/attributes/handler side effects.
- Authorization vẫn được kiểm trên API theo resource/tenant.

**Bài học:** Tính an toàn của JSON response không được “chuyển tiếp” tự động sang DOM HTML parsing.

## 63. Case study: action name dùng runtime reflection

### Thiết kế cũ

Một API cho client gửi `action` và backend dùng `getattr(service, action)` hoặc `service[action]` để chọn method.

Dù response không có HTML, data từ request đang điều khiển **đường thực thi**. Đây không phải reflected XSS; đó là unsafe dynamic dispatch.

### Review phát hiện

- Source: raw `action` từ body.
- Transform: string coercion, không allowlist.
- Sink: dynamic method/class lookup.
- Preconditions: request có thể gọi route và target method tồn tại.
- Tác động phụ thuộc methods reachable và AuthZ.
- Một tên method bắt đầu bằng underscore/đặc biệt có thể khiến test khác expected.
- WAF/XSS filter không liên quan.

### Sửa

Sử dụng explicit action→handler map do code sở hữu, validate payload cho từng action và enforce AuthZ trong service. Không expose arbitrary method invocation trong API.

### Regression

Test approved actions gọi đúng handler, unapproved names bị từ chối, không có side effects; actions hợp lệ vẫn kiểm object-level permissions.

**Bài học:** Cần phân biệt **input reflection** (data được trả về) với **runtime reflection** (data quyết định chọn code).

## 64. Case study: SSR initial state bị HTML parser diễn giải sai

### Thiết kế cũ

Một server build HTML page bằng cách ghép JSON initial state trực tiếp vào script element. JSON đúng cú pháp, nhưng embedded HTML parser có quy tắc xử lý end-tag riêng.

### Review phát hiện

- Source: tên/ghi chú/metadata từ request hoặc DB.
- Transform: `JSON.stringify`.
- Sink: HTML source trong `<script>`.
- Thiếu contract contextual serialization cho HTML embedding.
- Client/hydration có thể bị ảnh hưởng ngay từ HTML parsing trước khi JSON.parse.
- CSP có thể giới hạn tác động nhưng không sửa sai cách tạo HTML.

### Sửa

Ưu tiên JSON API riêng. Nếu bắt buộc SSR hydration, dùng serializer/framework utility thiết kế cho HTML-embedded JSON và test browser parser behavior. Không tự ghép raw JSON vào `script` source bằng suy luận “JSON đã escape quotes”.

### Regression

- Dữ liệu chứa markup-like và script-closing-like sequences vẫn được giữ như data.
- DOM structure không bị thêm/bớt ngoài template.
- Initial JSON parse đúng, không lộ secrets/fields ngoài quyền.
- Cùng behavior khi server render và client hydrate.
- CSP/Trusted Types enforce đúng policy nếu đã bật.

**Bài học:** Một chuỗi có thể qua nhiều grammar liên tiếp; phải review **từng parser layer**, không chỉ serializer đầu tiên.

## 65. Ma trận review “Find reflection input” theo nguồn và ngữ cảnh

| Source | Sink | Test/review trọng tâm | Kết quả an toàn mong đợi |
| --- | --- | --- | --- |
| `req.query.q` | HTML text | Template autoescape? | Input hiển thị literal |
| `req.query.q` | `res.send` HTML concat | Có raw interpolation? | Chuyển sang template/text |
| `req.query.sort` | Error page | Validation reject có echo value? | Typed error, không raw markup |
| `req.params.slug` | Breadcrumb | HTML text/attribute encoding? | Không tạo tag/attribute mới |
| `req.body.comment` | JSON API | Type/content type đúng? | Data JSON, không bypass schema |
| JSON note từ API | `innerHTML` | Client reparse HTML? | Dùng `textContent` |
| Query từ URL | React JSX interpolation | Raw HTML escape hatch? | Text node |
| Query từ URL | React `dangerouslySetInnerHTML` | Sanitizer/provenance? | Không raw user HTML |
| Store/props | Vue `v-html` | Rich HTML policy? | Không chèn raw nếu chưa được duyệt |
| Query/state | Angular bypass trust APIs | Giá trị thật sự trusted? | Không bypass trên raw input |
| URL fragment | DOM `innerHTML` | Không đi server, có taint? | Safe DOM binding |
| `postMessage` data | DOM `innerHTML` | Origin, schema và sink? | Origin checked + text |
| Django form value | HTML quoted attribute | Autoescape và quotes? | Không đóng attribute sớm |
| Jinja value | `render_template_string` source | Có biến thành template grammar? | Template source constant |
| JSP/Servlet param | HTML writer | HTML text encoding? | Data không thành markup |
| Razor model string | `Html.Raw` | Source/sanitizer? | Không raw untrusted |
| Go template value | `template.HTML` | Trusted type tạo ở đâu? | Không cast raw user value |
| HTTP `next` | `Location` | URL allowlist, redirects? | Chỉ destination được phép |
| Filename from upload | `Content-Disposition` | Header syntax/CRLF/Unicode? | Safe header builder |
| Search `q` | SQL string builder | Bind values/identifier map? | Query shape cố định |
| JSON filters | NoSQL query object | Operator/type schema? | Không cho raw operator object |
| User action name | `getattr` / method dispatch | Approved action map + AuthZ? | Không gọi method ngoài danh sách |
| User template | Template compiler | Source/data boundary? | User text chỉ là data hoặc sandbox |
| Value from log | HTML log viewer | Output encoding? | Text không thành DOM |
| Value from log | CSV export | Formula interpretation policy? | Cell text |
| AI tool output | Automation tool | AuthZ và typed args? | Không tự thực thi chỉ thị |
| DB comment | Admin browser | Stored taint + ACL? | No XSS, no cross-tenant leak |
| Escaped `data-*` | `innerHTML` khi đọc lại | Decode/reparse? | Dùng text sink |
| Initial JSON state | `<script>` HTML source | HTML-embedded serializer? | HTML parser không bị đổi cấu trúc |
| CSS class/value | `style`/stylesheet | Property/value allowlist? | Không nhập raw CSS source |
| URL từ đối tác | Server-side fetch | Scheme/host/DNS/IP policy? | Không SSRF |
| Raw exception text | HTTP error response | Có stack/query/PII? | Minimal error contract |
| Raw header | Security audit | Source identity đáng tin? | Metadata do server cấp |
| Resource ID từ request | Lookup/AuthZ | Canonicalization đồng nhất? | Không đọc nhầm object |

**Ma trận này là danh mục hướng kiểm tra, không phải danh sách mọi callsite chắc chắn có bug.** Reviewer cần xác nhận reachability, source provenance, contract của sink và bằng chứng quan sát thực.

## 66. Checklist hoàn chỉnh khi review reflection input

### Xác định entry points và nguồn dữ liệu

- [ ] Đã ghi lại endpoint/method/field và caller được phép?
- [ ] Có query, path params, body, form, cookies, headers, filenames hoặc GraphQL variables?
- [ ] Có URL hash, `location.search`, `postMessage`, storage hoặc WebSocket/SSE sources ở frontend?
- [ ] Có dữ liệu do tenant/user khác nhập nhưng được đọc lại từ DB/API?
- [ ] Có external API/webhook/log/prompt/tool output chưa tin cậy?
- [ ] Có source nằm trong error handling, debug page hoặc audit viewer?
- [ ] Có xác minh `X-Forwarded-For`, tenant/actor/request IDs theo trusted context?
- [ ] Có đánh dấu khác biệt **direct reflection**, DOM-based và stored data flow?
- [ ] Có kiểm **runtime reflection/dynamic dispatch** khi request được dùng làm action/class/method name?

### Theo dấu qua transformations và codebase

- [ ] Đã vẽ source→transform→sink và chỉ rõ file/function/callsite?
- [ ] Đã tìm sinks bằng code search và review wrapper/helper?
- [ ] Đã theo aliases, assignments, return values, promises, callbacks và state?
- [ ] Có service boundary, queue/cache/DB hoặc JSON round-trip cần nối trace?
- [ ] Đã đọc đúng autoescape/template engine/config thay vì đoán?
- [ ] Mọi hàm tên `sanitize`/`escape` đã được kiểm actual behavior/context?
- [ ] Có decode/normalize/lowercase/reparse sau validation hoặc encoding không?
- [ ] Taint có bị coi là trusted chỉ vì vào DB hay được ký nguồn không?
- [ ] Static analysis có model framework-specific source/sinks và sanitizers không?
- [ ] Semgrep/CodeQL findings có được xác minh bằng path/reachability thực?
- [ ] Có path khác chỉ chạy ở error branch, feature flag hoặc admin route?
- [ ] Có downstream consumer render/export cùng field mà scan chưa bao phủ?

### Output contexts và bảo vệ interpreter

- [ ] HTML text dùng autoescaping, JSX/text binding hoặc `textContent`?
- [ ] Quoted attributes dùng safe binding, tên attribute cố định?
- [ ] Không ghép input vào event handlers, inline script hoặc dynamic template source?
- [ ] Không dùng `innerHTML`/`outerHTML`/`insertAdjacentHTML` cho raw user text?
- [ ] React `dangerouslySetInnerHTML`, Vue `v-html`, Angular bypass APIs đều có trust policy?
- [ ] Django `|safe`/`mark_safe`, Jinja `Markup`/`|safe`, Twig `|raw` đã được review?
- [ ] Razor `Html.Raw`, Thymeleaf `th:utext` và Go `template.HTML` có nguồn trusted?
- [ ] Nếu hỗ trợ rich HTML, sanitizer có parser, allowlist và URL restrictions?
- [ ] JSON nhúng trong HTML/`<script>` dùng serializer contextual phù hợp?
- [ ] `href`/`src`/`Location` có URL scheme/host/redirect policy?
- [ ] `Content-Disposition`/custom headers có field grammar và CRLF protection?
- [ ] CSS properties dùng typed values, không raw stylesheet from user?
- [ ] SQL/NoSQL có parameterized/typed APIs, dynamic identifiers/operators allowlist?
- [ ] Shell/process dùng fixed executable, argv, sandbox và allowlist options?
- [ ] LDAP DN/filter và XPath có encoder/binding đúng grammar?
- [ ] CSV/XLSX có formula policy ngoài delimiter quoting?
- [ ] Log viewer có structured logs và safe DOM rendering?
- [ ] LLM/tool workflow không lấy quyền từ raw text hoặc reflected instructions?
- [ ] Dynamic class/method lookup có action map và object-level authorization?
- [ ] CSP/Trusted Types là defense-in-depth, không thay fix ở raw sink?

### Bằng chứng, quyền, báo cáo và regression

- [ ] Có chứng minh user/attacker thực sự điều khiển source không?
- [ ] Có chứng minh source tới sink trên executable path không?
- [ ] Có kiểm AuthN/AuthZ và scope tenant/resource?
- [ ] Có phân biệt “data reflected” với “data interpreted as code/markup”?
- [ ] Có xác minh Content-Type, parser/DOM behavior và browser thực tế?
- [ ] Có test error responses, không chỉ happy path?
- [ ] Có test quotes, `<`, `>`, `&`, entities, Unicode và newlines?
- [ ] Có DOM test chứng minh không tạo node/attribute ngoài ý định?
- [ ] Có stored test user A tạo data, authorized user B xem và tenant C bị chặn?
- [ ] Có test URL redirects/header safety và external destinations?
- [ ] Có test dynamic dispatch unapproved names không gọi privileged method?
- [ ] Có test auth-aware SQL/NoSQL query và object-level permissions?
- [ ] Có code review finding với path, preconditions, expected/actual, impact rõ?
- [ ] False positives được ghi rationale thay vì bỏ qua?
- [ ] Những trường hợp thiếu config/runtime evidence được ghi `NEEDS VERIFICATION`?
- [ ] Reproducer dùng dữ liệu giả, không lộ secrets hay PII?
- [ ] Regression tests được chạy trong CI/test environment có quyền, không trên production ngoài phạm vi?
- [ ] Fix loại bỏ unsafe sink hoặc đặt policy đúng context, không regex blacklist?
- [ ] Có xem lại các places cùng field được dùng sau khi sửa?

## 67. Ghi nhớ

**Find reflection input** là một kỹ thuật code review dựa trên **nguồn gốc dữ liệu và nơi dữ liệu được sử dụng**, không chỉ tìm thấy một query parameter xuất hiện trong HTML hay một API trả lại giá trị.

Mười nguyên tắc cốt lõi:

1. **Tìm source thực:** HTTP query/body/headers, DOM URL/hash/messages, DB/external data.
2. **Theo đường taint:** Assignment, decode, normalize, helper, state, API, queue và storage **không tự xóa trust risk**.
3. **Tìm sink thật:** Response, DOM HTML, JavaScript/CSS/URL, SQL/NoSQL, shell, template, logs, CSV và tools.
4. **Phân loại đúng reflection:** Phản chiếu text là hành vi bình thường; XSS/injection chỉ xuất hiện khi data bị interpreter dùng như cú pháp ngoài ý định.
5. **Xác minh output context:** Autoescaping đúng context và safe APIs ưu tiên hơn regex blacklist.
6. **Đừng bỏ qua error paths:** Input bị reject vẫn có thể xuất hiện trong error page hoặc log viewer.
7. **Không tin storage hoặc serialization:** JSON/DB/HTML-encoded text có thể bị parse lại ở sink khác.
8. **Nhận biết runtime reflection riêng:** Dynamic class/method dispatch từ user input cần explicit allowlist và authorization.
9. **Dùng công cụ nhưng không bỏ reasoning:** Code search, Semgrep, CodeQL giúp tìm candidates; path/reachability và browser/sink tests mới củng cố kết luận.
10. **Sửa tận gốc và khóa hồi quy:** Chọn safe text binding, contextual encoding, sanitizer có policy, bound queries và typed APIs; test DOM, quyền và side effects.

**Bất biến quan trọng nhất:** **Dữ liệu từ request, browser, DB hoặc bất kỳ nguồn không tin cậy nào có thể được trả lại cho người dùng như dữ liệu, nhưng không được tự trở thành HTML/JS/CSS/SQL/shell/template syntax, tên phương thức có quyền hoặc chỉ thị công cụ. Mỗi lần dữ liệu vượt một ranh giới parser hay quyền, reviewer phải chứng minh giá trị vẫn được dùng đúng ngữ cảnh và đúng thẩm quyền.**










