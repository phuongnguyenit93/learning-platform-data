# CSS encoder: mã hóa dữ liệu đúng ngữ cảnh CSS để phòng chống injection

## 1. CSS encoder là gì và giải quyết vấn đề nào?

**CSS encoder** là công cụ hoặc hàm biến đổi dữ liệu thành **chuỗi ký tự hợp lệ cho một vị trí cú pháp cụ thể của CSS**, để dữ liệu không vô tình trở thành dấu phân cách, selector, property, declaration, rule hoặc cú pháp điều khiển mới.

Giả sử trang hồ sơ muốn hiển thị một biệt danh trong pseudo-element:

~~~css
.profile-name::before {
  content: "Tên người dùng";
}
~~~

Nếu server ghép trực tiếp biệt danh do người dùng nhập vào một CSS string:

~~~javascript
// ANTI-PATTERN: user data được nối thành CSS source.
const rule =
  '.profile-name::before { content: "' +
  profile.displayName +
  '"; }';
~~~

một dữ liệu chứa dấu nháy, dấu đóng declaration hoặc ký tự đặc biệt có thể **thoát khỏi CSS string** và làm thay đổi cú pháp phần còn lại của stylesheet. Nếu đoạn CSS được nhúng vào HTML, còn có thêm **HTML parsing boundary** phải bảo vệ.

Ngược lại, với yêu cầu “chọn thẻ CSS theo một ID”, dữ liệu lại nằm trong **CSS identifier/selector context**:

~~~javascript
const element = document.querySelector(
  "#" + CSS.escape(userProvidedId)
);
~~~

`CSS.escape()` là API của trình duyệt để serialize một chuỗi thành **CSS identifier** có thể dùng trong selector. Nó **không phải** hàm chung cho mọi CSS string, URL hay declaration.

**Thông điệp chính:** CSS có nhiều ngữ cảnh khác nhau. Một phép mã hóa đúng cho **selector identifier** không tự đúng cho **quoted CSS string**, **URL**, **property name**, **property value**, **HTML attribute** hoặc **JavaScript string** chứa CSS.

Bài **“CSS encoder”** thuộc chương **“Output encoding”**, module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như truy vấn, lệnh hay cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Nội dung cũng bao gồm parameterization, output encoding và phòng vệ theo đúng context. CSS encoder áp dụng trực tiếp nguyên tắc đó tại **ranh giới dữ liệu → CSS parser**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **CSS identifier, CSS string, URL token, property name, property value và rule body**.
2. Dùng đúng `CSS.escape()` khi tạo selector/identifier động, và biết lúc nào không nên dùng.
3. Hiểu CSS escape sequences, hex escapes, ký tự kết thúc escape và các lỗi double-encoding.
4. Nhận biết **CSS injection**, style injection, nguy cơ gọi tài nguyên ngoài và rò dữ liệu qua CSS.
5. Phân biệt **CSS encoding**, **HTML escaping**, **URL encoding**, **input validation**, **CSS sanitization** và CSP.
6. Ưu tiên DOM/CSSOM APIs và allowlist thay vì ghép raw CSS strings.
7. Thiết kế workflow an toàn cho màu sắc, theme, class, selector, background image và CSS custom properties.
8. Kiểm thử browser parsing, stylesheet boundaries và các trường hợp kết hợp HTML + CSS + JavaScript.

## 2. Mô hình nguy cơ: dữ liệu bị hiểu như cú pháp CSS

CSS có cú pháp riêng:

~~~css
.card[data-state="active"] {
  color: #123456;
  background-image: url("/assets/pattern.svg");
  content: "Thông báo";
}
~~~

Trong ví dụ có nhiều “vị trí đặt dữ liệu”:

| Vị trí | Ví dụ | Biện pháp ưu tiên |
| --- | --- | --- |
| Identifier | `#user-id`, `.class-name` | `CSS.escape` hoặc identifier allowlist |
| Quoted CSS string | `content: "text"` | CSS string encoder + output context phù hợp |
| Property name | `color: ...` | Allowlist properties do code định nghĩa |
| Property value | `color: #123456` | Type/schema allowlist, hạn chế token grammar |
| URL-bearing value | `url("...")` | URL validation + CSS string quoting/encoding |
| Selector expression | `[data-x="value"]` | CSS string quoting/escaping hoặc `CSS.escape` đúng vị trí |
| Entire selector/rule | `.x { ... }` | Không nhận raw CSS không tin cậy; trusted templates |
| CSS custom property | `--brand-color: ...` | Validate theo **sink cuối** sử dụng `var()` |
| HTML `style` attribute | `style="color:..."` | Không ghép raw; DOM style API/allowlist + HTML attribute escaping nếu serialize |
| `<style>` element | CSS source bên trong HTML | Không interpolate input trực tiếp; chú ý HTML raw-text parser |

Mỗi context có quy tắc riêng vì **cùng ký tự** có thể là dữ liệu ở nơi này nhưng là syntax ở nơi khác.

### 2.1. CSS injection không đồng nhất với JavaScript execution

CSS injection thường cho phép attacker **thay đổi cách hiển thị**, **tạo các network resource loads** theo thuộc tính/hỗ trợ trình duyệt hoặc **khai thác các side channels**. Nó không mặc định cho phép chạy JavaScript trong trình duyệt hiện đại.

Tuy nhiên, nếu CSS được tạo trong một HTML `style` attribute hoặc `<style>` element bằng string concatenation, có thể đồng thời xuất hiện **HTML injection/XSS**. Ngoài ra, một số bối cảnh legacy, CSS processors và thư viện có behavior riêng cần đánh giá.

Không đánh đồng “CSS injection = luôn là RCE”, nhưng cũng không coi CSS là định dạng vô hại.

## 3. Trust boundary: từ user input đến CSS parser

~~~mermaid
flowchart TD
    A["User input / DB / webhook / AI output"] --> B["Untrusted value"]
    B --> C{"Value cần dùng để làm gì?"}
    C -->|Selector identifier| D["Validate + CSS.escape"]
    C -->|Text content| E["DOM textContent thay vì CSS nếu có thể"]
    C -->|CSS value| F["Typed allowlist / strict grammar"]
    C -->|URL| G["Trusted URL policy + scheme/origin check"]
    D --> H["Trusted CSS/DOM operation"]
    E --> H
    F --> H
    G --> I["CSS string quoting nếu cần url()"]
    I --> H
    H --> J["Browser CSS parser"]
    K["HTML attribute / style element / JS"] -. "Thêm encoding ở parser ngoài" .-> H
    L["Untrusted full CSS source"] -. "Không coi là value" .-> J
~~~

Mục tiêu là không để một input từ request, DB hoặc API ngoài trở thành **quyền viết stylesheet** ngoài phần chức năng đã cho phép.

### 3.1. “Dữ liệu lấy từ DB” vẫn có thể không tin cậy

Một nickname đã lưu trong database có thể do người dùng nhập trước đó. Khi đọc ra để ghép CSS, nó vẫn là dữ liệu không tin cậy **ở vị trí output mới**. Encoding phải được chọn tại **sink** chứ không mặc định rằng “đã validate lúc lưu” đủ cho mọi định dạng.

### 3.2. Không có “encode một lần cho tất cả sink”

Input có thể đi qua chuỗi:

~~~text
HTTP JSON
  -> database
  -> JavaScript string
  -> HTML attribute
  -> CSS declaration
  -> URL parser
  -> network request
~~~

Một chuỗi không thể được coi “đã an toàn” cho mọi tầng chỉ vì đã escape `<` hoặc `'`. Cần xác định **parser tiếp theo sẽ diễn giải bytes nào**.

## 4. CSS identifier là gì?

Một identifier xuất hiện trong selector classes/IDs, tên custom properties, keyframes hoặc nhiều thành phần CSS grammar. Các ký tự số ở đầu, khoảng trắng, dấu chấm, dấu hai chấm, dấu nháy hoặc ký tự cú pháp khác có thể làm thay đổi cách CSS parser đọc selector.

Ví dụ người dùng đặt một tag ID:

~~~text
2026:report.item
~~~

Ghép trực tiếp:

~~~javascript
// ANTI-PATTERN: ID trở thành selector source.
const result = document.querySelector(
  "#" + userId
);
~~~

Selector `#2026:report.item` không có nghĩa literal ID “2026:report.item”. Nó có thể sai cú pháp hoặc được phân tích thành nhiều phần selector.

Hướng đúng nếu buộc phải dùng selector:

~~~javascript
const result = document.querySelector(
  "#" + CSS.escape(userId)
);
~~~

`CSS.escape(userId)` tạo serialization phù hợp cho **một identifier**, giữ giá trị đại diện cho ID literal trong selector.

### 4.1. Khi không cần selector, đừng dựng selector

Nếu chỉ cần tìm phần tử theo ID, dùng:

~~~javascript
const element = document.getElementById(userId);
~~~

`getElementById` nhận **ID string**, không phân tích chuỗi như CSS selector. Không cần `CSS.escape` cho argument của API này. Tất nhiên, `userId` vẫn cần được validate về type/length và quyền khi nó đại diện resource nhạy cảm.

### 4.2. CSS.escape không phải “sanitize HTML”

`CSS.escape` không biến string thành HTML-safe text hoặc HTML attribute-safe value. Nếu sau đó ghép kết quả vào `innerHTML`, vẫn còn **HTML parsing boundary**. Dùng DOM methods hoặc HTML contextual escaping tương ứng thay vì coi CSS.escape là bộ lọc đa năng.

## 5. CSS.escape() trong trình duyệt: dùng đúng chỗ

Theo API CSSOM, `CSS.escape()` serialize một string để dùng như **CSS identifier**.

~~~javascript
const externalId = "a:b.c";
const selector = "#" + CSS.escape(externalId);
const node = document.querySelector(selector);
~~~

Ví dụ khác với tên class:

~~~javascript
const rawClassToken = "topic:security";
const nodes = document.querySelectorAll(
  "." + CSS.escape(rawClassToken)
);
~~~

### 5.1. Validate trước khi encode

~~~javascript
function findByExternalId(rawId) {
  if (typeof rawId !== "string" ||
      rawId.length < 1 ||
      rawId.length > 128) {
    throw new Error("INVALID_ELEMENT_ID");
  }

  return document.querySelector(
    "#" + CSS.escape(rawId)
  );
}
~~~

Vì một identifier rỗng có thể tạo selector không hợp lệ khi ghép với `#`, validate **non-empty** ngay cả khi đã escape.

### 5.2. CSS.escape không xác định **có được truy cập phần tử hay không**

Nếu selector đại diện một resource hoặc admin control, `CSS.escape` chỉ làm đúng cú pháp. Nó không phải authorization, không ẩn DOM nhạy cảm hoặc hạn chế một selector chạm phần tử ngoài phạm vi nghiệp vụ.

### 5.3. Nếu runtime không có CSS.escape

`CSS.escape` tồn tại trong nhiều môi trường trình duyệt hiện đại, nhưng **không nên mặc định Node.js server hoặc mọi embedded runtime đều có API này**. Trên server có thể dùng một thư viện/polyfill **đã được review theo thuật toán CSSOM serialize identifier**, hoặc thiết kế interface chỉ nhận enum/class token từ allowlist. Không tự “sửa nhanh” bằng một regex loại vài ký tự.

## 6. CSS.escape không dùng cho full selector hay rule

Giả sử input là:

~~~text
.card[data-x="a"]
~~~

`CSS.escape(input)` sẽ biến **cả chuỗi** thành một identifier literal, không giữ ý nghĩa selector đã có. Đó có thể là đúng khi user muốn một **tên class literal** trùng văn bản này, nhưng **không phải** khi caller được phép truyền full CSS selector.

Không nên cho user nhập arbitrary selector trong các chức năng thông thường. Nếu sản phẩm cần cho chọn một phần tử, hãy dùng model hạn chế như:

~~~json
{
  "target": "profileCard",
  "state": "highlighted"
}
~~~

Backend/frontend ánh xạ `target` và `state` sang **selectors/classes cố định** do ứng dụng kiểm soát.

### 6.1. Dùng fixed selector + dynamic identifier

~~~javascript
const id = userProvidedId;
const selector = ".profile-card#" + CSS.escape(id);
~~~

`".profile-card#"` là CSS syntax do code quyết định, `id` được encode cho vị trí identifier.

### 6.2. Không để user chọn pseudo-class/function tùy ý

Client không nên cấp raw `:has(...)`, `:not(...)` hoặc `[attr^=...]` nếu business chỉ yêu cầu chọn một object ID. Một full selector có thể có scope matching hoặc query-cost vượt dự kiến. `CSS.escape` cũng không sửa được parser expression đã được chấp nhận làm whole selector.

## 7. CSS string là một ngữ cảnh khác

Trong CSS:

~~~css
.badge::after {
  content: "Đã lưu";
}
~~~

Giá trị giữa `"..."` là một **CSS string token**. Dấu nháy, backslash và newline có vai trò trong grammar. Chỉ dùng `CSS.escape` ở đây không phải cách mã hóa đúng theo contract; cần một **CSS string encoder** tương ứng.

Ví dụ raw concatenation:

~~~javascript
// ANTI-PATTERN: untrusted text trong string literal.
const css =
  '.badge::after { content: "' +
  userText +
  '"; }';
~~~

Nếu chuỗi chứa `"` hoặc backslash và những ký tự khác, nó có thể kết thúc/biến đổi string token.

### 7.1. Tạo quoted CSS string bằng escaping đúng grammar

Một **helper minh họa** cho CSS double-quoted string, không thay thư viện được kiểm chứng khi production có yêu cầu phức tạp:

~~~javascript
function cssDoubleQuotedString(value) {
  if (typeof value !== "string" || value.length > 200) {
    throw new Error("INVALID_CSS_TEXT");
  }

  let result = '"';

  for (const character of value) {
    const codePoint = character.codePointAt(0);

    if (codePoint === 0) {
      // Thay NUL bằng U+FFFD theo chính sách ứng dụng.
      result += "\\fffd ";
    } else if (character === '"' || character === "\\") {
      result += "\\" + character;
    } else if (
      codePoint < 0x20 ||
      codePoint === 0x7f ||
      codePoint === 0x2028 ||
      codePoint === 0x2029
    ) {
      // Hex escape + dấu cách kết thúc escape sequence.
      result += "\\" + codePoint.toString(16) + " ";
    } else {
      result += character;
    }
  }

  return result + '"';
}

const rule =
  ".badge::after { content: " +
  cssDoubleQuotedString(userText) +
  "; }";
~~~

Những điểm cần biết:

- Hàm nhận một **giá trị string**, và tự thêm dấu nháy bao quanh.
- `"` và `\` được escape để không kết thúc hoặc biến đổi CSS string.
- Control chars, newline, CR và form feed được hex-escape, tránh **line continuation** và invalid string handling.
- Một dấu cách sau hex escape là **terminator**; CSS parser có thể tiêu thụ dấu cách đó và nó không nhất thiết trở thành khoảng trắng trong giá trị.
- NUL được thay bằng replacement char theo policy, vì CSS parsing/serialization của NUL có behavior đặc biệt.
- Với dữ liệu có unpaired surrogate, encoding/Unicode behavior cần test đúng runtime; ứng dụng có thể reject malformed text trước khi tới đây.
- **Giới hạn 200 UTF-16 code units** là minh họa, không phải luật chung cho mọi hệ thống.

Nếu thực sự chỉ cần hiển thị text, cách đơn giản hơn là **dùng DOM `textContent`**, không cần tạo CSS rule.

### 7.2. CSS string encoder không biến text thành CSS property value bất kỳ

Một CSS string literal không thể thay thế cho mọi property grammar. Ví dụ `color: "red"` không tương đương `color: red`. Không lấy đầu ra của `cssDoubleQuotedString` để cấp cho mọi CSS property mà không kiểm schema.

## 8. CSS escape sequences và hex escapes

CSS cho phép escape một số ký tự bằng backslash. Có hai hình thức thường gặp:

1. **Simple escape:** backslash + một ký tự phù hợp, ví dụ trong string `\"` biểu diễn dấu nháy.
2. **Hex escape:** backslash + 1 đến 6 hex digits, có thể thêm whitespace để kết thúc.

Ví dụ:

~~~css
/* Cả hai biểu diễn dưới đây có thể tạo chuỗi "A". */
.example::before { content: "\41"; }
.example::after  { content: "\000041"; }
~~~

### 8.1. Vì sao phải phân tách hex escape?

Giả sử muốn biểu diễn ký tự `1` rồi đến chữ `a` trong identifier. Cách biểu diễn sai:

~~~css
/* \31a có thể bị đọc là một escape hex dài hơn,
   không phải chữ '1' rồi chữ 'a'. */
#\31a { color: red; }
~~~

Cách tách:

~~~css
/* Whitespace sau \31 kết thúc escape;
   parser tiêu thụ whitespace terminator. */
#\31 a { color: red; }
~~~

**Đừng tự nối hex escapes** mà không xử lý ký tự kế tiếp. Một CSS encoder chuẩn phải làm đúng **escape terminators** và Unicode rules.

### 8.2. CSS escape không phải URL percent encoding

CSS `\20` có thể biểu diễn một code point trong CSS grammar; URL `%20` biểu diễn byte encoding cho URL. Chúng phục vụ **hai parser khác nhau**. Trong một `url()` có thể phải xử lý URL encoding/validation trước, rồi CSS string quoting ở lớp ngoài.

### 8.3. “Chỉ escape dấu nháy” là thiếu

Một regex thay `"` thành `\"` nhưng bỏ qua backslash, newline hoặc CSS parsing rules có thể sai trong nhiều tình huống. Cần dùng encoder context-aware hoặc structured APIs thay vì tự làm bằng vài phép `replace`.

## 9. CSS property names: allowlist thay vì encode tùy ý

Trong một CSS declaration:

~~~css
.card {
  color: #123456;
}
~~~

`color` là **tên property**. Nếu user được phép chỉ định property tùy ý, họ có thể kích hoạt những tính năng không nằm trong mục đích thiết kế, kể cả properties có thể tải tài nguyên ngoài hoặc thay đổi bố cục quan trọng.

Anti-pattern:

~~~javascript
// ANTI-PATTERN: client quyết định tên property và value.
element.style.setProperty(
  requestBody.property,
  requestBody.value
);
~~~

`setProperty` tránh việc nối raw declaration text, nhưng **không kiểm quyền nghiệp vụ** của tên property/value. Nó cũng không phải một CSS sanitizer.

### 9.1. Allowlist property cụ thể

~~~javascript
const ALLOWED_STYLE_PROPERTIES = Object.freeze({
  highlightColor: "background-color",
  textColor: "color",
});

function applyStyleOption(element, option, value) {
  if (!Object.hasOwn(ALLOWED_STYLE_PROPERTIES, option)) {
    throw new Error("UNSUPPORTED_STYLE_OPTION");
  }

  const cssProperty = ALLOWED_STYLE_PROPERTIES[option];
  const safeValue = validateColorValue(value);

  element.style.setProperty(cssProperty, safeValue);
}
~~~

`validateColorValue` cần được triển khai theo business policy, ví dụ ở mục tiếp theo.

### 9.2. Tránh arbitrary CSS custom property names

Custom properties bắt đầu bằng `--` và là identifiers đặc biệt trong CSS. Chỉ dùng những tên do code quy định như `--brand-color`, không để client tự chọn tên `--anything` rồi ghi vào global `:root` hoặc nhiều components.

## 10. CSS property values: validation theo miền giá trị

**Đây là một trong những điểm hay bị nhầm:** output encoding cho CSS string **không đủ** để làm mọi CSS value an toàn. Nhiều property nhận **cú pháp phức tạp** như function calls, lists, URLs, variables hoặc numeric expressions.

Ví dụ:

~~~javascript
// Có thể tránh raw declaration parsing, nhưng vẫn
// nhận quá nhiều khả năng nếu value hoàn toàn tự do.
element.style.background = userInput;
~~~

Nếu yêu cầu thực tế chỉ là chọn màu nền, hãy hạn chế user trong **palette tokens** hoặc cú pháp màu sắc đơn giản.

### 10.1. Allowlist palette token

~~~javascript
const THEME_COLORS = Object.freeze({
  ocean: "#1D4ED8",
  forest: "#166534",
  sunset: "#C2410C",
});

function chooseThemeColor(token) {
  if (typeof token !== "string" ||
      !Object.hasOwn(THEME_COLORS, token)) {
    throw new Error("INVALID_THEME_COLOR");
  }
  return THEME_COLORS[token];
}

element.style.setProperty(
  "background-color",
  chooseThemeColor(requestBody.color)
);
~~~

Client chỉ chọn **một enum nghiệp vụ**. Nó không được trực tiếp cung cấp CSS grammar.

### 10.2. Nếu thật sự cần nhập mã hex

~~~javascript
function validateColorValue(value) {
  if (typeof value !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new Error("INVALID_COLOR");
  }
  return value;
}

element.style.color = validateColorValue("#123ABC");
~~~

Biểu thức cho phép **chính xác 6 hex digits** và không có spaces, `url()`, `var()` hoặc declarations khác. Đây là thiết kế cố tình giới hạn tính năng; nếu cần alpha/HSL/lab, xây parser/schema tương ứng và test nhiều browser.

### 10.3. Kích thước và đơn vị

Nếu UI cho chỉnh margin theo pixel, tốt hơn nhận số nguyên rồi server/frontend quyết định đơn vị:

~~~javascript
function safeSpacingPx(value) {
  if (!Number.isInteger(value) || value < 0 || value > 64) {
    throw new Error("INVALID_SPACING");
  }
  return String(value) + "px";
}

element.style.marginTop = safeSpacingPx(requestBody.spacing);
~~~

Không nhận chuỗi như `"10px !important; ..."` từ client nếu business chỉ cần integer.

## 11. CSS URL là một trust boundary riêng

CSS hỗ trợ URLs trong nhiều thuộc tính và constructs:

~~~css
.card {
  background-image: url("/assets/background.svg");
}
~~~

Một giá trị URL không tin cậy có thể gây **resource request đến một địa chỉ bên ngoài**. Trong một số ứng dụng, CSS requests có thể lộ ngữ cảnh hoặc hỗ trợ các kỹ thuật style-based data exfiltration. Chính sách cần kiểm **URL scheme, origin/host, đường dẫn tài nguyên, độ dài và ai có quyền tham chiếu asset**.

### 11.1. CSS-quote URL không tự làm URL được phép

~~~javascript
// Chỉ quote URL thành CSS string vẫn có thể cho request
// tới host chưa được phê duyệt.
const css =
  "background-image: url(" +
  cssDoubleQuotedString(userUrl) +
  ");";
~~~

Cách viết trên có thể **giữ nguyên CSS syntax** nhưng vẫn gây request tới `userUrl`. Cần URL allowlist **trước** khi serialize thành CSS.

### 11.2. Ưu tiên server-generated asset URL

Thay vì chấp nhận full URL:

~~~json
{"background_url": "https://some-host.example/image.png"}
~~~

có thể nhận:

~~~json
{"background_asset_id": "asset_123"}
~~~

Backend xác minh tenant/asset ownership và tạo URL theo trusted media routing. Frontend nhận **đường dẫn từ server contract**; không được dùng path để bỏ qua signed URL, authorization hay CSP.

### 11.3. URL policy với constructor URL

Ví dụ policy chỉ cho tải ảnh từ origin cố định:

~~~javascript
function approvedImageUrl(rawUrl) {
  if (typeof rawUrl !== "string" ||
      rawUrl.length < 1 ||
      rawUrl.length > 2048) {
    throw new Error("INVALID_IMAGE_URL");
  }

  const base = "https://media.example.org";
  let parsed;

  try {
    parsed = new URL(rawUrl, base + "/");
  } catch {
    throw new Error("INVALID_IMAGE_URL");
  }

  if (parsed.protocol !== "https:" ||
      parsed.origin !== base ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new Error("DISALLOWED_IMAGE_URL");
  }

  // Demo: trong hệ thống thật có thể cần ký/authorize asset ID.
  return parsed.href;
}

function setApprovedBackground(el, rawUrl) {
  const href = approvedImageUrl(rawUrl);

  // URL đã qua policy; quoted CSS string tránh CSS grammar break.
  el.style.backgroundImage =
    "url(" + cssDoubleQuotedString(href) + ")";
}
~~~

**Lưu ý:**

- `new URL` làm **parse/resolve URL**, không phải cơ chế kiểm quyền tự thân.
- So sánh `origin` theo contract chặn một số cách nhầm hostname như `media.example.org.attacker.invalid`.
- Không dùng `startsWith("https://media.example.org")` trên raw string để kiểm host.
- Nếu server tiếp tục **fetch URL** từ phía backend, còn phải đánh giá SSRF, DNS/IP resolution, redirects và network egress riêng.
- Code minh họa sử dụng origin `media.example.org` như tên giả định; không đại diện service thật.
- Data URLs, `blob:` hoặc những schemes khác không thuộc policy này; không thêm chỉ vì browser cho phép.

## 12. URL component encoding khác CSS string encoding

Nếu URL chứa một giá trị tìm kiếm do user cung cấp:

~~~javascript
const url = new URL(
  "/media/search",
  "https://media.example.org"
);
url.searchParams.set("q", userQuery);
~~~

`URLSearchParams` encode dữ liệu **theo query component context**. Không tự ghép `"&q=" + userQuery` rồi cho rằng CSS escaping sau đó sẽ sửa URL.

Sau khi tạo URL hợp lệ:

~~~javascript
element.style.backgroundImage =
  "url(" +
  cssDoubleQuotedString(url.href) +
  ")";
~~~

Lúc này có **hai lớp riêng**:

1. `URLSearchParams` xử lý giá trị query trong URL.
2. `cssDoubleQuotedString` xử lý URL string được đặt trong CSS `url(...)`.

Cả hai không thay **authorization** với nội dung được fetch. Không cố dùng `encodeURIComponent` cho **toàn bộ URL**, vì nó sẽ encode cả separators mà trình duyệt cần để hiểu URL.

## 13. CSSOM: tránh ghép raw CSS source nếu có thể

Browser có DOM/CSSOM APIs hỗ trợ thao tác style dưới dạng property/value:

~~~javascript
const element = document.getElementById("preview");
element.style.color = "#123456";
element.style.marginTop = "12px";
~~~

Cách này tránh tự viết dấu `{`, `}`, `;`, tên selector và nhiều phần grammar khác. Tuy vậy, **CSSOM không phải bộ lọc nghiệp vụ**: một property được phép nhận URL vẫn có thể dùng URL chưa qua policy.

### 13.1. Dùng classList cho biến thể giao diện

~~~javascript
const STATES = Object.freeze({
  normal: "state-normal",
  warning: "state-warning",
  success: "state-success",
});

function setCardState(card, inputState) {
  if (!Object.hasOwn(STATES, inputState)) {
    throw new Error("INVALID_STATE");
  }

  card.classList.remove(
    "state-normal", "state-warning", "state-success"
  );
  card.classList.add(STATES[inputState]);
}
~~~

Ở đây code quyết định **tên class và rules**, client chỉ chọn enum. `classList.add` nhận class token, không phân tích input như entire selector. Nếu token có spaces, DOM API có thể ném lỗi; với fixed literal mapping điều đó được kiểm soát.

### 13.2. Không đánh đồng style API và value sanitization

~~~javascript
// ANTI-PATTERN nếu user được quyền viết mọi CSS property/value:
element.style.cssText = userCssText;
~~~

`cssText` parse cả **declaration list**. Nếu nhận raw CSS, bạn đã mở rộng quyền của user thành khả năng thay nhiều properties ngoài yêu cầu. Dùng allowlist và typed setters.

## 14. Stylesheet APIs: insertRule vẫn nhận CSS source

Một số ứng dụng tạo rule động:

~~~javascript
const sheet = document.styleSheets[0];
sheet.insertRule(
  ".item { color: #123456; }",
  sheet.cssRules.length
);
~~~

`insertRule` nhận **CSS rule text**, không phải “safe parameterized style API”. Nếu ghép untrusted string vào selector, value hoặc rule body, cần đúng context và validation.

### 14.1. Identifier động nhưng declarations cố định

~~~javascript
function addHighlightRule(sheet, rawId) {
  if (typeof rawId !== "string" ||
      rawId.length < 1 || rawId.length > 80) {
    throw new Error("INVALID_ID");
  }

  const selector = "#" + CSS.escape(rawId);
  const rule = selector + " { outline: 2px solid #2563eb; }";

  sheet.insertRule(rule, sheet.cssRules.length);
}
~~~

Ở đây **CSS structure và property/value đều cố định**; chỉ ID được escape. Không thêm raw `requestBody.declarations` vào rule.

### 14.2. `CSSStyleSheet.replaceSync` cũng là CSS source sink

`replaceSync(cssSource)` hoặc `<style>.textContent = cssSource` sẽ parse CSS source đầy đủ. Dù không dùng `innerHTML`, injection vào CSS grammar vẫn có thể xảy ra nếu tạo `cssSource` bằng raw string concatenation.

## 15. CSS custom properties và var(): sink bị dời đi

CSS variables/custom properties có vẻ chỉ giữ một chuỗi token:

~~~css
.card {
  --user-choice: #1d4ed8;
  color: var(--user-choice);
}
~~~

Nhưng giá trị ở `--user-choice` có thể được **substitute vào property khác**. Vì vậy **đặt input vào custom property không tự mã hóa an toàn**.

### 15.1. Ngữ cảnh sử dụng cuối quyết định policy

~~~css
.hero {
  background-image: var(--hero-image);
}
~~~

Nếu input được dùng để tạo `--hero-image` và sink cuối là `background-image`, nó vẫn cần **URL/image grammar và asset policy**. Không coi `setProperty("--hero-image", value)` là phép lọc an toàn.

### 15.2. Hạn chế property names và typed values

~~~javascript
function setBrandColor(element, userColor) {
  const hex = validateColorValue(userColor);

  // Tên custom property là literal do app kiểm soát.
  element.style.setProperty("--brand-color", hex);
}
~~~

Nếu `--brand-color` chỉ được dùng trong color-bearing properties theo trusted stylesheet, policy hex giúp giới hạn. Nhưng nếu cùng variable được reuse ở một nơi khác như `content` hoặc `background-image`, cần xem lại thiết kế.

### 15.3. CSS @property và typed custom properties

Một số trình duyệt hỗ trợ khai báo typed custom properties bằng CSS `@property`, ví dụ yêu cầu color syntax. Đây là một công cụ để **ràng buộc loại giá trị ở CSS engine**, nhưng browser support và semantics cần kiểm tra theo deployment; không nên dùng nó làm **lớp validation duy nhất** cho operation nghiệp vụ.

## 16. HTML style attribute: nhiều parser lồng nhau

HTML:

~~~html
<div style="color: #123456">...</div>
~~~

Ở đây có ít nhất hai tầng:

1. HTML parser đọc **attribute value**.
2. CSS parser diễn giải **declaration list** bên trong attribute.

Nếu server template tạo HTML bằng cách nối:

~~~javascript
// ANTI-PATTERN: HTML attribute và CSS đều do raw string thao túng.
const html =
  '<div style="color: ' + userColor + '">Preview</div>';
~~~

thì phải bảo vệ **cả HTML attribute và CSS property value**, không chỉ dấu nháy HTML.

### 16.1. Hướng tốt hơn: DOM style API

~~~javascript
const preview = document.createElement("div");
preview.textContent = "Preview";
preview.style.color = validateColorValue(userColor);
container.append(preview);
~~~

Không tự xây HTML string, không tạo nơi user có thể chèn thêm attributes hoặc CSS declarations.

### 16.2. Nếu bắt buộc server-render HTML

Server cần:

1. Validate CSS value theo property contract (ví dụ `^#[0-9A-Fa-f]{6}$`).
2. Tạo **declaration cố định** từ những giá trị đã validate.
3. HTML attribute-escape **kết quả cuối cùng** khi đưa vào `style="..."`.
4. Không cho client đổi property name hoặc thêm raw `;` declarations.
5. Ưu tiên template engine có autoescaping đúng HTML attribute context.

**HTML encoding không thay CSS validation.** Một chuỗi có thể không phá HTML attribute nhưng vẫn chứa CSS declarations khác nếu code cấp raw CSS value cho toàn attribute.

## 17. `<style>` element: nguy cơ HTML raw-text boundary

Với HTML document được tạo ở server, nội dung `<style>` là **HTML raw-text content**. Ngay cả khi CSS parser nghĩ dữ liệu nằm trong quoted CSS string, HTML parser xử lý các chuỗi kết thúc style element theo luật **của HTML**, không theo dấu nháy CSS.

Ví dụ không nên làm:

~~~javascript
// ANTI-PATTERN nếu dynamicText đến từ nguồn chưa tin cậy.
const html =
  "<style>.user::after { content: \"" +
  dynamicText +
  "\"; }</style>";
~~~

Một chuỗi được chuẩn bị để an toàn trong CSS string **không tự đảm bảo an toàn khi nhúng trực tiếp vào HTML `<style>`**. Tầng HTML có thể kết thúc style raw-text ở một delimiter phù hợp; phải thiết kế đúng cho **cả hai parser**.

### 17.1. Lựa chọn ưu tiên

- Không đưa user text vào stylesheet nếu có thể dùng DOM `textContent`.
- Stylesheet trusted được build/deploy riêng, còn biến thể UI chọn bằng class/enum.
- Nếu cần CSS động, dùng **CSSOM style properties** hoặc trusted `insertRule` với encoding đúng từng slot.
- Không coi `HTML escape` thông thường trong `<style>` là giải pháp chung: HTML entities không được xử lý như trong HTML text bình thường ở raw-text context.
- Khi có yêu cầu server-side generate CSS, nên phát riêng như `text/css` với policy URL, identifier và string phù hợp, tránh HTML raw-text lồng nhau.

### 17.2. DOM-created style textContent cũng là CSS parser

`styleElement.textContent = cssSource` không khiến chuỗi `</style>` đóng một HTML tag do string không đi qua HTML parser để tạo element mới, nhưng **CSS injection vẫn xảy ra** nếu `cssSource` chứa grammar từ user. Không lấy sự an toàn ở một parser để kết luận parser khác an toàn.

## 18. JavaScript string chứa CSS: một lớp encoding nữa

Nếu code server sinh một `<script>` hoặc JavaScript source chứa CSS string, có thể có các lớp:

~~~text
HTML parser
  -> JavaScript parser
  -> CSS parser
  -> URL parser (nếu là url())
~~~

Ví dụ anti-pattern:

~~~javascript
// Mô phỏng template sinh JavaScript source:
const jsSource =
  'document.querySelector(".card").style.cssText = "' +
  rawCssFromUser +
  '";';
~~~

Mã hóa raw data thành **JavaScript string literal** không làm mọi CSS properties an toàn; ngược lại CSS escaping không làm nó thành JavaScript literal. Nếu chèn script vào HTML, còn phải bảo vệ delimiter raw-text của `<script>`.

### 18.1. Đừng tự serialize JavaScript source

Ưu tiên gửi data qua JSON API hoặc dùng framework binding đã đúng context:

~~~javascript
const response = await fetch("/api/theme");
const theme = await response.json();

const color = validateColorValue(theme.color);
document.querySelector(".card").style.color = color;
~~~

JSON parsing không thực thi CSS. Sau khi parse, **vẫn cần validate theo sink CSS cuối**.

### 18.2. Không dùng eval hoặc Function

Dữ liệu CSS không bao giờ cần đưa vào `eval`, `new Function` hoặc dynamic template compilation. Hãy giữ ranh giới giữa data và code ngay cả khi UI là một editor theo theme.


## 19. Framework binding: React, Vue và các UI libraries

Frameworks thường cung cấp **style property binding** hoặc **class binding** thay vì buộc lập trình viên nối HTML/CSS strings. Đây là hướng ưu tiên, nhưng **framework không thể biết business policy của một URL, tên property hay giá trị CSS tự do**.

### 19.1. React: style object với value đã validate

~~~jsx
const COLOR_PALETTE = Object.freeze({
  primary: "#1D4ED8",
  success: "#166534",
  warning: "#C2410C",
});

function ProfileCard({ themeToken, displayName }) {
  const color = Object.hasOwn(COLOR_PALETTE, themeToken)
    ? COLOR_PALETTE[themeToken]
    : COLOR_PALETTE.primary;

  return (
    <div className="profile-card" style={{ color }}>
      <span>{displayName}</span>
    </div>
  );
}
~~~

- `displayName` được render như text binding, không ghép vào CSS source.
- `themeToken` chỉ chọn một giá trị trong palette do code quản lý.
- `style` là object với property `color` cố định.
- Không cho client gửi `style={{ ...requestBody }}` hoặc raw `cssText`.

React escaping cho text nodes/attributes không tự đảm bảo mọi CSS values an toàn theo business policy; nếu dùng `backgroundImage` từ URL chưa validate, vẫn cần URL checks.

### 19.2. Vue: class binding tốt hơn raw style string

~~~vue
<script setup>
import { computed } from "vue";

const props = defineProps({
  state: { type: String, required: true },
  label: { type: String, required: true }
});

const stateClasses = Object.freeze({
  normal: "state-normal",
  warning: "state-warning",
  success: "state-success",
});

const safeClass = computed(() =>
  Object.hasOwn(stateClasses, props.state)
    ? stateClasses[props.state]
    : stateClasses.normal
);
</script>

<template>
  <div class="status-card" :class="safeClass">
    {{ label }}
  </div>
</template>
~~~

`:class` chọn trong class tokens có sẵn, còn `{{ label }}` đặt text vào DOM text context. Không dùng `v-html` để render raw label hoặc chèn tùy ý chuỗi `<style>`.

### 19.3. Những API có rủi ro khi dùng với input chưa tin cậy

| API/thiết kế | Vấn đề |
| --- | --- |
| React `dangerouslySetInnerHTML` | Raw HTML có thể chứa style/source |
| Vue `v-html` | Raw HTML, cần HTML sanitizer và policy |
| CSS-in-JS template interpolation | Untrusted value có thể thành CSS source |
| Arbitrary style object từ API | Cho user chọn properties vượt yêu cầu |
| Dynamic stylesheet `replaceSync` | Parse raw full CSS source |
| Dynamic class names do user tùy ý | Có thể ảnh hưởng selectors/state |
| SSR CSS string templates | HTML/CSS nested parsing và sink-specific encoding |

Framework binding **giảm nhu cầu ghép chuỗi**, không có nghĩa cho phép mọi kiểu CSS input.

## 20. CSS-in-JS: tagged templates không tự là CSS sanitizer

Một số thư viện CSS-in-JS sử dụng tagged templates chứa **dynamic interpolations**. Nếu một interpolation nhận raw CSS grammar do user chọn, nó có thể trở thành declaration hoặc function không được dự kiến.

### 20.1. Ánh xạ dữ liệu vào token đã biết

~~~javascript
const COLORS = Object.freeze({
  blue: "#2563EB",
  green: "#15803D",
  amber: "#B45309",
});

function safeCssColor(input) {
  if (typeof input !== "string" ||
      !Object.hasOwn(COLORS, input)) {
    throw new Error("INVALID_COLOR_TOKEN");
  }
  return COLORS[input];
}
~~~

Trong CSS-in-JS, chỉ interpolate `safeCssColor(token)` vào **một value slot được code xác định**, sau đó vẫn kiểm version/thư viện và compiler semantics. Nếu chỉ có ba themes, một class map thường đơn giản hơn.

### 20.2. Không chuyển trực tiếp style object của user

Một object:

~~~json
{
  "position": "fixed",
  "top": "0",
  "left": "0",
  "width": "100vw",
  "height": "100vh",
  "zIndex": "999999"
}
~~~

có thể làm UI che phủ controls và tạo rủi ro UI redressing, dù không hề chứa JavaScript. **Property allowlist là một phần quyền thiết kế giao diện**, không chỉ kỹ thuật escaping.

## 21. Attribute selectors và data attributes

Một selector có thể chọn phần tử bằng attribute:

~~~css
[data-category="security"]
~~~

Nếu giá trị attribute do user điều khiển, có hai hướng an toàn.

### 21.1. Tránh selector nếu đã có element reference

~~~javascript
const card = document.getElementById("current-card");

card.dataset.category = userCategory;
card.classList.add("has-category");
~~~

`dataset.category` ghi attribute value qua DOM API, **không tự phân tích value như CSS selector hoặc HTML source**. Nếu một script khác lại dùng `dataset.category` để tạo selector, phải bảo vệ ở lần sử dụng đó.

### 21.2. Nếu phải tạo selector: quote đúng CSS string context

~~~javascript
function attributeEqualsSelector(name, value) {
  const ALLOWED = Object.freeze({
    category: "data-category",
    state: "data-state",
  });

  if (!Object.hasOwn(ALLOWED, name)) {
    throw new Error("INVALID_ATTRIBUTE_NAME");
  }

  return "[" +
    ALLOWED[name] +
    "=" +
    cssDoubleQuotedString(value) +
    "]";
}

const selector = attributeEqualsSelector(
  "category",
  userCategory
);

const nodes = document.querySelectorAll(selector);
~~~

Giá trị ở **quoted attribute selector string** dùng CSS string serialization phù hợp. Tên attribute chọn từ allowlist; input còn cần validate type/size và phạm vi tập phần tử được tìm.

### 21.3. CSS.escape hay CSS string encoder?

~~~javascript
// Identifier context: không có dấu nháy.
const identifierSelector =
  "#" + CSS.escape(userProvidedId);

// Quoted attribute string context: có dấu nháy.
const attributeSelector =
  "[data-category=" +
  cssDoubleQuotedString(userCategory) +
  "]";
~~~

Không tráo hai ngữ cảnh chỉ vì cả hai xuất hiện trong `querySelector`. Nếu chỉ cần đọc attribute từ element đã biết, không cần tạo selector mới.

## 22. CSS @import, @font-face và tài nguyên bên ngoài

CSS không chỉ có `background-image`. Những constructs khác có thể khiến browser tải tài nguyên:

~~~css
/* Nhận diện cú pháp, không phải policy khuyến nghị. */
@import url("/styles/extra.css");

@font-face {
  font-family: "AppFont";
  src: url("/fonts/app.woff2");
}
~~~

Nếu attacker điều khiển full CSS source hoặc URL values, họ có thể thay đổi nơi browser gửi requests theo browser policy. Trong một số kịch bản, **CSS exfiltration** dựa trên selectors/conditions và network loads có thể làm lộ thông tin nếu trang chứa dữ liệu nhạy cảm trong DOM/attributes và resource policies quá rộng.

### 22.1. Encoding không cấm network access

Một stylesheet chứa URL hợp lệ vẫn có thể tải tài nguyên ngoài ý muốn:

- URL values cần scheme/origin/asset allowlist.
- Tên property và at-rules không nên do client tùy ý cấp.
- Không đưa secrets vào HTML attributes hoặc DOM mà CSS có thể quan sát theo selector.
- CSP và network policies phải theo nhu cầu sản phẩm.
- Không xem CSS là nơi lưu raw sensitive data chỉ vì nó “không chạy JavaScript”.

### 22.2. CSP là lớp bổ sung

Có thể cân nhắc:

- `style-src`, trong môi trường hỗ trợ `style-src-elem`/`style-src-attr` cho stylesheets và inline styles.
- `img-src` cho image-like resource requests.
- `font-src` cho font resources.
- `connect-src` cho một số network requests của scripts; **không tự bao phủ mọi CSS resource fetch**.
- `default-src` làm fallback khi CSP quy định.

**CSP không phải CSS encoder hoặc sanitizer.** Một policy sai/quá rộng có thể cho resource loads không mong muốn; một CSP chặt cũng không bảo đảm user không thể thay style thành bố cục gây nhầm lẫn.

## 23. CSS injection: thao túng giao diện và rò rỉ dữ liệu

Kẻ tấn công không cần chạy JavaScript để gây vấn đề. Khi được quyền tạo arbitrary CSS, họ có thể:

- Che thông báo, nút logout hoặc cảnh báo.
- Tạo overlay, di chuyển controls và mô phỏng giao diện đáng tin.
- Làm một form trông như trường nhập khác.
- Kích hoạt network loads tới domain ngoài.
- Trong điều kiện cụ thể, dùng CSS selectors và resource loads để suy ra dữ liệu từ DOM attributes.
- Tạo nhiều selectors/rules gây tiêu thụ tài nguyên trình duyệt.

### 23.1. Không phải CSS injection nào cũng lấy được secrets

Khả năng CSS-based exfiltration phụ thuộc **dữ liệu nhạy cảm có mặt trong DOM ở dạng nào**, browser security model, CSP, cross-origin restrictions và CSS features được phép. Không phải CSS có thể tùy ý đọc mọi input value hoặc cookies. Nhưng nếu full CSS source do attacker kiểm soát được render trên trang có dữ liệu riêng tư, nên coi đó là boundary đáng kể.

### 23.2. Hạn chế secrets trong DOM và attributes

Không đưa access tokens, private keys hoặc dữ liệu nhạy cảm không cần hiển thị vào HTML `data-*` attributes. Style selectors có thể tương tác với một số DOM properties/attributes theo cách nhà phát triển không dự kiến.

## 24. CSS sanitization: khi thực sự phải nhận CSS từ người dùng

Một số tính năng hợp pháp cho khách hàng nhập CSS: landing page builder, email editor, website theming hoặc WYSIWYG. Khi đó input là **một ngôn ngữ mini**, không phải một value.

**CSS encoder không biến toàn bộ stylesheet không tin cậy thành stylesheet an toàn** bằng một phép escape chung. Cần định nghĩa CSS subset hoặc cách ly vùng hiển thị.

### 24.1. Policy cho editor có quyền hạn chế

~~~text
Properties:
  color
  background-color
  font-size
  border-radius

Value domains:
  color: approved hex colors
  font-size: 10..24 px
  border-radius: 0..16 px

Selectors:
  fixed .user-content descendants

At-rules:
  none

URLs:
  none

Custom properties:
  none
~~~

Editor không cần CSS full language vẫn đáp ứng nhu cầu theme cơ bản.

### 24.2. Parser + AST + allowlist, không regex lọc source

Hệ thống có thể parse CSS thành AST, chỉ giữ những selectors/declarations/value nodes thuộc policy, rồi serialize lại bằng **CSS serializer đáng tin**. Regex xóa chuỗi trông giống `url(...)` không xử lý đúng comments, escapes, nested functions và CSS tokenization.

**CSS parser không mặc định là sanitizer.** Nó chỉ hiểu cấu trúc; security policy vẫn cần được định nghĩa và thực thi.

### 24.3. CSS trong HTML sanitizer

Nếu sản phẩm nhận rich HTML kèm `style`, sanitizer cần hỗ trợ **HTML elements/attributes policy và CSS property/value policy**. HTML escaping sau input không có nghĩa inline CSS đã được hạn chế đúng.

### 24.4. Sandbox không thay policy

Preview iframe có `sandbox`, CSP và origin separation có thể giảm hậu quả của untrusted markup/styles. Nhưng CSS vẫn có thể thay UI vùng preview hoặc tải tài nguyên nếu policy cho phép. Khi publish, áp chính sách không lỏng hơn preview.

## 25. CSS là output sink: server-side rendering và template engines

~~~python
# ANTI-PATTERN: raw input được nối thành inline style.
html = '<p style="color:' + user_color + '">Xin chào</p>'
~~~

Input có thể trở thành nhiều CSS declarations hoặc gây vấn đề ở HTML attribute boundary.

### 25.1. Template chỉ chọn known class

~~~python
THEME_CLASS = {
    "primary": "theme-primary",
    "success": "theme-success",
    "warning": "theme-warning",
}

def render_theme_token(theme: str) -> str:
    if type(theme) is not str or theme not in THEME_CLASS:
        raise ValueError("Invalid theme")
    return THEME_CLASS[theme]
~~~

Template render:

~~~html
<p class="{{ theme_class }}">Xin chào</p>
~~~

`theme_class` đến từ `render_theme_token`, template engine có **autoescape phù hợp HTML attribute context**. Cú pháp template minh họa, không tự coi `{{...}}` an toàn trong mọi engine/config.

### 25.2. Python không có encoder CSS “chung” trong stdlib

`html.escape` phục vụ HTML text/attribute context, không phải CSS string hoặc identifier. `urllib.parse.quote` phục vụ URL percent encoding, không phải CSS escaping. Ưu tiên **fixed CSS templates với typed values** hoặc thư viện CSS serialization được xác minh.

### 25.3. Khi cần build CSS riêng biệt

~~~python
THEME_HEX = {
    "ocean": "#1D4ED8",
    "forest": "#166534",
}

def build_theme_css(theme: str) -> str:
    if type(theme) is not str or theme not in THEME_HEX:
        raise ValueError("Invalid theme")

    color = THEME_HEX[theme]
    return (
        ".profile-card {\n"
        "  color: " + color + ";\n"
        "}"
    )
~~~

Code tạo **structure cố định**, chỉ giá trị từ palette được chèn. Đoạn code không nhận raw CSS declarations hoặc selector từ request.

## 26. Java/OWASP Encoder: chọn đúng encoder đúng context

Trong Java server-side, có thể dùng output encoding library chuyên dụng như **OWASP Java Encoder**. Khi triển khai, cần kiểm tên API và semantics ở **phiên bản được pin**.

~~~java
import org.owasp.encoder.Encode;

public final class CssContentExample {
    public static String createRule(String input) {
        if (input == null || input.length() > 200) {
            throw new IllegalArgumentException("Invalid text");
        }

        String encoded = Encode.forCssString(input);

        return ".badge::after { content: \"" +
               encoded +
               "\"; }";
    }
}
~~~

### 26.1. Không nhầm forCssString và forHtmlAttribute

`Encode.forCssString` dành cho vị trí CSS string theo contract thư viện. Nó không thay `Encode.forHtmlAttribute` nếu CSS rule nhúng trong HTML attribute. Nó cũng không xác minh property name, URL destination hoặc authorization.

### 26.2. CSS string đã encode không mặc nhiên an toàn trong HTML raw text

Không tự nhúng dynamic CSS trong `<style>... </style>` mà bỏ qua HTML raw-text closing. Cân nhắc external `text/css` response hoặc DOM/CSSOM APIs, hoặc renderer được thiết kế cho đúng chuỗi parsers.

## 27. CSS trong SVG, email và tài liệu render

CSS xuất hiện trong nhiều môi trường ngoài trang HTML bình thường:

- SVG `style` attribute và `<style>`.
- HTML email clients với sanitizer/renderer riêng.
- PDF/HTML-to-PDF engines có thể tải assets.
- Browser extensions và embedded webviews.
- Server-side screenshots/renderers có network và file access.

### 27.1. SVG: không chỉ có CSS

SVG chứa XML elements/attributes, CSS, URL references và có thể active content tùy cách hiển thị. **CSS encoding không làm SVG an toàn**; cần XML/SVG sanitization, resource loading policy và lựa chọn cách render.

### 27.2. HTML-to-PDF: server-side resource loading

Một HTML-to-PDF renderer có thể tải CSS URLs hoặc fonts **ở phía server**, khác browser user. Điều này có thể tạo SSRF hoặc file access risk nếu raw HTML/CSS source không tin cậy. Cần sandbox, URL/resource allowlists, network egress, time/memory limits và output validation.

### 27.3. Email clients khác nhau

Không mặc định sanitizer giống nhau giữa email clients. Khi tạo HTML email có user-selected themes, dùng templates/values cố định và test clients mục tiêu, không mở arbitrary CSS source.

## 28. Encoding order: nhiều ngữ cảnh, nhiều bước

**Parser nào sẽ nhìn dữ liệu trước?**

| Sink cuối | Chuỗi biện pháp |
| --- | --- |
| `document.getElementById(id)` | Validate ID; không cần CSS escape |
| `querySelector("#" + id)` | Validate + `CSS.escape(id)` |
| `.style.color` | Validate color grammar/palette; assign property |
| `.style.backgroundImage` | Authorize/validate URL + CSS string serialize bên trong `url()` |
| CSS `content: "..."` | CSS string serializer + trusted rule structure |
| HTML `style="color:..."` | Validate color, fixed declaration, HTML attribute escape khi serialize |
| Server HTML `<style>` | Tránh dynamic CSS trong raw-text; nếu bắt buộc, thiết kế riêng HTML+CSS grammar |
| CSS stored trong DB rồi render | Validate/encode tại sink, không tin “đã escape lúc lưu” |
| CSS value trong JavaScript source | Tránh sinh source; nếu không, có JS+HTML+CSS parsing boundaries |
| User-authored stylesheet | CSS parser+sanitizer/allowlist + sandbox, không chỉ encoder |

### 28.1. “Encode rồi decode” làm mất boundary

~~~text
User input
  -> CSS escape
  -> CSS unescape để "hiển thị đúng"
  -> ghép raw vào style attribute
~~~

Nếu decoder trả dữ liệu về trạng thái có thể đóng token, escaping trước đó mất hiệu lực. Encode **gần sink**, không tự decode ngay trước khi parse.

### 28.2. Double encoding có thể làm sai dữ liệu

Một input `a:b` được encode thành CSS identifier phù hợp, rồi encode lần nữa có thể khiến selector tìm **tên khác**. Backslashes làm lỗi thêm phức tạp. Phải phân biệt data đã encode **cho context nào**, tránh truyền một “safe string” chung qua nhiều hàm.

### 28.3. Encode khác normalize/canonicalize

Unicode normalization có thể nằm trong chính sách định danh nghiệp vụ. CSS escaping là **serialization ở output**, không nên biến đổi identity semantic ngoài ý muốn. Nếu normalize, làm theo chính sách được công bố và kiểm quyền trên giá trị canonical tương ứng.


## 29. Ưu tiên input validation + typed DOM APIs + output encoding

Một pipeline có thể được biểu diễn:

~~~mermaid
flowchart TD
    A["Untrusted theme API"] --> B["Schema: token, color, asset ID"]
    B --> C["Authorization + resource ownership"]
    C --> D["Map token to fixed class/property"]
    D --> E{"CSS sink?"}
    E -->|Selector identifier| F["CSS.escape"]
    E -->|CSS string| G["CSS quoted string encoder"]
    E -->|Color/number| H["Typed allowlist + style API"]
    E -->|URL| I["Trusted URL/asset policy + CSS serialization"]
    F --> J["Browser CSS parser"]
    G --> J
    H --> J
    I --> J
    K["HTML/JS context bên ngoài"] -. "Phải bảo vệ riêng" .-> J
~~~

**Defense in depth** không phải “càng escape nhiều loại càng tốt”, mà là tách **input semantics, quyền, grammar và output sink**.

## 30. Kiểm thử: những loại input cần thử

| Input class | Giá trị ví dụ | Mục tiêu |
| --- | --- | --- |
| CSS selector punctuation | `a:b.c` | `CSS.escape` giữ ID literal |
| Leading digit | `2026-report` | Identifier serialization |
| Leading hyphen/digit | `-1report` | CSS identifier grammar |
| Whitespace | `a b` | Không biến thành descendant selector |
| Comma | `a,b` | Không biến thành selector list |
| Quotes | `a"b` | CSS string quoting |
| Backslash | `a\\b` | Tránh escape confusion |
| Newline / CR | Dòng xuống hàng | CSS string hex escaping |
| Comment delimiters | `/* test */` | Không biến text thành CSS comment |
| Declaration delimiters | `; color: red` | Không thêm declaration mới |
| Rule braces | `} {` | Không thêm CSS rule |
| URL syntax | `url(...)` | Không biến string data thành resource load |
| CSS function tokens | `var(--x)`, `calc(...)` | Reject nếu property policy không cho |
| URL scheme | `javascript:...`, `data:...` | Reject khi scheme policy không cho |
| Relative URL | `/assets/x.svg` | Resolve theo trusted origin |
| Long input | Chuỗi vượt giới hạn | Reject trước parser/DOM mutation |
| NUL | U+0000 | Thay/reject theo policy |
| Unicode | Có dấu, emoji | Giữ semantics và render đúng |
| Invalid UTF surrogate | Unpaired surrogate | Reject/normalize theo encoding contract |
| HTML closing delimiter | `</style>` | Bảo vệ HTML raw-text boundary |
| HTML attribute quote | `" onload="...` | Không ghép raw HTML |
| Nested encoding | Backslashes/hex-like text | Không double decode/encode sai |
| CSS custom property | `--x: url(...)` | Không mở arbitrary property/value |
| CSS at-rule | `@import` | Không cho full rule source |
| Browser differences | Nhiều engine/version | Test parsing, compatibility và CSP |

Ví dụ phục vụ **kiểm thử parser boundary trong môi trường kiểm soát**, không cần gây external resource requests đến hạ tầng thật.

## 31. Unit test: CSS string serializer

Ví dụ Node.js với `node:test`, giả định `cssDoubleQuotedString` được export từ module:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("CSS quoted string escapes quote and backslash", () => {
  const input = 'a"b\\c';
  const encoded = cssDoubleQuotedString(input);

  assert.equal(encoded.startsWith('"'), true);
  assert.equal(encoded.endsWith('"'), true);
  assert.equal(encoded.includes('\\"'), true);
  assert.equal(encoded.includes('\\\\'), true);
});

test("CSS quoted string encodes newlines", () => {
  const encoded = cssDoubleQuotedString("one\ntwo");

  assert.equal(encoded.includes("\n"), false);
  assert.equal(encoded.includes("\\a "), true);
});

test("CSS quoted string bounds input", () => {
  assert.throws(
    () => cssDoubleQuotedString("a".repeat(201)),
    /INVALID_CSS_TEXT/
  );
});

test("CSS quoted string does not emit raw declaration tail", () => {
  const encoded = cssDoubleQuotedString('"; color: red; /*');

  assert.equal(encoded.includes('"; color: red'), false);
  assert.equal(encoded.includes('\\"'), true);
});
~~~

Các assertions chỉ kiểm một số byte-level invariants, **không đủ chứng minh CSS parser hiểu đúng mọi Unicode input**. Cần browser integration tests cho nơi sử dụng thật. Test code chỉ minh họa, chưa chạy trong nhiệm vụ soạn bài.

### 31.1. Test helper với spec vectors

Nếu bắt buộc tự triển khai CSS serializer, cần test edge cases từ CSS tokenizer/serializer rules: hex-digit follow-up, control characters, NUL, quotes, backslashes, Unicode, lone surrogates và browser parsing. Dùng thư viện được kiểm chứng thường tốt hơn tự viết.

## 32. Browser integration test: selector và string injection boundary

Ví dụ Playwright Test; giả định các helpers được khai báo/import trong bài test:

~~~javascript
import { test, expect } from "@playwright/test";

test("CSS.escape selects literal IDs", async ({ page }) => {
  await page.setContent(
    '<div id="a:b.c">Đúng phần tử</div>' +
    '<div id="other">Phần tử khác</div>'
  );

  const text = await page.evaluate(() => {
    const id = "a:b.c";
    const target = document.querySelector(
      "#" + CSS.escape(id)
    );
    return target?.textContent;
  });

  expect(text).toBe("Đúng phần tử");
});

test("encoded CSS content cannot add a declaration", async ({ page }) => {
  await page.setContent(
    '<div class="chip">Nhãn</div>'
  );

  const color = await page.evaluate(() => {
    function cssText(value) {
      let result = '"';

      for (const char of value) {
        const cp = char.codePointAt(0);
        if (char === '"' || char === "\\") {
          result += "\\" + char;
        } else if (cp < 0x20) {
          result += "\\" + cp.toString(16) + " ";
        } else {
          result += char;
        }
      }
      return result + '"';
    }

    const injectedText = '"; color: red; /*';
    const style = document.createElement("style");
    style.textContent =
      ".chip { color: rgb(0, 0, 255); }" +
      ".chip::after { content: " +
      cssText(injectedText) +
      "; }";
    document.head.append(style);

    const chip = document.querySelector(".chip");
    return getComputedStyle(chip).color;
  });

  expect(color).toBe("rgb(0, 0, 255)");
});
~~~

Test mô tả nguyên tắc: dữ liệu nằm **bên trong CSS string**, không trở thành declaration làm đổi color. Nếu dùng payloads CSS độc hại để benchmark, chỉ chạy trong **page test cô lập**, không gắn vào ứng dụng/live session.

### 32.1. Kiểm tra network resources

Nếu ứng dụng cho phép background URLs, test cần kiểm network policy, chặn request qua test routing và assert không gửi tới external origins trái phép. Không cần dùng domain ngoài thật để chứng minh rò rỉ.

### 32.2. Kiểm tra DOM, computed style và stylesheet

HTML snapshot không đủ: CSS parsing có thể tạo behavior ngoài expectation. Cần kiểm:

- `querySelector` chọn đúng element, không ném syntax error.
- CSS rule giữ declaration được mong đợi.
- Không xuất hiện rule mới ngoài trusted template.
- Không có external requests không được phép.
- CSS variables tuân thủ contract.
- CSP violations được quan sát theo policy.
- Unicode và special characters hiển thị đúng.

## 33. Case study: theme editor nhiều tenant

Một nền tảng học tập cho mỗi tenant chọn giao diện trang báo cáo. Quản trị viên có thể chọn màu, logo và trạng thái thẻ. Thiết kế ban đầu nhận:

~~~json
{
  "selector": "#adminPanel",
  "css": "position:fixed; z-index:999999; ...",
  "backgroundUrl": "https://unapproved.example/image.png"
}
~~~

Backend lưu nguyên chuỗi và frontend ghép vào `<style>`.

### 33.1. Lỗi trong thiết kế ban đầu

1. `selector` do tenant chọn có thể trỏ tới controls ngoài theme panel.
2. `css` là entire declaration list, có thể che UI hoặc gọi tài nguyên ngoài.
3. `backgroundUrl` có thể tải assets ngoài allowlist.
4. Không có tenant ownership checks với logo/background asset.
5. Style được nhúng trực tiếp vào HTML `<style>`, có nested parser risk.
6. Preview hoặc HTML-to-PDF renderer có resource loading policy khác browser.
7. Stored theme có thể được render sau này cho users khác (**second-order injection**).
8. Raw CSS có thể xuất hiện trong logs hoặc error payload ngoài ý định.

### 33.2. API thiết kế lại

Client chỉ gửi typed business data:

~~~json
{
  "theme": "ocean",
  "accent_color": "#1D4ED8",
  "logo_asset_id": "asset_123",
  "card_spacing_px": 12
}
~~~

Backend:

1. Authenticate actor và check permission `MANAGE_TENANT_THEME`.
2. Scope tenant ID theo authenticated context, không tin `tenant_id` từ body.
3. Check enum `theme` và valid hex color.
4. Check spacing là integer trong range.
5. Resolve `logo_asset_id` trong authorized tenant assets.
6. Lưu **typed config**, không lưu raw stylesheet source.
7. Return approved asset URL hoặc asset ID.
8. Frontend áp classes/`style.setProperty` trên properties cố định.
9. CSP giới hạn style/image/font origins theo deployment.
10. Render HTML, email và PDF qua adapters riêng, mỗi adapter giữ output context policy.

### 33.3. Luồng bảo vệ

~~~mermaid
flowchart TD
    A["Tenant admin theme request"] --> B["Authenticate + permission"]
    B --> C["Typed schema, enum, hex, integer"]
    C --> D["Validate asset ownership"]
    D --> E["Persist typed theme config"]
    E --> F["Frontend class/style binding"]
    F --> G["Trusted CSS properties & CSSOM"]
    E --> H["PDF/email renderer với policy riêng"]
    I["Raw CSS, selector, external URL"] -. "Không nhận" .-> C
    J["CSP, resource restrictions, audit"] -.-> G
    J -.-> H
~~~

### 33.4. Tiêu chí chấp nhận

- Tenant A không sửa hoặc trỏ tới logo tenant B.
- Actor không có quyền không cập nhật theme.
- Invalid theme token, raw CSS hoặc selector field bị reject.
- `accent_color` chỉ chấp nhận đúng grammar công bố.
- Input có `;`, `}`, `url()` không trở thành declaration mới.
- CSS selector của ứng dụng không bị client mở rộng phạm vi.
- URL/resource loads chỉ từ origins được phép.
- Không có active content được nhúng vào HTML/`<style>` do raw strings.
- PDF/email renderers không fetch arbitrary network/OS file URLs.
- Legacy themes lưu trước đó được revalidate khi render/migration.
- Logging/metrics không chứa raw secrets và không bị log injection.
- Có regression tests khi cập nhật browser/CSS library/sanitizer.

## 34. Những ngộ nhận thường gặp

**“CSS.escape làm mọi CSS data an toàn.”** Không. Nó dành cho **CSS identifier**, không phải mọi property value/string/URL/rule.

**“Escape HTML đủ cho style attribute.”** Không. CSS declaration/value parsing có boundary riêng.

**“CSS string encoder đủ cho user chọn property.”** Không. Tên property và property grammar cần allowlist/validation.

**“CSS string trong style element an toàn vì đã escape dấu nháy.”** Không. HTML raw-text parser vẫn có delimiter riêng.

**“CSS injection luôn thực thi JavaScript.”** Không. Rủi ro thường là layout/resource loads và side channels; HTML embedding có thể tạo XSS khác.

**“CSS không có JavaScript nên không có impact.”** Sai. Styles có thể làm UI sai lệch và tạo network requests.

**“setProperty tự sanitize toàn bộ input.”** Nó là structured API, không kiểm business permission hoặc URL origin.

**“style.cssText giống style.color.”** Không. `cssText` parse declaration list, quyền rộng hơn.

**“URL đã CSS escape thì origin an toàn.”** Không. CSS quoting và URL allowlist độc lập.

**“Chỉ cần URL startsWith trusted host.”** Raw prefix dễ sai; parse URL và so sánh origin/scheme.

**“encodeURIComponent cho cả URL là tốt nhất.”** Không. Nó dành cho component; làm sai separators/scheme.

**“CSS variable luôn là text vô hại.”** Không. `var()` substitute tokens vào value cuối.

**“Class token từ user không cần kiểm.”** Nó có thể tác động UI state hoặc component logic.

**“CSS parser tự nhiên là sanitizer.”** Không. Parser hiểu AST, sanitizer cần security policy.

**“Regex xóa url(...) sẽ lọc CSS an toàn.”** Không. CSS grammar có escapes, comments và nested constructs.

**“CSP thay output encoding.”** Không. CSP là defense-in-depth.

**“CSS.escape có ở mọi Node.js runtime.”** Không nên mặc định; cần kiểm runtime/polyfill.

**“Framework bảo vệ mọi CSS interpolation.”** Không. Framework không cho phép arbitrary URL/property theo business scope.

**“Sanitize lúc lưu DB là đủ.”** Không. Stored data có thể đi đến nhiều output sinks khác nhau.

**“Double encode luôn tăng an toàn.”** Không. Có thể làm sai identifier và parsing.

**“CSS injection chỉ ảnh hưởng một tenant.”** Không nếu shared styles/cache hoặc admin UI dùng cùng stylesheet.

**“Color regex bảo vệ mọi CSS properties.”** Nó chỉ phù hợp color contract.

**“Sandbox iframe khiến không cần giới hạn URL.”** Không. Sandbox, CSP và resource policy khác nhau.

## 35. Checklist code review — CSS encoder

1. Output sink là identifier, string, URL, property, declaration hay stylesheet?
2. Dữ liệu đến từ request, DB, webhook, upload, AI hay trusted config?
3. Có thể tránh CSS output bằng `textContent`, `classList` hoặc DOM style APIs không?
4. Selector dynamic ID/class có gọi `CSS.escape` đúng phần identifier?
5. Khi tìm ID, có thể dùng `getElementById` thay dựng selector?
6. ID/class tokens có type, length và non-empty constraints?
7. Có nhận full selector/rule từ user khi chỉ cần identifier không?
8. Quoted CSS string có encoder xử lý quotes, backslash, controls, hex terminators?
9. Có test hex escape khi char kế tiếp là hex digit?
10. NUL, Unicode và malformed surrogate có policy rõ?
11. Dynamic CSS property names có allowlist?
12. CSS values có grammar/schema theo property?
13. Color được validate bằng palette/hex cụ thể?
14. Length/spacing có nhận number rồi code gắn unit?
15. CSS `url()` có URL scheme/origin/asset policy?
16. URL query components được encode theo URL parser/`URLSearchParams`?
17. Có khả năng tải image/font/import hoặc fetch server-side ngoài quyền?
18. CSS custom properties được validate theo sink cuối dùng `var()`?
19. Có tránh raw `cssText`, dynamic `replaceSync` hoặc full rule source?
20. Nếu `insertRule`, selector và declarations đã giới hạn/encode?
21. HTML `style` attribute có CSS policy và HTML attribute encoding riêng?
22. `<style>` HTML raw-text boundary được đánh giá?
23. JavaScript/HTML chứa CSS có tránh nested interpolation?
24. SSR/template engine có autoescape HTML và typed CSS config?
25. React/Vue/CSS-in-JS chỉ dùng trusted property/value mapping?
26. SVG/email/PDF renderer có output/resource policy riêng?
27. CSS sanitizer có AST/selector/property/value allowlists?
28. CSP `style-src`, `img-src`, `font-src` phù hợp và không bị coi là sanitizer?
29. Sensitive data có ở DOM attributes mà CSS selectors quan sát được không?
30. Multi-tenant asset IDs và theme permissions được kiểm?
31. Stored config được revalidate khi render/migrate?
32. Có browser tests CSS parsing, computed styles, unauthorized requests?
33. Có tests HTML, CSS và URL contexts khác nhau?
34. Có tests client permissions, CSP và third-party renderers?
35. Có bounds cho request/style size, rule count và selector complexity?
36. Logging/audit có trusted actor/tenant, field encoding/retention?
37. Có regression tests sau khi browser, runtime hoặc CSS library upgrade?
38. Unsupported values có bị reject thay vì cố parse tùy ý?

## 36. Bài tập thực hành

### Bài 1 — CSS.escape đúng context

~~~javascript
const selector = "#" + userId;
document.querySelector(selector);
~~~

**Yêu cầu:** dùng `CSS.escape(userId)`, kiểm type/length/non-empty; giải thích khi nào `getElementById` tốt hơn.

### Bài 2 — CSS string literal

Ứng dụng hiển thị nickname bằng `content: "..."` nhưng nối raw text vào stylesheet.

**Yêu cầu:** xác định CSS string boundary; xử lý quote, backslash, newline, NUL và hex escapes. Đề xuất dùng `textContent` nếu không cần pseudo-element.

### Bài 3 — CSS property value

Theme editor nhận tự do `background-color` và `font-size`.

**Yêu cầu:** thiết kế value schema bằng hex palette và integer px range; giải thích không thể dùng CSS string encoder chung.

### Bài 4 — CSS url()

Backend cho user nhập logo URL và ghép vào `background-image: url(...)`.

**Yêu cầu:** URL scheme/origin/asset allowlist, query encoding và quoted CSS serialization. Phân biệt browser fetch với SSRF khi backend tự fetch.

### Bài 5 — Style attribute và style element

Hai templates chèn input vào `style="..."` và `<style>...</style>`.

**Yêu cầu:** liệt kê parser boundaries và chọn DOM/CSSOM hoặc CSS file riêng.

### Bài 6 — CSS custom properties

Team nói “đặt user input vào `--x` thì nó chỉ là data”.

**Yêu cầu:** chỉ ra `var(--x)` substitute vào sink khác; đề xuất field/value constraints theo cách dùng cuối.

### Bài 7 — CSS-in-JS

React app nhận `style={apiResponse.style}`.

**Yêu cầu:** thay bằng enum theme, fixed properties, typed values và tests chống UI overlay ngoài ý muốn.

### Bài 8 — CSS sanitizer

Rich-text editor cho viết full CSS; team định loại `url(...)` bằng regex.

**Yêu cầu:** vì sao regex filtering không đủ; thiết kế CSS AST sanitizer/allowlisted subset và isolated preview.

### Bài 9 — CSP và network policy

CSS được phép tạo background image request đến origin chưa phê duyệt.

**Yêu cầu:** phân biệt CSS encoding với URL authorization, xây network-isolation tests và CSP defense-in-depth.

### Bài 10 — Multi-tenant theme

Tenant A cố dùng logo asset tenant B trong theme.

**Yêu cầu:** thiết kế actor/tenant authorization, asset ID validation, typed theme storage, class binding, output encoding và audit.

## 37. Tổng kết

**CSS encoder** không phải một hàm thay mọi ký tự đặc biệt. CSS có các **ngữ cảnh cú pháp riêng**: identifiers, quoted strings, property names, property values, URL tokens, declaration lists và whole stylesheets. `CSS.escape()` phù hợp cho **CSS identifier** khi tạo selectors, nhưng không phải sanitizer chung cho CSS hoặc HTML.

Với **CSS string**, dùng serializer xử lý dấu nháy, backslash, newline, control characters và hex escape terminators. Với **property values**, dùng schema/allowlist đúng domain: palette/hex cho color, integer + unit cố định cho spacing, validated asset URL cho background image. Với **full CSS source**, không có encoder duy nhất: dùng trusted templates, CSS parser+sanitizer theo subset đã chọn hoặc cô lập preview. DOM `textContent`, `classList` và typed `style` operations thường dễ kiểm toán hơn raw CSS string concatenation.

Khi CSS đi qua HTML `style` attributes, `<style>` raw-text, JavaScript source, CSS-in-JS, SVG, email hay PDF renderer, mỗi **parser boundary** cần được đánh giá độc lập. CSS string escaping không thay HTML attribute encoding, URL validation, authorization hoặc CSP. Trong hệ thống nhiều tenant, quyền chọn theme và asset vẫn phải theo actor/tenant. Nguyên tắc xuyên suốt module chống injection: **giữ dữ liệu không tin cậy là dữ liệu trong đúng ngữ cảnh, không cho nó chiếm quyền viết cú pháp hoặc mở rộng phạm vi thao tác của ứng dụng**.
