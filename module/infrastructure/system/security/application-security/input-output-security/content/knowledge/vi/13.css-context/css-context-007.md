# Kiểm thử escape và parser khác nhau giữa browser

CSS thường được xem là lớp trình bày, nhưng dữ liệu không tin cậy đi vào CSS vẫn có thể làm thay đổi cấu trúc khai báo, selector, tải tài nguyên ngoài hoặc tạo giao diện gây hiểu nhầm. Khi CSS được nhúng trong HTML, ứng dụng còn có nhiều lớp parser: HTML parser xử lý document hoặc attribute trước, sau đó CSS parser diễn giải nội dung CSS. Escape đúng cho một lớp không tự động an toàn cho lớp còn lại.

Các browser engine cũng có thể khác nhau về phiên bản hỗ trợ tính năng, cách sửa cú pháp lỗi, serialization của CSSOM và hành vi tương thích. Một chuỗi được kiểm thử trên một browser có thể được diễn giải khác khi chạy trên engine hoặc phiên bản khác.

**Kiểm thử escape và parser khác nhau giữa browser** là việc xác minh dữ liệu được parse đúng theo ngữ cảnh CSS và HTML, được xử lý nhất quán trên các browser được hỗ trợ, và không tạo ra khai báo, selector hoặc tải tài nguyên ngoài chính sách. Cách bảo vệ bền vững là tránh ghép chuỗi CSS từ input tùy ý, dùng API DOM/CSSOM, allowlist giá trị theo từng thuộc tính và kiểm thử trên các engine thực tế.

## 1. CSS có nhiều lớp cú pháp cần phân biệt

CSS có thể xuất hiện ở nhiều vị trí trong một ứng dụng:

| Vị trí | Parser/grammar liên quan | Rủi ro khi ghép dữ liệu |
|---|---|---|
| HTML `style` attribute | HTML attribute parser, sau đó CSS declaration parser | Dấu nháy có thể phá attribute; dấu `;` hoặc `}` có thể kết thúc khai báo hoặc mở rộng phần CSS |
| Nội dung phần tử `<style>` | HTML raw-text parsing, sau đó CSS stylesheet parser | HTML end tag có thể kết thúc phần tử style trước khi CSS parser xử lý chuỗi; CSS escape không thay thế bảo vệ HTML raw-text |
| File CSS hoặc stylesheet động | CSS tokenizer/parser | Dữ liệu có thể thay đổi selector, declaration, at-rule hoặc URL |
| Selector được tạo trong JavaScript | CSS selector parser | ID/class có ký tự đặc biệt có thể làm selector sai hoặc thay đổi ý nghĩa |
| CSSOM (`element.style`, `setProperty`) | API thuộc tính CSS và parser giá trị tương ứng | API tránh một số lỗi ghép cú pháp, nhưng giá trị vẫn được parse và cần validation theo property |
| URL trong `url()` hoặc `@import` | CSS URL parsing và URL/resource loading | Có thể tạo request ngoài dự kiến hoặc truy cập tài nguyên không được phép |

Khi CSS nằm trong HTML, cần xét cả thứ tự parser. Ví dụ, `style="..."` trước tiên là một HTML attribute; sau khi HTML parser xác định được giá trị attribute, browser mới phân tích nội dung đó như danh sách khai báo CSS. Với phần tử `<style>`, HTML parser ở chế độ raw-text nhận diện thẻ đóng `</style>` trước khi CSS parser diễn giải stylesheet. Vì vậy, escape theo cú pháp CSS không bảo vệ mọi ranh giới HTML.

## 2. CSS escaping không phải một thao tác chung cho mọi giá trị

CSS có nhiều loại token: identifier, string, number, dimension, function, URL và delimiter. Cách escape phụ thuộc vào vị trí mà dữ liệu được chèn. Không có một hàm “CSS escape” duy nhất có thể biến input bất kỳ thành an toàn trong mọi selector, property, string hoặc stylesheet.

### 2.1. Identifier escape

Identifier xuất hiện trong tên class, ID selector, tên property, tên custom property và một số vị trí khác. Ký tự đặc biệt trong identifier có thể cần escape để parser hiểu đúng tên dự định.

Trong JavaScript, `CSS.escape()` được thiết kế để escape một chuỗi dùng như một phần identifier trong CSS selector. Ví dụ:

```ts
const rawId = userSuppliedElementId;
const element = document.querySelector(`#${CSS.escape(rawId)}`);
```

`CSS.escape()` hữu ích khi tạo selector từ một ID hoặc tên class không cố định. Nó không escape giá trị CSS như `color`, `background-image` hoặc `url()`, không encode HTML attribute, không escape JavaScript string và không làm sạch một stylesheet đầy đủ. Không dùng nó như sanitizer cho CSS.

### 2.2. CSS string escape và escape dạng hex

CSS string có quy tắc escape riêng. Dấu nháy, backslash và newline có thể ảnh hưởng cách kết thúc hoặc tiếp tục chuỗi. Một escape hex có thể gồm tối đa sáu chữ số hex; khoảng trắng kế tiếp có thể được dùng để kết thúc escape và không còn là nội dung của identifier/string. Vì vậy, việc tự nối một ký tự khoảng trắng hoặc tự tạo escape bằng regex có thể tạo kết quả khác với dự định.

Ví dụ, trong CSS, một escape dạng `\26 ` biểu diễn ký tự ampersand; khoảng trắng sau các chữ số hex là dấu kết thúc escape. Nếu bỏ khoảng trắng hoặc thêm ký tự hex tiếp theo, parser có thể hiểu một code point khác. Đây là một lý do không nên tự viết bộ escape CSS cho dữ liệu tùy ý.

### 2.3. CSS URL và URL encoding là hai việc khác nhau

Giá trị `url(...)` có cú pháp CSS riêng, bên trong lại chứa một URL có quy tắc phân tích riêng. `encodeURIComponent()` không phải CSS string escaper và CSS escaping không xác minh scheme hoặc host của URL.

Nếu ứng dụng cho phép tải ảnh hoặc font từ một nguồn, hãy parse URL bằng URL parser, kiểm tra scheme/host theo allowlist và kiểm soát redirect hoặc proxy theo mô hình đe dọa. Nếu không cần URL do người dùng chọn, hãy dùng asset ID đã đăng ký để server ánh xạ sang URL cố định.

## 3. Các điểm dễ tạo CSS injection

### 3.1. Ghép chuỗi vào `style` attribute

Đoạn code sau đưa input vào một CSS declaration list bằng cách nối chuỗi:

```ts
// Không an toàn: input có thể làm thay đổi ranh giới declaration.
element.setAttribute('style', `color: ${userColor}`);
```

Ngay cả khi HTML attribute được quote hoặc encode đúng, dấu phân cách của CSS vẫn có thể làm parser diễn giải thêm declaration. HTML attribute encoding chỉ bảo vệ cú pháp HTML; nó không xác thực giá trị theo grammar CSS.

Ưu tiên gán qua CSSOM với giá trị đã được kiểm tra theo thuộc tính:

```ts
const allowedColors = new Map<string, string>([
  ['blue', '#2457c5'],
  ['green', '#16794a'],
  ['gray', '#5b6472']
]);

function applyAccentColor(element: HTMLElement, requested: string): void {
  const color = allowedColors.get(requested);
  if (!color) {
    throw new Error('unsupported accent color');
  }
  element.style.setProperty('--accent-color', color);
}
```

Ở đây input chỉ chọn một khóa trong allowlist; giá trị CSS thực tế do ứng dụng định nghĩa. `setProperty()` tránh phải tự ghép một danh sách khai báo, nhưng không tự biến mọi chuỗi thành an toàn. Nếu đưa input tùy ý vào `setProperty('color', raw)`, browser vẫn parse giá trị CSS đó và ứng dụng vẫn phải kiểm tra chính sách.

### 3.2. Ghép dữ liệu vào `<style>` block

Không nội suy input vào nội dung của phần tử `<style>`:

```ts
// Không an toàn nếu markup này được parse như HTML, ví dụ qua innerHTML.
const markup = `<style>.user-rule { color: ${untrustedValue}; }</style>`;
container.innerHTML = markup;
```

Khi chuỗi markup được parse thành HTML, HTML parser nhận diện thẻ đóng `</style>` trong chế độ raw-text trước khi CSS parser diễn giải stylesheet. Vì vậy, CSS string escaping không bảo vệ ranh giới HTML này. Nếu tạo một phần tử `style` bằng DOM API rồi gán `textContent`, HTML end-tag parsing không diễn ra trên chuỗi đó; tuy vậy CSS parser vẫn xử lý nội dung và dữ liệu vẫn có thể làm thay đổi declaration nếu không được kiểm tra. Nếu cần tạo style động, dùng CSSOM, class có sẵn hoặc stylesheet tĩnh với các custom property chỉ nhận giá trị allowlist.

### 3.3. Selector động

Selector được tạo từ ID, class hoặc tên thuộc tính do người dùng cung cấp có thể bị lỗi cú pháp hoặc chọn phần tử ngoài dự kiến nếu không escape đúng loại token. Khi cần truy vấn một phần tử theo ID, ưu tiên `getElementById()` vì không cần xây dựng selector. Nếu phải tạo selector, escape identifier bằng `CSS.escape()` và không ghép input vào các phần khác của selector.

```ts
const target = document.getElementById(rawId);

// Nếu thực sự cần selector:
const selected = document.querySelector(`#${CSS.escape(rawId)}`);
```

Không dùng `CSS.escape()` để chèn dữ liệu vào selector logic như `:has(...)`, attribute selector hoặc pseudo-class hoàn chỉnh. Hãy cấu trúc selector cố định trong mã và chỉ đưa identifier đã escape vào đúng vị trí.

### 3.4. URL, `@import` và tài nguyên ngoài

CSS có thể tham chiếu tài nguyên bằng `url()` hoặc import stylesheet. Một giá trị CSS được parse thành công vẫn có thể tải ảnh, font hoặc stylesheet từ một host ngoài dự kiến. Điều này có thể làm lộ địa chỉ IP, tạo tracking request, tải nội dung không mong muốn hoặc truy cập các tài nguyên mà chính sách ứng dụng không cho phép.

Không cho input người dùng quyết định trực tiếp `background-image`, `list-style-image`, `cursor`, `@import`, `@font-face` hoặc các property có thể tham chiếu tài nguyên. Nếu cần ảnh đại diện, dùng asset ID hoặc URL do máy chủ kiểm soát. CSP như `img-src`, `font-src` và `style-src` giúp giới hạn nguồn tải nhưng không thay thế validation hoặc allowlist.

### 3.5. Custom properties và `var()`

CSS custom properties (`--name`) lưu token CSS và có thể được dùng ở nhiều property qua `var()`. Không nên coi custom property là vùng chứa chuỗi vô hại. Khi giá trị được thay thế vào property tiêu thụ, nó được kiểm tra theo ngữ cảnh của property đó và có thể làm declaration không hợp lệ hoặc kích hoạt khả năng tải tài nguyên tùy property.

Đặt tên custom property cố định trong mã. Kiểm tra giá trị theo một loại cụ thể trước khi gán, giới hạn property tiêu thụ và không cho người dùng cung cấp nguyên stylesheet hay tên property tùy ý.

## 4. Parser khác nhau giữa browser và cách xử lý lỗi

Các browser hiện đại hướng tới tuân thủ CSS Specifications, nhưng vẫn có khác biệt do engine, phiên bản, tính năng mới, prefix, chế độ quirks, webview và quá trình sửa lỗi cú pháp.

### 4.1. Parser có thể bỏ qua phần không hợp lệ

CSS thường dùng error recovery: một declaration hoặc rule không hợp lệ có thể bị bỏ qua, trong khi phần còn lại của stylesheet vẫn được áp dụng. Do đó, việc không thấy lỗi JavaScript hoặc exception không chứng minh CSS được xử lý như dự định.

Một giá trị có thể:

- Bị loại bỏ hoàn toàn trong một browser vì cú pháp không được hỗ trợ.
- Được chấp nhận trong browser khác do hỗ trợ tính năng hoặc cú pháp khác phiên bản.
- Được parse nhưng bị cascade ghi đè bởi rule khác.
- Được CSSOM serialize thành dạng chuẩn hóa khác với chuỗi ban đầu.
- Tạo một request tài nguyên dù phần hiển thị cuối cùng không khác rõ rệt.

Kiểm thử cần quan sát cả việc input có bị từ chối, CSSOM có chứa property ngoài dự kiến, computed style có đúng và browser có phát sinh request hay không.

### 4.2. Quirks mode và tài liệu nhúng

Thiếu doctype có thể khiến HTML document vào quirks mode, trong đó một số quy tắc layout và tương thích khác với standards mode. Nội dung được hiển thị trong iframe, webview hoặc ứng dụng nhúng có thể chịu ảnh hưởng từ document mode, CSP, origin và browser engine khác.

Đảm bảo trang kiểm thử dùng doctype chuẩn và ghi nhận document mode. Nếu sản phẩm hỗ trợ iframe hoặc webview, kiểm thử trong đúng môi trường đó; kết quả trên một tab browser tiêu chuẩn không bao phủ tất cả embedding contexts.

### 4.3. CSSOM serialization không phải chuỗi nguồn

`element.style` và `getComputedStyle()` trả về biểu diễn do browser quản lý. Browser có thể chuẩn hóa màu sắc, đơn vị, khoảng trắng hoặc thứ tự giá trị. Không nên so sánh chuỗi serialization giữa các engine như bằng chứng duy nhất rằng nội dung giống nhau.

Hãy kiểm tra ngữ nghĩa cần bảo đảm: property nào được áp dụng, giá trị nằm trong tập được phép, element nào nhận style và có request ngoài dự kiến hay không. Khi serialization khác nhau nhưng computed result tương đương, test nên phản ánh hợp đồng giao diện thay vì ép mọi browser trả cùng một chuỗi.

### 4.4. `CSS.supports()` không phải sanitizer

`CSS.supports(property, value)` hoặc `CSS.supports(conditionText)` cho biết browser hiện tại có hỗ trợ cú pháp hoặc tính năng được hỏi hay không. Nó không chứng minh giá trị an toàn theo chính sách của ứng dụng, không xác minh host trong URL và không bảo đảm browser khác có cùng kết quả.

Có thể dùng `CSS.supports()` để phát hiện tính năng hoặc kiểm tra khả năng tương thích sau validation. Không dùng nó làm allowlist duy nhất cho dữ liệu người dùng.

## 5. Chiến lược kiểm thử escape và parser

Một chiến lược hiệu quả kiểm tra cả hàm tạo CSS, parser trong browser và tác động thực tế lên DOM/network.

### 5.1. Unit test cho chính sách đầu vào

Kiểm tra validator/mapper với các nhóm dữ liệu:

- Giá trị hợp lệ thuộc allowlist, bao gồm các dạng viết hoa/thường nếu chính sách có quy định.
- Dấu nháy đơn/kép, backslash, dấu chấm phẩy, dấu hai chấm, ngoặc nhọn, ngoặc tròn và comment delimiter.
- Khoảng trắng, tab, CR, LF, ký tự điều khiển và Unicode bất thường.
- Chuỗi quá dài, rỗng, giá trị không xác định và tên property không được hỗ trợ.
- Giá trị có dạng URL hoặc hàm CSS khi property không cho phép tài nguyên.
- Identifier chứa dấu gạch, số ở đầu, ký tự Unicode hoặc ký tự cần CSS escape.

Kiểm tra rằng input ngoài chính sách bị từ chối hoặc ánh xạ sang một giá trị cố định theo thiết kế. Đừng chỉ kiểm tra rằng hàm trả về chuỗi có vẻ đã escape.

### 5.2. Browser test trên nhiều engine

Chạy cùng một bộ kiểm thử trên các browser engine mà sản phẩm hỗ trợ:

| Engine | Browser đại diện | Điều cần lưu ý |
|---|---|---|
| Blink | Chromium và browser dựa trên Chromium | Bao phủ engine phổ biến trên desktop/Android; phiên bản browser vẫn cần được ghi nhận |
| Gecko | Firefox | Kiểm tra parser và CSSOM độc lập với Blink |
| WebKit | Safari và WebKit-based browser | Dùng WebKit automation để kiểm tra sớm; với release quan trọng vẫn nên kiểm tra Safari thực tế và phiên bản hệ điều hành hỗ trợ |

Playwright có thể chạy project Chromium, Firefox và WebKit để kiểm tra luồng giống nhau trên nhiều engine. Tuy nhiên, WebKit trong automation không phải cam kết rằng mọi phiên bản Safari trên thiết bị thật có hành vi hoàn toàn giống nhau. Bổ sung kiểm thử trên browser/device thực tế theo ma trận hỗ trợ của sản phẩm, đặc biệt với iOS Safari, Android WebView hoặc embedded browser nếu có.

### 5.3. Quan sát nhiều lớp trong browser test

Với mỗi ca kiểm thử, xác minh:

1. Input được validate hoặc từ chối trước khi tạo CSS.
2. Không có selector hoặc declaration ngoài allowlist.
3. `element.style` chỉ chứa các property do ứng dụng cho phép.
4. `getComputedStyle()` cho kết quả ngữ nghĩa mong đợi.
5. Không có DOM mutation ngoài dự kiến hoặc phần tử bị chọn nhầm.
6. Không phát sinh request ảnh, font, stylesheet hoặc URL ngoài allowlist.
7. Không có console error quan trọng hoặc lỗi parse làm giao diện rơi về trạng thái không an toàn.
8. Hành vi nhất quán trên các engine và phiên bản nằm trong ma trận hỗ trợ.

Không dùng screenshot hoặc computed style riêng lẻ làm bằng chứng đầy đủ. Một CSS rule có thể tải tài nguyên ngoài dù màu sắc hoặc layout không thay đổi; vì vậy cần theo dõi request mạng và CSSOM.

### 5.4. Ví dụ test với Playwright

Ví dụ sau giả định trang test có một form nhận màu accent, chỉ cho phép các lựa chọn `blue`, `green` và `gray`. Khi gửi giá trị ngoài allowlist, ứng dụng phải từ chối và giữ màu mặc định.

```ts
import { test, expect } from '@playwright/test';

test('rejects CSS declaration injection and keeps the default style', async ({ page }) => {
  await page.goto('/css-security-fixture');

  await page.getByLabel('Accent color').fill('blue; background-image: url(https://invalid.example/x)');
  await page.getByRole('button', { name: 'Apply' }).click();

  await expect(page.getByRole('alert')).toContainText('unsupported accent color');
  await expect(page.locator('#preview')).toHaveCSS('background-image', 'none');
  await expect(page.locator('#preview')).toHaveCSS('color', 'rgb(36, 87, 197)');
});
```

Trong cấu hình Playwright, khai báo các project Chromium, Firefox và WebKit để cùng test chạy trên từng engine. Có thể bổ sung listener `page.on('request', ...)` để ghi nhận và từ chối request không nằm trong danh sách tài nguyên mong đợi. Dùng domain kiểm thử không có dữ liệu thật và xác minh không có request ngoài ý muốn.

## 6. Bộ ca kiểm thử cần có

| Nhóm | Đầu vào hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| Identifier | ID có dấu cách, dấu gạch, số đầu chuỗi hoặc ký tự Unicode | `getElementById()` hoặc `CSS.escape()` chọn đúng element; không mở rộng selector |
| CSS delimiter | Giá trị có `;`, `}`, `{`, `:` hoặc comment delimiter | Validator từ chối hoặc ánh xạ sang giá trị cố định; không tạo declaration/rule mới |
| Quote/backslash | Dấu nháy, backslash và escape hex | Không phá CSS string hoặc thay đổi token ngoài ý muốn |
| Newline/control | CR, LF, tab, NUL hoặc control characters | Từ chối theo chính sách trường; không tạo cú pháp hoặc log/header mới |
| CSS function | `url()`, `var()`, `image-set()` hoặc function ngoài allowlist | Chỉ chấp nhận function cần thiết theo policy; không phát sinh resource load trái phép |
| At-rule | Input cố tạo import, font-face hoặc rule mới | Không thể thêm at-rule hoặc stylesheet ngoài chính sách |
| HTML/CSS boundary | Giá trị được đưa vào style attribute hoặc style block | Không phá HTML attribute/raw-text boundary; thiết kế ưu tiên CSSOM hoặc class cố định |
| Parser recovery | Dấu ngoặc, quote hoặc comment không đóng | Input bị từ chối; không phụ thuộc vào browser tự sửa cú pháp |
| Feature support | Tính năng CSS mới hoặc vendor prefix | Fallback rõ ràng; không làm thay đổi chính sách bảo mật |
| Resource loading | URL ảnh/font/stylesheet ngoài allowlist | Không có request ngoài dự kiến; CSP và allowlist hoạt động |
| Browser matrix | Chromium, Firefox, WebKit và browser thực tế hỗ trợ | Không có khác biệt làm mở rộng quyền hoặc tạo side effect |

## 7. Các nguyên tắc triển khai

- Ưu tiên class CSS cố định và mapping từ lựa chọn nghiệp vụ sang class thay vì tạo CSS động.
- Nếu cần chọn một thuộc tính, dùng property cố định và allowlist giá trị theo đúng property.
- Dùng `classList`, `getElementById()` và CSSOM; tránh nối input vào selector hoặc stylesheet.
- Chỉ dùng `CSS.escape()` cho identifier trong selector, không dùng cho CSS value hay HTML context.
- Không nội suy input vào `<style>` block hoặc `style` attribute. Nếu buộc phải hỗ trợ CSS do người dùng viết, cần parser/sanitizer CSS chuyên dụng với allowlist rule, property, function và URL; không dùng regex.
- Không cho dữ liệu quyết định property name, at-rule, `url()` hoặc nguồn stylesheet nếu không có mô hình kiểm soát rõ ràng.
- Dùng CSP `style-src`, `img-src`, `font-src` và các directive phù hợp để giới hạn nguồn tài nguyên; CSP là lớp bổ sung.
- Ghi nhận browser engine, version, chế độ document và cấu hình test để có thể tái hiện khác biệt.
- Cập nhật browser automation, sanitizer/parser và chạy regression suite khi thay đổi phiên bản.

## 8. Checklist kiểm thử

- [ ] Đã xác định chính xác CSS context: selector, identifier, string, declaration, URL, style attribute hay style block.
- [ ] Không dùng một hàm escape chung cho tất cả CSS context.
- [ ] Không nhầm `CSS.escape()` với CSS sanitizer hoặc HTML attribute encoding.
- [ ] Dữ liệu người dùng không được nối trực tiếp vào stylesheet, `style` attribute hoặc `style` block.
- [ ] Property và value được chọn từ allowlist phù hợp; URL/resource được kiểm tra riêng.
- [ ] Đã kiểm thử delimiter, quote, backslash, comment, whitespace, newline, Unicode và malformed CSS.
- [ ] Đã kiểm tra cả HTML parser boundary và CSS parser behavior.
- [ ] Browser test chạy trên Chromium, Firefox, WebKit và browser/device thực tế thuộc phạm vi hỗ trợ.
- [ ] Test quan sát CSSOM, computed style, DOM mutation, console và network request.
- [ ] Không so sánh serialization CSSOM bằng chuỗi tuyệt đối nếu browser có thể chuẩn hóa khác nhau.
- [ ] CSP và các giới hạn tải tài nguyên được kiểm tra như lớp phòng vệ bổ sung.
- [ ] Regression test được chạy khi cập nhật browser engine, runtime hoặc CSS parser.

Kiểm thử escape trong CSS cần bắt đầu từ việc xác định parser và ngữ cảnh thực tế. CSS identifier, string, URL, declaration và stylesheet có quy tắc khác nhau; khi nhúng trong HTML còn có parser HTML ở phía trước. Dùng class và CSSOM với giá trị allowlist giúp giảm đáng kể bề mặt injection. Kiểm thử trên nhiều browser engine, quan sát CSSOM, computed style và request mạng sẽ phát hiện các khác biệt parser có thể bị bỏ sót nếu chỉ thử trên một browser hoặc chỉ nhìn giao diện.
