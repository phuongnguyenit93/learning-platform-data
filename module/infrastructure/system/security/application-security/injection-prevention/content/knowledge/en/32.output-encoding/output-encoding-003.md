# JavaScript encoder: mã hóa dữ liệu đúng ngữ cảnh JavaScript và ranh giới HTML

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **JavaScript output encoding** là gì, khác với HTML escaping, JSON serialization, URL encoding, Unicode normalization và input validation.
2. Phân biệt ba nơi dễ nhầm: **chuỗi JavaScript trong file/script**, **mã JavaScript bên trong HTML `<script>`**, và **JavaScript xuất hiện trong HTML attribute/event handler**.
3. Hiểu vì sao `JSON.stringify` xử lý cú pháp JSON/JavaScript string nhưng **không đủ khi nhúng trực tiếp vào phần nội dung của HTML `<script>`** nếu không xử lý ranh giới parser HTML.
4. Áp dụng một **HTML-safe JSON serializer** cho trường hợp bất khả kháng phải truyền dữ liệu từ server vào inline `<script>`; hiểu vì sao escape ký tự `<` ngăn chuỗi đóng thẻ script.
5. Biết chọn cách an toàn hơn: **endpoint `application/json` + `fetch`**, `textContent`, `dataset`/`setAttribute` ở DOM APIs có kiểu, và event handler qua `addEventListener`.
6. Nhận diện các ngữ cảnh không thể cứu bằng một “JavaScript encoder” tổng quát: `eval`, `Function`, `setTimeout` dạng string, inline event attributes, `javascript:` URLs, dynamic module imports và template source.
7. Kiểm tra các ký tự đặc biệt: dấu nháy, dấu gạch chéo ngược, xuống dòng, control characters, `<`, `&`, dấu phân tách Unicode U+2028/U+2029 và các cách biểu diễn khác.
8. Phân tích nhiều parser liên tiếp **HTML → JavaScript → URL/DOM/SQL/template**, tránh giả định chuỗi đã được mã hóa một lần sẽ an toàn ở mọi sink.
9. Thiết kế unit/integration tests cho SSR, hydration/bootstrap data, CSP, encoding regressions và second-order injection.
10. Tách bạch **an toàn cú pháp** với **quyền dữ liệu**: output encoding không thay authentication, authorization, schema validation hay least privilege.

## 1. JavaScript encoder là gì?

Trong module phòng chống injection, **output encoding** là biến đổi biểu diễn của một giá trị **tại thời điểm nó đi vào một ngữ cảnh diễn giải cụ thể**, để trình phân tích cú pháp đích hiểu nó là **dữ liệu** thay vì dấu phân cách, toán tử hoặc mã thực thi.

Với JavaScript, bài toán thường gặp là server cần đưa một chuỗi do người dùng cung cấp vào mã nguồn JS:

```html
<script>
  const displayName = "DỮ_LIỆU_TỪ_SERVER";
</script>
```

Nếu giá trị được **nối trực tiếp vào source code**, ký tự `"`, `\`, dấu xuống dòng hoặc nội dung đặc biệt có thể thay đổi cấu trúc của literal. Khi source JS lại nằm bên trong HTML, có thêm **parser HTML** hoạt động **trước parser JavaScript**.

**JavaScript encoder** trong bài này là một hàm/chiến lược đưa dữ liệu vào **đúng một JS data literal** (thường qua JSON serialization), đồng thời xử lý **mọi parser bao quanh** theo vị trí xuất hiện.

Không có một encoder duy nhất đúng cho **mọi** nơi có JavaScript. Một output nằm trong:

- JavaScript string literal;
- JavaScript template literal;
- JavaScript object/JSON literal bên trong `<script>`;
- HTML attribute `onclick`;
- URL có scheme `javascript:`;
- Dynamic source được đưa vào `eval`;

... có các quy tắc rất khác nhau. Đặc biệt, **không nên cho dữ liệu không tin cậy trở thành source code**, dù nó đã đi qua một escape function.

## 2. Vì sao điều này liên quan đến injection?

Ví dụ một server-side template tạo script:

```html
<!-- KHÔNG AN TOÀN: server in raw displayName vào JS source. -->
<script>
  const displayName = "SERVER_INSERTS_RAW_NAME_HERE";
  renderProfile(displayName);
</script>
```

Có hai rủi ro:

1. **JavaScript string breakout**: dữ liệu được đưa vào dấu nháy mà không escape theo cú pháp JavaScript, làm thay đổi các tokens của source JS.
2. **HTML script element breakout**: kể cả giá trị đã được escape như JS string, HTML parser vẫn có thể nhận ra **thẻ đóng `</script>`** khi thấy raw text trong `<script>`, trước khi JavaScript engine kiểm tra chuỗi đó.

Ví dụ minh họa dữ liệu cần đối phó, không phải bài thực hành khai thác:

```text
Một tên hiển thị có:
- dấu nháy kép hoặc đơn;
- dấu \;
- xuống dòng;
- ký tự <;
- chuỗi văn bản giống thẻ đóng script;
- Unicode line separator.
```

Một cách viết code “đúng ngữ nghĩa dữ liệu” sẽ khiến tất cả các trường hợp trên **vẫn là cùng một chuỗi hiển thị**, không tạo thêm element, statement hoặc event handler.

**Tính an toàn gắn với sink**: dữ liệu sau khi nằm trong một JS string vẫn có thể gây DOM XSS nếu được chuyển tiếp đến `innerHTML`. Encoding đầu tiên không cấp quyền sử dụng tùy ý ở các sink sau.

## 3. Ba lớp parser cần phân biệt

```mermaid
flowchart LR
    A["Dữ liệu: tên, ghi chú, trạng thái"] --> B["Server serializer"]
    B --> C["HTML document"]
    C --> D["HTML parser: script/raw text"]
    D --> E["JavaScript parser: literal/expression"]
    E --> F["Runtime value (string/object)"]
    F --> G["DOM text, URL, HTML, query, log..."]
    G --> H["Encoder/policy đúng sink tiếp theo"]
```

Một số quy tắc:

| Đích | Parser chính | Chiến lược |
| --- | --- | --- |
| Phản hồi JSON riêng biệt | JSON parser phía client | Serializer JSON đúng, Content-Type phù hợp, không chèn JS source |
| Chuỗi trong **JS file/JS source** | JavaScript parser | Tạo **literal hoàn chỉnh** qua serializer hoặc không sinh source động |
| Data literal trong HTML `<script>` | **HTML parser rồi JS parser** | HTML-safe JS/JSON literal, tránh raw `<` trong script data |
| Data JSON trong `<script type="application/json">` | **HTML parser rồi JSON parser** | HTML-safe JSON serialization; đọc `textContent`, parse JSON |
| HTML text node | HTML parser | HTML text escaping hoặc `textContent` |
| HTML attribute | HTML attribute parser | HTML attribute encoding; ưu tiên DOM APIs |
| Inline event handler attribute | HTML parser → JS source | **Không đưa dữ liệu vào handler source**; dùng `addEventListener` |
| URL attribute | HTML + URL parser | URL parsing, allowed schemes/origins, HTML attribute encoding nếu render HTML |
| CSS property/style | CSS parser | CSS-specific property/value policy, không dùng JS encoder |
| `eval`/`Function` | JavaScript source compiler | **Không truyền input không tin cậy như code** |

**HTML encoding và JavaScript encoding không hoán đổi được.** `&quot;` là entity HTML, nhưng ở raw text `<script>` HTML parser **không giải mã character references như text/attribute bình thường**. Cùng một chuỗi có thể được diễn giải khác nhau nếu chuyển từ HTML text sang attribute hoặc script content.

## 4. JavaScript string literal: các ký tự cần biết

Một JS string literal có thể được viết bằng dấu nháy đơn hoặc kép:

```javascript
const a = "hello";
const b = 'hello';
```

Các ký tự đặc biệt có thể ảnh hưởng cú pháp:

| Ký tự/nhóm | Tại sao cần xử lý? |
| --- | --- |
| `"` | Có thể kết thúc literal nháy kép |
| `'` | Có thể kết thúc literal nháy đơn |
| `\` | Bắt đầu escape sequence hoặc thay ý nghĩa ký tự sau |
| `\n` và `\r` thực | Line terminators có thể phá literal viết trực tiếp |
| Control characters | Cần biểu diễn hợp lệ, tránh ambiguity |
| U+2028/U+2029 | Lịch sử khác biệt JSON và JavaScript source; có thể escape để tương thích rộng |
| `<` | Không tự đặc biệt trong JS string, nhưng **đặc biệt với HTML parser** trong `<script>` |
| `&` | Có ngữ nghĩa ở HTML attributes/text; thường escape bảo thủ cho inline script |
| `/` | Là dấu trong `</script>`; không cần escape riêng nếu đã escape `<` |
| `\uXXXX` | Cú pháp Unicode escape trong JS source; khác ký tự được mã hóa trong runtime string |

**Không chỉ thay `"` bằng `\"`**. Một encoder đúng phải xử lý dấu `\`, control characters, line breaks, literal boundaries và mọi tầng parser ngoài nó.

Các JS engines hiện đại và JSON có những quy định chung về nhiều literal forms, nhưng **đừng tự ghép một vài phép replace rồi tuyên bố đúng mọi cú pháp**. Dùng serializer có hợp đồng rõ ràng để tạo **literal hoàn chỉnh** là lựa chọn tốt hơn.

## 5. `JSON.stringify` giúp gì?

Trong JavaScript, `JSON.stringify` chuyển một giá trị hỗ trợ JSON thành **JSON text**:

```javascript
const name = 'An "Minh" \\ Team';
const serialized = JSON.stringify(name);

console.log(serialized);
// Một JSON string literal hợp lệ, có quote/backslash được escape.
```

Nếu bạn đang **xây một JavaScript expression từ data literal** trong một môi trường không có HTML parser bao quanh, JSON text cho nhiều kiểu JSON là một dạng literal có cú pháp phù hợp.

Ví dụ về mặt khái niệm:

```javascript
// safeStringLiteral là kết quả JSON.stringify(value) cho một string.
const source = "const name = " + safeStringLiteral + ";";
```

Tuy vậy, **đừng lấy `JSON.stringify` làm sanitizer HTML/JavaScript tổng quát**:

- Nó không được thiết kế riêng để tránh raw `</script>` làm HTML parser kết thúc một element.
- Nó không thay kiểm tra giá trị `href`/`src` hay URL scheme.
- Nó không xử lý `eval` nếu bạn truyền đầu ra như source code theo cách sai.
- Nó không thay HTML attribute encoding.
- Nó có thể gọi `toJSON` và truy cập properties của object; không nên serialize arbitrary objects có getters/side effects nếu chưa kiểm soát schema.
- `JSON.stringify(undefined)` có thể trả về `undefined` thay vì chuỗi JSON; với function/symbol hoặc cycles còn có các behaviors khác. Hãy bảo đảm input là **data-only DTO có schema**.

**Tóm lại:** JSON serialization giải quyết phần lớn cú pháp dữ liệu JSON; nhúng JSON text vào **HTML `<script>`** là **một bước khác** cần HTML-safe handling.

## 6. Bẫy quan trọng: HTML parser có thể kết thúc `<script>`

Giả sử server render:

```html
<script>
  window.__BOOTSTRAP__ = {"message":"DỮ_LIỆU_JSON_RAW"};
</script>
```

Dù phần giữa đã đi qua `JSON.stringify`, nếu serialized data chứa một **chuỗi văn bản bắt đầu giống thẻ đóng script**, HTML parser có thể kết thúc script element tại đó.

Đó là lý do **escape dấu nháy JS thôi chưa đủ**. HTML parser hoạt động **trước** JS parser và không quan tâm chuỗi ấy đang nằm trong double-quoted string của JavaScript.

Chiến lược phổ biến:

- Không để ký tự `<` của dữ liệu xuất hiện nguyên dạng trong nội dung HTML script element.
- Biểu diễn nó dưới dạng JS/JSON Unicode escape `\u003C`.
- Có thể xử lý thêm `>` và `&` theo chính sách bảo thủ để tránh những tương tác HTML/parser khác.
- Escape U+2028/U+2029 nếu cần compatibility với các môi trường có JSON/JS parsing behavior khác.
- Chỉ đưa **data JSON** vào script content, không chèn vào **identifier, expression fragment, callback hoặc raw code**.

Sau serialization, một runtime JS/JSON parser sẽ chuyển `"\u003C"` thành ký tự `<` trong giá trị string. **Dữ liệu được khôi phục đúng giá trị**, còn HTML parser không thấy dấu `<` raw để hiểu là tag delimiter.

## 7. HTML-safe JSON serialization trong JavaScript/Node.js

Ví dụ helper cho dữ liệu **có thể biểu diễn bằng JSON**:

```javascript
const ESCAPE_FOR_HTML_SCRIPT = Object.freeze({
  "<": "\\u003C",
  ">": "\\u003E",
  "&": "\\u0026",
  "\u2028": "\\u2028",
  "\u2029": "\\u2029",
});

function serializeJsonForHtmlScript(value) {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Giá trị không có biểu diễn JSON ở top-level");
  }

  return json.replace(
    /[<>&\u2028\u2029]/g,
    (ch) => ESCAPE_FOR_HTML_SCRIPT[ch]
  );
}
```

Dùng với một **DTO được server kiểm tra**:

```javascript
const bootstrap = {
  theme: validatedTheme,
  displayName: validatedDisplayName,
  unreadCount: validatedUnreadCount,
};

const safeLiteral = serializeJsonForHtmlScript(bootstrap);

// Server template chỉ đặt safeLiteral trong JS expression
// bên trong một <script> element do server sở hữu.
```

Ví dụ kết quả:

```javascript
window.__BOOTSTRAP__ = {
  "displayName": "\u003Csample\u003E",
  "theme": "dark",
  "unreadCount": 3
};
```

Đó là một **JSON/JS data expression**, không phải raw input. Giá trị string ở runtime vẫn là `<sample>`, nhưng khi parse HTML document, không có raw `<` xuất hiện trong **data fragment**.

**Những giả định bắt buộc:**

1. `value` là **JSON DTO/primitive data** đã được kiểm soát, không phải object có getters/`toJSON` độc hại.
2. Hàm **không** dành để đưa vào HTML attribute, CSS, URL hoặc event handler.
3. HTML template phải đặt kết quả ở **đúng vị trí data literal**, không lồng nó vào một string literal đã có dấu nháy.
4. Không thêm phép `htmlEscape` sau helper một cách tùy ý; double encoding hoặc entity text ở raw script có thể làm dữ liệu không parse được.
5. Không dùng kết quả của helper làm **mã nguồn được thực thi** ở `eval` hoặc `Function`.
6. Nếu có JSON values không biểu diễn chuẩn (nonfinite number, `BigInt`, cycle), phải định nghĩa contract thay vì hy vọng serializer tự sửa.
7. Cần có response-level CSP, caching/privacy/authorization thích hợp; helper không cấp quyền phát dữ liệu cho client.

### Vì sao escape cả `>` và `&`?

Escape `<` đã chặn điểm khởi phát thẻ HTML trong dữ liệu. Escape `>` và `&` thường là **biện pháp bảo thủ**, hữu ích để tránh một số dạng tương tác khi có HTML/parser changes, không nên xem chúng là điều kiện duy nhất. Escaping U+2028/U+2029 mang tính tương thích với cách các engine cũ xử lý line separators trong JS source.

**Đừng sửa helper để chỉ thay chuỗi chính xác `</script>`**. HTML parser có thể chấp nhận các biến thể chữ hoa/thường hoặc trạng thái tokenization khác; escape mọi `<` trong data đơn giản hơn và giảm phụ thuộc vào cách nhận dạng substring.

## 8. Dùng helper đúng cách trong server-rendered HTML

Ví dụ khái niệm một template HTML server-controlled:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"></head>
<body>
  <div id="app"></div>
  <script nonce="SERVER_GENERATED_NONCE">
    window.__BOOTSTRAP__ = SERVER_GENERATED_SAFE_JSON_LITERAL;
  </script>
  <script src="/assets/app.js" defer></script>
</body>
</html>
```

`SERVER_GENERATED_SAFE_JSON_LITERAL` ở ví dụ này phải được thay bằng output từ `serializeJsonForHtmlScript`, **không** phải `JSON.stringify` raw và không phải text do request gửi.

Những vấn đề khác vẫn cần xử lý:

- CSP nonce phải là **giá trị ngẫu nhiên/phù hợp per response** và được đặt cùng chính sách CSP, không phải chuỗi cố định minh họa.
- Inline scripts cần được đánh giá theo CSP của ứng dụng. Nếu policy cấm inline script, ưu tiên **external JS + JSON data endpoint**, không nới `unsafe-inline` vì tiện.
- Không dùng bootstrap data chứa secret server-side, access tokens hoặc thông tin không được cấp phép cho browser.
- Data có thể được cache trên CDN; cấu hình cache/privacy theo user/tenant.
- App client cần validate/deserialize data theo contract trước khi thực hiện hành động có quyền.

Nếu dùng template engine, phải biết cú pháp output **raw** và **escaped** của engine: HTML autoescaping mặc định là cho HTML text/attribute, **không nhất thiết đúng khi chèn JSON literal vào script raw-text**. Chỉ trusted, đã được HTML-safe JS-serialize data mới được đặt tại vị trí này.

## 9. `<script type="application/json">` vẫn là HTML script element

Một cách phổ biến để tránh chạy inline bootstrap code là đặt JSON vào một element chứa dữ liệu:

```html
<script id="app-data" type="application/json">
SERVER_GENERATED_HTML_SAFE_JSON_TEXT
</script>
```

Sau đó trong file JS riêng:

```javascript
const dataElement = document.getElementById("app-data");
if (!dataElement) throw new Error("Thiếu bootstrap data");

const data = JSON.parse(dataElement.textContent);
renderApplication(data);
```

Điểm mạnh:

- Script có `type="application/json"` là **data block**, không được thực thi như JavaScript thông thường.
- JavaScript application code có thể nằm trong **external file**.
- Tách data từ source code rõ hơn.

**Nhưng:** HTML parser vẫn phải tìm `</script>` để kết thúc element **bất kể type attribute**. Vì thế, khi server nhúng raw JSON vào data block, vẫn cần **HTML-safe JSON serialization**; `JSON.stringify` raw chưa đủ nếu dữ liệu chứa ký tự tạo closing tag.

Không dùng `innerHTML` để đọc data block; `textContent` là lựa chọn đúng cho nội dung text. JSON.parse tạo data values, không tạo permissions.

## 10. Khi nào nên dùng `application/json` endpoint thay vì inline script?

Với ứng dụng hiện đại, **tránh sinh JavaScript source động** thường là hướng an toàn và dễ review nhất.

Server:

```javascript
// Express skeleton: backend tự xác minh quyền.
app.get("/api/me/preferences", async (req, res) => {
  const principal = requirePrincipal(req);
  const prefs = await loadAuthorizedPreferences(principal);

  res.type("application/json");
  res.set("X-Content-Type-Options", "nosniff");
  res.json({
    theme: prefs.theme,
    notifications: prefs.notifications,
  });
});
```

Browser:

```javascript
async function loadPreferences() {
  const response = await fetch("/api/me/preferences", {
    credentials: "same-origin",
  });
  if (!response.ok) throw new Error("Không tải được preferences");

  const data = await response.json();
  // Validate schema/fields trong consumer theo kiến trúc yêu cầu.
  return data;
}
```

Lợi ích:

- JSON response **không nằm trong HTML `<script>` raw-text context**.
- Không phải biến JSON thành JavaScript source.
- CSP strict và external JS dễ quản lý hơn.
- Phân tách quyền truy cập dữ liệu và cách render.

Phải bảo đảm `Content-Type: application/json` và `X-Content-Type-Options: nosniff` theo chính sách; không dùng JSONP/callback wrapping để tạo JS source từ dữ liệu. CORS, cookies, CSRF cho operations có thay đổi trạng thái, authentication/authorization, cache headers và secret minimization vẫn cần được thiết kế.

**Chỉ vì API trả JSON không có nghĩa nó an toàn để render bằng `innerHTML`.** Data sẽ đến DOM ở bước sau và phải tuân thủ sink-specific controls.

## 11. DOM `textContent`: khi chỉ cần hiển thị text

Ví dụ muốn hiển thị tên người dùng:

```javascript
const titleElement = document.querySelector("#profile-name");
titleElement.textContent = profile.displayName;
```

`textContent` đặt dữ liệu thành **text node content**, không parse thành HTML markup. Khi `displayName` chứa chuỗi trông như thẻ HTML, browser hiển thị nó như văn bản.

Không nên:

```javascript
// KHÔNG AN TOÀN với dữ liệu chưa được sanitize:
titleElement.innerHTML = profile.displayName;
```

Tại sao chủ đề “JavaScript encoder” vẫn cần DOM APIs?

- Khi dữ liệu **đã ở runtime JS string**, bạn thường **không cần encode thành JS source** thêm lần nữa.
- Điều cần làm là chọn **sink nhận text** (`textContent`) thay vì sink nhận HTML source (`innerHTML`).
- Nếu business thật sự cần render HTML từ input, cần **HTML sanitizer** phù hợp và Trusted Types/CSP defense-in-depth nếu triển khai hỗ trợ.
- JS escaping/JSON serialization **không tự trở thành HTML sanitizer**.

**Đừng chạy `JSON.stringify(profile.displayName)` rồi đưa kết quả vào `textContent`** chỉ để “an toàn”. Nó làm hiển thị thêm dấu nháy/backslash escape; vấn đề ban đầu đã được giải quyết bởi việc chọn đúng DOM text sink.

## 12. HTML attribute: JavaScript encoder không đủ

Một server có thể muốn render thuộc tính `data-user`:

```html
<div id="profile" data-user="SERVER_INSERTS_VALUE_HERE"></div>
```

Đây là **HTML attribute context**, không phải JavaScript string context.

Với server-side HTML generation, phải dùng **HTML attribute escaping** phù hợp với dấu nháy đã chọn hoặc framework autoescaping. Không chèn JSON literal raw vào attribute rồi hy vọng `JSON.stringify` đã escape đủ `"` hoặc `&`.

Khi DOM element đã được tạo, có thể dùng API:

```javascript
const element = document.querySelector("#profile");

element.dataset.user = profile.displayName;
// Hoặc:
element.setAttribute("data-user", profile.displayName);
```

`dataset` và `setAttribute` với **tên attribute cố định, không mang semantics thực thi** tránh phải tự dựng HTML source.

Tuy nhiên:

- `setAttribute("onclick", value)` là **event handler source context** nguy hiểm.
- `setAttribute("href", value)` cần **URL policy**; không vì gọi DOM API mà URL nào cũng an toàn.
- `setAttribute("style", value)` liên quan **CSS grammar**; dùng CSSOM và value allowlist.
- Dynamic attribute name cũng cần policy; chỉ dùng những tên đã được phép.

Không thể nói “setAttribute luôn an toàn” nếu attribute có khả năng kích hoạt script, navigation hoặc CSS interpretation.

## 13. Inline event handler: không dùng dữ liệu để viết source

Mẫu HTML nguy hiểm:

```html
<!-- KHÔNG AN TOÀN: không xây event handler từ dữ liệu. -->
<button onclick="showUser('SERVER_INSERTS_NAME')">
  Xem hồ sơ
</button>
```

Bên trong `onclick` có **hai ngữ cảnh parser**:

1. HTML attribute parsing (dấu nháy và character references).
2. JavaScript source parsing của event handler.

Một phép JS escaping riêng có thể bị phá bởi HTML attribute layer; HTML encoding riêng lại không bảo đảm JS literal semantics. Những lựa chọn escaping phức tạp không cần thiết cho thiết kế mới.

Thay bằng JS handler **hằng**:

```html
<button id="show-profile">Xem hồ sơ</button>
```

```javascript
const button = document.querySelector("#show-profile");

button.addEventListener("click", () => {
  showUser(profile.displayName);
});
```

Ở đây, `profile.displayName` là **runtime data**, không được đưa vào một string dùng để tạo code. Tránh dùng `new Function`, `eval` hoặc property như `element.onclick = new Function(value)` để tạo handler từ input.

**Kết luận:** Với event handlers, lời khuyên chính là **loại bỏ inline JavaScript**, không tìm cách chọn một JavaScript encoder “đủ mạnh” cho mọi attribute nesting.

## 14. `javascript:` URL không phải một “string escaping problem”

Giả sử client được chọn một URL để ứng dụng đưa vào liên kết:

```javascript
// KHÔNG AN TOÀN nếu href có scheme tùy ý.
link.setAttribute("href", userSuppliedUrl);
```

`setAttribute` không parse HTML markup, nhưng `href` có **URL/navigation semantics**. Nếu chuỗi được diễn giải thành một **executable URL scheme** hoặc một destination ngoài policy, JS string encoding không ngăn được tác động.

Một hướng xử lý:

```javascript
function allowHttpUrl(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new TypeError("URL sai kiểu/độ dài");
  }

  const url = new URL(rawUrl, window.location.origin);
  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new TypeError("Scheme không được phép");
  }

  // Ví dụ app chỉ cho phép same-origin path.
  if (url.origin !== window.location.origin) {
    throw new TypeError("Origin không được phép");
  }

  return url.href;
}
```

Ví dụ trên dùng **same-origin policy** để minh họa; ứng dụng có link ra bên ngoài có thể cần allowlist origins riêng. Ngoài `protocol`/`origin` còn phải xét redirects, host canonicalization, credentials/userinfo, port và SSRF nếu backend thực hiện HTTP requests.

`encodeURIComponent` phù hợp để mã hóa **URL component**, không phải để “sanitize arbitrary URL” hoặc sửa `javascript:` scheme. JS encoder cũng không dùng để validate URL, và output encoding của URL attribute là **một ngữ cảnh khác**.

## 15. Template literal: thêm một loại delimiter và expression interpolation

JavaScript template literals dùng dấu backtick và hỗ trợ expression interpolation:

```javascript
const product = "Notebook";
const message = `Đang xem: ${product}`;
```

Nếu một server đặt dữ liệu trực tiếp vào **source của template literal**, nó có thể gặp:

- Dấu backtick đóng literal.
- `\` làm thay đổi escaping.
- Chuỗi cú pháp bắt đầu bằng `${` và đóng bằng `}`, khiến JavaScript **đánh giá expression**.
- Raw `<` bên trong HTML `<script>` bị HTML tokenizer diễn giải.
- Template tag hoặc các construct khác có semantics riêng.

Ví dụ pattern cần tránh:

```javascript
// KHÔNG AN TOÀN: dynamic JS source bằng cách nối input vào backticks.
const source = "const greeting = `" + userSuppliedGreeting + "`;";
```

Đừng nghĩ chỉ escape dấu nháy kép hoặc dùng một encoder cho JSON string là đủ cho template literal. **Các grammar khác nhau cần quy tắc riêng.**

Cách đúng: giữ **template literal trong code cố định**, cho dữ liệu vào qua **runtime binding**:

```javascript
const greeting = String(profile.displayName);
const message = `Xin chào, ${greeting}`;

document.querySelector("#greeting").textContent = message;
```

Ở đây `greeting` không trở thành source của template literal; giá trị chỉ được nội suy bởi một **expression cố định do developer viết**.

**Tag functions không phải sanitizer mặc định.** Nếu dùng `html`, `css` hoặc một tagged-template API của thư viện, cần biết nó có encode/interpolate như data, tạo raw HTML hay ghép SQL/DOM source. Khả năng bảo vệ là **hợp đồng của API**, không đến từ dấu backtick.

## 16. `eval`, `Function` và string-based timers: không có “JS encoder” cứu mọi trường hợp

Các API nhận **source code** thay vì dữ liệu là điểm rủi ro cao:

```javascript
// KHÔNG AN TOÀN với giá trị không tin cậy.
eval(userSuppliedExpression);
new Function("value", userSuppliedBody);
setTimeout(userSuppliedCodeString, 1000);
```

Khi nghiệp vụ thật sự cần quyết định một trong vài hành vi, dùng **enum/typed dispatch**:

```javascript
const ACTIONS = Object.freeze({
  show: () => showPanel(),
  hide: () => hidePanel(),
});

function runAction(actionName) {
  if (typeof actionName !== "string" ||
      !Object.hasOwn(ACTIONS, actionName)) {
    throw new TypeError("Action không hợp lệ");
  }
  ACTIONS[actionName]();
}
```

Với timer:

```javascript
setTimeout(() => refreshDashboard(), 1000);
```

Callback là **function**, không phải string code. Với các rule hoặc công thức do user soạn, chọn **một ngôn ngữ biểu thức giới hạn, parser/AST, allowlisted operations, budgets và sandbox phù hợp** thay vì đưa raw text vào JavaScript compiler.

Nếu code thực sự phải tạo JS source do trusted build process sở hữu, cần review riêng source generation, compiler capabilities, CSP và supply-chain. **Không tái sử dụng helper serialize data như một chính sách cấp quyền thực thi mã.**

## 17. External JS file và dữ liệu động

Một file như `/assets/app.js` là **JavaScript source**. Trong ứng dụng web, tốt hơn hết:

- Build JS từ source code đã review.
- Không làm template động trên `app.js` bằng raw user data.
- Đọc data qua JSON API hoặc server-generated HTML-safe JSON data block nếu cần SSR.
- Đặt `Content-Type` phù hợp và các header cache/nosniff.
- Sử dụng CSP để hạn chế nguồn script được phép tải.
- Sử dụng Subresource Integrity (SRI) cho external static resources phù hợp trong môi trường yêu cầu.

Nếu một endpoint trả JavaScript source theo request, đó là một bề mặt cần **output source generation policy** riêng. Tránh JSONP và logic “trả mã JavaScript với callback name từ URL” chỉ để hỗ trợ frontend cũ.

**Cẩn trọng với module import URL:** `import(userSuppliedUrl)` hoặc dynamic `<script src=...>` là **code loading decision**, không phải string literal escaping. Cần module/resource allowlist và CSP, không cho input chỉ định arbitrary executable source.

## 18. JSONP: khi dữ liệu bị bọc thành source JavaScript

JSONP là kỹ thuật cũ trả về **JavaScript code gọi callback**, không phải JSON thuần:

```text
callbackName(<serialized-data>);
```

Nếu client được chọn `callbackName` mà server ghép thẳng vào response source, **tên callback** là **một phần cú pháp JavaScript**. JSON serialization của data bên trong **không bảo vệ** được phần callback identifier/source đã bị thao túng.

Hướng hiện đại là **`application/json` endpoint + CORS có policy rõ** khi cần cross-origin. Nếu legacy bắt buộc còn JSONP:

1. Không nhận arbitrary callback expression.
2. Chỉ cho callback identifier từ allowlist/grammar đã review.
3. Giới hạn và kiểm tra origin/consumer/authorization phù hợp.
4. Không tiết lộ dữ liệu riêng qua endpoint cho phép nhúng script xuyên origin.
5. Có deprecation plan.

Một callback trông như identifier hợp lệ vẫn không có nghĩa request được phép lấy dữ liệu nhạy cảm. **JSONP còn làm dữ liệu trở thành executable script context**, không phù hợp với nhiều kiến trúc hiện đại.

## 19. Unicode escape, backslash và khác biệt “giá trị” với “biểu diễn”

Cần phân biệt:

- Ký tự `<` thật trong dữ liệu.
- Dãy ký tự trong source `\u003C` để JS/JSON parser tạo ra giá trị `<`.
- Dãy sáu ký tự text theo nghĩa đen gồm backslash + `u003C`, nếu business muốn hiển thị đúng `\u003C`.

Ví dụ:

```javascript
const actualLessThan = "\u003C";
const literalBackslashSequence = "\\u003C";

console.log(actualLessThan === "<");          // true
console.log(literalBackslashSequence === "<"); // false
```

Một encoder tốt **giữ nguyên giá trị logic** sau parse/deserialize, chỉ thay đổi representation cho hợp lệ ở sink. Nếu dữ liệu đã chứa backslash thật, JSON serializer phải thể hiện backslash theo quy tắc JSON trước khi một bước HTML-safe thay `<`.

Một anti-pattern là **tự thay chuỗi `\u003C` bằng `<` ở server rồi in raw text**; khi đó bạn đã **giải mã trước ranh giới parser HTML** và có thể phục hồi ký tự cần được escape.

**Không double-decode tùy tiện.** Đặc biệt nếu dữ liệu đi qua URL decode, JSON.parse, HTML parser, template engine và một custom unescape utility, phải định nghĩa rõ **mỗi tầng decode đúng một lần** theo giao thức.

## 20. U+2028 và U+2029: compatibility và test case

Hai ký tự Unicode thường được nhắc trong JavaScript encoding:

- **U+2028 LINE SEPARATOR**
- **U+2029 PARAGRAPH SEPARATOR**

Trong lịch sử, những ký tự này có thể khiến JSON text hợp lệ **không được chấp nhận** khi đưa vào một số JavaScript source parser cũ; JavaScript hiện đại đã cải thiện khả năng tương thích.

Với inline JSON/JavaScript embedding có yêu cầu hỗ trợ môi trường đa dạng, có thể escape chúng thành `\u2028` và `\u2029` như helper ở mục 7.

Đây là **biện pháp compatibility và consistency**, không phải trường hợp duy nhất tạo HTML/JS XSS. **Escape ký tự `<` cho HTML script raw-text boundary vẫn là ranh giới bảo mật nổi bật hơn** khi nhúng dữ liệu tùy ý.

Test cần khẳng định:

- Runtime JSON/JS value sau parse có cùng chuỗi với input.
- Script element không bị đóng sớm.
- Encoder không tạo syntax error trên những browser/runtime được hỗ trợ.
- Logging/serialization khác không double-encode hoặc sửa Unicode.

## 21. JSON string bên trong JS string: tránh lồng hai tầng quote

Một bẫy là đặt JSON serializer **bên trong dấu nháy được viết trước**:

```html
<!-- KHÔNG AN TOÀN VỀ THIẾT KẾ: biểu diễn dữ liệu chồng ngữ cảnh. -->
<script>
  const configText = "SERVER_INSERTS_JSON_TEXT";
</script>
```

Nếu `SERVER_INSERTS_JSON_TEXT` đã là một JSON string literal hoàn chỉnh, nó **đã chứa dấu nháy bên ngoài**. Bọc thêm dấu `"` có thể tạo syntax sai hoặc làm người viết template bỏ escape ở lớp nào đó.

Thiết kế đúng khi cần một **runtime string**:

```javascript
// Server tạo một full JSON string literal, không thêm dấu quote bao quanh.
const message = SERVER_GENERATED_SAFE_JSON_STRING_LITERAL;
```

Thiết kế đúng khi cần một **runtime object**:

```javascript
const config = SERVER_GENERATED_SAFE_JSON_OBJECT_LITERAL;
```

Nếu muốn chứa JSON text như một string trong JS, hãy serialize **JSON text lần thứ hai theo contract** (một string chứa JSON text), rồi giải thích tại sao việc lồng này cần thiết. Thường tốt hơn dùng `<script type="application/json">` hoặc JSON endpoint.

**Không ghép các “mảnh JSON”** vào một expression bằng tay; serialize trọn giá trị có kiểu.

## 22. HTML autoescaping của template engine không đồng nghĩa JS-safe embedding

Nhiều template engines mặc định escape HTML:

```text
"  -> &quot;
<  -> &lt;
&  -> &amp;
```

Điều này phù hợp cho **HTML text/attribute context** theo quy tắc và configuration tương ứng. Nhưng trong phần nội dung raw của `<script>`:

- HTML character references **không được giải mã** theo cùng cách như trong text/attribute.
- `&quot;` có thể trở thành các ký tự `& q u o t ;` trong JavaScript source, **không phải `"` được JavaScript mong đợi**.
- Một số template directives tắt escaping, có thể vô tình đưa raw `</script>` trở lại HTML parser.
- Một biểu thức escaped đúng ở HTML text không tự an toàn nếu được đưa vào **JS string delimiter**, event handler hoặc URL.

Ví dụ các kiểu template:

```text
HTML text slot       → template auto-HTML-escape
HTML attribute slot  → template attribute-escape
<script> JSON literal → dedicated HTML-safe JSON serializer
Event-handler source → tránh dùng, chuyển sang addEventListener
URL href/src         → parse/allowlist URL + attribute-escape nếu render HTML
```

**Không dùng “triple braces/raw output”** chỉ vì HTML escaping phá JSON khi nhúng script. Thay vào đó tạo một giá trị **đã được serialize dành riêng cho script data context** và chỉ dùng tại vị trí đó. Cần kiểm tra engine có tự chạy thêm escaping sau helper không.

Một team nên đặt tên helper rõ ngữ cảnh, ví dụ `serializeJsonForHtmlScript`, thay vì `sanitize` hoặc `escapeAll` gây hiểu nhầm.

## 23. Framework frontend và SSR: dữ liệu có thể đi qua nhiều đường

React, Vue, Svelte, Angular và nhiều framework khác có cơ chế render text/attribute, hydration, raw HTML opt-in và SSR khác nhau. Không thể khẳng định một quy tắc duy nhất áp dụng hoàn toàn cho mọi framework/version.

Những điểm review chung:

1. **Text interpolation mặc định** thường được framework xử lý an toàn hơn so với raw HTML, nhưng phải kiểm tra đúng API.
2. Những API raw HTML như React `dangerouslySetInnerHTML`, Vue `v-html` hoặc các tính năng tương đương cần **HTML sanitization và policy** nếu nội dung không tin cậy.
3. SSR/bootstrap state có thể được serialize vào HTML. **Kiểm tra đường serializer của framework** và cách nó xử lý `<`, scripts, hydration data.
4. Không thay serializer/framework mặc định bằng `JSON.stringify` raw vào inline script vì thấy “nhanh hơn”.
5. Dữ liệu từ props/state là runtime data; không biến nó thành dynamic function/template source.
6. Attribute URLs như `href`, `src` vẫn có policy riêng.
7. Chỉ render dữ liệu mà authenticated principal được quyền xem, kể cả khi serializer an toàn về XSS.
8. Khi cập nhật framework hoặc SSR plugin, thêm regression tests cho HTML script boundaries.

**Hydration không làm dữ liệu từ server tự trở thành trusted ở mọi sink.** Một client component vẫn có thể đưa chuỗi vào raw HTML, iframe `srcdoc` hoặc custom templating.

## 24. CSP: phòng vệ bổ sung, không thay JavaScript encoder

**Content Security Policy (CSP)** có thể hạn chế nguồn script được phép thực thi, inline scripts, dynamic code evaluation và nhiều rủi ro liên quan.

Một kiến trúc thường hướng tới:

- Tải JavaScript từ **nguồn tin cậy**.
- Tránh inline event handlers và string-based dynamic code.
- Dùng nonce/hash cho những inline scripts thực sự cần thiết theo CSP.
- Tránh `unsafe-inline` và `unsafe-eval` nếu có thể.
- Theo dõi report violations, quản lý chính sách trên các endpoints khác nhau.

Tuy nhiên:

- CSP không đổi dữ liệu chưa escape thành **JS literal đúng cú pháp**.
- CSP không phải sanitizer cho `innerHTML` hoặc HTML attributes.
- Nếu một inline script được cấp **nonce hợp lệ** rồi tự chèn dữ liệu vào source sai cách, CSP có thể **cho phép chính script đó**.
- CSP khác nhau giữa browsers/versions; cần kiểm thử trên môi trường mục tiêu.
- CSP có thể giảm tác động một số XSS, nhưng không thay schema validation, tenant authorization hoặc sink-specific encoding.

**Thiết kế tốt là kết hợp:** không sinh code từ input → serializer đúng context khi bất khả kháng → CSP/Trusted Types defense-in-depth → kiểm thử trình duyệt thật.

## 25. Trusted Types: bảo vệ một số DOM sinks, không thay serialization

**Trusted Types** (ở những browser hỗ trợ) giúp cưỡng chế chính sách với một số **DOM injection sinks** như các API nhận HTML/script/ScriptURL theo danh sách hỗ trợ của platform.

Ví dụ kiến trúc:

```text
Raw user text
  -> render as textContent                          [ưu tiên]

Trusted rich HTML workflow
  -> approved sanitizer + Trusted Types policy
  -> designated HTML sink                           [nếu cần]

Dynamic script code
  -> tránh; nếu thực sự cần, security review riêng
```

Các lưu ý:

- Không tạo một Trusted Types policy chỉ trả nguyên input “cho tiện”.
- Trusted Types không phải cơ chế tự động HTML-escape mọi giá trị.
- Trusted Types không áp dụng tương đương cho **mọi** JavaScript expression/source contexts.
- Browser support và CSP directive `require-trusted-types-for` cần kiểm tra theo deployment.
- Server-side HTML/JS script serialization vẫn cần kiểm soát riêng.

Một Trusted Types policy tốt cho phép centralize và audit một **đường render HTML có chủ đích**; nó không biến `eval(userData)` thành business logic đúng.

## 26. JavaScript encoder không phải input validation

Output encoding và input validation trả lời câu hỏi khác nhau:

| Kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Type/schema validation** | Giá trị có đúng kiểu, dài bao nhiêu, thuộc enum nào? | `theme in {"light","dark"}` |
| **Authentication** | Ai gửi request? | Principal từ session/token đã xác thực |
| **Authorization** | Principal có quyền xem/sửa object này không? | `profile.ownerId`, tenant scope |
| **JavaScript encoding** | Dữ liệu có thể được biểu diễn như JS literal trong context này không? | JSON data literal với proper escaping |
| **HTML/DOM encoding** | Dữ liệu có bị diễn giải thành HTML markup không? | `textContent`, HTML text encoder |
| **URL policy** | Đích/method/protocol có được phép không? | Same-origin, `https:` allowlist |
| **Resource limits** | Input/output có thể làm cạn tài nguyên không? | Body size, nesting depth, response bytes |
| **CSP** | Browser được phép chạy những scripts nào? | Nonce, `script-src` |
| **Sanitization** | Nếu chủ đích nhận một subset markup, cái nào được phép? | HTML sanitizer |

**Validation và encoding thường đều cần**. Ví dụ `displayName` có thể chấp nhận ký tự `<` như dữ liệu hợp lệ; không nhất thiết phải từ chối ký tự đó ở input. Khi render, dùng đúng text sink hoặc output encoding.

Ngược lại, một JSON `role: "admin"` có thể được HTML-safe serializable hoàn hảo nhưng **không phải một dữ liệu có thẩm quyền** để cấp quyền.

## 27. Chuyển dữ liệu sang HTML ở bước sau: second-order XSS

Giả sử ứng dụng đưa bootstrap data đúng cách vào script:

```javascript
window.__BOOTSTRAP__ = {
  "displayName": "\u003Csample\u003E"
};
```

Lúc HTML parse, phần data source an toàn; runtime `displayName` là string `<sample>`.

Nếu client app viết:

```javascript
// KHÔNG AN TOÀN: data trở lại HTML source context.
profileElement.innerHTML = window.__BOOTSTRAP__.displayName;
```

thì nó đã làm dữ liệu đi vào **một parser khác**, cần kiểm soát riêng. Giải pháp:

```javascript
profileElement.textContent = window.__BOOTSTRAP__.displayName;
```

Đây là ví dụ **dữ liệu đã đi qua một encoder hợp lệ nhưng vẫn gây rủi ro ở sink tiếp theo**. Không nên có cờ global kiểu `isSafeString=true` rồi dùng giá trị cho mọi ngữ cảnh.

Cùng nguyên tắc ở phía server: JavaScript-encoded string khi dùng làm SQL query value vẫn phải **bind parameter**; khi dùng làm URL phải parse/validate; khi dùng làm CSS property phải tuân theo CSS policy.

## 28. Giá trị từ database/queue/cache không tự đáng tin khi render

Một tên người dùng có thể đã được ghi vào database từ nhiều tháng trước:

```text
Day 1: User gửi displayName → được lưu vào DB qua prepared SQL.
Day 2: SSR đọc displayName → in vào inline <script>.
Day 3: Frontend đọc bootstrap JSON → render vào DOM.
```

SQL parameterization ở ngày 1 đảm bảo dữ liệu không đổi cú pháp SQL tại `INSERT`, **không làm nội dung trở thành HTML-safe/JavaScript-safe** ở ngày 2 hay DOM-safe ở ngày 3.

Đây là một đường **stored/second-order injection** nếu tới ngày sau người dùng có thể kích hoạt một sink mà developer tin là “data từ DB”.

Nguồn cần coi như dữ liệu chưa tin cậy theo đúng policy:

- Profile/bio/comments từ database.
- Webhook hoặc API đối tác.
- Dữ liệu trong cache/queue/report jobs.
- Tenant-level config/theme/feature names.
- CMS content và rich text.
- Template variables từ plugin/automation.
- Kết quả từ model/LLM, search snippets hoặc external documents.
- Log lines rồi được hiển thị trên dashboard.

**Không output-encode lúc lưu DB để phục vụ tất cả kênh.** Hãy giữ **canonical data representation** và encode **khi tới sink**. Nếu encode HTML từ lúc lưu, sau đó lại cần JSON/CSV/CLI, bạn có thể gây double encoding và sai ngữ nghĩa.

## 29. Encoding trùng lặp và thứ tự các bước

Một pipeline dễ gây lỗi:

```text
Raw value
  -> HTML escape
  -> JSON.stringify
  -> URL encode
  -> đưa vào <script>
```

Không có gì đảm bảo chuỗi sau cùng còn là giá trị mong muốn. Những encoder này phục vụ **các grammar khác nhau**.

Nguyên tắc tốt hơn:

1. Xác định **đích cuối ở bước hiện tại**.
2. Xác định **những parser bao quanh** (HTML script raw text, JS expression, URL attribute...).
3. Serialize giá trị **một lần theo data format** khi cần.
4. Encode đúng **ranh giới ngoài cùng** mà giá trị đang đi qua.
5. Khi runtime đã nhận data, không tự giải mã lại nếu không có giao thức yêu cầu.
6. Nếu data chuyển sang sink khác, dùng **API/encoder mới cho sink đó**.

Ví dụ inline JS data: `serializeJsonForHtmlScript` tạo JSON literal và bảo vệ HTML parser trong một helper chuyên dụng. Ví dụ runtime DOM text: `textContent` không cần bạn JS-escape chuỗi trước.

**Quy tắc không phải “escape càng nhiều càng an toàn”** mà là “biểu diễn đúng **mỗi ngữ cảnh parser**, giữ nguyên giá trị logic”.

## 30. Vì sao encodeURIComponent, HTML escape và Base64 không phải JS encoder?

Các hàm/biểu diễn thường bị lạm dụng:

| Cơ chế | Dùng đúng cho | Không nên coi là |
| --- | --- | --- |
| `encodeURIComponent` | Một thành phần của URL theo UTF-8 percent-encoding | JavaScript string/source encoder |
| `encodeURI` | Một URL có cấu trúc theo semantics hàm | Arbitrary URL allowlist/sanitizer |
| HTML escaping | HTML text/attribute contexts | JS source literal encoder trong `<script>` |
| `JSON.stringify` | Data JSON serialization | HTML-safe script encoder không cần bước bổ sung |
| Base64 | Binary-to-text transport/storage | Security encoding chống XSS |
| `RegExp.escape` (khi có) | Literal text trong regex pattern | JS source/HTML sanitizer |
| CSS escaping | CSS identifiers/strings theo ngữ cảnh | JavaScript/HTML encoding |
| SQL parameter binding | Values trong SQL query | Cách dựng JS literal |
| Unicode normalization | Biểu diễn canonical của text theo policy | Output encoding cho browser |
| HTML sanitizer | Subset HTML markup được phép | JS expression/source sanitizer |

**Base64 đặc biệt dễ gây ngộ nhận:** encoding một chuỗi độc hại thành Base64 không làm nó vô hại nếu ứng dụng decode rồi đưa vào `innerHTML`, `eval` hoặc một sink khác. Bảo mật nằm ở **đường sử dụng sau decode**, không nằm ở alphabet Base64.

## 31. Python: tạo HTML-safe JSON cho SSR

Bất kể backend viết bằng JavaScript, Python, Java hay ngôn ngữ khác, vấn đề vẫn giống nhau: **JSON text nhúng vào HTML script element cần tránh raw HTML tag delimiters**.

Ví dụ Python tạo một JSON text an toàn hơn cho script data context:

```python
import json
from typing import Any


def serialize_json_for_html_script(data: Any) -> str:
    """Chỉ dùng cho JSON DTO bên trong HTML <script> text."""
    json_text = json.dumps(
        data,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    )

    return (
        json_text
        .replace("<", "\\u003C")
        .replace(">", "\\u003E")
        .replace("&", "\\u0026")
    )


bootstrap = {
    "theme": "dark",
    "displayName": "<sample>",
    "unreadCount": 3,
}

encoded = serialize_json_for_html_script(bootstrap)
assert "<" not in encoded
assert json.loads(encoded) == bootstrap
```

Trong ví dụ:

- `json.dumps` escape quote, backslash, control characters theo JSON.
- `ensure_ascii=True` biểu diễn các non-ASCII code points bằng JSON Unicode escapes, bao gồm U+2028/U+2029, để nhất quán với những môi trường cần compatibility. Đây là một lựa chọn, không bắt buộc cho mọi JSON API.
- Bước thay `<`/`>`/`&` là **HTML-script context hardening**.
- `allow_nan=False` không cho NaN/Infinity được serialize thành token không thuộc JSON chuẩn.
- `assert json.loads(encoded) == bootstrap` kiểm tra sự bảo toàn giá trị logic.

**Không dùng hàm này làm HTML text encoder, HTML attribute encoder hoặc URL encoder.** Tên hàm và docstring giới hạn use case.

Một Python web framework/template engine có thể đã có helper an toàn được duy trì để nhúng JSON vào HTML. Nếu vậy, dùng helper chính thức và test trên version đang triển khai, tránh tự xây một serializer thứ hai không được review.

## 32. Một quy tắc riêng cho rich text và HTML có chủ đích

Có những sản phẩm thực sự cần hiển thị HTML do người dùng cung cấp: bài viết CMS, email preview, rich text editor, bình luận có formatting.

Đây không phải bài toán “encode tất cả thành JS string rồi gọi `innerHTML`”. Các bước đúng phụ thuộc contract:

1. Xác định **subset HTML tags/attributes/protocols** được phép.
2. Dùng sanitizer được duy trì, cấu hình đúng môi trường browser/server và không cho phép arbitrary script/handler/style.
3. Giữ DOM sink ở một code path được review rõ.
4. Kết hợp Trusted Types nếu browser hỗ trợ và threat model phù hợp.
5. Kiểm soát URL `href`/`src` và các thuộc tính nguy hiểm.
6. Không nhận arbitrary template/script code trong rich text.
7. Test mutation-XSS, nested markup, encoded attributes và sanitizer regressions theo thư viện thực tế.

Nếu chỉ cần văn bản, **`textContent` là lựa chọn ưu tiên** và không phải xây HTML sanitizer.

**Không dùng regex để tự xóa vài thẻ `<script>`** rồi giả định HTML trở nên an toàn; HTML parser có nhiều trạng thái, encoding và namespace cần được xử lý bởi công cụ phù hợp.

## 33. iframe, srcdoc và môi trường nhúng khác

Dữ liệu cũng có thể bị đưa vào:

- `iframe.srcdoc`: toàn bộ nội dung sẽ được parse thành **HTML document**.
- `document.write` / `document.writeln`: nhận HTML source.
- SVG markup: có grammar/attributes và khả năng thực thi cần kiểm soát.
- Template compiler hoặc HTML string-to-DOM library.
- Browser extension hoặc WebView JS bridge.

Một **JavaScript encoder** cho string literal không thể thay HTML sanitizer/DOM text API cho các sinks trên.

Ví dụ không nên:

```javascript
// KHÔNG AN TOÀN với nội dung chưa được phép thành HTML:
iframe.srcdoc = userSuppliedContent;
document.write(userSuppliedContent);
```

Nếu cần preview HTML có chủ đích, cân nhắc **sandboxed iframe**, sanitizer, origin separation và CSP phù hợp. Một iframe sandbox cũng có cấu hình tokens/permissions; không tự là ranh giới tuyệt đối nếu cấp `allow-scripts`/`allow-same-origin` tùy ý.

Với **postMessage**, dữ liệu nhận được là runtime data. Vẫn cần xác minh `origin`/`source`, schema và quyền trước khi dùng trong DOM/URL/command path. Encoding không xác nhận nguồn gửi.

## 34. Unit test JavaScript serializer: bảo toàn data và loại raw `<`

Một helper encode context phải có **regression tests trực tiếp**, không chỉ test happy path với tên thông thường.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

// Giả định import serializeJsonForHtmlScript từ module đã triển khai.

test("HTML-safe JSON giữ nguyên dữ liệu sau parse", () => {
  const samples = [
    "",
    "An",
    'An "Minh"',
    "O'Reilly",
    "backslash \\ and newline \n next line",
    "<sample>",
    "</script>",
    "<!-- <script> -->",
    "\u2028 and \u2029",
    "\\u003C literal text",
    "á / 漢字 / 😊",
    { theme: "dark", displayName: "<sample>" },
    [null, true, 0, "abc"],
  ];

  for (const original of samples) {
    const encoded = serializeJsonForHtmlScript(original);

    assert.equal(typeof encoded, "string");
    assert.equal(encoded.includes("<"), false);
    assert.equal(JSON.stringify(JSON.parse(encoded)),
                 JSON.stringify(original));
  }
});

test("top-level undefined không bị coi là JSON", () => {
  assert.throws(
    () => serializeJsonForHtmlScript(undefined),
    TypeError
  );
});

test("escaped script delimiter không tạo raw close-tag", () => {
  const data = {
    message: "</ScRiPt><div>text</div>",
  };
  const encoded = serializeJsonForHtmlScript(data);

  assert.doesNotMatch(encoded, /<\/script/i);
  assert.equal(JSON.parse(encoded).message, data.message);
});
```

**Giới hạn test:** `JSON.parse` kiểm tra JSON semantics nhưng **không mô phỏng toàn bộ HTML parser**. Để xác minh một SSR template thực, cần **integration/browser tests** tạo HTML document, parse và kiểm tra số script elements, JSON data và việc không có unintended DOM nodes/scripts.

Test này không tự đảm bảo app sẽ không gọi `innerHTML` sau đó, hoặc không trả dữ liệu sai quyền.

### Test các dữ liệu không thuộc JSON contract

Thêm các ca khi sử dụng helper cho endpoint:

- `undefined`, functions, symbols ở top-level.
- `BigInt` và circular references gây serialization error.
- NaN/Infinity nếu business không cho.
- Object có `toJSON` hoặc getters không được phép.
- Nested objects/arrays quá lớn hoặc quá sâu.
- Duplicate keys từ raw JSON nếu có parser trước bước serialize.

Cần **schema validation và resource quotas** trước khi tạo một bootstrap payload. Không chỉ đo độ lớn sau serialize, vì việc serialize một object graph rất lớn có thể đã tiêu tốn CPU/RAM.

## 35. Integration/browser test cho HTML script boundary

Một template SSR có thể dùng **script data block**:

```html
<script id="bootstrap" type="application/json">
SERVER_GENERATED_HTML_SAFE_JSON
</script>
```

Trong một browser test có thể:

1. Dùng test server render trang với các tên hiển thị gồm quote, backslash, `</script>`, `<!--`, U+2028/U+2029 và Unicode.
2. Mở trang với CSP thực tế của ứng dụng.
3. Kiểm tra element `#bootstrap` còn nguyên và `textContent` parse được thành dữ liệu gốc.
4. Kiểm tra **không sinh thêm script element, event handler hoặc HTML node** từ dữ liệu.
5. Kiểm tra frontend render `displayName` dưới dạng text.
6. Kiểm tra các script sources và CSP nonce/hash hoạt động theo dự kiến.
7. Kiểm tra thông tin người dùng khác/tenant khác không xuất hiện trong bootstrap.
8. Kiểm tra việc cache trang không trộn dữ liệu theo principal.

Một framework browser testing như Playwright có thể kiểm tra DOM sau khi HTML parser chạy; code minh họa:

```typescript
// Pseudocode/test skeleton: renderTestPage là fixture cần triển khai.
test("SSR data stays data", async ({ page }) => {
  const payload = {
    displayName: "</script><span>TEST_MARKER</span>",
  };

  await renderTestPage(page, payload);

  const value = await page.locator("#bootstrap").evaluate((el) => {
    return JSON.parse(el.textContent ?? "{}");
  });

  expect(value.displayName).toBe(payload.displayName);
  expect(await page.locator("span").filter({
    hasText: "TEST_MARKER"
  }).count()).toBe(0);
});
```

Ví dụ này chỉ kiểm tra test marker dưới dạng element `span`; trong hệ thống thật cần chọn marker, selectors và page fixtures sao cho không trùng với nội dung ứng dụng hợp lệ.

**Không lấy việc một chuỗi không tạo alert làm bằng chứng duy nhất an toàn XSS**. Cần kiểm tra DOM structure, output semantics và CSP violations/console behavior theo test design.

## 36. Test nhiều tầng: encoded data vẫn không được dùng làm code

Một bộ test end-to-end nên chia theo trust boundary:

| Ranh giới | Test đầu vào | Kỳ vọng |
| --- | --- | --- |
| HTTP/schema | Display name có dấu nháy và `<` | Được nhận nếu policy cho text |
| Database | Lưu qua parameter binding | Giá trị bảo toàn, không đổi SQL syntax |
| JSON endpoint | `application/json` | JSON.parse nhận đúng value |
| HTML script data | Chuỗi giống `</script>` | Không đóng element trước dự kiến |
| JS literal | Quote/backslash/newline | Không tạo thêm statement/expression |
| JS template literal | Text giống `${...}` | Không được xem như template source |
| HTML text | Ký tự markup trong value | Hiển thị như văn bản |
| HTML attribute | Quote/& và encoded text | Không tạo attribute mới |
| Event handler | Input handler-like | Không đi vào inline event source |
| URL href | Scheme ngoài allowlist | Reject trước navigation |
| CSS | Dynamic class/property | Property/value policy riêng |
| DOM rich HTML | Nếu hợp đồng hỗ trợ HTML | Sanitizer + Trusted Types khi cần |
| JSONP | Callback từ client | Không có arbitrary executable callback |
| `eval`/`Function` | JS-looking text | Không chạy như code |
| PostMessage | Message từ origin lạ | Reject origin/schema trước DOM |
| SSR cache | Tenant A/B | Không rò bootstrap data |
| Repeated encode | Text chứa `&lt;` | Giữ nguyên giá trị logic theo schema |
| Oversized input | Body hoặc bootstrap rất lớn | Reject/limit trước serialize |
| CSP | Inline scripts trong policy nghiêm | Không yêu cầu bật `unsafe-inline` |
| Browser versions | Unicode separators | Không syntax error theo support matrix |

**Một test chỉ nhìn HTTP 200 hoặc string đã “escape” là chưa đủ.** Kết quả cần đúng cả **giá trị dữ liệu, cấu trúc DOM và quyền truy cập**.

## 37. Case study: trang dashboard SSR với tên khách hàng và đơn hàng

Một nền tảng SaaS có dashboard hiển thị tên khách hàng, số đơn và danh sách activity. Backend Node.js render trang HTML và muốn truyền data tới JavaScript.

### 37.1. Thiết kế cũ

```javascript
// KHÔNG AN TOÀN: raw data được nối vào JavaScript/HTML source.
const html =
  "<script>window.bootstrap = {" +
  "name: '" + user.displayName + "'," +
  "count: " + user.orderCount +
  "};</script>";
```

Sai ở nhiều lớp:

1. `displayName` được nối vào **single-quoted JS string**.
2. Không xử lý dấu `'`, `\`, xuống dòng hoặc raw `<`.
3. HTML parser có thể xử lý thẻ đóng script trong data.
4. `orderCount` chưa được xác minh là number hợp lệ.
5. Query lấy user/order data cần tenant authorization.
6. Nếu script được chèn vào template với raw output, framework autoescaping có thể bị bỏ qua.
7. Nếu client dùng `innerHTML` sau đó, rủi ro có thể tiếp diễn.
8. Nếu trang SSR được cache chung, một tenant có thể nhận dữ liệu tenant khác.

### 37.2. Thiết kế mới: endpoint JSON (ưu tiên)

```text
GET /dashboard
  -> render HTML shell
  -> load /assets/dashboard.js (static JS)
  -> fetch /api/dashboard/bootstrap
       -> authenticate principal
       -> authorize tenant/orders
       -> typed DTO with bounded fields
       -> Content-Type: application/json
  -> render with textContent/framework text bindings
```

Ưu điểm:

- Không cần tạo JS source từ dữ liệu.
- HTML/JS parser boundaries đơn giản.
- Dễ áp CSP strict hơn.
- API có quyền, cache và logging riêng.

### 37.3. Nếu SSR cần bootstrap inline data

```javascript
const bootstrap = {
  displayName: validatedUser.displayName,
  orderCount: validatedOrderCount,
  theme: validatedTheme,
};

const safeLiteral = serializeJsonForHtmlScript(bootstrap);

// Template server sở hữu element:
// <script id="bootstrap" type="application/json">SAFE_LITERAL</script>
```

Frontend:

```javascript
const element = document.getElementById("bootstrap");
const bootstrapData = JSON.parse(element.textContent);

const nameEl = document.getElementById("customer-name");
nameEl.textContent = bootstrapData.displayName;
```

Những điểm cần bảo đảm:

- Data đã được chọn/authorized theo principal/tenant.
- Không trả secret token hoặc trường nội bộ không cần.
- Helper được đặt đúng **script text node**, không dùng làm attribute/HTML text.
- Static JS không gọi `eval`, không đưa displayName vào `innerHTML`.
- CSP/nonce nếu có inline executable scripts được cấu hình đúng.
- JSON/data block vẫn phải được HTML-safe serialize.
- Response/caching đúng scope user và tenant.

### 37.4. Một cách lưu trữ và render xuyên nhiều hệ thống

Giả sử tên khách hàng được nhập ở CRM, đi qua queue rồi được lưu trong database:

```text
CRM webhook
  -> JSON parser / schema
  -> parameterized DB insert
  -> background synchronization
  -> SaaS dashboard SSR bootstrap
  -> browser DOM render
```

Không bước nào trước đó biến `displayName` thành **“trusted JavaScript/HTML”**. Chỉ ở bước render data vào HTML/JS ta mới dùng encoder đúng context; nếu browser tiếp tục chuyển dữ liệu sang HTML sink, phải chọn text API hoặc sanitizer.

### 37.5. Acceptance tests

- Tên bình thường được hiển thị đúng.
- Tên có quote/dấu backslash, xuống dòng và Unicode vẫn bảo toàn.
- Tên chứa raw `<` hoặc chuỗi giống closing script không phá HTML structure.
- Data block parse JSON thành đúng values.
- Không có unintended DOM elements/event handlers/scripts từ input.
- `orderCount` chỉ là number hợp lệ theo schema; không nhận raw string JS expression.
- Tenant A không thấy user/order data của tenant B, kể cả trong View Source, network response hoặc cached SSR HTML.
- Unknown fields và payload quá lớn bị từ chối/giới hạn.
- Code không thêm `unsafe-inline`/`unsafe-eval` chỉ vì serialization.
- Regression tests chạy sau thay template engine/framework/SSR libraries.

## 38. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “`JSON.stringify` luôn đủ khi nhúng vào `<script>`” | HTML parser vẫn có raw-text closing tag boundary |
| “Chỉ escape dấu nháy JS là xong” | Còn backslash, control chars và HTML script tokenizer |
| “HTML escaping cũng đúng cho JS literal” | HTML entities trong script raw text không có cùng behavior |
| “Escaping `</script>` đúng chuỗi viết thường là đủ” | HTML parser có case/lexer states; escape mọi `<` trong data chắc chắn hơn |
| “`<script type=application/json>` không cần escaping” | Vẫn là HTML script element, parser tìm closing tag |
| “Một JS string đã escaped thì có thể đưa vào `innerHTML`” | Runtime string là data, DOM HTML sink cần policy riêng |
| “`textContent` cần JSON.stringify trước” | Text sink không parse markup; serialize thêm làm sai biểu diễn |
| “`setAttribute` luôn an toàn” | `onclick`, `href`, `style` và dynamic attribute name có semantics riêng |
| “JavaScript encoder làm `javascript:` URL an toàn” | URL scheme/destination cần URL policy |
| “`encodeURIComponent` thay JavaScript string encoding” | Percent-encoding cho URL component, không phải JS grammar |
| “Base64 là một sanitizer” | Decode rồi đưa vào sink nguy hiểm vẫn có rủi ro |
| “Template literal không cần escaping” | Source chứa backtick và `${...}` có ngữ nghĩa thực thi |
| “CSP thay output encoding” | Nonced script có thể vẫn chứa data interpolation sai |
| “Trusted Types bảo vệ mọi JavaScript source” | Hỗ trợ một tập DOM injection sinks, không thay serializer hoặc authz |
| “TypeScript chứng minh dữ liệu trong script an toàn” | Runtime values vẫn cần schema/serialization |
| “Dữ liệu đến từ database đã sạch” | Stored/second-order injection xảy ra ở sink mới |
| “Dùng JSONP an toàn vì data là JSON” | Callback wrapping là JavaScript source |
| “Encode càng nhiều lớp càng tốt” | Mỗi encoding cho parser riêng; double encoding gây sai dữ liệu |
| “Một lần escape đủ cho mọi output” | Mỗi sink như HTML, JS, CSS, URL, SQL cần xử lý riêng |
| “Trang không bật alert là không có XSS” | Cần kiểm tra DOM/side effects và browser behavior |
| “Script serialization an toàn nghĩa có thể public mọi data” | Quyền dữ liệu và cache privacy độc lập |

## 39. Checklist code review cho JavaScript encoder

1. Đầu vào nào đi vào **JS source** và tại sao không truyền dưới dạng runtime JSON/data?
2. Có thể thay inline script bằng **static JS + `application/json` endpoint** không?
3. Nếu cần inline data, serializer có tạo **full JSON literal** thay vì fragment không?
4. Có escape raw `<` ở **HTML `<script>` data** để ngăn early closing tag không?
5. Có chính sách xử lý `>`/`&`, U+2028/U+2029 theo compatibility không?
6. Có test việc bảo toàn value khi parse JSON sau encoding không?
7. Có lồng kết quả `JSON.stringify` vào **dấu nháy JS viết sẵn** không?
8. Có đặt data vào template literal source hoặc dynamic expression không?
9. Có inline event handlers như `onclick`/`onload` được ghép từ input không?
10. Có `eval`, `new Function`, string-based `setTimeout` hoặc dynamic import source từ input không?
11. Có URL `href`/`src`/`javascript:` do user chọn mà chưa parse/allowlist không?
12. Có nhầm `encodeURIComponent` hoặc Base64 với JS encoder không?
13. Có dùng `textContent` khi cần text, tránh `innerHTML` và `document.write` không?
14. Có rich HTML được sanitize theo policy và Trusted Types nếu phù hợp không?
15. Khi dùng HTML attributes, có HTML attribute encoding hoặc DOM setter đúng không?
16. Có đang rely vào template autoescaping cho script context mà chưa kiểm tra không?
17. Có bảo đảm `<script type=application/json>` vẫn được HTML-safe serialize không?
18. Framework SSR/hydration serializer có được duy trì và test trên version thực tế không?
19. Khi dữ liệu đi qua DOM/URL/CSS/SQL sink sau đó, có bảo vệ riêng theo sink không?
20. Có dùng data-only DTO thay vì serialize arbitrary object có getters/`toJSON` không?
21. Có giới hạn body size, nesting depth, response bytes và serialization cost không?
22. Có xử lý `undefined`, `BigInt`, cycles, nonfinite numbers theo schema rõ không?
23. Có authentication/authorization và kiểm soát PII/secrets trước khi đưa data tới browser không?
24. Có cache headers và tenant/user partitioning phù hợp với SSR/JSON response không?
25. CSP có được cấu hình đúng, không tự nới `unsafe-inline`/`unsafe-eval` không?
26. Có browser tests cho quote, backslash, newline, raw `<` và closing script strings không?
27. Có test HTML DOM structure không bị tạo thêm node/script khi gặp input đặc biệt không?
28. Có test U+2028/U+2029 và Unicode khác trên support matrix không?
29. Có ngăn JSONP/dynamic callback JavaScript source ở các legacy endpoints không?
30. Có kiểm thử lỗi parser/serializer **fail closed** thay vì fallback sang raw output không?
31. Có audit về template/SSR changes sau dependency upgrades không?
32. Có tránh log raw HTML/JSON chứa sensitive user data không?
33. Nếu dùng `postMessage`/WebView, có origin/schema/bridge permission policy không?
34. Có phân biệt **encoded representation** với **giá trị logic sau parse** khi debug không?
35. Có người phụ trách các helper đặt tên theo context như `serializeJsonForHtmlScript`, `renderText` và `validateUrl` không?

## 40. Ghi nhớ

**JavaScript encoder** không chỉ là thay dấu nháy trong chuỗi. Khi đưa dữ liệu từ server vào **JavaScript source**, bạn phải đảm bảo nó trở thành **một literal dữ liệu đúng cú pháp**. Khi source đó nằm trong **HTML `<script>`**, còn phải bảo vệ **HTML raw-text parser**: `JSON.stringify` không tự đủ nếu dữ liệu chứa raw `<`; một **HTML-safe JSON serializer** nên escape `<` thành `\u003C`, có thể thêm `>`, `&` và U+2028/U+2029 theo policy.

**Thiết kế an toàn hơn** là không tạo JavaScript code từ input: dùng **static JS + JSON endpoint**, `<script type="application/json">` với HTML-safe serialization khi cần SSR, `textContent` cho text và `addEventListener` cho handlers. **Đừng dùng encoding để hợp thức hóa `eval`, inline event attributes hoặc `javascript:` URLs.**

Mọi encoding đều có **ngữ cảnh đích**. Dữ liệu đã được đưa an toàn vào JS string vẫn có thể thành XSS khi dùng `innerHTML`, thành URL misuse khi đặt vào `href`, hoặc thành SQL injection nếu nối vào query. Hãy mã hóa ở **từng sink**, giữ schema/authorization/resource limits độc lập và kiểm thử trình duyệt thật cho script boundaries.

Mô hình cần nhớ: **untrusted value → data-only DTO → serializer đúng context → HTML/JS parser → runtime data → sink-specific API/policy**. Mục tiêu là để dữ liệu vẫn là dữ liệu qua mọi tầng parser, không bao giờ âm thầm trở thành cú pháp điều khiển hoặc quyền thực thi.





