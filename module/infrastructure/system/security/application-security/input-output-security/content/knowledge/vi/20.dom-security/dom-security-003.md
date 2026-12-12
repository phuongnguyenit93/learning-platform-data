# textContent, setAttribute và createElement an toàn hơn

DOM API cho phép ứng dụng tạo và cập nhật giao diện mà không phải ghép chuỗi HTML rồi yêu cầu trình duyệt parse lại. Khi dùng đúng cách, `textContent`, `setAttribute` và `createElement` giúp giữ ranh giới giữa dữ liệu và cú pháp, giảm nguy cơ DOM-based XSS. Tuy nhiên, các API này không tự động làm mọi giá trị an toàn: một thuộc tính URL vẫn có thể trỏ tới scheme nguy hiểm, một event-handler attribute vẫn có thể chứa JavaScript và một phần tử được tạo động vẫn có thể tải tài nguyên hoặc thực thi hành vi ngoài dự kiến.

Trong bảo mật ứng dụng, cần chọn API theo loại dữ liệu và ngữ nghĩa của vị trí DOM. Dùng `textContent` để hiển thị văn bản, dùng `createElement` với tên phần tử do ứng dụng kiểm soát để xây dựng cấu trúc, và dùng `setAttribute` với tên thuộc tính cố định cùng giá trị đã được kiểm tra. Với URL, CSS hoặc rich HTML, cần thêm kiểm soát riêng theo context.

## 1. Vì sao DOM API có cấu trúc an toàn hơn ghép HTML?

Khi ứng dụng nối input vào chuỗi rồi gán cho `innerHTML`, browser phải parse chuỗi đó thành HTML. Ký tự trong input có thể thay đổi ranh giới thẻ, attribute hoặc tạo phần tử mới. Đây là một dạng DOM injection có thể dẫn đến XSS.

```ts
// Không an toàn: browser parse input như một phần của HTML.
container.innerHTML = `<p>${untrustedName}</p>`;
```

Nếu `untrustedName` chứa markup hoặc event handler, nội dung có thể được diễn giải thành DOM hoạt động. Dùng DOM API có cấu trúc để tạo phần tử và gán dữ liệu như text:

```ts
const paragraph = document.createElement('p');
paragraph.textContent = untrustedName;
container.append(paragraph);
```

Trong ví dụ thứ hai, `createElement('p')` tạo một phần tử có tên cố định, còn `textContent` tạo nội dung văn bản. Chuỗi giống HTML được hiển thị như text thay vì được parse thành thẻ. Không cần HTML entity encode thủ công trước khi gán `textContent`; làm vậy có thể khiến người dùng nhìn thấy `&lt;` thay vì ký tự `<` mong muốn.

## 2. `textContent`: đưa dữ liệu vào DOM như văn bản

`textContent` đọc hoặc thay thế nội dung text của một node và các node con. Khi gán một chuỗi, browser tạo text content thay vì parse chuỗi đó như markup HTML. Đây là lựa chọn phù hợp cho tên, tiêu đề, bình luận thuần, thông báo, nhãn và dữ liệu API cần hiển thị.

### 2.1. Ví dụ hiển thị bình luận

```ts
function renderComment(rawComment: string, target: HTMLElement): void {
  const paragraph = document.createElement('p');
  paragraph.className = 'comment';
  paragraph.textContent = rawComment;
  target.append(paragraph);
}
```

Nếu `rawComment` chứa `<img src=x onerror=...>`, browser hiển thị chuỗi đó như nội dung văn bản. Không có phần tử ảnh hoặc event handler nào được tạo từ chuỗi này.

### 2.2. So sánh `textContent`, `innerText` và `innerHTML`

| API | Hành vi | Dùng khi |
|---|---|---|
| `textContent` | Đọc/ghi text content của node; không yêu cầu parse chuỗi thành HTML | Hiển thị hoặc thay thế văn bản |
| `innerText` | Phản ánh text được render, có xét layout/style; việc đọc có thể cần tính toán layout | Khi cần nội dung text theo cách người dùng nhìn thấy |
| `innerHTML` | Đọc/ghi markup; khi gán chuỗi, browser parse HTML | Chỉ dùng với HTML đã được xử lý theo policy phù hợp |
| `insertAdjacentHTML` | Parse và chèn một HTML fragment | Tránh với chuỗi không tin cậy; chỉ dùng fragment đã sanitize |

Với mục tiêu hiển thị văn bản, ưu tiên `textContent`. `innerText` không phải sanitizer và cũng không nên được xem là cơ chế bảo vệ tổng quát. `innerHTML` và `insertAdjacentHTML` là HTML parser sink, nên không phù hợp cho input thô.

### 2.3. Lưu ý với các phần tử đặc biệt

`textContent` là safe sink cho nội dung văn bản thông thường, nhưng không nên dùng để đưa dữ liệu không tin cậy vào các phần tử có nội dung được diễn giải như mã hoặc style, chẳng hạn `script` và `style`. Nội dung trong các phần tử này có ngữ nghĩa riêng và có thể được browser xử lý như JavaScript hoặc CSS khi tài liệu hoạt động.

Không tạo `<script>` hoặc `<style>` để chứa dữ liệu người dùng rồi gán `textContent`. Với dữ liệu cần cung cấp cho ứng dụng, dùng endpoint JSON và API parse JSON. Với style động, dùng class cố định hoặc CSSOM cùng allowlist property/value.

## 3. `createElement`: tạo cấu trúc DOM bằng tên phần tử cố định

`document.createElement()` tạo một phần tử HTML theo tên thẻ. Ứng dụng có thể thiết lập class, thuộc tính và nội dung bằng các API riêng, rồi thêm phần tử vào DOM. Cách này tránh việc nối dữ liệu vào chuỗi markup.

```ts
function renderUser(user: { name: string; email: string }, list: HTMLElement): void {
  const item = document.createElement('li');
  const name = document.createElement('strong');
  const email = document.createElement('span');

  name.textContent = user.name;
  email.textContent = user.email;

  item.append(name, document.createTextNode(' '), email);
  list.append(item);
}
```

Các tên phần tử `li`, `strong` và `span` là hằng số do ứng dụng định nghĩa. Các giá trị từ `user` chỉ được đặt vào text node.

### 3.1. Không để input tự chọn tên thẻ

Không truyền trực tiếp tag name do người dùng cung cấp vào `createElement()`:

```ts
// Không an toàn về thiết kế: input quyết định loại phần tử được tạo.
const element = document.createElement(userSuppliedTagName);
```

Tên phần tử động có thể tạo ra phần tử mang hành vi đặc biệt như `script`, `iframe`, `style`, `object` hoặc `form`. Ngay cả khi browser không thực thi một số phần tử trong mọi cách tạo, việc cho input chọn cấu trúc DOM vẫn mở rộng bề mặt tấn công và tạo các thuộc tính/ngữ nghĩa khó kiểm soát.

Nếu giao diện cần nhiều loại phần tử, dùng mapping allowlist:

```ts
const allowedTags = {
  paragraph: 'p',
  emphasis: 'em',
  strong: 'strong',
  listItem: 'li'
} as const;

type ContentKind = keyof typeof allowedTags;

function createTextElement(kind: ContentKind, value: string): HTMLElement {
  const element = document.createElement(allowedTags[kind]);
  element.textContent = value;
  return element;
}
```

Client không thể đưa một tên thẻ tùy ý vào DOM; nó chỉ chọn một loại trong tập do ứng dụng định nghĩa. Nếu dữ liệu cần biểu diễn rich HTML tùy ý, hãy dùng sanitizer dựa trên HTML parser và allowlist, không tự biến một schema JSON thành quyền tạo mọi loại node.

### 3.2. Không nhầm `createElement` với sanitizer

`createElement('a')` tạo một anchor; nó không kiểm tra URL được gán vào `href`. `createElement('img')` tạo một ảnh; nó không kiểm tra nguồn tải. `createElement('form')` tạo form; các thuộc tính `action`, `method` và controls vẫn cần chính sách.

API tạo node chỉ giải quyết việc tạo cấu trúc. Mỗi thuộc tính và hành vi của node vẫn cần được kiểm tra riêng. Chỉ dùng phần tử cần thiết cho giao diện, đặt tên phần tử cố định và thiết lập dữ liệu bằng API phù hợp.

## 4. `setAttribute`: tên thuộc tính cố định, giá trị theo ngữ nghĩa

`setAttribute(name, value)` gán một giá trị cho thuộc tính của phần tử. API này tránh việc ứng dụng tự ghép dấu nháy, dấu cách hoặc dấu `>` vào HTML markup. Tuy nhiên, browser vẫn diễn giải giá trị theo ngữ nghĩa của thuộc tính đó.

Ví dụ, `aria-label`, `title` và `data-*` thường mang dữ liệu văn bản; `href` và `src` mang URL; `style` mang CSS; `onclick` mang mã event handler. Do đó, an toàn cú pháp HTML không đồng nghĩa an toàn hành vi.

### 4.1. Dùng tên attribute do ứng dụng kiểm soát

```ts
const badge = document.createElement('span');
badge.setAttribute('aria-label', untrustedLabel);
badge.setAttribute('data-record-id', validatedRecordId);
badge.textContent = untrustedLabel;
```

Tên thuộc tính là literal trong mã. Giá trị `untrustedLabel` được lưu như giá trị attribute và text; browser không parse nó thành một phần tử HTML mới. `validatedRecordId` phải được kiểm tra theo định dạng ID mà ứng dụng quy định.

Không dùng tên thuộc tính do input cung cấp:

```ts
// Không an toàn: người gửi quyết định loại thuộc tính và ngữ nghĩa của nó.
element.setAttribute(userSuppliedAttributeName, userSuppliedValue);
```

Nếu cần chọn một thuộc tính từ dữ liệu, dùng allowlist theo loại component và xác định cách validate value cho từng thuộc tính. Không cho phép tên bắt đầu bằng `on` hoặc thuộc tính có khả năng tạo nội dung thực thi.

### 4.2. Event handler attribute không phải nơi chứa callback

Không gán JavaScript vào attribute như `onclick`, `onerror` hoặc `onload`:

```ts
// Không an toàn: giá trị được diễn giải như event-handler code.
button.setAttribute('onclick', untrustedCode);
```

Đăng ký callback bằng `addEventListener()`:

```ts
button.addEventListener('click', () => {
  submitRecord(validatedRecordId);
});
```

`addEventListener()` nhận một function object, không parse một chuỗi thành mã. Callback nên gọi hàm ứng dụng đã định nghĩa và sử dụng dữ liệu đã được kiểm tra; không tạo code bằng `eval`, `Function` hoặc string concatenation.

### 4.3. Thuộc tính URL cần validation riêng

`setAttribute('href', rawUrl)` không bảo đảm URL an toàn. Một URL có cú pháp hợp lệ vẫn có thể dùng scheme thực thi hoặc host ngoài dự kiến. Hãy parse URL, giới hạn scheme và host, rồi mới gán:

```ts
function setAllowedHref(anchor: HTMLAnchorElement, rawUrl: string): void {
  const url = new URL(rawUrl, window.location.origin);
  const allowedOrigins = new Set([
    window.location.origin,
    'https://docs.example.test'
  ]);

  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('unsupported URL scheme');
  }
  if (url.username !== '' || url.password !== '') {
    throw new Error('URL credentials are not allowed');
  }
  if (!allowedOrigins.has(url.origin)) {
    throw new Error('URL origin is not allowed');
  }

  anchor.href = url.href;
}
```

Allowlist origin kiểm tra cả scheme, hostname và port. Thay `example.test` bằng origin thực tế được phê duyệt. Nếu chỉ cho phép URL cùng origin, chỉ giữ `window.location.origin`. Nếu cần `mailto:` hoặc scheme khác, xử lý riêng theo hợp đồng thay vì thêm chung vào allowlist HTTP. Với URL dùng cho `img.src`, `iframe.src`, `form.action` hoặc tài nguyên khác, xác định riêng scheme/host và tác động tải tài nguyên.

### 4.4. `style`, `srcdoc` và thuộc tính đặc biệt

Không đưa CSS thô vào `style`:

```ts
// Không an toàn: giá trị có thể làm thay đổi CSS declaration.
element.setAttribute('style', untrustedCss);
```

Với style động, dùng class do ứng dụng kiểm soát hoặc `style.setProperty()` với property cố định và value allowlist. Không đưa HTML thô vào `srcdoc`; đây là một tài liệu HTML lồng bên trong iframe và cần mô hình cách ly/sanitization riêng nếu thực sự được hỗ trợ. Cẩn trọng với `formaction`, `src`, `srcset`, `xlink:href` và các thuộc tính có thể điều hướng hoặc tải tài nguyên.

## 5. Kết hợp ba API để dựng giao diện an toàn

Ví dụ sau dựng một danh sách liên kết tài liệu. Tag name và attribute name do ứng dụng kiểm soát; title hiển thị qua `textContent`; URL được parse và giới hạn trước khi gán; click behavior được đăng ký bằng function.

```ts
type DocumentItem = {
  id: string;
  title: string;
  href: string;
};

function buildDocumentList(
  documents: DocumentItem[],
  target: HTMLElement
): void {
  const list = document.createElement('ul');

  for (const documentItem of documents) {
    const item = document.createElement('li');
    const link = document.createElement('a');

    link.textContent = documentItem.title;
    setAllowedHref(link, documentItem.href);
    link.setAttribute('data-document-id', documentItem.id);
    link.addEventListener('click', () => {
      recordDocumentOpen(documentItem.id);
    });

    item.append(link);
    list.append(item);
  }

  target.replaceChildren(list);
}
```

Trong ví dụ này, `documentItem.id` vẫn phải được validate theo schema và quyền truy cập được kiểm tra ở server khi mở tài liệu. `data-document-id` chỉ là metadata giao diện, không phải bằng chứng authorization. Việc tạo link trong DOM không thay thế kiểm tra quyền trên endpoint đích.

Nếu dữ liệu có thể thay đổi giữa lúc render và lúc click, backend phải xác thực principal và quyền tại thời điểm thực hiện action. Không dựa vào việc link chỉ xuất hiện trong giao diện để bảo vệ tài nguyên.

## 6. Các trường hợp DOM API vẫn có thể gây rủi ro

DOM API có cấu trúc giảm nguy cơ phá cú pháp HTML, nhưng vẫn có những trường hợp cần kiểm soát:

| Trường hợp | Rủi ro | Kiểm soát |
|---|---|---|
| `setAttribute('onclick', value)` | Giá trị trở thành event-handler code | Dùng `addEventListener()` với function cố định |
| `setAttribute('href', value)` | Scheme hoặc host không được phép | URL parser và allowlist |
| `setAttribute('src', value)` | Tải tài nguyên hoặc nội dung ngoài dự kiến | Allowlist nguồn và CSP phù hợp |
| `setAttribute('style', value)` | CSS injection hoặc tải URL qua CSS | Class cố định/CSSOM và property/value allowlist |
| `setAttribute('srcdoc', value)` | HTML document lồng có thể chứa nội dung hoạt động | Không dùng với input thô; thiết kế sandbox và sanitizer riêng nếu cần |
| `createElement(tagFromUser)` | Tạo phần tử mang hành vi không mong muốn | Mapping tên phần tử bằng allowlist |
| `createElement('script')` rồi gán `src`/text | Nạp hoặc thực thi mã động | Không cho dữ liệu người dùng quyết định script; dùng bundle cố định và CSP |
| Gán `id`/`name` tùy ý | Có thể gây DOM clobbering hoặc nhầm lẫn tham chiếu | Dùng ID nội bộ ổn định, validate và truy cập qua reference rõ ràng |
| `innerHTML` sau khi đã tạo node | Quay lại HTML parser sink | Tiếp tục dùng DOM API có cấu trúc hoặc sanitizer cho rich HTML |

### 6.1. DOM clobbering và tên định danh

Các phần tử có `id` hoặc `name` có thể ảnh hưởng tới một số cách truy cập đối tượng DOM theo tên. Nếu ứng dụng dùng global named properties hoặc giả định một biến toàn cục luôn trỏ tới object cụ thể, nội dung do người dùng tạo có thể gây xung đột tên hoặc làm code tham chiếu nhầm phần tử.

Ưu tiên giữ reference trực tiếp từ `createElement`, `getElementById()` hoặc query trong một container đã xác định. Không dùng `window.someName` hoặc `document.someName` như cơ chế lấy dữ liệu quan trọng. ID do người dùng cung cấp cần được giới hạn và không được dùng làm nguồn xác thực hoặc quyền hạn.

### 6.2. HTML namespace và SVG

`document.createElement()` tạo phần tử HTML. SVG và MathML có namespace, thuộc tính và ngữ nghĩa riêng; nếu ứng dụng cần tạo chúng, phải dùng API namespace phù hợp và allowlist chặt chẽ. Không nhận tên tag, namespace URI hoặc attribute name tùy ý từ người dùng để tạo cây SVG/MathML. Nếu sản phẩm cần rich SVG, hãy dùng sanitizer hỗ trợ đúng namespace và kiểm thử trên browser thực tế.

## 7. So sánh DOM API với framework và sanitizer

| Nhu cầu | Cách ưu tiên | Vì sao |
|---|---|---|
| Hiển thị văn bản | `textContent` hoặc text binding của framework | Browser không parse dữ liệu thành HTML |
| Tạo cấu trúc giao diện | `createElement` với tag allowlist và `append` | Cấu trúc được tạo từ các node có kiểu rõ ràng |
| Gán metadata/label | `setAttribute` với tên cố định và giá trị được validate | Tránh ghép HTML attribute thủ công |
| Đăng ký hành vi | `addEventListener` với function | Không diễn giải chuỗi thành JavaScript |
| Gán URL | URL parser, allowlist, sau đó gán property | Kiểm tra scheme/host và ngữ nghĩa điều hướng |
| Hiển thị rich HTML | Sanitizer HTML dựa trên parser và allowlist | Giữ một tập markup có chủ đích |
| Render component framework | Dùng text binding/autoescaping mặc định | Framework quản lý việc tạo node và escape theo context hỗ trợ |

Sanitizer chỉ cần khi sản phẩm phải giữ lại HTML do nguồn không tin cậy cung cấp. Với nội dung thuần, `textContent` đơn giản hơn. Nếu framework tự quản lý DOM, không sửa DOM bên ngoài framework một cách tùy tiện vì có thể tạo trạng thái không nhất quán hoặc bỏ qua lifecycle/security mechanism của framework.

## 8. Kiểm thử safe sink

Kiểm thử nên xác minh browser tạo ra node và thuộc tính nào, thay vì chỉ tìm chuỗi đáng ngờ trong HTML serialization.

### 8.1. Kiểm thử `textContent`

Cho một chuỗi chứa dấu `<`, `>`, `&`, dấu nháy, Unicode và chuỗi giống thẻ. Xác minh:

- `textContent` của node bằng đúng giá trị đầu vào.
- Không có phần tử con bất ngờ được tạo từ chuỗi.
- Không có event handler hoặc request tài nguyên phát sinh.
- Ký tự được hiển thị như text, không bị double-encode.

### 8.2. Kiểm thử `setAttribute`

Kiểm tra:

- Tên thuộc tính là hằng số/allowlist, không lấy trực tiếp từ input.
- Các giá trị URL bị từ chối nếu scheme/host không được phép.
- Event handler, `srcdoc`, CSS thô và thuộc tính điều hướng không được gán tùy tiện.
- Giá trị metadata như `aria-label` và `data-*` không làm thay đổi cấu trúc DOM.
- ID/name không tạo xung đột hoặc ảnh hưởng cách truy cập object.

### 8.3. Kiểm thử `createElement` và event listener

Xác minh:

- Chỉ tag name trong allowlist được tạo.
- Nội dung text được gán qua `textContent` hoặc text node.
- Không có phần tử script, iframe, object hoặc embed ngoài thiết kế.
- Event listener là function đã định nghĩa; không có string handler hoặc `eval`.
- Các hành động backend vẫn kiểm tra authentication/authorization độc lập.

### 8.4. Kiểm thử tích hợp trên browser

Chạy test trên các browser engine và phiên bản mà sản phẩm hỗ trợ. Quan sát DOM tree, thuộc tính, computed behavior, console và network request. Dùng browser automation để kiểm tra cả trường hợp hợp lệ và input bị từ chối. Nếu ứng dụng có WebView hoặc iframe, kiểm thử trong đúng embedding context đó.

Ví dụ với Playwright:

```ts
import { test, expect } from '@playwright/test';

test('renders untrusted text without creating markup', async ({ page }) => {
  await page.goto('/dom-security-fixture');
  const payload = '<img src="/unexpected" onerror="alert(1)">';

  await page.getByLabel('Comment').fill(payload);
  await page.getByRole('button', { name: 'Add comment' }).click();

  const comment = page.locator('[data-testid="comment"]').last();
  await expect(comment).toHaveText(payload);
  await expect(comment.locator('img')).toHaveCount(0);
});
```

Test giả định fixture dùng `textContent` để render comment. Có thể bổ sung listener request để xác nhận không có request tới `/unexpected`, đồng thời chạy test trong các project Chromium, Firefox và WebKit.

## 9. Các lớp phòng vệ bổ sung

- **Framework escaping:** giữ autoescaping hoặc text binding mặc định cho dữ liệu động.
- **HTML sanitizer:** chỉ dùng khi cần giữ rich HTML; dùng parser và allowlist, không dùng regex lọc thẻ.
- **Content Security Policy (CSP):** giới hạn script, style, image, frame và các nguồn tài nguyên. CSP giảm tác động của lỗi nhưng không làm DOM sink an toàn.
- **Trusted Types:** trên browser hỗ trợ, có thể yêu cầu kiểu trusted tại sink như `innerHTML`; policy tạo trusted value phải dựa trên sanitizer đáng tin cậy.
- **Input validation:** kiểm tra kiểu, định dạng, độ dài, scheme và miền giá trị trước khi sử dụng. Validation không thay thế output encoding.
- **Authorization phía server:** kiểm tra principal và quyền trên resource khi thực hiện action; không tin ID hoặc metadata trong DOM.

Không dựa vào CSP hoặc việc framework có autoescaping để bỏ qua kiểm tra URL, attribute hay quyền truy cập. Mỗi lớp giải quyết một phần khác nhau của rủi ro.

## 10. Checklist triển khai

- [ ] Dùng `textContent` hoặc text binding cho dữ liệu cần hiển thị như văn bản.
- [ ] Không ghép input vào `innerHTML`, `outerHTML`, `insertAdjacentHTML` hoặc `document.write`.
- [ ] Dùng `createElement` với tên phần tử cố định hoặc mapping allowlist.
- [ ] Không cho input quyết định tag name, namespace hoặc cấu trúc DOM tùy ý.
- [ ] Dùng `setAttribute` với tên thuộc tính cố định và validate value theo ngữ nghĩa attribute.
- [ ] Không gán event handler qua attribute; dùng `addEventListener` với function.
- [ ] Parse và allowlist scheme/origin cho URL trước khi gán `href`, `src` hoặc `action`.
- [ ] Không gán CSS thô vào `style`; dùng class hoặc CSSOM với allowlist.
- [ ] Không đưa input vào `script`, `style`, `srcdoc`, SVG hoặc MathML nếu chưa có mô hình kiểm soát riêng.
- [ ] Không dùng ID/name từ DOM làm nguồn xác thực hoặc phân quyền; tránh DOM clobbering.
- [ ] Giữ autoescaping; dùng HTML sanitizer khi thực sự cần rich HTML.
- [ ] Kiểm thử DOM tree, thuộc tính, network request và browser engine được hỗ trợ.
- [ ] Backend vẫn xác thực principal và authorization cho mọi thao tác trên resource.

`textContent`, `setAttribute` và `createElement` an toàn hơn khi được dùng đúng ngữ nghĩa: text được đặt như text, cấu trúc được tạo bằng tên phần tử do ứng dụng kiểm soát và thuộc tính được chọn cố định với giá trị đã kiểm tra. Các API này giảm nhu cầu parse chuỗi HTML, nhưng không thay thế validation cho URL/CSS, sanitizer khi cần rich HTML hoặc authorization phía máy chủ. Kiểm tra cả node, attribute và hành vi tải tài nguyên sẽ giúp xác nhận dữ liệu không tin cậy không biến thành cú pháp hay hành động ngoài dự kiến.
