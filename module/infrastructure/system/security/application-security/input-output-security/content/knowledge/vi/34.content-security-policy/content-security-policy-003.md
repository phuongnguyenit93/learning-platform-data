# Không dùng unsafe-inline và unsafe-eval tùy tiện

## Mục tiêu và phạm vi

Content Security Policy (CSP) là chính sách do trình duyệt thực thi để giới hạn những nguồn và hành vi mà một trang web được phép sử dụng. CSP có thể giảm tác động của một số lỗi Cross-Site Scripting (XSS), injection và tải tài nguyên ngoài ý muốn. Tuy nhiên, một policy quá rộng có thể làm mất phần lớn giá trị bảo vệ. Hai nguồn `'unsafe-inline'` và `'unsafe-eval'` thường được thêm vào để làm ứng dụng cũ tiếp tục hoạt động, nhưng chúng nới lỏng những ranh giới quan trọng của CSP.

`'unsafe-inline'` cho phép một số nội dung inline như script/style theo directive áp dụng. Trong `script-src`, nó có thể cho phép inline script, event handler và URL `javascript:`; trong `style-src`, nó cho phép inline style. `'unsafe-eval'` cho phép các API đánh giá chuỗi như code, chẳng hạn `eval()` và `new Function()`, cùng một số cơ chế tương tự. Khi bật các nguồn này rộng rãi, trình duyệt khó phân biệt code đáng tin cậy do ứng dụng tạo với dữ liệu không tin cậy bị chèn vào trang.

Bài học thuộc chương **Content Security Policy** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. CSP là lớp phòng vệ bổ sung cho các kiểm soát đó; nó không thay thế việc giữ dữ liệu tách khỏi code, output encoding, sanitizer hay authorization.

Nguyên tắc cốt lõi:

- Không bật `'unsafe-inline'` hoặc `'unsafe-eval'` chỉ để xóa lỗi console hay làm thư viện cũ chạy được.
- Chuyển inline script sang file JavaScript bên ngoài, event handler sang `addEventListener()` và inline style sang class/CSS tĩnh.
- Khi thật sự cần inline script/style, ưu tiên nonce ngẫu nhiên theo từng response hoặc hash cho nội dung tĩnh đã review.
- Loại bỏ `eval`, `Function` và timer nhận chuỗi; nếu cần WebAssembly compilation, đánh giá directive hẹp `wasm-unsafe-eval` thay vì bật `unsafe-eval` rộng.
- Triển khai CSP bằng HTTP response header, thử nghiệm với Report-Only rồi mới enforce.
- Kiểm thử policy trên các browser và đường render thực tế; CSP không sửa được XSS đã xảy ra ở sink không được policy bao phủ.

## 1. CSP kiểm soát điều gì?

CSP là tập directive trong response header `Content-Security-Policy`. Mỗi directive quy định nguồn hoặc hành vi được phép cho một loại tài nguyên. Ví dụ `script-src` kiểm soát nguồn script, `style-src` kiểm soát stylesheet/style, `img-src` kiểm soát ảnh và `connect-src` kiểm soát các kết nối như fetch/WebSocket tùy browser.

Ví dụ header đơn giản:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
```

Policy này đặt mặc định tài nguyên từ origin hiện tại, chỉ cho script từ origin hiện tại, chặn plugin object và ngăn trang bị thay đổi base URL. Đây chỉ là ví dụ khởi đầu; ứng dụng cần rà soát từng loại tài nguyên và directive phù hợp.

### 1.1. CSP là defense in depth

CSP giúp browser chặn một số hành vi khi lỗi injection xảy ra, nhưng không biến dữ liệu không tin cậy thành dữ liệu an toàn. Vẫn cần:

- Validate input theo schema và quy tắc nghiệp vụ.
- Canonicalize trước khi so sánh hoặc áp dụng allowlist khi có nhiều biểu diễn tương đương.
- Sanitization bằng thư viện chuyên dụng khi sản phẩm cho phép rich HTML.
- Output encoding đúng context HTML, attribute, URL, JavaScript hoặc JSON.
- Dùng DOM API an toàn như `textContent`, tránh `innerHTML` với string không tin cậy.
- Authorization phía server và kiểm soát quyền cho mọi tài nguyên.

Nếu ứng dụng nối input vào JavaScript source hoặc template source, CSP có thể chặn một số kết quả nhưng không phải cách sửa nguyên nhân. CSP cũng không ngăn SQL injection, command injection hoặc rò rỉ qua log.

### 1.2. CSP header và meta element

Ưu tiên gửi policy qua HTTP response header `Content-Security-Policy`. Có thể dùng `<meta http-equiv="Content-Security-Policy">` cho một số trường hợp, nhưng meta policy có giới hạn: không hỗ trợ mọi directive và chỉ có hiệu lực sau khi browser đọc tới element đó. Nó không bảo vệ nội dung đứng trước meta. Các directive như `frame-ancestors` và một số khả năng báo cáo cần HTTP header.

Không dựa vào meta element làm policy chính cho ứng dụng production. Đặt header tại application server, reverse proxy hoặc gateway có thẩm quyền và kiểm tra response thực tế qua từng route.

## 2. `'unsafe-inline'` và các rủi ro

`'unsafe-inline'` là source expression cho phép nội dung inline trong directive có hiệu lực. Tác động cụ thể phụ thuộc directive và khả năng của browser.

### 2.1. Inline script

Ví dụ nội dung inline:

```html
<script>
  initializePage();
</script>
```

Nếu `script-src` cho phép `'unsafe-inline'`, browser có thể thực thi inline script không có nonce/hash hợp lệ. Khi attacker tìm được HTML injection sink, nội dung chèn vào có thể được browser coi là script.

### 2.2. Event handler attribute

Ví dụ:

```html
<button onclick="submitForm()">Gửi</button>
<img src="/missing" onerror="showFallback()">
```

Event handler attribute là JavaScript inline. Cho phép `'unsafe-inline'` trong `script-src` có thể cho phép các handler này chạy. Thay chúng bằng code tĩnh:

```html
<button id="submit-button" type="button">Gửi</button>
```

```js
document
  .getElementById("submit-button")
  .addEventListener("click", submitForm);
```

Code xử lý event nằm trong file JavaScript được CSP cho phép; markup không chứa code executable do dữ liệu tạo ra.

### 2.3. URL `javascript:`

URL dùng scheme `javascript:` có thể thực thi code khi được kích hoạt trong một số ngữ cảnh. Không dùng nó làm link hoặc action. Dùng URL `https`/relative đã được kiểm tra và gắn event listener bằng code tĩnh.

CSP có thể chặn một số `javascript:` navigation tùy directive và browser, nhưng ứng dụng vẫn phải validate scheme/host. Không coi CSP là URL validator.

### 2.4. Inline style

Ví dụ:

```html
<div style="color: red; position: absolute">Thông báo</div>
<style>
  .notice { color: red; }
</style>
```

`'unsafe-inline'` trong `style-src` cho phép inline style. CSS không giống JavaScript và việc cho phép inline style không tự nó đồng nghĩa script được thực thi. Tuy nhiên, CSS injection có thể làm thay đổi giao diện, che nút/cảnh báo, tạo UI redressing hoặc gây các rủi ro tải tài nguyên tùy browser và tính năng CSS được hỗ trợ.

Ưu tiên class và stylesheet tĩnh:

```html
<div class="notice">Thông báo</div>
```

```css
.notice {
  color: red;
  position: static;
}
```

### 2.5. `'unsafe-inline'` không phải ngoại lệ nhỏ

Thêm `'unsafe-inline'` vào `script-src` để sửa một event handler có thể mở rộng quyền cho nhiều inline script khác. Với CSP3, khi directive script có nonce hoặc hash source, browser hỗ trợ chuẩn sẽ bỏ qua `'unsafe-inline'` cho inline script; tuy vậy không nên dựa vào tương tác này để giữ policy khó hiểu hoặc để hỗ trợ browser cũ. Hãy xóa nguồn unsafe và dùng nonce/hash rõ ràng.

Với style, kiểm soát inline style riêng qua `style-src`, `style-src-elem` và `style-src-attr` khi browser hỗ trợ. Không thêm `'unsafe-inline'` toàn cục hoặc vào mọi directive chỉ vì một component đang dùng thuộc tính `style`.

## 3. Thay inline script bằng code tĩnh

Phần lớn inline script có thể chuyển thành file JavaScript bên ngoài. Điều này giúp code được review, bundle và quản lý như tài sản ứng dụng.

Trước:

```html
<button onclick="saveProfile()">Lưu</button>
<script>
  const userName = "...";
  initializeProfile(userName);
</script>
```

Sau:

```html
<button id="save-profile" type="button">Lưu</button>
<script src="/assets/profile.js" defer></script>
```

```js
document
  .getElementById("save-profile")
  .addEventListener("click", saveProfile);

async function initializeProfile() {
  const response = await fetch("/api/profile");
  const profile = await response.json();
  document.getElementById("profile-name").textContent = profile.displayName;
}
```

Dữ liệu được lấy qua JSON và hiển thị bằng `textContent`; không nội suy trực tiếp giá trị người dùng vào source script. Nếu cần truyền dữ liệu bootstrap, dùng JSON serialization an toàn cho script context hoặc endpoint JSON riêng.

### 3.1. Không tạo event handler động

Tránh:

```js
element.setAttribute("onclick", userProvidedCode);
element.onclick = new Function(userProvidedCode);
```

Dùng một tập hành động được định nghĩa trong code:

```js
const actions = {
  save: saveProfile,
  cancel: cancelEdit
};

const action = actions[button.dataset.action];
if (action) {
  button.addEventListener("click", action);
}
```

`data-action` vẫn là input có thể bị sửa ở client; map qua object allowlist chỉ chọn function đã có trong code, không biến giá trị đó thành code mới. Server vẫn phải xác minh quyền đối với hành động được yêu cầu.

## 4. Dùng nonce cho inline script cần thiết

Nonce là giá trị ngẫu nhiên, khó đoán, được tạo riêng cho một HTTP response. Server đặt nonce trong CSP header và trên từng inline script/style block được phép. Browser chỉ cho phép block có nonce khớp với policy.

Ví dụ markup:

```html
<script nonce="NONCE_DO_SERVER_TAO">
  initializeStaticPage();
</script>
```

Nonce không phải secret lâu dài hoặc token xác thực. Nó là dấu cấp phép cho nội dung inline trong response cụ thể. Mọi script mang nonce phải là code tĩnh do ứng dụng kiểm soát; không đưa input người dùng vào block chỉ vì block có nonce.

### 4.1. Sinh nonce an toàn

Yêu cầu:

- Dùng cryptographic random generator của nền tảng.
- Dùng đủ entropy; thông lệ là ít nhất 128 bit ngẫu nhiên.
- Tạo nonce mới cho mỗi response HTML.
- Dùng cùng nonce đó trong header và các block được phép của chính response.
- Không lấy nonce từ query, cookie, request header hoặc input client.
- Không log nonce và không dùng lại nonce giữa response.

Ví dụ Node.js:

```ts
import { randomBytes } from "node:crypto";

function createCspNonce(): string {
  return randomBytes(16).toString("base64");
}
```

16 byte ngẫu nhiên tương ứng 128 bit trước khi Base64 encode. Dùng API crypto của runtime; không dùng `Math.random()` hoặc timestamp.

### 4.2. Gắn nonce vào response

Ví dụ middleware khái niệm:

```ts
app.use((req, res, next) => {
  const nonce = createCspNonce();

  res.locals.cspNonce = nonce;
  res.setHeader(
    "Content-Security-Policy",
    [
      "default-src 'none'",
      `script-src 'self' 'nonce-${nonce}'`,
      `style-src 'self' 'nonce-${nonce}'`,
      "img-src 'self'",
      "font-src 'self'",
      "connect-src 'self'",
      "object-src 'none'",
      "base-uri 'none'",
      "form-action 'self'",
      "frame-ancestors 'none'"
    ].join("; ")
  );

  next();
});
```

Template chỉ gắn nonce vào inline block tĩnh đã được review:

```html
<script nonce="{{ cspNonce }}">
  initializeStaticPage();
</script>
```

Template engine phải encode attribute đúng cách; `cspNonce` do server sinh theo Base64 nên không lấy từ client. Không dùng template interpolation để nhúng raw user data vào script. Nếu có thể, chuyển đoạn script đó thành file bên ngoài và bỏ nhu cầu nonce.

Ví dụ policy trên là baseline minh họa, không phải cấu hình đầy đủ cho mọi ứng dụng. Cần thêm hoặc điều chỉnh `img-src`, `connect-src`, `frame-src`, `worker-src`, `manifest-src` và các directive khác theo tài nguyên thực sự cần.

### 4.3. Nonce và cache

HTML chứa nonce phải khớp với CSP header của chính response. Nếu CDN hoặc shared cache lưu một HTML response rồi phát lại cùng nonce cho nhiều người dùng, nonce có thể bị tái sử dụng và policy không còn đáp ứng mục tiêu per-response.

Thiết kế:

- Tránh cache shared HTML chứa nonce tĩnh.
- Dùng `Cache-Control: no-store` hoặc `private` khi phù hợp với nội dung động/nhạy cảm.
- Nếu cần CDN cache, chỉ dùng cơ chế thay nonce ở edge đã được thiết kế và kiểm thử để header và HTML luôn khớp trên từng response.
- Không cache header CSP và body HTML theo hai key hoặc hai thời điểm có thể lệch nhau.
- Kiểm thử cả cache hit, miss, revalidation và lỗi origin.

Nonce không cần giữ bí mật sau khi response đã tới browser; giá trị trong HTML có thể quan sát được. An toàn của nó dựa trên việc attacker không thể dự đoán hoặc đưa nội dung tùy ý vào response trước khi nonce được tạo.

## 5. Dùng hash cho inline code tĩnh

Hash source expression cho phép một block inline cụ thể dựa trên nội dung của nó. Hash phù hợp khi script/style nhỏ, tĩnh và không thay đổi theo request.

Ví dụ directive:

```http
Content-Security-Policy: script-src 'self' 'sha256-BASE64_HASH'; object-src 'none'; base-uri 'none'
```

Hash phải được tính từ đúng bytes của nội dung inline theo quy tắc CSP. Thay đổi khoảng trắng, newline hoặc ký tự có thể làm hash không còn khớp.

### 5.1. Khi nên dùng hash

- Script inline rất nhỏ và cố định.
- Nội dung được quản lý trong source control/build pipeline.
- Không cần tạo nonce cho từng response.
- Có quy trình cập nhật hash khi script thay đổi.

### 5.2. Hạn chế của hash

- Mọi thay đổi nội dung inline cần cập nhật hash.
- Hash không phù hợp với script có nội dung sinh động theo user/request.
- Hash source trong CSP không phải cách xác thực dữ liệu runtime.
- Inline event handler cần xử lý riêng; CSP3 có `unsafe-hashes` để cho phép handler khớp hash, nhưng nên ưu tiên chuyển handler sang `addEventListener()`.

Không thêm `'unsafe-hashes'` chỉ để giữ một tập lớn event handler cũ. Nó mở rộng khả năng cho phép các handler trùng nội dung hash và làm policy khó kiểm soát hơn. Di chuyển handler sang code tĩnh thường an toàn, dễ bảo trì hơn.

### 5.3. Hash CSP và Subresource Integrity

CSP hash source và Subresource Integrity (SRI) có liên quan nhưng phục vụ mục đích khác nhau. CSP hash có thể cho phép một inline block cụ thể; SRI xác minh nội dung file script/style bên ngoài có khớp hash được khai báo trong thuộc tính `integrity`. SRI không thay CSP và CSP hash không thay kiểm soát integrity cho mọi tài nguyên ngoài.

## 6. `'unsafe-eval'` và rủi ro thực thi chuỗi

`'unsafe-eval'` nới CSP để cho phép các API chuyển chuỗi thành code. Nếu dữ liệu không tin cậy đi tới những API này, ranh giới giữa data và executable code bị phá vỡ.

Các API/hành vi cần rà soát:

- `eval(string)`.
- `new Function(string)`.
- `setTimeout(string, delay)` và `setInterval(string, delay)`.
- Thư viện/template runtime compile biểu thức thành JavaScript.
- Một số cơ chế debug, hot reload hoặc source map trong build development.
- WebAssembly compilation, tùy browser và directive được dùng.

Ví dụ không an toàn:

```js
// Không làm: dữ liệu trở thành JavaScript source.
eval(userInput);

// Không làm: Function constructor biên dịch chuỗi thành code.
const run = new Function(userInput);

// Không làm: timer nhận chuỗi code.
setTimeout(userInput, 1000);
```

Thay bằng callback hoặc function đã được định nghĩa:

```js
setTimeout(() => {
  refreshStatus();
}, 1000);
```

### 6.1. Thay eval bằng parser hoặc dispatch tường minh

Nếu code dùng `eval()` để parse JSON, thay bằng `JSON.parse()`:

```js
const data = JSON.parse(jsonText);
```

`JSON.parse()` chỉ parse JSON; nó không đánh giá biểu thức JavaScript. Sau khi parse vẫn cần schema validation, giới hạn độ sâu/kích thước và output handling phù hợp.

Nếu ứng dụng cho người dùng chọn một hành động, dùng map từ mã lựa chọn sang function đã định nghĩa:

```ts
const handlers = {
  refresh: refreshDashboard,
  export: startExport
} as const;

function runAction(name: keyof typeof handlers) {
  return handlers[name]();
}
```

Không cho input trở thành function name tùy ý hoặc source code. Kiểm tra quyền phía server cho mọi thao tác có side effect.

### 6.2. Template và expression engine

Một số template engine hoặc thư viện biểu thức compile chuỗi thành JavaScript trong runtime. Hãy:

- Ưu tiên template được compile ở build time hoặc server từ source đã review.
- Truyền dữ liệu qua biến/context có kiểu thay vì nối input vào source.
- Chọn engine có chế độ không cần eval nếu có.
- Nếu cho người dùng tạo expression, dùng DSL hạn chế, parser riêng và sandbox/quyền thấp; không dựa vào CSP để sandbox server-side template.
- Test production build để xác nhận runtime không gọi `eval` hoặc `Function`.

Không bật `'unsafe-eval'` toàn site chỉ vì một editor, charting library hoặc template runtime cần nó. Cập nhật/thay thế dependency hoặc cô lập tính năng trong một origin riêng có policy chặt phù hợp.

### 6.3. WebAssembly

WebAssembly compilation có thể bị kiểm soát bởi CSP. Trong browser hỗ trợ CSP3, `'wasm-unsafe-eval'` là nguồn hẹp dành cho WebAssembly compilation và không cấp quyền cho JavaScript `eval()` như `'unsafe-eval'`. Nếu ứng dụng thực sự cần WebAssembly, xác minh hỗ trợ browser mục tiêu và chỉ thêm directive hẹp này vào `script-src` khi có bằng chứng cần thiết.

Không dùng `'unsafe-eval'` làm cách tương thích mặc định cho WebAssembly hoặc một thư viện chưa được điều tra. Nếu cần hỗ trợ browser cũ không hiểu directive hẹp, đánh giá rõ trade-off và giới hạn phạm vi.

## 7. Các directive CSP liên quan

Policy nên bắt đầu từ quyền tối thiểu rồi mở đúng nguồn cần thiết.

| Directive | Mục đích | Gợi ý phòng thủ |
| --- | --- | --- |
| `default-src` | Fallback cho nhiều loại tài nguyên | Dùng `'none'` hoặc nguồn tối thiểu rồi mở từng directive. |
| `script-src` | Nguồn script và một số hành vi script | Ưu tiên nonce/hash, tránh `'unsafe-inline'` và `'unsafe-eval'`. |
| `script-src-elem` | Script element | Có thể tách policy script element khỏi event handler. |
| `script-src-attr` | Event handler attribute | Đặt `'none'` khi có thể. |
| `style-src` | Nguồn stylesheet và style | Ưu tiên file CSS/nonce/hash. |
| `style-src-elem` | `<style>` và stylesheet element | Chỉ cho nguồn cần thiết. |
| `style-src-attr` | Inline `style` attribute | Đặt `'none'` và dùng class/property có kiểm soát. |
| `object-src` | Plugin/object resource | Thường đặt `'none'`. |
| `base-uri` | URL base của tài liệu | Thường đặt `'none'` để ngăn thay đổi base URL. |
| `frame-ancestors` | Ai được phép nhúng trang | Đặt `'none'` hoặc allowlist parent origin. |
| `form-action` | Đích submit form | Chỉ cho origin cần thiết. |
| `connect-src` | fetch, XHR, WebSocket, EventSource và kết nối tương tự | Allowlist API cần thiết. |
| `img-src` | Nguồn ảnh | Chỉ cho origin/data scheme thực sự cần. |
| `font-src` | Nguồn font | Allowlist nguồn font. |
| `worker-src` | Worker, SharedWorker và ServiceWorker | Chỉ cho nguồn worker cần thiết. |

Trong CSP3, `script-src-elem` và `script-src-attr` cho phép tách script element khỏi event handler attribute. Khi directive chuyên biệt không được hỗ trợ hoặc không được khai báo, browser áp dụng fallback theo quy tắc CSP, thường quay về `script-src` rồi `default-src`. Hãy kiểm tra compatibility và giữ fallback phù hợp.

### 7.1. Ví dụ strict baseline

```http
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; script-src-attr 'none'; style-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; style-src-attr 'none'; img-src 'self'; font-src 'self'; connect-src 'self'
```

Thay `{PER_RESPONSE_NONCE}` bằng nonce được tạo cho response hiện tại; không gửi nguyên placeholder. Policy này giả định ứng dụng chỉ cần tài nguyên cùng origin và không cần external image/font/API. Nếu có nguồn ngoài, thêm origin chính xác sau khi inventory; không mở rộng thành `https:` hoặc `*` theo thói quen. Lưu ý `script-src 'self'` cho phép script từ mọi URL cùng origin phù hợp với loại tài nguyên; nếu ứng dụng phục vụ file upload hoặc nội dung do người dùng kiểm soát trên cùng origin, hãy tách chúng sang origin riêng hoặc dùng policy script nonce/hash nghiêm ngặt hơn. Không coi `'self'` là an toàn nếu attacker có thể đưa file script lên origin đó.

Policy mẫu không bao gồm mọi directive. Có thể cần `frame-src`, `worker-src`, `manifest-src`, `media-src`, `upgrade-insecure-requests` hoặc `require-trusted-types-for 'script'` tùy kiến trúc và browser support. Chỉ thêm directive khi đã xác định mục đích và test.

### 7.2. `strict-dynamic`

`strict-dynamic` cho phép trust từ một script đã được nonce/hash xác thực truyền tới script mà nó tải động, trong browser hỗ trợ CSP3. Điều này hữu ích với loader/bootstrap script nhưng thay đổi cách host source được diễn giải: trong browser hỗ trợ, host/source allowlist có thể bị bỏ qua cho script khi `strict-dynamic` kết hợp nonce/hash.

Chỉ dùng `strict-dynamic` khi hiểu rõ script loader nào được tin cậy và mọi đường tải script động đã được kiểm soát. Một script có nonce nhưng sau đó tải URL do người dùng điều khiển có thể mở rộng trust ngoài dự kiến. Kiểm tra fallback cho browser cũ và không thêm `strict-dynamic` như một chuỗi copy/paste.

## 8. Rollout CSP an toàn

Không nên chuyển một ứng dụng lớn sang policy nghiêm ngặt mà chưa inventory các script/style và tài nguyên thực tế. Rollout theo giai đoạn giúp tìm dependency còn cần inline/eval mà không duy trì ngoại lệ vô thời hạn.

### 8.1. Inventory

Thu thập:

- Inline `<script>` và `<style>`.
- Event handler attribute như `onclick`/`onload`.
- `javascript:` URL.
- Inline `style` attribute và style được tạo bằng JavaScript.
- API `eval`, `Function`, string timer và template runtime compile.
- Script/style bên ngoài, CDN, analytics, tag manager và widget.
- Worker, WebSocket, image/font/media và frame origins.
- Development-only behavior khác production build.

Dùng source search, dependency documentation, browser DevTools và test flows. Không chỉ dựa vào CSP violation report vì một số path có thể chưa được người dùng thực hiện.

### 8.2. Chạy Report-Only

Gửi `Content-Security-Policy-Report-Only` để browser báo các vi phạm mà chưa chặn nội dung. Ví dụ:

```http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; object-src 'none'; base-uri 'none'; report-uri /csp-report
```

`report-uri` là cơ chế báo cáo cũ nhưng còn được nhiều browser hỗ trợ; có thể dùng Reporting API/`report-to` theo browser và hạ tầng hỗ trợ. Không giả định mọi browser gửi cùng định dạng hoặc hỗ trợ cùng directive.

Report-Only giúp quan sát nhưng không bảo vệ khỏi hành vi bị báo cáo. Không để policy ở Report-Only vô thời hạn sau khi đã xử lý vi phạm.

### 8.3. Phân loại violation

Mỗi report cần được phân loại:

- Vi phạm do code của ứng dụng cần sửa.
- Dependency bên thứ ba cần cập nhật/thay thế hoặc giới hạn.
- Tài nguyên hợp lệ chưa có trong allowlist.
- Vi phạm do browser extension hoặc môi trường người dùng.
- Report giả, lỗi định dạng hoặc nhiễu do crawler/test.

Không thêm nguồn rộng vào policy chỉ để làm số report giảm. Xác minh chủ sở hữu, nguồn tải, nội dung và nhu cầu thực tế trước khi cho phép.

### 8.4. Chuyển sang enforce

Khi violation quan trọng đã được xử lý:

1. Bật policy enforce ở staging và chạy test browser.
2. Triển khai production theo nhóm route/traffic nếu kiến trúc hỗ trợ.
3. Theo dõi CSP reports, lỗi frontend, conversion và các luồng nghiệp vụ.
4. Giữ rollback có kiểm soát nhưng không rollback bằng cách thêm `'unsafe-inline'` hoặc `'unsafe-eval'` rộng.
5. Sau khi ổn định, bỏ policy cũ/Report-Only dư thừa và ghi nhận contract CSP.

## 9. Xử lý CSP reports an toàn

Report endpoint nhận dữ liệu do browser gửi và có thể bị gọi trực tiếp. Không coi report là dữ liệu tin cậy.

Kiểm soát endpoint:

- Giới hạn request body bytes, field count, nesting depth và rate.
- Parse theo media type/report format được hỗ trợ; từ chối hoặc cách ly payload malformed.
- Không phản chiếu report vào HTML hoặc dashboard mà không output encode.
- Redact URL query, fragment, token và dữ liệu cá nhân trước khi lưu.
- Không dùng raw `blocked-uri` hoặc `document-uri` làm metric label không giới hạn.
- Không log toàn bộ report nếu có thể chứa URL hoặc thông tin nhạy cảm.
- Có retention và access control phù hợp; report có thể tiết lộ route, script path hoặc cấu trúc ứng dụng.

Report có thể bị giả mạo hoặc flood. Dùng chúng như tín hiệu quan sát, không làm bằng chứng duy nhất để kết luận đã có XSS hoặc để tự động thay policy.

## 10. Migration dependency và framework

Thư viện frontend có thể dùng inline script, dynamic code generation hoặc style attribute. Xử lý từng dependency:

### 10.1. Framework và build tools

- Dùng production build; development server/HMR có thể dùng eval hoặc inline behavior không cần trong production.
- Kiểm tra cấu hình bundler/source map và output thực tế.
- Cập nhật framework lên phiên bản hỗ trợ CSP nonce/hash.
- Cấu hình nonce propagation cho script/style runtime nếu framework cần.
- Kiểm tra hydration, lazy loading, dynamic import và worker behavior.
- Không cho framework tự chèn script/style không có nonce khi policy yêu cầu nonce.

### 10.2. UI libraries và component

- Thay event handler inline bằng listener/component event binding được compile thành code tĩnh.
- Thay style attribute bằng class hoặc style API chỉ nhận giá trị đã validate.
- Kiểm tra chart/editor/markdown libraries có dùng `innerHTML`, `eval` hoặc `new Function` không.
- Nếu library không thể chạy dưới policy strict, tìm cấu hình CSP-compatible hoặc thay thế.
- Không nới CSP toàn ứng dụng để hỗ trợ một widget không thiết yếu.

### 10.3. Third-party script

Third-party script được chạy trong origin của trang thường có quyền đáng kể. Nonce/hash chỉ chứng minh script được ứng dụng cho phép tải; nó không làm code bên thứ ba trở nên đáng tin về mặt hành vi.

- Chỉ tải vendor cần thiết và review mục đích.
- Ưu tiên self-host hoặc SRI khi phù hợp.
- Hạn chế tag manager có thể tải script tùy ý.
- Tách widget rủi ro sang origin/iframe riêng.
- Kiểm soát script loader để URL không do user input quyết định.

## 11. CSP, Trusted Types và DOM injection sinks

Trusted Types có thể yêu cầu các DOM sink nhạy cảm như `innerHTML` nhận giá trị được tạo qua policy đã định nghĩa trong browser hỗ trợ. Directive CSP `require-trusted-types-for 'script'` có thể bật kiểm soát này; `trusted-types` có thể giới hạn tên policy được phép.

Ví dụ:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Trusted Types không tự sanitize nội dung. Nếu policy `app-html` nhận mọi string rồi trả về TrustedHTML mà không sanitize, nó chỉ chuyển sink nguy hiểm sang một wrapper mới. Policy phải gọi sanitizer allowlist đã được duy trì và có test.

CSP và Trusted Types là lớp bổ sung. Vẫn ưu tiên `textContent`, DOM construction an toàn, template auto-escaping và sanitizer khi cần rich text.

## 12. Kiểm thử policy

Kiểm thử phải xác minh response header thật, hành vi browser và các luồng nghiệp vụ. Unit test cho hàm tạo header không đủ.

### 12.1. Header tests

- Response HTML production có `Content-Security-Policy` đúng policy.
- Không có directive `script-src` hoặc `style-src` chứa `'unsafe-inline'`/`'unsafe-eval'` ngoài ngoại lệ được review.
- `object-src`, `base-uri`, `frame-ancestors` và `form-action` có giá trị phù hợp.
- Nonce trong header khớp nonce trên inline block được phép.
- Nonce thay đổi giữa hai response độc lập.
- CSP header không bị ghi đè hoặc mất ở gateway/CDN.
- Policy không bị nới rộng ngoài ý muốn bởi một header thứ hai.

Nhiều CSP enforce header có hiệu lực kết hợp; policy thứ hai thường làm hạn chế thêm chứ không ghi đè policy đầu để mở rộng quyền. Kiểm tra tất cả header được gửi và policy thực tế của browser.

### 12.2. Browser tests cho inline content

- Inline script không nonce/hash bị chặn.
- Inline script có nonce đúng được chạy nếu ứng dụng cần.
- Nonce sai hoặc từ response khác không được chấp nhận.
- Inline event handler bị chặn; listener tĩnh vẫn hoạt động.
- `javascript:` URL bị chặn theo policy và URL validator vẫn từ chối scheme.
- Inline style attribute bị chặn khi `style-src-attr 'none'`; class CSS hợp lệ vẫn hoạt động.
- `<style>` block chỉ chạy khi có nonce/hash hợp lệ nếu policy yêu cầu.

### 12.3. Browser tests cho eval

- `eval()` và `new Function()` bị chặn dưới policy enforce.
- `setTimeout`/`setInterval` dùng callback hoạt động; dạng string bị chặn.
- Production bundle không cần `'unsafe-eval'`.
- WebAssembly chỉ hoạt động nếu directive hẹp được bật và browser hỗ trợ.
- Các tính năng editor, chart, hydration, lazy loading và dynamic import vẫn chạy.

### 12.4. Regression và compatibility

Test trên browser mục tiêu và các phiên bản hỗ trợ của sản phẩm. Xác minh:

- Login, logout, MFA, navigation và form submit.
- Editor, preview, upload, export và download.
- Analytics, API calls, WebSocket, worker và service worker.
- CDN/cache hit, nonce consistency và HTML revalidation.
- Browser không hỗ trợ một directive chuyên biệt vẫn có fallback đủ an toàn.
- CSP report endpoint có rate/body limits và không tạo log injection.

Không chỉ xem console có lỗi hay không. Assert cả hành vi thực tế, DOM, network requests và response headers.

## 13. Lỗi cấu hình thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Thêm `'unsafe-inline'` để sửa event handler | Mở quyền thực thi cho nhiều inline script/handler. | Dùng `addEventListener()` và nonce/hash cho block tĩnh cần thiết. |
| Thêm `'unsafe-eval'` vì một dependency | Cho phép chuỗi thành code ở toàn scope directive. | Thay/cấu hình dependency; build production; bỏ eval API. |
| Dùng nonce cố định | Attacker có thể dự đoán hoặc tái sử dụng nonce. | Crypto random nonce mới cho mỗi response. |
| Dùng nonce từ request | Client có thể chọn giá trị cấp phép. | Chỉ server sinh nonce. |
| Cache HTML và nonce không đồng bộ | Header và markup có thể lệch hoặc nonce bị tái sử dụng. | Không shared-cache nonce HTML hoặc thay nonce an toàn per response. |
| Nhúng user input vào script có nonce | Code được cấp phép vẫn có thể chứa injection. | Giữ data tách khỏi source; dùng JSON/API và output handling đúng context. |
| Dùng hash cho script động | Nội dung thay đổi làm hash mismatch hoặc buộc cập nhật liên tục. | Dùng nonce hoặc chuyển code thành file ngoài. |
| Cho phép `https:` hoặc `*` rộng | Nhiều host không cần thiết có thể cung cấp script/resource. | Allowlist origin cụ thể và review từng dependency. |
| Dùng CSP meta thay header chính | Một số directive/reporting không được hỗ trợ và policy áp dụng muộn. | Gửi HTTP response header. |
| Chỉ chạy Report-Only | Violation được báo nhưng không bị chặn. | Sau rollout chuyển sang enforce và theo dõi. |
| Xem CSP như sanitizer | Input vẫn có thể được lưu/render sai hoặc đi tới sink khác. | Giữ validation, sanitization và output encoding. |
| Tin CSP report tuyệt đối | Report có thể giả mạo, flood hoặc chứa URL nhạy cảm. | Validate, rate limit, redact và dùng như telemetry. |

## 14. Checklist review

- [ ] Đã inventory inline script/style, event handlers, `javascript:` URL và eval-like API.
- [ ] Không có `'unsafe-inline'` trong `script-src`/`style-src` nếu không có ngoại lệ được đánh giá và phê duyệt.
- [ ] Không có `'unsafe-eval'` trong policy production.
- [ ] Event handler được chuyển sang listener trong code tĩnh.
- [ ] Inline script cần thiết dùng nonce per-response hoặc hash cho nội dung tĩnh.
- [ ] Nonce được tạo bằng CSPRNG, tối thiểu 128 bit, không lấy từ request và không tái sử dụng.
- [ ] HTML cache không làm nonce header/body lệch hoặc reuse giữa response.
- [ ] Inline style được chuyển sang class; nếu cần style block, dùng nonce/hash phù hợp.
- [ ] URL `javascript:` bị loại bỏ; URL scheme/host được validate độc lập với CSP.
- [ ] `eval`, `Function`, string timer và runtime template compilation đã được loại bỏ hoặc có ngoại lệ hẹp được review.
- [ ] WebAssembly, nếu cần, được đánh giá với `wasm-unsafe-eval` thay vì `unsafe-eval` rộng.
- [ ] `default-src`, `script-src`, `object-src`, `base-uri`, `frame-ancestors`, `form-action` và resource directives theo least privilege.
- [ ] Policy được gửi qua HTTP header và xác minh tại gateway/CDN.
- [ ] Có Report-Only rollout, phân loại violation và chuyển sang enforce.
- [ ] CSP report endpoint có body/rate limits, validation, redaction và retention.
- [ ] Trusted Types được xem xét cho DOM sinks; policy TrustedHTML gọi sanitizer thực sự.
- [ ] Có browser tests cho nonce/hash, inline handler, eval, style, cache và framework production build.
- [ ] CSP được xem là defense in depth; input validation, sanitization và output encoding vẫn được thực hiện.

## Kết luận

`'unsafe-inline'` và `'unsafe-eval'` làm giảm khả năng CSP ngăn code không tin cậy bị browser thực thi. Hãy chuyển script/event handler sang code tĩnh, chuyển inline style sang class, dùng nonce ngẫu nhiên theo từng response hoặc hash cho block cố định, và loại bỏ các API biến chuỗi thành code. Nếu cần WebAssembly, đánh giá directive hẹp `wasm-unsafe-eval`. Triển khai policy theo least privilege qua HTTP header, rollout bằng Report-Only, xử lý vi phạm rồi enforce và kiểm thử trên browser thực tế. CSP chỉ là lớp phòng vệ bổ sung: giữ data tách khỏi code, validate input, sanitize rich HTML và output encode đúng context vẫn là trách nhiệm cốt lõi của ứng dụng.
