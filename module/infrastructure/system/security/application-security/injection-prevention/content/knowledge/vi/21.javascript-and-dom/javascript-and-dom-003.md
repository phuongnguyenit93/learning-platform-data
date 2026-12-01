# DOM sink — điểm dữ liệu không tin cậy trở thành HTML, JavaScript hoặc hành vi của trình duyệt

> **Chương:** JavaScript và DOM  
> **Bài học:** DOM sink  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **DOM sink** là gì trong luồng **source → transformation → sink**, đặc biệt với **DOM-based Cross-Site Scripting (DOM XSS)**.
2. Phân biệt sink chỉ ghi **văn bản**, sink phân tích **HTML**, sink nhận **JavaScript**, sink xử lý **URL**, sink tạo **thuộc tính/event handler** và các bề mặt liên quan.
3. Chọn API DOM an toàn hơn: `textContent`, `createTextNode`, `createElement`, `append`, `replaceChildren`, gán thuộc tính cố định và thao tác CSS theo allowlist.
4. Nhận diện rủi ro của `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, `DOMParser`, `Range.createContextualFragment` và DOM insertion thông qua thư viện/framework.
5. Áp dụng **HTML sanitization** cho trường hợp thực sự cần rich text; hiểu đúng vai trò của **DOMPurify**, **Trusted Types** và **Content Security Policy (CSP)**.
6. Kiểm soát **URL attributes**, `javascript:`, `data:`, event attributes, `postMessage`, dữ liệu URL fragment/query, storage và các nguồn không tin cậy khác.
7. Xây bộ kiểm thử unit/integration bằng dữ liệu kiểm thử vô hại, phát hiện việc data bị phân tích thành markup và xác nhận các chính sách bảo vệ ở trình duyệt thật.

## 1. DOM sink là gì?

**DOM (Document Object Model)** là biểu diễn đối tượng của tài liệu HTML/XML trong trình duyệt. JavaScript có thể đọc và sửa cấu trúc DOM để tạo giao diện động.

**Sink** là một API hoặc điểm xử lý mà dữ liệu được đưa đến. Trong an toàn ứng dụng, ta đặc biệt quan tâm sink **diễn giải chuỗi như cú pháp có khả năng tạo DOM, thực thi code, đổi URL hoặc kích hoạt hành vi**.

Ví dụ:

```javascript
const note = new URLSearchParams(window.location.search).get("note");

// KHÔNG AN TOÀN: chuỗi không tin cậy được phân tích thành HTML.
document.querySelector("#message").innerHTML = note ?? "";
```

Nếu `note` chứa markup, browser sẽ phân tích và tạo node DOM. Tùy markup, ngữ cảnh và chính sách bảo mật, nội dung mới có thể mang **event handlers, URL nguy hiểm hoặc những hành vi tương tác ngoài ý định**.

Cách an toàn khi chỉ hiển thị văn bản:

```javascript
const note = new URLSearchParams(window.location.search).get("note");
document.querySelector("#message").textContent = note ?? "";
```

`textContent` đặt **văn bản**, không diễn giải dấu `<` và `>` thành phần tử HTML.

**Điểm cốt lõi:** Cùng một chuỗi nhưng tác động khác nhau vì **sink quyết định ngôn ngữ được diễn giải**. Ngữ cảnh trước sink có thể đã đi qua JSON, URL decoding, localStorage hoặc database; việc dữ liệu "đã là string" không làm nó đáng tin.

## 2. Source → transformation → sink

DOM XSS thường được phân tích theo ba thành phần:

- **Source:** nơi xuất phát của dữ liệu chưa được cấp quyền tạo code/markup, ví dụ URL, `postMessage`, form, storage, JSON API, WebSocket, DOM attribute, nội dung CMS.
- **Transformation:** bước xử lý trung gian, ví dụ `decodeURIComponent`, `JSON.parse`, nối chuỗi, format Markdown, gán biến hoặc lưu lại vào state.
- **Sink:** nơi chuỗi bị diễn giải dưới một ngữ pháp cụ thể, như `innerHTML`, `document.write`, JavaScript evaluation, thuộc tính URL hoặc framework raw HTML directive.

```mermaid
flowchart TD
    A[Query / hash / postMessage / API / storage] --> B[Dữ liệu không tin cậy]
    B --> C[Parse / decode / normalize / state]
    C --> D{Sink cuối cùng}
    D -->|textContent hoặc Text node| E[Hiển thị văn bản]
    D -->|innerHTML hoặc HTML parser| F[Phân tích HTML, tạo DOM]
    D -->|eval hoặc string timer| G[Diễn giải JavaScript]
    D -->|href / src / location| H[Điều hướng hoặc tải tài nguyên]
    F --> I[Đánh giá XSS và quyền của DOM]
    G --> I
    H --> I
```

Ví dụ dữ liệu đã qua các bước trung gian:

```javascript
const fragment = window.location.hash.slice(1);
const value = decodeURIComponent(fragment);
const title = JSON.parse(value).title;

// Vẫn không tin cậy; JSON.parse không làm sạch HTML.
target.innerHTML = title;
```

`JSON.parse` chỉ phân tích JSON thành giá trị JavaScript. Nó không kiểm tra rằng giá trị đó được phép trở thành HTML.

### Mối liên hệ với các loại XSS

| Loại | Dữ liệu thường đến từ | Điểm diễn giải nguy hiểm |
| --- | --- | --- |
| Reflected XSS | Dữ liệu request được phản hồi | HTML/JS do server render hoặc client sink |
| Stored XSS | Nội dung lưu trong DB/CMS/comment | Template/server output hoặc DOM sink khi hiển thị lại |
| DOM-based XSS | URL, message, response hoặc state ở client | JavaScript đưa dữ liệu tới sink nguy hiểm |

Các loại này **có thể giao nhau**. Một comment đã lưu trong database có thể trở thành **DOM-based XSS** khi frontend lấy qua API rồi gán vào `innerHTML`.

## 3. Không phải mọi DOM API đều có cùng mức rủi ro

| Nhóm API | Ví dụ | Trình duyệt làm gì? | Hướng phòng vệ |
| --- | --- | --- | --- |
| Ghi text | `textContent`, `createTextNode` | Tạo text node, không parse HTML | Ưu tiên cho văn bản |
| Ghi form value | `input.value`, `textarea.value` | Gán giá trị input | Dùng cho dữ liệu biểu mẫu |
| Tạo element | `createElement`, `append` | Tạo cấu trúc bằng API | Element/attribute name do app chọn |
| HTML injection | `innerHTML`, `outerHTML` | Parse HTML fragment | Không dùng với raw untrusted HTML |
| Chèn HTML | `insertAdjacentHTML`, `document.write` | Parse markup thành DOM | Tránh hoặc sanitize + policy |
| Parse HTML | `DOMParser`, `Range.createContextualFragment` | Tạo cây markup | Không coi output là đã sanitize |
| Executable JavaScript | `eval`, `Function`, string timer | Diễn giải code string | Không chuyển input vào code |
| Event handler attribute | `setAttribute("onclick", ...)` | Gán chuỗi code/event logic | `addEventListener` với function cố định |
| URL/navigation | `href`, `src`, `location` | Xử lý URL, tải/điều hướng | Parse + allowlist scheme/origin/đích |
| Embedded document | `iframe.srcdoc` | Parse HTML của tài liệu con | Tài liệu cố định hoặc sanitize + sandbox |
| Framework HTML escape hatch | React `dangerouslySetInnerHTML`, Vue `v-html` | Đưa raw HTML vào DOM | Tránh khi chỉ cần text; sanitize rich text |

**Bảng chỉ mô tả nhóm rủi ro chính, không phải kết luận tuyệt đối về mọi trường hợp.** Ví dụ, gán `href` không tự động có nghĩa script chạy, nhưng một URL không hợp lệ về chính sách hoặc mang scheme nguy hiểm có thể làm thay đổi hành vi khi người dùng click hoặc khi được điều hướng.

## 4. Ranh giới tin cậy nằm ở sink, không ở hình thức dữ liệu

Cùng một giá trị:

```text
<b>Quan trọng</b>
```

Nếu gán vào text sink:

```javascript
box.textContent = "<b>Quan trọng</b>";
```

người dùng nhìn thấy các ký tự `<b>` và `</b>`. Nhưng:

```javascript
box.innerHTML = "<b>Quan trọng</b>";
```

trình duyệt tạo phần tử `b` và render chữ đậm.

Không thể quyết định an toàn chỉ bằng việc nhìn chuỗi đó có dấu ngoặc nhọn, dấu nháy hoặc tag hay không. Cần biết **nó đang được đặt vào HTML text, HTML attribute, URL, CSS, JS code hay một parser riêng**.

**Tách dữ liệu và cú pháp** là nguyên tắc xuyên suốt phòng chống injection:

- SQL dùng prepared statements.
- XPath dùng variable binding.
- Shell tránh ghép command string.
- Template cố định và dữ liệu đưa vào context.
- DOM dùng text-node APIs nếu mục đích là hiển thị text.

Đừng xây một hàm `sanitizeEverything` chung cho tất cả các ngữ cảnh. Mỗi sink có một grammar và policy khác nhau.

## 5. innerHTML: sink dễ gặp nhất

Thuộc tính `Element.innerHTML` đặt hoặc đọc markup bên trong phần tử. Khi gán chuỗi, browser phân tích HTML fragment.

Anti-pattern:

```javascript
function showWelcome(name) {
  const container = document.getElementById("welcome");
  container.innerHTML = "<h2>Xin chào " + name + "</h2>";
}
```

Nếu `name` đến từ URL, JSON hoặc nội dung người dùng, việc nối chuỗi làm dữ liệu xen vào **cú pháp HTML**.

Cách đúng nếu chỉ cần hiển thị tên:

```javascript
function showWelcome(name) {
  const container = document.getElementById("welcome");
  const heading = document.createElement("h2");
  heading.textContent = "Xin chào " + String(name);
  container.replaceChildren(heading);
}
```

- `createElement("h2")`: element name là hằng số ứng dụng.
- `textContent`: name trở thành text node.
- `replaceChildren`: thay nội dung bằng những node đã tạo; không parse một chuỗi HTML.

**Lưu ý kỹ thuật:** Một số `<script>` được chèn bằng `innerHTML` không thực thi theo cách người mới thường tưởng. **Điều đó không khiến `innerHTML` an toàn**: markup khác, đặc biệt event attributes, các phần tử/URL và chuỗi tương tác, vẫn có thể dẫn đến XSS. Đừng dùng thử nghiệm chỉ với tag `script` làm bằng chứng an toàn.

## 6. outerHTML và insertAdjacentHTML

Hai API khác thường bị bỏ sót khi chỉ tìm kiếm `innerHTML`:

```javascript
// KHÔNG AN TOÀN nếu htmlFromApi không tin cậy.
node.outerHTML = htmlFromApi;

// KHÔNG AN TOÀN với raw HTML không tin cậy.
list.insertAdjacentHTML("beforeend", htmlFromApi);
```

`outerHTML` thay chính phần tử bằng markup mới; `insertAdjacentHTML` phân tích chuỗi và chèn tại vị trí được chỉ định. Tên vị trí như `beforeend` là hằng số API, nhưng **nội dung** vẫn là HTML source.

Nếu danh sách chỉ chứa các label dạng text:

```javascript
function appendLabel(list, label) {
  const item = document.createElement("li");
  item.textContent = label;
  list.append(item);
}
```

Nếu mục đích là thay toàn bộ phần tử:

```javascript
const replacement = document.createElement("div");
replacement.className = "result";
replacement.textContent = userText;
oldNode.replaceWith(replacement);
```

Đừng sửa bằng cách thay `innerHTML` thành `insertAdjacentHTML` rồi giữ nguyên chuỗi HTML không tin cậy; cả hai đều là **HTML parser sinks**.

## 7. document.write, document.writeln và HTML được sinh bằng chuỗi

`document.write` và `document.writeln` ghi markup vào stream của document. Chúng có hành vi phụ thuộc trạng thái tải trang và có thể gây lỗi hoặc ghi đè nội dung ngoài ý muốn.

```javascript
// KHÔNG AN TOÀN; đồng thời là thiết kế DOM lỗi thời.
document.write("<p>" + inputFromQuery + "</p>");
```

Hướng thay thế:

```javascript
const p = document.createElement("p");
p.textContent = inputFromQuery;
document.querySelector("#content").append(p);
```

Đối với phần lớn UI hiện đại, không nên dùng `document.write` cho dữ liệu động. Ngoài XSS, API này làm logic render khó dự đoán hơn và khó kiểm soát hiệu năng, CSP và cấu trúc giao diện.

Nếu đọc code legacy, cần tìm cả dạng gián tiếp thông qua thư viện/plugin, không chỉ các lời gọi trực tiếp trong code của ứng dụng.

## 8. Range.createContextualFragment, DOMParser, template.innerHTML

Những API sau có vẻ khác `innerHTML` nhưng vẫn cho phép **parse một chuỗi thành DOM**:

```javascript
// Tạo fragment từ chuỗi HTML, KHÔNG phải sanitizer.
const range = document.createRange();
const fragment = range.createContextualFragment(htmlFromUser);

// Tạo Document từ markup, KHÔNG chứng minh markup an toàn.
const parsed = new DOMParser().parseFromString(
  htmlFromUser,
  "text/html"
);

// template thường không kích hoạt mọi hành vi ngay khi parse,
// nhưng có thể trở thành nguy hiểm khi nội dung được đưa vào trang.
const tpl = document.createElement("template");
tpl.innerHTML = htmlFromUser;
```

Một số parser tạo **document tách biệt/inert** trong giai đoạn phân tích. Tuy nhiên:

- Nó vẫn giữ markup, attributes, URL và cấu trúc do nguồn không tin cậy tạo.
- Bản thân `DOMParser` không phải HTML sanitizer.
- Khi node được import/adopt/insert vào DOM đang hoạt động, **ngữ cảnh và hành vi có thể thay đổi**.
- Resource loading có thể xảy ra tùy môi trường/API/browser; không dùng khái niệm "inert" làm lời bảo đảm không có side effect mạng.
- Trong xử lý SVG/XML, còn có các ngữ pháp và khả năng tham chiếu riêng.

**Cách tốt hơn:** Với text, tạo text nodes. Với rich HTML, dùng sanitizer chuyên dụng có cấu hình phù hợp trước khi đưa vào sink, kể cả khi có một bước parse trung gian.

## 9. iframe.srcdoc và embedded document

`iframe.srcdoc` nhận một chuỗi HTML làm nội dung của iframe:

```javascript
// KHÔNG NÊN nếu content là HTML tự do từ nguồn không tin cậy.
iframe.srcdoc = content;
```

Về bản chất, đây là **một điểm phân tích HTML để tạo document con**. Nguy cơ và tác động phụ thuộc các yếu tố như `sandbox`, origin, quyền iframe, CSP và nội dung.

Nếu cần preview HTML do người dùng tạo:

1. Xác định tính năng thực sự cần **HTML tùy chỉnh** hay chỉ text/Markdown hạn chế.
2. Sanitization theo policy HTML.
3. Xem xét iframe `sandbox` với **quyền ít nhất**, tránh kết hợp quyền làm mất ý nghĩa cô lập.
4. Cân nhắc preview ở **origin tách biệt** nếu người dùng có thể tạo tài liệu phức tạp.
5. Không đưa secret, session hoặc capability của ứng dụng chính vào vùng preview.
6. Giới hạn kích thước, tài nguyên, network và hành vi mở cửa sổ/điều hướng.
7. Test ở browser thật, không dựa vào mô phỏng DOM đơn giản.

**Sanitization và iframe sandbox là hai lớp khác nhau.** Sandbox iframe không tự làm sạch HTML, còn sanitizer không tự thay thế chính sách origin và quyền của document con.

## 10. Event-handler attributes: chuỗi code trong HTML

HTML hỗ trợ thuộc tính sự kiện như `onclick`, `onerror`, `onload` trong nhiều ngữ cảnh. Không nên dùng input ngoài để tạo hoặc gán những thuộc tính này:

```javascript
// KHÔNG AN TOÀN: input trở thành mã của event handler attribute.
button.setAttribute("onclick", userProvidedCode);
```

Cách đúng khi hành vi là cố định:

```javascript
const button = document.createElement("button");
button.type = "button";
button.textContent = "Xem chi tiết";

button.addEventListener("click", () => {
  showDetailsForCurrentUser();
});
```

Ở đây, **code path do ứng dụng quyết định**; dữ liệu do client không được dùng làm JavaScript source. Nếu callback cần dữ liệu như `reportId`, validate ID và kiểm tra quyền trong API phía server khi yêu cầu thực thi.

### Đừng nhận attribute name tùy ý

```javascript
// Rủi ro: tên attribute từ client có thể là một event attribute.
node.setAttribute(userAttributeName, userValue);
```

Cách an toàn hơn là chỉ định **tập thuộc tính cố định**:

```javascript
const ALLOWED_TEXT_ATTRIBUTES = new Set(["title", "aria-label"]);

function setDisplayAttribute(node, key, value) {
  if (!ALLOWED_TEXT_ATTRIBUTES.has(key)) {
    throw new Error("Thuộc tính không được phép");
  }
  if (typeof value !== "string" || value.length > 200) {
    throw new Error("Giá trị không hợp lệ");
  }
  node.setAttribute(key, value);
}
```

Không tự động đưa mọi key của JSON vào `setAttribute`. Những tên `on...`, `srcdoc`, `href`, `src` và `style` cần chính sách riêng nếu thực sự được dùng.

## 11. JavaScript execution sinks không chỉ là HTML sinks

Một số API nhận chuỗi **JavaScript source**:

```javascript
// KHÔNG AN TOÀN nếu source đến từ request, URL hoặc storage.
eval(userExpression);
new Function(userExpression);
setTimeout(userExpression, 1000);
setInterval(userExpression, 1000);
```

Đây là **JavaScript code evaluation sinks** liên quan chặt với DOM XSS, dù chúng không nhất thiết là DOM markup insertion API.

Cách đúng:

```javascript
// Handler là một function của ứng dụng, không phải một chuỗi code.
setTimeout(() => {
  refreshStatus();
}, 1000);
```

Nếu ứng dụng muốn cho người dùng chọn tác vụ:

```javascript
const ACTIONS = new Map([
  ["refresh", () => refreshStatus()],
  ["preview", () => previewCurrentDocument()]
]);

function runAllowedAction(action) {
  if (!ACTIONS.has(action)) throw new Error("Action không hỗ trợ");
  ACTIONS.get(action)();
}
```

`ACTIONS` là allowlist do developer kiểm soát. Một chuỗi `action` không trở thành tên method tùy ý, code fragment hoặc lời gọi `eval`.

**Chặn `<script>` không ngăn JavaScript injection**, vì JS code sinks có ngữ pháp riêng, không cần HTML tag.

## 12. URL sinks: href, src, location và window.open

Một URL thường xuất hiện trong DOM:

```javascript
link.href = rawUrl;
image.src = rawUrl;
window.location.href = rawUrl;
window.open(rawUrl, "_blank");
```

Những API này **không giống nhau** về hậu quả, nhưng đều cần xem xét đích và scheme. Ví dụ một link `href` có thể mang `javascript:`, trong khi `img.src` có quy tắc riêng về URL và xử lý nội dung. Một URL HTTPS ngoài ý định có thể dẫn đến **open redirect, phishing, rò dữ liệu qua request hoặc SSRF phía server** nếu được chuyển tiếp sang backend.

**HTML attribute escaping không thay thế URL validation.**

### Link nội bộ: chỉ chấp nhận same-origin HTTP(S)

```javascript
function setInternalLink(anchor, rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new Error("URL không hợp lệ");
  }

  const parsed = new URL(rawUrl, window.location.origin);

  if (!["http:", "https:"].includes(parsed.protocol)) {
    throw new Error("Scheme không được phép");
  }
  if (parsed.origin !== window.location.origin) {
    throw new Error("Chỉ cho phép URL nội bộ");
  }

  anchor.href = parsed.href;
  anchor.textContent = "Xem chi tiết";
}
```

Khi mục đích chỉ là điều hướng trong ứng dụng, có thể an toàn hơn nếu nhận **resource ID** rồi dùng route builder thay vì nhận raw URL.

### Link ngoài: allowlist mục đích

```javascript
const ALLOWED_HOSTS = new Set([
  "docs.example.test",
  "help.example.test"
]);

function setApprovedExternalLink(anchor, rawUrl) {
  const u = new URL(rawUrl);

  if (
    u.protocol !== "https:" ||
    !ALLOWED_HOSTS.has(u.hostname) ||
    u.username !== "" ||
    u.password !== ""
  ) {
    throw new Error("Liên kết ngoài không được hỗ trợ");
  }

  anchor.href = u.href;
  anchor.target = "_blank";
  anchor.rel = "noopener noreferrer";
}
```

Đây là **minh họa allowlist host**. Production cần xét port, redirect, IDN/punycode, URL normalization và domain cụ thể. Nếu client chọn một endpoint để **server** gọi, đó còn là bề mặt **SSRF** và phải kiểm soát cả DNS, egress, redirect phía backend.

## 13. URL string có thể bị chuẩn hóa hoặc decode nhiều lần

Input qua URL có thể chứa percent encoding, Unicode hoặc các dạng biểu diễn mà browser/URL parser chuẩn hóa.

Anti-pattern:

```javascript
// KHÔNG NÊN: so sánh prefix trước khi parse URL đầy đủ.
if (rawUrl.startsWith("https://docs.example.test")) {
  anchor.href = rawUrl;
}
```

Chuỗi có prefix hợp lệ chưa chứng minh host, scheme, username, port và path được giải thích như mong đợi.

Hướng đúng:

1. Parse bằng `new URL` với base phù hợp.
2. Kiểm tra **các trường đã parse** như `protocol`, `origin`, `hostname`.
3. Canonicalize theo URL API, tránh tự split theo `:`, `@` hoặc dấu `/`.
4. Kiểm tra scheme và đích theo **chức năng cụ thể**, không có allowlist chung cho mọi URL.
5. Không decode rồi đưa giá trị đã decode vào một parser khác mà không kiểm tra lại ngữ nghĩa.
6. Với link mở tab mới, xác định chính sách `target`/`rel` và quyền điều hướng.

Không tự viết regex đầy đủ để parse URL. Khả năng browser xử lý những scheme hoặc ký tự đặc biệt còn phụ thuộc API đích.

## 14. Safe DOM construction: thay vì xây HTML bằng string

Ví dụ cần render danh sách tên từ JSON API:

```json
{
  "users": [
    {"id": "u-1", "displayName": "Lan <Quản trị>"},
    {"id": "u-2", "displayName": "Minh & An"}
  ]
}
```

Không nên nối string rồi đưa vào `innerHTML`:

```javascript
// KHÔNG AN TOÀN nếu displayName có markup.
list.innerHTML = users
  .map((u) => "<li>" + u.displayName + "</li>")
  .join("");
```

Dùng DOM APIs:

```javascript
function renderUsers(list, users) {
  if (!Array.isArray(users) || users.length > 100) {
    throw new Error("Danh sách không hợp lệ");
  }

  const fragment = document.createDocumentFragment();

  for (const u of users) {
    if (
      !u ||
      typeof u.id !== "string" ||
      typeof u.displayName !== "string" ||
      u.displayName.length > 120
    ) {
      throw new Error("Dữ liệu người dùng không hợp lệ");
    }

    const li = document.createElement("li");
    li.dataset.userId = u.id; // Chỉ lưu text; không dùng để quyết định quyền.
    li.textContent = u.displayName;
    fragment.append(li);
  }

  list.replaceChildren(fragment);
}
```

**Cần nhớ:** `dataset` lưu string, không thực thi mã khi gán. Nhưng nếu một phần code khác lấy `dataset` rồi đưa vào `innerHTML`, `eval` hoặc một URL sink không kiểm soát, rủi ro lại xuất hiện ở sink sau. Đó là **second-order DOM injection**.

### Text node và child APIs

Các API phù hợp để tạo UI data-only:

```javascript
const title = document.createElement("h2");
title.append(document.createTextNode(userTitle));

const wrapper = document.createElement("section");
wrapper.append(title);

document.querySelector("#main").replaceChildren(wrapper);
```

Tên tag ở đây đều là hằng số của ứng dụng. Nếu client được chọn tag name/namespace hoặc attribute name, phải định nghĩa allowlist riêng theo chính sách UI.

## 15. textContent, innerText, value và nodeValue

Các API ghi dữ liệu text có tính chất khác nhau:

| API | Mục đích | Ghi chú |
| --- | --- | --- |
| `element.textContent` | Đặt toàn bộ nội dung thành text | Ưu tiên cho hiển thị dữ liệu |
| `document.createTextNode(text)` | Tạo node text | Phù hợp khi dựng DOM bằng API |
| `textNode.nodeValue` | Ghi nội dung text node | Không parse HTML |
| `input.value` | Đặt giá trị control | Dùng cho input/textarea |
| `element.innerText` | Text chịu ảnh hưởng layout/hiển thị | Thường không cần nếu chỉ đặt text |
| `element.innerHTML` | Phân tích HTML string | Không an toàn cho raw untrusted text |

**`innerText` thường không mang rủi ro parse HTML giống `innerHTML`**, nhưng có hành vi liên quan layout/rendering khác; `textContent` thường rõ ý định hơn khi chỉ gán text.

Ví dụ:

```javascript
const input = document.querySelector("#searchBox");
input.value = searchTerm;

const label = document.querySelector("#searchLabel");
label.textContent = searchTerm;
```

**Không dùng text API để che lỗi authorization**: text hiển thị vẫn có thể là dữ liệu ngoài quyền nếu API trả sai. Text sink bảo vệ cú pháp DOM, không bảo vệ nguồn dữ liệu được phép đọc.

## 16. setAttribute và DOM properties: quyết định bằng thuộc tính cụ thể

`setAttribute` không thể được gọi là "an toàn" hay "nguy hiểm" chung cho mọi attribute:

```javascript
el.setAttribute("title", userText); // Văn bản trong title attribute.
el.setAttribute("onclick", userText); // Rủi ro: event handler source.
a.setAttribute("href", userText); // URL cần chính sách scheme/đích.
iframe.setAttribute("srcdoc", userText); // HTML source.
```

Vì vậy, đừng viết wrapper kiểu `safeSetAttribute(name, value)` nhận mọi tên từ client rồi chỉ escape chuỗi value.

**Chính sách theo từng thuộc tính:**

- `title`, `aria-label`: text với giới hạn độ dài; tên attribute là hằng số.
- `href`, `src`, `action`: URL parser + allowlist phù hợp từng đích.
- `on...`: không gán từ input; dùng `addEventListener`.
- `srcdoc`: HTML document source, cần kiểm soát template/sanitization/isolation.
- `style`: chỉ áp dụng property/giá trị được duyệt, không nhận CSS string tùy ý.
- `data-*`: lưu string có kiểm soát; không xem nó là nguồn đáng tin cho sink sau.

**Một URL property có thể được browser canonicalize khác một chuỗi gốc.** Khi kiểm tra URL, hãy dùng URL parser trước rồi gán giá trị đã được chấp thuận, tránh "kiểm tra một chuỗi, gán một chuỗi khác".

## 17. CSS, style và các sink không trực tiếp chạy JavaScript

Một ứng dụng có thể muốn đổi màu hoặc kích thước theo dữ liệu:

```javascript
// KHÔNG NÊN nhận nguyên CSS declaration từ client.
el.setAttribute("style", cssFromRequest);
```

CSS không giống JavaScript code, nhưng có thể gây vấn đề về giao diện, clickjacking ở cấp component, tải tài nguyên ngoài, gây lộ dữ liệu theo bối cảnh hoặc ảnh hưởng khả năng tương tác.

Với chức năng chọn màu:

```javascript
const COLOR_BY_LEVEL = new Map([
  ["info", "#2563eb"],
  ["warning", "#d97706"],
  ["danger", "#b91c1c"]
]);

function setLabelLevel(el, level) {
  const color = COLOR_BY_LEVEL.get(level);
  if (!color) throw new Error("Level không hợp lệ");
  el.style.color = color;
}
```

Hoặc ưu tiên class cố định:

```javascript
const CLASS_BY_LEVEL = {
  info: "notice-info",
  warning: "notice-warning",
  danger: "notice-danger"
};

function setNoticeClass(el, level) {
  if (!Object.prototype.hasOwnProperty.call(CLASS_BY_LEVEL, level)) {
    throw new Error("Level không hợp lệ");
  }
  el.className = CLASS_BY_LEVEL[level];
}
```

Không nên suy rằng `element.style` tự động xác thực mọi giá trị CSS theo policy của ứng dụng. Nếu client có thể nhập URL CSS, custom properties hoặc giá trị phức tạp, cần chính sách theo property. Với mục đích đổi theme, **enum/class map** thường đơn giản và dễ kiểm thử hơn.

## 18. HTML-rich text: khi thật sự cần markup

Một sản phẩm có thể cho người dùng viết bài, bình luận có định dạng hoặc email marketing. Khi yêu cầu là **rich HTML**, `textContent` sẽ hiển thị nguyên tag và có thể không đáp ứng nghiệp vụ.

Lúc này cần **HTML sanitizer chuyên dụng** với cấu hình rõ:

- Những tag được phép như đoạn văn, nhấn mạnh, danh sách, liên kết.
- Những thuộc tính nào được phép theo từng tag.
- Chính sách `href`/`src`, scheme/đích và nội dung URL.
- Không cho event-handler attributes.
- Không cho script, iframe, form hoặc nội dung nhúng ngoài chính sách.
- Cân nhắc SVG/MathML và các namespace không cần thiết.
- Giới hạn độ dài, độ sâu, số node và kích thước media.
- Có chính sách cho nội dung bị loại bỏ và thông báo cho người dùng.

**Sanitizer không phải HTML encoder đơn thuần.** Nó parse và loại bỏ/điều chỉnh markup theo policy, trong khi encoder biến ký tự có nghĩa đặc biệt thành text an toàn ở vị trí output.

Ví dụ dữ liệu cần render:

```html
<p>Xin chào <strong>mọi người</strong>!</p>
```

Nếu chỉ cần text, vẫn dùng `textContent`. Nếu yêu cầu đúng là cho phép `p` và `strong`, dùng sanitizer chuyên dụng rồi mới tới HTML sink.


## 19. DOMPurify: sanitize HTML khi không thể tránh HTML sink

**DOMPurify** là thư viện HTML sanitization được dùng rộng rãi trong các ứng dụng web. Khi thật sự cần nhận **HTML fragment** từ người dùng, có thể dùng sanitizer với chính sách tag/attribute hẹp.

Ví dụ minh họa trong môi trường **trình duyệt**:

```javascript
import DOMPurify from "dompurify";

const TAGS = ["p", "br", "strong", "em", "ul", "ol", "li", "a"];
const ATTRS = ["href", "title"];

function renderApprovedRichText(target, untrustedHtml) {
  if (typeof untrustedHtml !== "string" ||
      untrustedHtml.length > 20_000) {
    throw new Error("Nội dung không hợp lệ");
  }

  const fragment = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: TAGS,
    ALLOWED_ATTR: ATTRS,
    RETURN_DOM_FRAGMENT: true
  });

  // Fragment do sanitizer tạo; không ghép raw HTML sau bước sanitize.
  target.replaceChildren(fragment);
}
```

Ở đây **mẫu an toàn hơn** là để sanitizer xuất **DocumentFragment** rồi sử dụng DOM API thay vì đưa raw source vào `innerHTML`. Cấu hình chỉ cho phép một tập nhỏ tag/attribute phù hợp với bài viết.

Điều cần nhớ:

- Dùng **phiên bản DOMPurify được cập nhật**, kiểm tra release/security advisory theo chu kỳ.
- Đặt policy tags/attributes theo nghiệp vụ; không bật các namespace hoặc tag không cần.
- Nếu URL có yêu cầu chỉ cho same-origin/trusted host, cần **URL policy bổ sung**; sanitizer mặc định không biết mọi yêu cầu business.
- Không đưa nội dung đã sanitize qua một formatter/plugin sau đó **thêm raw markup**; thao tác sau có thể phá bất biến an toàn.
- Không dùng một bản sanitizer tự viết bằng vài regex để thay thế HTML parser thực.
- Khi chạy sanitizer ở **server-side JavaScript**, phải dùng DOM implementation được duy trì và kiểm tra khả năng tương thích/bảo mật; không suy rằng cấu hình browser tự dùng được trên server.
- Không tự đánh dấu raw input là `safe` hoặc `TrustedHTML` chỉ để vượt qua chặn sink.

### URL policy trên fragment đã sanitize

Ví dụ nếu liên kết rich text **chỉ được trỏ tới hai host**:

```javascript
const APPROVED_LINK_HOSTS = new Set([
  "docs.example.test",
  "help.example.test"
]);

function restrictRichTextLinks(fragment) {
  for (const link of fragment.querySelectorAll("a[href]")) {
    try {
      const raw = link.getAttribute("href");
      const url = new URL(raw, window.location.origin);
      const approved =
        url.protocol === "https:" &&
        APPROVED_LINK_HOSTS.has(url.hostname) &&
        url.username === "" &&
        url.password === "";

      if (!approved) {
        link.removeAttribute("href");
      } else {
        link.setAttribute("href", url.href);
        link.setAttribute("rel", "noopener noreferrer");
      }
    } catch {
      link.removeAttribute("href");
    }
  }
  return fragment;
}
```

Hàm này phải được gọi **trước khi insert fragment vào DOM**; nó không thay phần sanitize tag/attribute. Việc chấp nhận URL tương đối hay fragment-only phải được thiết kế rõ nếu nghiệp vụ cần, thay vì âm thầm cho phép tất cả.

## 20. Không sửa raw HTML sau khi đã sanitize

Một anti-pattern:

```javascript
const safeMarkup = DOMPurify.sanitize(untrustedHtml);

// KHÔNG NÊN: lại nối input chưa được kiểm soát vào chuỗi HTML.
target.innerHTML = safeMarkup + "<p>" + untrustedFooter + "</p>";
```

Bước đầu có thể làm sạch `untrustedHtml`, nhưng đoạn sau lại đưa `untrustedFooter` vào cú pháp HTML.

Thay vào đó:

```javascript
const cleanFragment = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "br"],
  RETURN_DOM_FRAGMENT: true
});

const footer = document.createElement("p");
footer.textContent = untrustedFooter;

target.replaceChildren(cleanFragment, footer);
```

**Quy tắc:** Phân loại từng dòng dữ liệu theo trust boundary, và **không hạ cấp từ safe text sink về HTML parser sink** ở bước sau.

Một biến tên `sanitized` hoặc `safeHtml` **không phải bằng chứng** nội dung đã được sanitize. Phải biết ai tạo ra giá trị, sanitizer nào, phiên bản nào, policy nào và có bước chuyển đổi sau sanitize hay không.

## 21. Trusted Types: kiểm soát việc đưa string vào injection sinks

**Trusted Types** là cơ chế được các trình duyệt hỗ trợ phù hợp cung cấp để giảm việc vô ý truyền **plain string** vào một số DOM injection sinks. Khi chính sách `require-trusted-types-for` có hiệu lực, một số sink yêu cầu giá trị thuộc loại tin cậy như `TrustedHTML` thay cho string tùy ý.

**Trusted Types không tự sanitize HTML**. Chính **policy** tạo TrustedHTML mới phải bảo đảm input được xử lý đúng.

Ví dụ khái niệm:

```javascript
import DOMPurify from "dompurify";

const htmlPolicy = window.trustedTypes?.createPolicy(
  "app-sanitized-html",
  {
    createHTML: (input) => DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "br", "ul", "li"],
      ALLOWED_ATTR: [],
      RETURN_TRUSTED_TYPE: false
    })
  }
);

function renderRichTextWithTrustedTypes(target, html) {
  if (typeof html !== "string" || html.length > 20_000) {
    throw new Error("Nội dung không hợp lệ");
  }

  if (!htmlPolicy) {
    // Ví dụ này chọn fail closed nếu feature không khả dụng.
    // Production có thể dùng phương án DOM fragment đã sanitize
    // được thiết kế riêng cho trình duyệt không hỗ trợ Trusted Types.
    throw new Error("Trình duyệt không hỗ trợ Trusted Types");
  }

  target.innerHTML = htmlPolicy.createHTML(html);
}
```

**Điểm tinh tế:** Trong callback `createHTML`, DOMPurify được yêu cầu trả **string** với `RETURN_TRUSTED_TYPE: false`. Chính Trusted Types policy wrapper sẽ tạo `TrustedHTML`. Nếu dùng `RETURN_TRUSTED_TYPE: true` ở một API khác, cách tích hợp có thể khác; cần kiểm tra thư viện/phiên bản thay vì kết hợp cờ tùy tiện.

### Quy tắc quản lý policy

1. Đặt tên policy cụ thể, ví dụ `app-sanitized-html`.
2. Không viết policy kiểu `createHTML: (x) => x` cho dữ liệu ngoài không tin cậy.
3. Chỉ tạo policy ở module được review, không mở API cho mọi component tùy ý gọi.
4. Dùng sanitizer cập nhật và cấu hình allowlist.
5. Kiểm soát policy name qua CSP ở trình duyệt hỗ trợ.
6. Không thêm **default policy** permissive chỉ để “tắt lỗi” khi migrate.
7. Theo dõi violations trong chế độ report-only trước khi enforce.
8. Test browser hỗ trợ và không hỗ trợ tính năng theo compatibility matrix.

**Trusted Types là defense-in-depth.** Nó không thay thế authorization, output encoding ở mọi context, URL policy, sanitizer hoặc việc tránh HTML sinks khi chỉ cần text.

## 22. CSP: lớp giảm hậu quả, không thay sửa source → sink

**Content Security Policy (CSP)** giúp trình duyệt hạn chế một số nguồn script, tài nguyên và hành vi. Một chính sách được cấu hình tốt có thể giảm khả năng thực thi script được chèn và hỗ trợ Trusted Types.

Ví dụ **minh họa dạng header**, không phải cấu hình áp dụng nguyên văn cho mọi ứng dụng:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REPLACE_PER_RESPONSE'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-sanitized-html
```

Trong triển khai thật:

- Nonce phải là **giá trị ngẫu nhiên khó đoán, tạo mới cho mỗi response**, gắn đúng vào script được phê duyệt; không dùng chuỗi `REPLACE_PER_RESPONSE`.
- `script-src` không nên cho phép `unsafe-inline` một cách tùy tiện.
- Phải điều chỉnh các directive khác (`connect-src`, `img-src`, `frame-src`, `form-action`...) theo nhu cầu thực.
- Việc hỗ trợ `require-trusted-types-for` và các directive liên quan **không đồng đều giữa các trình duyệt**.
- CSP có thể có **Report-Only** để quan sát vi phạm mà chưa chặn.
- Test cả code trong ứng dụng và thư viện bên thứ ba trước khi enforce.

**CSP không làm một đoạn `innerHTML = userData` trở thành API an toàn.** Nó có thể làm giảm một số đường thực thi, nhưng lỗi nguồn dữ liệu đi vào HTML parser vẫn tồn tại. Hướng ưu tiên vẫn là **thay sink bằng text API hoặc sanitize HTML khi thực sự cần**.

### Một chuỗi nhiều lớp bảo vệ

```mermaid
flowchart LR
    A[Untrusted data] --> B{Cần markup?}
    B -->|Không| C[textContent / DOM nodes]
    B -->|Có| D[Sanitizer + allowlist]
    D --> E[Trusted Types policy nếu hỗ trợ]
    E --> F[HTML sink kiểm soát]
    G[CSP + permission + monitoring] --> F
```

Bắt đầu từ lựa chọn **không sử dụng HTML parser** sẽ làm nhu cầu phụ thuộc các cơ chế phức tạp nhỏ hơn rất nhiều.

## 23. postMessage: kiểm tra nguồn, schema và sink

`window.addEventListener("message", ...)` nhận message từ các window/frame khác. Event data không tự đáng tin chỉ vì có mặt trong một object JavaScript.

Anti-pattern:

```javascript
window.addEventListener("message", (event) => {
  document.querySelector("#notice").innerHTML = event.data.text;
});
```

Mẫu tốt hơn nếu message chỉ để hiển thị text:

```javascript
const TRUSTED_ORIGIN = "https://widgets.example.test";
const frame = document.querySelector("#trustedFrame");
const notice = document.querySelector("#notice");

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) return;
  if (event.source !== frame.contentWindow) return;

  const message = event.data;
  if (
    !message ||
    typeof message !== "object" ||
    Array.isArray(message) ||
    message.type !== "notice" ||
    typeof message.text !== "string" ||
    message.text.length > 500
  ) {
    return;
  }

  notice.textContent = message.text;
});
```

- `event.origin` phải so sánh với **origin chính xác**; đừng kiểm tra bằng `includes` hoặc `endsWith` trên domain không kiểm soát.
- `event.source` bổ sung kiểm tra expected window trong trường hợp phù hợp.
- Payload phải theo schema (type, length, fields).
- **Origin/source check không thay sink safety**: ngay cả bên gửi được phép cũng có thể chuyển text do người dùng nhập.
- Khi **gửi** message nhạy cảm, sử dụng `targetOrigin` cụ thể thay vì `"*"` nếu biết đích.

Nếu message thật sự yêu cầu mở link hoặc làm một hành động, cần **operation allowlist và authorization**, không nhận raw HTML, JavaScript source hoặc method name tùy ý.

## 24. URL fragment, query, pathname, referrer và history state

Các source frontend thường gặp:

```javascript
window.location.hash
window.location.search
window.location.pathname
document.referrer
window.history.state
new URLSearchParams(window.location.search)
```

Không nên tin chúng chỉ vì là các API của browser. URL có thể được tạo hoặc thay đổi bởi người truy cập, redirect hoặc các ngữ cảnh có thể điều khiển URL.

Ví dụ một route đơn giản:

```javascript
const params = new URLSearchParams(window.location.search);
const tab = params.get("tab") ?? "overview";

const ALLOWED_TABS = new Set(["overview", "activity", "settings"]);

if (!ALLOWED_TABS.has(tab)) {
  throw new Error("Tab không được hỗ trợ");
}

document.querySelector("#selectedTab").textContent = tab;
```

Ở đây, `tab` là enum cho UI, **không phải template path, dynamic import path hoặc tên function**. Nếu dùng tab để quyết định module/component, cần map sang các handler/component cố định.

### Không tự ghép URL thành HTML anchor

```javascript
// KHÔNG AN TOÀN:
container.innerHTML = '<a href="' + rawUrl + '">Mở</a>';
```

Thay bằng:

```javascript
const anchor = document.createElement("a");
setInternalLink(anchor, rawUrl);
anchor.textContent = "Mở";
container.replaceChildren(anchor);
```

`setInternalLink` là hàm đã định nghĩa ở mục 12. Một dữ liệu chỉ được URL-encoded **không có nghĩa** nó đã an toàn để nội suy vào HTML attribute.

## 25. localStorage, sessionStorage và dữ liệu nhận qua API

Các nguồn dữ liệu có thể bị thao túng trước khi đến sink:

- `localStorage` / `sessionStorage`.
- IndexedDB hoặc cache dữ liệu.
- Fetch JSON từ API đối tác hoặc CMS.
- WebSocket/SSE messages.
- Browser extension hoặc script của bên thứ ba.
- Dữ liệu trong `data-*` attribute hoặc hidden input.
- Dữ liệu đã qua một lần render hoặc deserialize.

```javascript
const storedNote = localStorage.getItem("note") ?? "";

// Vẫn phải xử lý như text:
document.querySelector("#savedNote").textContent = storedNote;
```

Local storage không tự bảo đảm provenance hoặc tính toàn vẹn. Trong threat model ứng dụng web, script chạy cùng origin có thể đọc/ghi nhiều phần của client storage; một lỗi XSS ở nơi khác có thể biến storage thành kênh lưu payload cho lần dùng sau.

**Không đưa secret cần bảo vệ khỏi script vào localStorage chỉ để tiện frontend.** Việc quyết định storage cho token/session đòi hỏi threat model riêng (cookie flags, CSRF, XSS, thời hạn và quyền).

### API trả JSON vẫn có thể dẫn đến DOM XSS

```javascript
const response = await fetch("/api/profile");
const json = await response.json();

// KHÔNG AN TOÀN dù server trả Content-Type application/json.
profileCard.innerHTML = json.bio;
```

`response.json()` chỉ chuyển JSON thành object. Sink mới quyết định liệu `json.bio` bị dùng như HTML hay chỉ text.

## 26. DOM clobbering: markup cũng có thể thay đổi cách code tra object

**DOM clobbering** là nhóm vấn đề khi HTML markup có khả năng ảnh hưởng những lookup theo tên/id hoặc những property mà ứng dụng tưởng thuộc JavaScript/global object.

Ví dụ code dễ mơ hồ:

```javascript
// Không nên dựa vào global named properties từ DOM.
const config = window.appConfig || {};
```

Trong những ngữ cảnh có DOM named access, phần tử với tên hoặc id nhất định có thể ảnh hưởng lookup; mức độ phụ thuộc browser và logic ứng dụng. Nếu markup không tin cậy được chèn vào DOM, rủi ro này có thể xuất hiện ngay cả khi không có chuỗi JavaScript trực tiếp.

Phòng vệ:

1. Không để dữ liệu người dùng tạo tag/attribute `id` hoặc `name` tùy ý khi không cần.
2. Không dựa vào `window.someName` để lấy biến cấu hình ứng dụng.
3. Dùng module-scoped constants và object được khởi tạo tường minh.
4. Khi cần tìm element, dùng `document.getElementById` hoặc selector cụ thể và kiểm tra vị trí/phần tử mong đợi.
5. Với rich HTML, sanitize các thuộc tính và cấu trúc làm thay đổi tên/đường dẫn lookup theo policy.
6. Test với DOM chứa duplicate ID, named elements và phần tử chèn tại các vị trí bất thường.

**DOM clobbering và DOM XSS liên quan nhưng không đồng nhất.** Nó có thể làm sai biến điều khiển, dẫn tới URL/HTML sink hoặc logic ngoài ý định; cần truy theo sink sau cùng.

## 27. Mutation XSS và việc parse–serialize–parse lại

**Mutation XSS (mXSS)** là nhóm tình huống khi trình duyệt/sanitizer/parser biến đổi markup qua quá trình parse, serialize hoặc DOM mutation và làm xuất hiện cấu trúc nguy hiểm theo cách kiểm tra chuỗi ban đầu không lường được.

Không thể giải quyết đáng tin bằng:

```javascript
// Không đủ: regex kiểm tra chuỗi markup.
const safe = input.replace(/<script.*?>/gi, "");
target.innerHTML = safe;
```

Những nguyên tắc phòng vệ:

- Dùng sanitizer được duy trì, hiểu HTML parser và namespace.
- Không tự viết sanitizer HTML bằng regex.
- Chỉ cho phép những tag/attribute cần thiết.
- Hạn chế SVG/MathML/foreign content khi tính năng không yêu cầu.
- Không serialize rồi parse lại qua một engine khác mà không xét policy.
- Không thêm raw HTML hoặc mutate attribute nguy hiểm sau sanitize.
- Test trên các trình duyệt mục tiêu, đặc biệt khi có editor rich text, Markdown → HTML và SVG.
- Theo dõi thay đổi thư viện, browser và các bản sửa bảo mật.

**Sanitization là một bước xử lý cấu trúc có ngữ nghĩa**, không chỉ là xóa một chuỗi `<script>` khỏi input.

## 28. DOM sinks trong các framework frontend

Các framework thường cung cấp text interpolation an toàn theo mặc định **và** một escape hatch để chèn HTML thô.

### React

```jsx
// Thường render như text, React xử lý encoding phù hợp:
function Note({ note }) {
  return <p>{note}</p>;
}

// Nguy hiểm nếu note là raw untrusted HTML:
function RichNote({ note }) {
  return <div dangerouslySetInnerHTML={{ __html: note }} />;
}
```

Khi business cần rich text, hãy sanitize theo policy phù hợp trước khi sử dụng `dangerouslySetInnerHTML`; vẫn cần authorization, URL policy và CSP. Tránh phân phối raw HTML giữa nhiều component để mỗi nơi tự quyết định "safe".

### Vue

```vue
<template>
  <!-- Nội suy như text -->
  <p>{{ note }}</p>

  <!-- Chèn HTML; phải kiểm soát/sanitize nguồn -->
  <div v-html="note"></div>
</template>
```

Directive `v-html` không nên được dùng để hiển thị thông thường. Nếu một component nhận raw HTML từ API/CMS, phải kiểm soát nó tại một boundary rõ ràng.

### Angular

```html
<p>{{ note }}</p>
<div [innerHTML]="richText"></div>
```

Angular có **contextual sanitization** cho một số binding như `[innerHTML]`, vì vậy không nên nói mọi `[innerHTML]` đều tương đương raw DOM `innerHTML`. Tuy nhiên vẫn phải review đường dữ liệu, URL/resource contexts và đặc biệt các API **`bypassSecurityTrust...`**: sử dụng bypass với dữ liệu không tin cậy có thể vô hiệu hóa ranh giới mà framework tạo ra.

### Svelte

```svelte
<p>{note}</p>
<div>{@html richText}</div>
```

Directive `{@html ...}` dành cho HTML thô; không dùng với nguồn không tin cậy chưa được xử lý. Giá trị string trong text interpolation thông thường có cơ chế escaping của framework.

### Điểm chung

| Framework | Cách hiển thị text thông thường | Escape hatch cần review |
| --- | --- | --- |
| React | `{value}` | `dangerouslySetInnerHTML` |
| Vue | `{{ value }}` / `v-text` | `v-html` |
| Angular | `{{ value }}` | `[innerHTML]`, đặc biệt `bypassSecurityTrustHtml` |
| Svelte | `{value}` | `{@html value}` |
| DOM thuần | `textContent` | `innerHTML`, `outerHTML`, HTML parsers |

**Framework escape theo context được thiết kế, không có nghĩa bất kỳ chuỗi nào đặt vào URL/style/event hoặc raw template source cũng an toàn.** Luôn kiểm tra API/ngữ nghĩa cụ thể.

## 29. SSR, hydration và nội dung render lại ở client

Một ứng dụng có thể render dữ liệu an toàn ở server, nhưng **client hydration/DOM updates** lại dùng HTML sink không an toàn.

Ví dụ:

```text
Server: escape comment thành HTML text
     ↓
Browser: nhận và hiển thị an toàn
     ↓
Client script: đọc comment từ dataset/API
     ↓
Client cập nhật bằng innerHTML
     ↓
Dữ liệu có thể bị parse lại thành HTML
```

Vì vậy, việc server đã HTML-escape một lần không chứng minh mọi cập nhật DOM tiếp theo đều an toàn.

Một số vấn đề khác:

- Framework và thư viện bên ngoài tự dùng raw HTML APIs.
- Markdown renderer chuyển text thành HTML nhưng không sanitize output phù hợp.
- Partial update, toast, modal, tooltip hoặc rich-text editor có sink riêng.
- Content preview được render bằng engine khác với trang chính.
- Dữ liệu có thể đi qua `template`/DOMParser rồi được insert lại.

**Phải truy theo luồng dữ liệu đến sink cuối cùng**, kể cả khi dữ liệu đã qua nhiều phép biến đổi hoặc tầng render.

## 30. CSP và Trusted Types khi triển khai trên ứng dụng hiện hữu

Một tổ chức muốn giảm DOM XSS trên ứng dụng cũ thường không thể bật CSP/Trusted Types nghiêm ngặt trong một bước duy nhất.

Quy trình thực tế:

1. **Kiểm kê sinks**: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, string timers, dynamic script, framework raw HTML.
2. **Phân loại nhu cầu**: text hay rich HTML; có cần navigation/URL động không.
3. **Sửa text sinks trước**: thay bằng `textContent`, tạo node DOM hoặc framework text binding.
4. **Tập trung HTML sinks không thể tránh** qua sanitizer được review, một policy duy nhất hoặc số policy nhỏ.
5. **Bật CSP Report-Only** để quan sát việc sử dụng scripts/sinks, kiểm tra môi trường và thư viện.
6. **Áp dụng Trusted Types** nơi browser hỗ trợ, giới hạn tên policy và xử lý violations.
7. **Enforce dần** sau khi hồi quy chức năng; tránh default policy permissive làm mất tác dụng.
8. **Bảo vệ URL, event và script sinks riêng**, không chỉ tập trung vào `innerHTML`.
9. **Gắn test vào CI**, kiểm tra sau mỗi nâng framework/editor/sanitizer.
10. **Giữ server authorization** làm ranh giới dữ liệu và hành động thực, không dựa vào browser.

Một policy khiến UI "hết báo lỗi" bằng cách cho phép mọi string đi qua không đạt mục tiêu bảo mật. **Sửa chỗ phát sinh sink là ưu tiên trước, cơ chế cưỡng chế là lớp bổ sung.**

## 31. Đường đi từ DOM XSS đến tác động thực tế

DOM XSS thường được mô tả là “chèn một đoạn mã vào trang”. Tác động trong ứng dụng thật có thể lớn hơn hoặc nhỏ hơn tùy:

- Script có thể chạy trong origin nào, CSP nào?
- Người dùng đang đăng nhập và có quyền hành động gì?
- Trang có thể đọc thông tin nhạy cảm/DOM/API responses nào?
- Có các API cùng origin cho phép ghi dữ liệu, thực hiện giao dịch hoặc đổi cài đặt không?
- Có token hoặc dữ liệu phiên được lưu ở nơi script có thể truy cập không?
- Các request thay đổi state có thêm server-side authorization, CSRF và xác nhận thích hợp không?
- Có boundary giữa widget/iframe/origin hay không?

**Không suy rằng một payload hiển thị HTML là đã chiếm tài khoản hoặc có RCE phía server.** Cần phân biệt **HTML injection**, **DOM XSS thực sự có script execution** và **hậu quả nghiệp vụ** theo bằng chứng.

Để giảm thiệt hại, ngoài sink safety còn cần:

- Quyền tối thiểu của user và API.
- Cookie flags/CSRF phù hợp và tránh lưu secrets lộ cho script không cần thiết.
- Kiểm tra quyền từng hành động ở backend.
- CSP/Trusted Types và giám sát.
- Origin isolation cho nội dung không tin cậy nâng cao.

## 32. Kiểm thử unit: text sink không tạo element mới

Một unit test có thể dựng DOM fixture rồi xác nhận dữ liệu dạng markup vẫn là text. Ví dụ với môi trường DOM trong test:

```javascript
import { describe, it, expect } from "vitest";

function setMessage(element, message) {
  element.textContent = message;
}

describe("DOM text sink", () => {
  it("giữ nguyên markup do người dùng nhập dưới dạng text", () => {
    const box = document.createElement("div");
    const userText = "<strong>Xin chào</strong>";

    setMessage(box, userText);

    expect(box.textContent).toBe(userText);
    expect(box.querySelector("strong")).toBeNull();
  });

  it("không tạo element img từ text giống HTML", () => {
    const box = document.createElement("div");
    const userText = '<img src="x" alt="marker">';

    setMessage(box, userText);

    expect(box.querySelector("img")).toBeNull();
    expect(box.textContent).toBe(userText);
  });
});
```

Các test chứng minh **text không bị parse thành HTML** trong helper được thử. Chúng không chứng minh toàn bộ ứng dụng không còn sink khác.

### Kiểm thử sanitization

```javascript
import DOMPurify from "dompurify";

function sanitizeRichText(html) {
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS: ["p", "strong", "em", "a"],
    ALLOWED_ATTR: ["href", "title"],
    RETURN_DOM_FRAGMENT: true
  });
}

it("loại bỏ event attribute khỏi rich text", () => {
  const fragment = sanitizeRichText(
    '<p onclick="alert(1)">Ghi chú</p>'
  );

  const p = fragment.querySelector("p");
  expect(p).not.toBeNull();
  expect(p.hasAttribute("onclick")).toBe(false);
  expect(p.textContent).toBe("Ghi chú");
});
```

Các ví dụ này cần runner có DOM environment tương thích; cấu hình Vitest có thể dùng jsdom/happy-dom, nhưng không nên dựa vào DOM giả lập để kết luận script execution, CSP hoặc Trusted Types hoạt động giống browser.

## 33. Kiểm thử integration với Playwright và browser thật

Đối với DOM XSS, integration test bằng browser thật thường mang lại bằng chứng tốt hơn về sink, event và CSP enforcement.

Ví dụ Playwright kiểm tra UI hiển thị input như text:

```javascript
import { test, expect } from "@playwright/test";

test("query message hiển thị như text, không tạo HTML tag", async ({ page }) => {
  const value = "<strong>Test marker</strong>";

  await page.goto(
    "/messages?note=" + encodeURIComponent(value)
  );

  await expect(page.locator("#message")).toHaveText(value);
  await expect(page.locator("#message strong")).toHaveCount(0);
});
```

Đây là **test minh họa**, giả định ứng dụng có route `/messages` dùng `textContent` và test server đã được cấu hình. Không cần chạy payload phá hoại để chứng minh data không trở thành HTML.

### Test lỗi với sanitizer

Có thể đưa một đoạn HTML kiểm thử chứa event attribute vào môi trường test, xác minh attribute nguy hiểm bị loại bỏ **sau sanitize và trước khi insert**. Test không chỉ so sánh string nếu output có thể được browser normalize.

### Test CSP và Trusted Types

Ở Chromium hoặc trình duyệt hỗ trợ:

- Cấu hình CSP header trong response của môi trường kiểm thử.
- Xác minh việc gán raw string vào sink bị hạn chế bởi Trusted Types khi enforce.
- Xác minh policy được phê duyệt tạo `TrustedHTML` đúng cách.
- Xác minh không có default policy permissive mở lại raw HTML.
- Test browser khác theo support matrix và phương án fallback an toàn.
- Theo dõi CSP/Trusted Types violation reports bằng dữ liệu giả.

**Lưu ý:** jsdom không thực thi mọi script/event theo mặc định như browser thật; kết quả “script không chạy” trong jsdom **không phải** bằng chứng DOM sink an toàn.

## 34. Ma trận kiểm thử DOM sinks và dữ liệu không tin cậy

| Tình huống | Sink/nguồn | Kết quả mong đợi |
| --- | --- | --- |
| Chuỗi `<b>hello</b>` ở message | `textContent` | Hiển thị như text, không có node `b` |
| Dữ liệu chứa dấu `<`, `>`, `&` | Text node | Không trở thành tag/attribute |
| Dữ liệu API JSON chứa markup | UI component | Không tự đưa vào `innerHTML` |
| Chuỗi URL fragment có markup | Location source | Không tạo HTML mới |
| Chuỗi từ localStorage | DOM update | Vẫn là dữ liệu |
| Chuỗi từ postMessage origin lạ | Message event | Từ chối |
| postMessage origin đúng, payload sai | Schema | Từ chối |
| postMessage text hợp lệ | `textContent` | Chỉ cập nhật text |
| `href` có protocol ngoài allowlist | Link URL policy | Từ chối trước khi gán |
| URL có host không được phê duyệt | Link policy | Từ chối |
| URL có username/password hoặc redirect phức tạp | URL validation | Xử lý theo policy |
| Event attribute từ input | `setAttribute` | Không được gán |
| Dynamic attribute name | Generic DOM binder | Chỉ tên được phép |
| Raw CSS string từ client | Style API | Từ chối; map class/property |
| Rich HTML có event attribute | Sanitizer | Loại bỏ thuộc tính |
| Rich HTML chứa tag ngoài allowlist | Sanitizer | Loại bỏ tag/markup ngoài policy |
| Rich HTML chứa URL nguy hiểm | Link policy | Không cho navigation ngoài ý định |
| Nội dung đã sanitize nhưng bị nối raw HTML sau | Rendering pipeline | Test phát hiện và chặn |
| Template/fragment parse từ user HTML | DOMParser/template | Không coi là đã sanitize |
| `iframe.srcdoc` từ nguồn ngoài | Embedded document | Template/HTML policy và isolation |
| React raw HTML escape hatch | Component | Chỉ nội dung đã sanitize nếu thật cần |
| Vue `v-html` / Svelte `@html` | Component | Review/sanitize theo chính sách |
| Angular `bypassSecurityTrustHtml` từ input | Trust bypass | Không sử dụng với untrusted value |
| Duplicate IDs và named elements | DOM clobbering | Không thay biến điều khiển |
| CSP Report-Only violations | Browser | Có telemetry/analyse |
| Trusted Types enforcing | Chromium | Plain string bị chặn theo policy |
| SSR output an toàn nhưng client re-render | Hydration/DOM update | Không parse lại raw HTML |
| Data của tenant khác | API/DOM | Backend không cung cấp ngoài quyền |
| Dữ liệu rất dài | UI/render | Limit về kích thước/tài nguyên |
| Nâng sanitizer/framework/browser | Regression | Không mở sink ngoài ý định |

Dùng **dữ liệu giả, hệ thống kiểm thử được cấp quyền** và không cần tấn công người dùng thật để xác nhận những bất biến này.

## 35. Công cụ và cách rà soát code

Khi review codebase frontend, hãy ưu tiên tìm các nhóm API sau:

```text
innerHTML / outerHTML / insertAdjacentHTML
document.write / document.writeln
createContextualFragment / DOMParser / template.innerHTML
srcdoc
eval / new Function / setTimeout(string) / setInterval(string)
setAttribute("on...")
href / src / action / location / window.open
dangerouslySetInnerHTML / v-html / [innerHTML] / @html
bypassSecurityTrust...
```

Danh sách chỉ là **gợi ý tìm kiếm**, không đầy đủ cho mọi framework/library. Những lời gọi có thể được bọc trong helper như `renderHtml`, `showToast`, `applyContent` hoặc `insertSnippet`; phải truy nguồn và hành vi thực tế.

Đối với mỗi kết quả, trả lời:

1. **Source nào** có thể ảnh hưởng giá trị?
2. Nó có thể bị user/đối tác/AI/URL/storage điều khiển không?
3. Qua những **transformation** nào trước sink?
4. Sink thực tế parse **ngôn ngữ gì**?
5. Nếu chỉ cần text, có thể đổi sang `textContent` hoặc framework interpolation không?
6. Nếu cần rich HTML, **sanitizer, policy, version, trust boundary** có đủ rõ?
7. Nếu URL/event/script, có **policy riêng** thay vì dùng HTML sanitizer như giải pháp chung không?
8. CSP/Trusted Types có được cấu hình đúng và giám sát không?
9. Dữ liệu đã được **authorization** phía server chưa?
10. Test nào chứng minh hành vi an toàn trên browser thực?

### Lưu ý với static analysis

Quy tắc lint/CodeQL/ESLint có thể phát hiện API nguy hiểm, nhưng:

- Không phải mọi lần dùng `innerHTML` với **hằng số tin cậy** đều là lỗ hổng có thể khai thác.
- Không phải mọi `setAttribute` đều nguy hiểm.
- Một API wrapper có thể che sink.
- Một biến tên `escaped` không chứng minh giá trị an toàn.
- Dữ liệu có thể đi qua nhiều file, event handler hoặc state management trước sink.

Cần kết hợp static analysis, review luồng dữ liệu, test và cấu hình runtime.

## 36. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "Dữ liệu là JSON nên không thể gây DOM XSS." | JSON là transport; khi đưa vào `innerHTML` nó thành HTML source. |
| "`innerHTML` không chạy tag `script` nên an toàn." | HTML khác có event handlers/URL và rủi ro DOM XSS. |
| "Thay `innerHTML` bằng `insertAdjacentHTML` là xong." | Cả hai đều parse HTML. |
| "`DOMParser` là sanitizer." | Parser tạo cây DOM, không tự loại bỏ mọi markup nguy hiểm. |
| "Chỉ cần xóa `<script>`." | Còn attributes, URLs, SVG/MathML và parser mutations. |
| "Chặn dấu `<` ở mọi nơi." | Không thay chính sách URL/JS và có thể phá dữ liệu hợp lệ. |
| "`textContent` có nghĩa data được phân quyền." | Nó chỉ ngăn parse HTML ở sink hiện tại. |
| "`setAttribute` luôn an toàn." | Phụ thuộc attribute name và giá trị; `onclick`/`srcdoc` đặc biệt nguy hiểm. |
| "Dữ liệu ở `dataset` luôn an toàn trong mọi bước." | Nó có thể bị đưa vào sink nguy hiểm sau đó. |
| "URL đã HTML-escaped thì `javascript:` an toàn." | HTML escaping không kiểm tra protocol/scheme. |
| "Chỉ kiểm tra URL bắt đầu bằng HTTPS là đủ." | Phải parse và kiểm tra origin/host/port theo policy. |
| "CSP sửa được mọi DOM XSS." | CSP là defense-in-depth, không thay sửa source → sink. |
| "TrustedHTML nghĩa là HTML tự động sạch." | Giá trị phụ thuộc chính sách tạo TrustedHTML. |
| "Sanitize xong muốn nối raw HTML gì cũng được." | Chuỗi thêm sau lại mở injection. |
| "Framework escape text nên raw HTML directive cũng an toàn." | Escape hatch cần review theo đúng framework. |
| "Angular `[innerHTML]` và raw DOM `innerHTML` giống hệt nhau." | Angular có contextual sanitization; bypass làm thay đổi bảo vệ. |
| "jsdom test không thấy script chạy nghĩa là an toàn." | DOM giả lập không thay browser security behavior. |
| "Chỉ có URL query là nguồn không tin cậy." | Storage, messages, API, WebSocket và saved content cũng là sources. |
| "Một HTML injection luôn là account takeover." | Cần xác minh script execution, quyền, origin và tác động thực. |

## 37. Tình huống tổng hợp: ứng dụng thông báo và ghi chú đa tenant

Một ứng dụng cho phép người dùng tạo ghi chú có định dạng, nhận thông báo từ widget đối tác và mở liên kết tài liệu.

### Thiết kế theo loại dữ liệu

1. **Thông báo plain text:** `message` từ API được hiển thị qua `textContent`, không `innerHTML`.
2. **Ghi chú rich HTML:** Server lưu nội dung theo chính sách; frontend dùng sanitizer và allowlist tag/attribute rồi insert fragment. Cần kiểm tra nội dung ở cả luồng xem trước và luồng chính.
3. **Liên kết tài liệu:** API trả resource ID, ứng dụng dựng URL qua route hoặc URL parser với same-origin/host allowlist.
4. **Widget partner:** `postMessage` kiểm tra `origin` và expected source window; schema data chỉ cho những operation được phép.
5. **CSS/theme:** Người dùng chọn enum `info/warning/danger`, ứng dụng map sang class cố định.
6. **Preview HTML phức tạp:** Chạy ở iframe sandbox/origin phù hợp; không cấp cookie, secret hoặc capability không cần.
7. **Authorization:** Backend không trả ghi chú của tenant B cho principal tenant A, kể cả frontend chỉ dùng text sink.
8. **CSP/Trusted Types:** Giảm nguy cơ raw HTML sink mới xuất hiện; áp report-only rồi enforce theo browser support.
9. **Caching:** Không dùng chung HTML đã render giữa tenant hoặc principal ngoài policy.
10. **Testing:** Text, rich HTML, URL, message, policy, sanitizer upgrade, multi-tenant và browser thật.

```mermaid
flowchart LR
    A[Client API / postMessage / storage] --> B[Validate source + schema]
    B --> C[AuthZ data / operation]
    C --> D{Loại nội dung}
    D -->|Text| E[textContent]
    D -->|Rich HTML| F[Sanitize + Trusted Types]
    D -->|URL| G[URL parser + allowlist]
    D -->|Hành động| H[Operation registry]
    E --> I[DOM / UI]
    F --> I
    G --> I
    H --> I
    J[CSP + monitoring + browser tests] --> I
```

**Điểm nổi bật:** Một frontend có thể có nhiều loại sink, mỗi loại cần **chính sách riêng**. Việc đưa toàn bộ input qua một hàm `escapeHtml` rồi sử dụng ở mọi nơi không phải kiến trúc an toàn.

## 38. Checklist review DOM sink

- [ ] Đã xác định sources: query/hash, postMessage, JSON API, WebSocket, storage, DOM attributes, saved data?
- [ ] Đã truy data flow tới sink cuối cùng, kể cả qua formatter/state/DOM round-trip?
- [ ] Với dữ liệu plain text, có dùng `textContent`, `createTextNode` hoặc framework text interpolation?
- [ ] Có thể loại bỏ `innerHTML`, `outerHTML`, `insertAdjacentHTML` và `document.write` không cần thiết?
- [ ] Có rà `DOMParser`, `createContextualFragment`, `template.innerHTML` và `iframe.srcdoc`?
- [ ] Có tránh `eval`, `Function` và string timers với dữ liệu từ người dùng?
- [ ] Có tránh event-handler attributes và dùng `addEventListener` với callback cố định?
- [ ] Tên element/attribute/class/option có được allowlist thay vì để client quyết định tự do?
- [ ] URL có được parse, kiểm tra scheme, origin/host/port và redirect theo nghiệp vụ?
- [ ] CSS/style có dùng class/property với giá trị được duyệt?
- [ ] Rich HTML có dùng sanitizer được duy trì, policy tag/attribute phù hợp và URL policy riêng?
- [ ] Có tránh sửa hoặc nối raw markup sau bước sanitize?
- [ ] Có xem xét SVG/MathML, template/partial, DOM clobbering và mutation XSS?
- [ ] Trusted Types policy có thực sự sanitize, không dùng permissive default policy?
- [ ] CSP có được cấu hình theo browser support, không trông cậy một mình vào CSP?
- [ ] Framework raw HTML escape hatches có được review (React/Vue/Angular/Svelte)?
- [ ] Có xử lý an toàn dữ liệu từ postMessage bằng exact origin/source/schema?
- [ ] Backend đã kiểm tra quyền tenant/owner/field và hành động trước khi cấp dữ liệu?
- [ ] Có giới hạn kích thước dữ liệu, tốc độ render, số node và tài nguyên?
- [ ] Cache và background rendering có scope đúng quyền, không trộn tenant?
- [ ] Error/log/APM không lộ token, raw HTML nhạy cảm hoặc dữ liệu ngoài quyền?
- [ ] Unit test có chứng minh text không tạo node HTML và sanitizer loại bỏ event attributes?
- [ ] Integration test có chạy trên browser thật với CSP/Trusted Types và thử dữ liệu mô phỏng được cấp quyền?
- [ ] Có regression test sau khi cập nhật browser, sanitizer, framework và rich text editor?

## 39. Ghi nhớ

**DOM sink** là nơi dữ liệu được truyền tới API của trình duyệt hoặc framework để **hiển thị, phân tích markup, chọn URL hoặc thực hiện hành vi**. Một chuỗi không tin cậy có thể hoàn toàn bình thường khi đi vào `textContent`, nhưng trở thành nguy hiểm nếu nó được dùng như **HTML source, JavaScript source, event handler hoặc URL ngoài chính sách**.

Phòng vệ hiệu quả theo thứ tự:

1. **Chọn safe sink:** Văn bản đi vào `textContent`/text node; cấu trúc DOM được tạo bằng API và các tag/attribute cố định.
2. **Chỉ parse HTML khi có nhu cầu thật:** Rich text qua sanitizer có allowlist; kiểm soát URL và không nối thêm raw input sau sanitize.
3. **Tách chính sách theo ngữ cảnh:** JS execution, event handlers, URL, CSS, iframe và framework raw HTML directives có cách bảo vệ khác nhau.
4. **Defense-in-depth:** Trusted Types và CSP, phân quyền server, resource limits, kiểm thử trình duyệt thật và giám sát.

**Bất biến cần giữ:** Dữ liệu bên ngoài chỉ được mô tả **nội dung hoặc lựa chọn nghiệp vụ được phép**, không được tự quyết định **cú pháp HTML/JavaScript, đích điều hướng hay hành động đặc quyền** mà trình duyệt và ứng dụng thực thi.
