# URL trong DOM: kiểm soát nguồn, scheme và đích điều hướng để ngăn injection

## 1. Vì sao URL trong DOM cần được xem là một ranh giới bảo mật?

**DOM (Document Object Model)** cho phép JavaScript tạo liên kết, thay đổi nơi điều hướng, tải ảnh, nhúng khung nội dung và gửi biểu mẫu. Nhiều thao tác dùng một chuỗi **URL** làm đầu vào. URL có vẻ chỉ là văn bản, nhưng sau khi được đặt vào một *URL sink*, trình duyệt có thể diễn giải nó thành **một hành động**: mở trang, gửi request, nạp script, tạo browsing context hoặc gọi một giao thức khác.

Ví dụ:

```js
const link = document.createElement("a");
link.textContent = "Mở tài liệu";
link.href = rawUrlFromApi;
document.body.append(link);
```

`textContent` bảo đảm nhãn liên kết là văn bản, nhưng **`href` vẫn có ý nghĩa điều hướng**. Gán chuỗi vào `href` không tự kiểm tra xem URL có được phép hay không. Trong ngữ cảnh phù hợp, một scheme nguy hiểm, một đích giả mạo hoặc một đường dẫn chuyển hướng có thể tạo rủi ro dù không có dấu `<script>` hay ký tự HTML đặc biệt.

Bài **“URL trong DOM”**, thuộc chương **JavaScript và DOM** của mô-đun **Injection Prevention**, tiếp nối nguyên tắc chung của SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: **dữ liệu không tin cậy không được tự quyết định cú pháp hoặc hành động có quyền lực ngoài hợp đồng**. Ở đây, sink không chỉ là HTML parser mà còn là **URL parser, navigation và resource loader của trình duyệt**.

### Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Nhận diện các thuộc tính/API DOM nhận URL và phân loại rủi ro theo hành vi thực tế.
2. Phân biệt **HTML encoding**, **URL encoding**, **URL validation** và **authorization**.
3. Tránh đưa URL từ nguồn ít tin cậy vào liên kết, navigation, iframe, form hoặc resource loader mà không có chính sách.
4. Xây URL nội bộ từ route + ID đã xác minh; dùng `encodeURIComponent` và `URLSearchParams` đúng vị trí.
5. Parse URL ngoài bằng `new URL()`, kiểm tra **scheme, origin, credentials, port và mục đích sử dụng** trước khi gán cho DOM.
6. Hiểu giới hạn của allowlist khi gặp redirect, dữ liệu đã lưu, URL tương đối, `blob:`, `data:`, `srcset`, CSP và Trusted Types.
7. Kiểm thử cả **DOM structure** lẫn **đích và hành vi điều hướng**, không chỉ kiểm tra chuỗi HTML.

## 2. Những URL sink thường gặp

Một **sink** là vị trí mà dữ liệu bắt đầu có ý nghĩa đối với parser hoặc hành vi của hệ thống. Với URL trong DOM, mỗi sink có **khả năng khác nhau**:

| Sink hoặc API | Hành vi chính | Chính sách cần áp dụng |
| --- | --- | --- |
| `a.href` / `area.href` | Tạo đích liên kết khi người dùng kích hoạt | Scheme/origin/route/đích bên ngoài và thuộc tính target |
| `window.location.href` / `assign()` / `replace()` | Điều hướng browsing context hiện tại | Chỉ route nội bộ hoặc allowlist đích điều hướng rõ ràng |
| `window.open(url)` | Mở browsing context mới | Validate URL; tránh quyền opener không cần thiết |
| `form.action` / `button.formAction` | Quyết định nơi gửi form | Thường cố định cùng origin và endpoint do ứng dụng kiểm soát |
| `iframe.src` | Nhúng tài liệu khác vào trang | Allowlist nguồn frame, quyền, sandbox, messaging |
| `iframe.srcdoc` | Chèn **tài liệu HTML**, không phải URL | Cần policy HTML riêng; không áp dụng “URL validation” như `src` |
| `img.src` / `video.poster` | Tải tài nguyên ảnh | Nguồn được phép, rò rỉ referrer/cookie, tracking |
| `script.src` | Nạp và thực thi JavaScript | Không cho client chọn script URL tùy ý; CSP + trusted deployment |
| `link.href` | Tải stylesheet, preload, icon... tùy `rel` | Khả năng phụ thuộc `rel`; nguồn phải được cho phép |
| `source.srcset` / `img.srcset` | Danh sách candidate URL theo cú pháp riêng | Kiểm tra từng candidate; đừng dùng policy cho một URL đơn |
| `object.data` / `embed.src` | Nhúng tài nguyên có ngữ nghĩa phức tạp | Hạn chế hoặc loại bỏ nếu không thiết yếu |
| CSS `url(...)` | URL trong CSS do browser parse | Đặt qua thiết kế/stylesheet được duyệt, không nối raw CSS |
| `fetch(url)` / `WebSocket(url)` | Giao tiếp mạng từ JavaScript | Policy riêng theo endpoint, CORS, credentials; không phải “HTML XSS sink” thuần túy |

Các sink trên **không tương đương nhau**: nguồn ảnh được phép không tự động là nguồn script được phép, còn URL dùng gửi biểu mẫu không thể sử dụng chung danh sách với link tài liệu.

### Định nghĩa nguồn không tin cậy

- Dữ liệu HTTP request, URL query/hash, response API, file upload.
- Nội dung lấy từ database, cache, queue, file cấu hình, dịch vụ đối tác.
- URL do user nhập để hiển thị trong profile, bình luận hay CMS.
- Nội dung được một plugin, template, markdown renderer hoặc LLM sinh ra.
- Chuỗi đã qua `decodeURIComponent`, `atob`, JSON parsing hay normalize: **giải mã không làm tăng độ tin cậy**.

## 3. Phân biệt bốn lớp phòng vệ không thể thay thế nhau

```mermaid
flowchart TD
    A["Raw input / API / DB"] --> B["Schema và mục đích nghiệp vụ"]
    B --> C["Parse URL / dựng route an toàn"]
    C --> D["Validate scheme, origin, path, credentials"]
    D --> E["Authorization cho tài nguyên/đích"]
    E --> F["Gán vào URL sink cụ thể"]
    F --> G["Browser load / navigate"]
    G --> H["Chính sách CSP, cookie, referrer, sandbox"]
```

**1. HTML encoding** xử lý dấu `<`, `&`, quote... khi chuỗi được dựng thành HTML source. Nó bảo vệ HTML parser khỏi hiểu sai ranh giới văn bản/attribute, **không quyết định URL nào là hợp lệ**.

**2. URL component encoding** như `encodeURIComponent` biểu diễn một **thành phần** URL (ID, query value) để không vô tình thêm dấu `/`, `?` hoặc `&` theo vai trò cấu trúc. Nó **không là bộ lọc chống mọi URL nguy hiểm**.

**3. URL validation** quyết định xem scheme, origin, host, port, path hoặc resource type có phù hợp chức năng đang thực hiện không. Đây là lớp cốt lõi khi caller có thể ảnh hưởng đích navigation/load.

**4. Authorization** quyết định ai được xem tài liệu, mở màn hình, tạo request hoặc dùng một endpoint. Một URL hợp lệ trỏ đến bản ghi của tenant khác vẫn có thể bị truy cập trái phép nếu backend không xác thực quyền.

Ví dụ **không đủ an toàn**:

```js
// DOM không parse HTML, nhưng href vẫn có thể trỏ đi nơi không được phép.
const a = document.createElement("a");
a.textContent = "Tài liệu";
a.href = untrustedUrl;
```

Do đó, **`textContent` an toàn cho nhãn liên kết không có nghĩa `href` an toàn cho đích liên kết**.

## 4. URL là cấu trúc, không chỉ là chuỗi bắt đầu bằng "https"

URL có thể chứa các thành phần:

```text
https://help.example.org:443/articles/42?lang=vi#intro
  ^       ^              ^      ^        ^       ^
scheme   hostname       port   path     query   fragment
```

Trong JavaScript, `new URL(raw)` giúp parse URL tuyệt đối, chuẩn hóa một số thành phần và cung cấp property như `protocol`, `hostname`, `port`, `origin`, `pathname`, `searchParams`, `hash`.

Nhưng parser **không tự bảo đảm an toàn**: URL parse hợp lệ không có nghĩa nó được ứng dụng cho phép.

### Những lỗi khi kiểm tra URL bằng chuỗi

| Kiểu kiểm tra sai | Vì sao dễ sai | Thay thế |
| --- | --- | --- |
| `raw.startsWith("https://trusted.example")` | Chuỗi có thể chứa hostname gần giống hoặc có hậu tố ngoài ý muốn | Parse URL và so sánh origin/hostname chính xác |
| `raw.includes("trusted.example")` | Domain có thể nằm trong path, query hoặc userinfo | Lấy `url.hostname` / `url.origin` từ parser |
| `raw.endsWith(".example.org")` không xét chuẩn hóa | Có thể cho phép subdomain ngoài dự kiến hoặc sai chính sách | Allowlist host/origin cụ thể; quy tắc subdomain phải xác minh rõ |
| `raw.startsWith("/")` để xác nhận nội bộ | `//other.example` là network-path reference, không phải đường dẫn nội bộ | Dựng route từ ID, hoặc parse rồi kiểm tra origin |
| Chỉ cấm `javascript:` bằng lowercase regex | Parser có quy tắc về case/whitespace/normalization | Parse URL và **allowlist scheme** hợp lệ |
| Chỉ tìm chuỗi `../` | Path còn có quy tắc percent-encoding, dot segments, backslash tùy parser | Thiết kế route server và mapping ID; không nhận raw path tùy ý |
| Chỉ kiểm tra domain ở link đầu tiên | Đích có thể redirect qua endpoint khác | Xem xét redirect chain và chính sách trên endpoint cuối |
| `encodeURI(rawUrl)` rồi cho là an toàn | Encoding không xác minh host/scheme | URL parser + allowlist, rồi encode thành phần khi cần |

Ví dụ kiểm tra hostname bằng `startsWith` không đảm bảo các domain gần giống được loại bỏ. Với tên miền Unicode/IDN và ký tự nhìn gần giống, cần chính sách quản trị domain được phép, không dựa vào việc người dùng “nhìn thấy có vẻ đúng”.

## 5. An toàn nhất cho URL nội bộ: tự dựng route từ ID

Nhiều tính năng không cần nhận một URL tự do. Ví dụ frontend có nút “Xem đơn hàng”; backend chỉ cần nhận **order ID**, rồi route được code kiểm soát.

### 5.1. Ví dụ TypeScript xây route có cấu trúc

```ts
export function orderDetailPath(rawOrderId: unknown): string {
  if (typeof rawOrderId !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(rawOrderId)) {
    throw new Error("INVALID_ORDER_ID");
  }

  // Đây là một path segment, không phải cả URL.
  const encodedId = encodeURIComponent(rawOrderId);
  return "/orders/" + encodedId;
}

export function setOrderLink(
  anchor: HTMLAnchorElement,
  orderId: unknown,
): void {
  anchor.textContent = "Xem đơn hàng";
  anchor.href = orderDetailPath(orderId);
}
```

Ưu điểm:

1. Client không được quyết định scheme, host hoặc router base.
2. Dấu `/`, `?`, `#` và chuỗi đặc biệt không thuộc schema ID; dữ liệu không thể biến thành path/query mới.
3. `encodeURIComponent` áp dụng **cho ID**, không cho cả URL.
4. `anchor.textContent` bảo vệ phần nhãn; `anchor.href` nhận route do ứng dụng dựng.
5. Backend **vẫn phải xác thực** user/tenant có quyền đọc `orderId`, kể cả khi route hợp lệ.

Regex trên là **hợp đồng ID minh họa**, không phải bộ lọc chung cho mọi URL. Nếu hệ thống cho ID Unicode hoặc có slash thuộc ID, cần xác định định dạng chuẩn/cách encode tương ứng; không tự nới regex mà thiếu xét cơ chế routing và decode của server.

### 5.2. Query parameter: dùng URLSearchParams

Một ô tìm kiếm cần đưa câu chữ của user vào query string. Đừng nối raw query text sau dấu `?` rồi mong ký tự `&`, `#` hay `=` giữ nguyên vai trò dữ liệu.

```ts
export function searchResultsUrl(
  rawQuery: unknown,
  rawPage: unknown,
): string {
  if (typeof rawQuery !== "string" ||
      rawQuery.length < 1 || rawQuery.length > 120) {
    throw new Error("INVALID_QUERY");
  }

  if (typeof rawPage !== "number" ||
      !Number.isInteger(rawPage) ||
      rawPage < 1 || rawPage > 100) {
    throw new Error("INVALID_PAGE");
  }

  const url = new URL("/search", window.location.origin);
  url.searchParams.set("q", rawQuery);
  url.searchParams.set("page", String(rawPage));

  // Chỉ dùng path + query vì route này là nội bộ.
  return url.pathname + url.search;
}
```

**Quan trọng:** `URLSearchParams` bảo đảm **phân tách query key/value** nhưng không tự chặn SQL injection, XSS hoặc logic injection phía server. Backend phải coi `q` là dữ liệu không tin cậy và tiếp tục dùng parameterized query, output encoding và authorization tùy sink tiếp theo.

### 5.3. Không dùng raw "next" / "returnTo" để điều hướng

Một endpoint đăng nhập đôi khi nhận tham số `next` để trở lại màn hình trước. Mẫu rủi ro:

```js
// KHÔNG AN TOÀN nếu next đến từ URL query hoặc localStorage.
window.location.assign(next);
```

Nếu chỉ có vài trang hợp lệ, tốt nhất map `nextKey` sang route đã duyệt:

```ts
const ROUTE_BY_NEXT_KEY = {
  home: "/home",
  orders: "/orders",
  settings: "/account/settings",
} as const;

export function afterLoginPath(rawKey: unknown): string {
  if (typeof rawKey !== "string" ||
      !Object.hasOwn(ROUTE_BY_NEXT_KEY, rawKey)) {
    return "/home";
  }
  return ROUTE_BY_NEXT_KEY[rawKey as keyof typeof ROUTE_BY_NEXT_KEY];
}
```

Sau đó gọi `location.assign(afterLoginPath(...))`. Không cho một field kiểu `next` trở thành URL tùy ý chỉ để “trải nghiệm người dùng thuận tiện”.

## 6. Khi cần link ngoài: parse URL và allowlist chính xác

Có trường hợp ứng dụng cần dẫn đến trang tài liệu bên ngoài. Khi đó backend/frontend phải xác định rõ **những origin được phép**.

Ví dụ chỉ cho link HTTPS đến hai origin tài liệu do tổ chức quản lý:

```ts
const HELP_ORIGINS = new Set([
  "https://help.example.org",
  "https://docs.example.org",
]);

export function validatedHelpUrl(raw: unknown): string {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048 ||
      raw !== raw.trim()) {
    throw new Error("INVALID_URL");
  }

  let url: URL;
  try {
    // Không truyền base: chỉ nhận absolute URL đúng mục đích.
    url = new URL(raw);
  } catch {
    throw new Error("INVALID_URL");
  }

  if (url.protocol !== "https:" ||
      !HELP_ORIGINS.has(url.origin) ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }

  return url.href;
}
```

Giải thích:

- `new URL(raw)` parse theo WHATWG URL API; khi không có `base`, chuỗi tương đối không có scheme đầy đủ sẽ bị từ chối trong trường hợp thông thường.
- `url.protocol === "https:"` chỉ chấp nhận HTTPS.
- `url.origin` chứa scheme, hostname và port có ý nghĩa, phù hợp khi chỉ chấp nhận các origin chính xác. Domain `evil.example.org` hoặc hostname nhìn gần giống không lọt vào danh sách.
- `url.username` và `url.password` ngăn userinfo trong URL vì policy không cần credentials ở phần authority.
- `url.href` là serialization của URL đã parse; có thể khác hình thức chuỗi đầu vào do chuẩn hóa.
- `raw !== raw.trim()` từ chối whitespace ở biên thay vì để parser tự xử lý ngầm. Đây là lựa chọn hợp đồng, không phải lớp bảo mật duy nhất.

Đây là **minh họa allowlist cho link ngoài**, không phải URL validation chung cho mọi hệ thống. Sản phẩm có thể cần ràng buộc thêm path, query key, fragment, hostname của môi trường staging, giới hạn độ dài, referrer và chính sách redirect.

### 6.1. Gán URL đã validate vào thẻ liên kết

```ts
export function makeHelpLink(
  rawDestination: unknown,
): HTMLAnchorElement {
  const safeUrl = validatedHelpUrl(rawDestination);

  const anchor = document.createElement("a");
  anchor.textContent = "Trung tâm trợ giúp";
  anchor.href = safeUrl;
  anchor.target = "_blank";
  anchor.rel = "noopener noreferrer";
  anchor.referrerPolicy = "no-referrer";

  return anchor;
}
```

`noopener` tránh để tab mới có thể sử dụng `window.opener` để điều khiển tab gốc trong trường hợp liên kết ngoài. Các trình duyệt hiện đại có thể mặc định hành vi tương đương cho `target="_blank"`, nhưng khai báo rõ giúp thể hiện chính sách và hỗ trợ tương thích. `noreferrer` và `referrerPolicy` giảm việc gửi thông tin Referrer trong trường hợp không cần; chúng không thay thế việc loại secret khỏi URL.

Nếu chỉ mở trong cùng tab, có thể không cần `target="_blank"`. Không dùng `rel` như một cơ chế xác minh nguồn URL: URL phải được validate trước.

## 7. Gán property không phải là sanitization

Ví dụ:

```js
const anchor = document.createElement("a");

// Nhãn đã an toàn dưới dạng text:
anchor.textContent = "Trang ngoài";

// Nhưng lệnh này không kiểm tra scheme/host:
anchor.href = valueFromApi;
```

Các phương thức sau đều **không tự biến một URL ít tin cậy thành đích được phép**:

- `anchor.setAttribute("href", raw)`
- `anchor.href = raw`
- `location.assign(raw)`, `location.replace(raw)`
- `window.open(raw, "_blank")`
- `iframe.setAttribute("src", raw)`
- `form.action = raw`

Sử dụng DOM property thay vì nối `innerHTML` **giảm rủi ro phá HTML markup**, nhưng giá trị được browser hoặc chương trình đích diễn giải **như URL**. Đây là lý do phải xem toàn bộ data flow, không chỉ kiểm tra có dùng `innerHTML` hay không.

### 7.1. URL property có thể trả về dạng đã resolve

Với một thẻ:

```html
<a id="docs" href="/docs/start">Tài liệu</a>
```

Đọc `anchor.getAttribute("href")` thường cho giá trị attribute gốc (`"/docs/start"`), còn `anchor.href` thường trả **absolute URL đã được browser resolve** theo base URL của tài liệu.

Điều này quan trọng khi test:

- So sánh tên route bằng `pathname` nếu policy là route.
- So sánh `origin` nếu policy là destination origin.
- Không giả định `getAttribute` và `href` luôn trả cùng chuỗi.
- `<base href="...">` có thể ảnh hưởng cách URL tương đối được resolve; không để user điều khiển base URL. Có thể dùng CSP `base-uri` để giới hạn thêm.

## 8. Scheme: vì sao không chỉ chặn một vài chuỗi?

Các scheme phổ biến không có cùng quyền/ngữ nghĩa:

| Scheme | Lưu ý |
| --- | --- |
| `https:` | Có thể phù hợp cho website/link; **vẫn phải xét origin/path/redirect**. |
| `http:` | Có thể làm mất bảo vệ truyền tải; ưu tiên HTTPS và policy phù hợp mixed content. |
| `javascript:` | Trong những ngữ cảnh navigation nhất định, có thể khiến trình duyệt diễn giải nội dung như JavaScript; không cho dữ liệu ngoài chọn scheme này. |
| `data:` | Có thể biểu diễn nội dung trực tiếp dưới dạng URL; mức hỗ trợ, origin và hạn chế navigation phụ thuộc browser/ngữ cảnh. Không mặc định cho phép. |
| `blob:` | Tham chiếu nội dung gắn với object URL; có lifecycle và phạm vi quyền riêng. Chỉ dùng khi feature yêu cầu. |
| `file:` | Không phù hợp với link web thông thường; quyền truy cập/behavior khác theo browser. |
| `mailto:`, `tel:` | Gọi ứng dụng ngoài hoặc handler; chỉ cho phép khi nghiệp vụ thật sự cần, với validation riêng. |
| Scheme tùy biến khác | Có thể kích hoạt protocol handler đã đăng ký; cần quyết định chính sách theo feature. |

**Ưu tiên allowlist scheme** theo mục đích, ví dụ chỉ `https:` cho link tài liệu bên ngoài. Không tạo một blacklist “mọi scheme trừ javascript” rồi nghĩ rằng mọi scheme khác đều phù hợp.

Một giá trị `"javascript:..."` dù **được HTML attribute-escape** vẫn không nên xuất hiện ở `href`. Lớp HTML encoding xử lý quote/markup, **không loại bỏ ý nghĩa của URL scheme**.

### 8.1. Không tự viết URL parser bằng regex

URL parser xử lý case, port, percent-encoding, dot segments, path resolution và một số cú pháp đặc thù của scheme. Một regex tự chế như `/^https?:\/\/.+/` có thể kiểm tra được phần đầu, nhưng không xác minh origin, credentials, redirect hoặc resource semantics.

Dùng `new URL(raw)` trước, sau đó áp chính sách trên các field đã parse. Không tự động tin mọi input parse thành công: URL hợp lệ cú pháp có thể là đích giả mạo.

## 9. Các sink nhạy cảm: iframe, script, form và resource load

### 9.1. iframe.src và iframe.srcdoc

`iframe.src` nạp một tài liệu trong browsing context lồng. Nếu khách hàng có quyền chọn đích iframe, trang có thể hiển thị nội dung giả mạo, thu thập thông tin người dùng, truyền thông điệp hoặc tương tác với các quyền browser được cấp.

Hướng thiết kế:

- Chỉ chọn những **origin iframe đã được phê duyệt**, có chính sách `frame-src` phù hợp.
- Dùng thuộc tính `sandbox` với quyền tối thiểu phù hợp feature; kiểm tra cẩn thận các token `allow-*`, không nới quyền máy móc.
- Dùng `postMessage` với `targetOrigin` cụ thể; ở phía nhận kiểm tra `event.origin` (và `event.source` khi phù hợp), không mặc định tin mọi message.
- Không truyền dữ liệu nhạy cảm qua query URL nếu không cần; URL có thể xuất hiện trong history, analytics hoặc log.

`iframe.srcdoc` **không phải URL**: nó nhận một chuỗi **HTML document source**, nên không dùng `validatedHelpUrl` làm phòng vệ. Nếu cần hiển thị HTML do user nhập, phải có policy HTML/sanitizer và isolation riêng. Đừng nhầm `srcdoc` với `src`.

### 9.2. script.src

Nạp JavaScript từ một URL là hành vi có quyền lớn trong trang. Một script được nạp có thể thực thi dưới ngữ cảnh của tài liệu nhúng nó, nên **không cho raw URL từ request quyết định `script.src`**.

```js
// Tốt hơn: script name chọn từ registry do ứng dụng kiểm soát.
const SCRIPT_BY_FEATURE = {
  chart: "/assets/chart.bundle.js",
  editor: "/assets/editor.bundle.js",
};

function loadFeatureScript(feature) {
  if (!Object.hasOwn(SCRIPT_BY_FEATURE, feature)) {
    throw new Error("UNKNOWN_FEATURE");
  }

  const script = document.createElement("script");
  script.src = SCRIPT_BY_FEATURE[feature];
  document.head.append(script);
}
```

Đây chỉ minh họa việc kiểm soát **URL source**. Trong triển khai thật cần thêm policy tải script, CSP, quản lý dependency, hạn chế nơi upload asset, kiểm tra quyền bật feature và cách tránh lặp script.

### 9.3. form.action

`form.action` quyết định đích gửi dữ liệu khi form được submit. Một form có thể chứa thông tin nhạy cảm. Không cho dữ liệu ngoài thay đổi `action` chỉ vì đây là “URL bình thường”.

```js
// Đích do code quy định; không sử dụng raw formTarget từ client.
const form = document.getElementById("profile-form");
form.method = "post";
form.action = "/account/profile";
```

Đối với hành động thay đổi trạng thái, backend cần xác thực người dùng, phân quyền, và biện pháp chống CSRF khi phù hợp. **URL allowlist không thay thế CSRF protection**.

### 9.4. img.src, srcset và các nguồn tải khác

`img.src` có thể kích hoạt request tới URL ngoài. Mặc dù URL ảnh không tương đương script execution ở mọi trường hợp, nó vẫn có thể làm lộ thông tin về thời điểm xem, địa chỉ mạng, referrer hoặc cookie gửi theo chính sách trình duyệt.

`srcset` có cú pháp chứa **nhiều URL candidate** kèm descriptor kích thước/mật độ. Không lấy toàn bộ chuỗi `srcset` không tin cậy rồi coi đó là một URL đơn. Hãy xây từng candidate từ các URL đã duyệt hoặc dùng bộ parser/serializer phù hợp cho feature.

Tương tự, `link.href`, `video.poster`, `object.data` và các CSS resource URLs cần policy theo **loại tài nguyên** và khả năng browser tương ứng. Thư viện chuyển Markdown thành HTML cũng phải có chính sách link/image URL, không chỉ lọc tag.

## 10. Chuyển hướng và URL tương đối: những đường đi dễ bỏ sót

### 10.1. Network-path reference không phải route nội bộ

URL bắt đầu bằng `//` có thể được browser hiểu là **URL tham chiếu dùng scheme hiện tại nhưng hostname mới**, không phải path bắt đầu bằng hai dấu slash theo ý định route.

```js
// KHÔNG ĐỦ: chuỗi bắt đầu "/" có thể là network-path URL.
function unsafeInternalOnly(value) {
  return typeof value === "string" && value.startsWith("/");
}
```

Nếu phải chấp nhận một đường dẫn tương đối do user gửi, hãy parse với base đã tin cậy và kiểm tra **origin**; tốt hơn là dùng mapping route/ID cố định.

```ts
export function sameOriginUrl(raw: unknown): string {
  if (typeof raw !== "string" || raw.length > 1024) {
    throw new Error("INVALID_PATH");
  }

  let url: URL;
  try {
    url = new URL(raw, window.location.origin);
  } catch {
    throw new Error("INVALID_PATH");
  }

  if (url.origin !== window.location.origin ||
      url.protocol !== "https:") {
    throw new Error("CROSS_ORIGIN_DESTINATION");
  }

  return url.pathname + url.search + url.hash;
}
```

**Giới hạn của helper trên:** nó kiểm tra *origin* sau khi resolve, **không giới hạn route/path**. Nó cũng giả định ứng dụng chạy ở HTTPS; nếu dùng localhost HTTP cho development, cần cấu hình origin hợp lệ theo môi trường. Đặc biệt, một path cùng origin có thể là **endpoint redirect** hoặc endpoint với quyền khác. Với tính năng đăng nhập `next`, mapping route cố định vẫn tốt hơn.

### 10.2. Redirect đến đích khác

Giả sử URL ban đầu thuộc một origin được phép nhưng endpoint đó trả HTTP redirect sang domain khác. Kiểm tra URL **ban đầu** không bảo đảm **đích cuối** vẫn thuộc policy. Đây có thể là **open redirect** trong ứng dụng hoặc một đích được phép nhưng không còn được kiểm soát.

- Với **click/navigation** của browser, frontend thường không có khả năng kiểm soát toàn bộ redirect chain trước khi người dùng rời trang. Hãy chỉ allowlist các nguồn/route đáng tin; tránh link tới redirect endpoint nhận raw `url` từ client.
- Với **server-side fetch**, backend phải có chính sách redirect riêng và kiểm tra lại URL sau mỗi bước redirect, cùng kiểm soát DNS/IP/network để tránh SSRF. Kiểm tra DOM phía client không bảo vệ server fetch.
- Với endpoint `/redirect?next=...` do tổ chức vận hành, bản thân backend phải validate đích và quyền. Không thể sửa open redirect chỉ bằng việc client kiểm tra origin của `/redirect`.

### 10.3. Double decoding và canonicalization

Một giá trị có thể đã qua các lớp URL decoding, router, JSON parsing hoặc server normalization. Đừng áp một lần kiểm tra chuỗi trước khi decode rồi dùng **một biểu diễn khác** tại sink.

Nên giữ quy trình nhất quán:

1. Nhận và kiểm tra kiểu/kích thước.
2. Parse/chuẩn hóa **theo parser của hệ thống đích**, tránh tự decode lặp vô tội vạ.
3. Validate scheme, origin, route hoặc resource ID trên biểu diễn sẽ được sử dụng.
4. Truyền giá trị đã validate vào đúng sink.
5. Không biến nó thành một source/URL khác ở bước sau mà không validate lại.

## 11. Blob URL, data URL và tài nguyên tạm

### 11.1. Object URL do ứng dụng tự tạo

Một chức năng preview file local có thể dùng `URL.createObjectURL`:

```ts
export function previewSelectedImage(
  file: File,
  image: HTMLImageElement,
): () => void {
  const allowedTypes = new Set(["image/png", "image/jpeg"]);
  if (!allowedTypes.has(file.type) || file.size > 5_000_000) {
    throw new Error("INVALID_IMAGE");
  }

  const objectUrl = URL.createObjectURL(file);
  image.src = objectUrl;

  // Gọi khi không còn cần preview; đừng revoke quá sớm.
  return () => {
    image.removeAttribute("src");
    URL.revokeObjectURL(objectUrl);
  };
}
```

Đây là ví dụ về **object URL do ứng dụng tạo** cho một ảnh preview. MIME từ `file.type` có thể do client cung cấp và không chứng minh nội dung file an toàn; cần kiểm tra file thật ở server nếu upload/xử lý. Giới hạn kích thước, lifecycle và dọn object URL giúp giảm rò rỉ tài nguyên.

`blob:` không nên được thêm tùy tiện vào allowlist cho **mọi** URL từ user. Chỉ bật scheme đó cho sink/feature có lifecycle và nguồn tạo URL được kiểm soát.

### 11.2. Data URL

`data:` có thể mang nội dung được nhúng trực tiếp vào URL. Một số tính năng dùng data URL cho ảnh nhỏ, nhưng quyền, loại MIME, origin và cách browser chấp nhận navigation khác theo ngữ cảnh.

Nếu sản phẩm không cần data URL, **không cho phép**. Nếu cần, hãy giới hạn đúng sink (ví dụ chỉ ảnh đã được xử lý), MIME type, kích thước và policy của browser. Đừng cho `data:` thành đích điều hướng tùy ý chỉ vì đã dùng `new URL()`.

## 12. URL trong HTML/template, Markdown và DOM: cùng chính sách, sink khác nhau

Đường đi của một giá trị có thể thay đổi:

```text
API trả đường dẫn/link
    → JSON response
    → Client state
    → Template/Markdown renderer
    → DOM attribute href/src
    → Browser navigation/load
```

Tại mỗi bước:

- **JSON serialization** giữ cấu trúc dữ liệu JSON, không kiểm soát scheme của URL.
- **HTML attribute encoding** giữ giá trị trong một thuộc tính khi dựng HTML source, không kiểm tra đích.
- **Markdown link renderer** có thể tạo `<a href>` hoặc `<img src>`; phải dùng renderer có chính sách URL an toàn và kiểm tra lại sau mọi custom transform.
- **DOM property setter** tránh ghép HTML source nhưng không thay thế URL allowlist.
- **Browser CSP** có thể hạn chế một số loại load/submit; không xác minh quyền nghiệp vụ.
- **Backend authorization** phải kiểm tra quyền truy cập tài nguyên, kể cả URL do frontend tự dựng có vẻ hợp lệ.

### Khi xuất HTML từ template

```html
<!-- Nội dung do template trusted dựng, link đã validate trên server -->
<a href="URL_DA_VALIDATE_VA_HTML_ATTRIBUTE_ENCODE">
  Tài liệu
</a>
```

Nếu URL đã validate trước khi render nhưng template nối raw string vào HTML source, vẫn có rủi ro phá quoted attribute. **URL validation và HTML attribute encoding là hai bước riêng**.

Đối với rich HTML do người dùng viết, parser/sanitizer phải kiểm soát cả tag/attribute **và URL schemes**; không chỉ xóa các thẻ `<script>`. Nếu chỉ cần text, ưu tiên `textContent` thay vì `innerHTML`.

## 13. Phòng vệ chiều sâu: CSP, Trusted Types, referrer và quyền

### 13.1. Content Security Policy

CSP có các directive liên quan đến nguồn tài nguyên và hành vi khác nhau, ví dụ:

| Directive CSP | Mục đích liên quan |
| --- | --- |
| `script-src` | Hạn chế nguồn JavaScript/script execution |
| `img-src` | Hạn chế nguồn ảnh |
| `frame-src` | Hạn chế tài liệu được nhúng trong frame |
| `connect-src` | Hạn chế một số kết nối JS như `fetch`/WebSocket |
| `form-action` | Hạn chế destination khi gửi form |
| `base-uri` | Hạn chế nguồn `<base href>` để giảm lạm dụng URL resolution |
| `object-src 'none'` | Ngăn tải plugin/object khi không cần |

CSP là **phòng vệ chiều sâu**, không phải thay thế cho URL allowlist và authorization. Cấu hình sai hoặc thiếu directive có thể để lọt một loại tài nguyên; khả năng điều hướng top-level không nên mặc định được CSP chặn trong mọi browser. Không dựa vào các directive navigation chưa có hỗ trợ đồng nhất để cho raw URL từ caller.

### 13.2. Trusted Types và ranh giới thực tế

Trusted Types có thể giúp kiểm soát một số sink DOM XSS như HTML/script injection trên trình duyệt hỗ trợ. Tuy nhiên, **không xem Trusted Types là validator phổ quát cho `href` hoặc mọi URL-bearing DOM property**. Một URL được gán vào link vẫn phải được kiểm tra scheme/origin/route theo chính sách feature.

### 13.3. URL chứa secret và chính sách referrer

Không gắn access token, session ID, PII hoặc secret dài hạn vào query string nếu có thể tránh: URL có thể xuất hiện trong browser history, log, analytics, screenshot, clipboard hoặc Referrer tùy ngữ cảnh.

- Với liên kết ngoài, dùng `rel="noopener noreferrer"` hoặc `referrerPolicy` phù hợp để giảm thông tin bị chuyển sang đích.
- Dùng cookie/session hoặc cơ chế authorization riêng thay vì coi một URL “đã validate” là bằng chứng người xem có quyền.
- Một endpoint redirect có thể chuyển tiếp token/query nếu được lập trình không cẩn thận; phải kiểm soát cả phía server.
- CORS là chính sách đọc response giữa origins trong browser, **không phải** bộ lọc mọi request và không thay thế CSRF/authorization hoặc chính sách URL đích.

## 14. Ma trận kiểm thử URL trong DOM

Nên chạy với dữ liệu giả trên môi trường development/test và giám sát network/navigation. Không kiểm thử với site hoặc tài nguyên mà mình không được phép.

| Trường hợp | Input/tình huống | Kỳ vọng |
| --- | --- | --- |
| URL tài liệu hợp lệ | `https://help.example.org/articles/start` | Cho phép; link hiển thị đúng đích |
| URL HTTPS khác origin | `https://untrusted.example.net/page` | Từ chối ở helper external help |
| Subdomain nhìn giống | `https://help.example.org.evil.test/page` | Không qua so sánh origin chính xác |
| Domain nằm trong path | `https://other.test/help.example.org` | Không qua allowlist |
| Userinfo | URL có `username@help.example.org` | Từ chối khi policy không cho userinfo |
| Scheme hỗn hợp | `JaVaScRiPt:...` | Bị allowlist chỉ HTTPS chặn sau parse |
| `data:` hoặc `blob:` ngoài feature | URL dạng data/blob | Không gán vào link/navigation tùy ý |
| Protocol-relative | `//other.example.test/path` | Không được coi là route nội bộ |
| Route ID chứa slash | `orderId=../private` | Bị ID schema từ chối |
| Route ID hợp lệ | `orderId=ord_123` | Tạo `/orders/ord_123`; backend còn kiểm tra quyền |
| Search chứa dấu `&` và `#` | Câu tìm kiếm có ký tự đặc biệt | `URLSearchParams` giữ thành một query value |
| Absolute URL trong route-only API | `https://...` | Bị map route/ID từ chối, hoặc same-origin parser từ chối nếu ngoài origin |
| URL quá dài | String vượt size limit | Từ chối trước khi parse/gán DOM |
| URL có whitespace đầu/cuối | Có dấu cách hoặc dòng mới ở biên | Bị schema từ chối theo ví dụ external |
| Giá trị không phải string | Object/array/null | Bị từ chối; không tự gọi `toString()` |
| Link text giống HTML | `<b>Click</b>` làm nhãn | `textContent` tạo text, không có thẻ mới |
| URL trong `href` đã HTML-encode | Scheme không được phép | Vẫn bị URL policy từ chối |
| `form.action` từ client | URL ngoài policy | Không thay đổi action cố định |
| `script.src` từ client | URL tới script ngoài registry | Bị từ chối/không có API raw |
| `iframe.src` đến origin lạ | Domain ngoài allowlist | Không load frame, có policy frame/sandbox |
| iframe message | `postMessage` từ origin khác | Listener từ chối khi origin không khớp |
| `srcset` nhiều candidate | Một candidate không được phép | Toàn bộ danh sách không được chấp nhận |
| Redirect trên origin được phép | Endpoint redirect ra ngoài | Phải nhận biết rủi ro; không xem check URL đầu là đủ |
| Server fetch đi qua redirect | 3xx đến host/IP bị cấm | Backend phải validate từng hop và network policy |
| Open redirect cùng origin | `/redirect?next=...` | Server chặn đích ngoài policy |
| Link mở tab mới | `target="_blank"` | Có `noopener`/`noreferrer` theo chính sách |
| Dữ liệu đã lưu trong DB | URL từ bình luận cũ | Validate lại khi render, không mặc định trusted |
| Markdown link/image | Content từ user | Sanitizer/renderer lọc URL theo sink |
| CSP | Resource URL ngoài `script-src`/`img-src` | Policy chặn theo cấu hình; không thay logic allowlist |
| Object URL preview | Chọn ảnh hợp lệ | Có giới hạn MIME/size và `revokeObjectURL` khi xong |
| Nhiều URL tạo từ user | Request hàng loạt | Có quota/rate limit, không tạo network flood |

### 14.1. Unit test cho helper URL

Ví dụ minh họa với Vitest; helper `validatedHelpUrl` và `orderDetailPath` được định nghĩa ở các mục trên. Trong dự án thực tế, import chúng từ module tương ứng.

```ts
import { describe, expect, it } from "vitest";

describe("DOM URL policies", () => {
  it("chỉ nhận external origin đã duyệt", () => {
    expect(
      validatedHelpUrl("https://help.example.org/articles/start")
    ).toBe("https://help.example.org/articles/start");

    expect(() => validatedHelpUrl(
      "https://help.example.org.evil.test/"
    )).toThrow("URL_NOT_ALLOWED");
  });

  it("không nhận scheme không được phép", () => {
    expect(() => validatedHelpUrl(
      "javascript:someAction()"
    )).toThrow("URL_NOT_ALLOWED");
  });

  it("giữ cấu trúc route nội bộ", () => {
    expect(orderDetailPath("ord_123")).toBe("/orders/ord_123");
    expect(() => orderDetailPath("../private"))
      .toThrow("INVALID_ORDER_ID");
  });
});
```

Đây là test policy logic, **không thay thế browser integration test**. Để kiểm tra DOM/browser, cần xác nhận giá trị `a.href` đã resolve, click/navigation thực tế, target/rel và network request khi có redirect.

### 14.2. Kiểm thử DOM và network

Một integration test hữu ích nên quan sát:

1. Không có element/attribute bị tạo do dữ liệu nhãn liên kết vì dùng `textContent`.
2. Link được gán đúng `href` đã validate, không bị viết lại bởi custom renderer/Markdown plugin ở bước sau.
3. Navigation không đi đến origin ngoài allowlist từ các luồng nhạy cảm.
4. Không có request bất ngờ khi gán `img.src`/`iframe.src`/`script.src` từ dữ liệu test.
5. Redirect và `<base href>` không thay đổi ranh giới định tuyến ngoài thiết kế.
6. Backend từ chối truy cập tài nguyên trái tenant, bất kể URL nội bộ đúng cú pháp.
7. CSP/referrer/sandbox policies được áp dụng trên trình duyệt thực tế đang hỗ trợ.

## 15. Những hiểu lầm thường gặp

- **“`textContent` an toàn thì `href` cũng an toàn.”** Text và URL có ngữ nghĩa khác nhau.
- **“`setAttribute`/gán property không thể gây injection.”** Không parse raw HTML nhưng browser vẫn parse/điều hướng URL.
- **“HTML-escape dấu quote sẽ chặn mọi URL nguy hiểm.”** HTML parser và URL parser là hai lớp khác nhau.
- **“`encodeURIComponent` dùng cho mọi URL.”** Nó dùng cho **thành phần**, không xác minh scheme/host của một URL hoàn chỉnh.
- **“Bắt đầu bằng `https://` thì được phép.”** Scheme HTTPS không tự xác minh origin hoặc hành vi redirect.
- **“Bắt đầu bằng dấu slash là route nội bộ.”** `//host` có thể được hiểu là network-path URL.
- **“`new URL()` là sanitizer.”** Nó parse/serialize; **policy** mới quyết định URL có được phép.
- **“Cùng origin nghĩa là mọi route đều an toàn.”** Một route có thể redirect, tiết lộ thông tin hoặc có quyền khác.
- **“Cho ảnh từ domain lạ cũng giống cho script từ domain lạ.”** Khả năng và rủi ro khác nhau; dùng policy theo sink.
- **“`iframe.srcdoc` có thể kiểm tra như URL.”** `srcdoc` chứa HTML source, cần xử lý HTML và quyền iframe riêng.
- **“Đã validate trước khi lưu DB thì không cần kiểm tra khi hiển thị.”** Ngữ cảnh/sink và policy có thể thay đổi; dữ liệu vẫn ít tin cậy.
- **“CSP hoặc Trusted Types thay thế URL validation.”** Đây là phòng vệ chiều sâu, không phải chính sách URL nghiệp vụ.
- **“CORS chặn mọi request ra domain lạ.”** CORS chủ yếu kiểm soát đọc response cross-origin theo browser, không phải quyền điều hướng.
- **“Có `noopener` là có thể mở mọi link.”** `noopener` giảm quan hệ tab, không chặn URL nguy hiểm hoặc lừa đảo.
- **“URL được browser parse đúng thì không còn rủi ro.”** Còn quyền tài nguyên, redirect, leak thông tin, tracking và side effect.

## 16. Checklist code review: URL trong DOM

1. Dữ liệu từ request/DB/API/Markdown/LLM có đi vào `href`, `src`, `action`, `location`, `window.open`, `srcset` hoặc resource loader không?
2. Với route nội bộ, có thể thay URL raw bằng enum/route map hoặc ID đã validate không?
3. Với query/path segment, có dùng `URLSearchParams` và `encodeURIComponent` đúng **thành phần** thay vì nối query raw không?
4. Với URL ngoài, có parse `new URL()` và so sánh **scheme, exact origin/hostname, port, credentials** với allowlist theo chức năng không?
5. Có kiểm tra từng sink riêng: link, ảnh, script, iframe, form, CSS, Markdown renderer và `srcset` không?
6. Có tránh dùng `startsWith`/`includes` string matching như biện pháp chứng minh domain trusted không?
7. Có chặn hoặc có policy rõ cho `javascript:`, `data:`, `blob:`, `file:` và custom schemes không?
8. Có tránh cho client thay tên route, `next`/`returnTo` raw hoặc `<base href>`, và có kiểm soát redirect chain không?
9. Link dùng `target="_blank"` có giảm quyền `opener` và referrer theo chính sách không?
10. `iframe.src` có allowlist origin và sandbox; `postMessage` có kiểm tra origin/source; `srcdoc` có xử lý HTML riêng không?
11. `script.src`, `form.action` và các URL có tác động lớn có được giữ trong registry/endpoint do ứng dụng kiểm soát không?
12. Có kiểm tra quyền user/role/tenant ở backend cho mọi tài nguyên mà URL trỏ tới không?
13. Có loại secret khỏi URL, giới hạn thông tin Referrer và giảm tải request tài nguyên ngoài không cần thiết không?
14. CSP (`script-src`, `img-src`, `frame-src`, `connect-src`, `form-action`, `base-uri`) có được cấu hình/kiểm thử, không bị hiểu nhầm là thay URL policy không?
15. Code có kiểm thử edge cases về scheme, URL tương đối, host gần giống, userinfo, redirect, DOM serialization, data source second-order và browser behavior không?
16. Khi dùng `blob:` hoặc HTML/Markdown do người dùng cung cấp, lifecycle, sanitizer và isolation có chính sách riêng không?

**Nguyên tắc cốt lõi:** **URL trong DOM là dữ liệu có thể kích hoạt hành vi, không chỉ là chuỗi để hiển thị**. Giữ quyền quyết định scheme/origin/route trong code ứng dụng, dựng đường dẫn nội bộ từ ID và query có cấu trúc, parse/validate link ngoài bằng URL API, kiểm soát từng sink cùng redirect và phân quyền. Kết hợp safe DOM APIs, CSP, referrer policy, sandbox và kiểm thử browser để không biến dữ liệu ít tin cậy thành điều hướng hoặc tải tài nguyên ngoài chủ đích.
