# DOM-based XSS và giới hạn quan sát của scanner

Một trang web có thể trả về HTML rất bình thường: HTTP `200`, header bảo mật đầy đủ và không có đoạn input bất thường trong **response body từ server**. Tuy nhiên, sau khi JavaScript trên trình duyệt chạy, ứng dụng lấy dữ liệu từ phần `#fragment` của URL rồi chèn vào `innerHTML`. Trình duyệt có thể diễn giải chuỗi đó như **HTML đang hoạt động** dù server chưa từng nhận fragment. Một DAST scanner chỉ so sánh HTTP request/response có thể không thấy đường đi này.

Đây là trọng tâm của **DOM-based cross-site scripting (DOM-based XSS)**: dữ liệu không tin cậy được JavaScript phía client đưa đến một **DOM sink** nguy hiểm mà thiếu xử lý đúng ngữ cảnh. Lỗi không chỉ xuất hiện ở `location.hash`; nó có thể đi từ query parameter, `postMessage`, Web Storage, phản hồi API hoặc dữ liệu đã lưu trên server qua nhiều lớp code và framework.

Bài thuộc chương **Bảo mật trình duyệt** của module **DEVSECOPS_SAST_DAST**. Bạn sẽ hiểu **cơ chế DOM XSS**, phân biệt nguồn dữ liệu và nơi thực thi, xác định giới hạn **SAST** (Semgrep, CodeQL) và **DAST** (OWASP ZAP), xác minh false positive, viết phép thử trình duyệt có bằng chứng và thiết kế quality gate trong CI/CD.

> **Giới hạn thực hành:** Mọi ví dụ chỉ dành cho ứng dụng lab/staging được phép kiểm thử, với dữ liệu giả và marker không nhạy cảm. Không thử chèn mã vào website hoặc phiên của người dùng khác. Không dùng payload thu thập cookie, token, dữ liệu thật hay gửi kết quả tới máy chủ bên ngoài. Các phép chứng minh browser execution nếu cần phải là marker cục bộ, không có tác động nghiệp vụ.

## 1. Mục tiêu của bài học

Sau bài học, bạn có thể:

1. Phân biệt **reflected XSS**, **stored XSS** và **DOM-based XSS** theo vị trí dữ liệu được đưa vào trình phân tích HTML/JavaScript.
2. Vẽ **source → propagation → sink** ở phía trình duyệt, kể cả khi dữ liệu không hề xuất hiện trong HTTP response.
3. Nhận diện các **nguồn không tin cậy** như `location.hash`, `location.search`, `postMessage`, `localStorage`, phản hồi API và DOM attribute.
4. Phân loại **sink**: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, code evaluation, URL và event-handler contexts.
5. Chọn API an toàn như `textContent`, `createTextNode` và cách xử lý HTML có chủ đích bằng sanitizer được duy trì.
6. Giải thích đúng vai trò của **framework auto-escaping**, **CSP**, **Trusted Types**, URL validation và DOM sanitization.
7. Đánh giá vì sao scanner SAST/DAST có thể **báo nhầm, bỏ sót hoặc không đủ bằng chứng** với DOM XSS.
8. Thực hành kiểm chứng DOM bằng browser automation/Playwright và đưa source–sink/route–interaction coverage vào CI/CD.

## 2. XSS xảy ra ở đâu: phản hồi từ server hay DOM của trình duyệt?

XSS là tình huống dữ liệu không tin cậy được diễn giải như nội dung có khả năng thực thi trong ngữ cảnh web, thay vì được xử lý như dữ liệu. **DOM-based** chỉ rõ nơi xảy ra bước chuyển từ dữ liệu sang cú pháp nguy hiểm: trong **JavaScript hoặc logic DOM phía client**.

| Loại / đặc điểm | Dữ liệu đi vào đâu? | Chỗ diễn giải nguy hiểm | Ví dụ tư duy |
|---|---|---|---|
| **Reflected XSS** | HTTP request đến server, server phản ánh input vào output | Thường trong HTML/JS được server sinh, nhưng thực tế có thể kết hợp DOM logic | Server trả query vào HTML mà không encode đúng |
| **Stored XSS** | Dữ liệu được lưu, sau đó được trả cho người đọc khác | HTML server hoặc logic client khi hiển thị | Nội dung bình luận được lưu rồi render sai |
| **DOM-based XSS** | JavaScript lấy dữ liệu từ một nguồn và chèn vào sink nguy hiểm | **Trong môi trường DOM/browser** | `location.hash` → `innerHTML` |

**Ba nhãn không luôn loại trừ nhau.** Dữ liệu được lưu trong database (stored) vẫn có thể tạo **DOM-based XSS** nếu frontend nhận JSON và đưa trường `comment` vào `innerHTML`. Cũng có ứng dụng phản ánh input từ server rồi JavaScript tiếp tục xử lý sai ở phía trình duyệt.

### 2.1. Khác biệt quyết định với phần fragment của URL

Giả sử người dùng truy cập:

```text
https://staging.example.test/preview#hello
```

Trình duyệt gửi HTTP request tới `/preview`, nhưng **fragment sau dấu `#` thông thường không được gửi trong HTTP request**. JavaScript vẫn đọc được `window.location.hash` khi trang tải.

```mermaid
sequenceDiagram
    participant U as Browser người kiểm thử
    participant S as Server staging
    participant J as JavaScript SPA
    participant D as DOM
    U->>S: GET /preview (không có #hello)
    S-->>U: HTML + JavaScript bundle
    U->>J: Browser chạy script
    J->>J: Đọc location.hash = "#hello"
    J->>D: Gán giá trị vào DOM sink
    D-->>U: DOM được tạo sau khi render
```

**Hệ quả:** DAST chỉ xem HTTP body và tìm marker của `#fragment` có thể kết luận không thấy gì, trong khi trình duyệt đã có một đường xử lý dữ liệu riêng. Ngược lại, nếu frontend tự gửi fragment tới API bằng một request mới, server **có thể** thấy dữ liệu trong request mới đó; không nên tuyệt đối hóa “fragment không bao giờ liên quan network”.

### 2.2. DOM XSS không đòi server phản chiếu input

Một trang HTML có thể bất biến:

```html
<div id="preview"></div>
<script src="/assets/preview.js"></script>
```

Nếu `preview.js` đọc `location.hash` và gán vào `innerHTML`, lỗi có thể xảy ra hoàn toàn trong trình duyệt mà **không làm thay đổi một byte HTML response** từ server. Đây là lý do cần phân tích cả script bundle và thao tác thực sau render.

## 3. Mô hình nguyên nhân: source, propagation, sink và điều kiện thực thi

Một phát hiện DOM XSS đáng tin cần xác định ít nhất:

```text
Untrusted source
    ↓
Decode / parse / concatenate / template / event
    ↓
Framework component / helper / state management
    ↓
Sensitive sink (HTML, JS, URL, DOM attribute, ...)
    ↓
Browser interpretation + actual policy (CSP/Trusted Types)
    ↓
Kết quả có thể gây ảnh hưởng bảo mật
```

**Source (nguồn):** dữ liệu attacker hoặc người dùng không được tin cậy hoàn toàn có khả năng tác động tới, trực tiếp hay gián tiếp.

**Propagation (đường truyền):** dữ liệu được đưa qua các biến, event handler, promise, component state, message handler hoặc API helper. Có thể bị biến đổi/escape/sanitize trên đường.

**Sink (đích):** vị trí mà dữ liệu được diễn giải trong ngữ cảnh có khả năng tạo HTML hoặc thực thi mã. Một số sink cần chính xác loại giá trị và chính sách browser mới trở nên nguy hiểm.

**Guard/sanitizer (biện pháp bảo vệ):** chuyển dữ liệu thành text theo đúng ngữ cảnh, sanitizer HTML phù hợp, allowlist URL schemes/hosts, Trusted Types, CSP và kiểm soát nguồn message.

**Reachability:** có người dùng/role/route/feature flag nào thực sự kích hoạt được đường đi không; test có vào được codepath đó dưới bản build đang chạy không.

### 3.1. Đừng gộp “dữ liệu đi đến DOM” thành “DOM XSS”

Ví dụ:

```javascript
const msg = new URLSearchParams(location.search).get("message") || "";
document.querySelector("#message").textContent = msg;
```

Đây là cách hiển thị **văn bản** bằng `textContent`. Dữ liệu vẫn đi từ URL tới DOM, nhưng không bị browser diễn giải thành HTML chỉ vì có ký tự `<` hay `>` trong chuỗi. Một rule SAST báo “URL input reaches DOM” mà không phân biệt sink sẽ tạo false positive.

Ngược lại:

```javascript
const msg = new URLSearchParams(location.search).get("message") || "";
document.querySelector("#message").innerHTML = msg;
```

Ở đây dữ liệu được đưa vào **HTML parsing sink**. Có rủi ro nếu input do người gọi điều khiển chưa được xử lý đúng; việc có thể thực thi JavaScript cụ thể còn phụ thuộc ngữ cảnh DOM, loại nội dung và các chính sách bảo vệ browser.

## 4. Nguồn dữ liệu cần đưa vào phạm vi phân tích

### 4.1. Bảng nguồn phía client

| Nguồn | Ví dụ API / event | Mức độ tin cậy cần xem xét |
|---|---|---|
| **URL query** | `location.search`, `URLSearchParams` | Có thể do liên kết/người gọi điều khiển |
| **URL fragment** | `location.hash`, sự kiện `hashchange` | Không xuất hiện trong HTTP request gốc; vẫn do URL người dùng điều khiển |
| **URL path/referrer** | `location.pathname`, `document.referrer` | Có thể ảnh hưởng DOM; cần hiểu encoding và origin |
| **Cross-window messaging** | `message` event, `event.data` từ `postMessage` | Có thể đến từ cửa sổ/frame khác; phải xác thực origin/source và schema |
| **Web Storage** | `localStorage`, `sessionStorage` | Dữ liệu tồn tại giữa các bước; có thể đã bị ghi bởi luồng khác trên cùng origin |
| **Cookies được JS đọc** | `document.cookie` | Không luôn đáng tin; không dùng cookie như HTML an toàn |
| **Server/API responses** | `fetch`, JSON fields, WebSocket messages | Server “đáng tin” về transport không có nghĩa mọi trường user-generated đã an toàn để render |
| **Form/DOM attributes** | `input.value`, `dataset`, `getAttribute` | Dữ liệu người dùng hoặc HTML đã thay đổi |
| **Third-party scripts/SDK** | Chat widget, analytics, plugin events | Dữ liệu có thể được định dạng/đưa vào DOM bởi code bên thứ ba |
| **Service worker/IndexedDB** | Cached messages, offline records | Có thể được lưu từ một nguồn không tin cậy trước đó |

Nguồn nằm trong cùng origin **không mặc nhiên an toàn** để chèn vào HTML. Origin giới hạn một số quyền truy cập, còn XSS là vấn đề **dữ liệu bị diễn giải sai trong origin đó**.

### 4.2. Fragment: dữ liệu không cần round-trip tới server

Trong SPA, fragment có thể được dùng để điều hướng trang hoặc lưu trạng thái UI:

```javascript
window.addEventListener("hashchange", () => {
  const fragment = location.hash.slice(1);
  // fragment vẫn là input không tin cậy.
  renderPreview(fragment);
});
```

Cần kiểm tra `renderPreview` sử dụng API nào, có decode ở đâu và có một hoặc nhiều đường biến đổi tới sink không.

**Sai lầm khi test:** chỉ đổi query `?message=...` trong khi code đọc `#message`; hoặc chỉ gửi request qua proxy mà không cho browser chạy `hashchange`.

### 4.3. Query parameter: parsing không phải sanitization

`URLSearchParams` hỗ trợ lấy tham số và thực hiện giải mã theo ngữ nghĩa URL/query. Nhưng nó **không biến giá trị thành HTML an toàn**.

```javascript
const params = new URLSearchParams(location.search);
const title = params.get("title") || "";

document.querySelector("#title").innerHTML = title; // Cần rà soát.
```

Dù giá trị được lấy bằng API chuẩn, nguy cơ nằm ở **sink**. Không nên “sửa” bằng cách tự URL-encode thêm một lần hoặc thay thế vài ký tự rồi vẫn chèn chuỗi vào HTML.

### 4.4. `postMessage`: dữ liệu không tin cậy từ cửa sổ khác

`window.postMessage` hợp lệ để giao tiếp giữa frame và window, kể cả cross-origin trong phạm vi API. Handler có thể nhận dữ liệu từ nguồn không dự kiến nếu thiếu kiểm tra.

Ví dụ cần xem xét:

```javascript
window.addEventListener("message", event => {
  document.querySelector("#notice").innerHTML = event.data.message;
});
```

**Hai vấn đề riêng:**

1. Handler chưa kiểm tra **`event.origin` và khi cần `event.source`** so với kênh gửi được tin cậy.
2. `event.data.message` đi trực tiếp vào `innerHTML`.

Ngay cả khi đã kiểm tra origin, **message content vẫn phải được xem là dữ liệu cần render đúng ngữ cảnh**. Origin check không tự sanitize HTML.

Một hướng an toàn hơn:

```javascript
const allowedOrigin = "https://widget.staging.example.test";

window.addEventListener("message", event => {
  if (event.origin !== allowedOrigin) return;
  if (event.source !== document.querySelector("#trusted-frame").contentWindow) {
    return;
  }

  const data = event.data;
  if (data === null || typeof data !== "object") return;
  if (data.type !== "show-notice" || typeof data.message !== "string") return;

  document.querySelector("#notice").textContent = data.message;
});
```

Trong sản phẩm thật, danh sách origin và quan hệ frame phải theo kiến trúc, không hardcode staging vào production; không so origin bằng `endsWith("example.com")` hoặc substring dễ gây nhầm. Khi *gửi* message, ưu tiên `targetOrigin` cụ thể thay vì `"*"` khi thông điệp chứa thông tin nhạy cảm.

### 4.5. Local storage và dữ liệu đã lưu trên backend

Dữ liệu từ `localStorage.getItem("draft")` có thể từng được lưu từ form, message hoặc third-party widget. Dữ liệu bình luận từ `fetch("/api/comments")` có thể đến từ database. **Lưu trữ hoặc đi qua HTTPS không làm giá trị tự trở thành trusted HTML**.

Khi phân tích DOM XSS, cần truy ra *ai có thể ghi giá trị ban đầu* và *vào lúc nào*, chứ không chỉ nhìn dòng `localStorage.getItem` hoặc `response.json()`.

## 5. Những DOM sinks cần biết và cách dùng phù hợp

Không phải API chạm DOM đều có mức rủi ro như nhau.

| Nhóm sink | Ví dụ | Rủi ro / lưu ý |
|---|---|---|
| **HTML parsing** | `element.innerHTML`, `element.outerHTML` | Phân tích chuỗi thành node HTML; có thể tạo ngữ cảnh thực thi |
| **HTML insertion** | `insertAdjacentHTML`, `document.write`, `Range.createContextualFragment` | Diễn giải HTML thay vì chỉ văn bản |
| **Framework raw HTML** | React `dangerouslySetInnerHTML`, Vue `v-html`, Svelte `{@html ...}` | Bỏ qua cơ chế escape mặc định ở một số dạng kết xuất |
| **jQuery HTML APIs** | `.html(value)`, `.append(htmlString)` | Khi truyền chuỗi HTML, có thể tạo node/handler |
| **JavaScript evaluation** | `eval`, `new Function`, `setTimeout(string)` | Diễn giải dữ liệu như mã JS, không nhất thiết cần DOM HTML |
| **Event handler properties/attributes** | Gán handler code không phù hợp, `setAttribute("onclick", value)` | Dữ liệu có thể rơi vào ngữ cảnh thực thi |
| **URL navigation** | `location.href`, `window.open`, `href/src` từ input | Phải kiểm soát URL scheme, origin và ngữ cảnh; không phải URL nào cũng gây XSS |
| **Iframe HTML** | `iframe.srcdoc` | Có thể diễn giải HTML trong frame; chính sách sandbox/origin quan trọng |
| **Template/HTML parser thư viện** | Helper chuyển string sang fragment, widget rich text | Cần đọc implementation, không tin tên helper là sanitizer |

### 5.1. `innerHTML` khác `textContent`

```javascript
const userContent = "<strong data-lab='427'>Xin chào</strong>";

document.querySelector("#a").innerHTML = userContent;
// Tạo một phần tử <strong> trong DOM.

document.querySelector("#b").textContent = userContent;
// Hiển thị nguyên chuỗi chứa <strong> như văn bản.
```

Trong ví dụ, `<strong>` chỉ là markup vô hại để quan sát sự khác nhau. **DOM HTML injection chưa tự chứng minh JavaScript được thực thi**; để ghi finding DOM XSS cần xem khả năng tạo ngữ cảnh thực thi và các chính sách bảo vệ của bản build.

Một lưu ý thường gây nhầm: **`<script>` được chèn bằng `innerHTML` không nhất thiết chạy** trong các browser hiện đại. Một test chỉ đưa chuỗi `<script>...` rồi không thấy chạy **không chứng minh** `innerHTML` an toàn. Ngữ cảnh HTML khác, event handlers hoặc DOM APIs khác có thể tạo hành vi riêng. Đừng suy XSS chỉ từ chuỗi xuất hiện, cũng đừng bác bỏ chỉ từ một loại probe không chạy.

### 5.2. `setAttribute` và URL không phải “luôn an toàn”

```javascript
link.setAttribute("href", userSuppliedUrl); // Cần kiểm URL scheme.
link.textContent = "Xem tài liệu";           // Text content là đúng.
```

Ghi text qua `textContent` không giải quyết việc **`href`** trỏ tới URL có scheme hoặc đích không được phép. Với liên kết hoặc chuyển hướng, cần parse/validate URL theo allowlist scheme (ví dụ `https:`, `http:` nếu policy cho phép) và theo origin/địa chỉ dự kiến. Không tự coi mọi chuỗi bắt đầu bằng `https://` là đúng domain; dùng API `URL` và so sánh thuộc tính có cấu trúc.

Ví dụ chỉ cho phép đường liên kết thuộc origin ứng dụng:

```javascript
function safeLocalHref(candidate) {
  const url = new URL(candidate, window.location.origin);

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Unsupported URL scheme");
  }
  if (url.origin !== window.location.origin) {
    throw new Error("External origin not allowed");
  }
  return url.href;
}

link.href = safeLocalHref(userSuppliedUrl);
```

Đây là **policy minh họa chỉ cho same-origin link**, không phù hợp với mọi sản phẩm; nếu cho liên kết ngoài, xây allowlist và xử lý redirect theo yêu cầu. URL validation bảo vệ đúng *URL context*, không thay cho HTML encoding khi dữ liệu được đưa vào HTML.

### 5.3. Tránh code evaluation trên chuỗi từ input

```javascript
// Không dùng cách này với nội dung do người gọi kiểm soát:
setTimeout(userSuppliedString, 1000);
```

Dùng callback function:

```javascript
setTimeout(() => {
  updateViewWithText(userSuppliedString);
}, 1000);
```

Bản thân callback chỉ an toàn khi `updateViewWithText` xử lý giá trị đúng cách. **Không giải quyết bằng `eval` hoặc `new Function` trong helper “an toàn”**.

## 6. Ví dụ lab: DOM XSS từ URL fragment

Giả sử một ứng dụng demo có ô xem trước nội dung, sử dụng fragment làm input:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Preview lab</title></head>
<body>
  <div id="preview"></div>
  <script src="/assets/preview.js"></script>
</body>
</html>
```

Phiên bản JavaScript cần rà soát:

```javascript
function updatePreview() {
  const raw = window.location.hash.slice(1);
  let value;

  try {
    value = decodeURIComponent(raw);
  } catch {
    value = raw;
  }

  document.querySelector("#preview").innerHTML = value;
}

window.addEventListener("hashchange", updatePreview);
updatePreview();
```

**Phân tích từng bước:**

1. **Source:** `window.location.hash`, có thể được thay đổi bằng một URL do người khác gửi hoặc thao tác điều hướng.
2. **Propagation:** `slice(1)` và `decodeURIComponent` chuyển chuỗi fragment thành nội dung hiển thị; decoding **không phải sanitizer**.
3. **Sink:** `innerHTML` khiến browser tạo DOM nodes từ chuỗi.
4. **Reachability:** Trang `/preview` phải nạp script; hàm chạy khi load hoặc `hashchange`.
5. **Security consequence:** Nếu chuỗi chứa nội dung có thể tạo ngữ cảnh script execution và không được lớp bảo vệ chặn, ứng dụng có nguy cơ DOM XSS.

### 6.1. Kiểm tra sự khác biệt DOM bằng marker vô hại

Dùng marker HTML không có script:

```text
<strong data-probe="dom-lab-427">MARKER_427</strong>
```

Truy cập URL demo:

```text
https://staging.example.test/preview#%3Cstrong%20data-probe%3D%22dom-lab-427%22%3EMARKER_427%3C%2Fstrong%3E
```

Quan sát:

- Với `innerHTML`, browser có thể tạo node `strong` và hiển thị `MARKER_427` dưới dạng markup.
- Với `textContent`, toàn bộ `<strong ...>...</strong>` hiển thị như **chữ**, không tạo node `strong`.

**Kết luận đúng:** marker là bằng chứng **HTML được diễn giải**. Nó chưa tự chứng minh script execution trong cấu hình CSP cụ thể. Một trường hợp kiểm chứng XSS nghiêm túc cần xem khả năng tạo mã hoạt động bằng probe chỉ tác động tới trang lab và đối chiếu policy, không dùng dữ liệu nhạy cảm.

### 6.2. Phiên bản sửa đơn giản

Nếu chức năng chỉ là xem trước **văn bản**:

```javascript
function updatePreview() {
  const raw = window.location.hash.slice(1);
  let value;

  try {
    value = decodeURIComponent(raw);
  } catch {
    value = raw;
  }

  document.querySelector("#preview").textContent = value;
}

window.addEventListener("hashchange", updatePreview);
updatePreview();
```

Sửa sink từ `innerHTML` sang `textContent` làm browser không dùng chuỗi làm HTML. **Không cần thay tất cả ký tự bằng regex tùy tiện**; API text insertion cung cấp ngữ cảnh phù hợp.

### 6.3. Nếu sản phẩm thực sự cần HTML có định dạng?

Ví dụ trình soạn thảo cho phép `<strong>`, `<em>`, danh sách và liên kết. Lúc đó `textContent` không đáp ứng yêu cầu. Có thể dùng **HTML sanitizer được duy trì**, ví dụ DOMPurify, theo allowlist phù hợp. Cần định nghĩa loại thẻ/thuộc tính cho phép, chặn URL scheme nguy hiểm và cập nhật phiên bản thư viện.

```javascript
// Ví dụ minh họa, chỉ hoạt động khi DOMPurify đã được cài đặt và cấu hình.
const sanitized = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

document.querySelector("#rich-preview").innerHTML = sanitized;
```

Không thể chỉ nhìn đoạn này rồi kết luận an toàn cho mọi ngữ cảnh. Cần xác nhận **phiên bản DOMPurify**, cấu hình allowlist, chính sách URL, cách browser/framework xử lý sau sanitize và việc giá trị có bị biến đổi/chèn thêm nội dung sau sanitizer không. **Sanitize trước khi đưa vào HTML sink; không lấy một chuỗi đã sanitize cho HTML để tái dùng trong JS expression, CSS hay URL context khác.**

## 7. Những ngữ cảnh đặc biệt của DOM-based XSS

### 7.1. Event handlers, HTML attributes và inline JavaScript

Ngữ cảnh HTML body khác với ngữ cảnh JavaScript, attribute hoặc URL. Chuỗi được escape đủ cho text node có thể **không an toàn** khi đặt giữa JavaScript string literal hoặc URL scheme.

Ví dụ nguy cơ cấu trúc:

```javascript
const userValue = new URLSearchParams(location.search).get("value") || "";

// Nếu cần sự kiện, gắn callback function tĩnh:
button.addEventListener("click", () => {
  output.textContent = userValue;
});

// Không xây inline handler HTML hoặc code JS từ userValue.
```

Với React, Vue hay Angular, binding dữ liệu vào text nodes thường có cơ chế escape; nhưng dùng raw HTML API hoặc thuộc tính/style/URL đặc biệt có thể bỏ qua hoặc thay đổi ranh giới bảo vệ.

### 7.2. DOM clobbering và biến DOM giả định đáng tin

Một số code dựa vào tên/id phần tử DOM để lấy đối tượng global hoặc config:

```javascript
const target = window.configTarget;
```

Nếu trang cho phép chèn HTML không tin cậy, có thể có trường hợp cấu trúc DOM làm thay đổi cách truy cập tên/id mà script giả định thuộc về object đáng tin. Đây là một chủ đề liên quan (*DOM clobbering*), không nhất thiết luôn là XSS. Khi phân tích, cần xem code phụ thuộc vào DOM global hay config ra sao; đừng gán mọi node có `id` trùng thành lỗ hổng tự động.

### 7.3. Dữ liệu từ WebSocket hoặc SSE

Một WebSocket message có thể chứa nội dung chat do user B gửi, rồi giao diện user A render:

```javascript
socket.addEventListener("message", event => {
  const data = JSON.parse(event.data);
  chatMessage.textContent = String(data.text || "");
});
```

Nguy cơ DOM XSS phát sinh nếu thay `textContent` bằng HTML sink và không xử lý nội dung phù hợp. DAST thuần HTTP crawl có thể không mô phỏng được **bước kết nối, subscription và message**. Test cần tạo message giả trong kênh được phép và theo dõi browser DOM.

### 7.4. Backend API trả JSON không có HTML vẫn tạo DOM XSS

Ví dụ API trả:

```json
{
  "title": "<em>Ghi chú thử nghiệm</em>",
  "owner": "qa-an"
}
```

HTTP response `Content-Type: application/json` tự nó không làm browser diễn giải `title` thành HTML; nhưng nếu frontend nhận JSON rồi gán `title` vào `innerHTML`, khả năng HTML injection phát sinh ở phía client. Scanner chỉ kiểm response JSON mà không chạy frontend dễ bỏ sót.

## 8. SPA và framework: tự động escape có giới hạn

Framework thường cung cấp API an toàn khi render dữ liệu như **text**, nhưng nhiều framework cũng có lối đi cố ý cho raw HTML.

| Framework/kiểu code | Cách render mặc định / an toàn hơn | API cần đặc biệt xem xét |
|---|---|---|
| **React** | `{userText}` trong JSX được render theo cơ chế escape | `dangerouslySetInnerHTML`, thao tác DOM trực tiếp qua `ref` |
| **Vue** | Nội suy `{{ userText }}` render text | `v-html`, custom directives, direct DOM manipulation |
| **Angular** | Template interpolation và một số binding có xử lý ngữ cảnh; HTML binding thường được framework sanitize theo policy | `bypassSecurityTrustHtml` và các bypass APIs, direct DOM/ElementRef |
| **Svelte** | Interpolation mặc định là text | `{@html expression}` |
| **jQuery / vanilla JS** | `.text(...)`, `textContent` | `.html(...)`, `append(string HTML)`, `innerHTML` |
| **Server templates + client hydration** | Có thể escape ở server và hydrate ở client | Helper raw-HTML ở server/client, plugin component, data attributes |

### 8.1. React: nội suy text khác raw HTML

```jsx
function Profile({ nickname }) {
  return <p>{nickname}</p>; // Text rendering theo cơ chế React.
}
```

Nếu sản phẩm cho phép rich text:

```jsx
function RichDescription({ sanitizedHtml }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />
  );
}
```

Tên biến `sanitizedHtml` **không chứng minh** nó thật sự đã được sanitize đúng. Phải truy nguồn dữ liệu, nơi tạo chuỗi, thư viện/policy sanitization và các đoạn code khác có thể thay đổi giá trị sau đó. Với rich HTML, nên có component chuyên dụng, interface rõ và tests, tránh để mọi component tự chọn `dangerouslySetInnerHTML`.

### 8.2. Angular: không gộp binding mặc định và bypass

Angular có cơ chế sanitization cho các kiểu binding/contexts nhất định và API cho phép developer **đánh dấu giá trị đã tin cậy**. Dùng API như `bypassSecurityTrustHtml` khi chưa xác minh source có thể vô hiệu hóa một lớp bảo vệ quan trọng.

Cần phân tích **đúng version, security context, sink và nguồn giá trị**, không phát cảnh báo “mọi `[innerHTML]` đều XSS” khi framework có sanitization được áp dụng. Nhưng cũng không xem tên framework là bảo đảm nếu code dùng direct DOM hoặc bypass.

### 8.3. Server-side rendering và hydration

Trong ứng dụng SSR/hydration, dữ liệu có thể được server escape an toàn trong HTML ban đầu, sau đó client component dùng lại data và đưa tới raw HTML sink khi cập nhật. Khi kiểm thử:

1. Lưu **response HTML ban đầu**.
2. Chờ frontend JavaScript/hydration chạy.
3. Kiểm **DOM cuối** và các thay đổi sau tương tác.
4. Đối chiếu input và user/role ở cả hai giai đoạn.

**Một response an toàn không bảo đảm DOM sau hydration vẫn an toàn.**

## 9. Phòng vệ theo ngữ cảnh: escape, sanitize, validate và kiểm soát sink

Không có một hàm `escapeEverything()` đúng cho mọi kiểu đầu ra. Chính sách nên bắt đầu bằng câu hỏi: **dữ liệu có thật sự cần trở thành HTML/JavaScript/URL hay chỉ cần hiển thị?**

### 9.1. Ưu tiên API xử lý text

Với dữ liệu là tên, bình luận dạng text, nhãn, thông báo:

```javascript
heading.textContent = displayName;
note.appendChild(document.createTextNode(commentText));
```

Đây là lựa chọn đơn giản, giảm việc phải tự quản escaping cho HTML text context.

### 9.2. Rich HTML cần sanitizer có chính sách rõ

Nếu nghiệp vụ cần HTML:

- Chỉ cho các thẻ và attribute được duyệt.
- Kiểm URL scheme cho liên kết/ảnh tương ứng.
- Tránh chèn thêm markup không tin cậy **sau khi** sanitize.
- Pin/cập nhật thư viện và tạo regression fixtures khi nâng phiên bản.
- Không dùng một kết quả sanitize HTML trong **JS string, CSS, SVG hoặc URL context** mà không xem lại.
- Xem cấu hình framework và Trusted Types nếu ứng dụng hỗ trợ.

**CSP, Trusted Types và sanitizer là các lớp bảo vệ bổ sung nhau**, không thay thế thiết kế API an toàn.

### 9.3. Không đặt niềm tin vào tên function

```javascript
function sanitize(value) {
  return value.replaceAll("<", "");
}
```

Tên `sanitize` không khiến xử lý đúng. Regex loại ký tự `<` không phải sanitizer HTML tổng quát, và càng không kiểm URL scheme hay JavaScript context. Khi triage SAST, không đánh dấu một function thành “sanitizer” chỉ dựa vào tên.

### 9.4. URL validation là một policy khác HTML sanitization

Ví dụ một link:

```javascript
const target = new URL(untrustedHref, location.origin);
if (target.protocol !== "https:" || target.origin !== location.origin) {
  throw new Error("URL not allowed");
}
anchor.href = target.href;
anchor.textContent = "Tải tài liệu";
```

Chính sách này chặn URL khác protocol/origin trong mô hình chỉ cho phép HTTPS same-origin. Nếu website có HTTP trong lab hoặc có link bên thứ ba được duyệt, phải chọn policy khác. **Không đặt mọi URL không cùng origin vào `innerHTML` với hy vọng sanitizer sẽ xử lý nghiệp vụ redirect**.

## 10. CSP và Trusted Types: bảo vệ chiều sâu, không phải bằng chứng “không lỗi”

### 10.1. Content Security Policy (CSP)

CSP có thể giới hạn nguồn script, script inline, dynamic evaluation và các hành vi browser khác, tùy directive/chính sách. Ví dụ định hướng:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Đây là **chính sách minh họa**, chưa bao gồm mọi tài nguyên và ngoại lệ cần thiết của ứng dụng. Các sản phẩm dùng CDN, iframe, nonce/hash, OAuth flow hoặc third-party scripts phải thiết kế đầy đủ.

Điểm cần biết:

- `Content-Security-Policy-Report-Only` chỉ dùng quan sát/báo cáo; **không chặn** như policy enforcement.
- Chính sách cho phép `'unsafe-inline'` hoặc `'unsafe-eval'` có thể làm giảm hiệu quả phòng XSS đối với những cơ chế liên quan.
- CSP không thay thế việc **không đưa input vào sink nguy hiểm**.
- Một browser có thể không hỗ trợ tất cả directive; cần kiểm tra trên ma trận browser của sản phẩm.
- Trang có thể bị HTML injection dù một kiểu script execution bị CSP ngăn; không kết luận toàn bộ rủi ro biến mất từ một phép thử không chạy.

### 10.2. Trusted Types

Trusted Types là một cơ chế hỗ trợ giới hạn việc truyền **chuỗi chưa được tin cậy** vào một số injection sinks trong browser có hỗ trợ. Ví dụ directive được dùng trong một số triển khai:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Trong browser hỗ trợ enforcement, một số thao tác như gán string trực tiếp vào HTML injection sink có thể bị chặn khi chính sách yêu cầu đối tượng Trusted Types phù hợp. Ứng dụng cần **policy tạo TrustedHTML đúng cách**, thường sau sanitization; không tạo policy “đánh dấu mọi string là tin cậy” để làm hết lỗi.

**Đánh giá đúng:** Trusted Types hữu ích để giảm đường sink, nhưng có giới hạn hỗ trợ browser, cấu hình và loại sink. Nó không tự xác minh nguồn input hay quyền truy cập. Khi test trên một browser không hỗ trợ, kết quả phải được ghi rõ là **không kiểm chứng được enforcement** chứ không coi đã an toàn.

### 10.3. Test CSP và Trusted Types cần hai cấp

1. **Configuration tests:** header enforced hay report-only? Directive có áp dụng đúng document? Có inline/eval exceptions?
2. **Behavior tests:** trên browser/version thực, DOM sink có bị chặn hoặc xử lý an toàn không? Nếu bị chặn, có lỗi tính năng và khả năng fallback nguy hiểm không?

Đừng đóng cảnh báo `innerHTML` chỉ vì response có một header CSP; phải xác minh code path, chính sách, browser và tác động thực.

## 11. SAST: Semgrep/CodeQL tìm được gì?

**SAST** phân tích JavaScript/TypeScript, JSX hoặc các biểu diễn mã để tìm **sinks nguy hiểm, nguồn dữ liệu và đường truyền**. Nó đặc biệt có ích cho DOM XSS vì URL fragment và state phía browser có thể **không xuất hiện trong HTTP traffic gốc**.

### 11.1. Bản đồ code nên rà soát

1. Các nguồn: `window.location`, `document.URL`, `document.referrer`, `message` event, Web Storage, dữ liệu API và form values.
2. Các sink: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, raw HTML templates, `eval`/`Function`, URL/attribute sinks.
3. Các propagation helpers: formatter, renderer, state store, component props, promises, event handlers, router.
4. Các sanitizer/guards: `textContent`, framework auto-escaping, DOMPurify, Trusted Types, URL allowlist, origin validation.
5. Code được build thực tế: `src`, generated frontend, lazy-loaded chunks, dynamic imports, embedded scripts và legacy jQuery.
6. Cấu hình runtime: CSP enforcement, feature flags, route authentication và deployment-specific bundles.
7. Những đường cross-service: API trả rich text, websocket, third-party SDK, service worker và dữ liệu đã lưu.

### 11.2. Ví dụ Semgrep pattern audit

Rule minh họa nhằm **đánh dấu các assignment vào `innerHTML`** để review:

```yaml
rules:
  - id: js-review-innerhtml-assignment
    languages: [javascript, typescript]
    severity: WARNING
    message: >
      Rà soát nguồn dữ liệu trước khi gán innerHTML;
      ưu tiên textContent hoặc sanitizer theo HTML context.
    pattern: $ELEMENT.innerHTML = $VALUE
```

**Rule này cố ý không kết luận XSS:**

- `$VALUE` có thể là một hằng HTML hoàn toàn do developer kiểm soát.
- `$VALUE` có thể đã được sanitize đúng, hoặc được kiểm soát bằng Trusted Types phù hợp.
- Rule không khẳng định user có thể tác động tới `$VALUE`.
- Có thể bỏ sót `insertAdjacentHTML`, `outerHTML`, framework raw HTML, helper wrapper và code biến đổi.
- Rule có thể match trên một vài cách gán nhưng bỏ sót AST pattern/variant khác theo version.

Trước khi dùng làm quality gate, chạy Semgrep trên **fixture mã an toàn/không an toàn**, pin phiên bản rule/engine và kiểm chứng số lượng findings. Không đổi severity thành “critical vulnerability” chỉ vì có `innerHTML`.

### 11.3. Taint analysis có ích nhưng phải mô hình đúng source/sink

Một rule hoặc CodeQL path query chuyên sâu có thể theo:

```text
window.location.hash
   ↓
decodeURIComponent
   ↓
renderPreview
   ↓
component state / helper
   ↓
element.innerHTML
```

Nhưng có các giới hạn:

- Source có thể được đọc qua alias hoặc helper tên khác.
- Propagation có thể qua asynchronous callback, event bus, state management hoặc closure.
- Framework rendering có thể được transform khi build.
- Sanitizer có thể là wrapper do công ty viết mà tool không hiểu.
- Query không phải lúc nào cũng mô hình đúng điều kiện runtime/CSP/browser.
- Generated/minified bundle có thể khó mapping ngược về source gốc.
- Dynamic imports, build flags hoặc code bị excluded làm scan thiếu phạm vi.

Đừng tự coi mọi function tên `escape` hoặc `sanitize` là sanitizer hợp lệ. Đối chiếu ngữ cảnh mà dữ liệu được dùng sau đó. **“No source-to-sink path found” không đồng nghĩa không có đường đi thật** nếu mô hình chưa bao phủ framework hoặc file.

### 11.4. CodeQL kết quả không phải bằng chứng khai thác tự động

CodeQL với JavaScript/TypeScript có thể hỗ trợ phân tích dataflow/taint và một số lớp XSS; custom query có thể theo những sink hoặc wrapper riêng. Tuy nhiên, **không mặc định mọi pack/query đều tìm được mọi DOM-based XSS** và không coi trace theo mô hình là chứng minh script thực thi ở browser.

Mỗi finding cần đọc:

- Source input cụ thể và điều kiện người dùng tác động được.
- Đường truyền tới sink; các biến đổi trên đường.
- Sink và loại ngữ cảnh HTML/JS/URL.
- Guard/sanitizer có thực thi trước sink không.
- Runtime route/role/browser và CSP/Trusted Types.
- Bằng chứng kiểm thử động nếu cần xác minh khả năng thực thi.

### 11.5. Cảnh báo tương tự nhau nhưng chưa chắc duplicate

Một source `location.hash` có thể đi tới `innerHTML` của hai component khác nhau ở hai route; có thể là hai đường rủi ro riêng. Ngược lại, Semgrep và CodeQL cùng báo **một source→sink→route→interaction** có thể là hai báo cáo về một root cause.

Giữ mối liên hệ **raw alerts → root cause → risk paths → test cases**. Không xóa đường thứ hai chỉ vì cùng function renderer hoặc cùng file/dòng.

## 12. DAST: vì sao scanner chỉ xem HTTP thường bỏ sót DOM XSS?

Một DAST scanner HTTP truyền thống nhìn những thứ có thể lấy qua request/response: status, header, body, redirect, cookie và một số hành vi mạng. Nhưng **DOM XSS có thể chỉ xảy ra sau khi JavaScript chạy và người dùng thực hiện tương tác**.

### 12.1. Bốn lớp quan sát khác nhau

| Lớp | Công cụ quan sát được | Thường không chứng minh được |
|---|---|---|
| **HTTP proxy/passive scan** | URL request, HTTP response, headers, cookies | DOM sau JS, `hashchange`, code evaluation |
| **Active request mutation** | So response khi đổi query/header/body | Luồng không dựa HTTP phản hồi, postMessage, event-driven DOM |
| **Browser-based crawling/rendering** | DOM sau load, các route và event được công cụ kích hoạt | Mọi state/feature flag, mọi callback không được thao tác |
| **Purpose-built browser tests / instrumentation** | Biến state, DOM, console, browser behavior theo kịch bản | Toàn bộ rủi ro nếu tests chỉ có vài route hoặc một browser |

Một browser-capable DAST **có cơ hội** nhìn nhiều hành vi DOM hơn, nhưng vẫn phụ thuộc trang được mở, JS có chạy, tài khoản có quyền, các event có được kích hoạt và công cụ có phát hiện đúng ngữ cảnh hay không.

### 12.2. Những đường thường bị bỏ sót

- Fragment `#...` không đi qua server trong request gốc.
- SPA route chỉ được nạp sau khi click một control hoặc chuyển user state.
- `postMessage` chỉ tới khi một iframe/window gửi message đúng thời điểm.
- Nội dung websocket chỉ xuất hiện sau subscribe hoặc thao tác chat.
- UI chỉ hiển thị editor/admin panel khi có quyền; scanner đang anonymous.
- Lazy-loaded component chỉ tải sau scroll, click hoặc feature flag.
- Test input bị browser/router/URL parser chuyển đổi trước khi tới sink.
- DOM sink được gọi ở callback sau delay hoặc tác vụ bất đồng bộ.
- Một môi trường có CSP/Trusted Types khác production.
- Scanner chạy trên browser không hỗ trợ một cơ chế hoặc khác version production.

**Không nhìn thấy payload trong HTTP response không phải false positive bằng chứng; có thể scanner chưa nhìn đúng lớp.**

### 12.3. ZAP passive, active và AJAX/browser discovery

**OWASP ZAP** có khả năng proxy, spider, passive/active scan và các tính năng browser/AJAX tùy phiên bản và add-ons. Khi đánh giá DOM XSS:

1. Xác định chức năng **browser rendering hoặc AJAX spider** nào thực sự được dùng.
2. Bảo đảm scanner truy cập đúng route và nạp được JavaScript bundle.
3. Cấu hình Context, authentication và các tài khoản thử nghiệm.
4. Import API routes hoặc seed browser interactions khi crawler không tìm thấy.
5. Quan sát DOM **sau render**, không chỉ raw HTTP response.
6. Kiểm chứng những nguồn client-side như fragment, `postMessage` và Web Storage có được thử chưa.
7. Lưu URL/role/browser version và bằng chứng phản hồi/DOM cho từng phát hiện.
8. Chỉ chạy active scan trên staging được cấp phép; không cho crawler tự quét IdP hay dịch vụ thứ ba.

**ZAP Baseline** thông thường tập trung vào passive scan trên các URL quan sát được. Một báo cáo baseline `0 high alerts` **không chứng minh** không có DOM-based XSS; thậm chí có thể frontend chưa render hoặc scanner chỉ ở trang login.

### 12.4. Browser coverage cần gắn với event, không chỉ URL

Ví dụ một SPA có `/profile`:

```text
GET /profile
    → load bundle
    → click "Preview" button
    → paste text into editor
    → trigger "preview:update" event
    → raw HTML sink được gọi
```

Nếu scanner chỉ mở `GET /profile` mà không click hoặc gửi event, **URL đã được crawl** nhưng **đường nguy hiểm chưa hề được kích hoạt**. Báo cáo nên đo **route × event/interaction × source × sink × identity**, không chỉ số URL.

## 13. Đọc bằng chứng DAST đúng cách

### 13.1. Tín hiệu yếu và tín hiệu mạnh

| Quan sát | Ý nghĩa | Giới hạn |
|---|---|---|
| Marker xuất hiện trong HTML response | Có thể có phản chiếu server | Chưa chứng minh DOM XSS |
| Marker xuất hiện trong `textContent` | Dữ liệu được hiển thị như text | Không chứng minh code execution |
| Marker tạo ra node HTML ngoài mong đợi | Có HTML interpretation từ input | Chưa chắc JS chạy do browser/CSP |
| Browser ghi nhận một code-execution probe **vô hại trong lab** | Bằng chứng mạnh hơn về đường thực thi | Cần xác minh probe không đến từ script test khác |
| Script báo lỗi tại `innerHTML` do Trusted Types | Sink bị cơ chế bảo vệ chặn trong browser đó | Chưa chứng minh không có sink khác hoặc browser khác |
| CSP vi phạm `script-src` | Một hành vi đã bị policy ngăn | Chưa đủ để kết luận mọi đường XSS đều bị ngăn |
| Không có marker sau quét | Có thể route/event không chạy hoặc sink không khớp | Không đồng nghĩa an toàn |
| Alert chỉ có rule `innerHTML` | Có sink đáng review | Không đủ để khẳng định input attacker-controlled |

### 13.2. Bản ghi nên có

```yaml
testId: DOM-XSS-04
environment: staging
buildId: web-preview-427
source: location.hash
route: /preview
identity: qa-viewer
interaction: page-load-and-hashchange
sink: "#preview.innerHTML"
browser: "headless Chromium, pinned version in test runner"
expected: "User-controlled markup must remain text"
observed: "DOM created an unexpected strong element from lab marker"
executionEvidence: "not asserted by harmless markup probe"
cspMode: "enforced policy; recorded separately"
status: REVIEW_REQUIRED
evidence: "redacted/dom-xss-04.json"
```

Đây là **mẫu dữ liệu giả**, không phải kết quả đã chạy. Nếu chưa kiểm chứng execution, ghi đúng `REVIEW_REQUIRED` hoặc `INCONCLUSIVE` theo policy, **không tự nâng thành confirmed script execution**.

### 13.3. Bằng chứng từ browser cần so với nguồn input

Ghi:

- URL và fragment/query (đã lọc dữ liệu nhạy cảm).
- Dữ liệu cụ thể được chèn vào trang, marker duy nhất theo test.
- DOM trước/sau tương tác và selector liên quan.
- JS bundle/commit hoặc source map tương ứng với build.
- Console errors, CSP/Trusted Types enforcement nếu liên quan.
- Network requests chỉ trong scope test.
- Principal và feature flags cần để kích hoạt flow.
- Sự khác biệt giữa expected và observed.

Không nên thu thập **cookie, localStorage có secret, bearer token hoặc session ID** chỉ để làm bằng chứng XSS. Nếu cần chụp screenshot DOM, dùng fixture không chứa thông tin thật và giới hạn quyền xem artifact.

## 14. Thực hành Playwright: kiểm chứng DOM không diễn giải markup

Browser automation giúp đưa DOM XSS vào kiểm thử hồi quy ở **đúng ngữ cảnh client-side** mà API test thuần HTTP không quan sát được.

### 14.1. Chuẩn bị lab

Giả định đã có trang `/preview` và bản sửa dùng `textContent` như mục 6. Chạy trên server test cục bộ `http://127.0.0.1:3000` hoặc preview environment được phép, dùng **bản build mà CI kiểm tra**.

Ví dụ test bằng Playwright Test (JavaScript):

```javascript
import { test, expect } from "@playwright/test";

test("URL fragment is rendered as text, not parsed as HTML", async ({ page }) => {
  const marker =
    '<strong data-dom-probe="qa-427">LAB_MARKER_427</strong>';

  await page.goto(
    "http://127.0.0.1:3000/preview#" + encodeURIComponent(marker)
  );

  // Người dùng nhìn thấy nguyên văn chuỗi, không mất các dấu < >.
  await expect(page.locator("#preview")).toHaveText(marker);

  // Marker không được biến thành HTML element từ input.
  await expect(
    page.locator('[data-dom-probe="qa-427"]')
  ).toHaveCount(0);
});
```

Nếu bản demo dùng `innerHTML`, test có thể thất bại vì node `strong` được tạo thay vì chuỗi literal. Nếu code dùng `textContent`, test đạt cho kịch bản cụ thể này.

**Điều test chứng minh:** ứng dụng không diễn giải **marker HTML này** thành node tại `#preview` trong build/browser đã chạy. **Điều chưa chứng minh:** mọi loại JavaScript execution đều bị chặn, mọi route và mọi source→sink đều an toàn.

### 14.2. Kiểm chứng event-driven DOM

Vì DOM XSS có thể chỉ xảy ra sau một event, test phải **kích hoạt event**:

```javascript
test("hashchange does not create HTML from client input", async ({ page }) => {
  await page.goto("http://127.0.0.1:3000/preview");

  const marker = '<em data-dom-probe="hash-427">HASH_427</em>';

  await page.evaluate(value => {
    location.hash = encodeURIComponent(value);
  }, marker);

  await expect(page.locator("#preview")).toHaveText(marker);
  await expect(page.locator('[data-dom-probe="hash-427"]')).toHaveCount(0);
});
```

Đây là test minh họa; khi SPA router dùng fragment để điều hướng, phải chọn route/hash structure phù hợp để không làm route bị đổi sang trang khác. Không đánh `PASS` nếu script chưa nạp hoặc event handler không chạy: một positive control với fragment đơn giản nên xác minh `#preview` **thực sự cập nhật**.

### 14.3. Test nhiều source và interaction

| Test ID | Source | Kích hoạt | Expected |
|---|---|---|---|
| DOM-01 | `location.search` | Điều hướng `?title=...` | Text hiển thị nguyên văn, không tạo node ngoài ý định |
| DOM-02 | `location.hash` | Load trang | Không parse HTML từ fragment |
| DOM-03 | `location.hash` | `hashchange` sau load | Không parse HTML từ event-driven input |
| DOM-04 | `message` event | Message giả từ origin không được phép | Handler bỏ qua message |
| DOM-05 | `message` event | Message hợp lệ từ frame được phép | Dữ liệu được hiển thị bằng text/sanitize đúng |
| DOM-06 | API JSON | Render danh sách bình luận test | Trường user text không thành HTML |
| DOM-07 | `localStorage` | Khôi phục draft | Không chèn raw HTML |
| DOM-08 | Chat websocket | Nhận message giả | Text render đúng, không code execution |
| DOM-09 | Rich text editor | Nội dung thẻ nằm trong allowlist | Chức năng định dạng hợp lệ |
| DOM-10 | Rich text editor | Nội dung ngoài allowlist | Được xử lý/loại bỏ theo policy, không có sink nguy hiểm |

### 14.4. Phép thử execution trong lab: chỉ dùng marker cục bộ nếu thực sự cần

Nếu tổ chức yêu cầu xác minh **script execution** thay vì HTML injection, có thể dùng một probe vô hại trong ứng dụng lab do nhóm sở hữu để chỉ đổi **một biến toàn cục của trang test**. Ví dụ biểu diễn ý tưởng, không dùng trong hệ thống thật:

```text
Lab-only condition:
  window.__labDomProbe starts as false
  browser-controlled markup triggers an event
  event handler, if interpreted, sets __labDomProbe = true

Record:
  whether the variable changed,
  browser/CSP policy,
  relevant source and sink,
  route and build.
```

Không thu thập dữ liệu, không gọi URL ngoài, không chuyển tiếp cookie và không thử trên tài khoản khách hàng. **Một probe bị CSP chặn không có nghĩa việc dùng `innerHTML` đã đúng thiết kế**; ghi rõ HTML injection vẫn có thể xảy ra và đánh giá theo mô hình bảo vệ.

### 14.5. Một test xanh vẫn có thể là false negative do chưa tới codepath

Trước khi coi kết quả PASS:

1. Chứng minh trang và JavaScript bundle đã tải.
2. Chứng minh test user/role đã tới đúng component.
3. Xác minh marker đi tới hàm render và một control hợp lệ được hiển thị.
4. Chờ event/async task trong timeout hợp lý; không dùng sleep vô hạn.
5. Kiểm tra console/script exceptions có làm handler ngừng chạy không.
6. Ghi browser/version và CSP mode.
7. Lưu screenshot/DOM evidence đã redact nếu phù hợp.

Nếu không đến được codepath, trạng thái đúng là **NOT_RUN** hoặc **COVERAGE_GAP**, không phải PASS.

## 15. Kiểm thử `postMessage` và giao tiếp frame trong môi trường được phép

Một ứng dụng có thể nhận dữ liệu từ iframe do tổ chức sở hữu. Test nên xác minh **hai điều kiện độc lập**: nguồn gửi có được tin cậy không và nội dung được đưa vào DOM có an toàn không.

### 15.1. Các ca kiểm

| Case | Nguồn message | Payload | Expected |
|---|---|---|---|
| MSG-01 | Frame đã được phê duyệt | Text hợp lệ | Hiển thị nguyên văn text |
| MSG-02 | Origin không nằm trong allowlist | Text bình thường | Handler bỏ qua theo policy |
| MSG-03 | Origin hợp lệ nhưng schema sai | Object thiếu `type`/`message` | Không render, không exception làm hỏng UI |
| MSG-04 | Origin hợp lệ, dữ liệu chứa marker markup | Chuỗi HTML vô hại | Không trở thành node/script nếu policy chỉ cho text |
| MSG-05 | Origin đúng nhưng `event.source` khác frame được duyệt | Text bất kỳ | Bị bỏ qua nếu app yêu cầu source binding |
| MSG-06 | Gửi message chứa dữ liệu bí mật tới `targetOrigin="*"` | Mẫu thiết kế cần review | Không truyền secret tới target không xác định |

Một handler có `event.origin` check nhưng chèn `event.data` bằng `innerHTML` vẫn có thể bị DOM XSS nếu **nguồn tin cậy có dữ liệu user-generated**. Ngược lại, handler dùng `textContent` mà không check origin vẫn có thể có lỗi **nhầm ngữ cảnh/giả mạo thông báo**, dù chưa chắc là XSS. **Không gộp mọi lỗi message thành XSS**.

## 16. Những tình huống false positive và false negative thường gặp

### 16.1. False positive: báo sink nhưng dữ liệu là hằng do developer tạo

```javascript
panel.innerHTML = "<p class='note'>Hệ thống đang bảo trì</p>";
```

Một rule pattern có thể báo `innerHTML`, nhưng giá trị trong ví dụ là hằng do developer kiểm soát. Nếu không có đường cho dữ liệu không tin cậy ảnh hưởng chuỗi này, **cáo buộc DOM XSS từ input có thể là false positive**; tuy vậy tổ chức có thể vẫn khuyến nghị API không raw HTML theo coding standard.

### 16.2. False positive: input vào text sink an toàn

```javascript
panel.textContent = location.hash.slice(1);
```

Nếu một query gắn nhãn DOM XSS chỉ vì source `location.hash` đi tới `panel`, nó đã bỏ qua ngữ nghĩa của `textContent`. Phải xem thực tế có đường nào khác chuyển dữ liệu thành HTML hay không.

### 16.3. Tín hiệu không đủ: DOM node được tạo nhưng không có script execution

Marker `<em data-test="x">test</em>` trở thành node trong DOM, chứng minh HTML parsing. Chưa đủ kết luận exploit có thể chạy JS trong browser đang dùng. Nhưng cũng **không được đóng là false positive chỉ vì một probe script cụ thể bị CSP ngăn**; xem sink, policy, khả năng rẽ sang ngữ cảnh thực thi và mức độ rủi ro HTML injection.

### 16.4. False negative: scanner chỉ nhìn server response

Trang `/preview` tải script đọc `location.hash` nhưng HTTP response luôn như nhau. HTTP-only scanner không gửi fragment qua browser hoặc không chạy script sẽ không quan sát đường này. Đây thường là **coverage limitation**; không nên đổ lỗi cho một rule HTTP detection vốn không được thiết kế cho DOM.

### 16.5. False negative: auth/route/interaction chưa đúng

Scanner vào `/login` thay vì `/profile/edit`, hoặc không kích hoạt event mở preview. Nó có thể trả báo cáo xanh và 0 findings. Đúng hơn là **AUTH_NOT_VERIFIED** hoặc **NOT_RUN** cho component chưa được kiểm tra.

### 16.6. Cùng dấu hiệu nhưng nguyên nhân khác

| Tín hiệu | Giả thuyết cần phân biệt | Cách xác minh |
|---|---|---|
| HTML marker xuất hiện trong response | Reflected output từ server | Xem raw response và encoding |
| Marker chỉ xuất hiện sau JS | DOM-based rendering | Xem source→sink và DOM mutation |
| Browser bị CSP block | Code execution bị policy chặn | Xem header enforced, console, sink và browser |
| Sanitizer nhận input trước sink | Có thể có bảo vệ đúng | Kiểm allowlist, framework context và biến đổi sau sanitize |
| DOM không đổi khi test | Event không chạy, selector sai, hoặc guard hoạt động | Positive control và instrumented path |
| User admin thấy raw preview, viewer không | Rủi ro tùy role/route | Kiểm thực tế có actor kiểm soát input và người bị ảnh hưởng |
| POST API tạo comment rồi viewer khác bị tác động | Có thể stored DOM XSS | Theo dõi dữ liệu từ storage qua API tới frontend sink |

## 17. Ma trận coverage: từ mã nguồn tới phiên trình duyệt

Đối với DOM-based XSS, **“scan bao nhiêu URL” là thước đo quá hẹp**. Cần quản lý các **đường nguồn→sink** mà một actor có thể kích hoạt.

### 17.1. Scope contract tối thiểu

```yaml
assessment:
  service: web-frontend
  environment: staging
  buildId: frontend-preview-427
  approvedOrigin: "https://staging.example.test"
  allowedBrowser: "pinned Chromium test runner"
  authIdentities: [qa-viewer, qa-editor]

requiredFlows:
  - id: DOM-HASH-01
    route: /preview
    source: location.hash
    trigger: load-and-hashchange
    sink: "#preview render"
    expected: text-only
  - id: DOM-MSG-02
    route: /dashboard
    source: postMessage
    trigger: trusted-and-untrusted-frame-messages
    sink: "#notice render"
    expected: origin-validation-plus-text-render
  - id: DOM-API-03
    route: /comments
    source: GET /api/comments response
    trigger: authenticated-render
    sink: "comment component"
    expected: html-escaping
```

Đây là **dữ liệu minh họa** của scope contract, không phải cấu hình ZAP/Playwright có thể chạy nguyên xi. `sink` ở đây là điểm kiểm thử dự kiến, cần nối với codepath thực.

### 17.2. Báo cáo bốn lớp coverage

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| **SAST source coverage** | Đã quét đúng JavaScript/TypeScript, templates, chunks, framework wrappers chưa? | Paths scanned/skipped, build/commit, rule version |
| **Route coverage** | Đã mở được trang/UI cần kiểm? | Browser URL, auth context, load status |
| **Interaction coverage** | Đã kích hoạt click, hashchange, message, websocket, editor state? | Trace events, test case status |
| **Source–sink behavior coverage** | Input có tới sink không? Được xử lý thành text hay HTML? | DOM snapshot, assertions, sanitization/CSP evidence |

Nếu SAST không phân tích một lazy-loaded module và DAST không mở màn hình chứa module đó, **cả hai đều có khoảng trống trên cùng đường rủi ro**. Không lấy 0 findings từ hai công cụ làm bằng chứng độc lập rằng module an toàn.

### 17.3. Các trạng thái báo cáo

- `PASS`: test được thực thi, positive control xác minh đúng codepath, kết quả đáp ứng kỳ vọng trong browser/build đã nêu.
- `FAIL_CONFIRMED`: có bằng chứng vi phạm chính sách và/hoặc script execution trong lab ở source–sink cụ thể.
- `REVIEW_REQUIRED`: phát hiện HTML sink/markup interpretation nhưng chưa kết luận khả năng XSS hoặc tác động.
- `FALSE_POSITIVE`: chứng minh cáo buộc của scanner sai trong ngữ cảnh cụ thể, có trace/evidence.
- `INCONCLUSIVE`: thiếu chứng cứ về CSP/browser, sanitizer, reachability hoặc kết quả.
- `NOT_RUN`: test chưa chạy vì thiếu account, script, route hoặc môi trường.
- `COVERAGE_GAP`: module/interaction/source–sink cần kiểm chưa được bao phủ.

**`NOT_RUN` và `INCONCLUSIVE` không được tự chuyển thành `PASS`** chỉ vì pipeline đã hoàn thành hoặc scan báo 0 findings.

## 18. CI/CD: đưa DOM XSS vào cổng kiểm chứng có ý nghĩa

### 18.1. Pipeline gợi ý

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["SAST Semgrep/CodeQL\nJS/TS/components/bundles"]
    A --> C["Unit tests\nrender helpers, sanitizers"]
    B --> D["Triage source→sink\nvà scan coverage"]
    C --> E["Build frontend\npin dependencies"]
    E --> F["Deploy preview/staging\nCSP/headers phù hợp"]
    F --> G["Browser smoke test\nđúng route/role/bundle"]
    G --> H["Playwright/browser tests\nquery, hash, message, API"]
    G --> I["ZAP passive/active\ntrong scope đã duyệt"]
    H --> J["DOM evidence\nCSP/Trusted Types behavior"]
    I --> J
    D --> K["Quality gate\nfindings + coverage"]
    J --> K
    K --> L["Artifact đã redact\ncleanup fixtures"]
```

### 18.2. Phân tầng job

| Mốc | Công việc | Điều kiện đạt |
|---|---|---|
| **Mỗi PR** | Static rules trên JS/TS + unit tests DOM helper | Không có finding mới chưa triage; text/sanitizer tests đạt |
| **Build** | Dependency review, source map/chunk inventory | Bundle được build đúng commit; không bỏ module cần quét |
| **Preview** | Browser tests cho source–sink quan trọng | Route, event, DOM assertion thực sự chạy |
| **DAST staging** | ZAP Context/auth + browser discovery, active scan được phép | Crawler/scan scope đúng và bằng chứng có ý nghĩa |
| **Pre-release** | CSP/Trusted Types enforcement trên browser target | Chính sách hoạt động, không chỉ report-only |
| **Theo lịch** | Nhiều browser/feature flags, chat/WebSocket, rich text editor | Không bỏ component ít dùng hoặc đường async |

### 18.3. Mẫu quality gate

Có thể yêu cầu:

1. SAST quét đủ file JS/TS và component/templating code theo scope.
2. Không có mới `innerHTML`/raw HTML sink từ dữ liệu không tin cậy mà thiếu triage.
3. Có test cho các source quan trọng: query, fragment, message, API JSON, storage.
4. Mỗi test có **positive control** chứng minh event/route thật sự chạy.
5. Rich HTML dùng sanitizer đúng version/policy và có test allowlist.
6. URL contexts được kiểm tra scheme/origin riêng; không dùng HTML sanitizer thay URL validation.
7. CSP policy được kiểm chứng enforcement (phân biệt `Report-Only`) và Trusted Types nếu triển khai.
8. Scanner ZAP không chỉ mở login/public page; browser discovery/interaction coverage được báo rõ.
9. Các trường hợp `INCONCLUSIVE`, `NOT_RUN`, `COVERAGE_GAP` có owner và hướng xử lý.
10. Artifact đã redact, không in token, cookie, localStorage secrets hoặc thông tin cá nhân.

### 18.4. Mẫu báo cáo kỹ thuật

```yaml
service: browser-frontend
buildId: preview-427
commit: abc1234
environment: staging
authorization: approved-test-scope

sast:
  engines: [Semgrep, CodeQL]
  javascriptFilesCovered: true
  generatedChunksReviewed: true
  candidatesTriageStatus: REVIEWED

browser:
  engine: chromium
  version: pinned-in-test-runner
  authenticatedAs: qa-viewer
  cspMode: enforced
  trustedTypesMode: verified-if-supported

tests:
  - id: DOM-HASH-01
    route: /preview
    source: location.hash
    trigger: load
    positiveControl: PASS
    markerRenderedAsText: true
    unexpectedMarkupNodes: false
    status: PASS
  - id: DOM-MSG-02
    route: /dashboard
    source: postMessage
    trigger: cross-origin-frame-message
    positiveControl: NOT_RUN
    reason: test-frame-not-available
    status: NOT_RUN

coverage:
  requiredFlows: 6
  testedFlows: 5
  missingFlows: 1
  securityConclusion: INCONCLUSIVE
evidence: "redacted/dom-xss-checks.json"
```

**Toàn bộ là số liệu giả lập**, không phải scan đã chạy. Việc có một test `NOT_RUN` khiến `securityConclusion` không thể tự đánh thành “đã kiểm chứng đầy đủ”.

## 19. Tình huống điều tra thực tế

### Tình huống A — ZAP 0 alerts, URL fragment vẫn tạo HTML nodes

**Bối cảnh:** `/preview` trả cùng HTML cho mọi request; frontend có `innerHTML` nhận `location.hash`. ZAP baseline báo 0 alerts.

**Cách đọc:** baseline có thể chỉ quan sát HTTP và không kích hoạt hash rendering. Cần phân tích JS source, browser event, DOM mutation và CSP. Ghi **coverage gap** đối với DOM source/sink chưa được thử; không gọi scanner “đã xác nhận an toàn”.

### Tình huống B — Semgrep báo `innerHTML` nhưng giá trị là hằng

**Bối cảnh:** Code chỉ gán một template cố định do developer định nghĩa, không có input.

**Cách đọc:** đây là ứng viên false positive đối với cáo buộc DOM XSS. Ghi nguyên nhân hằng đáng tin và kiểm tra callsites; có thể vẫn refactor sang DOM APIs an toàn theo coding standard.

### Tình huống C — Marker render ra text, scanner báo XSS

**Bối cảnh:** Input URL có ký tự `<`, UI hiển thị nguyên chuỗi với dấu ngoặc; code dùng `textContent`.

**Cách đọc:** không có bằng chứng HTML parsing tại sink này. Kiểm tra có đường khác dùng raw HTML hay không; nếu không, kết luận false positive cho path đã xét.

### Tình huống D — Browser thấy HTML node nhưng CSP chặn handler

**Bối cảnh:** Marker HTML tạo node ngoài ý định, một phép thử execution bị CSP enforcement ngăn.

**Cách đọc:** tách hai kết quả: **unsafe markup interpretation** đã xuất hiện; **script execution trong browser/policy đó chưa được chứng minh**. Không nâng thành confirmed executable XSS chỉ từ node, nhưng cũng không bỏ qua sink. Ưu tiên sửa bằng `textContent` hoặc sanitizer phù hợp thay vì dựa hoàn toàn vào CSP.

### Tình huống E — DOM XSS chỉ xuất hiện sau một message từ iframe

**Bối cảnh:** Portal nhận `postMessage` và dùng `event.data.html` trong raw HTML renderer; crawler không phát message.

**Cách đọc:** cần kiểm nguồn message, allowed origin/source, schema, sink và thử message có marker trong lab. Việc ZAP active scan HTTP không thấy gì là giới hạn interaction coverage.

### Tình huống F — Rich text editor chỉ admin thấy

**Bối cảnh:** Viewer không mở được editor, scanner dùng viewer account, nhưng component raw HTML chỉ nằm trong màn hình admin.

**Cách đọc:** kết quả viewer không chứng minh editor an toàn. Dùng admin test account được phép, seed rich text giả, kiểm sanitizer và tác động tới người **đọc** nội dung đã lưu (có thể thuộc role khác), không chỉ người nhập.

### Tình huống G — Stored data tạo DOM XSS ở giao diện người khác

**Bối cảnh:** An lưu một comment qua API JSON, frontend của Bình dùng `innerHTML` để hiển thị.

**Cách đọc:** dữ liệu **stored** nhưng XSS xảy ra ở **DOM sink** khi Bình đọc. Đánh giá quyền tạo comment, luồng server storage, browser rendering và chính sách người xem. Có thể cần hai tài khoản test độc lập, nhưng chỉ trên dữ liệu sandbox.

## 20. Bài tập thực hành

### Bài 1 — Vẽ source→sink

Cho:

```javascript
const p = new URLSearchParams(location.search);
const text = p.get("msg") || "";
document.querySelector("#notice").innerHTML = text;
```

**Yêu cầu:** xác định source, propagation, sink, giả định attacker control và cách sửa phù hợp nếu chỉ muốn hiển thị text.

**Đáp án định hướng:** source là query `msg`; propagation qua `URLSearchParams` và `text`; sink là `innerHTML`. Với text đơn thuần dùng `textContent`; `URLSearchParams` không sanitize HTML.

### Bài 2 — Vì sao server log không thấy input?

Trang `/preview` có một fragment `#...` mang marker. HTML response và web server access log không chứa marker, nhưng DOM sau load có node mới.

**Yêu cầu:** giải thích vì sao và phương pháp kiểm.

**Đáp án định hướng:** fragment không đi trong HTTP request gốc; JavaScript ở browser đọc `location.hash` và render. Dùng browser/SPA interaction test; đối chiếu JavaScript source→sink.

### Bài 3 — Raw HTML có bằng chứng execution chưa?

Test đưa `<strong data-test="x">hello</strong>` vào preview, thấy element `strong` trong DOM. Chưa chạy bất kỳ probe script nào.

**Yêu cầu:** phân loại bằng chứng.

**Đáp án định hướng:** chứng minh input được diễn giải như HTML, **chưa chứng minh script execution**. Tiếp tục code review và browser policy/test an toàn trong lab nếu cần; không kết luận khai thác thành công chỉ từ node.

### Bài 4 — `postMessage` có hai vấn đề

```javascript
window.addEventListener("message", e => {
  document.querySelector("#notice").innerHTML = e.data.message;
});
```

**Yêu cầu:** chỉ ra hai lớp kiểm tra độc lập và ca test tương ứng.

**Đáp án định hướng:** kiểm `event.origin`/`source` và schema của message; render bằng text/sanitizer đúng ngữ cảnh. Test origin không cho phép và marker HTML từ origin được phép.

### Bài 5 — Semgrep báo quá nhiều `innerHTML`

Một rule bắt mọi assignment `innerHTML`, có 50 findings. 30 chỗ là hằng do developer tạo, 10 chỗ dùng DOMPurify, 10 chỗ nhận dữ liệu API.

**Yêu cầu:** đề xuất quy trình triage và tập trung chất lượng thay vì xóa cả rule.

**Gợi ý:** nhóm theo source/sink/risk path; xác minh hằng, nguồn sanitizer/version/policy, trace API fields; bổ sung taint modeling, test và suppression có lý do. Không gộp `10 API findings` thành duplicate chỉ vì cùng API sink.

### Bài 6 — React khác raw HTML

So sánh:

```jsx
<p>{comment.text}</p>
<div dangerouslySetInnerHTML={{ __html: comment.text }} />
```

**Yêu cầu:** giải thích rủi ro khác nhau và cách xử lý khi bắt buộc cần rich text.

**Đáp án định hướng:** interpolation mặc định render text; raw HTML API chèn HTML. Khi cần rich text dùng sanitizer được cấu hình đúng, pin version, test browser và cân nhắc Trusted Types/CSP.

### Bài 7 — DAST chạy nhưng không kích hoạt event

ZAP chỉ GET `/dashboard` và báo 0 alerts. Code nguy hiểm nằm trong handler chỉ chạy khi user click “Show preview”.

**Yêu cầu:** phân loại kết quả và bổ sung test.

**Đáp án định hướng:** `COVERAGE_GAP` cho interaction/source–sink chưa chạy; thêm browser test click và marker, positive control, đọc DOM sau render. Không đánh PASS chỉ dựa URL discovered.

### Bài 8 — CSP có làm finding biến mất?

Một page có CSP enforcement, DOM tạo HTML node từ marker không tin cậy, nhưng thử inline event handler bị chặn.

**Yêu cầu:** đánh giá hai lớp và bước sửa.

**Đáp án định hướng:** HTML injection đã được quan sát; execution không được chứng minh trong browser/policy hiện tại. Vẫn nên sửa sink bằng text/sanitize đúng ngữ cảnh, xác minh CSP và Trusted Types hỗ trợ, tránh kết luận tuyệt đối.

### Bài 9 — Tạo kiểm thử CI có positive control

Viết một test Playwright nhận fragment, xác minh `#preview` cập nhật theo marker văn bản hợp lệ, rồi thử marker HTML và assert không có node tương ứng. Thêm một ca `hashchange` sau load. Ghi rõ build/route/browser, trạng thái `PASS`/`FAIL`/`NOT_RUN` và bằng chứng.

### Bài 10 — Một lỗi gốc, nhiều đường

Renderer chung `renderMessage` được gọi từ:

- Query string trong `/search`.
- Chat websocket trong `/chat`.
- Comment JSON trong `/comments`.

**Câu hỏi:** Có thể sửa chung một function không? Có cần một hay ba regression tests?

**Gợi ý:** có thể một root cause được sửa tập trung, nhưng có **ba source/interaction paths** cần xác minh độc lập. Không xóa hai path khỏi báo cáo chỉ vì một sink.

## 21. Checklist rà soát DOM-based XSS và kết quả scanner

- [ ] Đã phân biệt DOM-based XSS với reflected/stored theo chỗ diễn giải HTML/JS.
- [ ] Đã xác định source attacker/user-controlled thay vì chỉ tìm string trong HTTP response.
- [ ] Đã tìm `location.search`, `location.hash`, `postMessage`, storage, API data và event-driven sources.
- [ ] Đã lần theo propagation qua helper, component state, async callbacks và framework.
- [ ] Đã phân biệt `textContent`/text interpolation với HTML parsing sinks.
- [ ] Đã rà `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, eval, raw HTML framework APIs.
- [ ] Đã xem event-handler, URL scheme, attribute, iframe `srcdoc` và rich text contexts.
- [ ] Không xem URL parsing hoặc decoding như HTML sanitization.
- [ ] Không xem origin validation của `postMessage` là thay thế cho render an toàn.
- [ ] Với raw HTML, đã kiểm sanitizer version, allowlist và biến đổi sau sanitize.
- [ ] Đã xác minh CSP enforced hay Report-Only, nguồn script và các exceptions quan trọng.
- [ ] Đã kiểm Trusted Types khi dùng, bao gồm hỗ trợ browser và policy implementation.
- [ ] Đã rà JS/TS/JSX/templates/lazy chunks thực sự thuộc bản build cần đánh giá.
- [ ] Semgrep/CodeQL findings được đọc theo source→sink, không kết luận từ một pattern duy nhất.
- [ ] DAST/ZAP có Context và authentication đúng, không chỉ scan trang login.
- [ ] Browser đã nạp script/hydration và kích hoạt đúng route/event/feature flag.
- [ ] Đã kiểm nguồn chỉ xuất hiện ở browser như URL fragment hoặc `postMessage`.
- [ ] Có positive controls chứng minh dữ liệu test thực sự tới component cần xem.
- [ ] Đã phân biệt marker text, HTML node interpretation và code execution.
- [ ] Không coi việc một probe `<script>` không chạy trong `innerHTML` là bằng chứng tổng quát.
- [ ] Đã bảo toàn các đường rủi ro khác nhau dù dùng chung renderer/sink.
- [ ] Có test hồi quy trên browser và phiên bản tương ứng với sản phẩm.
- [ ] Phân biệt `FALSE_POSITIVE`, `REVIEW_REQUIRED`, `INCONCLUSIVE`, `NOT_RUN` và `COVERAGE_GAP`.
- [ ] Không lấy `0 findings` hoặc `200 OK` làm bảo đảm toàn bộ DOM an toàn.
- [ ] Artifact không chứa token, cookie, dữ liệu cá nhân hay thông tin khách hàng thật.
- [ ] CI/CD đo coverage theo **source–sink–route–interaction–identity**, không chỉ URL count.
- [ ] Các ngoại lệ/suppression có chủ sở hữu, lý do và thời điểm xem lại.

**Kết luận:** DOM-based XSS hình thành khi **dữ liệu không tin cậy được JavaScript trong trình duyệt đưa vào ngữ cảnh diễn giải nguy hiểm**. Server có thể không phản chiếu input trong response, đặc biệt với `location.hash`, `postMessage` và client-side state, nên DAST thuần HTTP có thể bỏ sót. SAST với **Semgrep/CodeQL** giúp tìm source–sink trong mã; DAST với **ZAP và browser automation** giúp xác minh route, event, DOM mutation và chính sách runtime. Muốn đánh giá đáng tin phải kết hợp **render an toàn theo ngữ cảnh, sanitizer/Trusted Types/CSP như lớp bảo vệ bổ sung, test có đối chứng và báo cáo coverage trung thực trong CI/CD**.

## Tài liệu tham khảo

- [OWASP DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html) — nguồn, sink và phòng vệ theo ngữ cảnh.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — encoding, sanitization và các ngữ cảnh đầu ra.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm thử XSS và xác minh bằng chứng.
- [MDN — Cross-site scripting (XSS)](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/XSS) — cơ chế trình duyệt, DOM sinks và phòng vệ.
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML) và [Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent) — sự khác nhau giữa HTML parsing và text.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage) — kiểm tra `origin`/`source` và xử lý message.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API) và [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP) — hỗ trợ browser và hạn chế chính sách.
- [DOMPurify documentation](https://github.com/cure53/DOMPurify) — HTML sanitizer và cấu hình allowlist.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, browser/AJAX exploration, scanner, contexts và authentication.
- [Playwright Documentation](https://playwright.dev/docs/intro) — browser automation và các assertions DOM.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — rules, path/dataflow analysis và xác minh SAST.

