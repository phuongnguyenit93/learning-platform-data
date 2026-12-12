# Event handler attribute là dangerous context

Bài học thuộc phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, trong chương **HTML context**. Phạm vi này thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

Một thuộc tính HTML thông thường như `title` thường chứa dữ liệu để trình duyệt hiển thị. Thuộc tính sự kiện như `onclick`, `onerror`, `onload` hoặc `onfocus` có ngữ nghĩa khác: giá trị của chúng được trình duyệt xử lý như **mã JavaScript gắn với một sự kiện**. Vì vậy, event-handler attribute là một dangerous context. Nếu dữ liệu không tin cậy được đưa vào giá trị của thuộc tính này, dữ liệu có thể trở thành mã thực thi khi sự kiện xảy ra.

Điểm dễ nhầm là event-handler attribute vẫn nằm trong cú pháp HTML, nhưng phần giá trị bên trong lại được diễn giải theo cú pháp JavaScript. HTML attribute encoding có thể bảo vệ ranh giới thuộc tính HTML, nhưng không biến một đoạn JavaScript không tin cậy thành dữ liệu vô hại. Cách phòng thủ tốt nhất là không đưa dữ liệu vào event-handler attribute; đăng ký hành vi bằng JavaScript đã được ứng dụng kiểm soát thông qua `addEventListener()`.

## 1. Vì sao event-handler attribute là dangerous context?

Trình duyệt phân tích tài liệu HTML trước, sau đó xử lý giá trị của event-handler attribute như nội dung chương trình JavaScript. Đây là một ngữ cảnh lồng nhau:

1. HTML parser nhận diện tên thuộc tính và ranh giới giá trị thuộc tính.
2. Các character reference trong HTML attribute được giải mã theo quy tắc HTML.
3. Giá trị của event-handler attribute được biên dịch/xử lý như mã JavaScript cho sự kiện tương ứng.
4. Khi sự kiện phát sinh, handler được thực thi trong ngữ cảnh của trang.

Ví dụ dưới đây minh họa cấu trúc cần tránh; `untrustedValue` là dữ liệu do người dùng hoặc hệ thống bên ngoài kiểm soát:

```html
<button onclick="{{ untrustedValue }}">Thực hiện</button>
```

Template engine có thể HTML-escape giá trị để ngăn nó phá vỡ dấu nháy hoặc cấu trúc thuộc tính. Tuy nhiên, trình duyệt giải mã HTML character reference trước khi xử lý handler. Phần giá trị vẫn là nội dung JavaScript. Do đó, auto-escaping cho HTML attribute không đủ để làm an toàn một event-handler attribute chứa dữ liệu không tin cậy.

Đặt dấu nháy quanh giá trị cũng không giải quyết được vấn đề. Dấu nháy giúp xác định ranh giới HTML attribute; nó không thay đổi việc nội dung của event handler là mã JavaScript. Tương tự, URL encoding, JSON serialization hoặc một hàm HTML escape tổng quát không phải giải pháp để nhúng dữ liệu vào handler.

## 2. Nhận diện các vị trí event handler

HTML có nhiều event-handler attribute, thường có tên bắt đầu bằng `on`. Một số ví dụ thường gặp:

| Nhóm sự kiện | Ví dụ thuộc tính | Phần tử có thể gặp | Rủi ro cần lưu ý |
|---|---|---|---|
| Tương tác người dùng | `onclick`, `ondblclick`, `onfocus`, `onblur` | Button, input, link và phần tử tương tác | Mã chạy khi người dùng thao tác hoặc phần tử nhận focus |
| Nhập liệu | `oninput`, `onchange`, `onsubmit` | Form và control | Mã chạy trong luồng nhập hoặc gửi biểu mẫu |
| Tải và vòng đời | `onload`, `onerror`, `onpageshow` | Image, media, window và một số phần tử khác | Mã có thể chạy khi tải xong hoặc khi xảy ra lỗi |
| Media | `onplay`, `onpause`, `onended` | Audio, video | Mã chạy khi trạng thái media thay đổi |
| SVG | Các event handler tương ứng trên phần tử SVG | SVG inline hoặc tài liệu SVG | SVG cũng có thể chứa handler và cấu trúc chủ động |

Danh sách trên chỉ là ví dụ, không phải allowlist đầy đủ. Tên và khả năng hỗ trợ sự kiện phụ thuộc phần tử, phiên bản trình duyệt và ngữ cảnh tài liệu. Trong kiểm soát bảo mật, hãy coi mọi thuộc tính sự kiện có thể được parser nhận diện là dangerous context; không cố duy trì danh sách denylist bằng cách tìm một vài tên phổ biến.

Không chỉ kiểm tra chuỗi `onclick`. Thuộc tính có thể xuất hiện với cách viết hoa/thường khác nhau, được tạo qua template, được thêm bằng DOM API hoặc nằm trong SVG. Hãy rà soát nơi dữ liệu đi vào HTML, nơi ứng dụng tạo thuộc tính động và mọi sink có thể diễn giải nội dung như mã.

## 3. Vì sao HTML attribute encoding không bảo vệ JavaScript bên trong handler

Output encoding phải phù hợp với parser cuối cùng. Với một thuộc tính thông thường như `title`, mục tiêu là giữ giá trị trong ranh giới HTML attribute. Với `onclick`, sau khi HTML parser xử lý thuộc tính, trình duyệt tiếp tục diễn giải nội dung như JavaScript. Đây là hai lớp cú pháp khác nhau.

| Vị trí | Cách trình duyệt hiểu giá trị | Kiểm soát phù hợp |
|---|---|---|
| HTML text node | Văn bản giữa các thẻ | `textContent` hoặc template auto-escape cho HTML text |
| Thuộc tính thông thường như `title` | Giá trị thuộc tính | Thuộc tính cố định, có quote, HTML attribute encoding hoặc DOM API phù hợp |
| Event-handler attribute như `onclick` | Mã JavaScript gắn với sự kiện | Không chèn dữ liệu; đăng ký handler bằng `addEventListener()` |
| URL attribute như `href` | URL được diễn giải theo chính sách điều hướng | Parse URL, kiểm tra scheme/host, encode component và encode HTML attribute |
| HTML rich text | Cấu trúc HTML được trình duyệt parse | Sanitizer HTML dựa trên parser với allowlist nghiêm ngặt |

Một chuỗi được escape cho HTML attribute vẫn có thể mang ý nghĩa trong JavaScript sau khi browser giải mã character reference. Ngược lại, JavaScript string escaping không bảo vệ dấu phân cách của HTML bên ngoài nếu chuỗi đó được nhúng sai cách vào markup. Context lồng nhau làm cho việc tự viết encoder trở nên dễ sai.

Không giải quyết vấn đề bằng cách xóa dấu nháy, dấu ngoặc hoặc một số ký tự “đáng ngờ”. JavaScript có cú pháp rộng, và một denylist ký tự không mô hình hóa đầy đủ cách parser xử lý biểu thức. Cũng không dùng regex để biến một chuỗi bất kỳ thành “JavaScript an toàn”.

## 4. Không truyền dữ liệu vào event handler attribute

Hãy giữ markup tĩnh và gắn hành vi bằng JavaScript do ứng dụng kiểm soát. Ví dụ HTML:

```html
<button id="save-button" type="button">Lưu</button>
```

JavaScript trong module hoặc file ứng dụng:

```js
const saveButton = document.querySelector("#save-button");

saveButton.addEventListener("click", () => {
  saveRecord();
});
```

`addEventListener()` nhận một function reference. Nó không yêu cầu ứng dụng biến chuỗi dữ liệu thành mã JavaScript. Hàm xử lý được định nghĩa trong code của ứng dụng, được review và kiểm thử như phần còn lại của chương trình.

Không dùng các cách tương đương sau với dữ liệu không tin cậy:

```js
// Không an toàn: gán chuỗi làm nội dung handler.
element.setAttribute("onclick", untrustedValue);

// Không an toàn: biến chuỗi thành chương trình.
element.onclick = new Function(untrustedValue);
```

Thuộc tính DOM `onclick` khi gán một function reference là một cách đăng ký handler có thể dùng trong code ứng dụng, nhưng `addEventListener()` thường rõ ràng hơn và hỗ trợ nhiều listener cũng như quản lý vòng đời tốt hơn. Điều cần tránh là gán chuỗi không tin cậy vào handler hoặc biên dịch chuỗi thành mã.

## 5. Dùng data attribute như dữ liệu, không như chương trình

Đôi khi giao diện cần gắn một mã hành động vào phần tử để JavaScript xử lý theo cấu hình. Có thể dùng `data-*` attribute với giá trị định danh thuộc allowlist. Giá trị này vẫn là dữ liệu; JavaScript chọn một function đã được định nghĩa trước.

HTML:

```html
<button type="button" data-action="save">Lưu</button>
<button type="button" data-action="cancel">Hủy</button>
```

JavaScript:

```js
const actions = new Map([
  ["save", saveRecord],
  ["cancel", cancelEdit]
]);

document.querySelectorAll("button[data-action]").forEach((button) => {
  const actionName = button.dataset.action;
  const handler = actions.get(actionName);

  if (handler) {
    button.addEventListener("click", handler);
  }
});
```

Ứng dụng chỉ chấp nhận các tên hành động đã biết và ánh xạ chúng tới function reference có sẵn. Không dùng `eval`, `Function()` hoặc một cơ chế tương tự để thực thi giá trị `data-action`. Nếu giá trị đến từ server hoặc người dùng, validation allowlist vẫn cần thiết; `data-*` không tự động đáng tin chỉ vì nó nằm trong HTML.

Nếu cần hiển thị nội dung do người dùng cung cấp cùng phần tử, đặt nội dung bằng `textContent`. Có thể dùng `data-*` cho mã định danh hoặc lựa chọn cố định, nhưng không lưu một đoạn JavaScript, HTML hoặc biểu thức cần được thực thi trong đó.

## 6. Framework và template engine: hiểu đúng ranh giới auto-escaping

Framework thường cung cấp cơ chế đăng ký sự kiện riêng. Hãy truyền function reference hoặc callback theo API của framework. Ví dụ, trong một component framework, cách truyền callback có dạng khái quát:

```jsx
function SaveButton() {
  function handleSave() {
    saveRecord();
  }

  return <button type="button" onClick={handleSave}>Lưu</button>;
}
```

Ở đây `onClick` là prop của framework nhận function reference theo hợp đồng của framework; nó không phải một chuỗi được chèn vào HTML event-handler attribute. Không thay callback bằng chuỗi từ API hoặc nội dung người dùng. Tránh các escape hatch như `dangerouslySetInnerHTML` trừ khi có nhu cầu rõ ràng và nội dung đã được sanitizer phù hợp.

Server-side template engine thường tự escape biến khi đặt vào HTML text hoặc attribute thông thường. Cơ chế này không biến một event-handler attribute thành nơi an toàn để nhúng JavaScript động. Không giả định rằng template engine sẽ hiểu và bảo vệ mọi lớp cú pháp lồng nhau. Hãy giữ handler trong file/module JavaScript do ứng dụng kiểm soát.

Với framework có cú pháp directive như `@click`, `v-on` hoặc event binding tương tự, biểu thức handler phải là code được định nghĩa trong ứng dụng. Không biên dịch template do người dùng cung cấp và không đưa chuỗi từ dữ liệu vào vị trí biểu thức. Template compilation có thể biến nội dung template thành mã thực thi.

## 7. Rich HTML và sanitizer

Nếu sản phẩm cần cho phép người dùng viết nội dung rich text, ví dụ đoạn văn, chữ đậm hoặc liên kết, cần dùng HTML sanitizer dựa trên parser và chính sách allowlist. Chính sách phải loại bỏ event-handler attribute, script-capable element và các thuộc tính nguy hiểm. Không tự viết regex để xóa các tên bắt đầu bằng `on` vì HTML có cú pháp, chuẩn hóa và phục hồi lỗi phức tạp.

Ví dụ dùng DOMPurify với tập thẻ và thuộc tính giới hạn:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

contentElement.innerHTML = cleanHtml;
```

Ví dụ giả định DOMPurify đã được cài đặt, cập nhật và cấu hình đúng cho môi trường. Vì `onclick` và các event-handler attribute khác không nằm trong allowlist, chúng sẽ không được giữ lại. Cần kiểm tra thêm chính sách URL cho `href`; sanitizer phải từ chối scheme không được phép. Chỉ đưa kết quả vào HTML context mà thư viện hỗ trợ.

Không sửa chuỗi HTML sau khi sanitize bằng cách nối thêm dữ liệu hoặc tự thêm thuộc tính. Thao tác sau sanitizer có thể tạo lại event handler hoặc cấu trúc nguy hiểm. Nếu cần thay đổi DOM sau đó, dùng DOM API và đặt dữ liệu vào text node hoặc thuộc tính cố định an toàn.

Sanitization chỉ dành cho trường hợp cần cho phép một tập markup. Nếu chỉ cần hiển thị văn bản, `textContent` hoặc auto-escaping đơn giản hơn và giảm bề mặt lỗi.

## 8. Content Security Policy là lớp phòng thủ bổ sung

Content Security Policy (CSP) có thể giúp giảm tác động của XSS bằng cách hạn chế script được phép thực thi. Một chính sách nghiêm ngặt thường tránh cho phép inline script và inline event handler; dùng nonce hoặc hash cho script cần thiết và chỉ cho phép nguồn được kiểm soát.

Ví dụ chính sách ở mức khái quát:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{per-response-random-value}'; object-src 'none'; base-uri 'self'
```

Giá trị nonce phải được tạo ngẫu nhiên, đủ mạnh và riêng cho mỗi response; ví dụ trên là placeholder, không được dùng nguyên văn. Cấu hình thực tế cần được thử với ứng dụng, tài nguyên và yêu cầu triển khai. Tránh bật `unsafe-inline` để làm cho event handler hoạt động; điều đó làm suy yếu mục tiêu ngăn inline script. CSP có thể chặn một số cách thực thi handler nhưng không thay thế việc loại bỏ dangerous context và xử lý dữ liệu đúng cách.

Có thể triển khai CSP ở chế độ report-only trước để quan sát vi phạm, sau đó chuyển sang enforcement khi đã xử lý các phụ thuộc hợp lệ. Theo dõi báo cáo mà không ghi hoặc lưu dữ liệu nhạy cảm từ request vào log.

## 9. Những sink lân cận cũng cần rà soát

Event-handler attribute không phải vị trí duy nhất có thể biến dữ liệu thành hành vi. Khi review HTML context, hãy rà soát:

| Sink | Vì sao cần chú ý | Cách xử lý |
|---|---|---|
| `innerHTML` / `outerHTML` | Parser tạo DOM từ chuỗi HTML | Dùng `textContent`; nếu cần rich HTML, dùng sanitizer được duy trì |
| `insertAdjacentHTML` | Chèn chuỗi và parse thành HTML | Dùng DOM API; sanitizer cho rich HTML |
| Event-handler attribute | Giá trị được xử lý như JavaScript | Không đưa dữ liệu vào; dùng `addEventListener()` |
| `href` / `src` | Trình duyệt điều hướng hoặc tải tài nguyên theo URL | Parse và allowlist scheme/host; encode component và HTML attribute |
| `srcdoc` | Giá trị được parse thành tài liệu HTML riêng | Tránh dùng dữ liệu không tin cậy; nếu bắt buộc, sandbox và sanitizer theo chính sách chặt |
| `style` / `<style>` | CSS có cú pháp và có thể chứa URL | Dùng giá trị cố định/allowlist và API style cụ thể; tránh ghép CSS |
| SVG inline | Có thể có thuộc tính sự kiện và cấu trúc chủ động | Sanitizer chuyên dụng hoặc rasterize; kiểm soát nguồn và origin |

Không đưa dữ liệu không tin cậy vào sink chỉ vì đã HTML-escape. Phải hiểu parser và hành vi của sink cuối cùng.

## 10. Ví dụ rà soát và chuyển đổi

Giả sử ứng dụng lưu tên hiển thị do người dùng cung cấp và render một nút chào mừng. Một cách triển khai không an toàn là đưa dữ liệu vào event handler để tạo hành vi động:

```html
<!-- Không dùng dữ liệu để tạo nội dung handler. -->
<button onclick="{{ userControlledHandler }}">Mở hồ sơ</button>
```

Hãy tách dữ liệu hiển thị khỏi hành vi:

```html
<button id="open-profile" type="button">Mở hồ sơ</button>
<span id="welcome-name"></span>
```

```js
const name = await loadDisplayName();
document.querySelector("#welcome-name").textContent = name;

document.querySelector("#open-profile").addEventListener("click", () => {
  openCurrentProfile();
});
```

Trong ví dụ an toàn, tên hiển thị đi vào text node, còn hành vi nút được định nghĩa trong JavaScript của ứng dụng. Không có chuỗi người dùng nào được diễn giải thành mã. Nếu nút cần mở một hồ sơ cụ thể, hãy lấy mã định danh đã validation, kiểm tra authorization ở server và gọi API phù hợp; không biến mã định danh thành đoạn mã handler.

## 11. Kiểm thử event-handler context

Kiểm thử phải bao phủ cả server render, DOM phía client và các luồng cập nhật nội dung sau khi trang tải. Chỉ kiểm tra response HTML ban đầu có thể bỏ sót handler được thêm động bởi JavaScript hoặc component framework.

Các trường hợp nên kiểm tra:

- Không có dữ liệu người dùng nào được đặt vào `onclick`, `onerror`, `onload`, `onfocus` hoặc event-handler attribute khác.
- Chuỗi có ký tự đặc biệt khi render vào HTML text hoặc thuộc tính thông thường vẫn hiển thị đúng và không tạo cấu trúc ngoài dự kiến.
- Dữ liệu từ API chỉ được đặt vào text node hoặc thuộc tính cố định theo API phù hợp.
- Giá trị `data-*` chỉ chọn hành động trong allowlist và không được đánh giá như mã.
- Rich HTML bị loại bỏ event handler, script-capable element và URL scheme không được phép.
- DOM không chứa thuộc tính `on*` được tạo từ dữ liệu; kiểm tra cả phần tử HTML và SVG nếu hỗ trợ SVG.
- CSP không cho phép inline handler trong cấu hình production; báo cáo vi phạm được theo dõi.
- Các route lỗi, trang quản trị, email template, thông báo và nội dung được render từ database cũng tuân thủ cùng quy tắc.

Một số kiểm tra tự động hữu ích:

1. **Static search/code review:** tìm event-handler attribute trong template và các lệnh gán `.onclick`, `setAttribute` với tên `on...`, `innerHTML`, `insertAdjacentHTML`, `eval` và `Function()`; xác định nguồn dữ liệu đi vào từng sink.
2. **DOM integration test:** sau khi render dữ liệu thử, duyệt DOM để tìm thuộc tính có tên bắt đầu bằng `on` và xác nhận không có handler nào xuất phát từ dữ liệu.
3. **Browser test:** xác nhận hành vi giao diện vẫn hoạt động qua listener được đăng ký từ code; thử các trường hợp nội dung HTML không hợp lệ và rich text.
4. **CSP test:** xác nhận inline handler bị chặn theo chính sách production và script hợp lệ vẫn hoạt động qua nonce/hash hoặc nguồn được phép.
5. **Regression test:** lưu các trường hợp từng làm lộ dangerous context để chạy lại khi thay template engine, framework hoặc sanitizer.

## 12. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn | Cách khắc phục |
|---|---|---|
| HTML-escape rồi đưa vào `onclick` | HTML parser giải mã character reference trước khi xử lý JavaScript handler | Không đặt dữ liệu vào event-handler attribute |
| Chỉ đặt giá trị trong dấu nháy | Dấu nháy chỉ bảo vệ ranh giới HTML attribute | Loại bỏ handler động; đăng ký listener bằng function reference |
| Xóa một vài ký tự bằng regex | Không mô hình hóa đầy đủ JavaScript và quy tắc parser | Không tạo mã từ dữ liệu; dùng API an toàn |
| Gán chuỗi vào `.onclick` | Trình duyệt có thể diễn giải chuỗi như handler code | Gán function reference hoặc dùng `addEventListener()` |
| Dùng `data-action` rồi `eval()` | Biến dữ liệu định danh thành mã thực thi | Map tên hành động sang function cố định |
| Tin auto-escaping của template | Auto-escape HTML attribute không làm JavaScript context an toàn | Không nhúng dữ liệu vào event handler |
| Sanitizer rồi nối thêm chuỗi | Có thể tái tạo thuộc tính hoặc cấu trúc nguy hiểm | Không sửa chuỗi sau sanitize; dùng DOM API |
| Dựa hoàn toàn vào CSP | CSP là lớp giảm tác động và có thể cấu hình sai | Loại bỏ dangerous sink và áp dụng CSP nghiêm ngặt bổ sung |

## 13. Checklist review

- [ ] Không có dữ liệu không tin cậy trong event-handler attribute.
- [ ] Hành vi được đăng ký bằng `addEventListener()` hoặc function reference theo API framework.
- [ ] Không có chuỗi dữ liệu được chuyển thành mã qua `eval`, `Function()` hoặc cơ chế tương đương.
- [ ] HTML text dùng `textContent` hoặc template auto-escape.
- [ ] HTML attribute thông thường dùng tên thuộc tính cố định và encoder đúng context.
- [ ] URL được parse và kiểm tra scheme/host theo chính sách.
- [ ] `data-*` chỉ mang giá trị dữ liệu hoặc mã hành động trong allowlist.
- [ ] Rich HTML dùng sanitizer dựa trên parser; event handler và URL nguy hiểm bị loại bỏ.
- [ ] Không chỉnh sửa chuỗi HTML sau sanitization theo cách tạo lại markup nguy hiểm.
- [ ] CSP hạn chế inline script/handler và được kiểm thử ở chế độ enforcement.
- [ ] Có kiểm thử DOM/browser cho nội dung từ API, database, upload và các template.

## Kết luận

Event-handler attribute là dangerous context vì giá trị của nó được trình duyệt xử lý như JavaScript sau khi HTML parser xử lý cấu trúc thuộc tính. HTML attribute encoding, dấu nháy hoặc validation ký tự không biến chuỗi handler không tin cậy thành dữ liệu an toàn. Hãy giữ event handler trong code của ứng dụng và đăng ký bằng `addEventListener()` hoặc function reference; đặt nội dung người dùng vào text node; dùng `data-*` chỉ như dữ liệu có allowlist; và dùng HTML sanitizer khi thật sự cần rich text. CSP nghiêm ngặt giúp giảm tác động của lỗi còn sót lại, nhưng kiểm soát chính vẫn là tránh đưa dữ liệu vào dangerous context và kiểm thử mọi sink nơi trình duyệt có thể diễn giải dữ liệu thành mã.
