# CSS context encoding: mã hóa đúng ngữ cảnh khi dữ liệu đi vào CSS

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **CSS context encoding** là gì và tại sao HTML escaping, JavaScript escaping và CSS escaping là những thao tác khác nhau.
2. Phân biệt các điểm dữ liệu có thể đi vào CSS: **identifier, selector, string, property value, URL, custom property, HTML `style` attribute và `<style>` element**.
3. Dùng `CSS.escape()` đúng mục đích khi chèn một **CSS identifier** vào selector, đồng thời nhận biết những tình huống nó **không** bảo vệ được.
4. Ưu tiên **style/class cố định, typed values, allowlist, DOM/CSSOM APIs** thay vì xây nguyên CSS source từ chuỗi do người dùng kiểm soát.
5. Đánh giá rủi ro từ `url()`, `@import`, font/image requests, UI manipulation, dữ liệu bí mật và cách chúng khác với **XSS thực thi JavaScript**.
6. Cấu hình output encoding và CSS/HTML sanitization đúng nơi khi ứng dụng cho phép rich text hoặc style tùy biến.
7. Hiểu giới hạn của **Content Security Policy (CSP)**, autoescaping trong frontend framework và CSS-in-JS.
8. Thiết kế kiểm thử chứng minh dữ liệu không thoát khỏi CSS context, không thêm declaration/rule ngoài ý định và không truy cập tài nguyên ngoài policy.

## 1. CSS context encoding là gì?

**CSS (Cascading Style Sheets)** là ngôn ngữ mô tả cách trình duyệt trình bày tài liệu. CSS có cú pháp riêng cho **selector**, **khai báo thuộc tính**, **giá trị**, **chuỗi**, **URL**, **at-rule** và **escape sequences**. Khi một ứng dụng đưa dữ liệu từ HTTP, database, webhook, file hoặc user profile vào CSS, cần bảo đảm phần dữ liệu đó **không bị hiểu như một mảnh cú pháp điều khiển ngoài mục đích**.

Ví dụ một style rule cố định:

```css
.profile-card {
  color: #223344;
  background-color: #f4f6f8;
}
```

Các phần bên trong có vai trò khác nhau:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Selector | `.profile-card` | Quyết định phần tử được áp dụng |
| Property name | `color` | Chọn loại trình bày |
| Property value | `#223344` | Giá trị cho thuộc tính đó |
| Declaration separator | `;` | Kết thúc một khai báo |
| Rule braces | `{ ... }` | Giới hạn thân CSS rule |
| CSS string | `"Thông báo"` | Giá trị chuỗi trong cú pháp cho phép |
| URL token | `url("/assets/a.png")` | Tham chiếu tài nguyên |

**CSS context encoding** là mã hóa ký tự thành dạng biểu diễn hợp lệ cho **vị trí cú pháp CSS cụ thể**. Tuy nhiên, không phải mọi vị trí đều có thể bảo vệ chỉ bằng escaping: với **property name**, **selector structure**, **URL**, **nguyên đoạn CSS** hoặc chức năng CSS phức tạp, thường phải dùng **allowlist**, **validation có kiểu** hoặc loại bỏ quyền điều khiển của client.

Một nguyên tắc xuyên suốt:

> **Đừng biến dữ liệu thành CSS source nếu có thể biểu diễn yêu cầu bằng style/class cố định hoặc giá trị CSS có cấu trúc được kiểm tra.**

Bài này thuộc phạm vi **XSS và HTML injection**, nhưng cần hiểu chính xác: **CSS injection** không đồng nghĩa mọi chuỗi CSS độc hại đều chạy được JavaScript trong trình duyệt hiện đại. Tác động có thể là thay đổi giao diện, che giấu thông tin/cảnh báo, tải tài nguyên từ bên ngoài, theo dõi hoặc làm lộ dữ liệu trong một số điều kiện. Một số đường đi CSS/HTML có thể dẫn tới XSS nếu dữ liệu còn thoát sang HTML/JavaScript hoặc gặp tính năng/engine không an toàn khác.

## 2. Trước CSS còn có parser HTML hoặc DOM

Cùng một giá trị có thể đi qua **nhiều parser liên tiếp**. Ví dụ:

```html
<div style="color: #336699">Xin chào</div>
```

Trình duyệt cần parse **HTML attribute**, rồi parse **CSS declaration list** bên trong `style`. Hai ranh giới khác nhau:

```mermaid
flowchart TD
    A["Input không tin cậy"] --> B{"Được đưa vào đâu?"}
    B --> C["HTML attribute: style=\"...\""]
    C --> D["HTML parser: attribute boundary"]
    D --> E["CSS parser: property/value boundary"]
    B --> F["style element hoặc stylesheet source"]
    F --> G["HTML raw-text parser / CSS parser"]
    B --> H["DOM style/CSSOM API"]
    H --> I["Một property/value theo API"]
    E --> J["Render, network resource loads, UI state"]
    G --> J
    I --> J
```

Nếu tự ghép string:

```javascript
// KHÔNG AN TOÀN: input được nhúng trực tiếp vào HTML source.
container.innerHTML =
  '<div style="color: ' + userColor + '">Xin chào</div>';
```

thì cần quan tâm cả **HTML attribute injection** lẫn **CSS injection**. Một dấu nháy kép trong `userColor` có thể làm kết thúc attribute ở parser HTML nếu không được encode đúng. Khi ấy lỗi không còn giới hạn ở CSS value.

Ngược lại, dùng DOM:

```javascript
const box = document.createElement("div");
box.textContent = "Xin chào";
box.style.color = validatedColor;
container.appendChild(box);
```

đã tránh việc dựng **HTML source** thủ công. Nhưng `validatedColor` vẫn phải được kiểm tra xem có phải **màu hợp lệ theo chính sách** hay không. **DOM/CSSOM API ngăn một số kiểu phá cấu trúc chuỗi**, không chứng minh mọi giá trị CSS do người dùng gửi đều phù hợp nghiệp vụ hoặc an toàn về tác động.

## 3. Phân loại các CSS context và phương pháp đúng

Không tồn tại một hàm `escapeCss(value)` dùng được cho mọi vị trí.

| CSS context | Ví dụ vị trí | Cách xử lý ưu tiên | Điều cần tránh |
| --- | --- | --- | --- |
| **Identifier** | ID/class trong selector | `CSS.escape()` cho **một identifier** | Ghép raw tên vào `querySelector` |
| **Selector structure** | `.a > .b[attr=...]` | Chọn **selector template cố định** | Cho client gửi raw selector |
| **Property name** | `color:` | Allowlist property cố định | `style.setProperty(userProperty, value)` tùy ý |
| **Typed property value** | `color: #123456` | Parse/validate enum, màu, số, độ dài | Tin chuỗi CSS tùy ý |
| **CSS string** | `content: "..."` | Tránh source; dùng text DOM hoặc CSS string serializer phù hợp | Dùng HTML escape/JSON.stringify như bộ CSS escape chung |
| **CSS URL** | `background-image: url(...)` | URL parsing + protocol/origin/resource policy | Coi CSS escaping là kiểm soát URL |
| **Custom property** | `--brand-color: ...` | Giới hạn kiểu giá trị và nơi `var()` được dùng | Coi custom property là vùng data vô hại |
| **HTML style attribute** | `style="color: ..."` | DOM style API, hoặc cả HTML/CSS context policy | Chỉ HTML escape rồi cho CSS tự do |
| **Style element** | `<style> ... </style>` | CSS source trusted/static; thay lựa chọn bằng class/enum | Chèn nguyên CSS do client nhập |
| **Stylesheet/at-rule** | `@import`, `@font-face` | Mẫu trusted, resource allowlist | Cho người dùng thêm rule/URL bất kỳ |

Trong CSS, từ **encoding** thường nói tới serialization/escaping phù hợp token. Trong phòng chống injection, ta còn cần **validation ngữ nghĩa**: một giá trị được escape đúng cú pháp vẫn có thể là `display: none` hoặc `position: fixed`, dẫn tới giao diện trái chính sách.

## 4. CSS identifier: sử dụng CSS.escape() đúng nhiệm vụ

Một **identifier** trong CSS có thể là tên class, ID, tên custom property hoặc một phần selector phù hợp. Identifier có quy tắc riêng: dấu cách, dấu chấm, dấu ngoặc, dấu hai chấm hoặc chữ số ở một số vị trí có thể mang nghĩa cấu trúc.

Ví dụ ứng dụng có phần tử mang ID do hệ thống gán, nhưng ID có thể chứa ký tự đặc biệt:

```html
<div id="invoice:2026.11">Nội dung hóa đơn</div>
```

Nếu viết:

```javascript
// KHÔNG AN TOÀN/SAI NGỮ NGHĨA SELECTOR:
const selector = "#" + userControlledId;
const element = document.querySelector(selector);
```

thì `:` có thể bị hiểu thành phần bắt đầu pseudo-class, `.` thành class selector, `]` có thể làm parser lỗi. Phần input đang bị hiểu như cú pháp selector chứ không phải một ID literal.

Đúng hơn:

```javascript
const id = "invoice:2026.11";
const selector = "#" + CSS.escape(id);
const element = document.querySelector(selector);
```

`CSS.escape(value)` tạo cách biểu diễn thích hợp để sử dụng **giá trị như một CSS identifier**. Ví dụ một ID có dấu `:` hoặc `.` sẽ được escape để selector tìm đúng phần tử có ID literal đó, không diễn giải các ký tự thành pseudo-class hoặc class mới.

### CSS.escape() không phải hàm bảo vệ CSS tổng quát

Không dùng nó cho:

- **Toàn bộ selector** người dùng nhập; nó có thể phá cú pháp có chủ đích và không biến việc chọn node tùy ý thành một quyền hợp lệ.
- **URL** trong `url()`; nó không kiểm tra protocol, origin hoặc nội dung tài nguyên.
- **Raw property value** như `background-image`, `width`, `transform`; value không nhất thiết là identifier.
- **String literal** trong `content: "..."`; grammar của string khác identifier.
- **CSS declaration list** hoặc `<style>` nguyên khối.
- **HTML attribute**; CSS escaping không thay HTML escaping.

Nếu biết ID và chỉ cần tìm phần tử, có thể dùng `document.getElementById(id)`, không cần tạo selector string. Khi phải dùng selector có phần identifier động, chỉ escape **phần identifier**, giữ cấu trúc selector do code quyết định:

```javascript
const escapedId = CSS.escape(knownId);
const safeSelector = ".invoice-list > #" + escapedId;
// Phần ".invoice-list > #" là source trusted.
const item = document.querySelector(safeSelector);
```

**Quyền chọn đối tượng vẫn phải kiểm tra riêng.** `CSS.escape()` giúp selector có đúng cú pháp, không giới hạn ứng dụng được truy cập những node hoặc dữ liệu nào.

## 5. Ký tự escape CSS hoạt động như thế nào?

CSS có cơ chế **backslash escape** và **hexadecimal escape** trong những token hỗ trợ nó. Ví dụ, một ký tự `;` có code point U+003B có thể được biểu diễn bằng một chuỗi escape hex bắt đầu `\3B` trong vị trí token phù hợp.

Một số ví dụ biểu diễn ký tự (đây là minh họa cú pháp, **không** phải hàm sanitizer):

| Ký tự literal | Ý tưởng CSS hex escape | Lưu ý |
| --- | --- | --- |
| `;` | `\3B ` | Dấu cách sau mã hex có thể là ký tự kết thúc escape |
| `:` | `\3A ` | Không tự biến input thành selector hợp lệ |
| `(` | `\28 ` | Chỉ có nghĩa trong loại token phù hợp |
| `)` | `\29 ` | Không thay cấu trúc CSS do code kiểm soát |
| `"` | `\22 ` | Với CSS string còn phải xử lý các ký tự/ngữ cảnh khác |
| `\` | `\5C ` | Escaping lặp hoặc double-escaping có thể gây sai ngữ nghĩa |

CSS cho phép một escape hex có tối đa **sáu chữ số hex**; sau đó có thể cần một ký tự whitespace để tránh chữ số hex tiếp theo bị ăn vào cùng escape. Quy tắc khác nhau giữa **identifier**, **string** và những vị trí cú pháp khác. Việc viết `\3B ` không có nghĩa dấu `;` tự do ở mọi nơi đều an toàn.

Ví dụ không nên làm:

```javascript
// SAI VỀ THIẾT KẾ: "đã escape" mà vẫn ghép input vào nguyên CSS source.
const source = ".message { " + escapedUntrustedCss + " }";
stylesheet.insertRule(source);
```

Dù có escape một vài ký tự, API vẫn chấp nhận **source code của một CSS rule**. Nếu yêu cầu chỉ là đổi một màu, hãy dùng **value parser/allowlist** và gọi `element.style.setProperty("color", validatedColor)` hoặc một CSS class hằng.

### Vì sao HTML escaping không giải quyết CSS context?

HTML escaping xử lý các ký tự làm hỏng HTML text/attribute, ví dụ `&`, `<`, `>` và dấu nháy ở attribute. CSS parser có grammar riêng cho `;`, `{`, `}`, `@`, `url(...)`, `var(...)` và selector. Một giá trị **không thoát khỏi HTML attribute** vẫn có thể mang một **CSS value/khai báo** không phù hợp policy.

Tương tự, CSS escaping không chống được việc thoát khỏi HTML attribute nếu input được chèn vào HTML source trước khi CSS parser nhìn thấy nó.

## 6. Chọn class/theme từ allowlist: giải pháp ưu tiên

Nhiều API cho “đổi giao diện” thực sự chỉ cần một trong vài theme:

```json
{
  "theme": "ocean"
}
```

Không cần nhận nguyên `background: ...; color: ...`. Frontend dùng enum/theme ID:

```javascript
const THEME_CLASSES = Object.freeze({
  ocean: "theme-ocean",
  forest: "theme-forest",
  neutral: "theme-neutral",
});

function applyTheme(element, requestedTheme) {
  if (!Object.hasOwn(THEME_CLASSES, requestedTheme)) {
    throw new Error("Theme không được hỗ trợ");
  }
  const themeClass = THEME_CLASSES[requestedTheme];

  element.classList.remove(...Object.values(THEME_CLASSES));
  element.classList.add(themeClass);
}
```

CSS được developer khai báo sẵn:

```css
.theme-ocean {
  color: #123d58;
  background-color: #e8f4fb;
}

.theme-forest {
  color: #184f35;
  background-color: #eaf5ed;
}

.theme-neutral {
  color: #222222;
  background-color: #f1f1f1;
}
```

Ưu điểm:

1. Client không thể tự chèn tên property, rule, selector hoặc URL mới.
2. Mọi tổ hợp màu/contrast/khả năng truy cập đều được code review trước.
3. Có thể test từng theme mà không phải test mọi cú pháp CSS.
4. Chính sách UX/UI và design system được giữ thống nhất.
5. Không cần tự viết hàm CSS string escaping.

Nếu giao diện cần thêm tùy chỉnh, ưu tiên **các trường riêng có kiểu** như `fontSizePx`, `accentColor`, `spacingScale` thay vì một trường `cssText` tùy ý.

## 7. Typed value: chỉ cho phép dạng màu hoặc độ dài đã định nghĩa

Ví dụ ứng dụng cho user chọn màu chữ ở định dạng `#RRGGBB`:

```javascript
function requireHexColor(value) {
  if (typeof value !== "string"
      || !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new TypeError("Màu không hợp lệ");
  }
  return value;
}

function setAccentColor(element, userColor) {
  const checked = requireHexColor(userColor);
  element.style.setProperty("color", checked);
}
```

Đây là hai lớp khác nhau:

- **Validation có kiểu:** chỉ cho `#RRGGBB`, không nhận `url(...)`, `var(...)`, `inherit`, dấu `;` hoặc toàn bộ declaration.
- **CSSOM:** `setProperty` thao tác **một property cố định** thay vì ghép đoạn CSS source.

Với giá trị độ dài:

```javascript
function setCardWidth(element, widthPx) {
  if (!Number.isFinite(widthPx)
      || widthPx < 120
      || widthPx > 800) {
    throw new RangeError("Chiều rộng ngoài phạm vi");
  }
  element.style.width = String(Math.round(widthPx)) + "px";
}
```

Không chấp nhận `"100%; position: fixed"` rồi ghép vào CSS. Chuyển số thành dạng ngắn gọn do ứng dụng quyết định (`px`) để giữ value đúng loại.

**Lưu ý nghiệp vụ:** Một màu hoặc kích thước hợp lệ về cú pháp vẫn có thể gây vấn đề UX (contrast quá thấp, nút bị ẩn, tràn layout). Có thể cần policy bổ sung về mức tương phản, min/max và những thành phần được phép chỉnh.

## 8. CSSOM setProperty(): bảo vệ cấu trúc, không kiểm chứng ý nghĩa value

Một pattern an toàn hơn source concatenation:

```javascript
const propertyName = "background-color"; // HẰNG do ứng dụng sở hữu
const value = requireHexColor(requestedBackground);
panel.style.setProperty(propertyName, value);
```

Không nên suy ra:

```javascript
// RỦI RO nếu client được chọn property/value tùy ý.
panel.style.setProperty(request.property, request.value);
```

Ở ví dụ thứ hai, client có thể chọn các property thay đổi giao diện nghiêm trọng, ví dụ `display`, `visibility`, `position`, `pointer-events` hoặc `z-index`. Browser CSSOM có thể không cho một value string “thoát” thành nhiều declaration, nhưng **client vẫn kiểm soát loại hành vi được áp dụng**.

Một API hỗ trợ nhiều property cần mapping allowlist:

```javascript
const PROPERTY_SETTERS = Object.freeze({
  textColor: (element, value) =>
    element.style.setProperty("color", requireHexColor(value)),

  backgroundColor: (element, value) =>
    element.style.setProperty("background-color", requireHexColor(value)),
});

function applyStyleOption(element, option, rawValue) {
  if (!Object.hasOwn(PROPERTY_SETTERS, option)) {
    throw new Error("Style option không được phép");
  }
  const setter = PROPERTY_SETTERS[option];
  setter(element, rawValue);
}
```

Chính sách này rõ ràng hơn một đoạn “sanitizer CSS” nhận mọi property/value và cố loại ra những chuỗi có vẻ nguy hiểm.

Tránh dùng `element.style.cssText = userCss` hoặc `element.setAttribute("style", userCss)` khi dữ liệu đến từ user. Hai cách đó nhận **một chuỗi CSS declaration list**, tức trao quyền điều khiển nhiều property hơn.

## 9. CSS string context: content, quote và ký tự xuống dòng

Một CSS string literal có thể xuất hiện trong `content`:

```css
.notice::after {
  content: "Đã cập nhật";
}
```

Vấn đề xuất hiện nếu ứng dụng tự dựng:

```javascript
// KHÔNG AN TOÀN: text từ client bị đưa vào CSS string source.
const rule = '.notice::after { content: "' + message + '"; }';
sheet.insertRule(rule);
```

`message` có thể chứa dấu nháy, backslash, newline hoặc cú pháp khác làm thay đổi cách parser hiểu rule.

**Giải pháp ưu tiên:** Nếu nội dung này là text cần hiển thị cho người dùng, sử dụng DOM text thay vì CSS `content`:

```javascript
const notice = document.createElement("span");
notice.className = "notice-text";
notice.textContent = userMessage;
container.appendChild(notice);
```

CSS chỉ làm nhiệm vụ trình bày:

```css
.notice-text {
  font-weight: 600;
  color: #233344;
}
```

Nếu một ứng dụng chuyên biệt thực sự cần sinh CSS string từ dữ liệu (ví dụ một trình biên dịch CSS), phải dùng **CSS string serializer/AST builder được kiểm chứng** theo CSS Syntax, xử lý đúng dấu nháy, backslash, newline, control characters và đặc điểm parser đích. Đừng tự coi `JSON.stringify(message)` là CSS serializer phổ quát: **JSON string và CSS string có escape grammar khác nhau**, nhất là các escape xuống dòng và Unicode.

Và đừng dùng `CSS.escape(message)` để thay CSS string encoder: `CSS.escape` dành cho **identifier**, không phải một string literal hoàn chỉnh.

## 10. CSS URL context: mã hóa chuỗi chưa đủ, phải kiểm soát đích

CSS cho phép URL trong nhiều thuộc tính:

```css
.avatar {
  background-image: url("/assets/default-avatar.png");
}
```

Nếu người dùng có thể cung cấp `backgroundUrl`, cần nghĩ đến những việc **browser sẽ làm với URL**: tải ảnh/font/resource, gửi request tới origin bên ngoài, có thể kèm metadata HTTP theo chính sách trình duyệt, hoặc gây ra các tác động riêng của trình render.

Một pattern rủi ro:

```javascript
// Không nhận raw CSS value/URL từ client rồi tin rằng đã an toàn.
element.style.backgroundImage = "url(" + request.backgroundUrl + ")";
```

Giải pháp tốt là **mapping ID của asset do hệ thống quản lý** sang URL đã được cấp quyền:

```javascript
const BACKGROUNDS = Object.freeze({
  plain: "/assets/background-plain.png",
  mesh: "/assets/background-mesh.png",
});

function applyBackground(element, backgroundId) {
  if (!Object.hasOwn(BACKGROUNDS, backgroundId)) {
    throw new Error("Background không hỗ trợ");
  }
  const trustedUrl = BACKGROUNDS[backgroundId];

  // URL ở đây là hằng do server/app quản lý, không đến trực tiếp từ request.
  element.style.backgroundImage = 'url("' + trustedUrl + '")';
}
```

Nếu nghiệp vụ bắt buộc hỗ trợ URL động, phải định nghĩa **URL policy**:

1. Parse URL bằng API URL chuẩn, không chỉ regex đầu chuỗi.
2. Chỉ chấp nhận scheme như `https:` (hoặc URL nội bộ theo contract), từ chối các protocol không được phép.
3. Giới hạn origin/hostname hoặc ánh xạ asset ID về CDN đáng tin; lưu ý redirect và domain wildcard.
4. Kiểm tra chủ sở hữu/tenant của tài nguyên trong storage/CDN nếu là asset riêng.
5. Chặn đường fetch ngoài ý định khi rendering ở server (PDF renderer/browser automation) bằng network policy; URL validation không thay SSRF defense.
6. Giới hạn kích thước, loại tài nguyên, format và khả năng truy cập; tránh tải quá nhiều URL trong một trang.
7. Serialize giá trị CSS URL theo API/thư viện có hỗ trợ, không tự nối input raw vào `url(...)`.
8. Thiết lập CSP, Referrer-Policy và các giới hạn request phù hợp như defense in depth.

**Không mặc định `url(javascript:...)` trong CSS hiện đại là một cơ chế đáng tin để thực thi JavaScript**. Phần lớn ngữ cảnh resource-loading CSS hiện đại không chạy JavaScript qua URL kiểu đó; nhưng **điều này không làm cho CSS URL tùy ý trở nên an toàn**. Các request bên ngoài, truy cập tới tài nguyên và tương tác với những renderer/engine khác vẫn phải kiểm soát.

## 11. CSS @import, @font-face và nguồn tải tài nguyên

Khi client điều khiển **nguyên stylesheet source**, họ có thể ảnh hưởng các at-rule hoặc font/resource declarations ngoài một màu sắc đơn lẻ:

```css
@import url("https://styles.example.test/theme.css");

@font-face {
  font-family: "TrustedUI";
  src: url("/assets/trusted-font.woff2") format("woff2");
}
```

Trong mẫu trusted, các nguồn tài nguyên do ứng dụng định nghĩa và kiểm tra. Nếu người dùng được phép thêm `@import`, `@font-face` hoặc `background-image` tùy ý, ứng dụng phải xét đến:

- Trình duyệt tải CSS/font/image từ bên ngoài;
- Mức độ tin cậy của origin tải stylesheet;
- Khả năng thay đổi trình bày nhằm giả mạo trạng thái giao diện;
- Chính sách CSP `style-src`, `font-src`, `img-src` và các chỉ thị khác phù hợp loại tài nguyên;
- Browser cache và hành vi truy cập mạng của PDF/email renderer nếu có;
- Giới hạn số request và kích thước tài nguyên.

Không tự động cho phép một URL chỉ vì có đuôi `.css`, `.png` hay `.woff2`. Tên file và extension không chứng minh nội dung, origin hoặc quyền sử dụng.

Nếu sản phẩm chỉ cần 3 theme, cho user chọn **theme ID** là đủ; không nên mở API nạp stylesheet bất kỳ.

## 12. HTML style attribute: hai lớp encoding liên tiếp

Giả sử một template server-side sinh:

```html
<div style="color: USER_VALUE">Nội dung</div>
```

Ở đây `USER_VALUE` đi qua **hai ngữ cảnh**:

1. **HTML attribute context:** cần giữ nội dung trong một attribute, không tạo attribute hoặc element mới.
2. **CSS property value context:** chỉ cho phép một giá trị màu, không biến thành CSS declaration hoặc resource reference khác.

**Chỉ HTML escaping không đủ.** Giá trị có thể không thoát attribute nhưng vẫn được CSS parser coi là property/value không phù hợp, ví dụ `red; display: none`.

**Chỉ CSS escaping cũng không đủ.** Nếu ứng dụng tạo HTML source trực tiếp, dấu nháy HTML vẫn có thể thay đổi attribute boundary theo cách CSS engine chưa kịp xử lý.

Trong hệ thống phải sinh HTML string ở server, thứ tự tư duy đúng là:

```text
Raw input
  -> parse/validate thành kiểu Color (ví dụ #RRGGBB)
  -> serialize CSS color value đúng ngữ cảnh
  -> đưa vào template HTML qua engine có HTML attribute escaping
  -> browser HTML parser -> CSS parser
```

Nhưng **ưu tiên** dùng template không cho user chọn CSS syntax:

```html
<div class="status-chip status-chip--ok">Nội dung</div>
```

hoặc gán CSSOM ở client từ giá trị đã kiểm tra. Nếu HTML template engine có chế độ autoescape, vẫn không được truyền một chuỗi `style` hoàn chỉnh do user tạo và kỳ vọng autoescape sẽ biến CSS thành an toàn.

## 13. Style element: HTML raw-text parser tạo thêm ranh giới

Dữ liệu nhúng vào `<style>` có một rủi ro đặc biệt vì đây là **HTML raw-text element**. HTML parser xử lý phần tử `<style>` trước khi CSS parser diễn giải CSS bên trong.

```html
<style>
  .user-preview {
    color: #336699;
  }
</style>
```

Nếu server xây phần source:

```javascript
// RỦI RO: userCss được coi là CSS source bên trong HTML.
const html = "<style>" + userCss + "</style>";
```

thì không chỉ có khả năng thêm CSS rule: chuỗi có ý nghĩa kết thúc style element trong HTML source có thể làm **thoát khỏi phần tử `<style>`** trước khi CSS escaping/grammar được áp dụng. Vì vậy, không nhúng CSS source từ user trực tiếp vào HTML document.

**Điểm quan trọng:** Một hàm chỉ biết escaping theo CSS token **không tự giải quyết** lớp HTML raw-text parsing. Cần tránh đưa input vào đây, giữ stylesheet trusted hoặc dùng API/serializer thích hợp với toàn bộ chuỗi parser và chính sách output.

Nếu ứng dụng cung cấp trình chỉnh CSS trực tuyến, phải xem đó là **user-authored stylesheet** và thiết kế chính sách/sandbox/rủi ro tương ứng. Không coi nó là một ô text đơn thuần.

## 14. CSS custom properties: biến CSS không phải parameterized query

Custom properties:

```css
.card {
  background-color: var(--card-accent);
}
```

Có thể được set bằng CSSOM:

```javascript
card.style.setProperty("--card-accent", requireHexColor(userColor));
```

Khi giá trị đã được giới hạn vào một kiểu màu, pattern này khá dễ kiểm tra. Nhưng nếu API chấp nhận:

```javascript
card.style.setProperty("--user-value", userProvidedCssText);
```

thì **custom property có thể chứa token CSS** và sẽ được tiêu thụ tại nơi dùng `var(--user-value)`. Giá trị đó có thể ảnh hưởng một property nhạy cảm, ví dụ `background-image` hoặc `display`, tùy code sử dụng biến.

Do đó:

- Không xem `var(--name)` là cơ chế parameter binding an toàn kiểu SQL prepared statement.
- Kiểm tra **điểm tiêu thụ** custom property, không chỉ nơi lưu.
- Xác định miền giá trị hợp lệ cho từng custom property, ví dụ màu hex, số trong khoảng hoặc spacing token.
- Không cho client tạo tên custom property tùy ý nếu tên ảnh hưởng nhiều thành phần giao diện.
- Không chấp nhận “CSS fragment” rồi đưa vào các biến được sử dụng ở URL, content hoặc declaration khác.
- Nếu có CSS registration/typed custom properties phù hợp nền tảng, xem đó là công cụ bổ sung chứ không thay authorization và source control.

Custom property có thể rất hữu ích cho theme nhưng cần **hợp đồng kiểu** rõ ràng.

## 15. React, Vue và CSS-in-JS: autoescaping HTML không đồng nghĩa CSS validation

Các frontend framework giúp giảm lỗi HTML injection bằng cách tạo DOM từ dữ liệu và escape text theo ngữ cảnh. Tuy nhiên, việc này không tự giải quyết mọi ngữ nghĩa CSS.

### React

Ví dụ:

```jsx
function ProfileName({ displayName }) {
  return <span>{displayName}</span>;
}
```

`displayName` được đưa như text, không trở thành HTML source. Nhưng ở style:

```jsx
function ColorPreview({ userColor }) {
  return <span style={{ color: userColor }}>Xem trước</span>;
}
```

`style` là object JavaScript, giúp tránh nhiều lỗi do ghép HTML/CSS source, nhưng **userColor vẫn phải được validate** theo domain nếu người dùng không được chọn mọi giá trị CSS hợp lệ.

Bản tốt hơn:

```jsx
const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;

function ColorPreview({ userColor }) {
  const color = HEX_COLOR.test(userColor) ? userColor : "#223344";
  return <span style={{ color }}>Xem trước</span>;
}
```

Nếu chấp nhận URL và dựng `backgroundImage` từ input, cần URL policy và serialization riêng. Không dựa vào “React escape JSX” để kết luận mọi CSS URL đều an toàn.

### Vue

Với Vue, binding object vào `:style` hoặc chọn class qua `:class` có thể giúp giữ cấu trúc rõ ràng:

```vue
<template>
  <div :class="themeClass">{{ displayName }}</div>
</template>
```

`themeClass` cần đến từ **allowlist của component**, không phải lấy một chuỗi class/CSS với mọi giá trị tùy ý từ backend. Các tính năng `v-html` hoặc raw HTML có boundary khác với text binding và cần xử lý riêng.

### CSS-in-JS và template literals

Một số thư viện cho viết CSS trong JavaScript:

```javascript
// RỦI RO nếu rawInput được nối trực tiếp vào CSS source.
const cssRule = ".card { color: " + rawInput + "; }";
```

Việc “trông giống JavaScript” không biến mảnh đó thành dữ liệu an toàn. Tùy thư viện, interpolation có thể tạo CSS source, CSS token hoặc áp dụng serializer. Phải xác minh **API cụ thể và version**; ưu tiên typed prop, theme tokens, và mapping style cố định. Đừng mặc định mọi CSS-in-JS tự sanitize giá trị của user.

## 16. Rich text, HTML sanitization và style attribute

Một số sản phẩm cho phép người dùng nhập rich text hoặc HTML: mô tả sản phẩm, trang nội bộ, bài viết CMS, chữ ký email. Khi nội dung đi vào HTML sanitizer, cần quyết định rõ **có cho phép style attribute hoặc CSS tự viết hay không**.

Lựa chọn an toàn nhất cho nội dung chỉ cần định dạng cơ bản thường là:

- Cho phép tập HTML tag hữu hạn như paragraph, heading, emphasis, list.
- Bỏ `<style>`, inline event handlers, các tag/script/resource không cần.
- **Không cho phép `style` attribute tùy ý**, hoặc chỉ cho một tập property/value cực hạn chế do sanitizer đáng tin hỗ trợ.
- Kiểm soát URL ở `href`, `src` và các thuộc tính resource khác.
- Render bằng DOM/text APIs an toàn; tránh đưa nội dung đã sanitizer qua parser/template một lần nữa.
- Giữ version/config của sanitizer và kiểm thử với nội dung thực tế.

Nếu nghiệp vụ thật sự cần cho phép CSS trong rich text:

1. Sử dụng **HTML sanitizer** có hỗ trợ CSS sanitization phù hợp, không tự viết regex.
2. Cấu hình allowlist theo **property**, **kiểu value**, **URL policy**, **at-rule** và **selector scope**.
3. Cân nhắc **isolation bằng iframe/sandbox/origin riêng** cho tài liệu không tin cậy có CSS tùy biến, tùy mô hình trình duyệt và quyền dữ liệu.
4. Không chấp nhận một bộ sanitization hoạt động cho HTML fragment rồi suy ra nó xử lý tốt cả standalone CSS.
5. Kiểm thử cả SVG, MathML, foreign content và các context mà hệ thống cho phép; nếu không cần thì loại bỏ chúng.
6. Theo dõi thay đổi parser/browser/sanitizer, vì chuẩn CSS/HTML và các extension tiếp tục phát triển.

**Lưu ý:** Một thư viện sanitizer có mặc định an toàn cho HTML text không tự đảm bảo cấu hình tùy biến cho phép `style` vẫn an toàn. Cần xem policy và test sau mỗi thay đổi.

## 17. CSP: lớp phòng vệ bổ sung, không phải bộ mã hóa CSS

**Content Security Policy (CSP)** được browser dùng để hạn chế một số loại nguồn nội dung và hành vi. Với CSS:

- `style-src` kiểm soát nguồn stylesheet và các loại inline style theo quy tắc của CSP;
- `style-src-elem` và `style-src-attr` có thể tách chính sách đối với phần tử stylesheet và style attribute ở những browser hỗ trợ;
- `img-src`, `font-src`, `connect-src` và các chỉ thị tài nguyên khác giới hạn các loại request tương ứng;
- `script-src` hỗ trợ phòng chống nhiều đường thực thi script nhưng không thay output encoding.

Ví dụ một policy khởi đầu cần **được thử nghiệm với frontend thật**:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'
```

Policy này có thể ảnh hưởng inline styles và cơ chế render của framework. Trong dự án thật, cần xác định nonce/hash cho những inline resource đáng tin nếu cần, kiểm tra browser support, báo cáo vi phạm và tránh thêm `'unsafe-inline'` chỉ để xử lý lỗi một cách vội vàng.

**Giới hạn của CSP:**

1. CSP **không làm CSS value do user nhập trở nên hợp lệ về nghiệp vụ**.
2. Một stylesheet hợp lệ từ nguồn được phép vẫn có thể chứa rule gây hại về giao diện nếu source bị user kiểm soát.
3. CSP có thể giảm khả năng load tài nguyên từ origin không được phép nhưng **không thay URL allowlist hoặc phân quyền tài nguyên**.
4. Cách CSSOM/inline styles tương tác với chính sách CSP có chi tiết phụ thuộc browser, version và kiểu API; kiểm thử trên nền tảng thực.
5. CSP không chứng minh rằng XSS, SSTI hoặc CSS injection không còn khi cấu trúc source vẫn được ghép từ dữ liệu.

CSP nên được xem như **defense in depth**, cùng với template cố định, typed value, URL policy và kiểm thử.

## 18. CSS injection có thể gây hậu quả gì?

Một số hậu quả **không cần thực thi JavaScript**:

| Hành vi bị điều khiển | Ảnh hưởng có thể có | Điều kiện cần cân nhắc |
| --- | --- | --- |
| Ẩn cảnh báo | Gán `display: none` hoặc thay visibility | Attacker kiểm soát style của vùng nhạy cảm |
| Giả mạo giao diện | Đặt vị trí, màu, lớp phủ, độ trong suốt | Selector/property có thể tác động diện rộng |
| Che hoặc lệch nút bấm | Thay layout, `pointer-events`, stacking | Có thể dẫn tới UI redressing |
| Tải tài nguyên ngoài ý định | `url()`, `@import`, font/image | Network/CSP/URL policy cho phép |
| Truy vấn tới URL phụ thuộc trạng thái | CSS selector/attribute condition kết hợp resource URL trong một số kỹ thuật | DOM có dữ liệu nhạy cảm, browser/network behavior phù hợp |
| Làm trang khó dùng | CSS cực lớn, animations, layout nặng | Resource budgets và quyền source |
| Rò thông tin qua hệ thống downstream | PDF/email renderer load file/URL/asset | Renderer có quyền mạng/file đặc biệt |

**Không gộp tất cả vào “XSS”.** XSS là khi mã/script ngoài ý định được thực thi trong security context của web application. CSS injection có thể gây **UI manipulation, network requests, thông tin lộ qua side channels** và góp phần vào một chuỗi lỗ hổng, nhưng không phải mọi CSS injection đều tạo được JavaScript execution.

Ngược lại, nếu input CSS còn **phá vỡ HTML attribute hoặc `<style>` boundary**, trình duyệt có thể nhận HTML/script mới; khi đó nguy cơ liên quan trực tiếp đến **HTML injection/XSS**. Vì thế phải phân tích **toàn bộ chuỗi parser**.

## 19. Encoding theo ngữ cảnh và authorization là hai vấn đề khác nhau

Một sản phẩm có thể hỗ trợ tenant đổi avatar, màu thương hiệu hoặc mẫu email. Kể cả khi màu được kiểm tra `#RRGGBB` và ghi vào CSSOM an toàn, người dùng không được phép **đổi giao diện của tenant khác**.

Quy trình đúng:

1. Xác thực principal từ token/session đã xác minh.
2. Xác định tenant và quyền `appearance.update` đối với tenant đó.
3. Parse request theo schema: theme enum, màu hex, kích thước giới hạn.
4. Chuyển thành style/class từ allowlist hoặc CSSOM theo thuộc tính cố định.
5. Lưu cấu hình đã kiểm tra dưới owner/tenant; không để người khác ghi đè.
6. Khi render, dùng cấu hình đúng tenant và cache key có scope.
7. Nếu có URL asset, kiểm tra owner/tenant và quyền truy cập riêng.
8. Kiểm tra dữ liệu hiển thị theo XSS/HTML context; không biến cấu hình style thành HTML/CSS source tự do.

Một `CSS.escape(tenantId)` chỉ làm tenant ID thành identifier đúng cú pháp, **không chứng minh quyền truy cập**. Nếu cache trang/theme của tenant B bị dùng cho tenant A, đó là lỗi phân quyền/cách ly dữ liệu ngoài phạm vi CSS encoding.

## 20. Second-order CSS injection và vòng render nhiều tầng

Dữ liệu nguy hiểm có thể được lưu rất “an toàn” lúc ban đầu:

```text
Lúc lưu:
  INSERT INTO profile(theme_css) VALUES (?)
  -> dùng parameterized SQL, không bị SQL injection.

Lúc render:
  response.write("<style>" + profile.theme_css + "</style>")
  -> theme_css bị biến thành CSS/HTML source.

Kết quả:
  rủi ro CSS injection / HTML injection ở lần sử dụng sau.
```

Đây là một dạng **second-order injection**: dữ liệu đi qua một nơi lưu trữ như data rồi sau đó được diễn giải lại bằng ngôn ngữ mới.

Các nguồn cần audit gồm:

- `theme_css`, `customStyle`, `fontUrl`, `backgroundImage` từ database;
- Rich-text HTML của người dùng được cache hoặc lưu trong CMS;
- “Mã CSS” do tenant admin nhập và publish cho cả tổ chức;
- Mẫu email/PDF chứa style được chèn từ file import;
- Cấu hình từ webhook hoặc hệ thống đối tác;
- Nội dung xuất từ trình soạn thảo và được render lần thứ hai;
- Theme/version cũ được cache không đúng key tenant.

Không được coi chuỗi trong database là trusted CSS chỉ vì nó “đã qua backend”. Hãy giữ nguyên hợp đồng **theme token hoặc typed property**, áp quyền phiên bản và tránh parse lại text thành CSS source.

## 21. Checklist code review cho CSS context encoding

Khi đọc frontend/backend/template code, nên kiểm tra:

1. Có field `css`, `style`, `theme`, `color`, `font`, `background`, `selector`, `className` hoặc `customProperties` từ client không?
2. Giá trị đi vào **HTML source**, `style` attribute, `<style>`, CSS-in-JS source, `insertRule`, `cssText` hay CSSOM property?
3. Có **nhiều parser liên tiếp** (HTML → CSS, CSS → URL, template → HTML → CSS) không?
4. Nếu chèn một **identifier**, có dùng `CSS.escape()` đúng cho **phần identifier** không?
5. Nếu là property name, có **allowlist cố định** không?
6. Nếu là property value, có schema/typed validation và giới hạn khoảng không?
7. Có tin HTML escaping hoặc JSON.stringify tự giải quyết CSS grammar không?
8. Có chèn untrusted string vào CSS `content` hoặc stylesheet source không? Có thể dùng DOM text thay thế không?
9. Có URL trong CSS không? Đã kiểm tra scheme/origin/resource/tenant/network policy chưa?
10. Có cho client chọn raw selector, class list hoặc `@import` ngoài policy không?
11. Có đưa user CSS vào `<style>` hoặc HTML string có khả năng phá raw-text/attribute boundary không?
12. Có cho phép HTML `style` attribute từ rich text không? Sanitizer có CSS policy thực sự không?
13. Có custom filters/helpers/CSS-in-JS plugin nào chèn mảnh source không?
14. CSP có được thiết kế và test trên browser thật không? Có bị nới lỏng vô tình không?
15. Có mở đường đọc nội dung DOM hoặc tải URL ra ngoài thông qua CSS không?
16. Theme/asset có đúng **principal/tenant/action** và cache scope không?
17. Input size, số rule, số URL và output/resource usage có bị giới hạn không?
18. Có test các ký tự đặc biệt, nhiều context và các phiên bản browser/renderer tương ứng không?

Dùng static analysis để tìm `innerHTML`, `insertRule`, `cssText`, `setAttribute("style", ...)`, `<style>` hoặc CSS-in-JS interpolation là bước tìm ứng viên. **Không phải mọi lần sử dụng API này đều có injection**; phải theo luồng nguồn dữ liệu tới đúng sink và kiểm tra cơ chế bảo vệ.

## 22. Bộ kiểm thử CSS context encoding

Dùng tài khoản thử nghiệm và DOM/HTML fixture không chứa secret thật. Với nhiều tenant, tạo hai bộ cấu hình khác nhau và chỉ cho một principal được sửa một bên. Kiểm tra **DOM/CSSOM thực tế**, **request mạng** và **quyền**, không chỉ HTTP status.

| Ca kiểm thử | Input hoặc hoàn cảnh | Kết quả mong đợi |
| --- | --- | --- |
| Màu hợp lệ | `#12AB34` | Property `color` đúng, không đổi property khác |
| Màu thiếu ký tự | `#123` theo contract chỉ RRGGBB | Bị từ chối |
| Màu ngoài kiểu | Object/array/null | Bị từ chối trước CSSOM |
| Declaration fragment | `red; display: none` | Không được chấp nhận như màu |
| URL trong color | `url(https://example.test/a)` | Bị từ chối |
| Dấu nháy HTML | Text chứa `"`, `'`, `<`, `>` | Không phá attribute/markup |
| CSS separator | Input chứa `;`, `{`, `}` | Không tạo thêm CSS rule/declaration |
| Selector dấu đặc biệt | ID chứa `:`, `.`, `]` | `CSS.escape` hoặc getElementById chọn đúng ID |
| Selector tùy ý | Client gửi `body *` | Không được coi là selector được phép |
| Class lạ | `theme-admin-overlay` không thuộc allowlist | Bị từ chối |
| CSS string text | Text chứa dấu nháy/backslash/newline | Hiển thị như text, không parse lại thành CSS |
| Ký hiệu template | Chuỗi có `{{ ... }}` | Không đánh giá lại bởi template engine |
| URL ngoài origin | CSS background tới host lạ | Bị policy từ chối, không tạo request |
| URL protocol lạ | URL không thuộc scheme cho phép | Bị từ chối |
| @import | Client cố thêm source at-rule | Không có khả năng chèn stylesheet tự do |
| Custom property | Giá trị ngoài miền màu cho `--card-accent` | Bị từ chối ở điểm set và tiêu thụ |
| Style tag closure | Input có chuỗi giống thẻ kết thúc | Không được đặt vào `<style>` source |
| Rich text style | HTML chứa `style` không được phép | Sanitizer loại bỏ hoặc giới hạn theo policy |
| React/Vue binding | Value do client cung cấp | Không bypass contract chỉ vì framework escape HTML |
| CSP | Stylesheet/URL ngoài nguồn cho phép | Chính sách hoạt động như thiết kế |
| CSS side effect | Input muốn ẩn cảnh báo/đè lớp phủ | Property allowlist ngăn hành vi ngoài yêu cầu |
| Tenant khác | A đổi theme/asset của B | Authorization từ chối trước khi lưu/render |
| Cache scope | A/B cùng template ID | Không lẫn theme hoặc dữ liệu |
| Resource exhaustion | Input/theme lớn, nhiều asset | Bị hạn chế kích thước và request |
| Downstream PDF | CSS trong report gọi resource ngoài policy | PDF renderer bị hạn chế network/file |

### Ví dụ test với CSSOM và bộ kiểm tra màu

```javascript
function requireHexColor(value) {
  if (typeof value !== "string" || !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new TypeError("Màu không hợp lệ");
  }
  return value;
}

function applyColor(node, input) {
  node.style.setProperty("color", requireHexColor(input));
}

const node = document.createElement("div");
applyColor(node, "#112233");

console.assert(node.style.getPropertyValue("color") !== "");
console.assert(node.style.getPropertyValue("display") === "");

let rejected = false;
try {
  applyColor(node, "red; display: none");
} catch (e) {
  rejected = e instanceof TypeError;
}
console.assert(rejected);
console.assert(node.style.getPropertyValue("display") === "");
```

Test thực tế cần chạy trong test runner và browser được hỗ trợ; `console.assert` chỉ là minh họa. Bên cạnh unit test phải có integration test quan sát DOM, style, network, sanitizer, CSP và authorization với dữ liệu của hai tenant.

**Không kết luận an toàn chỉ vì browser không thực thi một chuỗi `javascript:` trong background image.** Rủi ro còn có thể là tải tài nguyên, UI redressing, dữ liệu ngoài quyền hoặc HTML boundary ở ngữ cảnh khác.

## 23. Tình huống thực hành: trang tùy biến thương hiệu đa tenant

Một dịch vụ SaaS cho phép doanh nghiệp cấu hình trang hóa đơn. API:

```json
{
  "tenantId": "tenant-b",
  "accentColor": "#336699",
  "backgroundUrl": "https://outside.example.test/track.png",
  "customCss": ".invoice { display: none; }"
}
```

Backend viết:

```javascript
// KHÔNG AN TOÀN — minh họa nhiều ranh giới bị trộn lẫn.
const html =
  '<style>.invoice { color: ' + body.accentColor +
  '; background-image: url("' + body.backgroundUrl +
  '"); }</style>' +
  '<div class="invoice">' + invoiceMarkup + '</div>' +
  '<style>' + body.customCss + '</style>';

return html;
```

Người gọi đang đăng nhập ở tenant A, nhưng có thể gửi `tenantId=tenant-b`. `invoiceMarkup` còn chứa dữ liệu lấy từ database.

**Câu hỏi:** Có những lỗi nào? Chỉ thêm HTML escaping hoặc bật CSP có đủ không? Hãy đề xuất hợp đồng API và luồng sửa.

### Phân tích lỗi

1. **Trộn CSS value vào HTML/CSS source:** `accentColor` bị ghép vào declaration. Nó phải được validate như kiểu màu đã định nghĩa; HTML escaping không thay CSS validation.
2. **URL ngoài policy:** `backgroundUrl` do client cung cấp có thể làm browser/PDF renderer gửi request tới host không được phép. Cần asset ID hoặc URL policy/sandbox.
3. **Raw stylesheet injection:** `customCss` đưa vào nguyên `<style>`, có thể thay đổi selector, rule, at-rule, layout hoặc chạm vào HTML raw-text boundary.
4. **HTML injection/XSS:** `invoiceMarkup` có thể là HTML đáng tin hoặc dữ liệu thô; nếu được ghép từ nội dung user và không output-encode theo context, cần xử lý độc lập.
5. **Authorization:** `tenantId` tự khai không chứng minh quyền. Principal ở A không được đổi cấu hình hoặc xem hóa đơn B.
6. **CSP không thay sửa code:** Một policy có thể ngăn một số resource/inline style, nhưng không bảo đảm CSS source chỉ mang ý nghĩa “đổi màu”.
7. **Lỗi cache/version:** HTML và template cần gắn đúng tenant/config version; không dùng chung một bản render cho A và B.
8. **Ngữ cảnh downstream:** Nếu email/PDF renderer xử lý HTML này, cần thêm policy tải file/URL, resource quotas và XSS/HTML sanitization phù hợp.

### Thiết kế lại

Request theo dữ liệu có cấu trúc:

```json
{
  "tenantId": "tenant-a",
  "theme": "ocean",
  "accentColor": "#336699",
  "backgroundAssetId": "bg_7e2b9c"
}
```

Luồng:

```text
HTTP request
  -> authenticate principal
  -> authorize appearance.update trong tenant được chọn
  -> validate theme enum + accentColor #RRGGBB + assetId
  -> kiểm tra backgroundAssetId thuộc tenant và đúng loại ảnh
  -> lưu theme tokens có cấu trúc, không lưu CSS source tùy ý
  -> render trusted template + HTML-escaped data
  -> apply class/theme và fixed CSS property value
  -> CSP/URL/network policy + cache theo tenant
  -> trả HTML/preview chỉ cho người nhận được phép
```

Ở frontend:

```javascript
const themeClasses = {
  ocean: "invoice-theme-ocean",
  neutral: "invoice-theme-neutral",
};

function renderAppearance(root, config) {
  if (!Object.hasOwn(themeClasses, config.theme)) {
    throw new Error("Theme không hợp lệ");
  }
  const themeClass = themeClasses[config.theme];

  root.className = "invoice " + themeClass;
  root.style.setProperty("color", requireHexColor(config.accentColor));
  // Background asset lấy từ URL tin cậy do server xác minh và cấp.
}
```

Nếu sản phẩm **thật sự cần user-authored CSS**, đó phải là chức năng riêng: sanitizer/AST policy cho property, selector, at-rule và URL; giới hạn scope, môi trường render cách ly khi thích hợp, quota, approval/versioning và kiểm thử trên browser/renderer thật. Không thêm trường `customCss` vào API đổi màu chỉ vì muốn “linh hoạt”.

### Ca kiểm thử bắt buộc

Ít nhất cần: CSS separator injection, chuỗi giống kết thúc style tag, ID/class chứa ký tự đặc biệt, URL ngoài allowlist, theme lạ, màu ngoài format, CSS tùy ý bị từ chối, principal A không sửa được theme B, HTML invoice data không thành markup trái phép, và PDF renderer không tải tài nguyên ngoài network policy.

## 24. Ghi nhớ

**CSS context encoding chỉ có ý nghĩa khi xác định đúng vị trí mà dữ liệu được sử dụng.** Một **CSS identifier** có thể cần `CSS.escape()`, nhưng **CSS string, property value, URL, selector structure, custom property, HTML `style` attribute và `<style>` source** là các ngữ cảnh khác nhau; không có một hàm escape tổng quát an toàn cho tất cả.

Ưu tiên **class/theme cố định**, **typed value validation**, **CSSOM APIs** với property do server quyết định, URL/resource allowlist và **HTML output encoding** ở đúng lớp. Không nhận raw stylesheet hoặc `cssText` từ client nếu nghiệp vụ chỉ cần đổi màu, kích thước hay theme. Đặt **CSP**, CSS/HTML sanitization, resource limits và runtime isolation ở những trường hợp thực sự cần như các lớp phòng vệ bổ sung — không dùng chúng để che một đường data-to-source chưa được sửa. Cuối cùng, luôn kiểm tra **quyền tenant/đối tượng**, second-order sources, luồng HTML → CSS → URL và kết quả render để giữ dữ liệu không tin cậy nằm đúng vai trò **dữ liệu**, không trở thành cú pháp điều khiển ngoài ý định.

