# DOM source: Nhận diện nguồn dữ liệu chưa tin cậy trong JavaScript và DOM

## 1. DOM source là gì?

**DOM source** là một vị trí, API, thuộc tính hoặc sự kiện mà mã JavaScript phía trình duyệt **đọc dữ liệu** có thể ảnh hưởng tới cách ứng dụng xử lý, tạo giao diện hoặc thực hiện hành động. Trong phân tích **DOM-based injection**, một *source* là nơi dữ liệu bắt đầu được quan sát trong luồng xử lý; một *sink* là nơi dữ liệu được dùng theo cách có thể mang ngữ nghĩa nguy hiểm, ví dụ **diễn giải thành HTML, JavaScript, URL điều hướng hoặc selector**.

Các DOM source quen thuộc gồm `location.search`, `location.hash`, `document.referrer`, `window.name`, `postMessage` event data, `localStorage`, giá trị form, `dataset`, phản hồi `fetch` và dữ liệu từ WebSocket. Mỗi source có **cách bị điều khiển khác nhau**, có thể do người dùng hiện tại, người chia sẻ đường dẫn, website khác, script cùng origin, ứng dụng đối tác hoặc một record đã lưu ảnh hưởng.

**Bản thân source không phải lỗ hổng.** Đọc query string hoặc lấy một message là hành vi bình thường của web app. Rủi ro xuất hiện khi ứng dụng **coi dữ liệu là đáng tin vượt quá mức thực tế** hoặc đưa dữ liệu tới một interpreter mà không kiểm soát ngữ cảnh, chẳng hạn từ `location.hash` sang `innerHTML`.

Bài thuộc chương **JavaScript và DOM** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không đáng tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm ở đây là **phân loại và truy dấu DOM sources**, xác định trust boundary và áp dụng cách xử lý đúng trước mỗi sink.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **source, transformation, validation, sink** và **trust boundary** trong luồng dữ liệu JavaScript.
2. Nhận diện các DOM source từ **URL, document, window, events, storage, DOM nodes, network và worker**.
3. Giải thích ai có thể kiểm soát từng nguồn, tại sao **same-origin, JSON parsing hay lưu trong browser storage** không tự làm dữ liệu an toàn.
4. Tìm đường từ source tới sink, kể cả qua router, state store, formatter, component và cache.
5. Thiết kế việc đọc source bằng **parser phù hợp, schema/type validation, allowlist và authorization**.
6. Chọn **DOM API an toàn** cho output và kiểm soát URL, message, HTML hay code theo đúng ngữ cảnh.
7. Tạo bộ kiểm thử hồi quy chứng minh dữ liệu chưa tin cậy **không quyết định cú pháp hoặc quyền ngoài hợp đồng**.

## 2. Source, transformation và sink không phải một khái niệm

Một hệ thống web có thể có luồng:

~~~text
URL: ?name=Alice%20%28QA%29
        |
        v
new URLSearchParams(location.search)
        |
        v
String value: "Alice (QA)"
        |
        v
UI formatter: "Xin chào, " + name
        |
        v
textContent  -> hiển thị literal text
innerHTML    -> HTML parser diễn giải string như markup
~~~

Cả hai nhánh nhận **cùng một nguồn dữ liệu**. Sự khác biệt nằm ở **cách dữ liệu được xử lý ở sink**. Vì thế việc tìm thấy `location.search` trong mã **chưa phải bằng chứng có XSS**; cần xem nó đi tới đâu.

| Vai trò | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Source** | `location.hash`, `event.data`, API response | Ai có thể tác động tới giá trị? |
| **Transformation** | Decode, parse JSON, split, concatenate, map | Dữ liệu còn giữ được ranh giới hay bị tái tạo thành cú pháp? |
| **Validation** | Kiểm tra type, enum, length, origin | Hợp đồng dữ liệu và quyền có được thực thi thật không? |
| **Sink** | `textContent`, `innerHTML`, `location.assign`, `eval` | Interpreter nào nhận dữ liệu, trong ngữ cảnh gì? |
| **Outcome** | Text, navigation, request, script execution | Dữ liệu có tạo hành vi ngoài mục đích hay không? |

~~~mermaid
flowchart TD
    A["DOM sources: URL / message / storage / API / form"] --> B["Parse và normalize theo giao thức"]
    B --> C["Validate schema, length, enum"]
    C --> D{"Ứng dụng dùng giá trị vào đâu?"}
    D -->|"Text UI"| E["textContent / createTextNode"]
    D -->|"URL/navigation"| F["URL parser + scheme/origin policy"]
    D -->|"Rich HTML bắt buộc"| G["Sanitizer / structured renderer"]
    D -->|"Business action"| H["Authorization + action allowlist"]
    D -->|"Raw JS hoặc HTML expression"| I["Nguy cơ source-to-sink injection"]
    E --> J["Kết quả đúng hợp đồng"]
    F --> J
    G --> J
    H --> J
~~~

**Phân tích source không có nghĩa cấm tất cả dữ liệu ngoài.** Mục tiêu là **biết nguồn nào có thể điều khiển phần nào của ứng dụng**, sau đó giữ chúng ở vai trò giá trị dữ liệu.

## 3. Bản đồ DOM sources quan trọng

| Nhóm | Source tiêu biểu | Ai có thể ảnh hưởng? | Điểm cần review |
| --- | --- | --- | --- |
| URL | `location.search`, `location.hash`, `location.pathname` | Người tạo/chia sẻ URL, router, navigation code | Decode, route selection, DOM render, redirect. |
| Document metadata | `document.URL`, `document.referrer`, `document.baseURI` | Điều hướng, referrer policy, base element/context | Dùng thành URL, tên route hay markup. |
| Window state | `window.name`, `history.state` | Navigation, code từng chạy, liên kết giữa bước trong ứng dụng | State cũ có còn đúng tenant/role? |
| Cross-window messages | `messageEvent.data` | Window/frame/worker gửi message | Kiểm tra source/origin, schema, hành động. |
| Browser storage | `localStorage`, `sessionStorage`, IndexedDB, Cache API | JS cùng origin, state được lưu, extension/luồng khác tùy môi trường | Dữ liệu cũ hoặc user-controlled được đưa vào sink mới. |
| Cookies đọc được bởi JS | `document.cookie` | Application/session flows và JS cùng origin | Không coi cookie value là HTML hoặc bằng chứng quyền. |
| DOM/form | `input.value`, `dataset`, `getAttribute`, `textContent` | Người nhập, server-rendered data, script khác | Nguồn lồng nhau và renderer thứ hai. |
| Network | `fetch`, XHR, WebSocket, EventSource | Backend, đối tác, user đã lưu dữ liệu, network protocol | JSON/string trong response trở thành HTML hay code? |
| Browser events | Clipboard, drag/drop, file input, custom events | Người dùng, ứng dụng, thành phần khác | File/content parsing, schema, destination. |
| Workers/channels | Service Worker/Worker messages, BroadcastChannel | Script/channel cùng phạm vi cho phép | Origin không đủ thay thông tin actor/permission. |

Bảng trên **không phải mọi source có trong mọi browser**. API support, quyền đọc và nội dung cụ thể tùy platform, browser version, CSP, sandbox iframe và thiết kế ứng dụng.

## 4. URL sources: location.search, hash, pathname và href

### 4.1. Query string: location.search

Ví dụ URL:

~~~text
https://app.example.test/search?q=blue%20chair&page=2
~~~

Trong trình duyệt:

~~~javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";
const pageText = params.get("page") ?? "1";
~~~

`query` là **string từ URL**, do người tạo URL có thể ảnh hưởng. `pageText` cũng là string dù có vẻ là số. **URLSearchParams parse dữ liệu, không chứng thực giá trị**.

Một phiên bản đọc source an toàn về contract:

~~~javascript
function readSearchParams() {
  const params = new URLSearchParams(location.search);
  const q = params.get("q") ?? "";
  const pageRaw = params.get("page") ?? "1";

  if (q.length > 100) {
    throw new RangeError("Search query too long");
  }
  if (!/^[1-9][0-9]{0,3}$/.test(pageRaw)) {
    throw new TypeError("Invalid page");
  }

  const page = Number(pageRaw);
  return { q, page };
}

const { q, page } = readSearchParams();
document.querySelector("#queryLabel").textContent = q;
~~~

Code này **không loại bỏ dấu `<` hoặc `>` chỉ vì chúng có thể xuất hiện trong query**. Khi giá trị được hiển thị, `textContent` giữ nó là text; khi dùng cho API request, cần encode/serialize theo URL/request builder và server phải xác thực lại.

### 4.2. Query parameter có thể bị lặp

~~~text
/search?q=first&q=second
~~~

`URLSearchParams.get("q")` trả **giá trị đầu tiên** theo interface API; `getAll("q")` có thể trả nhiều giá trị. Backend/framework khác có thể chọn **giá trị đầu, cuối hoặc một danh sách**. Khi query parameter ảnh hưởng logic nhạy cảm, nên quy định **chính sách duplicate parameter** để các tầng không hiểu khác nhau.

Ví dụ:

~~~javascript
const params = new URLSearchParams(location.search);
const values = params.getAll("q");

if (values.length > 1) {
  throw new Error("Duplicate q parameter is not supported");
}
~~~

**Không dùng frontend làm authority bảo mật**: nếu `q` ảnh hưởng phân quyền hoặc truy cập dữ liệu trên server, server phải áp policy của chính nó.

### 4.3. Fragment: location.hash

~~~text
https://app.example.test/profile#tab=activity
~~~

`location.hash` chứa fragment (thường bắt đầu bằng `#`). Trong yêu cầu HTTP thông thường, browser **không gửi fragment lên server** như phần request target. Tuy nhiên, mọi script trong trang vẫn có thể đọc fragment và sử dụng nó.

~~~javascript
const hashText = location.hash.slice(1);
const options = new URLSearchParams(hashText);
const tab = options.get("tab") ?? "overview";

const allowedTabs = new Set(["overview", "activity", "settings"]);
const selectedTab = allowedTabs.has(tab) ? tab : "overview";
~~~

Với một SPA, fragment có thể là route hoặc data. Đừng biến fragment thành **raw HTML, tên script/module hoặc một đoạn selector/query**.

**Lưu ý:** `URLSearchParams` phù hợp khi fragment được thiết kế dưới dạng query-like `key=value`. Nếu router dùng fragment dạng `#/users/123`, cần parser route riêng theo hợp đồng thay vì giả định mọi fragment đều có cặp key/value.

### 4.4. Pathname: location.pathname

`location.pathname` có thể chứa tên resource hoặc route segments:

~~~javascript
const parts = location.pathname.split("/").filter(Boolean);
~~~

Một segment có thể chứa encoding hoặc dữ liệu từ link. Nếu dùng segment để:

- tìm record trên server → cần authorization theo resource ID;
- chọn component → dùng route table/allowlist;
- tạo query selector → cần xử lý theo selector context;
- dựng file path hay URL → cần validation theo resource namespace.

**Không dùng path segment như HTML snippet hoặc Javascript source.**

### 4.5. href, origin, host và protocol

`location.href` biểu diễn URL đầy đủ; `location.origin`, `hostname` hoặc `protocol` giúp phân tích nguồn điều hướng/host trong những use case phù hợp. Nhưng **URL của trang hiện tại không xác thực nội dung của query/fragment**, và host đúng không có nghĩa mọi người dùng đang mở URL đó đều được quyền xem tài nguyên.

## 5. document.URL, referrer và baseURI

### 5.1. document.URL và document.documentURI

`document.URL` và `document.documentURI` cung cấp thông tin về URL của document. Chúng có thể được dùng trong analytics, breadcrumb hoặc routing nhưng không nên được chèn nguyên thành HTML markup.

~~~javascript
const currentUrl = document.URL;
document.querySelector("#currentPage").textContent = currentUrl;
~~~

Nếu cần liên kết, nên dùng một parser URL và policy đích. Cách hiển thị text không làm URL trở thành một destination được cấp quyền.

### 5.2. document.referrer

`document.referrer` là thông tin referrer browser cung cấp. Nó có thể **rỗng, bị rút gọn hoặc chịu ảnh hưởng Referrer-Policy**, và không phải chứng cứ đáng tin rằng người dùng đến từ một bước xác thực cụ thể.

~~~javascript
const referrer = document.referrer;

document.querySelector("#referrerLabel").textContent =
  referrer === "" ? "Không có referrer" : referrer;
~~~

**Không nên dùng `document.referrer` làm kiểm tra authorization hoặc anti-CSRF duy nhất.** Referrer có thể vắng mặt vì chính sách privacy, điều hướng và browser settings; khi cần bảo vệ hành động server, phải có cơ chế identity/CSRF phù hợp từ phía server.

### 5.3. document.baseURI

`document.baseURI` là URL base được browser dùng để resolve các relative URL; nó có thể chịu ảnh hưởng của một element `<base>` trong document. Nếu untrusted HTML có thể chèn `<base>` vào tài liệu, cách resolve URL tương đối có thể thay đổi.

Khi xử lý URL:

~~~javascript
const resolved = new URL("/help", location.origin);
~~~

Sử dụng base **do ứng dụng lựa chọn** khi yêu cầu cần cố định vào origin, thay vì mặc định dùng baseURI trong những nơi có thể bị markup ảnh hưởng. Đừng coi mọi URL resolve thành công là được phép điều hướng; cần scheme/origin/path policy.

**Phân biệt:** sự thay đổi base URI có thể tạo điều hướng hoặc nạp resource ngoài dự kiến, không nhất thiết tự là DOM-based XSS. Nó trở thành vấn đề injection nếu có đường từ dữ liệu tới một sink có khả năng diễn giải hoặc thực thi ngoài ý định.

## 6. window.name và history.state

### 6.1. window.name

`window.name` là một string gắn với browsing context. Nó có thể được đặt bởi ứng dụng hoặc một trang trước đó trong một số luồng điều hướng; các trình duyệt hiện đại áp dụng những giới hạn hoặc reset `window.name` trong các tình huống cross-site khác nhau. **Không dựa vào một hành vi lịch sử đồng nhất cho mọi browser.**

~~~javascript
const savedName = window.name;

if (typeof savedName === "string" && savedName.length <= 100) {
  document.querySelector("#nameHint").textContent = savedName;
}
~~~

Nếu ứng dụng cần state qua điều hướng, ưu tiên cơ chế state được thiết kế riêng và có schema. `window.name` **không phải nguồn cấu hình đáng tin** chỉ vì browser quản lý thuộc tính đó.

### 6.2. history.state

Một SPA dùng:

~~~javascript
history.pushState(
  { selectedTab: "activity" },
  "",
  "/account?tab=activity"
);
~~~

Khi xử lý sự kiện `popstate`:

~~~javascript
window.addEventListener("popstate", (event) => {
  const state = event.state;
  const tab = state?.selectedTab;

  if (tab === "overview" || tab === "activity") {
    showKnownTab(tab);
  }
});
~~~

`history.state` hoặc `event.state` không phải lời xác thực role/tenant. State có thể được ghi bởi code khác trong ứng dụng hoặc tồn tại từ một navigation trước; kiểm tra **type, enum, phiên bản state và quyền tài nguyên** trước khi sử dụng.

### 6.3. Không đánh đồng “state do app tạo” với “state có quyền”

Một state object có `isAdmin: true` không phải nguồn đáng tin cho quyết định authorization phía server. Frontend có thể dùng state để hiển thị giao diện, nhưng các endpoint có dữ liệu nhạy cảm phải kiểm tra identity và quyền dựa trên ngữ cảnh server-side. Đây là **trust boundary về quyền**, không chỉ DOM XSS.

## 7. postMessage: event.data là source có sender

Một message từ window hoặc iframe khác có thể được nhận qua:

~~~javascript
window.addEventListener("message", (event) => {
  // event.data là dữ liệu từ sender.
});
~~~

`event.data` có thể là string, object hoặc dạng dữ liệu khác hỗ trợ structured clone; **không được mặc định là text đáng tin**. `event.origin` cho biết origin của sender tại thời điểm gửi; `event.source` giúp xác định browsing context gửi message trong trường hợp hỗ trợ.

### 7.1. Anti-pattern: raw message trở thành HTML

~~~javascript
// KHÔNG AN TOÀN: không xác thực sender và gán raw data vào HTML sink.
window.addEventListener("message", (event) => {
  document.querySelector("#status").innerHTML = event.data;
});
~~~

Có hai vấn đề riêng: **message source chưa xác thực** và **HTML sink không an toàn**.

### 7.2. Validate sender, schema rồi hiển thị như text

~~~javascript
const widgetFrame = document.querySelector("#partnerWidget");
const trustedOrigin = "https://widget.example.test";
const statusNode = document.querySelector("#status");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== widgetFrame.contentWindow) return;

  const data = event.data;
  if (data === null || typeof data !== "object" ||
      Array.isArray(data)) return;

  if (data.type !== "status-text" ||
      typeof data.text !== "string" ||
      data.text.length > 200) return;

  statusNode.textContent = data.text;
});
~~~

Các bước có **vai trò khác nhau**:

1. `event.origin` giới hạn origin được chấp nhận.
2. `event.source` giới hạn frame/window cụ thể.
3. `data.type` và kiểu/độ dài kiểm tra **giao thức message**.
4. `textContent` giữ giá trị ở **text sink**.

Một origin phù hợp không đồng nghĩa message được phép thao tác trên **mọi tài nguyên**. Nếu message yêu cầu mở một đơn hàng hoặc chuyển tiền, phải kiểm tra actor, target và action ở server, đồng thời áp logic đồng bộ/nonce khi giao thức yêu cầu.

### 7.3. Khi gửi cũng phải chọn targetOrigin phù hợp

~~~javascript
widgetFrame.contentWindow.postMessage(
  { type: "request-status", requestId: "view-1" },
  "https://widget.example.test"
);
~~~

Khi message chứa nội dung nhạy cảm, tránh `targetOrigin="*"` trừ trường hợp use case đã được đánh giá. **targetOrigin là chính sách gửi**, còn `event.origin/source` là chính sách nhận.

### 7.4. Dữ liệu message có thể đã được parse sẵn

`postMessage` thường truyền object thông qua structured clone, không cần `JSON.parse` nếu `event.data` đã là object. Nếu giao thức chủ ý gửi string JSON, parse đúng **một lần theo hợp đồng**, kiểm tra schema sau parse. Không dùng `eval` để “chuyển string thành object”.

## 8. Browser storage: dữ liệu đã lưu vẫn là source

### 8.1. localStorage và sessionStorage

`localStorage` và `sessionStorage` lưu các cặp key–value string trong browser theo scope của chúng. Một ghi chú đã lưu từ form vẫn là **dữ liệu do người dùng tạo**:

~~~javascript
localStorage.setItem("draftNote", textFromUser);

const saved = localStorage.getItem("draftNote") ?? "";
document.querySelector("#draft").textContent = saved;
~~~

Chỉ đọc nó từ storage **không làm sạch nội dung**. Nếu một component khác dùng `innerHTML = saved`, rủi ro lại xuất hiện ở sink đó.

### 8.2. Storage không phải nơi lưu bằng chứng quyền

`localStorage.getItem("role")` hoặc `sessionStorage.getItem("tenantId")` không thể thay thế thông tin xác thực và authorization phía server. Browser storage có thể bị script cùng origin hoặc người dùng sửa bằng developer tools; các giá trị đó chỉ phù hợp làm **UI preference hoặc cached data có thể kiểm tra lại**.

### 8.3. JSON trong storage

~~~javascript
function readUiPreferences() {
  const raw = localStorage.getItem("ui-preferences");
  if (raw === null || raw.length > 2048) {
    return { theme: "light" };
  }

  let value;
  try {
    value = JSON.parse(raw);
  } catch {
    return { theme: "light" };
  }

  if (!value || typeof value !== "object" ||
      Array.isArray(value) ||
      !["light", "dark"].includes(value.theme)) {
    return { theme: "light" };
  }

  return { theme: value.theme };
}
~~~

`JSON.parse` chỉ phân tích **cấu trúc dữ liệu**, không chứng minh giá trị có quyền. Không dùng parsed object làm CSS/HTML template hoặc function dispatch tùy ý.

### 8.4. IndexedDB, Cache API và service-worker storage

Các nguồn này có thể chứa response và object đã lưu qua nhiều phiên sử dụng. Dữ liệu có thể đã cũ, có thể do user nhập hoặc phụ thuộc một API khác. Khi đọc lại vào UI, vẫn cần:

- Kiểm tra version/schema và policy hiện tại.
- Kiểm tra tenant/account context sau khi người dùng đổi tài khoản.
- Không đưa raw cached text tới HTML/JS sink.
- Hạn chế cache response chứa PII/secrets và kiểm soát thời gian lưu.

**Rủi ro cache chéo tài khoản** có thể là authorization/data exposure mà không phải XSS. Source inventory cần ghi cả **phạm vi dữ liệu và nơi dùng lại**.

## 9. Cookies có thể được đọc bởi JavaScript

`document.cookie` trả một chuỗi đại diện cho những cookie mà script được phép đọc, không bao gồm cookie có `HttpOnly`. Đây là nguồn dữ liệu **có format riêng**, không phải một HTML-safe string.

~~~javascript
const cookiesText = document.cookie;
document.querySelector("#cookieDebug").textContent =
  cookiesText === "" ? "(empty)" : "[cookies present]";
~~~

Không nên hiển thị nguyên nội dung cookie/token trên UI hoặc log production. Các cookie có thể chứa định danh phiên hoặc dữ liệu nhạy cảm; `HttpOnly` giúp ngăn JavaScript đọc trực tiếp cookie tương ứng, nhưng **không làm XSS vô hại** nếu script có thể gọi API hoặc thực hiện hành động trong origin hợp lệ.

### 9.1. Cookie không phải input authorization đáng tin ở phía frontend

Quyền trên server phải được xác định bằng cơ chế session/token và logic authorization chính thức. Một giá trị cookie do JavaScript đọc, một claim giải mã ở frontend hoặc một flag UI không nên trở thành bằng chứng đủ để chấp nhận tác vụ nhạy cảm.

### 9.2. Parse theo hợp đồng, không dùng eval

Một cookie có thể chứa chuỗi JSON được encode theo thỏa thuận của ứng dụng. Parse bằng decoder/parser phù hợp và schema, không dùng `eval`; xử lý duplicate cookie names hoặc encoding mismatch theo chính sách thay vì giả định mọi tầng đọc cùng một giá trị.

## 10. DOM nodes và form fields có thể là nguồn dữ liệu

### 10.1. input.value, textarea.value, select.value

Một người có thể nhập bất kỳ text hợp lệ theo UI. Browser không đánh giá text đó như JavaScript tại thời điểm đọc:

~~~javascript
const value = document.querySelector("#displayName").value;
~~~

Nó trở thành vấn đề nếu code làm:

~~~javascript
// KHÔNG AN TOÀN: chuyển dữ liệu từ form sang HTML parser.
document.querySelector("#preview").innerHTML = value;
~~~

Sửa:

~~~javascript
document.querySelector("#preview").textContent = value;
~~~

Nếu giá trị được gửi lên server, server phải **validate lại**; frontend validation giúp UX nhưng không phải biện pháp quyền ở backend.

### 10.2. dataset và getAttribute

~~~html
<div id="card" data-label="Lời chào"></div>
~~~

~~~javascript
const card = document.querySelector("#card");
const label = card.dataset.label;
const rawId = card.getAttribute("data-record-id");
~~~

`data-*` là nơi chứa string, không phải nơi chứng thực nội dung. Giá trị có thể do server render từ database, CMS, template hoặc script khác. Khi gán vào text node thì xử lý như text; khi dùng làm ID tài nguyên cần validation và quyền.

### 10.3. element.textContent cũng có thể là một source

`textContent` thường là **safe sink khi ghi**, nhưng khi **đọc**, nó trả về string có thể đến từ nội dung không tin cậy:

~~~javascript
const existingText = document.querySelector("#note").textContent;

// Vẫn không nên:
preview.innerHTML = existingText;

// Tốt hơn nếu chỉ cần hiển thị text:
preview.textContent = existingText;
~~~

**Cùng một API có thể là sink ở hành động ghi và source ở hành động đọc.** Phân tích bảo mật cần bám vào **luồng dữ liệu và ngữ cảnh sử dụng**, không gán nhãn “mọi lần dùng textContent đều an toàn” một cách máy móc.

### 10.4. FormData và file input

`FormData` có thể chứa string hoặc File objects. `File.name`, `File.type` và nội dung file đều có thể bị bên gửi ảnh hưởng; MIME type khai báo không phải bằng chứng file an toàn.

~~~javascript
const form = document.querySelector("#uploadForm");
const data = new FormData(form);
const file = data.get("attachment");

if (file instanceof File) {
  document.querySelector("#fileName").textContent = file.name;
}
~~~

Nếu ứng dụng đọc file text/HTML/CSV/XML rồi render, hãy phân biệt **file data source**, **file parser** và **browser/HTML sink**. Không hiển thị raw HTML từ một file upload chỉ vì nó được chọn bằng file picker.

## 11. Network data: fetch, XHR, WebSocket và EventSource

### 11.1. Phản hồi từ fetch

~~~javascript
const response = await fetch("/api/profile");
if (!response.ok) throw new Error("Profile unavailable");

const data = await response.json();
const displayName = data.displayName;

if (typeof displayName !== "string" ||
    displayName.length > 100) {
  throw new TypeError("Invalid displayName");
}

document.querySelector("#profileName").textContent = displayName;
~~~

**Same-origin fetch** giúp áp same-origin policies và gửi credential theo cơ chế phù hợp, nhưng không bảo đảm trường `displayName` là **HTML-safe**. Nó có thể bắt nguồn từ người dùng đã lưu profile. `response.json()` là data parser, không phải sanitizer cho HTML/JS/URL.

### 11.2. XMLHttpRequest

Trong ứng dụng cũ, `xhr.responseText` là một source string từ network. Nếu response là HTML không tin cậy, không đặt nguyên vào `innerHTML` chỉ vì server gửi `Content-Type: text/html`; cần biết dữ liệu do ai tạo và các thẻ/attributes có được phép không.

### 11.3. WebSocket

~~~javascript
socket.addEventListener("message", (event) => {
  const raw = event.data;
  // raw là dữ liệu từ server/protocol, có thể chứa text do user khác gửi.
});
~~~

WebSocket message là dữ liệu từ một kết nối đã thiết lập, **không mặc nhiên là content tin cậy**. Kiểm tra message type, field và quyền tài nguyên; tránh dùng HTML sink khi hiển thị text chat.

### 11.4. Server-Sent Events (EventSource)

~~~javascript
events.addEventListener("notice", (event) => {
  const message = event.data;
  document.querySelector("#notice").textContent = message;
});
~~~

`event.data` là string theo event protocol; nếu payload là JSON, parse theo hợp đồng. **Stream/event source vẫn có thể chuyển tiếp dữ liệu do tenant khác hoặc user khác nhập** nên cần field-level policy và safe sink.

### 11.5. CORS và HTTPS không phải HTML sanitizer

HTTPS bảo vệ tính toàn vẹn/bảo mật truyền tải theo mô hình TLS; CORS giới hạn một số cách script ở origin khác đọc response. Cả hai **không biến string trong response thành markup an toàn**. Một server đáng tin vẫn có thể trả dữ liệu do người dùng khác kiểm soát.

## 12. Worker, BroadcastChannel và các message sources khác

### 12.1. Dedicated Worker hoặc Service Worker

Message từ Worker hoặc Service Worker có thể chứa data sau xử lý:

~~~javascript
worker.addEventListener("message", (event) => {
  const result = event.data;
  // Kiểm tra schema trước khi sử dụng trong UI.
});
~~~

Worker do ứng dụng tạo không phải bằng chứng mọi field trả về an toàn cho HTML. Worker có thể xử lý **payload từ URL, file, API hoặc storage**, và dữ liệu đó vẫn cần được giữ đúng vai trò khi đưa về main thread.

### 12.2. BroadcastChannel

`BroadcastChannel` cho phép các context trong phạm vi phù hợp giao tiếp theo tên channel. Một message đến từ channel có thể do **script cùng origin nhưng khác tab hoặc component** gửi; nó không mang theo đầy đủ identity/authorization nghiệp vụ.

~~~javascript
const channel = new BroadcastChannel("ui-settings");

channel.addEventListener("message", (event) => {
  const payload = event.data;
  if (!payload || payload.type !== "theme" ||
      !["light", "dark"].includes(payload.value)) {
    return;
  }
  applyKnownTheme(payload.value);
});
~~~

Dùng `BroadcastChannel` để đồng bộ UI state hợp lệ, không làm kênh yêu cầu những tác vụ vượt quyền mà chỉ dựa vào dữ liệu message.

### 12.3. CustomEvent.detail

~~~javascript
document.addEventListener("product-selected", (event) => {
  const selected = event.detail;
});
~~~

`CustomEvent.detail` có thể chứa object do một component hoặc SDK khác truyền. Mặc dù chỉ lưu chuyển trong cùng trang, nó có thể bắt nguồn từ nguồn chưa tin cậy. Nếu dùng để gọi API quan trọng, **mỗi handler phải kiểm tra hợp đồng và quyền**, không chỉ tin tên event.

### 12.4. Clipboard và drag-and-drop

Clipboard text, `DataTransfer.getData(...)` và file kéo thả do người dùng hoặc ứng dụng khác tạo, nên cần coi là source. Quyền truy cập Clipboard API phụ thuộc browser permissions và user activation. Không render HTML từ clipboard/drop bằng raw `innerHTML`; nếu sản phẩm thực sự hỗ trợ paste rich text, dùng sanitizer hoặc document model có policy.

## 13. Độ tin cậy của source: xuất xứ không phải quyền

Một hệ thống không nên chỉ phân source thành “đến từ server = tin cậy” và “đến từ URL = không tin cậy”. Cần xác định **loại tin cậy đang được yêu cầu**.

Ví dụ:

- **Tính toàn vẹn truyền tải:** dữ liệu nhận qua HTTPS có thể được bảo vệ khỏi sửa đổi trên đường truyền, nhưng nội dung vẫn có thể là bài viết do user nhập.
- **Nguồn gửi message:** origin và source đúng giúp xác định bên gửi, nhưng không xác minh message được phép thao tác trên mọi record.
- **Tính hợp lệ của schema:** JSON parse thành object đúng kiểu chưa cho biết caller có quyền chọn bất kỳ ID hay action.
- **Sự hiện diện trong DOM:** một element có `data-role="admin"` chỉ là dữ liệu, không phải chứng cứ về vai trò của người dùng.
- **Tính đã lưu:** giá trị trong IndexedDB hoặc localStorage có thể vẫn do một user khác, một script cùng origin hoặc phiên cũ tạo.

### 13.1. Một mô hình đánh giá tối thiểu

| Tiêu chí | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Origin/provenance** | Ai có thể tạo hoặc sửa giá trị? | Link bên ngoài có thể đổi `location.search`. |
| **Integrity** | Có thể bị sửa trên đường vận chuyển/lưu trữ không? | HTTPS, storage permissions và message boundary. |
| **Type/shape** | Giá trị có đúng hợp đồng không? | `page` phải là integer trong miền xác định. |
| **Purpose** | Giá trị được phép điều khiển chức năng nào? | `tab` chỉ chọn panel, không chọn module thực thi. |
| **Authorization** | Người dùng có quyền với resource/action không? | `orderId` có thuộc tenant hiện tại không? |
| **Output context** | Giá trị đến text, HTML, URL hay JS sink? | `name` dùng `textContent` thay vì `innerHTML`. |

**Không có một nhãn `trusted` duy nhất đủ thay thế sáu câu hỏi trên.** Một input có thể được xác thực kiểu nhưng vẫn không có quyền hoặc vẫn nguy hiểm khi dùng tại sink khác.

### 13.2. Vì sao client-side validation không cấp quyền backend?

JavaScript chạy trong trình duyệt của người dùng. Họ có thể thay đổi URL, gửi request trực tiếp, sửa storage, dùng developer tools hoặc bỏ qua frontend. Vì vậy các kiểm tra trên frontend hữu ích cho **UI correctness và giảm sai sót**, nhưng backend phải độc lập xác thực actor, tenant, resource và action trước khi trả hay thay đổi dữ liệu nhạy cảm.

## 14. Phép biến đổi không xóa nguồn gốc chưa tin cậy

Trong phân tích source-to-sink, dữ liệu thường đi qua nhiều helper và state layers:

~~~text
location.search
    |
    v
URLSearchParams -> string
    |
    v
decode/trim/lowercase
    |
    v
Redux/Pinia/Zustand/custom store
    |
    v
formatter -> template literal
    |
    v
component prop
    |
    v
innerHTML hoặc textContent
~~~

Sau mỗi phép biến đổi, câu hỏi cần giữ lại là: **ai kiểm soát ý nghĩa của dữ liệu, và nó sẽ được dùng như cú pháp ở tầng nào?**

### 14.1. Parse dữ liệu không có nghĩa sanitize

| Phép biến đổi | Làm gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| `URLSearchParams` | Parse query/fragment kiểu key-value | Không xác thực type/role hoặc làm HTML-safe. |
| `decodeURIComponent` | Decode percent-encoding | Không chứng minh input đáng tin; có thể lỗi nếu encoding sai. |
| `JSON.parse` | Đổi JSON text thành giá trị JS | Không chặn object chứa field nguy hiểm trong logic sau đó. |
| `String(...)` | Chuyển giá trị thành string | Không giới hạn HTML/JS/URL interpretation ở sink. |
| `trim()/toLowerCase()` | Normalize text | Không chặn markup hoặc cấp quyền. |
| `encodeURIComponent` | Encode component URL | Không phải HTML/JS sanitizer. |
| `DOMPurify.sanitize` | Loại bỏ HTML constructs theo policy | Không cấp quyền dùng output ở JS/CSS/URL sinks khác. |

### 14.2. Decode đúng một lần theo giao thức

Một query parameter có thể chứa percent encoding hợp lệ. `URLSearchParams` đã xử lý các quy tắc decode của query string; nếu code tự gọi `decodeURIComponent` thêm lần nữa, nó có thể làm **đổi ngữ nghĩa** dữ liệu và gây parser mismatch giữa các tầng.

~~~javascript
const params = new URLSearchParams(location.search);
const label = params.get("label") ?? "";

// Không tự động gọi decodeURIComponent(label) trong vòng lặp.
// Hợp đồng input phải nói rõ có hay không lớp encoding lồng nhau.
document.querySelector("#label").textContent = label;
~~~

Quan trọng hơn, ngay cả khi không double decode, **source vẫn phải được đưa vào đúng sink**. Tránh coi “đã decode thành công” là tiêu chí an toàn.

### 14.3. String concatenation và template literals

~~~javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
const greeting = "Xin chào, " + name;
~~~

`greeting` là kết quả ghép chuỗi, nhưng **khả năng bị user điều khiển vẫn còn**. Nếu gán vào `textContent`, nó được xử lý như text; nếu gán vào `innerHTML`, browser sẽ parse HTML. Template literals không tự tạo lỗ hổng hay tự sanitize:

~~~javascript
// An toàn như text vì sink:
greetingNode.textContent = greeting;

// Rủi ro nếu input là nguồn chưa tin cậy:
greetingNode.innerHTML = greeting;
~~~

### 14.4. Taint theo thành phần đối tượng

Giả sử API trả:

~~~json
{
  "userId": "u-100",
  "displayName": "<b>Alice</b>",
  "isVerified": false
}
~~~

Không nên đánh giá cả object là “đáng tin” chỉ vì response thành công. `displayName` có thể do user nhập; `userId` phải được kiểm tra quyền khi dùng để gọi API; `isVerified` chỉ có nghĩa theo chính sách xác thực backend. **Taint/provenance có thể khác nhau theo từng field**, và **ý nghĩa bảo mật thay đổi theo sink**.

## 15. DOM có thể mang dữ liệu từ server-side rendering và hydration

Các framework có server-side rendering (SSR), static-site generation hoặc hydration có thể chuyển dữ liệu từ server sang client bằng HTML attributes, script blocks hoặc bootstrap state.

Ví dụ:

~~~html
<div id="user" data-display-name="Alice"></div>
~~~

JavaScript đọc:

~~~javascript
const userNode = document.querySelector("#user");
const displayName = userNode.dataset.displayName ?? "";
document.querySelector("#heading").textContent = displayName;
~~~

Nếu server render `data-display-name` từ dữ liệu người dùng, server phải **encode an toàn khi ghi vào HTML attribute context**, còn client vẫn phải **chọn sink an toàn** khi đọc lại. Đây là hai ranh giới khác nhau, không thể bỏ một trong hai.

### 15.1. JSON bootstrap state và script context

Có framework chèn serialized state vào HTML. Nếu dữ liệu được nội suy trực tiếp vào `<script>` mà không serialization/encoding đúng context, có thể tạo **XSS ngay ở server-rendered HTML**, trước khi client đọc source.

Để thiết kế an toàn:

1. Ưu tiên serialization API của framework đã được kiểm chứng cho đúng context.
2. Không nối raw object/string user vào script source.
3. Giới hạn field đưa vào HTML bootstrap payload; không nhúng secrets.
4. Khi hydration, chỉ dùng state hợp lệ theo schema và scope.
5. Nếu state tiếp tục đi vào DOM sink, vẫn áp đúng cơ chế bảo vệ của sink đó.

**Quan trọng:** Một trạng thái đã được serialize an toàn từ backend **không có nghĩa nội dung string được phép gán vào `innerHTML`**. Việc serialization và việc HTML rendering là hai bài toán khác nhau.

### 15.2. Template element và DOMParser

Một document có thể chứa `<template>` hoặc HTML được parse trong vùng chưa trực tiếp hiển thị. Nếu code lấy `template.innerHTML` hay kết quả `DOMParser.parseFromString(...)` rồi đưa các node sang DOM đang hoạt động, cần kiểm tra HTML capability/sanitization.

Một source được lưu trong DOM ở trạng thái “chưa thực thi” **không tự an toàn sau khi chuyển sang sink khác**. Phân tích luồng dữ liệu phải bao phủ bước parse, clone, append và kích hoạt node.

## 16. Source ở layer framework: router, props và state store

Trong SPA, `location.search` có thể chỉ xuất hiện trong router module, trong khi sink xuất hiện ở component cách xa nhiều file. Ví dụ:

~~~text
window.location.search
  -> router.query.banner
  -> state.ui.bannerText
  -> component.props.banner
  -> richTextRenderer(banner)
  -> dangerouslySetInnerHTML / v-html / innerHTML
~~~

Nếu chỉ grep `location.search` và kết luận nó không gọi `innerHTML`, reviewer sẽ bỏ lỡ đường truyền dữ liệu qua các abstraction.

### 16.1. React

Một React component thường render text value an toàn theo cơ chế text escaping:

~~~jsx
function Welcome({ name }) {
  return <h1>Xin chào, {name}</h1>;
}
~~~

Nhưng nếu cùng `name` đi tới `dangerouslySetInnerHTML`, đây là raw HTML sink cần review. Props là **nơi chuyển dữ liệu giữa component**, không tự làm sạch.

### 16.2. Vue

Router query params có thể được chuyển qua store hoặc computed property rồi tới UI. Interpolation thông thường hiển thị text, còn `v-html` cho phép raw markup. Dữ liệu có nguồn từ URL hoặc API không tự được sanitize khi được lưu trong reactive state.

### 16.3. Angular

Route params và HTTP client response có thể qua observable, service và template binding. Interpolation thường được xử lý an toàn theo context, nhưng những API **bypass trust/sanitizer** có thể làm mất lớp bảo vệ. Cần đọc chính xác kiểu binding và policy theo phiên bản framework.

### 16.4. Svelte và thư viện khác

Svelte text interpolation thông thường khác với `{@html}`. Web components, legacy jQuery helpers hoặc thư viện WYSIWYG có thể có sink ẩn trong helper. **Framework là một phần của data flow, không phải bằng chứng rằng source đã đáng tin**.

## 17. Kiểm soát source theo use case: đọc ít, định nghĩa rõ

Thay vì tạo một helper trả “mọi query params” và đưa object đó vào nhiều nơi, hãy tạo **source adapter** theo tính năng. Một adapter hữu ích cần:

- Biết rõ source và parser;
- Trả dữ liệu có kiểu phù hợp domain;
- Từ chối hoặc đặt default cho trường không được hỗ trợ;
- Giới hạn kích thước và độ phức tạp;
- Không nhận chức năng ngoài nghiệp vụ;
- Không gắn nhãn security-authorized cho dữ liệu chỉ mới được parse.

### 17.1. Ví dụ source adapter cho UI preferences

~~~javascript
function readDisplayModeFromUrl(currentLocation) {
  const params = new URLSearchParams(currentLocation.search);

  if (params.getAll("mode").length > 1) {
    throw new Error("Duplicate mode parameter");
  }

  const requested = params.get("mode") ?? "list";
  const modes = new Set(["list", "grid"]);

  return modes.has(requested) ? requested : "list";
}

const mode = readDisplayModeFromUrl(window.location);
document.querySelector("#results").dataset.mode = mode;
~~~

`mode` chỉ có hai giá trị được chọn từ allowlist; việc đặt `data-mode` giúp CSS/UI biểu diễn trạng thái. Tuy vậy, nếu một API server phụ thuộc mode và quyền truy cập, backend vẫn phải kiểm tra độc lập.

### 17.2. Source adapter cho profile summary từ API

~~~javascript
function parseProfileSummary(raw) {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new TypeError("Invalid profile object");
  }
  if (typeof raw.displayName !== "string" ||
      raw.displayName.length > 100) {
    throw new TypeError("Invalid displayName");
  }
  if (typeof raw.publicId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(raw.publicId)) {
    throw new TypeError("Invalid publicId");
  }

  return {
    displayName: raw.displayName,
    publicId: raw.publicId
  };
}
~~~

Đoạn code này giúp giới hạn shape, nhưng **không xác minh user hiện tại có quyền đọc profile đó hay không**. Quyền phải được áp tại endpoint và dữ liệu được truy xuất.

### 17.3. DTO không nên chứa hàm hoặc object có quyền mạnh

Một API response đưa vào frontend chỉ nên trả data cần thiết. Đừng chuyển những object bao gồm token, secret, metadata nội bộ hoặc khả năng thực hiện hành động chỉ vì component có thể sẽ bỏ qua chúng. **Data minimization** giảm thiểu hậu quả nếu một đường XSS xuất hiện về sau.

## 18. Source đi vào URL, selector và hành động: không chỉ HTML

Bài về DOM source không thể chỉ kiểm tra `innerHTML`. Giá trị từ URL/storage/message cũng có thể điều khiển **điểm đến, phần tử DOM hoặc hành động nghiệp vụ**.

### 18.1. URL destination là một loại sink riêng

~~~javascript
function parseAllowedDestination(input) {
  if (typeof input !== "string" ||
      input.length < 1 ||
      input.length > 2048) {
    throw new TypeError("Invalid destination");
  }

  const parsed = new URL(input, location.origin);

  if (parsed.protocol !== "https:" ||
      parsed.origin !== "https://app.example.test") {
    throw new Error("Disallowed destination");
  }

  return parsed.pathname + parsed.search + parsed.hash;
}
~~~

Trong ví dụ, ứng dụng chỉ cho điều hướng tới origin giả định `https://app.example.test`. Vì dùng `new URL` với base, relative URL được phép nhưng vẫn phải được kiểm tra. Nếu chỉ cần vài route, đơn giản hơn là map **route key** sang đường dẫn hằng.

**Lưu ý:** Kiểm tra origin không tự giới hạn **đường dẫn nhạy cảm**; nếu user có thể chọn route thay đổi trạng thái hoặc tải dữ liệu khác tenant, cần authorization và action policy riêng.

### 18.2. CSS selector từ input

`querySelector` sử dụng cú pháp CSS selector. Nếu người dùng chỉ chọn một ID, đừng nối raw input thành selector:

~~~javascript
// Dễ sinh selector sai nghĩa nếu userId chứa ký tự đặc biệt.
const node = document.querySelector("#" + userId);
~~~

Khi cần chọn phần tử theo ID, một API rõ hơn là:

~~~javascript
const node = document.getElementById(userId);
~~~

Nếu bắt buộc tạo selector động, dùng `CSS.escape` cho **selector fragment**, kết hợp validation và allowlist element scope:

~~~javascript
const safeId = CSS.escape(userId);
const node = document.querySelector("#" + safeId);
~~~

`CSS.escape` bảo vệ cú pháp selector fragment; nó **không cấp quyền** truy cập một element nhạy cảm. **Selector injection** thường gây chọn sai node hoặc sai logic; chỉ gọi đó là XSS khi có đường tới execution sink hoặc hành vi bảo mật cụ thể.

### 18.3. Action dispatch từ dữ liệu message

~~~javascript
const allowedActions = Object.freeze({
  refresh: () => refreshCurrentView(),
  close: () => closeCurrentDialog()
});

function dispatchUiAction(action) {
  if (!Object.hasOwn(allowedActions, action)) {
    throw new TypeError("Unsupported action");
  }
  allowedActions[action]();
}
~~~

Không dùng raw message action làm `eval(action)` hoặc `window[action](...)`. Dispatch map giới hạn hành vi, và những action nhạy cảm vẫn cần policy về actor, state và quyền.

### 18.4. File path, report ID và backend requests

Một DOM source có thể đi vào `fetch("/api/report/" + reportId)`. Dùng URL builder và ID validation giúp request đúng định dạng; **server phải thực thi authorization** cho reportId đó. Nếu không, lỗ hổng có thể là IDOR/BOLA chứ không nhất thiết DOM-based XSS.

## 19. Chọn parser đúng không đồng nghĩa có quyền tin dữ liệu

Nhiều ứng dụng dùng parser/decoder theo từng kiểu source. Sự khác biệt giữa parse và trust cần được diễn đạt rõ:

~~~text
Raw bytes/string
      |
      v
Parser hợp đồng: URL / JSON / HTML / CSV / XML / file
      |
      v
Value có kiểu hoặc tree
      |
      v
Schema validation và business policy
      |
      v
Use ở sink đúng ngữ cảnh
~~~

### 19.1. JSON object có key không mong muốn

Một object từ `JSON.parse` có thể chứa tên field mà ứng dụng không định dùng. Dù không có code execution trong `JSON.parse`, việc merge object không kiểm tra vào config hoặc state có thể gây **logic injection, prototype-related issues hoặc lạm dụng quyền**, tùy code path.

Giải pháp là **chỉ trích xuất các field đã biết**, tránh truyền raw object đến hàm cần dữ liệu có cấu trúc giới hạn. Nếu dùng object lookup, ưu tiên `Map` hoặc kiểm tra own properties và tránh getter/prototype assumptions trong những đường xử lý phức tạp.

### 19.2. Nội dung giống HTML từ API

Nếu một API trả field `descriptionHtml`, ứng dụng cần quyết định nó là:

- **Text**: chỉ cần hiển thị literal bằng `textContent`;
- **Structured rich content**: render từ DSL/component allowlist;
- **Raw HTML được phép**: phải có sanitizer/capability policy theo đúng HTML context.

Tên field kết thúc bằng `Html` **không phải bằng chứng nội dung đã sạch**. Trong một số sản phẩm, field đó có thể được tạo từ markdown, WYSIWYG editor hoặc import chưa đáng tin.

### 19.3. Data validation và output encoding khác nhau

Validation trả lời “giá trị có đúng type/range/shape/domain không?”; output encoding hoặc safe sink trả lời “giá trị có giữ vai trò dữ liệu khi interpreter xử lý không?”. Ví dụ tên người `O'Connor <QA>` có thể hợp lệ, không nên bị cấm chỉ vì dấu nháy hoặc dấu ngoặc. `textContent` hiển thị literal mà không cần xóa các ký tự ấy.

## 20. DOM source inventory: cách lập bản đồ nguồn cho một ứng dụng

Một reviewer có thể lập bảng có cấu trúc cho từng source quan trọng:

| Source ID | Đường đọc | Ai điều khiển? | Transform | Sink | Invariant |
| --- | --- | --- | --- | --- | --- |
| S1 | `location.search: q` | Người tạo URL | Parse `URLSearchParams` | Search API, label text | Query giới hạn; text không thành HTML. |
| S2 | `location.hash: tab` | Người tạo URL | Route parser | Panel selection | Chỉ chọn tab allowlisted. |
| S3 | `message.data` | Partner frame | Sender + schema check | Notice text | Chỉ origin/source/type đã phê duyệt. |
| S4 | `localStorage: draft` | User/script cùng origin | Read string | Editor preview | Draft không được render raw HTML. |
| S5 | `fetch("/api/profile")` | Backend/field do user lưu | JSON parse + DTO | Profile component | Tên là text; authz ở server. |
| S6 | `element.dataset.orderId` | DOM/server/script | Validate ID | Order API request | Server kiểm tra quyền trên order. |
| S7 | `document.referrer` | Browser/navigation context | URL parser | Analytics label | Không dùng làm chứng minh quyền. |
| S8 | `BroadcastChannel message` | Tab/script cùng origin | Schema + enum | Theme selection | Không nhận raw HTML/JS. |

### 20.1. Thu thập code path thay vì chỉ keyword

Những keyword hữu ích để bắt đầu review:

~~~text
location.search / location.hash / location.pathname / location.href
document.referrer / document.URL / document.baseURI
window.name / history.state / popstate
addEventListener("message") / postMessage
localStorage / sessionStorage / document.cookie
fetch / XMLHttpRequest / WebSocket / EventSource
dataset / getAttribute / input.value / textContent
BroadcastChannel / worker.onmessage
clipboard / DataTransfer / FileReader
~~~

Sau đó tìm các sink, ví dụ:

~~~text
innerHTML / outerHTML / insertAdjacentHTML / document.write
eval / Function / string-based timer
href / srcdoc / location.assign / window.open
CSS selectors / dynamic attributes / raw HTML directives
dynamic import / script loader / template compilation
~~~

**Danh sách không đầy đủ cho mọi framework/browser.** Cần theo dõi wrapper và helper, ví dụ `renderRichText` hoặc `navigateSafely` có thể bên trong sử dụng sink ít rõ ràng hơn.

### 20.2. Ghi lại “điều gì vẫn chưa được kiểm soát”

Đừng ghi mỗi dòng “source đã sanitize”. Nên ghi rõ:

~~~text
Source: URL parameter "banner"
Parsed as: string by URLSearchParams
Validation: max length 120
Output: textContent in #banner
HTML interpretation: no
Authorization: none needed for banner text
Remaining risks: excessive URL length handled by routing layer
~~~

Nếu source được đưa vào URL destination, ghi rõ scheme/origin/redirect policy. Nếu source điều khiển API request, ghi rõ server authorization. Bản đồ như vậy dễ review và regression test hơn một nhãn “trusted”.

## 21. Data flow và taint analysis: tìm đường xuyên nhiều hàm

**Taint analysis** là cách theo dõi dữ liệu có nguồn chưa tin cậy qua các phép biến đổi đến một sink. Công cụ static/dynamic analysis có thể đánh dấu sources/sinks quen thuộc, nhưng **kết quả phụ thuộc framework, custom wrappers và model của công cụ**.

### 21.1. Ví dụ đường đi gián tiếp

~~~javascript
function readBanner() {
  return new URLSearchParams(location.search).get("banner") ?? "";
}

function formatBanner(raw) {
  return "Thông báo: " + raw.trim();
}

function showBanner(target, formatted) {
  target.innerHTML = formatted; // Sink cần sửa.
}

showBanner(
  document.querySelector("#banner"),
  formatBanner(readBanner())
);
~~~

Nguồn và sink nằm trong **ba function khác nhau**. Một bản sửa tập trung vào sink:

~~~javascript
function showBanner(target, formatted) {
  target.textContent = formatted;
}
~~~

`trim`, prefix text và việc truyền qua tham số không làm giá trị trở nên HTML-safe. Taint vẫn đi từ source đến string được render.

### 21.2. Taint tracking cần biết context

Một công cụ có thể đánh dấu `innerHTML` khi nhận URL data; đây là tín hiệu mạnh cần review. Nhưng với `href`, câu hỏi là scheme/origin policy; với `querySelector`, câu hỏi là selector grammar và phạm vi node; với `fetch`, câu hỏi có thể là authorization hoặc SSRF ở backend. **Cùng source, nhiều loại rủi ro.**

### 21.3. Nguồn tùy biến trong ứng dụng

Trong code base thật, một helper `getRouteQuery()` có thể bọc `URLSearchParams`; một state store có thể bọc localStorage; một component prop có thể chứa API response. Khi cấu hình SAST/taint tooling, cần mô hình hóa **các wrapper cụ thể** để tránh bỏ sót đường truyền.

Không nên xem kết quả “không có cảnh báo” là chứng minh hoàn toàn an toàn. Dùng code review và browser test kết hợp.

## 22. Phòng vệ theo source và sink: một ma trận quyết định

| Nguồn | Hợp đồng cần kiểm tra trước | Sink ưu tiên | Lớp bổ sung |
| --- | --- | --- | --- |
| URL query/fragment | Parse đúng format, enum/length/type | Text node hoặc route table | Không dùng URL field làm quyền. |
| Document/referrer | Presence, URL shape, policy | Text label/analytics fields | Không dựa vào referrer để authz. |
| postMessage | Exact origin/source, type/schema | Text node/action allowlist | Permission/correlation nếu nhạy cảm. |
| local/session storage | Version/type/range, account scope | Safe DOM APIs | Xóa/đổi scope khi logout/đổi tenant. |
| DOM input/dataset | Type/length/domain value | Text node/typed request builder | Server revalidation/authz. |
| API response | JSON schema/DTO, data classification | Safe component/text | Server field-level authorization. |
| WebSocket/EventSource | Event type/schema, actor/resource scope | Text node/known UI action | Rate limits và protocol authz. |
| File/clipboard/drop | File/content type policy, size | Text hoặc parser/structured renderer | Sandbox/quotas, permission. |
| Worker/BroadcastChannel | Schema và producer/context | Action allowlist, text node | Không coi same-origin là actor identity. |

### 22.1. Khi nào cần sanitizer?

Nếu nghiệp vụ bắt buộc cho phép một tập **HTML rich text**, sanitizer HTML được bảo trì như DOMPurify có thể áp policy thẻ/thuộc tính/URL phù hợp. Đây là biện pháp cho **HTML context**, không thay parse URL, authorization, JS sandbox hoặc CSP. Nếu chỉ cần text, **không nên đưa source vào HTML parser ngay từ đầu**.

### 22.2. Trusted Types và CSP nằm ở đâu?

**Trusted Types** giúp hạn chế string tùy ý vào một số DOM injection sinks ở browser hỗ trợ, với policy tạo TrustedHTML/TrustedScript phù hợp. **CSP** có thể giảm khả năng thực thi script ngoài chính sách. Chúng là **defense in depth**, không xác minh quyền của data source, không thay schema validation và không làm raw input trở thành an toàn ở mọi sink.

### 22.3. Điều gì không phải sanitizer?

- `JSON.parse` / `URLSearchParams`: parser.
- `encodeURIComponent`: URL component encoder.
- `String(value)`: type conversion.
- `trim`/`normalize`: text transformation.
- HTTPS/CORS: transport/origin access mechanisms.
- Same-origin message: thông tin về nguồn gửi, không phải output safety.
- Lưu cache hoặc record vào DB: persistence, không phải validation.

Mỗi phép xử lý chỉ giải quyết một nhiệm vụ cụ thể.

## 23. Kiểm thử từng DOM source thay vì chỉ một payload

Kiểm thử trong môi trường được phép với dữ liệu giả lập. Mục tiêu không nhất thiết phải tạo một `alert()`; nên xác minh **DOM shape, hành động và resource access**.

| Ca thử | Source/điều kiện | Bất biến mong muốn |
| --- | --- | --- |
| Query như HTML | `?name=<b>Test</b>` | Hiển thị literal, không tạo element `b` từ input. |
| Hash khác format | `#unexpected=...` | Route parser từ chối hoặc fallback có chủ đích. |
| Duplicate param | `?mode=list&mode=grid` | Quy tắc duplicate rõ, không bất nhất tầng. |
| Percent-encoding lỗi | Fragment có `%` không hợp lệ | Xử lý lỗi nếu decoder được gọi, không raw HTML fallback. |
| Document referrer rỗng | Referrer-Policy hạn chế referrer | UI không coi thiếu referrer là lỗi quyền. |
| window.name cũ | State text từ navigation trước | Validate lại và không dùng làm quyền. |
| history.state sai kiểu | Object có field lạ | Không dispatch hành động ngoài enum. |
| postMessage origin sai | Frame/window không được phê duyệt | Message bị bỏ qua, DOM/action không đổi. |
| postMessage đúng origin, sai schema | `data.type` lạ, text là object | Từ chối trước sink. |
| localStorage chứa markup | Draft `<img ...>` | Không tạo element hay event handler khi hiển thị. |
| Storage thuộc account cũ | User logout/login account khác | Không tái dùng PII/scope sai. |
| DOM dataset bất thường | `data-record-id` không hợp lệ | Không gọi API ngoài mục tiêu cho phép. |
| API trả text có ký tự đặc biệt | Tên chứa `<`, `>`, quotes | Render như text không sinh markup. |
| WebSocket user chat text | Nội dung do user khác gửi | Safe sink; không gán raw HTML. |
| Clipboard/file | File name chứa markup | Hiển thị literal, parse file theo định dạng được phép. |
| Selector từ input | ID chứa ký tự selector | Chỉ chọn element được phép, không đổi semantics selector. |
| URL navigation | Scheme/host ngoài allowlist | Không điều hướng đến đích cấm. |
| JSON object với field lạ | Data từ cache/API | Parser/adapter chỉ chấp nhận trường hợp cho phép. |
| SSR/hydration | Bootstrap field chứa markup | Server encode đúng context và client dùng safe sink. |
| CSP/Trusted Types | HTML raw string tại sink được bảo vệ | Bị chặn tại browser hỗ trợ, không bypass policy. |

### 23.1. Unit test đơn giản cho URL source adapter

~~~javascript
function testDisplayModeParsing() {
  const original = readDisplayModeFromUrl;

  const list = original({ search: "?mode=list" });
  const grid = original({ search: "?mode=grid" });
  const fallback = original({ search: "?mode=unexpected" });

  if (list !== "list" || grid !== "grid" ||
      fallback !== "list") {
    throw new Error("Unexpected display mode");
  }

  let duplicateRejected = false;
  try {
    original({ search: "?mode=list&mode=grid" });
  } catch {
    duplicateRejected = true;
  }
  if (!duplicateRejected) {
    throw new Error("Duplicate mode was accepted");
  }
}
~~~

Test này dùng `readDisplayModeFromUrl` đã định nghĩa ở phần 17, không phụ thuộc browser DOM và không cần query từ thật. Trong code thực tế, có thể dùng Jest/Vitest hay test framework tương ứng.

### 23.2. Unit test theo bất biến DOM structure

~~~javascript
function renderName(target, name) {
  if (typeof name !== "string") {
    throw new TypeError("Invalid name");
  }
  target.textContent = name;
}

function testNameDoesNotCreateHtml() {
  const node = document.createElement("div");
  const input = "<strong>Untrusted</strong>";

  renderName(node, input);

  if (node.textContent !== input) {
    throw new Error("Text was modified");
  }
  if (node.querySelector("strong") !== null) {
    throw new Error("Input became HTML node");
  }
}
~~~

Test đo việc **giữ dữ liệu ở text context**, không dựa vào browser alert. Test với jsdom hoặc DOM mock là bước đầu; với các tính năng URL, CSP, Trusted Types hoặc DOM parser khác nhau giữa browser, cần **browser integration tests**.

### 23.3. Integration test cho message source

Trong một test harness được phép, tạo iframe test đúng origin giả lập, gửi message hợp lệ và không hợp lệ rồi kiểm tra:

~~~text
Arrange:
  - App nhận message từ iframe được phê duyệt.
  - UI #status ban đầu là "Chờ".
Act:
  - Gửi message từ origin khác.
  - Gửi message đúng origin nhưng data.text là object.
  - Gửi message đúng origin/source/schema, text là "<b>OK</b>".
Assert:
  - Hai message đầu không cập nhật UI.
  - Message thứ ba hiển thị literal "<b>OK</b>".
  - DOM không có element b được tạo từ text.
  - Không phát sinh API action ngoài contract.
~~~

**Đừng chỉ test HTTP status.** Nguồn phát sinh và sink đều ở browser; cần quan sát DOM, message handling và hành động thực tế.

## 24. Lập kế hoạch review và regression cho ứng dụng SPA

Một nhóm có thể triển khai quy trình theo bốn lượt:

1. **Source inventory:** liệt kê API/route/state/event/DOM nodes đọc dữ liệu bên ngoài, cùng owner và use case.
2. **Data-flow tracing:** xác định formatter, cache, state store, custom hook/service và component truyền dữ liệu.
3. **Sink classification:** phân loại DOM text, HTML, URL, JS evaluation, CSS, selector và business action.
4. **Guardrails/tests:** sửa unsafe sink, bổ sung source adapters, schema/URL/message policy và test bất biến.

### 24.1. Ưu tiên rủi ro

Những đường nên ưu tiên:

- Source dễ điều khiển từ link ngoài, ví dụ `location.hash`/`search`.
- `postMessage` receiver không xác thực origin/source.
- API content do người dùng khác nhập được render bằng raw HTML.
- Storage/cached content đi qua helper hiển thị HTML.
- Code dùng raw message/URL để chọn action, module hoặc URL ngoài.
- Legacy code dùng `document.write`, `innerHTML`, `eval`, `new Function`.

**Không suy luận một hit của keyword là lỗ hổng thật**. Phải kiểm tra source control, transforms, sink context, browser behavior và privileges.

### 24.2. Mô hình hóa custom wrappers

Nếu dự án có:

~~~text
getQueryValue()
readWidgetMessage()
getCachedDraft()
formatRichContent()
renderHtml()
navigateByKey()
~~~

thì scanner/source inventory phải mô hình hóa **cả wrapper nguồn lẫn wrapper sink**. Việc chuyển data qua nhiều hàm không làm nó mất nguồn gốc.

### 24.3. Đường lỗi và fallback

Một đoạn code có thể dùng safe renderer ở trường hợp bình thường nhưng fallback sang `innerHTML` nếu parse lỗi:

~~~javascript
try {
  renderStructuredContent(data);
} catch {
  container.innerHTML = rawContent; // Không nên.
}
~~~

Đây là ví dụ **fail open** ở sink. Nếu dữ liệu sai schema, nên hiển thị thông báo lỗi bằng safe text node, hoặc từ chối/ẩn component. Không chuyển sang một renderer có khả năng mạnh hơn khi input bị từ chối.

## 25. Phân biệt các lỗ hổng liên quan tới DOM source

| Hiện tượng | Bản chất | Cần chứng minh điều gì? |
| --- | --- | --- |
| DOM-based XSS | Data đến HTML/JS/URL execution sink | Input có thể được diễn giải thành cú pháp thực thi ngoài ý định. |
| HTML injection không script | Data tạo markup/UI ngoài ý muốn | Thay đổi giao diện hoặc nội dung do input điều khiển. |
| DOM clobbering | Markup làm code đọc sai object/property | Tác động lên logic và sink ở đường sau. |
| Open redirect | URL input điều hướng ra ngoài policy | Destination có thể bị attacker điều khiển ngoài scope. |
| Selector injection | Input đổi ý nghĩa CSS selector | Chọn sai node/logic; không tự đồng nghĩa XSS. |
| IDOR/BOLA | Resource ID do client chọn, server thiếu quyền | Đọc/sửa tài nguyên ngoài actor/tenant. |
| Client-side prototype pollution | Raw object merge/property paths tác động prototype/state | Tác động logic, kết nối với sink nếu có. |
| Code injection | String đưa vào `eval`/`Function` hoặc interpreter | Data trở thành chương trình. |
| SSRF | Backend fetch URL ngoài chính sách | Network boundary; không phải tự động DOM XSS. |
| Prompt injection | Content được LLM/workflow xem như chỉ thị có quyền | Không để nguồn thấp tin cậy điều khiển tool/policy. |

**Cùng một DOM source có thể tham gia nhiều loại lỗi**, tùy sink và ngữ cảnh. Phân loại chính xác giúp chọn đúng biện pháp phòng vệ, thay vì dùng một regex hoặc bộ lọc tổng quát.

## 26. Checklist kiểm tra DOM source trước khi merge

1. **Inventory:** Mọi source từ URL, window/document, message, storage, DOM/form, network và worker đã được liệt kê?
2. **Provenance:** Ai có thể điều khiển từng giá trị, ở bước nào và trong phạm vi tenant nào?
3. **Data format:** Có parser thích hợp (URL/JSON/file) thay vì `eval` hoặc parser không đúng?
4. **Decode policy:** Có tránh decode lặp ngoài hợp đồng và xác định rõ duplicate parameters?
5. **Types:** Field có type, enum, length, size và version schema?
6. **Source adapters:** Có tránh đưa raw URL/state/message objects sang nhiều component không kiểm soát?
7. **Message sender:** `postMessage` có exact origin/source checks khi phù hợp?
8. **Message payload:** `event.data` có schema, type, action allowlist và correlation nếu cần?
9. **Storage:** Dữ liệu cache/local/session storage có được revalidate, tách account/tenant và không coi như quyền?
10. **DOM nodes:** `dataset`, `getAttribute`, `textContent` được coi là sources khi đọc?
11. **Network:** JSON/WebSocket/SSE values từ user khác vẫn được giữ là data?
12. **Safe sink:** Text UI dùng `textContent`/`createTextNode` thay raw HTML?
13. **HTML needed:** Rich HTML có structured renderer hoặc sanitizer đúng context?
14. **URL destination:** Có parse/allowlist scheme, origin, route/target và quyền?
15. **Dynamic selector:** Có tránh raw string selector hoặc dùng `CSS.escape` đúng vị trí?
16. **Action:** Dữ liệu chưa tin cậy không chọn arbitrary function/module/code?
17. **Authorization:** Frontend không tự quyết định quyền backend từ URL/state/cookie?
18. **Hydration:** SSR/bootstrap data được encode đúng context và không biến thành HTML ở lượt hai?
19. **Transforms:** Taint còn được theo dõi qua decode, helpers, state store và cache?
20. **Failure mode:** Parser/validation lỗi không fallback sang unsafe sink?
21. **Defense in depth:** CSP/Trusted Types hỗ trợ đúng và không bypass bằng policy yếu?
22. **Tests:** Có regression cho URL, fragment, message, storage, API, DOM attribute, browser behavior?
23. **Observability:** Có ghi nhận source/sink errors, CSP violations mà không lộ token/PII?
24. **Dependencies:** Router, framework, sanitizer và browser/runtime version được review khi cập nhật?

## 27. Câu hỏi ôn tập

**Câu 1.** Vì sao chỉ tìm thấy `location.hash` trong JavaScript chưa đủ để kết luận DOM-based XSS?

**Trả lời:** `location.hash` là một source có thể bị điều khiển. XSS cần đường dữ liệu tới một sink có thể diễn giải input như HTML/JS hoặc cú pháp nguy hiểm. Nếu chỉ hiển thị bằng `textContent`, dữ liệu được giữ là text.

**Câu 2.** `URLSearchParams.get("q")` trả về dữ liệu đã được sanitize cho HTML chưa?

**Trả lời:** Chưa. API chỉ parse query parameter theo quy tắc URL. Giá trị vẫn cần validation theo hợp đồng và safe sink/encoding đúng context nếu hiển thị hoặc sử dụng.

**Câu 3.** `document.referrer` có thể dùng làm bằng chứng người dùng đã đi qua màn hình đăng nhập không?

**Trả lời:** Không. Referrer có thể rỗng/rút gọn và không phải cơ chế xác thực. Authorization phải dựa trên session/identity và kiểm tra server-side.

**Câu 4.** Có thể tin dữ liệu `postMessage` nếu `event.origin` đúng allowlist không?

**Trả lời:** Không hoàn toàn. Origin check giúp xác định nguồn gửi, nhưng vẫn cần kiểm tra `event.source` khi phù hợp, schema, action permission và sink safety. Không truyền `event.data` thẳng vào `innerHTML`.

**Câu 5.** Vì sao một note đọc từ `localStorage` vẫn phải xử lý như untrusted?

**Trả lời:** Dữ liệu có thể do user/script khác tạo và được lưu qua nhiều phiên. Persistence không tự sanitize; khi render vẫn cần text node hoặc chính sách rich HTML tương ứng.

**Câu 6.** `textContent` có thể là source không?

**Trả lời:** Có. Khi **ghi**, nó là safe text sink; khi **đọc**, nó trả string có thể bắt nguồn từ user/server. Nếu string đó bị gán tiếp vào `innerHTML`, rủi ro lại xuất hiện ở sink mới.

**Câu 7.** Một ID lấy từ `dataset.orderId` được dùng để gọi API. Có phải chỉ cần validate kiểu ID ở frontend?

**Trả lời:** Không. Validation giúp request đúng format; server vẫn phải kiểm tra actor/tenant có quyền với order ID đó. Nếu thiếu, lỗi có thể là broken object-level authorization dù không có XSS.

**Câu 8.** Vì sao dữ liệu đến qua `response.json()` vẫn có thể tham gia DOM XSS?

**Trả lời:** JSON parse chỉ tạo JavaScript values; string trong response vẫn có thể là user-generated content. Nếu frontend đưa nó vào HTML parser, dữ liệu có thể được hiểu thành markup.

**Câu 9.** Tại sao `CSS.escape(userId)` không chứng minh toàn bộ tính năng an toàn?

**Trả lời:** Nó chỉ bảo vệ cú pháp selector fragment. Nó không xác minh user được phép chọn một element/resource cụ thể hoặc điều khiển action nào.

**Câu 10.** Một component nhận prop `banner` từ router và đưa vào `dangerouslySetInnerHTML`. Source nằm ở đâu và vấn đề thuộc tầng nào?

**Trả lời:** Source có thể bắt đầu từ URL/router; prop chỉ là một bước truyền dữ liệu. Vấn đề là đường từ nguồn đó tới raw HTML sink ở component. Nên chuyển sang text rendering nếu chỉ cần text hoặc dùng rich HTML policy/sanitization khi thật sự có markup.

## 28. Ghi nhớ

**DOM source là điểm JavaScript đọc dữ liệu có thể ảnh hưởng hành vi ứng dụng**, không phải một nhãn “lỗ hổng” tự thân. URL, fragment, referrer, window state, `postMessage`, storage, cookies, form, DOM attributes, network và worker messages đều có thể mang dữ liệu từ nguồn ít tin cậy. Dữ liệu đi qua parser, JSON, cache, framework state hay một service cùng origin **không tự trở thành dữ liệu có quyền hoặc HTML-safe**.

Cách phòng vệ là **xác định ai kiểm soát source, parse/validate theo hợp đồng, theo dõi mọi transformation đến sink, giữ data ở text/typed APIs và kiểm tra quyền cho mọi action/resource**. Với HTML, URL, selector hoặc JavaScript sink, dùng biện pháp đúng ngữ cảnh, kết hợp CSP/Trusted Types và kiểm thử luồng thực tế. Đây là một biểu hiện của nguyên tắc toàn module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **không để nguồn chưa tin cậy tự quyết định cú pháp, hành vi hay quyền của interpreter**.
