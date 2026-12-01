# CSS injection: ngăn dữ liệu không tin cậy trở thành quy tắc giao diện và URL tài nguyên

## 1. CSS injection là gì?

**CSS injection** xảy ra khi dữ liệu từ nguồn không tin cậy bị đưa vào vị trí mà trình duyệt hoặc một công cụ dựng giao diện **phân tích như cú pháp CSS**, thay vì xử lý như giá trị nghiệp vụ đã giới hạn. Kẻ kiểm soát dữ liệu có thể thay đổi khai báo style, selector, quy tắc hoặc nguồn tài nguyên mà ứng dụng không dự định cho phép.

CSS (*Cascading Style Sheets*) chủ yếu điều khiển cách trình bày: màu sắc, kích thước, vị trí, tính hiển thị, hiệu ứng và việc tải một số tài nguyên như ảnh hoặc font. Vì thế, hậu quả CSS injection có thể gồm:

- Ẩn thông báo bảo mật, trạng thái lỗi hoặc nội dung quan trọng.
- Làm thay đổi bố cục, che một phần giao diện, tạo hiệu ứng giả mạo và gây nhầm lẫn cho người dùng.
- Kích hoạt request tới tài nguyên ngoài chính sách qua những URL được CSS tham chiếu, từ đó gây rủi ro riêng tư, theo dõi hoặc tiêu thụ tài nguyên.
- Trong một số điều kiện và tùy đặc tính trình duyệt, góp phần tạo kênh rò rỉ thông tin dựa trên selector và yêu cầu tải tài nguyên. Không nên giả định mọi kỹ thuật như vậy đều hoạt động trên mọi browser.
- Ảnh hưởng tính sẵn sàng khi có animation, filter, font hoặc lượng CSS quá lớn.

**CSS injection không đồng nghĩa với việc JavaScript chắc chắn được thực thi.** Những cơ chế CSS cũ có thể dẫn tới script execution trong trình duyệt lỗi thời không đại diện cho trình duyệt hiện đại. XSS có thể xuất hiện khi chuỗi được ghép vào HTML hoặc script sink khác, nhưng rủi ro **giao diện và tài nguyên** của CSS vẫn đáng quan tâm kể cả khi không có JavaScript execution.

Bài học thuộc chương **CSS và URL** của mô-đun **Injection Prevention**. Nó áp dụng nguyên tắc chung với SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: **dữ liệu không tin cậy không được tự quyết định cú pháp hoặc hành vi tại sink**. Tuy nhiên, CSS có grammar riêng, nên HTML escaping, URL encoding hay SQL parameterization không phải một phương pháp “sanitize CSS” phổ quát.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **HTML parsing**, **CSS parsing**, **URL parsing** và ngữ cảnh DOM/CSSOM.
2. Nhận diện nguồn và sink thường dẫn đến CSS injection.
3. Biết khi nào nên chọn CSS class đã định nghĩa sẵn, khi nào có thể gán một giá trị CSS đã kiểm tra chặt.
4. Hiểu vì sao `CSS.escape()` chỉ phục vụ một số vị trí selector/identifier, không phải sanitizer cho cả CSS stylesheet.
5. Kiểm soát `url(...)`, CSS custom properties, stylesheet động và các đoạn style do người dùng gửi.
6. Áp dụng giới hạn dữ liệu, sanitizer có parser, CSP và kiểm thử browser như những lớp phòng vệ bổ sung.

## 2. Ranh giới tin cậy: dữ liệu đi vào CSS parser bằng cách nào?

Một ứng dụng thường bắt đầu từ nhu cầu hợp lệ: cho người dùng chọn màu nút, độ rộng thanh tiến độ, giao diện sáng/tối hoặc ảnh nền. Lỗi xuất hiện khi thay vì nhận **loại tùy chọn có cấu trúc**, ứng dụng ghép thẳng chuỗi tùy ý vào source CSS.

```mermaid
flowchart TD
    A["Input HTTP / DB / theme config / CMS"] --> B{"Dữ liệu được sử dụng thế nào?"}
    B -->|"Ghép thành CSS source / cssText / rule"| C["CSS parser hoặc stylesheet compiler"]
    C --> D["Thay đổi style, selector, URL tài nguyên"]
    D --> E["UI/UX, privacy, tải tài nguyên, hiệu năng"]
    B -->|"Schema + enum + giới hạn kiểu"| F["Class/thuộc tính do app quyết định"]
    F --> G["CSSOM property với giá trị đã kiểm tra"]
    G --> H["Browser áp dụng style theo hợp đồng"]
```

Ví dụ mô hình:

```text
Yêu cầu nghiệp vụ:
    user chọn "warning" hoặc "success"

Thiết kế đáng tin:
    "warning" -> class "status-warning"
    "success" -> class "status-success"

Thiết kế không đáng tin:
    user gửi nguyên CSS:
      "color: orange; ...;"
    ứng dụng đặt vào style hoặc stylesheet
```

Trong thiết kế thứ hai, chương trình không còn chỉ nhận một lựa chọn của nghiệp vụ; nó trao quyền viết **khai báo CSS** cho người gửi.

### Những nguồn dữ liệu ít tin cậy

- Query/body/header HTTP, dữ liệu trong form hoặc URL fragment.
- Theme settings từ hồ sơ người dùng, database, queue, file cấu hình hoặc API đối tác.
- CSS/HTML/Markdown do người dùng nhập trên CMS hoặc rich text editor.
- Plugin, extension, script của bên thứ ba, dữ liệu tổng hợp từ LLM.
- Một giá trị “đã được kiểm tra” lúc lưu nhưng về sau được đưa tới **sink khác**.

Dữ liệu được lưu trong database **không tự trở thành trusted**. Nếu một người có quyền chỉnh sửa trường `themeCss`, hệ thống render sau đó vẫn phải xét trường ấy như source CSS không tin cậy.

## 3. Các sink CSS cần nhận diện khi code review

| Sink | Ví dụ | Vì sao cần cảnh giác |
| --- | --- | --- |
| `element.style.cssText` | Gán chuỗi khai báo CSS | Parser có thể nhận **nhiều declaration** từ input. |
| `element.setAttribute("style", value)` | Gán nội dung thuộc tính style | Giá trị bị phân tích như CSS declaration list. |
| Nội suy trong `<style>...` | Server tạo stylesheet từ raw data | Input có thể thay đổi khai báo/quy tắc; còn liên quan HTML parsing. |
| `styleElement.textContent` | Chèn CSS source qua DOM | Tránh HTML string injection nhưng **vẫn tạo CSS source**. |
| `CSSStyleSheet.insertRule(...)` | Tạo rule mới bằng string | Input có thể điều khiển selector/declaration trong rule. |
| `CSSStyleSheet.replaceSync(...)` | Thay source của stylesheet | Nếu source lấy từ client, client điều khiển cả stylesheet. |
| CSS-in-JS template/string | Nội suy theme hoặc props vào CSS | Source có thể được biên dịch/inject động bởi thư viện. |
| `style.setProperty(name, value)` | Chọn property và giá trị động | Rủi ro lớn nếu `name` tùy ý; `value` cũng cần policy theo property. |
| `style.backgroundImage` | CSS value chứa `url(...)` | Có thể tạo tải tài nguyên ngoài chính sách. |
| CSS custom properties | `--brand: value` và `var(--brand)` | Một giá trị có thể được thay thế vào property khác ở bước sau. |
| Selector string | `querySelector(...)` hoặc dynamic stylesheet selector | Có thể đổi element được chọn/được style, không chỉ riêng câu lệnh CSS. |
| File `.css` tải động | URL stylesheet hoặc plugin theme | Source/nguồn của stylesheet có thể bị thay thế. |

**Không phải mọi sink có cùng mức nguy hiểm.** Gán một property cố định như `element.style.width` qua CSSOM khác với nhận toàn bộ `cssText`; URL trong `background-image` khác với số phần trăm của `width`.

## 4. Anti-pattern: nối raw input vào CSS declaration

### 4.1. Ghép một màu vào `cssText`

Giả sử hệ thống chỉ muốn cho client chọn màu của một badge:

```js
// KHÔNG AN TOÀN: rawColor đến từ user hoặc API ngoài.
function unsafeSetBadgeColor(badge, rawColor) {
  badge.style.cssText = "color: " + rawColor + ";";
}
```

Ứng dụng kỳ vọng `rawColor = "red"`. Nhưng một chuỗi như `"red; visibility: hidden"` có thể trở thành:

```css
color: red;
visibility: hidden;
```

Khi đó user đã thêm **một declaration khác** chứ không chỉ chọn màu. Đây là ví dụ minh họa về **thay đổi giao diện**, không phải mã thực thi hệ điều hành hay payload truy xuất dữ liệu.

Một sửa đổi bề ngoài như đổi `+` thành JavaScript template literal **không giải quyết vấn đề**, vì kết quả vẫn là chuỗi được CSS parser phân tích:

```js
// VẪN LÀ SOURCE CSS CHỨ KHÔNG PHẢI DỮ LIỆU ĐƯỢC KIỂM SOÁT.
badge.style.cssText = `color: ${rawColor};`;
```

### 4.2. Ghép raw input thành rule trong stylesheet

```js
// KHÔNG AN TOÀN: một chuỗi style raw từ cấu hình user.
const cssSource = ".notice { " + userProvidedDeclarations + " }";

const sheet = new CSSStyleSheet();
sheet.replaceSync(cssSource);
document.adoptedStyleSheets = [
  ...document.adoptedStyleSheets,
  sheet,
];
```

`replaceSync` nhận **CSS source**. Nếu `userProvidedDeclarations` được người dùng kiểm soát, chương trình đã giao quyền quyết định các declaration trong rule; với cách ghép khác, input có thể ảnh hưởng cấu trúc selector/rule rộng hơn.

Một stylesheet được đặt bằng `styleElement.textContent = cssSource` cũng không tự an toàn chỉ vì tránh sử dụng `innerHTML`. Điều đó chỉ giúp tránh **HTML source parsing** trên dữ liệu được chèn, trong khi **CSS parsing vẫn diễn ra**.

### 4.3. Ghép CSS vào template HTML

```html
<!-- KHÔNG AN TOÀN nếu VALUE là dữ liệu chưa được kiểm tra -->
<div style="color: VALUE">Thông báo</div>
```

Có **hai lớp parser**:

1. HTML parser đọc thuộc tính `style` và ranh giới của dấu quote.
2. CSS parser đọc nội dung thuộc tính ấy thành danh sách declaration.

HTML attribute encoding giúp dữ liệu không làm vỡ cú pháp HTML, **nhưng không bảo đảm nội dung CSS value/declaration nằm trong tập cho phép**. Một chuỗi đã HTML-escape vẫn có thể mang khai báo CSS không phù hợp sau khi browser parse attribute.

Nếu mục tiêu chỉ là màu status, không cần cho input đi qua hai grammar này: hãy dùng một CSS class đã định nghĩa sẵn.

## 5. CSS injection có thể gây hậu quả gì?

### 5.1. Thay đổi giao diện và lừa người dùng

CSS có thể thay đổi `display`, `visibility`, `opacity`, `position`, `z-index`, `pointer-events` và nhiều property khác. Một rule không được kiểm soát có thể:

- Che cảnh báo và điều kiện sử dụng trước khi người dùng bấm nút.
- Đưa một phần tử hợp lệ ra khỏi vùng nhìn thấy hoặc làm nó không thể tương tác.
- Phủ nội dung giả/mô phỏng một giao diện đáng tin lên giao diện thật.
- Làm người dùng hiểu sai giá trị, trạng thái hoặc lựa chọn mà họ đang xác nhận.

Đây là rủi ro tính toàn vẹn giao diện; không cần phải tạo một `<script>` để gây tác động.

### 5.2. URL trong CSS là một đường tải tài nguyên

Một số CSS property và at-rule có thể tham chiếu URL, ví dụ:

- `background-image: url(...)`
- `list-style-image: url(...)`
- `cursor: url(...)`
- `@font-face` với `src: url(...)`
- `@import` trong stylesheet được browser xử lý theo ngữ cảnh thích hợp.

Nếu attacker có thể chọn URL của một tài nguyên, browser có thể gửi request tới host ngoài chính sách. Hậu quả gồm tracking người xem, tiết lộ một phần thông tin gửi theo network/referrer policy, tiêu thụ mạng hoặc tương tác bất ngờ với đích nội bộ/từ xa tùy môi trường.

Trong những điều kiện nhất định, CSS selector kết hợp việc tải tài nguyên theo trạng thái có thể trở thành kênh rò rỉ dữ liệu. Không nên suy diễn rằng **mọi** CSS injection đều cho phép đọc trực tiếp DOM, cookie hoặc dữ liệu cross-origin: browser origin policy, CSP, thuộc tính DOM và cách CSS được áp dụng ảnh hưởng đáng kể đến kết quả.

### 5.3. CSS injection và XSS không phải một

| Tình huống | Vấn đề chính |
| --- | --- |
| Input làm xuất hiện declaration CSS ngoài mong muốn | CSS injection |
| Input tạo thẻ/attribute HTML trái ý định | HTML injection |
| Input làm trình duyệt thực thi JavaScript trái ý định | XSS |
| Input quyết định URL của một ảnh/font được tải | CSS URL/resource policy, quyền riêng tư |
| Input nằm trong CSS rồi được chèn tiếp vào HTML/script source | Có thể thành HTML/script injection ở **sink sau**, phải xét luồng dữ liệu |

Không dùng lời khẳng định tổng quát “CSS có `javascript:` là thực thi được JavaScript” cho các trình duyệt hiện đại. Một URL scheme bị cấm nên bị chặn theo **chính sách nguồn tài nguyên**, nhưng không cần gán mọi scheme vào một loại exploit giống nhau.

## 6. Biện pháp ưu tiên: class hoặc enum thay vì CSS tự do

Khi nghiệp vụ cho phép chọn một trong vài trạng thái hoặc theme, cách đơn giản và đáng tin cậy là **giữ CSS do developer viết**, còn input chỉ chọn một khóa.

### 6.1. CSS cố định

```css
.status-badge {
  display: inline-flex;
  padding: 0.25rem 0.5rem;
  border-radius: 0.25rem;
}

.status-success {
  color: #14532d;
  background-color: #dcfce7;
}

.status-warning {
  color: #92400e;
  background-color: #fef3c7;
}

.status-error {
  color: #991b1b;
  background-color: #fee2e2;
}
```

### 6.2. TypeScript chọn class từ allowlist

```ts
const CLASS_BY_STATUS = {
  success: "status-success",
  warning: "status-warning",
  error: "status-error",
} as const;

type StatusKey = keyof typeof CLASS_BY_STATUS;

export function setStatusAppearance(
  badge: HTMLElement,
  rawStatus: unknown,
): void {
  if (typeof rawStatus !== "string" ||
      !Object.hasOwn(CLASS_BY_STATUS, rawStatus)) {
    throw new Error("INVALID_STATUS");
  }

  badge.classList.remove(...Object.values(CLASS_BY_STATUS));
  badge.classList.add(
    CLASS_BY_STATUS[rawStatus as StatusKey],
  );
}
```

**Vì sao cách này giảm rủi ro?**

1. Client chỉ chọn `success`, `warning` hoặc `error`, không được tự viết CSS property/value.
2. Tên class và CSS rule được phát hành cùng ứng dụng.
3. `Object.hasOwn` kiểm tra khóa sở hữu thực sự, không cho một tên property nằm ngoài registry quyết định class.
4. Ứng dụng không gọi `cssText`, `replaceSync` hay nối một chuỗi CSS từ raw input.
5. Nếu cần thay theme, có thể dùng registry theme/template tương tự và kiểm tra quyền của người chọn theme.

**Lưu ý:** cho user chọn một lớp CSS có sẵn vẫn phải tuân theo nghiệp vụ. Ví dụ, không thể cho bất kỳ người dùng nào tự đổi nhãn `payment-failed` thành `payment-success` chỉ vì các class đều nằm trong allowlist. **Authorization và xác thực trạng thái thực** độc lập với CSS injection prevention.

## 7. Giá trị CSS động: kiểm tra kiểu, miền giá trị và đơn vị

Một số trường hợp thật sự cần giá trị động, như phần trăm tiến độ hoặc kích thước biểu đồ. Giải pháp là nhận **số có giới hạn** và tự thêm đơn vị do code quyết định, không nhận cả một CSS declaration.

### 7.1. Thanh tiến độ với phần trăm có schema

```ts
export function setProgressWidth(
  bar: HTMLElement,
  rawPercent: unknown,
): void {
  if (typeof rawPercent !== "number" ||
      !Number.isFinite(rawPercent) ||
      rawPercent < 0 ||
      rawPercent > 100) {
    throw new Error("INVALID_PERCENT");
  }

  // Cố định property width và đơn vị %; input chỉ là số.
  bar.style.width = `${rawPercent}%`;
}
```

Ở đây `rawPercent` được kiểm tra **kiểu number**, tính hữu hạn và miền `[0, 100]`. Dấu `%` thuộc code; user không thể chuyển giá trị thành `calc(...)`, `var(...)`, `url(...)` hoặc một declaration mới.

### 7.2. Chọn màu từ tập có chủ đích

```ts
const COLOR_BY_TONE = {
  calm: "#1d4ed8",
  caution: "#b45309",
  critical: "#b91c1c",
} as const;

type Tone = keyof typeof COLOR_BY_TONE;

export function setLabelTone(
  label: HTMLElement,
  rawTone: unknown,
): void {
  if (typeof rawTone !== "string" ||
      !Object.hasOwn(COLOR_BY_TONE, rawTone)) {
    throw new Error("INVALID_TONE");
  }

  label.style.color = COLOR_BY_TONE[rawTone as Tone];
}
```

Nếu product thực sự cho user chọn màu tùy chỉnh, định nghĩa **một định dạng hẹp**, chẳng hạn chỉ màu hex sáu chữ số:

```ts
export function setUserHexColor(
  label: HTMLElement,
  rawColor: unknown,
): void {
  if (typeof rawColor !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(rawColor)) {
    throw new Error("INVALID_COLOR");
  }

  label.style.color = rawColor;
}
```

Một số lưu ý:

- Regex trên **không phải CSS sanitizer tổng quát**; nó chỉ mô tả đúng một kiểu input: `#RRGGBB`.
- Một property khác có grammar khác, không tái dùng regex màu để validate URL, font name, filter, selector hay toàn bộ `style`.
- Không dùng `parseFloat` rồi chấp nhận mọi input vì nó có thể chỉ đọc một tiền tố số và bỏ phần còn lại; hãy parse/validate **toàn bộ giá trị** theo contract.
- Giá trị quá lớn, `NaN`, `Infinity` hoặc số âm không phù hợp có thể gây layout/resource issues dù không thay đổi CSS grammar.
- CSS property setter có khả năng phân tích giá trị theo property và thường **không biến một dấu `;` trong value thành declaration mới** như `cssText`, nhưng nó vẫn không thay thế kiểm soát semantics/URL/giới hạn.

## 8. CSSOM: API có cấu trúc giúp giảm rủi ro nhưng không tự sanitize

DOM có một số API giúp ứng dụng tránh ghép source CSS:

```js
// Property cố định + value được validate từ enum:
element.style.color = "#1d4ed8";

// Giá trị width đã được kiểm tra là số hữu hạn 0..100:
element.style.setProperty("width", "40%");
```

Cách này tốt hơn:

```js
// KHÔNG AN TOÀN: raw input trở thành declaration list.
element.style.cssText = rawStyle;

// KHÔNG AN TOÀN: raw input trở thành nguyên stylesheet rule.
sheet.insertRule(rawRule);
```

Nhưng cần phân biệt các mức cấu trúc:

| Thao tác | Điều được cố định | Điều còn phải kiểm tra |
| --- | --- | --- |
| `style.width = validatedNumber + "%"` | Property, đơn vị | Kiểu/range của số |
| `style.color = allowedHex` | Property | Màu có đúng dạng/tập cho phép |
| `style.setProperty("color", value)` | Tên property | Grammar giá trị theo property; không nhận `value` tùy ý |
| `style.setProperty(rawProperty, value)` | Không cố định tên property | Phải allowlist property; tốt hơn dùng mapping hẳn |
| `style.backgroundImage = value` | Tên property | URL và semantics resource; không dùng CSS text tùy ý |
| `style.cssText = source` | Không giữ cấu trúc declaration | Cần tránh nếu source do user ảnh hưởng |
| `CSSStyleSheet.replaceSync(source)` | Không giữ cấu trúc stylesheet | Source phải trusted hoặc được tạo từ AST/policy |

**Gán CSSOM property an toàn hơn đối với ranh giới declaration**, nhưng không đảm bảo giá trị là **đúng mục đích nghiệp vụ**. Chẳng hạn một URL được đưa vào `backgroundImage` vẫn có thể kích hoạt request ngoài chính sách dù không thêm được declaration khác.

## 9. URL trong CSS: source được phép và chính sách tài nguyên

### 9.1. Vì sao `url(...)` đáng chú ý?

Một khai báo như `background-image` có thể tham chiếu ảnh qua URL. Nếu server chỉ muốn người dùng chọn một icon từ bộ assets nội bộ, không cần nhận URL raw hoặc cả cú pháp `url(...)`.

**Thiết kế không nên dùng:**

```js
// KHÔNG AN TOÀN về quyền quyết định nguồn tài nguyên.
avatar.style.backgroundImage = "url(" + rawImageUrl + ")";
```

Ở đây input vừa quyết định URL tải tài nguyên, vừa bị ghép vào CSS source. Một số cách dùng quote thủ công còn có thể có sai lệch escaping giữa CSS, URL và HTML.

**Thiết kế kiểm soát nguồn:**

```ts
const IMAGE_BY_KIND = {
  verified: 'url("/assets/badges/verified.svg")',
  guest: 'url("/assets/badges/guest.svg")',
  locked: 'url("/assets/badges/locked.svg")',
} as const;

type ImageKind = keyof typeof IMAGE_BY_KIND;

export function setBadgeImage(
  badge: HTMLElement,
  rawKind: unknown,
): void {
  if (typeof rawKind !== "string" ||
      !Object.hasOwn(IMAGE_BY_KIND, rawKind)) {
    throw new Error("INVALID_IMAGE_KIND");
  }

  badge.style.backgroundImage =
    IMAGE_BY_KIND[rawKind as ImageKind];
}
```

Các chuỗi `url(...)` này **đều do developer viết**, không được hình thành từ URL của người dùng. File asset phải nằm trong thư mục chỉ được ghi bởi nguồn triển khai đáng tin. Nếu người dùng có thể thay nội dung asset, policy cần xét thêm loại file, content type và xử lý tại nơi upload.

### 9.2. Khi thật sự cần ảnh từ URL ngoài

Ứng dụng nên ưu tiên một **`<img>` element** với `img.src` gán URL đã validate thay vì xây một chuỗi `background-image: url(...)`. Khi đó trình duyệt vẫn tải tài nguyên nên phải áp allowlist, nhưng ứng dụng tránh tự dựng **CSS string syntax**.

```ts
const IMAGE_ORIGINS = new Set([
  "https://images.example.org",
]);

export function approvedImageUrl(raw: unknown): string {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 2048) {
    throw new Error("INVALID_IMAGE_URL");
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error("INVALID_IMAGE_URL");
  }

  if (parsed.protocol !== "https:" ||
      !IMAGE_ORIGINS.has(parsed.origin) ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new Error("IMAGE_ORIGIN_NOT_ALLOWED");
  }
  return parsed.href;
}

export function showImage(
  img: HTMLImageElement,
  rawUrl: unknown,
): void {
  img.src = approvedImageUrl(rawUrl);
}
```

**Giới hạn của ví dụ:** kiểm tra origin ban đầu không kiểm soát redirect chain của resource, nội dung ảnh, metadata hay quyền truy cập; domain được phép có thể cung cấp nội dung do người khác upload. Với ứng dụng nhạy cảm, cân nhắc image proxy do backend kiểm soát, kiểm tra content type/dung lượng và network/redirect policy ở server. Khi backend tự tải URL, đó còn là bài toán **SSRF**, cần ngăn truy cập IP/network ngoài quyền — kiểm tra phía client không thay thế chính sách server.

`img.src` được gán như URL property chứ không phải chuỗi CSS, nhưng **property setter không có nghĩa URL đã được phép**; URL allowlist vẫn bắt buộc.

### 9.3. @import, @font-face, cursor và nguồn ngoài

Tập hợp property/at-rule có thể tải tài nguyên không chỉ giới hạn ở `background-image`. Một sanitizer CSS hoặc theme compiler phải xét:

- `@import` đưa stylesheet khác vào tài liệu.
- `@font-face src` tải font.
- `cursor: url(...)` tham chiếu cursor image.
- `list-style-image` và những hình nền ở nhiều pseudo-element.
- Những cơ chế tải tài nguyên khác tùy hỗ trợ của engine/browser.

**Không cố khẳng định mọi URL trên đều được phép theo cùng một CSP directive.** `img-src`, `font-src`, `style-src` và các chính sách nguồn khác áp dụng theo loại tài nguyên. Phải kiểm thử trên browser mục tiêu.

## 10. CSS selector injection và giới hạn của `CSS.escape()`

Một chương trình cũng có thể bị tác động khi dữ liệu được nối vào **selector** thay vì declaration.

Ví dụ:

```js
// KHÔNG AN TOÀN về độ tin cậy của selector.
const selected = document.querySelector("#" + rawElementId);
```

Nếu `rawElementId` không phải một identifier hợp lệ hoặc có cú pháp selector, truy vấn có thể chọn sai phần tử hoặc throw `SyntaxError`. Đây là rủi ro **selector injection/selector manipulation**, không nhất thiết là stylesheet injection.

Trong một số trường hợp, `CSS.escape()` giúp escape **một giá trị được dùng ở vị trí CSS identifier**:

```js
function findByIdAsSelector(rawId) {
  if (typeof rawId !== "string" ||
      rawId.length === 0 || rawId.length > 128) {
    throw new Error("INVALID_ID");
  }
  return document.querySelector("#" + CSS.escape(rawId));
}
```

Nhưng với việc tìm phần tử theo ID, **API đơn giản hơn** là:

```js
const element = document.getElementById(validatedId);
```

`CSS.escape()` **không** là bộ làm sạch CSS cho `style`, `url(...)`, tên property, declaration, stylesheet, JavaScript hay HTML. Nó cũng **không kiểm tra quyền**: một ID được escape đúng vẫn có thể trỏ đến phần tử mà user không được phép thao tác theo logic ứng dụng.

Với attribute selector, string value và identifier có quy tắc cú pháp/escaping khác nhau; không lấy hàm escape cho identifier rồi suy ra mọi vị trí selector đều an toàn. Nếu chỉ có vài mục tiêu được phép, map từ enum đến selector hoặc DOM reference do code quản lý.

## 11. CSS custom properties không tự là kênh dữ liệu an toàn

CSS variables/custom properties thường được viết:

```css
.card {
  color: var(--card-text);
}
```

Một chương trình có thể muốn chọn `--card-text` dựa trên theme. Nhưng **custom property values** có thể lưu các token CSS được thay thế vào property tiêu thụ chúng. Điều đó không biến mọi giá trị thành một literal string vô hại.

**Thiết kế nên dùng:** property và tập giá trị đều được xác định bởi ứng dụng.

```ts
const TEXT_BY_THEME = {
  light: "#1f2937",
  dark: "#f9fafb",
} as const;

type ThemeKey = keyof typeof TEXT_BY_THEME;

export function setThemeTextColor(
  root: HTMLElement,
  rawTheme: unknown,
): void {
  if (typeof rawTheme !== "string" ||
      !Object.hasOwn(TEXT_BY_THEME, rawTheme)) {
    throw new Error("INVALID_THEME");
  }

  root.style.setProperty(
    "--card-text",
    TEXT_BY_THEME[rawTheme as ThemeKey],
  );
}
```

**Thiết kế nên tránh:**

```js
// Không nên cho user chọn một token stream tùy ý.
root.style.setProperty("--card-text", rawCssValue);
```

Lý do:

- Giá trị có thể được dùng ở **nhiều property khác nhau** khi stylesheet thay đổi.
- Một custom property dùng trong `background-image: var(--image)` có semantics khác với `color: var(--card-text)`.
- Thay đổi theme có thể vô tình đưa một giá trị trước đây “chỉ là màu” vào vị trí nhận URL hoặc một grammar mạnh hơn.
- `@property` (đăng ký custom property có cú pháp) có thể giúp ràng buộc một số kiểu CSS, nhưng không nên coi nó là cơ chế phân quyền hoặc URL allowlist tổng quát, và cần xét hỗ trợ trình duyệt.

Vì vậy, **kiểm soát cả giá trị lẫn nơi tiêu thụ** custom property. Nếu đổi cách dùng một biến CSS trong code review, phải xem lại chính sách validation của nơi tạo biến ấy.

## 12. CSS-in-JS, template và framework rendering

CSS-in-JS thường cho phép viết style dưới dạng object hoặc template literal. Rủi ro khác nhau theo **API và loại giá trị**.

### 12.1. Tránh nội suy raw CSS source

```js
// Anti-pattern mô tả cách ghép source; không đưa vào production.
const cssSource = `.panel { ${rawPanelStyles} }`;
```

Dù thư viện CSS-in-JS dùng cơ chế insertRule riêng hay tạo style element, nếu `rawPanelStyles` là declaration/source do user kiểm soát thì cùng ranh giới đã bị phá.

Giữ source cố định, chỉ chọn những trạng thái mà product hỗ trợ; hoặc dùng style object với **property keys do code quyết định** và **values được validate theo từng property**.

### 12.2. React: ưu tiên class, chỉ cho style value hẹp

```tsx
type BadgeProps = {
  kind: "success" | "warning" | "error";
  label: string;
};

const CLASS_BY_KIND = {
  success: "status-success",
  warning: "status-warning",
  error: "status-error",
} as const;

export function StatusBadge({ kind, label }: BadgeProps) {
  return (
    <span className={CLASS_BY_KIND[kind]}>
      {label}
    </span>
  );
}
```

Trong ví dụ, JSX render `label` như text (theo semantics thông thường của React) và `className` chỉ được chọn từ registry. **TypeScript type không thay runtime validation** khi `kind` lấy từ JSON chưa tin cậy; API boundary phải parse/validate `kind` trước khi dùng component.

Với style object, ví dụ `style={{ width: validatedPercent + "%" }}`, framework không tự kiểm tra phạm vi nghiệp vụ hoặc URL có được phép. Không truyền nguyên object `style` từ JSON request vào component rồi xem đó là safe chỉ vì React đã nhận một object.

### 12.3. Server-rendered HTML và thuộc tính style

Nếu backend sinh HTML:

```html
<!-- Rủi ro nếu rawCssDeclaration chưa được kiểm soát -->
<div style="RAW_CSS_DECLARATION">...</div>
```

Đây là ngữ cảnh HTML attribute **bọc bên ngoài** CSS declaration list. HTML attribute escaping ngăn dấu quote từ input thoát khỏi attribute, nhưng sau khi HTML parser giải mã, CSS parser vẫn đọc giá trị như style.

Hãy dùng tên CSS class cố định trong HTML do template tạo, hoặc truyền những scalar đã validate vào style helper đúng ngữ cảnh. Không ghép một chuỗi CSS raw vào template source.

## 13. Khi người dùng được phép nhập HTML hoặc CSS tùy chỉnh

Một sản phẩm CMS, trình soạn thảo, nền tảng tạo landing page hoặc hệ thống theme có thể chủ đích hỗ trợ rich HTML/CSS. Khi đó có **quyền năng phức tạp hơn** thay vì chỉ nhận màu hoặc kích thước.

### 13.1. Rich HTML: nên loại hoặc giới hạn style

Nếu mục tiêu chỉ là rich text, thông thường nên cho phép thẻ như `strong`, `em`, `p`, `ul`, `li` nhưng **không mở toàn bộ `style` attribute hoặc `<style>` element**. Dùng HTML sanitizer có parser và allowlist rõ ràng cho tags/attributes/URL schemes.

Nếu cho phép style, cần một **CSS parser/sanitizer chuyên dụng** theo property/value/URL/at-rule/selector policy. Dùng HTML sanitizer với tùy chọn “cho phép attribute style” mà không xử lý CSS grammar là chưa đủ.

### 13.2. Tách theme token khỏi CSS source

Thay vì cho user nhập:

```json
{
  "customCss": ".page { ... }"
}
```

Hãy định nghĩa theme data:

```json
{
  "theme": "dark",
  "density": "comfortable",
  "accent": "blue"
}
```

Các field này được parse bằng schema/enum và ánh xạ sang CSS classes/tokens do app quản lý. Nếu cần thêm màu tùy chọn, dùng định dạng hẹp như hex sáu chữ số hoặc trình chọn màu có chuẩn hóa; vẫn giới hạn độ dài và range.

### 13.3. Nếu thật sự cho nhập CSS source

Khi mục tiêu sản phẩm là cho người dùng viết stylesheet:

1. **Xác định ai được viết, duyệt và publish**: không coi một trường text trong database là trusted source.
2. Đánh giá nguy cơ CSS can thiệp giao diện ngoài vùng của người viết: selector toàn cục, layout overlay, hiding, pseudo-elements.
3. Cân nhắc render trên **origin và browsing context cô lập**, ví dụ iframe sandbox với policy phù hợp, thay vì áp toàn bộ CSS vào ứng dụng chính.
4. Giới hạn selectors, at-rules, properties, values, URL-bearing constructs, kích thước stylesheet, số rule và độ phức tạp.
5. Không dùng regex để xóa một vài từ như `url` hoặc `expression` rồi coi CSS còn lại an toàn: CSS grammar/escape/comment có nhiều trường hợp.
6. Áp CSP/resource policy, network quota và giám sát phù hợp; không coi sandbox hay CSP là bảo đảm tuyệt đối.
7. Kiểm thử trên các browser mục tiêu và khi nâng cấp sanitizer, CSS engine hoặc framework.

CSS source của người dùng là **một chương trình mô tả giao diện**, không phải một chuỗi văn bản thông thường. Nên trao quyền thấp nhất phù hợp tính năng.

## 14. Phòng vệ chiều sâu: CSP, nguồn tài nguyên và authorization

**Content Security Policy (CSP)** có thể hạn chế nguồn stylesheet, ảnh, font và một số cách áp dụng inline style. Một policy minh họa cho ứng dụng chỉ dùng tài nguyên cùng origin có thể bắt đầu từ:

```http
Content-Security-Policy: default-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'
```

Đây **không phải cấu hình copy-paste cho mọi app**. Ứng dụng có inline style, CSS-in-JS, CDN hay nonce/hash có thể cần quy tắc khác; các directive như `style-src-elem` và `style-src-attr` có mức hỗ trợ/browser semantics cần kiểm tra. Không thêm `'unsafe-inline'` để “sửa nhanh” mà chưa hiểu mức ảnh hưởng và phương án thay thế.

### CSP làm được và không làm được gì?

| Cơ chế | Điều giúp hạn chế | Giới hạn |
| --- | --- | --- |
| `style-src` / `style-src-elem` / `style-src-attr` | Nguồn stylesheet và một số cách áp inline style theo browser | Không xác minh quyền kinh doanh của một style hợp lệ |
| `img-src` | Một số request ảnh, bao gồm ảnh từ CSS | Không tự kiểm soát ý nghĩa tất cả các CSS property |
| `font-src` | Nguồn font | Không ngăn thay đổi giao diện từ CSS đã được cho phép |
| `object-src 'none'` | Tránh một số nội dung nhúng không cần thiết | Không là CSS sanitizer |
| `base-uri` | Giảm lạm dụng `<base>` trong tài liệu | Không thay thế URL validation |
| Sandbox/iframe policy | Cô lập một số nội dung người dùng | Phụ thuộc quyền sandbox, origin và nội dung được phép |
| Authorization | Xác định user/tenant được chọn theme hoặc xem data nào | Không tự ngăn raw CSS source được parse |

Nếu attacker có thể thay thế **stylesheet nằm trên origin đã được CSP cho phép**, `style-src 'self'` sẽ không tự cứu ứng dụng. Nguồn, quyền ghi file và pipeline phát hành stylesheet vẫn cần kiểm soát.

**Không nhầm CSP với phòng chống mọi CSS injection.** CSP là lớp giới hạn hỗ trợ theo sink/browser; biện pháp đầu tiên vẫn là không tạo source CSS từ input ngoài ý định.

## 15. Ma trận kiểm thử CSS injection

Kiểm thử trong môi trường development/QA với tài nguyên giả và trình duyệt mục tiêu. Các input bên dưới chỉ nhằm xác nhận parser boundaries và chính sách nghiệp vụ, không cần chạy payload truy cập dữ liệu thật.

| Ca kiểm thử | Input/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Chọn trạng thái hợp lệ | `success` | Được map đúng class; không nhận CSS text từ user |
| Tên trạng thái không hợp lệ | `critical-admin` | Runtime validation từ chối |
| Khóa prototype | `__proto__` khi chọn registry | `Object.hasOwn` từ chối |
| Màu hex hợp lệ | `#1A2B3C` | Được gán vào property `color` cố định |
| Màu chứa declaration | `red; visibility:hidden` | Bị regex màu hẹp từ chối |
| Chỉ số tiến độ 50 | Number `50` | Đặt `width: 50%` theo code |
| Progress không phải số | String `"50%"` thay vì Number | Bị schema từ chối |
| Progress ngoài phạm vi | `-1` hoặc `150` | Bị range validation từ chối |
| Number không hữu hạn | `NaN` hoặc `Infinity` | Bị `Number.isFinite` từ chối |
| Raw cssText từ request | Một chuỗi chứa nhiều declaration | Không có endpoint dùng nó làm source |
| Style element từ DB | CSS do user chỉnh sửa | Không được tự đưa vào stylesheet của trang trusted |
| Dynamic insertRule | Selector và declaration từ request | Không dùng raw rule; chọn từ registry/AST giới hạn |
| ID với ký tự selector | ID chứa dấu chấm, ngoặc hoặc khoảng trắng | `getElementById` hoặc `CSS.escape` đúng identifier context |
| CSS.escape bị lạm dụng | Raw CSS declaration được gọi `CSS.escape` | Không coi đó là sanitizer; API từ chối CSS raw |
| URL ảnh nội bộ hợp lệ | `verified` chọn icon | Chỉ dùng asset trong registry |
| URL ảnh ngoài policy | URL origin không được phép | Không gán vào `img.src` hoặc CSS `url(...)` |
| URL có userinfo | URL chứa username/password | Bị policy nguồn ảnh từ chối |
| URL redirect | Link ảnh allowlisted chuyển hướng sang host khác | Nhận diện giới hạn của initial-origin check, áp policy server nếu proxy |
| `@import` trong user CSS | Source chứa external stylesheet import | Không đi qua pipeline cho phép CSS raw |
| `@font-face` do user tự sửa | Source tải font ngoài | Bị chính sách nguồn/font và thiết kế theme giới hạn |
| Custom property đổi ngữ nghĩa | `--token` được dùng làm `background-image` | Review lại validation theo consumer property |
| CSS-in-JS raw interpolation | JSON field chứa declaration text | Không compile thành CSS source |
| HTML có `style` attribute | Rich text user có inline CSS | Sanitizer loại bỏ/giới hạn style theo policy |
| HTML có `<style>` | User-authored HTML | Không đưa raw style vào trang chính |
| Theme của tenant khác | User sửa theme trái quyền | Authorization từ chối trước khi áp CSS |
| CSS quá lớn | Nhiều rule hoặc giá trị dài | Giới hạn kích thước và tài nguyên |
| CSS overlay giả giao diện | CSS test làm ẩn/che UI | Không chấp nhận trong vùng UI trusted |
| CSP style source | Stylesheet ngoài `style-src` | Bị chặn theo browser/policy thực tế |
| CSP image/font source | CSS tham chiếu host ngoài | Request bị policy nguồn giới hạn khi áp dụng |
| Dữ liệu second-order | CSS-like text lưu trong DB | Khi lấy lại chỉ là text hoặc được validate lại |
| Unicode/CSS escape | Value có dạng escape khác nhau | Parser/sanitizer có policy, không chỉ blacklist string |
| Nâng cấp browser/framework | Thay phiên bản renderer/sanitizer | Regression test các sink/URL/resource semantics |

### 15.1. Unit test cho hàm dữ liệu có giới hạn

Ví dụ dùng Vitest cho hai hàm TypeScript ở mục 7; trong dự án thực tế cần import các hàm từ module tương ứng.

```ts
import { describe, expect, it } from "vitest";

describe("bounded CSS values", () => {
  it("cho phép chiều rộng hợp lệ", () => {
    const bar = document.createElement("div");
    setProgressWidth(bar, 40);
    expect(bar.style.width).toBe("40%");
  });

  it("từ chối declaration text thay cho number", () => {
    const bar = document.createElement("div");
    expect(() => setProgressWidth(
      bar,
      "40; visibility: hidden"
    )).toThrow("INVALID_PERCENT");
  });

  it("không cho nhập CSS source thay cho màu", () => {
    const label = document.createElement("span");
    expect(() => setUserHexColor(
      label,
      "red; visibility: hidden"
    )).toThrow("INVALID_COLOR");
  });
});
```

Các test này chứng minh **contract ở hai helper**, không chứng minh cả ứng dụng sạch CSS injection. Cần tìm những chỗ khác có thể gọi `cssText`, stylesheet compilation, CSS-in-JS interpolation hoặc cho user chọn URL nguồn.

### 15.2. Browser integration test

Với Playwright hoặc công cụ tương tự, có thể kiểm tra:

1. Trước và sau thao tác thay theme, computed style chỉ thay những property được phép.
2. Các phần tử cảnh báo/nhãn giao dịch quan trọng không thể bị ẩn do input về theme.
3. Không có request ra origin ngoài policy khi render ảnh, font và stylesheet của theme.
4. Không có stylesheet rule hoặc style attribute ngoài dự kiến được tạo từ dữ liệu đã lưu.
5. CSP thực sự chặn các kiểu tải resource không được phép trên browser mục tiêu.
6. Trường hợp có rich text phải được sanitizer xử lý trước khi render, kể cả CSS custom properties và URL-bearing values.
7. Theme/asset của tenant khác không thể được chọn thông qua ID hoặc đường dẫn tùy ý.

Một snapshot HTML đơn thuần có thể không phát hiện một style đã làm giao diện bị che hoặc một request ảnh ngoài chính sách. Cần quan sát **computed styles, DOM tree, network requests và user-visible behavior** theo mục tiêu bảo mật.

## 16. Những hiểu lầm thường gặp

- **“CSS không chạy JavaScript nên CSS injection vô hại.”** Thao túng giao diện, tải tài nguyên và rủi ro riêng tư vẫn đáng kể.
- **“Mọi CSS injection đều là remote code execution.”** Không đúng; hậu quả phụ thuộc sink và khả năng browser.
- **“HTML escape đúng là CSS cũng an toàn.”** HTML parser và CSS parser có grammar khác nhau.
- **“`textContent` luôn an toàn.”** Với element thông thường, nó đặt text; với `<style>`, text đó vẫn có thể là **CSS source** được browser parse.
- **“Dùng `style.setProperty` là đủ để tin mọi value.”** Property setter không thay thế validation semantics, URL và quyền.
- **“`CSS.escape()` là CSS sanitizer.”** Nó dành cho CSS identifier trong một số ngữ cảnh selector, không lọc cả stylesheet.
- **“Regex chặn dấu `;`, `{`, `}` ngăn mọi CSS injection.”** Dễ bỏ sót grammar/escape và không giải quyết URL/logic quyền.
- **“`backgroundImage` chỉ là hiển thị, không có network.”** `url(...)` có thể kích hoạt request tài nguyên.
- **“Bật `style-src 'self'` là CSS nào cũng đáng tin.”** Nếu asset cùng origin có thể bị attacker thay thì CSP không chặn chính asset đó.
- **“Có `img-src` là không thể bị thay đổi giao diện.”** Rule được phép vẫn có thể ẩn hoặc che UI.
- **“Giá trị trong CSS variable chỉ là text.”** Custom property có thể được dùng như CSS token trong property khác.
- **“CSS-in-JS tự bảo vệ mọi nội suy.”** Còn tùy thư viện, cách tạo source và dữ liệu được đưa vào.
- **“Đã lưu giá trị theme trong DB nên trusted.”** Phải xác định người có quyền sửa và sink ở thời điểm render.
- **“Sanitize HTML là tự sanitize cả CSS.”** Chỉ đúng khi policy/sanitizer xử lý riêng style attribute, CSS property/value và URL.
- **“Chỉ cần test màu đúng.”** Cần test computed style, layout, request ngoài và quyền theo tenant.

## 17. Checklist code review: CSS injection

1. Có dữ liệu từ request, database, CMS, cấu hình theme, API hoặc LLM đi vào `cssText`, `<style>`, `insertRule`, `replaceSync` hoặc CSS-in-JS interpolation không?
2. Nghiệp vụ có thể dùng **enum/class/registry** thay vì cho phép raw CSS declaration hay stylesheet không?
3. Tên CSS property có do server/client code cố định không, hay bị chọn bởi một chuỗi không tin cậy?
4. Với value động, có validate kiểu, length/range, đơn vị và grammar hẹp **theo từng property** không?
5. Có tránh dùng một `sanitizeCss(String)` regex chung cho selector, value, URL và toàn bộ stylesheet không?
6. Nếu dùng `CSS.escape()`, có đảm bảo input nằm đúng **identifier context**, không xem nó là cơ chế chặn CSS code khác không?
7. Các CSS custom properties có được kiểm tra theo **mọi vị trí tiêu thụ** hiện tại và dự kiến không?
8. `background-image`, `@import`, `@font-face`, `cursor` và những resource URL khác có allowlist nguồn phù hợp với từng sink không?
9. Nếu tải URL bên ngoài, có parse/validate scheme/origin và đánh giá redirect, file content, referrer, privacy theo threat model không?
10. Thư mục static assets và stylesheet có được bảo vệ khỏi upload/ghi đè không tin cậy không?
11. Nếu ứng dụng cho phép rich HTML/CSS, có parser/sanitizer chuyên dụng, allowlist property/value/at-rule/URL và giới hạn độ phức tạp không?
12. Có ngăn CSS do user cung cấp tác động toàn ứng dụng, và xét iframe/sandbox/origin cách ly khi cần không?
13. CSP (`style-src`, `style-src-elem`, `style-src-attr`, `img-src`, `font-src`) có cấu hình và kiểm thử trên browser thực tế không?
14. User/tenant có quyền chọn theme/asset nào và quyền đó có được xác minh trước khi áp dụng style không?
15. Test có bao phủ declaration injection, URL loading, selector injection, CSS variables, DOM/computed styles, second-order data, tài nguyên ngoài và quyền không?
16. Có giới hạn số rule, kích thước CSS, chiều sâu theme, output và tài nguyên để giảm resource exhaustion không?

**Nguyên tắc cốt lõi:** **CSS source và giá trị CSS có thể kích hoạt hành vi, không chỉ là text trang trí**. Đừng ghép input không tin cậy vào stylesheet, `cssText` hoặc CSS-in-JS source. Hãy ưu tiên class/enum do ứng dụng kiểm soát, chỉ nhận giá trị có schema chặt theo từng property, quản lý URL tài nguyên và áp CSP/sanitization/isolation theo nhu cầu. Mục tiêu là bảo vệ **tính toàn vẹn giao diện, quyền truy cập và tài nguyên tải về** bên cạnh ngăn các dạng injection khác.
