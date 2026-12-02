# Script URL: ngăn dữ liệu không tin cậy trở thành mã JavaScript qua URL

## 1. Script URL là gì và vì sao nguy hiểm?

Trong ứng dụng web, một **URL** có thể chỉ tới tài liệu hoặc tài nguyên để trình duyệt tải. Tuy nhiên, có những ngữ cảnh mà URL lại quyết định **mã JavaScript nào sẽ được thực thi**. Khi đầu vào không tin cậy được đưa vào những ngữ cảnh đó mà không có ràng buộc phù hợp, ứng dụng có thể tạo ra XSS hoặc một đường thực thi mã ngoài ý định.

Thuật ngữ **Script URL** trong bài này cần được hiểu theo **hai trường hợp quan trọng nhưng khác nhau**:

1. **URL dùng scheme `javascript:`**: trong những ngữ cảnh điều hướng được trình duyệt hỗ trợ, phần sau scheme có thể được diễn giải như mã JavaScript, thay vì một địa chỉ web thông thường.
2. **URL chỉ đến tài nguyên chứa script**: ví dụ thuộc tính `src` của thẻ `<script>`, dynamic `import()` hoặc URL tạo Worker. Nếu ứng dụng cho bên ngoài chọn nguồn mã tùy ý, nó có thể tải và chạy mã không đáng tin với các khả năng của môi trường thực thi tương ứng.

Ví dụ một liên kết có scheme đặc biệt:

~~~html
<!-- Ví dụ minh họa cơ chế: không dùng kiểu link này trong ứng dụng. -->
<a href="javascript:console.log('demo')">Mở</a>
~~~

Đây **không phải** một liên kết `https://` bình thường. Trong ngữ cảnh điều hướng có hỗ trợ, trình duyệt có thể diễn giải phần phía sau `javascript:` như script, tùy chính sách bảo mật và hành vi của trình duyệt.

Ví dụ thứ hai:

~~~html
<!-- Script source cố định do ứng dụng kiểm soát: mô hình hợp lệ. -->
<script src="/static/js/profile.js" defer></script>

<!-- KHÔNG NÊN: client quyết định địa chỉ của mã được tải. -->
<script src="{{ user_supplied_script_url }}"></script>
~~~

Với dòng thứ hai, HTML attribute encoding chỉ giữ giá trị nằm trong dấu nháy; nó **không trả lời được câu hỏi nguồn JavaScript ấy có đáng tin để thực thi hay không**.

Bài **“Script URL”** thuộc chương **“JavaScript và DOM”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở đây, ranh giới là **dữ liệu URL → bộ phân tích URL → thao tác điều hướng hoặc nạp mã JavaScript**.

**Nguyên tắc chính:** không coi một URL là chuỗi văn bản vô hại chỉ vì nó được đưa vào một thuộc tính HTML đã escape hoặc gán qua DOM API. Phải xác định **URL này sẽ được trình duyệt dùng để làm gì**, rồi áp dụng chính sách riêng cho đúng sink.

### Mục tiêu sau bài học

1. Hiểu khác biệt giữa `javascript:` navigation URL và URL tải file JavaScript.
2. Nhận diện các DOM sinks như `a.href`, `location.assign`, `script.src`, dynamic `import()` và Worker URL.
3. Phân biệt **HTML attribute encoding**, **URL component encoding**, **URL parsing/validation** và **script-source authorization**.
4. Dùng URL policy có **allowlist scheme, host/origin, path và mục đích**, thay vì denylist từ khóa.
5. Áp dụng mẫu an toàn trong JavaScript/TypeScript, React/Vue và template server.
6. Hiểu vai trò hỗ trợ của Content Security Policy (CSP), Subresource Integrity (SRI) và Trusted Types.
7. Thiết kế kiểm thử xác nhận URL không thể trở thành mã hoặc nguồn script ngoài ý định.

## 2. Hai loại script URL không được nhầm lẫn

| Trường hợp | Ví dụ | Ai diễn giải? | Điều cần ngăn |
| --- | --- | --- | --- |
| **JavaScript URL** | `javascript:...` trong liên kết/điều hướng | Trình duyệt trong những navigation contexts hỗ trợ | Chuỗi user trở thành mã chạy trong trang |
| **Script resource URL** | `<script src="https://...">` | Trình duyệt tải tài nguyên rồi thực thi như script nếu được phép | URL user chọn nguồn mã không tin cậy |
| **Module specifier** | `import(url)` | Module loader / bundler / browser | User chọn module được nạp và chạy |
| **Worker script URL** | `new Worker(url)` | Worker loader | Code worker không được phê duyệt |
| **URL thông thường** | `https://docs.example.org/help` trong `href` | Navigation/network stack | Scheme/đích điều hướng trái chính sách, open redirect/phishing |
| **Text URL** | URL được hiển thị bằng `textContent` | Không thực thi mã chỉ vì nó là text | Không chuyển text thành active sink ở bước sau |

Cùng một chuỗi có thể có tác động khác nhau tùy **vị trí sử dụng**. Ví dụ, đưa `javascript:...` vào `textContent` chỉ hiển thị ký tự. Nhưng đưa chuỗi đó vào một `href` được người dùng kích hoạt là một tình huống hoàn toàn khác.

**Không phải mọi API nhận URL đều thực thi JavaScript URL.** Những sink như `img.src`, `fetch()` hoặc `link.href` có cơ chế, giới hạn và chính sách khác nhau. Không nên suy luận một payload hoạt động trong `a.href` sẽ có cùng hành vi ở mọi thuộc tính hoặc phiên bản browser.

## 3. Mô hình ranh giới tin cậy

~~~mermaid
flowchart TD
    A["Input: URL từ request,<br/>DB, CMS, webhook, AI"] --> B["Parse schema + business intent"]
    B --> C{"URL được sử dụng ở đâu?"}
    C --> D["Hiển thị như text"]
    C --> E["Navigation: href / location"]
    C --> F["Code loading: script.src,<br/>import(), Worker"]
    D --> G["textContent / safe text binding"]
    E --> H["URL parser + allowlist<br/>scheme/origin/route"]
    F --> I["Server-controlled module/script ID<br/>mapping -> trusted asset"]
    H --> J["HTML attribute / DOM binding"]
    I --> K["Script loader + CSP/SRI<br/>theo deployment"]
    J --> L["Browser navigation"]
    K --> M["JavaScript execution"]
    N["Authorization, source integrity,<br/>least privilege, tests"] -.-> H
    N -.-> I
~~~

Một thiết kế tốt xác định rõ **loại hành động** trước khi nhận dữ liệu:

- **Xem tài liệu**: người dùng chọn `document_id`, server tạo một route tài liệu được phép.
- **Mở liên kết trợ giúp**: người dùng chọn một `help_topic` nằm trong enum; ứng dụng map sang URL đã duyệt.
- **Tải tính năng báo cáo**: người dùng chọn `feature=reports`; code map sang module có sẵn trong build.
- **Chèn script bên thứ ba**: chỉ quy trình triển khai hoặc quản trị có quyền đặc biệt mới thay đổi nguồn script, kèm kiểm tra integrity và rủi ro nhà cung cấp.

Không nên dùng một field chung `url` cho cả điều hướng, tải script, nhúng iframe và mở tài liệu nếu mỗi sink có mức độ tin cậy khác nhau.

## 4. Cơ chế của scheme javascript:

URL thông thường gồm **scheme** như `https:`, `http:` hoặc `mailto:`. Scheme `javascript:` có ý nghĩa đặc biệt trong các ngữ cảnh điều hướng được hỗ trợ: phần còn lại được diễn giải như mã JavaScript, thay vì thực hiện một yêu cầu HTTPS thông thường.

Ví dụ minh họa vô hại:

~~~text
https://docs.example.org/guides/start
javascript:console.log('demo')
~~~

Dòng đầu chỉ tới một tài nguyên HTTPS. Dòng sau mang **một đoạn mã** theo scheme đặc biệt. Nếu ứng dụng cho client tùy chọn URL và đưa nguyên chuỗi vào liên kết có thể kích hoạt, client có thể chọn một loại hành vi ngoài mục đích "mở trang".

### 4.1. Ví dụ anti-pattern

~~~javascript
function renderUserLinkUnsafe(container, rawUrl) {
  const link = document.createElement("a");
  link.textContent = "Mở tài liệu";

  // Sai về chính sách URL: DOM API không tự từ chối scheme nguy hiểm.
  link.href = rawUrl;

  container.replaceChildren(link);
}
~~~

Hàm trên **đã tránh ghép HTML string**, nên giảm nguy cơ attribute breakout. Nhưng việc gán `link.href = rawUrl` **không bảo đảm `rawUrl` là một URL điều hướng an toàn**. Nếu nguồn ngoài được quyền quyết định scheme, ứng dụng có thể đưa một script URL vào navigation sink.

### 4.2. Browser support và CSP có ảnh hưởng

Hành vi cụ thể của `javascript:` phụ thuộc loại navigation sink, tình huống kích hoạt, chính sách CSP và triển khai của browser. Một CSP phù hợp có thể ngăn thực thi một số JavaScript URL, nhưng không nên xem sự tồn tại của CSP như lý do để bỏ qua validation.

**Biện pháp gốc là không cho `javascript:` vào danh sách URL điều hướng được phép**, trừ một hệ thống cực kỳ đặc thù có mô hình tin cậy được thiết kế riêng. Ứng dụng nghiệp vụ thông thường nên dùng event handlers do code kiểm soát thay cho `javascript:` links.

### 4.3. Không dùng javascript: làm "nút bấm"

Đôi khi code cũ có:

~~~html
<!-- Legacy anti-pattern: dùng javascript: để mô tả một action. -->
<a href="javascript:void(0)">Lưu</a>
~~~

Cách tốt hơn là dùng một phần tử thể hiện đúng semantics:

~~~html
<button id="save-button" type="button">Lưu</button>
~~~

Và:

~~~javascript
document.getElementById("save-button").addEventListener(
  "click",
  () => saveThroughAuthorizedApi()
);
~~~

`saveThroughAuthorizedApi` là hàm ứng dụng minh họa; API backend phải xác thực và kiểm tra quyền hành động. Cách này **tách hành vi JavaScript khỏi URL**, dễ quản lý CSP, accessibility và test.

## 5. Vì sao HTML attribute encoding không chống được javascript: URL?

Giả sử template:

~~~html
<a href="{{ link_from_database }}">Mở liên kết</a>
~~~

Với template engine bật HTML autoescaping, các dấu nháy hoặc ký tự markup trong `link_from_database` có thể được encode để không thoát khỏi attribute `href`. Nhưng nếu giá trị là `javascript:...`, HTML encoder **không tự biết mục tiêu của ứng dụng chỉ cho phép URL `https:`**.

Phân biệt ba lớp:

| Lớp | Câu hỏi | Ví dụ kiểm soát |
| --- | --- | --- |
| **HTML attribute encoding** | Giá trị có làm thay đổi cấu trúc tag/attribute? | Quote value + autoescape hoặc attribute encoder |
| **URL policy/validation** | Scheme, host, route và mục đích có được phép? | URL parser + allowlist |
| **Authorization/source policy** | Người dùng có quyền mở hoặc chạy tài nguyên này? | Kiểm tra resource ID hoặc script ID |

Ví dụ nếu `rawUrl` đi vào `href`:

1. Parse/validate URL theo chính sách.
2. Lấy giá trị URL đã được chấp nhận.
3. Đưa vào `href` qua template/DOM binding an toàn.
4. Khi URL dẫn đến tài nguyên cần bảo vệ, endpoint đích vẫn phải kiểm tra quyền.

**URL validation không thay HTML encoding, và HTML encoding không thay URL validation.**

## 6. URL parser và canonicalization: kiểm tra giá trị sau khi phân tích

Một lỗi phổ biến là kiểm tra raw string bằng một biểu thức đơn giản:

~~~javascript
// KHÔNG NÊN: kiểm tra chuỗi raw quá yếu.
if (!rawUrl.toLowerCase().includes("javascript:")) {
  link.href = rawUrl;
}
~~~

Cách này là **denylist**. Nó không định nghĩa được các scheme thực sự được phép, không chặn mọi biến thể encoding/whitespace, và có thể cho qua những URL không đáp ứng nhu cầu sản phẩm.

Một số nguồn khác biệt cần xem xét:

- Tên scheme không nên được xử lý bằng so sánh nguyên văn case-sensitive.
- URL/HTML có thể đã trải qua entity decoding hoặc percent encoding ở những lớp khác nhau.
- URL parser có các quy tắc chuẩn hóa dấu chấm, dấu gạch chéo và ký tự điều khiển.
- URL tương đối được giải theo **base URL**; chuỗi bắt đầu `//` có thể chỉ đến host khác.
- Chuỗi giống host tin cậy có thể thực ra đặt host đó ở path hoặc userinfo.
- Một URL được chấp nhận ban đầu có thể điều hướng qua redirect đến nơi khác.

### 6.1. Ưu tiên allowlist scheme

Đối với liên kết điều hướng ngoài, chỉ cho phép `https:` nếu ứng dụng không cần scheme khác. Đối với route nội bộ, tốt nhất là tạo đường dẫn từ mã tài nguyên **do backend xác minh quyền**. Không cần hỗ trợ `javascript:`, `data:`, `file:` hoặc scheme tùy ý.

Ví dụ chính sách cho trang tài liệu công khai có host cố định:

~~~javascript
const DOCS_HOST = "docs.example.org";

function validateDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length === 0 ||
      raw.length > 2048 || raw !== raw.trim()) {
    throw new Error("Invalid URL input");
  }

  // Từ chối ASCII control chars trước khi URL parser chuẩn hóa.
  if (/[\u0000-\u001f\u007f]/u.test(raw)) {
    throw new Error("Control characters are not allowed");
  }

  let url;
  try {
    // Không cung cấp base: ví dụ này chỉ cho URL tuyệt đối.
    url = new URL(raw);
  } catch {
    throw new Error("Invalid URL syntax");
  }

  if (url.protocol !== "https:") {
    throw new Error("Unsupported URL scheme");
  }
  if (url.hostname !== DOCS_HOST || url.port !== "") {
    throw new Error("Unsupported URL host/port");
  }
  if (url.username || url.password) {
    throw new Error("URL userinfo is not allowed");
  }
  if (!url.pathname.startsWith("/guides/")) {
    throw new Error("Unsupported document route");
  }

  return url.href;
}
~~~

**Phạm vi của ví dụ:** chỉ là **URL policy cho liên kết tài liệu hiển thị**, không phải bộ kiểm chứng an toàn toàn năng cho SSRF, fetch, iframe hay script loading. Nó không nên được dùng lại cho `script.src` vì **nguồn JavaScript có yêu cầu tin cậy chặt hơn một liên kết HTTPS**.

Đối với dịch vụ có canonicalization khác giữa backend/browser, cần test đúng URL parser của hệ thống. Prefix path như `/guides/` chỉ là bộ lọc nghiệp vụ đơn giản; khi bảo vệ tài nguyên có quyền, tốt hơn là server tạo URL từ **ID và route cố định**, rồi endpoint kiểm tra quyền.

### 6.2. Không so sánh hostname bằng includes/endsWith tùy tiện

~~~javascript
// Sai: host giả có thể chứa tên trusted như một substring.
if (rawUrl.includes("example.org")) {
  link.href = rawUrl;
}
~~~

Cũng không nên kiểm tra `endsWith("example.org")` nếu không hiểu ranh giới nhãn domain: một tên miền khác có thể có hậu tố ký tự giống nhau. Khi cần cho phép cả subdomain, hãy dùng logic đúng về **exact host hoặc dấu chấm phân tách nhãn**, và chỉ trong trust model đã xác định.

Một sản phẩm chỉ cần mở `docs.example.org` nên dùng **exact host equality**, không cần mọi subdomain.

### 6.3. Không dùng regex để tái hiện toàn bộ URL parser

URL có tương tác phức tạp giữa scheme, authority, userinfo, host, port, path, fragment và encoding. Hãy dùng `new URL(...)` hoặc URL parser chuẩn của runtime, sau đó kiểm tra **các trường đã parse**. Regex có thể có ích để giới hạn field IDs/slug, nhưng không nên tự dùng regex ngắn làm URL parser đa năng.

## 7. Tạo URL nội bộ từ ID thay vì nhận một URL

Nếu chức năng là “mở tài liệu của người dùng”, client nên gửi `document_id`, không phải `href` tự chọn.

~~~json
{
  "document_id": "doc_123"
}
~~~

Backend kiểm tra actor/tenant và sinh route nội bộ:

~~~python
from urllib.parse import quote

def document_path(actor, document_id, repository):
    if type(document_id) is not str:
        raise ValueError("Invalid document ID")
    if not 1 <= len(document_id) <= 64:
        raise ValueError("Invalid document ID")
    if not document_id.isascii() or not (
        document_id.replace("_", "").isalnum()
    ):
        raise ValueError("Invalid document ID")

    # Interface nghiệp vụ minh họa: bắt buộc xác minh tenant/owner.
    repository.require_can_view(actor, document_id)

    return "/documents/" + quote(document_id, safe="")
~~~

Trên template server:

~~~html
<a href="{{ document_path }}">Xem tài liệu</a>
~~~

- `document_path` là route do server tạo, không chứa scheme tùy ý.
- Template engine cần bật HTML autoescape để bảo vệ quoted attribute.
- Endpoint `/documents/...` vẫn phải kiểm tra quyền khi nhận request.
- `require_can_view` là helper minh họa; phải triển khai theo nguồn dữ liệu và chính sách thực tế.

**Đừng coi một route khó đoán là authorization**. Script URL policy và object-level authorization là hai biện pháp khác nhau.

## 8. Dùng DOM API đúng cách khi cần tạo liên kết

~~~javascript
function createTrustedDocsLink(rawUrl, textLabel) {
  const approvedUrl = validateDocsUrl(rawUrl);

  const a = document.createElement("a");
  a.href = approvedUrl; // Đã qua URL policy.
  a.textContent = String(textLabel);
  a.rel = "noopener noreferrer";
  return a;
}
~~~

Hàm trên sử dụng DOM API thay vì tạo HTML source bằng nối chuỗi. `textContent` giữ label như dữ liệu; `href` nhận URL đã qua policy.

### 8.1. DOM API không thay URL policy

~~~javascript
// Đủ để tránh HTML-string breakout, nhưng KHÔNG đủ cho URL scheme.
anchor.setAttribute("href", userInput);
anchor.href = userInput;
window.location.assign(userInput);
~~~

Cả ba đều có thể đưa URL ngoài ý định vào một **navigation sink**. Việc API không gọi `innerHTML` không biến URL thành đáng tin.

### 8.2. Link thật khác action button

- **Điều hướng**: dùng `<a href="...">` với URL được phê duyệt.
- **Hành động trong trang**: dùng `<button>` và handler do code định nghĩa.
- **Hành động phía server**: gọi API đã xác thực/phân quyền, không nhét command hay token vào URL JavaScript.

Đừng sử dụng `javascript:void(0)` để thay cho một nút; nó làm lẫn ngữ nghĩa action và navigation.

## 9. Script resource URL: src của thẻ script là nguồn mã

Đối với:

~~~html
<script src="/static/js/app.js" defer></script>
~~~

URL chỉ đến một **tài nguyên sẽ được trình duyệt nạp và thực thi như JavaScript** nếu phù hợp các kiểm soát của môi trường. Đây là ranh giới tin cậy khác với một liên kết trợ giúp: nội dung script được phép thực thi trong ngữ cảnh trang, không phải chỉ hiển thị.

### 9.1. Anti-pattern: cho client chọn nguồn script

~~~javascript
// KHÔNG NÊN: request/DB/CMS value quyết định mã sẽ chạy.
function loadScriptUnsafe(rawScriptUrl) {
  const script = document.createElement("script");
  script.src = rawScriptUrl;
  document.head.appendChild(script);
}
~~~

Dù `script.src` được gán qua DOM property và không làm vỡ HTML attribute, nó có thể tải mã từ một nguồn mà ứng dụng không duyệt. Việc URL bắt đầu `https:` **chưa đủ** để cho phép chạy mã.

### 9.2. Tác động của script ngoài ý định

Một script được nạp trong trang có thể có các quyền đáng kể trong **origin và context** đó: đọc/sửa DOM, gọi API cùng origin theo quyền browser, thao tác với trạng thái trang hoặc gửi yêu cầu mạng trong phạm vi chính sách trình duyệt. Mức độ truy cập cookie phụ thuộc `HttpOnly`, SameSite, CSP và những cấu hình khác; nhưng một script không đáng tin trong trang vẫn là một vấn đề nghiêm trọng.

**HTTPS chỉ mã hóa/kiểm tra kênh và định danh host theo TLS**, không chứng minh rằng code do host đó phục vụ được ứng dụng cho phép thực thi.

## 10. Cho phép script bằng ID và mapping cố định

Thay vì nhận script URL tùy ý, ứng dụng nên nhận một **feature ID** được map sang asset đã nằm trong build hoặc nguồn deploy được phê duyệt:

~~~javascript
const SCRIPT_ASSETS = Object.freeze({
  charts: "/static/js/charts-v3.js",
  tables: "/static/js/tables-v2.js",
});

function loadApprovedFeature(featureKey) {
  if (typeof featureKey !== "string" ||
      !Object.prototype.hasOwnProperty.call(
        SCRIPT_ASSETS, featureKey
      )) {
    throw new Error("Unsupported feature");
  }

  const script = document.createElement("script");
  script.src = SCRIPT_ASSETS[featureKey];
  script.async = true;
  document.head.appendChild(script);
}
~~~

Điều kiện:

- `SCRIPT_ASSETS` là mapping literal do build/deployment quản lý.
- Người dùng chỉ chọn trong tập feature được phép, **không chọn URL**.
- Nếu feature có quyền riêng, cần kiểm tra authorization trước khi tải/khởi tạo và tiếp tục kiểm soát API backend.
- Tất cả file JavaScript trong mapping phải đến từ nguồn tin cậy, được bảo vệ khỏi upload/chỉnh sửa ngoài ý định.
- Cần xử lý duplicate loading, lifecycle, error và resource limits trong ứng dụng thật.

**Đừng tự mở rộng mapping bằng cách đọc tên file trong thư mục upload hoặc bảng CMS do khách hàng sửa được.** Một mapping chỉ an toàn nếu **đầu vào của nó thực sự tin cậy**.

### 10.1. Dynamic module imports

Không nên:

~~~javascript
// ANTI-PATTERN: request quyết định module URL/specifier.
async function loadModuleUnsafe(userSelectedModule) {
  return import(userSelectedModule);
}
~~~

Tùy bundler/runtime, dynamic import có thể bị giới hạn bởi build hoặc loader, nhưng không nên xem những giới hạn mặc định là một **chính sách bảo mật cho nguồn mã**.

Hướng đúng hơn là mapping sang những import expressions cố định:

~~~javascript
const FEATURE_LOADERS = Object.freeze({
  charts: () => import("./features/charts.js"),
  tables: () => import("./features/tables.js"),
});

async function loadFeature(featureKey) {
  if (!Object.prototype.hasOwnProperty.call(
    FEATURE_LOADERS, featureKey
  )) {
    throw new Error("Unsupported feature");
  }

  return FEATURE_LOADERS[featureKey]();
}
~~~

Một `featureKey` không đáng tin chỉ có quyền chọn **một khả năng đã cho phép**, không được trở thành code URL/specifier.

## 11. Worker và Service Worker URL cũng là code-loading sinks

Các API như:

~~~javascript
new Worker("/static/workers/report-worker.js");
navigator.serviceWorker.register("/service-worker.js");
~~~

liên quan tới **mã JavaScript** thực thi trong những môi trường và quyền khác nhau. Việc chỉ ra một URL không đồng nghĩa thao tác này là “mở liên kết”.

### 11.1. Không cho input ngoài chọn worker script

~~~javascript
// KHÔNG NÊN: user chọn URL script worker.
const worker = new Worker(userProvidedWorkerUrl);
~~~

Một Worker có môi trường khác window/DOM, nhưng vẫn có khả năng xử lý dữ liệu, thực thi logic và gửi network requests theo chính sách áp dụng. Service Worker còn có cơ chế đăng ký/scope và vòng đời đặc thù, cần được quản lý như một phần mã ứng dụng.

**Chính sách tốt:** Worker/Service Worker script URL là asset đã được deployment phê duyệt. User chỉ chọn tác vụ nghiệp vụ, không chọn mã thực thi.

### 11.2. Không nhầm worker message với worker source

Dữ liệu gửi qua `worker.postMessage(data)` có thể là **data message** nếu worker xử lý qua schema rõ ràng. Nó không giống việc `new Worker(data)` nhận một URL script do user điều khiển. Tuy nhiên, nếu worker tự dùng `eval` hoặc dynamic `import()` trên dữ liệu nhận được, ranh giới code/data lại bị phá vỡ ở tầng sau.

## 12. Scheme data:, blob: và các URL đặc biệt

Không chỉ có `javascript:` đáng chú ý. Một số scheme khác có thể dùng để biểu diễn hoặc tham chiếu nội dung:

| Scheme | Đặc điểm khái quát | Chính sách |
| --- | --- | --- |
| `https:` | Tài nguyên truyền qua TLS | Chỉ cho phép origin/path theo mục đích; **không tự trust script** |
| `http:` | Không có bảo vệ TLS như HTTPS | Thường không cho link/code tải trong môi trường nhạy cảm |
| `javascript:` | Code trong navigation contexts hỗ trợ | Từ chối trong các URL từ nguồn ngoài |
| `data:` | Nội dung nhúng trực tiếp trong URL | Không cho URL tùy ý; có thể chứa nội dung active ở một số sinks |
| `blob:` | URL trỏ tới Blob trong ngữ cảnh browser | Không xem là trusted code chỉ vì app tạo URL |
| `file:` | Gắn với hệ thống file cục bộ trong một số môi trường | Không cho user điều hướng/tải script kiểu này |
| `mailto:` / `tel:` | Hành động đặc thù mail/điện thoại | Chỉ cho nếu nghiệp vụ yêu cầu; validate riêng |
| Scheme lạ | Custom protocol handler hoặc scheme do browser/OS hỗ trợ | Deny by default |

`data:`, `blob:` không **tự đồng nghĩa** script sẽ chạy trong mọi sink. Tác động phụ thuộc URL consumer, resource type, CSP và trình duyệt. Điều đúng là **không cho người dùng nhập arbitrary URL rồi suy luận mọi scheme đều phù hợp**, nhất là tại nơi tải code.

### 12.1. Blob URL không phải bảo đảm tin cậy

Ví dụ một hệ thống tự tạo Blob URL cho file download có thể hoàn toàn hợp lệ. Nhưng nếu cùng API được dùng để tạo **script source từ text user** rồi tải/thực thi, nội dung vẫn là mã không đáng tin. Kiểm soát phải dựa trên **nguồn nội dung, quyền thực thi và sink**, không chỉ scheme.

### 12.2. Data URL không phải chỉ là một chuỗi mã hóa

Nội dung `data:` có thể mang MIME type và payload; mức thực thi khác nhau tùy nơi nhúng. Một URL `data:` có thể có ích cho ảnh/asset nội bộ được kiểm soát, nhưng không nên mở rộng thành “cho phép data URLs ở mọi link hoặc script sink”.

**Tách policy theo mục đích:** ảnh preview, URL điều hướng, script source và iframe không nên dùng chung một danh sách scheme.

## 13. Nội dung URL có thể đã bị biến đổi qua nhiều lớp

Khi một URL nằm trong HTML source, nhiều lớp có thể cùng tham gia:

~~~text
Request URL/JSON
   -> server parse & validate
   -> template render
   -> HTML entity encoding
   -> browser HTML parser (entity decoding)
   -> DOM attribute/property
   -> URL parser / navigation or script loader
~~~

Nếu backend chỉ kiểm tra **chuỗi raw** nhưng browser nhận **giá trị đã decode hoặc đã được ghép lại** theo cách khác, quyết định bảo mật có thể không khớp với giá trị được dùng thật.

### 13.1. Ví dụ encoding giữa HTML và URL

Một string trong template có thể biểu diễn dấu ký tự thông qua HTML entity. HTML parser sẽ decode entity trước khi đưa thuộc tính tới URL consumer. Do đó:

- Không kiểm soát security URL bằng phép tìm raw substring trong HTML source.
- Không tự viết một decoder HTML rồi coi mọi URL đều tương đương.
- Không render một URL qua hai vòng template hoặc một vòng `innerHTML` bổ sung.
- Kiểm tra scheme và origin trên **đối tượng URL được parse theo contract của môi trường đích**.

### 13.2. Tránh validation trước rồi biến đổi sau

Nếu ứng dụng validate một URL rồi tiếp tục:

- `decodeURIComponent` thêm lần nữa,
- nối prefix/suffix không rõ ràng,
- trim/normalize khác,
- lấy URL từ DOM rồi serialize lại như HTML,
- ghi vào một field khác có URL parsing rules mới,

thì dữ liệu **đã được dùng sau validation có thể không còn là giá trị đã được kiểm tra**. Validation nên áp dụng cho biểu diễn cuối cùng hoặc URL object được dùng trực tiếp, và không tiếp tục biến đổi tùy tiện sau khi đã quyết định cho phép.

### 13.3. Không dùng một hàm “escape URL” cho mọi sink

`encodeURIComponent` hữu ích để encode **thành phần** như giá trị query parameter hoặc một path segment do server đưa vào. Nó không phải bộ kiểm tra `javascript:` và không nên được áp nguyên xi lên toàn bộ URL trước khi xác định scheme, origin và semantics.

**URL parsing/validation** và **HTML output encoding** là hai bước khác nhau; thứ tự và điểm thực thi cần rõ ràng.

## 14. Nguồn script HTTPS: cần chính sách tin cậy mạnh hơn link bình thường

Một ứng dụng có thể cho phép link tài liệu từ nhiều website, nhưng **script source** phải chịu tiêu chuẩn nghiêm hơn:

- Asset thuộc bản build của ứng dụng hoặc một CDN có kiểm soát.
- Nội dung script được review/versioned, không cho user uploads ghi đè.
- Origin/path được cho phép cụ thể.
- Có cơ chế kiểm soát dependency, release và thay đổi nguồn script.
- Áp Content Security Policy phù hợp, cân nhắc Subresource Integrity khi dùng file ngoài cố định.
- Hạn chế inline scripts và khả năng tạo scripts động ngoài ý định.
- Có biện pháp phát hiện supply-chain compromise.

### 14.1. Vì sao CDN URL hợp lệ vẫn chưa đủ?

Nếu code nhận:

~~~json
{"script_url": "https://cdn.example.org/user-chosen.js"}
~~~

rồi kiểm tra hostname chỉ là `cdn.example.org`, điều đó vẫn không chứng minh **path đó chỉ tới script đã được tổ chức phê duyệt**. Một CDN có thể chứa nhiều tenant hoặc cho phép upload nội dung. Nếu một host có thể phục vụ JavaScript do người dùng khác kiểm soát, **allowlist host có thể quá rộng**.

Giải pháp thường là **asset mapping cố định, version/hash và quyền ghi trên storage**, không cấp quyền chạy mọi script trên cùng một hostname.

### 14.2. SRI với tài nguyên ngoài cố định

Subresource Integrity (SRI) cho phép browser kiểm tra hash nội dung subresource trước khi sử dụng trong những điều kiện được hỗ trợ:

~~~html
<!-- Hash chỉ là placeholder: thay bằng hash thực từ pipeline tin cậy. -->
<script
  src="https://static.example.org/lib/example.min.js"
  integrity="sha384-BASE64_HASH_FROM_BUILD_PIPELINE"
  crossorigin="anonymous"
  defer
></script>
~~~

Đoạn này là **mẫu cấu hình**, không chứa một hash hợp lệ có thể dùng nguyên. Với tài nguyên cross-origin, SRI thường cần CORS phù hợp; phải kiểm tra tài liệu và phản hồi server.

SRI đặc biệt hữu ích cho script **cố định theo phiên bản**, nhưng không tự cho phép client tùy ý chọn URL/hash hoặc giải quyết toàn bộ supply-chain risks. Hash và script URL phải được quản lý bởi build/release pipeline tin cậy.

## 15. CSP: lớp giảm tác động, không phải thay thế URL policy

**Content Security Policy** có thể giới hạn nguồn script, inline script và nhiều loại tải tài nguyên. Một chính sách phù hợp có thể khiến JavaScript URL hoặc script ngoài danh sách cho phép không thực thi trong nhiều trường hợp.

Ví dụ định hướng:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

Đây là **ví dụ khái niệm**, không phải CSP production hoàn chỉnh. Trong ứng dụng thật phải xét nonce/hashes, module scripts, dynamic loads, third-party dependencies, report-only và khả năng tương thích.

### 15.1. Không suy luận `script-src 'self'` luôn đủ

Nếu cùng origin của ứng dụng cho phép upload file JavaScript/HTML mà có thể được phục vụ như script, chính sách `'self'` có thể không phân biệt được **mã trusted của ứng dụng** và **file user upload**. Cần bảo vệ nguồn asset và cấu hình origin/storage rõ ràng.

CSP cũng không thay cho:

- Validation scheme/URL trước khi tạo liên kết.
- Phân quyền trên tài nguyên.
- Bảo vệ content integrity của script đã cho phép.
- Kiểm soát các DOM sinks của code ứng dụng.
- Correct output encoding trong HTML.

### 15.2. Nonce, hash và strict-dynamic

Các ứng dụng hiện đại có thể dùng **nonce/hash-based CSP** và `strict-dynamic` để kiểm soát nguồn script. Cơ chế này cần cấu hình phù hợp browser và cách ứng dụng nạp script. Không bật tùy tiện hay suy luận rằng mọi script được tạo từ JS sẽ tự bị chặn/cho phép theo cùng quy tắc.

**CSP là defense in depth, không phải lý do cho phép arbitrary URLs đi vào code-loading sinks.**

## 16. Trusted Types: bảo vệ một số DOM code sinks

**Trusted Types** là cơ chế được hỗ trợ trên một số trình duyệt để hạn chế việc đưa string vào những DOM sinks nhạy cảm. Khi cấu hình/enforcement phù hợp, một số vị trí có thể yêu cầu các giá trị thuộc loại được chính sách tạo ra, ví dụ `TrustedHTML`, `TrustedScript` hoặc `TrustedScriptURL`, tùy sink.

Điểm cần hiểu:

- `TrustedScriptURL` liên quan đến những nơi script URL được sử dụng theo API/browser hỗ trợ.
- `TrustedHTML` liên quan tới những HTML injection sinks như `innerHTML` ở môi trường hỗ trợ.
- `TrustedScript` liên quan đến những script-content sinks phù hợp.
- Trusted Types **không tự biết URL nào là script được phê duyệt**. Custom policy tạo giá trị trusted vẫn phải có **allowlist và review**.
- Trình duyệt có thể khác nhau về mức hỗ trợ; vẫn cần server-side và code-side safeguards.

### 16.1. Không tạo policy luôn trả input nguyên vẹn

Một Trusted Types policy có phương thức tạo `TrustedScriptURL` mà không kiểm tra đầu vào sẽ làm yếu mục tiêu bảo vệ.

Thay vì chuyển `rawUrl` thành trusted chỉ để vượt TypeError, hãy xây **mapping từ feature ID tới asset được kiểm soát**, rồi cho policy chấp nhận đúng những asset đó theo contract.

### 16.2. Policy không thay authorization

Dù một script URL được phê duyệt, user vẫn không nhất thiết được phép bật mọi tính năng. Trước khi kích hoạt script/module, hệ thống phải xác minh quyền nghiệp vụ tương ứng; và API backend luôn kiểm tra quyền khi được gọi.

## 17. Framework binding: React và Vue vẫn cần URL policy

React thường tránh việc tạo raw HTML attributes từ text thông thường, nhưng **framework escaping không đồng nghĩa validation mọi URL**. Tùy version, framework có thể cảnh báo hoặc chặn một số scheme, nhưng application security không nên chỉ dựa vào behavior mặc định.

### 17.1. React: link với URL đã kiểm tra

~~~jsx
function DocsLink({ rawUrl, label }) {
  let approvedUrl = null;

  try {
    approvedUrl = validateDocsUrl(rawUrl);
  } catch {
    return <span>Liên kết không hợp lệ</span>;
  }

  return (
    <a href={approvedUrl} rel="noopener noreferrer">
      {label}
    </a>
  );
}
~~~

`validateDocsUrl` là hàm ở mục 6. React data binding giúp xử lý nội dung label như text, nhưng **policy scheme/host vẫn phải được áp trước khi tạo link**.

### 17.2. React: không nhận URL script từ props tùy ý

~~~jsx
// Không nên nếu source đến từ untrusted request/CMS:
// <script src={userSelectedScriptUrl} />
~~~

Nếu ứng dụng cần tải một feature theo role, hãy dùng `FEATURE_LOADERS` với module imports cố định. Không expose một component “load any script URL” cho dữ liệu từ bên ngoài.

### 17.3. Vue: bind một giá trị đã qua policy

~~~html
<template>
  <a :href="approvedDocsUrl" rel="noopener noreferrer">
    Xem tài liệu
  </a>
</template>
~~~

Giá trị `approvedDocsUrl` phải đến từ URL builder/validator đáng tin. Không chỉ vì `:href` là data binding mà xem mọi scheme là được phép. Tương tự, `v-html` là HTML source sink riêng, không dùng với raw data không tin cậy.

## 18. Không xây navigation URL bằng phép nối thiếu cấu trúc

Một số code tự ghép URL:

~~~javascript
// ANTI-PATTERN nếu pathOrUrl từ nguồn ngoài được coi như URL đầy đủ.
window.location.href = "/documents/" + userSuppliedPathOrUrl;
~~~

Nếu `userSuppliedPathOrUrl` là một **path fragment tùy ý**, ứng dụng vẫn có thể điều hướng sai route, đưa query/fragment ngoài ý định hoặc tạo link tới tài nguyên không có quyền.

Hướng tốt hơn là tạo URL từ những thành phần đã validate:

~~~javascript
function makeDocumentUrl(documentId) {
  if (typeof documentId !== "string" ||
      !/^[A-Za-z0-9_]{1,64}$/.test(documentId)) {
    throw new Error("Invalid document ID");
  }

  return "/documents/" + encodeURIComponent(documentId);
}
~~~

Hàm này tạo **relative route cố định**, không nhận scheme/host tùy ý. Khi điều hướng, vẫn cần backend kiểm tra tài liệu thuộc quyền actor. `encodeURIComponent` dùng cho **path segment**, không phải biện pháp xác thực danh tính hoặc URL allowlist tổng quát.

### 18.1. Query parameter cũng là dữ liệu

~~~javascript
function makeSearchUrl(term) {
  const url = new URL("/search", window.location.origin);
  url.searchParams.set("q", term);
  return url.pathname + url.search;
}
~~~

`URLSearchParams` giúp biểu diễn query value đúng ngữ cảnh, tránh tự nối query string. Điều đó không thay validation độ dài/input hoặc kiểm soát query/backend injection.

## 19. Open redirect và Script URL: liên quan nhưng không đồng nhất

Một ứng dụng có thể nhận `return_url` sau khi đăng nhập. Nếu cho phép điều hướng tới URL do người dùng chọn mà không có policy, có ít nhất hai nhóm rủi ro:

1. **URL scheme nguy hiểm trong navigation sink**, ví dụ `javascript:` khi context/browser hỗ trợ.
2. **Open redirect** đến website ngoài dùng để lừa người dùng hoặc gây vấn đề luồng xác thực.

Ngăn `javascript:` không tự sửa open redirect. Ngược lại, chỉ ngăn domain bên ngoài nhưng vẫn chấp nhận mọi relative/special URL chưa chắc đáp ứng policy của ứng dụng.

### 19.1. Mẫu tốt: return-to bằng enum hoặc đường dẫn nội bộ

~~~json
{"return_to": "orders"}
~~~

Backend map:

~~~python
RETURN_ROUTES = {
    "home": "/",
    "orders": "/orders",
    "profile": "/profile",
}

def safe_return_route(key):
    if type(key) is not str or key not in RETURN_ROUTES:
        return RETURN_ROUTES["home"]
    return RETURN_ROUTES[key]
~~~

Đây là cách **không cần parse URL tùy ý**, phù hợp nếu sản phẩm chỉ có vài đích điều hướng. Với OAuth/OIDC redirect URIs, còn phải theo chính sách đăng ký redirect URI chính xác của giao thức; không tự áp một kiểm tra URL nới lỏng.

## 20. Dynamic script sources trong CMS, analytics và tag managers

Một tính năng thường gặp là cho admin cấu hình analytics pixel, tag hoặc script của nhà cung cấp.

### 20.1. Vì sao là thao tác có đặc quyền?

Khi cho một script ngoài chạy trong trang, bạn trao cho mã đó các năng lực trong bối cảnh website. Vì vậy:

- Không cho người dùng thông thường hay dữ liệu nhập từ CMS công khai quyết định `script.src`.
- Phân biệt **ID của nhà cung cấp analytics đã được phê duyệt** và arbitrary URL.
- Xác định người chịu trách nhiệm duyệt nguồn code, phạm vi trang được chạy và điều kiện consent/privacy.
- Cấu hình CSP, versioning/SRI nếu phù hợp.
- Giới hạn nơi script xuất hiện, cân nhắc isolation nếu không cần truy cập DOM chính.
- Có cơ chế thu hồi nhanh nếu nhà cung cấp bị compromise.

### 20.2. Tránh "script URL trong database = trusted"

Dữ liệu trong DB có thể đến từ import, support tooling hoặc một tài khoản bị chiếm quyền. Khi một chuỗi URL được đọc từ DB rồi gán vào `script.src`, nó là **input với quyền thực thi**, không chỉ là cấu hình văn bản. Phải đảm bảo provenance, quyền ghi, validation và quy trình phê duyệt của dữ liệu ấy.

## 21. Test đơn vị: javascript: phải bị từ chối

Có thể kiểm tra validator mà không cần chạy bất kỳ JavaScript URL nào.

Ví dụ Node.js test runner:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function validateDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length === 0 ||
      raw.length > 2048 || raw !== raw.trim() ||
      /[\u0000-\u001f\u007f]/u.test(raw)) {
    throw new Error("Invalid URL input");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new Error("Invalid URL syntax");
  }

  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.org" ||
      url.port !== "" ||
      url.username || url.password ||
      !url.pathname.startsWith("/guides/")) {
    throw new Error("URL not allowed");
  }

  return url.href;
}

test("accepts an approved documentation URL", () => {
  assert.equal(
    validateDocsUrl("https://docs.example.org/guides/start"),
    "https://docs.example.org/guides/start"
  );
});

test("rejects JavaScript scheme", () => {
  assert.throws(() => validateDocsUrl(
    "javascript:console.log('test')"
  ));
  assert.throws(() => validateDocsUrl(
    "JaVaScRiPt:console.log('test')"
  ));
});

test("rejects unsupported schemes and hosts", () => {
  for (const raw of [
    "data:text/plain,hello",
    "http://docs.example.org/guides/start",
    "https://docs.example.org.evil.test/guides/start",
    "https://docs.example.org@evil.test/guides/start",
    "https://other.example.org/guides/start",
  ]) {
    assert.throws(() => validateDocsUrl(raw));
  }
});

test("rejects whitespace and control characters", () => {
  assert.throws(() => validateDocsUrl(
    " https://docs.example.org/guides/start "
  ));
  assert.throws(() => validateDocsUrl(
    "https://docs.example.org/guides/start\n"
  ));
});

test("rejects arbitrary paths", () => {
  assert.throws(() => validateDocsUrl(
    "https://docs.example.org/admin"
  ));
});
~~~

Test trên xác nhận **đúng một URL policy cho link tài liệu**. Nó không chứng minh mã nguồn `script.src` an toàn; đó là **một policy khác** cần test riêng bằng mapping assets tin cậy.

### 21.1. Chú ý về kiểm thử normalization

Có thể thêm các ca:

- Chữ hoa/chữ thường của scheme/hostname.
- URL tương đối và URL bắt đầu bằng `//`.
- Userinfo/port.
- Path có `.`, `..` và những biến thể percent encoding.
- Các ký tự điều khiển bị URL parser bỏ qua/normalize.
- Đầu vào từ HTML entity đã được browser decode.
- Redirect của đích hợp lệ nếu chính sách cần chống điều hướng ra ngoài.

Không cần dùng payload phá hoại; chỉ cần xác nhận **parsed URL cuối** nằm đúng tập đã cho phép.

## 22. Test DOM: link không có scheme nguy hiểm

Một kiểm thử browser integration có thể tạo link bằng dữ liệu giả và đọc thuộc tính/URL property trong DOM.

Ví dụ Playwright, giả định ứng dụng test có trang với input fixture:

~~~javascript
import { test, expect } from "@playwright/test";

test("documentation link uses the approved URL", async ({ page }) => {
  await page.goto("/test/docs-link");

  const link = page.locator("#docs-link");
  await expect(link).toHaveCount(1);

  // Trang test phải gắn approved URL qua đường code thực tế.
  await expect(link).toHaveAttribute(
    "href",
    "https://docs.example.org/guides/start"
  );

  const protocol = await link.evaluate(
    (element) => new URL(element.href).protocol
  );
  expect(protocol).toBe("https:");
});
~~~

**Giới hạn:** đây là khung test, cần fixture thực sự truyền dữ liệu qua validator và UI component production. Chỉ xác minh một link đã hardcode trong trang không chứng minh request user được xử lý an toàn.

### 22.1. Test negative input không cần click vào script URL

Trong test có URL bị từ chối, hãy assert rằng UI **không tạo link active**, hoặc chuyển sang text/placeholder theo contract. Không cần click vào `javascript:...` để chứng minh validator hoạt động.

### 22.2. Test nạp script bằng allowlist

Một regression test khác nên xác nhận:

1. `featureKey` hợp lệ chỉ tạo `script.src` trong danh sách assets đã duyệt.
2. `featureKey` không có trong map bị từ chối.
3. Không thể gửi raw URL để ghi đè asset path.
4. Không có load script từ nguồn upload/user-controlled.
5. CSP và SRI config áp dụng phù hợp với các script thực tế.
6. Không có quyền API backend nào được cấp chỉ vì script đã được tải.

## 23. Ma trận kiểm thử theo sink

| Sink/tình huống | Input hoặc điều kiện | Bất biến cần xác nhận |
| --- | --- | --- |
| `a.href` | `javascript:...` | Bị từ chối, không tạo active link |
| `window.location` | URL do request chọn | Có scheme/origin/route policy trước navigation |
| `a.href` | `https://docs.example.org/guides/x` | Được cho phép theo đúng link policy |
| `a.href` | Host nhìn giống allowlist | Exact host check, không substring |
| `a.href` | URL có userinfo | Không lừa được bằng host nằm trong username |
| `href` trong HTML template | URL chứa dấu nháy/`&` | Attribute encoding và URL validation độc lập |
| `a.href` từ DOM | `data:`/`file:` | Từ chối nếu ngoài contract |
| `script.src` | URL từ request | Không được gán trực tiếp |
| `script.src` | Feature ID đã allowlist | Chỉ load fixed script asset |
| `import()` | Dynamic specifier từ request | Không được truyền raw; dùng fixed import mapping |
| `new Worker(url)` | Worker URL từ bên ngoài | Chỉ dùng worker scripts do ứng dụng kiểm soát |
| Service Worker register | URL có thể sửa bởi user | Không được chấp nhận |
| `blob:` / `data:` | Script source tùy ý | Không được coi trusted code chỉ vì scheme |
| CSP | Script ngoài policy | Bị chặn trong những browser hỗ trợ theo cấu hình |
| SRI | Script file đổi nội dung bất ngờ | Integrity check phát hiện mismatch trong phạm vi hỗ trợ |
| Trusted Types | String tới restricted script sink | Policy chỉ tạo trusted values từ allowlist |
| `innerHTML` | URL lấy từ database rồi ghép HTML | Không parse raw; dùng safe DOM APIs |
| Open redirect | Return URL chỉ sang website lạ | Chỉ cho route/origin được duyệt |
| Multi-tenant | Document URL thuộc tenant khác | Backend từ chối truy cập |
| Output reuse | URL đã validate bị transform sau đó | Kiểm tra lại biểu diễn cuối/canonicalization |
| Third-party CDN | Host hợp lệ nhưng path user upload | Không cho chạy arbitrary script |
| Framework binding | React/Vue `href` | App policy không dựa hoàn toàn vào framework defaults |

## 24. Case study: trang tài liệu và widget hỗ trợ

Giả sử một cổng học tập hiển thị đường dẫn tới tài liệu và cho người dùng bật widget biểu đồ.

### 24.1. Thiết kế ban đầu

Client gửi:

~~~json
{
  "document_url": "any string",
  "widget_script_url": "any string"
}
~~~

Frontend:

~~~javascript
function applySettingsUnsafe(settings) {
  const a = document.getElementById("document-link");
  a.href = settings.document_url;

  const script = document.createElement("script");
  script.src = settings.widget_script_url;
  document.head.appendChild(script);
}
~~~

Vấn đề:

- `document_url` có thể chứa scheme hoặc đích ngoài chính sách.
- `widget_script_url` trao quyền lựa chọn **mã chạy trong trang** cho dữ liệu ngoài.
- Gán qua DOM API không phá HTML attribute nhưng không thực thi URL policy.
- Không kiểm tra quyền xem tài liệu hoặc quyền bật widget.
- Nếu cấu hình được lưu vào DB, lỗi có thể trở thành **stored/second-order injection**.

### 24.2. Thiết kế an toàn hơn

Client chỉ gửi **ID nghiệp vụ**:

~~~json
{
  "document_id": "doc_123",
  "widget": "charts"
}
~~~

Server:

1. Xác thực actor và tenant.
2. Xác minh `document_id` thuộc quyền actor.
3. Tạo đường dẫn nội bộ bằng route/ID cố định.
4. Kiểm tra `widget` thuộc tập feature được quyền dùng.
5. Trả cấu trúc dữ liệu có schema, **không chứa raw script URL**.

Frontend:

~~~javascript
const WIDGETS = Object.freeze({
  charts: () => import("./widgets/charts.js"),
  none: async () => null,
});

async function renderApprovedSettings(settings) {
  const link = document.getElementById("document-link");
  link.href = makeDocumentUrl(settings.document_id);
  link.textContent = "Mở tài liệu";

  if (!Object.prototype.hasOwnProperty.call(
    WIDGETS, settings.widget
  )) {
    throw new Error("Unsupported widget");
  }

  await WIDGETS[settings.widget]();
}
~~~

`makeDocumentUrl` ở mục 18 chỉ xây route; backend vẫn phải kiểm tra quyền khi tài liệu được mở. Các modules trong `WIDGETS` là nguồn code đã được duyệt, không lấy từ trường URL của request.

### 24.3. Kỳ vọng test

- Input `javascript:...` không có nơi nào được chấp nhận như document ID hoặc navigation URL.
- Widget được load đúng asset mapping, không dùng script URL do user chọn.
- Actor tenant A không mở được tài liệu tenant B.
- Không có script tag mới chỉ đến host/path ngoài nguồn deployment tin cậy.
- CSP/asset integrity hoạt động theo contract.
- Text và URL không bị lấy ra rồi ghép lại thành raw HTML source.
- Lỗi không lộ secrets/stack trace hoặc dữ liệu tenant khác.

## 25. Những ngộ nhận thường gặp

**“HTML attribute đã autoescape thì `href` chắc chắn an toàn.”** Không. Autoescape ngăn attribute breakout nhưng không chặn scheme `javascript:` hoặc một đích điều hướng ngoài chính sách.

**“`link.href = userValue` an toàn vì không dùng `innerHTML`.”** Không. DOM property binding tránh HTML serialization injection nhưng vẫn nhận một URL có semantics riêng.

**“Cứ bắt đầu bằng https là có thể dùng làm script source.”** Không. Script ngoài đáng tin phải được phê duyệt ở cấp asset/content, không chỉ dựa scheme TLS.

**“Denylist chuỗi `javascript:` là đủ.”** Không. Nó không định nghĩa các scheme được phép, và có thể sai với normalization/parsing. Dùng URL parser + allowlist.

**“CSP thay việc kiểm tra URL.”** Không. CSP là defense in depth, phụ thuộc cấu hình và browser. URL policy vẫn là trách nhiệm của ứng dụng.

**“Bật Trusted Types thì mọi script URL đều đáng tin.”** Không. Trusted Types policy có thể quá rộng; chính policy phải giới hạn nguồn mã và hành động.

**“`blob:` luôn an toàn vì do trang tạo.”** Không. Nếu nội dung Blob hoặc việc chọn URL chịu ảnh hưởng từ dữ liệu ngoài, nguồn mã vẫn không đáng tin.

**“`data:` chỉ là một dạng encoding.”** Không. Tùy sink, data URL có thể đại diện cho tài nguyên active; policy phải quyết định theo ngữ cảnh.

**“Cho người dùng chọn JavaScript module là giống chọn link tài liệu.”** Không. Một module được import là **code được thực thi**, yêu cầu kiểm soát chặt hơn navigation link.

**“Chặn `javascript:` sẽ sửa mọi XSS.”** Không. XSS còn có `innerHTML`, event handlers, script insertion, unsafe templates và nhiều sinks khác. Phải review toàn bộ đường data-to-code.

**“Script URL đã nằm trong database nên trusted.”** Không. Dữ liệu ở DB có thể được nhập/sửa bởi các tác nhân ít quyền. Trust phải dựa trên provenance và quyền ghi/duyệt.

**“URL thuộc cùng origin thì không cần kiểm tra đường dẫn.”** Không. Nếu cùng origin có vùng upload tài nguyên không tin cậy hoặc endpoint không dành để làm script, origin equality có thể quá rộng.

**“Người dùng không nhìn thấy link/script tag nên không khai thác được.”** Không. Dữ liệu DOM/JS API có thể được kích hoạt bởi logic trang, background job hoặc tương tác khác. Cần giữ ranh giới quyền dù UI có ẩn.

## 26. Checklist code review

1. **Nguồn URL:** chuỗi đến từ HTTP, webhook, database, CMS, file import, query parameter hay AI output?
2. **Sink chính xác:** `a.href`, `location.assign`, `script.src`, `import()`, `Worker`, iframe, image hay text?
3. **Có phân biệt navigation và code loading?** Không dùng chung một URL allowlist cho cả hai?
4. **URL policy:** scheme, origin/host, port, path và mục đích được xác định theo operation?
5. **Parsed URL:** có dùng URL parser chuẩn thay vì `includes`/regex denylist trên raw string?
6. **Canonicalization:** có decode/normalize/trim sau validation hoặc khác biệt parser giữa backend/browser?
7. **Scheme đặc biệt:** `javascript:`, `data:`, `blob:`, `file:` hoặc unknown protocols có bị từ chối theo contract?
8. **Link nội bộ:** có thể nhận resource ID rồi tạo route cố định thay vì URL tùy ý?
9. **Object authorization:** backend kiểm tra tenant/owner/role khi tạo và khi mở tài nguyên?
10. **HTML output:** quoted attr + autoescape/DOM binding; không dùng raw HTML source?
11. **Actions:** có thay `javascript:` anchors bằng `button` + trusted event handler?
12. **Script loading:** có bất kỳ raw URL từ client/CMS/DB đi vào `script.src` hay dynamic `import()`?
13. **Asset integrity:** script nguồn tin cậy được pin/version, không nằm trong khu user upload?
14. **Worker:** Worker/Service Worker scripts chỉ do deployment chọn?
15. **CSP:** script-src, nonce/hash/strict-dynamic, base-uri/object-src được cấu hình đúng và test?
16. **SRI:** tài nguyên cross-origin cố định có cơ chế integrity/crossorigin phù hợp?
17. **Trusted Types:** policy có allowlist chặt, không pass-through raw strings?
18. **Framework:** React/Vue link binding có URL validation riêng, không dựa hoàn toàn vào defaults?
19. **Third-party integrations:** analytics/tag manager/script widgets có quy trình duyệt và thu hồi?
20. **Tests:** có negative URLs, misleading hosts, normalization, userinfo, script feature mapping và tenant cases?
21. **Observability:** log URL có redaction secrets/token và không tạo XSS trong dashboard?
22. **Sink kế tiếp:** URL/text được đọc ra rồi dùng lại trong HTML, JS, shell, SQL hoặc agent có được đánh giá lại theo context mới?

## 27. Bài tập vận dụng

### Bài 1 — Hai URL, hai mức tin cậy

Một endpoint nhận `redirect_url` và `script_url` do cùng một người dùng nhập.

**Yêu cầu:** giải thích vì sao URL điều hướng và URL tải script không thể dùng chung chính sách. Thiết kế lại API bằng `return_to` và `feature_id` có mapping do server quản lý.

### Bài 2 — URL đã HTML-escape

Một Jinja template có:

~~~html
<a href="{{ raw_url }}">Mở</a>
~~~

Autoescape đã bật.

**Yêu cầu:** giải thích nó bảo vệ ranh giới nào, ranh giới nào còn thiếu nếu `raw_url` có scheme `javascript:`, và cần kiểm tra ở đâu trước khi render.

### Bài 3 — DOM API không phải validator

Code:

~~~javascript
const link = document.createElement("a");
link.href = userProvidedUrl;
~~~

**Yêu cầu:** thay bằng hàm kiểm tra scheme/origin hoặc route builder từ ID. Vì sao `createElement` vẫn chưa đủ để quyết định URL đáng tin?

### Bài 4 — Dynamic import

Một dashboard dùng `import(request.query.module)` để bật các biểu đồ.

**Yêu cầu:** thiết kế mapping `charts`/`tables` sang import expressions cố định; bổ sung quyền theo vai trò và test các module IDs ngoài enum.

### Bài 5 — Script từ CDN

Một nhóm muốn cho phép mọi `https://cdn.example.org/...` làm `script.src` vì CDN sử dụng HTTPS.

**Yêu cầu:** phân tích vì sao hostname/HTTPS chưa chứng minh content trust, nhất là khi CDN có thư mục upload. Đề xuất asset version pinning, build allowlist, CSP, SRI nếu phù hợp và quyền thay đổi nguồn.

### Bài 6 — Stored configuration

Một admin panel ghi URL widget vào database. Người xem không trực tiếp chỉnh URL, nhưng worker đọc cấu hình rồi chèn `script.src`.

**Yêu cầu:** phân tích nguồn tin cậy và quyền ghi config, nguy cơ second-order injection và cách chuyển sang widget ID đã phê duyệt.

## 28. Tổng kết

**Script URL** là một chủ đề quan trọng trong **JavaScript và DOM** vì một chuỗi trông như địa chỉ tài nguyên có thể trở thành **mã được thực thi**. Scheme `javascript:` có thể mang code trong một số navigation contexts; còn `script.src`, `import()`, Worker hoặc Service Worker URL có thể chọn **nguồn JavaScript được nạp và chạy**. Hai nhóm này đều cần ranh giới dữ liệu–mã, nhưng **mức độ quyền và chính sách cho phép phải khác nhau**.

Để phòng vệ, hãy dùng **URL parser với allowlist scheme/origin/route** cho navigation, ưu tiên **resource ID và route cố định** thay cho URL tùy ý, và **mapping feature/module ID sang script asset tin cậy** cho code-loading sinks. HTML attribute encoding và DOM APIs vẫn quan trọng, nhưng không thay URL policy hoặc kiểm soát provenance của script. CSP, SRI và Trusted Types bổ sung khả năng giảm tác động; chúng chỉ hiệu quả khi nguồn mã và chính sách thực sự được quản lý chặt chẽ.

Nguyên tắc xuyên suốt module phòng chống injection vẫn là: **mỗi khi dữ liệu đi tới một interpreter mới, phải xác định sink, giữ cấu trúc do hệ thống tin cậy kiểm soát và kiểm tra quyền theo ngữ cảnh đó**. Một URL đã được lưu an toàn trong SQL hoặc encode đúng thành HTML attribute vẫn không tự đáng tin để đưa vào JavaScript execution, shell, template, XPath hay công cụ AI.
