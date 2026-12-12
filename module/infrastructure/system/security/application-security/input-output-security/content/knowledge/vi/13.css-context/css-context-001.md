# Không nội suy dữ liệu trực tiếp vào CSS source

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, dữ liệu không tin cậy không được nối trực tiếp vào CSS source hoặc stylesheet. CSS có cú pháp riêng gồm selector, property, value, dấu phân cách, chuỗi, comment, hàm và at-rule. Nếu ứng dụng ghép input vào source, dữ liệu có thể thoát khỏi vị trí dự kiến và chèn thêm declaration, selector hoặc rule. Hậu quả có thể gồm thay đổi giao diện, che giấu cảnh báo, tải tài nguyên ngoài ý muốn hoặc làm lộ thông tin qua hành vi tải tài nguyên trong một số bối cảnh.

Nguyên tắc thiết kế là giữ cấu trúc CSS do ứng dụng kiểm soát, còn dữ liệu động phải đi qua API có cấu trúc và được kiểm tra theo loại giá trị CSS cụ thể. Khi chỉ cần đổi màu, kích thước hoặc trạng thái hiển thị, hãy dùng class có sẵn, token thiết kế, thuộc tính DOM hoặc CSSOM với property/value allowlist. Nếu cần cho phép người dùng tùy biến stylesheet, đó là một tính năng riêng đòi hỏi parser CSS, chính sách allowlist và cô lập rõ ràng; không nên xử lý bằng cách nối chuỗi hoặc lọc vài ký tự.

## 1. CSS source là một ngữ cảnh có cú pháp riêng

CSS parser diễn giải văn bản thành rule, selector, declaration và giá trị. Ví dụ:

```css
.profile-card {
  color: #243447;
  margin-top: 12px;
}
```

Trong rule này, `.profile-card` là selector; `color` và `margin-top` là property; phần sau dấu `:` là value; dấu `;` kết thúc declaration; cặp `{}` bao quanh block. Một giá trị do người dùng gửi nếu được nối trực tiếp vào source có thể thay đổi ranh giới giữa các thành phần này.

Ví dụ không an toàn:

```javascript
const css = ".profile-card { color: " + userColor + "; }";
styleElement.textContent = css;
```

Đoạn code này trao cho `userColor` khả năng tham gia vào cú pháp CSS. Nếu dữ liệu chứa dấu phân cách hoặc cấu trúc CSS, parser có thể diễn giải phần phía sau như declaration khác hoặc rule mới. Việc kiểm tra rằng chuỗi “trông giống màu” bằng regex lỏng không đủ để bảo đảm giá trị hợp lệ trong mọi vị trí CSS.

Không nội suy input vào các phần sau của CSS:

- Selector, tên class, ID, attribute selector hoặc pseudo-class.
- Property name hoặc declaration value.
- `@import`, `@font-face`, `@media`, `@supports` và các at-rule khác.
- CSS function như `url()`, `var()`, `image()`, `attr()` hoặc hàm tính toán.
- Comment, string literal, custom property hoặc nội dung `<style>`.

Ngay cả khi một chuỗi được đặt trong dấu nháy CSS, nó vẫn phải được xử lý theo ngữ pháp của CSS string và ngữ cảnh bao quanh. Dấu nháy không biến dữ liệu tùy ý thành an toàn.

## 2. CSS injection có thể ảnh hưởng những gì

CSS injection không đồng nghĩa với JavaScript injection và không phải mọi CSS injection đều thực thi mã script. Tuy nhiên, CSS có thể điều khiển cách giao diện hiển thị và yêu cầu trình duyệt tải tài nguyên. Tác động phụ thuộc vị trí injection, trình duyệt, chính sách nội dung và dữ liệu mà trang hiển thị.

Các rủi ro thường gặp:

- **Thay đổi giao diện:** ẩn cảnh báo, che nút, thay đổi thứ tự hoặc làm nội dung quan trọng khó nhìn thấy.
- **UI redressing:** tạo lớp phủ hoặc thay đổi trạng thái hiển thị khiến người dùng hiểu sai vị trí và ý nghĩa của điều khiển.
- **Tải tài nguyên ngoài ý muốn:** một số CSS value có thể tham chiếu URL, font, ảnh hoặc tài nguyên khác; điều này có thể tạo request tới host không mong muốn.
- **Rò rỉ dữ liệu theo điều kiện:** trong một số bối cảnh, selector và hành vi tải tài nguyên có thể làm lộ thông tin về trạng thái DOM hoặc giá trị được hiển thị. Mức độ khả thi phụ thuộc cấu trúc trang và chính sách trình duyệt.
- **Tác động tới người dùng khác:** nếu CSS tùy biến được lưu và dùng trong trang quản trị hoặc trang dùng chung, một người gửi có thể ảnh hưởng người xem khác.
- **Phá vỡ chính sách giao diện:** CSS có thể làm suy yếu tính dễ tiếp cận, che nội dung cảnh báo hoặc làm sai các chỉ dẫn bảo mật.

Vì CSS thường không có quyền thực thi tương đương JavaScript, không nên phóng đại mọi CSS injection thành remote code execution. Nhưng khả năng thay đổi UI, tạo request và khai thác các đặc tính trình duyệt vẫn khiến việc nội suy CSS source trở thành rủi ro cần kiểm soát.

## 3. Phân biệt các CSS context

Không có một phép escape duy nhất an toàn cho mọi vị trí CSS. Trước khi xử lý dữ liệu, cần biết nó sẽ đi vào thành phần nào:

| Context | Ví dụ | Vì sao nguy hiểm khi nội suy |
|---|---|---|
| Stylesheet rule/declaration | `.card { color: VALUE; }` | Giá trị có thể làm kết thúc declaration hoặc block và thêm cấu trúc khác |
| Selector | `.CLASS_NAME { ... }` | Dữ liệu có thể thay đổi selector, chọn phần tử ngoài dự kiến hoặc làm sai cú pháp |
| Property name | `PROPERTY: value;` | Dữ liệu có thể chọn property khác hoặc tạo declaration ngoài dự kiến |
| CSS string | `content: "VALUE";` | Dấu nháy và escape có thể thoát khỏi string context |
| URL function | `background-image: url(VALUE)` | URL có thể trỏ tới scheme/host/tài nguyên không được phép |
| At-rule | `@import VALUE;` | Có thể thay đổi nguồn stylesheet hoặc hành vi tải tài nguyên |
| Inline style attribute | `<div style="color: VALUE">` | Vừa có HTML attribute context, vừa có CSS declaration context |
| `<style>` element | `<style>...</style>` | HTML parser và CSS parser xử lý hai lớp cú pháp khác nhau |
| Custom property | `--theme: VALUE` | Giá trị có thể được dùng lại qua `var()` trong property khác và ảnh hưởng nhiều component |

HTML attribute encoding không tự động bảo vệ CSS value bên trong `style="..."`. Tương tự, CSS escaping không thay thế HTML attribute encoding khi tạo HTML source. Cách an toàn hơn là tránh tạo inline style string từ input và dùng DOM/CSSOM API với dữ liệu đã kiểm tra.

## 4. Ưu tiên class và design token có sẵn

Nếu sản phẩm chỉ hỗ trợ một số giao diện hoặc màu được định nghĩa trước, hãy để người dùng chọn một key logic rồi ánh xạ sang class hoặc token cố định.

```javascript
const themeClasses = {
  ocean: "theme-ocean",
  forest: "theme-forest",
  graphite: "theme-graphite"
};

function applyTheme(element, requestedTheme) {
  if (!Object.hasOwn(themeClasses, requestedTheme)) {
    throw new Error("Unsupported theme");
  }

  element.classList.remove(...Object.values(themeClasses));
  element.classList.add(themeClasses[requestedTheme]);
}
```

```css
.theme-ocean { --accent-color: #176b87; }
.theme-forest { --accent-color: #28734a; }
.theme-graphite { --accent-color: #46515c; }

.profile-card {
  border-color: var(--accent-color);
}
```

Trong ví dụ này, input chỉ chọn một key trong allowlist. Người dùng không thể gửi một đoạn CSS tùy ý. Class và giá trị CSS đều do ứng dụng kiểm soát, dễ review và dễ kiểm thử.

Với kích thước hoặc khoảng cách, có thể chọn một trong các token được định nghĩa trước như `compact`, `comfortable` và `spacious`, rồi ánh xạ tới class tương ứng. Cách này thường ổn định hơn khi cần hỗ trợ responsive layout, theme hoặc thiết kế đa nền tảng.

## 5. Khi cần giá trị động, dùng CSSOM và kiểm tra theo kiểu

CSSOM cho phép thay đổi declaration thông qua API thay vì ghép một stylesheet source string. Ví dụ, `style.setProperty()` đặt một property trên một element:

```javascript
const allowedProperties = new Set([
  "--card-gap",
  "--accent-color"
]);

function setCardStyle(element, property, value) {
  if (!allowedProperties.has(property)) {
    throw new Error("Unsupported CSS property");
  }

  if (property === "--card-gap") {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new Error("Gap must be a finite number");
    }

    const bounded = Math.min(Math.max(value, 0), 48);
    element.style.setProperty(property, bounded + "px");
    return;
  }

  if (property === "--accent-color") {
    const colors = {
      ocean: "#176b87",
      forest: "#28734a",
      graphite: "#46515c"
    };

    if (!Object.hasOwn(colors, value)) {
      throw new Error("Unsupported color token");
    }

    element.style.setProperty(property, colors[value]);
  }
}
```

API này tránh việc input trở thành một đoạn stylesheet mới, nhưng không có nghĩa mọi chuỗi truyền vào `setProperty()` đều an toàn. Trình duyệt vẫn parse giá trị theo ngữ pháp của property. Vì vậy:

- Allowlist tên property; không cho client tự chọn property tùy ý.
- Kiểm tra value theo kiểu và miền hợp lệ của property đó.
- Với số, kiểm tra hữu hạn, min/max và đơn vị; tạo đơn vị từ code thay vì nhận chuỗi có đơn vị tùy ý.
- Với màu, dùng token hoặc parser màu đã được kiểm chứng; từ chối hàm/giá trị không cần thiết.
- Với URL, dùng chính sách URL riêng; không chấp nhận chuỗi URL chỉ vì nó nằm trong một CSS value.
- Tránh custom property có thể được dùng để đưa giá trị không kiểm soát vào nhiều property khác.

CSSOM làm giảm rủi ro injection vào cấu trúc stylesheet, nhưng validation của value vẫn bắt buộc.

## 6. Kiểm tra giá trị theo loại CSS

Không nên có một validator tổng quát tên `isSafeCss()`. Hãy định nghĩa validator theo ý nghĩa nghiệp vụ của từng field.

| Loại dữ liệu | Thiết kế khuyến nghị | Tránh |
|---|---|---|
| Màu sắc | Token allowlist; hoặc parser màu chuẩn chỉ nhận cú pháp cần thiết | Nối chuỗi tùy ý vào `color`/`background` |
| Kích thước | Number hữu hạn, giới hạn min/max, đơn vị cố định như `px` hoặc `%` theo hợp đồng | Nhận nguyên chuỗi `100%; ...` |
| Góc xoay | Number trong miền được phép, ví dụ giới hạn độ quay | Nhận CSS expression hoặc chuỗi transform tự do |
| Font | Chọn từ danh sách font đã cài/được hỗ trợ | Chèn tên font tự do vào `font-family` source |
| Trạng thái hiển thị | Enum như `visible`, `collapsed`, `disabled` được ánh xạ sang class | Nhận declaration `display` hoặc `visibility` tùy ý |
| Background image | Chọn asset ID từ thư viện nội bộ và ánh xạ sang URL cố định | Nhận `url(...)` hoặc URL bên ngoài từ người dùng |
| Selector | Dùng ID/key nội bộ và DOM lookup khi có thể | Nối chuỗi người dùng vào selector hoặc rule source |

Ví dụ với giá trị kích thước, API nên nhận một số như `18` rồi xác nhận nó nằm trong khoảng nghiệp vụ, sau đó code gắn đơn vị `px`. Không nhận một chuỗi `"18px"` rồi cố xóa những ký tự nguy hiểm; một chuỗi CSS có thể chứa cú pháp phức tạp hơn nhiều.

Với màu sắc tùy biến thực sự, có thể parse bằng thư viện màu chuyên dụng và chuyển về dạng chuẩn đã hỗ trợ, nhưng vẫn nên giới hạn miền màu và không cho phép cú pháp không cần thiết. Đừng dựa vào việc trình duyệt chấp nhận một value như bằng chứng rằng value phù hợp chính sách sản phẩm.

## 7. URL trong CSS cần chính sách URL riêng

Một số property CSS chấp nhận URL hoặc tài nguyên bên ngoài, ví dụ ảnh nền, font và cursor. Nếu dữ liệu người dùng được đưa vào `url()`, cần xem đây là một URL sink. CSS escaping không xác minh scheme, host hoặc địa chỉ mạng của URL.

Ưu tiên chọn asset từ danh mục nội bộ bằng ID:

```javascript
const backgroundAssets = {
  mountain: "/assets/backgrounds/mountain.webp",
  coast: "/assets/backgrounds/coast.webp"
};

function setBackground(element, assetId) {
  if (!Object.hasOwn(backgroundAssets, assetId)) {
    throw new Error("Unsupported background asset");
  }

  element.style.backgroundImage = 'url("' + backgroundAssets[assetId] + '")';
}
```

Các URL trong map là hằng số do ứng dụng quản lý. Nếu nghiệp vụ cần URL do người dùng cung cấp, hãy parse bằng URL API và kiểm tra scheme/host/port/đích theo chính sách SSRF và tải tài nguyên; kiểm tra redirect và địa chỉ đích nếu server có thực hiện fetch. Sau đó dùng một cơ chế URL/CSS serialization phù hợp. Nếu không có nhu cầu hiển thị background động, tránh đưa URL tự do vào CSS.

Với ảnh do người dùng chọn, thường nên dùng phần tử `<img>` và gán `src` sau khi kiểm tra URL/asset theo chính sách, thay vì tạo `background-image` bằng cách nội suy CSS source. Việc gán `src` vẫn cần kiểm soát nguồn và nội dung; API DOM không tự xác thực độ an toàn của URL.

## 8. Selector động và CSS.escape

Selector cũng là một phần của CSS grammar. Không nối trực tiếp input vào `querySelector()` hoặc rule selector:

```javascript
// Không an toàn: userId tham gia trực tiếp vào selector source.
const node = document.querySelector("#user-" + userId);
```

Nếu mục tiêu là tìm một phần tử theo ID, ưu tiên API DOM không cần tạo selector:

```javascript
const node = document.getElementById("user-" + validatedUserId);
```

Nếu thật sự cần tạo selector từ một CSS identifier, `CSS.escape()` có thể escape phần identifier:

```javascript
const selector = "#" + CSS.escape(validatedElementId);
const node = document.querySelector(selector);
```

`CSS.escape()` dành cho identifier trong selector. Nó không phải sanitizer cho toàn bộ CSS, không validate property value, URL, chuỗi CSS hoặc at-rule. Không dùng nó để làm an toàn một đoạn CSS source tùy ý. Tốt nhất vẫn là tránh nhận selector từ người dùng và ánh xạ key nghiệp vụ sang ID/class do server tạo.

## 9. Inline style và HTML attribute là hai lớp context

Ví dụ sau chứa cả HTML attribute context và CSS declaration context:

```html
<div style="color: USER_VALUE">...</div>
```

Nếu ứng dụng tạo HTML string, dữ liệu cần được xử lý đúng cho cả hai lớp và cấu trúc style vẫn phải được kiểm soát. Chỉ HTML-attribute-encode `USER_VALUE` không bảo đảm giá trị CSS hợp lệ; chỉ CSS-escape cũng không bảo vệ dấu nháy hoặc cú pháp HTML attribute ở lớp ngoài.

Thiết kế tốt hơn là tạo element bằng DOM API, sau đó dùng `element.style` với property/value allowlist. Không xây dựng `style="..."` bằng nối chuỗi. Nếu template engine hỗ trợ auto-escaping, tính năng đó vẫn không thay thế validation CSS value vì engine không thể biết mọi chính sách nghiệp vụ cho từng property.

## 10. `<style>` element, stylesheet động và at-rule

Không nối dữ liệu người dùng vào `styleElement.textContent`, `styleSheet.insertRule()` hoặc các API nhận CSS source. Các API này đưa chuỗi vào CSS parser; chúng không tự sanitize stylesheet.

```javascript
// Không an toàn: tạo CSS source từ input.
styleElement.textContent = ".card { color: " + userColor + "; }";

// Cũng không an toàn nếu ruleText chứa dữ liệu không tin cậy.
sheet.insertRule(ruleText);
```

Nếu cần tạo rule động, hãy chọn một trong các hướng:

- Dùng class đã định nghĩa sẵn và chỉ đổi class trên element.
- Dùng `CSSStyleDeclaration.setProperty()` với property allowlist và validator riêng cho value.
- Dùng rule template tĩnh do ứng dụng kiểm soát, với một số token cố định được chọn từ allowlist.
- Nếu cho phép người dùng cung cấp CSS tùy biến, parse bằng thư viện CSS hiểu cú pháp, xây dựng AST và chỉ giữ các node/property/value được cho phép; không chỉ lọc source bằng regex.

Đặc biệt, không cho input chọn `@import`, nguồn font, selector toàn cục hoặc rule áp dụng ra ngoài vùng component của người dùng. Nếu tính năng custom CSS thật sự cần thiết, nên cô lập nó trong origin/iframe riêng với quyền tối thiểu và chính sách tài nguyên phù hợp.

## 11. CSS custom properties và component boundary

CSS custom properties như `--accent-color` thường hữu ích để truyền token theme từ application code vào stylesheet tĩnh. Tuy nhiên, custom property có thể được dùng trong nhiều declaration thông qua `var()`. Nếu ứng dụng cho phép người dùng đặt một chuỗi tùy ý vào custom property, giá trị đó có thể ảnh hưởng nhiều property ở các component sử dụng token.

Chỉ cho phép custom property được định nghĩa rõ và validate value theo kiểu. Không cho client chọn tên custom property tùy ý. Giới hạn phạm vi áp dụng bằng cách đặt token trên component cụ thể thay vì `:root` nếu người dùng chỉ được tùy biến một khu vực. Tránh để token người dùng kiểm soát được property có thể tải tài nguyên hoặc thay đổi bố cục toàn trang.

## 12. CSP và các lớp phòng vệ bổ sung

Content Security Policy có thể hạn chế nguồn stylesheet và một số dạng inline style theo chính sách triển khai. Đây là lớp phòng vệ bổ sung giúp giảm tác động của một số lỗi, nhưng CSP không làm cho CSS source nội suy từ input trở nên an toàn.

- Dùng `style-src` với nguồn được kiểm soát; cân nhắc nonce/hash theo kiến trúc ứng dụng.
- Tránh cho phép nguồn stylesheet tùy ý hoặc mở rộng policy bằng wildcard không cần thiết.
- Đặt `img-src` và các directive liên quan theo đúng nguồn tài nguyên được phép.
- Theo dõi CSP violation report để phát hiện hành vi tải stylesheet/resource bất thường.
- Kết hợp với output encoding đúng context, validation kiểu, URL allowlist và quyền tối thiểu.

Không dùng CSP làm lý do cho phép nối input vào CSS source. CSP có thể hạn chế một số request hoặc inline style, nhưng không thay thế việc giữ cấu trúc CSS trong quyền kiểm soát của ứng dụng.

## 13. Ví dụ xuyên suốt: trang hồ sơ có theme tùy chỉnh

Giả sử người dùng có thể chọn màu nhấn và khoảng cách cho thẻ hồ sơ. Một thiết kế an toàn có thể hoạt động như sau:

1. **API contract:** nhận `theme` là enum, `gap` là số hữu hạn và giới hạn trong khoảng sản phẩm hỗ trợ. Không nhận một đoạn CSS.
2. **Domain validation:** xác nhận theme có trong danh mục được hỗ trợ và gap nằm trong chính sách của tenant/gói sản phẩm.
3. **Persistence:** lưu key theme và giá trị số theo kiểu dữ liệu; không lưu CSS source do người dùng tạo.
4. **Rendering:** server trả DTO đã kiểm tra; browser ánh xạ theme sang class cố định và đặt CSS custom property qua CSSOM.
5. **URL/resource:** ảnh nền nếu có chỉ được chọn từ asset ID nội bộ hoặc URL đã qua chính sách riêng.
6. **CSP:** giới hạn stylesheet và nguồn tài nguyên theo cấu hình ứng dụng.
7. **Testing:** gửi giá trị sai kiểu, ngoài miền, key không hỗ trợ và chuỗi chứa CSS syntax; xác nhận request bị từ chối và DOM/style chỉ nhận token hợp lệ.

Ví dụ:

```javascript
function renderProfileCard(card, preferences) {
  const themeClassByKey = {
    ocean: "theme-ocean",
    forest: "theme-forest"
  };

  const themeClass = themeClassByKey[preferences.theme];
  if (!themeClass) {
    throw new Error("Invalid theme");
  }

  if (
    typeof preferences.gap !== "number" ||
    !Number.isFinite(preferences.gap) ||
    preferences.gap < 0 ||
    preferences.gap > 32
  ) {
    throw new Error("Invalid gap");
  }

  card.classList.remove("theme-ocean", "theme-forest");
  card.classList.add(themeClass);
  card.style.setProperty("--card-gap", preferences.gap + "px");
}
```

Input không bao giờ trở thành CSS source. Nó chỉ được chuyển thành class hoặc một giá trị số có giới hạn; phần CSS thực tế nằm trong stylesheet tĩnh do ứng dụng kiểm soát.

## 14. Kiểm thử và rà soát

Kiểm thử cần xác nhận cả validation lẫn nơi CSS được áp dụng:

- Thử giá trị màu hợp lệ và token không tồn tại; chỉ token được định nghĩa mới được chấp nhận.
- Thử số âm, số quá lớn, `NaN`, vô cực, chuỗi số có phần đuôi và kiểu object; validator phải từ chối giá trị sai.
- Thử chuỗi chứa dấu `;`, `{}`, `}`, comment, quote, escape và cú pháp rule; chúng không được đi vào CSS source.
- Thử property name lạ, custom property không được phép và giá trị `url()`; policy phải từ chối hoặc xử lý qua URL allowlist riêng.
- Thử selector chứa dấu phân cách và ký tự đặc biệt; dùng DOM lookup hoặc `CSS.escape()` đúng phạm vi identifier.
- Kiểm tra không có input nào được nối vào `<style>`, `textContent` của stylesheet hoặc `insertRule()`.
- Kiểm tra CSSOM chỉ thay đổi property được cho phép trên đúng element/component.
- Kiểm tra URL/resource request phát sinh từ CSS chỉ tới nguồn được phép.
- Kiểm tra CSP policy và báo cáo vi phạm trong môi trường tích hợp.
- Kiểm tra nội dung giao diện, trạng thái cảnh báo và điều khiển bảo mật vẫn hiển thị đúng sau khi áp dụng theme.

Trong code review, tìm các điểm nối chuỗi vào `style`, `cssText`, `textContent` của `<style>`, `insertRule`, selector string và template tạo CSS. Cần xác định dữ liệu có nguồn gốc từ request, database, message queue hay cấu hình quản trị; dữ liệu đã lưu vẫn không đáng tin cậy nếu người dùng có thể kiểm soát nó.

## 15. Lỗi thường gặp

- Nội suy input vào CSS source vì nghĩ giá trị chỉ là một màu, kích thước hoặc tên class.
- Dùng regex hoặc blacklist ký tự thay cho parser/allowlist theo property.
- Tin rằng đặt input trong dấu nháy CSS sẽ ngăn thoát context.
- Dùng HTML attribute encoding để bảo vệ CSS value trong `style` attribute.
- Dùng `CSS.escape()` như sanitizer cho cả stylesheet hoặc property value.
- Dùng `setProperty()` với mọi property và mọi chuỗi mà không validate value.
- Cho phép input cung cấp URL cho `url()` mà không kiểm tra scheme/host/đích.
- Cho người dùng điều khiển selector, property name, at-rule hoặc toàn bộ stylesheet.
- Đặt custom property toàn cục từ dữ liệu không tin cậy, làm ảnh hưởng component khác.
- Dựa vào CSP để bù cho việc tạo CSS source không an toàn.
- Lưu CSS đã encode hoặc đã lọc một phần rồi tái sử dụng trong context khác.

## 16. Checklist thiết kế

- [ ] CSS structure, selector, property name, at-rule và stylesheet source do ứng dụng kiểm soát.
- [ ] Không nội suy dữ liệu không tin cậy vào `<style>`, `cssText`, `insertRule()` hoặc CSS source string.
- [ ] Ưu tiên class, theme token và asset ID trong allowlist.
- [ ] Khi dùng CSSOM, allowlist property và validate value riêng theo kiểu/miền.
- [ ] Số có giới hạn min/max và đơn vị do code quyết định; màu/font/trạng thái dùng token hoặc parser chuyên dụng.
- [ ] URL trong CSS được xử lý như URL sink với allowlist scheme/host/đích riêng.
- [ ] Selector động dùng DOM API hoặc `CSS.escape()` chỉ cho CSS identifier.
- [ ] Inline style không được tạo bằng nối chuỗi; HTML attribute context và CSS context được phân biệt.
- [ ] Custom property có tên, kiểu giá trị và phạm vi áp dụng được kiểm soát.
- [ ] Tính năng custom CSS (nếu có) dùng parser/AST, allowlist và cô lập phù hợp.
- [ ] CSP giới hạn nguồn stylesheet/resource như một lớp phòng vệ bổ sung.
- [ ] Có test xác nhận input không làm thay đổi cấu trúc CSS hoặc tạo request ngoài chính sách.

Không nội suy dữ liệu trực tiếp vào CSS source giúp ứng dụng giữ quyền kiểm soát cấu trúc stylesheet và tránh để input trở thành cú pháp. Hãy ưu tiên class/token cố định; nếu cần giá trị động, dùng CSSOM cùng property allowlist và validator theo kiểu. URL, selector, inline style và custom property đều có quy tắc riêng. CSP hỗ trợ giảm tác động, còn kiểm soát cốt lõi vẫn là giữ CSS structure đáng tin cậy và chỉ đưa vào những giá trị đã được xác minh cho đúng context.
