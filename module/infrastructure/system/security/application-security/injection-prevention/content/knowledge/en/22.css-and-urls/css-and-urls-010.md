# Link target policy: kiểm soát liên kết sẽ mở đi đâu, bằng cách nào và với quyền gì

## 1. Khái niệm và mục tiêu của link target policy

**Link target policy** là tập quy tắc ứng dụng dùng để quyết định **một liên kết được điều hướng tới địa chỉ nào**, **mở trong browsing context nào** (tab hiện tại, tab mới hoặc một frame), **có giữ quan hệ với trang mở liên kết không**, và **thông tin nào được chia sẻ trong quá trình điều hướng**. Chính sách thường liên quan đến `href`, `target`, `rel`, `referrerpolicy`, `window.open`, route nội bộ và các đường redirect.

Trong chương **CSS và URL** của module *Injection Prevention*, mục tiêu không phải cấm người dùng dùng liên kết. Mục tiêu là ngăn **dữ liệu không tin cậy trở thành chỉ thị điều hướng hoặc hành vi của browser** vượt quá quyền mà chức năng được thiết kế cho phép.

Xét một ứng dụng hiển thị link trong bình luận. Có nhiều câu hỏi độc lập:

1. URL đó có thuộc **scheme, host, port và loại tài nguyên** được cho phép hay không?
2. Người dùng có được phép đưa ra **liên kết ngoài**, hay chỉ được chọn một đường dẫn nội bộ?
3. Link sẽ mở trong tab hiện tại (`_self`), tab mới (`_blank`), trang cha (`_parent`), trang trên cùng (`_top`) hay một browsing context có tên?
4. Nếu mở tab mới, tab đích có thể tác động ngược lại trang nguồn thông qua `window.opener` không?
5. Header `Referer` có nên tiết lộ đường dẫn hoặc metadata của trang nguồn không?
6. Browser sẽ xử lý URL theo ý nghĩa **navigation**, **download**, **form submission** hay **script/HTML resource**?

Chỉ kiểm tra `target="_blank"` **không đủ**. Ngược lại, chỉ kiểm tra URL bắt đầu bằng `https://` cũng không xác định trang có thể mở tab khác, giữ `opener`, rò rỉ referrer hoặc chuyển hướng sang một đích ngoài chính sách.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **destination policy** (địa chỉ đích) với **browsing-context policy** (`target`), `rel` và chính sách referrer.
- Giải thích rủi ro **reverse tabnabbing**, open redirect, URL-scheme injection, phishing và điều hướng ngoài ý định.
- Dùng `URL` parser và allowlist rõ ràng thay cho kiểm tra chuỗi bằng `startsWith` hoặc `includes`.
- Thiết kế component liên kết và redirect handler an toàn cho các loại link nội bộ, link tài liệu, link ngoài và nội dung rich text.
- Hiểu giới hạn của CSP, iframe sandbox, `noopener` và sanitization HTML.
- Viết unit/integration tests cho các URL khó, hành vi `target`, `rel`, `referrerpolicy` và các luồng từ dữ liệu lưu trữ.

## 2. Link là một trust boundary, không chỉ là một đoạn văn bản

Một chuỗi trong comment như `"https://docs.example.org/help"` chỉ là **dữ liệu** cho đến khi ứng dụng đặt nó vào một liên kết có thể click hoặc điều hướng:

```html
<a href="https://docs.example.org/help">Tài liệu</a>
```

Kể từ lúc đó, browser có thể **thực hiện một hành động** dựa trên giá trị `href`. Nếu input được đưa thẳng vào HTML source:

```js
// KHÔNG AN TOÀN: dữ liệu chưa tin cậy được ghép vào cú pháp HTML.
container.innerHTML =
  '<a href="' + userProvidedUrl + '" target="_blank">Mở</a>';
```

thì ngoài chính sách URL, còn có nguy cơ **HTML attribute injection** do dấu nháy và các ký tự điều khiển HTML. Cách tạo DOM có cấu trúc loại bỏ phần rủi ro ghép markup, nhưng **vẫn phải kiểm tra URL**:

```js
function addLink(container, allowedUrl, label) {
  const a = document.createElement("a");
  a.href = allowedUrl;      // allowedUrl phải được kiểm tra trước.
  a.textContent = label;   // Label luôn là text.
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  container.replaceChildren(a);
}
```

Việc gán `a.href` qua DOM API giúp tránh lỗi *HTML string concatenation* trong ví dụ, nhưng **không tự loại bỏ URL scheme nguy hiểm**. Một URL hợp lệ về mặt parser vẫn có thể nằm ngoài chính sách của sản phẩm.

```mermaid
flowchart TD
    A["User / API / DB / CMS / LLM cung cấp link"] --> B["Parse URL và phân loại nguồn"]
    B --> C{"Đích có thuộc policy?"}
    C -->|"Không"| D["Reject hoặc hiển thị như text"]
    C -->|"Có"| E["Chọn target theo mục đích"]
    E --> F["Gắn rel + referrerpolicy phù hợp"]
    F --> G["Tạo a element / điều hướng qua API an toàn"]
    G --> H["Browser áp dụng navigation, CSP, sandbox và SOP"]
    C -.-> X["Không nối input thành HTML/JS source"]
```

**Các lớp bảo vệ có nhiệm vụ khác nhau:** parser giúp hiểu URL đúng; allowlist quyết định **được phép đi đâu**; `target` quyết định **mở ở đâu**; `noopener` giảm quan hệ cửa sổ; `noreferrer`/`referrerpolicy` kiểm soát **thông tin nguồn điều hướng**; output encoding bảo vệ HTML/DOM structure.

## 3. Hiểu đúng các giá trị của thuộc tính target

Thuộc tính `target` trong thẻ `<a>` chọn **browsing context** mà nội dung đích được mở. Nó không trực tiếp kiểm tra host, không mã hóa URL và không chứng minh người dùng được phép truy cập tài nguyên.

| Giá trị `target` | Hành vi thường gặp | Câu hỏi bảo mật cần đặt |
| --- | --- | --- |
| `_self` | Mở trong browsing context hiện tại | URL có dẫn người dùng khỏi app hoặc sang scheme nguy hiểm không? |
| `_blank` | Tạo tab/cửa sổ mới | Có tách `window.opener` và kiểm soát referrer không? |
| `_parent` | Mở trong context cha, khi có iframe | Nội dung nhúng có được phép điều hướng container cha không? |
| `_top` | Hướng đến top-level browsing context | Có thể gây điều hướng ngoài ý muốn từ widget/iframe không? |
| Tên như `reportWindow` | Dùng browsing context có tên, tùy điều kiện browser | Có vô tình tái sử dụng/điều khiển cửa sổ hoặc frame khác không? |
| Không đặt `target` | Thường mặc định `_self`, có thể bị ảnh hưởng bởi `<base target>` | Có base element nào đặt default target ngoài dự kiến không? |

Chi tiết về quyền điều hướng frame có thể bị giới hạn bởi **same-origin policy, iframe sandbox, browser configuration và user activation**. Không nên tuyên bố một frame bất kỳ luôn có thể điều hướng `_top` hoặc `_parent`. Nhưng với ứng dụng cho phép user cung cấp target, việc expose `_top`/`_parent`/named target vẫn làm **mở rộng ý nghĩa hành động** ngoài contract của một liên kết tài liệu thông thường.

### Chọn target dựa trên chức năng, không lấy raw từ request

Một bảng chính sách đơn giản:

| Loại link | Target mặc định được đề xuất | Lý do |
| --- | --- | --- |
| Điều hướng nội bộ trong SPA | `_self` | Duy trì navigation/history có dự đoán được |
| Tài liệu ngoài được cho phép | `_blank` hoặc `_self` theo quyết định UX | Nếu mở mới, dùng `noopener`; xem referrer privacy |
| Link do người dùng đăng trong comment | Do component chọn từ policy, không lấy giá trị tùy ý | Giảm tabnabbing, phishing qua browsing context |
| Widget nằm trong iframe | Chính sách navigation riêng của host/widget | Tránh cho nội dung chưa tin cậy tự chọn `_top` |
| Link tải xuống | Chính sách download/navigation theo loại file và quyền | `target` không thay response headers/content policy |

Không có một lựa chọn UX bắt buộc phải dùng `_blank` cho mọi link ngoài. Có ứng dụng muốn mở cùng tab để hỗ trợ accessibility/navigation; có ứng dụng muốn mở tab mới để giữ workflow. **Chính sách quan trọng là việc lựa chọn có chủ đích và nhất quán, thay vì trao raw `target` cho user.**

## 4. Reverse tabnabbing: vì sao target=_blank cần chú ý opener

Khi trang A mở trang B trong tab/cửa sổ khác, một số cơ chế browser có thể tạo mối quan hệ `window.opener`. Nếu B là nội dung do bên ngoài kiểm soát và giữ quyền tương tác với opener, B có thể có khả năng **điều hướng trang A** sang một địa chỉ giả mạo hoặc một trang khác, dù same-origin policy hạn chế khả năng đọc dữ liệu của A.

Đây là mô hình đe dọa **reverse tabnabbing**: người dùng mở liên kết tưởng là vô hại, sau đó tab ban đầu bị chuyển sang trang khác. Khi quay lại, họ có thể nhầm giao diện và nhập thông tin nhạy cảm.

### Cách viết link khi chủ đích mở tab mới

```html
<a
  href="https://docs.example.org/guide"
  target="_blank"
  rel="noopener noreferrer"
>
  Mở tài liệu
</a>
```

- `noopener` yêu cầu không cung cấp quan hệ `window.opener` hữu dụng cho tab được mở.
- `noreferrer` yêu cầu không gửi referrer của trang nguồn khi điều hướng và theo ngữ nghĩa HTML hiện hành cũng ngụ ý `noopener`.
- `target="_blank"` chỉ xác định nơi mở; nó **không tự là một URL allowlist**.

Các browser hiện đại thường áp dụng **implicit noopener** cho nhiều trường hợp `target="_blank"`, nhưng **ghi rõ `rel="noopener"` vẫn hữu ích** để làm rõ chính sách, tăng khả năng kiểm tra và tương thích trong những môi trường/phiên bản cần hỗ trợ. Không dựa hoàn toàn vào mặc định browser khi xây một component bảo mật.

### Có cần luôn đặt noreferrer?

**Không nhất thiết.** `noopener` là lớp liên quan trực tiếp đến opener/tabnabbing; `noreferrer` còn thay đổi chính sách gửi `Referer` và có thể ảnh hưởng phân tích nguồn truy cập. Nếu nghiệp vụ cho phép referrer phù hợp, có thể dùng `rel="noopener"` kết hợp `referrerpolicy` cụ thể. Nếu trang nguồn chứa URL nhạy cảm hoặc cần riêng tư cao khi đi ra ngoài, `noreferrer` hoặc `referrerpolicy="no-referrer"` có thể phù hợp.

Đừng hiểu `noreferrer` là công cụ ẩn danh hay ngăn mọi lộ dữ liệu: URL đích vẫn có thể chứa token/tracking parameters do chính ứng dụng đưa vào, user agent vẫn trao đổi dữ liệu mạng, và các cơ chế phân tích khác có thể hoạt động.

### Sơ đồ mối quan hệ opener

```mermaid
flowchart LR
    A["Tab A: ứng dụng"] -->|"target=_blank"| B["Tab B: đích bên ngoài"]
    B -. "Khi opener còn khả dụng" .-> C["Có thể yêu cầu điều hướng Tab A"]
    A -->|"rel=noopener"| D["Tab B không giữ opener hữu dụng"]
```

Ví dụ trên mô tả **một khả năng điều hướng trong các điều kiện browser cho phép**, không khẳng định B được đọc DOM hoặc session của A. Same-origin policy vẫn có tác dụng; tabnabbing không cần đọc dữ liệu A để gây giả mạo giao diện.

## 5. href policy và target policy phải được kiểm tra độc lập

Một developer có thể đặt `rel="noopener noreferrer"` đúng nhưng vẫn cho `href` là mọi chuỗi từ API. Điều này **không chặn**:

- URL với scheme không phục vụ navigation hợp lệ, ví dụ `javascript:` trong một sink có thể thực thi script.
- URL dẫn tới trang phishing hoặc một host ngoài allowlist.
- URL đi qua một **open redirect** hợp lệ trên chính domain của ứng dụng.
- Link tới trang quản trị hoặc tài nguyên của tenant khác mà caller không có quyền.
- Link tới nội dung upload được browser diễn giải như HTML/script trên origin của ứng dụng.

Ngược lại, một URL `https:` đã được allowlist vẫn cần **chọn target/rel/referrerpolicy** theo ngữ cảnh. Hai kiểm tra bổ sung nhau:

```text
Raw link value
    ↓
URL parser + scheme/host/port/path policy
    ↓
Authorization + phân loại link nội bộ / bên ngoài
    ↓
Target cố định theo loại link
    ↓
rel + referrerpolicy + DOM output binding
    ↓
Navigation
```

**Không dùng HTML escaping để xác minh URL policy.** Escaping giúp giữ nguyên cú pháp của HTML attribute/text; nó không thay đổi việc một giá trị URL có bị browser coi là scheme nguy hiểm, dẫn đến host sai hoặc không được phép hay không.

## 6. Xác minh URL bằng parser, không bằng kiểm tra tiền tố

Một anti-pattern phổ biến là coi một URL an toàn nếu chuỗi của nó “trông như” đường dẫn tài liệu:

```js
// KHÔNG AN TOÀN: một chuỗi có tiền tố này không nhất thiết thuộc host đó.
function looksLikeDocs(raw) {
  return raw.startsWith("https://docs.example.org");
}
```

Chuỗi `https://docs.example.org.attacker.example/path` cũng có tiền tố như trên nhưng **hostname khác**. Chuỗi `https://docs.example.org@attacker.example/` dùng phần trước dấu `@` làm userinfo; host thực là `attacker.example`. Quy tắc `includes("docs.example.org")` còn yếu hơn.

**Dùng URL parser chuẩn rồi kiểm tra các thành phần đã được phân tích**: `protocol`, `hostname`, `port`, `username`, `password`, `origin` và khi cần `pathname`. Không tự trích hostname bằng cách tách dấu `/`, `:` hoặc `@`.

### Ví dụ: link tài liệu HTTPS tới một số host được duyệt

```ts
const ALLOWED_DOC_HOSTS = new Set([
  "docs.example.org",
  "support.example.org",
]);

function validateExternalDocsUrl(value: unknown): string {
  if (typeof value !== "string" ||
      value.length < 1 ||
      value.length > 2048) {
    throw new Error("INVALID_LINK");
  }

  // API này chỉ chấp nhận URL tuyệt đối; không tự gắn base URL.
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error("INVALID_LINK");
  }

  if (url.protocol !== "https:" ||
      !ALLOWED_DOC_HOSTS.has(url.hostname) ||
      url.port !== "" ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("LINK_NOT_ALLOWED");
  }

  return url.href;
}
```

Ví dụ này chủ ý có policy **hẹp**: chỉ cho HTTPS tới hai hostname được cấu hình, cổng mặc định và không có userinfo. URL parser chuẩn hóa nhiều yếu tố như hostname và default port; `url.port === ""` với HTTPS bao gồm việc cổng mặc định có thể được normalize thành rỗng. Nếu sản phẩm cho phép cổng khác hoặc nhiều subdomain, phải định nghĩa policy có chủ đích.

### Các ví dụ kiểm thử parser

| Chuỗi đầu vào | Kết luận theo policy minh họa |
| --- | --- |
| `https://docs.example.org/guide` | Được phép nếu nội dung/đường dẫn đúng contract |
| `https://support.example.org/help?q=link` | Được phép nếu chức năng có hỗ trợ query |
| `http://docs.example.org/guide` | Từ chối vì không phải HTTPS |
| `https://docs.example.org.attacker.example/` | Từ chối vì hostname không khớp |
| `https://docs.example.org@attacker.example/` | Từ chối vì hostname thật không khớp |
| `https://attacker.example/?to=docs.example.org` | Từ chối; tên host trong query không phải đích |
| `javascript:alert(1)` | Từ chối vì scheme |
| `data:text/html,...` | Từ chối vì scheme và mục đích không phù hợp |
| `//attacker.example/path` | Không được chấp nhận như URL tuyệt đối khi dùng `new URL(value)` không có base |
| `/help` | Không thuộc API **external absolute URL**; xử lý qua policy internal riêng |
| `https://docs.example.org:8443/help` | Từ chối vì port không thuộc policy |
| `https://user:pass@docs.example.org/help` | Từ chối vì có userinfo |

Trong ví dụ, chỉ dùng các hostname `example.org` minh họa, không có ý coi chúng là host thật của hệ thống.

### Vì sao suffix match cũng cần cẩn thận?

Nếu có yêu cầu cho phép **mọi subdomain** của `example.org`, việc `hostname.endsWith("example.org")` có thể chấp nhận cả `notexample.org`. Chính sách suffix an toàn hơn về mặt hình thức phải phân biệt ranh giới nhãn DNS:

```js
function isHostOrSubdomain(hostname, parent) {
  return hostname === parent ||
         hostname.endsWith("." + parent);
}
```

Tuy nhiên, **cú pháp match đúng chưa đồng nghĩa mọi subdomain đáng tin**. Một domain có thể cho người dùng tạo subdomain hoặc host nội dung không tin cậy. Chỉ cho suffix match nếu toàn bộ không gian subdomain thực sự thuộc cùng miền tin cậy được quản trị; ưu tiên **host allowlist cụ thể** cho liên kết nhạy cảm.

### Internationalized domains, dấu chấm cuối và canonicalization

Domain quốc tế có thể được chuẩn hóa sang dạng ASCII/Punycode, chữ hoa/thường không nhất thiết có ý nghĩa khi so sánh hostname, và một hostname có thể biểu diễn bằng dấu chấm kết thúc. Nên **so sánh các thành phần đã được URL parser chuẩn hóa với allowlist được cấu hình ở dạng canonical tương ứng**. Đừng tự decode nhiều lần, ép chuỗi theo regex riêng hoặc loại ký tự trước rồi dùng một phiên bản khác khi điều hướng.

Nếu policy cố ý không chấp nhận trailing-dot hostname hoặc những cách biểu diễn tương đương, việc dùng exact hostname allowlist có thể chủ động từ chối chúng. Điều quan trọng là **không có parser mismatch giữa lúc kiểm tra và lúc sử dụng**.

## 7. Phân biệt link nội bộ, link bên ngoài và link từ nội dung tự do

Một ứng dụng thường có **nhiều loại link** và không nên áp một rule quá rộng cho tất cả.

### Link nội bộ: route/path do ứng dụng sở hữu

Nếu UI chỉ được mở trang tài liệu bên trong sản phẩm, có thể cho client chọn một **ID trang** hoặc một route key, rồi backend/frontend map tới đường dẫn tin cậy:

```ts
const INTERNAL_ROUTES = {
  help: "/help",
  settings: "/settings",
  support: "/support",
} as const;

type InternalRouteKey = keyof typeof INTERNAL_ROUTES;

function resolveInternalRoute(key: unknown): string {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(INTERNAL_ROUTES, key)) {
    throw new Error("UNKNOWN_ROUTE");
  }
  return INTERNAL_ROUTES[key as InternalRouteKey];
}
```

Đây là mapping theo **business key**. User không quyết định scheme, hostname hay arbitrary pathname. Tuy nhiên, việc có thể đi tới `/settings` không đồng nghĩa user có quyền đọc hay sửa dữ liệu tại route đó; server phải tiếp tục áp dụng authentication và resource authorization.

Nếu nghiệp vụ cho phép *đường dẫn tương đối* đa dạng, có thể kiểm tra rằng input bắt đầu bằng một dấu `/`, không bắt đầu bằng `//`, không dùng backslash và URL đã parse vẫn giữ **origin và path scope được phép**. Nên tránh nhận những giá trị có cách diễn giải phức tạp nếu chỉ cần một enum route.

### Link bên ngoài trong trang sản phẩm

Nếu chỉ cho link tới tài liệu/đối tác đã được duyệt, dùng **allowlist host và scheme** như phần trước. Với link ra ngoài được phép, component quyết định mở tab mới hay cùng tab và gắn `rel` phù hợp.

### Link do người dùng chia sẻ trong bài viết/bình luận

Một ứng dụng mạng xã hội hoặc diễn đàn có thể **cố ý cho phép nhiều địa chỉ HTTPS bên ngoài**. Với tính năng này, host allowlist hẹp có thể không phù hợp. Thay vào đó, policy có thể gồm:

- Chỉ scheme `https:` hoặc `http:` theo yêu cầu sản phẩm; từ chối những scheme có thể thực thi nội dung trong browser.
- Parse và canonicalize URL bằng parser chuẩn.
- Hiển thị **domain đích thực** khi link dẫn ra ngoài; cân nhắc cảnh báo và UX riêng tư.
- Mở bằng `noopener` nếu tab mới; chọn referrer policy theo tính nhạy cảm.
- Rate limit, abuse reporting và cơ chế chống link lừa đảo phù hợp sản phẩm.
- Không cho dữ liệu user quyết định `target`, `rel` hoặc chèn thêm HTML attributes tùy ý.

**Cho phép HTTPS trên Internet không có nghĩa trang đích đã được chứng nhận an toàn.** Một trang phishing vẫn có thể sử dụng HTTPS hợp lệ. UI và trust policy phải phản ánh đúng mô hình sản phẩm; đừng tạo ấn tượng “đã xác minh” chỉ vì URL parser chấp nhận.

## 8. Xây link component với policy có thể review

Một component tốt không cần nhận tất cả thuộc tính của thẻ `a` từ dữ liệu chưa tin cậy. Nó nên nhận **loại liên kết và giá trị dữ liệu cần thiết**, rồi tự chọn destination, target và các thuộc tính bảo vệ.

Ví dụ TypeScript dùng DOM API:

```ts
type LinkSpec =
  | { kind: "internal"; route: "help" | "settings" | "support" }
  | { kind: "documentation"; url: string };

const ROUTES: Record<"help" | "settings" | "support", string> = {
  help: "/help",
  settings: "/settings",
  support: "/support",
};

function createPolicyLink(spec: LinkSpec, label: string): HTMLAnchorElement {
  const link = document.createElement("a");
  link.textContent = label;

  if (spec.kind === "internal") {
    link.href = ROUTES[spec.route];
    link.target = "_self";
  } else {
    link.href = validateExternalDocsUrl(spec.url);
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.referrerPolicy = "no-referrer";
  }

  return link;
}
```

`validateExternalDocsUrl` là hàm đã định nghĩa ở phần trước. Vì dữ liệu runtime có thể đến từ JSON/queue, cần **validate cả `kind`, `route` và `url` ở runtime** trước khi gọi hàm. TypeScript union chỉ giúp compiler, không tự chặn JSON giả mạo.

Với `kind="internal"`, route phải có trong bảng `ROUTES`; nếu chỉ truyền object ép kiểu qua `as LinkSpec` thì một route lạ có thể cho kết quả không mong muốn. **Không dựa riêng vào type annotation như lớp validation.**

### Vì sao không nhận toàn bộ HTML attributes từ dữ liệu?

Ví dụ một CMS gửi:

```json
{
  "href": "https://docs.example.org/guide",
  "target": "_top",
  "rel": "opener",
  "onclick": "runSomething()"
}
```

Nếu component chép mọi thuộc tính lên `<a>`, người viết nội dung đã được cấp quyền điều khiển **browsing context, opener và event handler**, dù nhu cầu ban đầu chỉ là “tạo link tài liệu”. Thiết kế an toàn hơn là **chọn một link policy cố định**: content chỉ có `href` và `label`; code quyết định `target`, `rel`, `referrerpolicy`.

Với React, Vue hoặc framework khác, cùng tư duy áp dụng: truyền `href` đã kiểm tra, `target` được chọn từ logic ứng dụng, không tự chèn HTML strings và không lan truyền một object thuộc tính chưa tin cậy vào DOM mà không có allowlist.

## 9. Referrer policy: giới hạn thông tin bị gửi đi

Khi người dùng click một link, browser có thể gửi header `Referer` tới server đích, tùy chính sách và điều kiện. Địa chỉ trang nguồn có thể chứa đường dẫn liên quan đến tài khoản, tên tài nguyên hoặc query parameters nhạy cảm. Chính sách link target cần xác định **có chia sẻ thông tin nguồn điều hướng không**.

Các cơ chế thường dùng:

```html
<!-- Chặn gửi referrer cho riêng liên kết này. -->
<a
  href="https://docs.example.org/guide"
  target="_blank"
  rel="noopener"
  referrerpolicy="no-referrer"
>Xem tài liệu</a>

<!-- noreferrer có tác dụng riêng tư tương ứng và ngụ ý noopener. -->
<a
  href="https://docs.example.org/guide"
  target="_blank"
  rel="noreferrer"
>Xem tài liệu</a>
```

Ngoài thuộc tính trên link, ứng dụng có thể áp dụng HTTP header `Referrer-Policy` ở mức trang. Trình duyệt hiện đại thường có mặc định như `strict-origin-when-cross-origin`, nhưng **đừng suy mặc định này bảo đảm không có thông tin nguồn nào bị tiết lộ**. Chọn chính sách phù hợp với nội dung và nhu cầu phân tích của ứng dụng.

### Quy tắc phân biệt

| Cơ chế | Tác dụng | Không thay thế |
| --- | --- | --- |
| `rel="noopener"` | Giảm quan hệ giữa trang mở và `window.opener` | Kiểm tra scheme/host của URL |
| `rel="noreferrer"` | Không gửi referrer; theo HTML semantics cũng ngụ ý noopener | Chính sách điều hướng và quyền tài nguyên |
| `referrerpolicy="no-referrer"` | Không gửi referrer cho navigation này | Ngăn reverse tabnabbing nếu opener còn có thể dùng |
| Header `Referrer-Policy` | Đặt mặc định về referrer cho các request thích hợp | Tự sanitize URL hoặc link HTML |
| Không nhúng token vào URL | Giảm lộ bí mật qua URL, logs, history và sharing | Xác thực/authorization trên server |

Nếu một route chứa token hoặc mã khôi phục tài khoản trên URL, **đừng chỉ trông chờ `noreferrer`**. URL đó có thể bị ghi trong logs, browser history, screenshot, copy/paste và hệ thống theo dõi khác. Hãy thiết kế token ngắn hạn, một lần dùng khi thích hợp, tránh truyền tiếp qua link và có các header bảo vệ phù hợp.

### `nofollow`, `ugc` và `sponsored` có ngăn tabnabbing không?

Không. Các giá trị `rel` này chủ yếu truyền thông tin về **mối quan hệ liên kết** cho trình duyệt/công cụ tìm kiếm hoặc hệ sinh thái liên quan, không phải thay thế `noopener`, sanitizer và URL policy. Một link có `rel="nofollow"` vẫn có thể mở trang ngoài; nó không chứng minh đích an toàn.

## 10. window.open và navigation bằng JavaScript cũng cần cùng chính sách

Một trang có thể không chứa thẻ `<a>` nhưng vẫn cho user điều hướng qua nút bấm hoặc popup:

```js
// KHÔNG AN TOÀN: lấy raw URL và raw target từ query string.
const params = new URLSearchParams(location.search);
window.open(params.get("next"), params.get("target"));
```

Điều này trao cho input quyền chọn **đích và browsing context**. Cách phòng vệ không phải chặn một vài ký tự trong URL mà là: kiểm tra URL theo loại link, giữ target cố định và chỉ mở khi hành động đó được phép.

```ts
function openApprovedDocumentation(rawUrl: unknown): void {
  const approvedUrl = validateExternalDocsUrl(rawUrl);

  // Ưu tiên gọi từ một handler gắn với hành động người dùng hợp lệ.
  // Các feature string được truyền rõ theo chính sách ứng dụng.
  window.open(approvedUrl, "_blank", "noopener,noreferrer");
}
```

Với feature `noopener` hoặc `noreferrer`, một số browser có thể trả `null` từ `window.open` dù đã mở tab, và popup blockers có thể chặn các popup không đến từ user activation. Không dùng giá trị trả về như bằng chứng chắc chắn rằng navigation thành công hoặc như cách kiểm tra authorization.

### Tránh mở trước rồi mới kiểm tra URL

Anti-pattern:

```js
// KHÔNG AN TOÀN: một cửa sổ có thể đã được tạo trước khi kiểm tra đích.
const tab = window.open("about:blank", "_blank");
if (tab) tab.location = untrustedUrl;
```

Trước hết phải validate destination và quyết định target. Không giữ `window.opener` chỉ vì cần “cập nhật tab mới”; nếu chức năng thật sự cần giao tiếp giữa các cửa sổ, hãy thiết kế kênh `postMessage` với origin/source/schema check và không đánh đổi bằng một mối quan hệ opener không giới hạn.

### `location.assign` và SPA router cũng là điều hướng

```js
// KHÔNG AN TOÀN nếu next do user quyết định và không có destination policy.
location.assign(nextFromQuery);
```

`location.assign` không liên quan trực tiếp đến `target="_blank"`, nhưng vẫn là sink cho **URL navigation**. Cần kiểm tra `nextFromQuery` là internal route cho phép hoặc external URL theo policy. Với SPA router, route name/parameters có thể được xác định bởi client, nhưng **API lấy dữ liệu của route vẫn phải kiểm tra quyền trên tài nguyên**.

## 11. Open redirect: một URL có host được phép vẫn có thể dẫn ra ngoài

Giả sử website có endpoint:

```text
https://app.example.org/redirect?next=https://attacker.example/
```

Liên kết trông như thuộc `app.example.org` khi kiểm tra URL ban đầu, nhưng **endpoint redirect** có thể trả HTTP `Location` tới trang bên ngoài. Đây là mô hình thường gặp của **open redirect** nếu server không kiểm tra destination.

Open redirect có thể hỗ trợ phishing vì người dùng nhìn thấy domain ứng dụng trong URL đầu tiên; tùy tình huống nó còn có thể ảnh hưởng OAuth/callback flows hoặc các quy trình tin cậy khác. Không mặc định mọi open redirect tự động dẫn tới chiếm tài khoản, nhưng cần xử lý theo chính sách.

### Ngăn open redirect trên server

Với chức năng quay lại trang trong app, đơn giản nhất là **không nhận arbitrary absolute URL**, chỉ nhận route key hoặc đường dẫn nội bộ có policy.

```ts
const APP_ORIGIN = "https://app.example.org";

function validateReturnPath(value: unknown): string {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 1024 ||
      !value.startsWith("/") || value.startsWith("//") ||
      value.includes("\\")) {
    throw new Error("INVALID_RETURN_PATH");
  }

  const url = new URL(value, APP_ORIGIN);

  if (url.origin !== APP_ORIGIN ||
      url.protocol !== "https:" ||
      !url.pathname.startsWith("/account/")) {
    throw new Error("RETURN_PATH_NOT_ALLOWED");
  }

  return url.pathname + url.search + url.hash;
}

// Pseudocode Express route:
app.get("/return", (req, res) => {
  try {
    const path = validateReturnPath(req.query.next);
    return res.redirect(303, path);
  } catch {
    return res.redirect(303, "/account/home");
  }
});
```

Đây là **policy minh họa cho những đường dẫn bên dưới `/account/`**. Trong triển khai thật, nên dùng route IDs đã biết hoặc mapping thay vì cho mọi pathname cùng prefix khi không cần. Redirect tới trang nội bộ không thay authorization của từng trang hoặc API.

### Giới hạn cần hiểu

- `new URL(value, base)` cho phép resolve relative references; nếu chỉ muốn path bắt đầu bằng `/` thì phải kiểm tra trước như trên. `//host/path` có thể trở thành **protocol-relative URL**, vì thế cần xử lý riêng.
- Kiểm tra path sau parser, không làm double decoding rồi dùng một chuỗi khác để redirect.
- Nếu ứng dụng dùng reverse proxy, base path hoặc nhiều hostname, phải xác định **origin có thẩm quyền** từ cấu hình đáng tin, không tạo allowlist bằng raw `Host`/forwarded headers không được kiểm soát.
- Một host đã allowlist có thể tự redirect ra host khác. **Kiểm tra URL ban đầu không thể bảo đảm mọi redirect trong tương lai đều nằm trong policy**; nếu chính sách bắt buộc đích cuối thuộc allowlist, phải kiểm soát redirect tại những hệ thống thuộc quyền quản lý, lựa chọn nhà cung cấp đáng tin hoặc thiết kế quy trình điều hướng riêng.
- Không dùng một tham số `next` do người dùng điều khiển làm OAuth redirect URI trừ khi tuân thủ chính sách exact redirect URI và state/PKCE của flow tương ứng.

### Hiển thị đích thực cho người dùng

Nếu tính năng cho phép link ngoài, UI có thể hiển thị hostname được phân tích bằng URL parser, gắn dấu hiệu “liên kết ngoài” và đưa cảnh báo khi phù hợp. Dù vậy, **hostname ở link ban đầu không phải cam kết không có redirect tiếp**. Tránh lời nhắn “đích đã được bảo đảm an toàn” khi chỉ kiểm tra scheme/host ban đầu.

## 12. base target, base href và formtarget: những điểm điều hướng thường bị bỏ sót

### `<base target>` thay đổi target mặc định

Trong một HTML document, phần tử `<base>` có thể định nghĩa base URL dùng để resolve các relative URLs và **target mặc định** cho một số liên kết/form không đặt target:

```html
<head>
  <base href="https://app.example.org/help/" target="_blank" />
</head>
<body>
  <!-- Hành vi có thể chịu ảnh hưởng của base href và base target. -->
  <a href="start">Bắt đầu</a>
</body>
```

Nếu HTML fragment chưa được kiểm soát được phép chèn một `<base>` vào document ở vị trí có hiệu lực, các relative links hoặc target mặc định có thể hoạt động khác dự kiến. Không cho untrusted rich HTML tạo `base`, và giữ layout/DOM cấu trúc do ứng dụng sở hữu.

**CSP `base-uri`** có thể giới hạn URL mà `<base>` được phép khai báo trong những trình duyệt hỗ trợ; nó là lớp bổ sung, không thay sanitizer hoặc kiểm soát HTML source. `base-uri` liên quan đến base URL, còn **target policy vẫn cần được định nghĩa ở component**; đừng coi header này như bộ kiểm tra mọi giá trị `target`.

### Form cũng có target

```html
<form action="/account/settings" method="post" target="_self">
  <input name="displayName" />
  <button type="submit">Lưu</button>
</form>
```

Form có `target`, và một số submit buttons có thể dùng `formtarget` để **ghi đè target của form**. Nếu user input có thể đặt `action`, `formaction` hoặc `formtarget`, browser có thể gửi dữ liệu sang browsing context/URL không dự kiến.

**Không cho dữ liệu chưa tin cậy quyết định form action hoặc formtarget**; giá trị submission destination phải được tạo từ cấu hình ứng dụng có thẩm quyền. Dù form action là internal, server vẫn phải áp authentication, authorization, validation và CSRF defense thích hợp.

### Named targets và iframe embedding

Một target như `_top` hoặc tên frame có thể có ý nghĩa đặc biệt trong ứng dụng nhúng iframe, dashboard hoặc hệ thống widget. Chính sách nên mặc định **không nhận target tự do**. Nếu cần một trường hợp đặc biệt, dùng một enum có tên nghiệp vụ và mapping rõ ràng, rồi kiểm tra browser embedding/sandbox behavior ở các phiên bản được hỗ trợ.

## 13. iframe sandbox, CSP và Same-Origin Policy hỗ trợ thế nào?

Link target policy có thể được tăng cường bằng các cơ chế bảo mật của browser, nhưng chúng giải quyết những vấn đề khác nhau:

| Cơ chế | Mục tiêu chính | Không tự thay thế |
| --- | --- | --- |
| **Same-Origin Policy** | Giới hạn truy cập dữ liệu/script giữa các origins | Ngăn mọi yêu cầu điều hướng qua opener |
| `rel="noopener"` | Không tạo quan hệ opener hữu dụng cho tab được mở | Xác minh URL destination |
| **iframe sandbox** | Giới hạn năng lực của nội dung iframe, tùy flags | Chính sách host/URL khi user tạo link |
| **CSP `base-uri`** | Giới hạn base URL được khai báo | Validation `href`, `target` |
| **CSP `form-action`** | Giới hạn đích form submission phù hợp | Authentication/authorization của form |
| **CSP `frame-src`** | Giới hạn những frame mà trang có thể tải | Link navigation policy nói chung |
| **CSP `frame-ancestors`** | Kiểm soát trang nào có thể nhúng trang hiện tại | URL validation hoặc `noopener` |
| **Referrer-Policy** | Kiểm soát truyền referrer | Ngăn URL-scheme injection |

Các sandbox flags như `allow-popups`, `allow-popups-to-escape-sandbox` và `allow-top-navigation-by-user-activation` có ảnh hưởng khác nhau tới popup và điều hướng trang trên cùng. **Không bật rộng các flags này chỉ vì một widget cần một link ngoài**. Chọn quyền tối thiểu dựa trên mô hình nhúng và test trên browser thực tế.

Một số tài liệu CSP có đề cập `navigate-to`, nhưng **mức hỗ trợ triển khai trong browser không đủ để coi đây là biện pháp phòng vệ phổ quát**. Không viết chính sách mà chỉ dựa vào `navigate-to` để lọc mọi link click hoặc `window.open`; destination validation và component policy vẫn phải thực thi trong ứng dụng.

### CSP không làm mọi URL trở nên an toàn

CSP `script-src` giúp giảm một số khả năng thực thi script; `img-src`, `style-src`, `connect-src` giới hạn những loại fetch tương ứng khi được browser hỗ trợ/áp dụng. **Không có một directive CSP duy nhất bảo đảm tất cả links điều hướng đều thuộc allowlist nghiệp vụ**. Với link do user đưa vào, phải validate scheme/host/path và chọn target tại code.

## 14. CSS url() và navigation target là hai loại sink khác nhau

Vì bài nằm trong chương **CSS và URL**, cần tránh nhầm các URL xuất hiện trong CSS với link navigation.

```css
.banner {
  background-image: url("/assets/banner.png");
}
```

Ở đây `url(...)` thường khiến browser **tải tài nguyên** dùng cho CSS, không phải mở tab như `<a href>`. Những URL khác còn xuất hiện ở `@import`, `font-face src`, `cursor` hoặc style attributes, với chính sách tải tài nguyên và hạn chế browser riêng.

**Một chuỗi URL an toàn để điều hướng không tự an toàn để đưa vào CSS source.** Nếu ứng dụng ghép raw user input vào `style` hoặc CSS text:

```js
// KHÔNG AN TOÀN: input được nối vào nguồn CSS.
const css = ".card { background-image: url(" + rawUserUrl + "); }";
```

thì dữ liệu có thể ảnh hưởng **cú pháp CSS** và cách browser tải tài nguyên. Dù một số scheme có hành vi khác nhau giữa CSS và HTML, không nên dựa vào giả định rằng mọi `url(...)` đều có thể dùng payload JavaScript giống `href` trong browser hiện đại.

Phòng vệ theo ngữ cảnh:

- Nếu chỉ chọn một background trong vài mẫu, dùng **CSS class hoặc asset ID thuộc allowlist**.
- Nếu người dùng được chọn URL ảnh, kiểm tra scheme, host, loại nội dung và quyền; gán giá trị qua API/style property phù hợp thay vì ghép raw stylesheet.
- Áp dụng CSP resource directives phù hợp, egress/fetch policy nếu server xử lý URL.
- Không nhận raw CSS source từ người dùng chỉ để chọn màu hoặc ảnh; nếu có custom CSS như một tính năng, cần sandbox/policy rất riêng.

### Tránh gộp rủi ro CSS thành “javascript URL luôn chạy”

Browser hiện đại không áp dụng mọi sơ đồ thực thi của HTML anchor vào CSS `url()`. Tác động còn tùy thuộc property, resource type, browser và chính sách tải. **Hãy kiểm tra parser/sink thực tế**, không dùng một URL test duy nhất để tuyên bố mọi CSS injection tương đương DOM XSS.

## 15. Rich text, Markdown và CMS: sanitization chưa thay link policy

Một trình soạn thảo nội dung có thể cho người dùng viết Markdown hoặc HTML với liên kết. Khi chuyển Markdown sang HTML, hệ thống có thể tạo ra các thẻ `<a>` từ nội dung chưa tin cậy. **HTML sanitization và link target policy là hai bước có mục tiêu khác nhau**:

1. **HTML sanitization:** không cho các thẻ, thuộc tính và cấu trúc ngoài tập cho phép đi vào DOM.
2. **URL/destination policy:** quyết định `href` thuộc scheme/host/path được phép hay không.
3. **Target/rel/referrer policy:** quyết định cách link mở và quan hệ giữa các tab.
4. **Authorization:** chỉ người có quyền mới được tạo, sửa, xem hoặc publish nội dung/tài nguyên liên quan.

Không thể tuyên bố “Markdown đã được render thì HTML đáng tin”. Một Markdown parser có thể hỗ trợ raw HTML, image links hoặc extensions. Hơn nữa, một sanitizer có thể cho thẻ `a` và `href` nói chung nhưng **không tự áp chính sách domain tài liệu riêng của sản phẩm**.

### Ví dụ browser: xử lý HTML đã sanitize và áp lại chính sách cho links

Ví dụ dưới minh họa một sản phẩm chỉ cho links trong bình luận trỏ tới **hai host tài liệu đã duyệt**. Đây không phải yêu cầu chung cho mọi diễn đàn.

```ts
import DOMPurify from "dompurify";

function renderCommentHtml(
  container: HTMLElement,
  rawHtml: string
): void {
  // Trong browser test/runtime có DOM implementation được hỗ trợ.
  const cleanHtml = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  const template = document.createElement("template");
  template.innerHTML = cleanHtml;

  for (const link of template.content.querySelectorAll("a")) {
    const candidate = link.getAttribute("href");
    try {
      link.href = validateExternalDocsUrl(candidate);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.referrerPolicy = "no-referrer";
    } catch {
      // Giữ text, không cho URL không thuộc policy tạo navigation.
      link.replaceWith(document.createTextNode(link.textContent || ""));
    }
  }

  container.replaceChildren(template.content);
}
```

Đây là một mô hình **sanitize trước, sau đó chỉ điều chỉnh DOM bằng các API có cấu trúc**. Không ghép lại HTML string với raw user input ở cuối pipeline. Trong ứng dụng có thực thi **Trusted Types enforcement**, cách đưa HTML đã sanitize vào `template.innerHTML` cần tích hợp một chính sách `TrustedHTML` được duyệt hoặc API tương ứng thay vì tắt enforcement. Khi chạy sanitizer trên server, phải dùng DOM implementation được hỗ trợ/cập nhật và kiểm tra output một cách riêng.

**Đánh giá giới hạn ví dụ:** Không xử lý ảnh, inline CSS, relative links hay mọi hình thức URL mà sản phẩm khác có thể cần; các tính năng đó cần policy riêng. Ngoài ra, output `textContent` của một link bị loại vẫn có thể chứa thông tin gây hiểu nhầm; UI có thể bổ sung dấu hiệu link bị từ chối nếu cần.

### Đừng tin thuộc tính target của HTML từ user

Một bài viết có thể chứa:

```html
<a href="https://docs.example.org/help" target="_top">Đọc thêm</a>
```

Nếu chức năng chỉ cho liên kết tài liệu trong nội dung nhúng, người viết **không nên** tự chọn `_top`. HTML sanitizer cần loại bỏ những attributes không cần, và bước render cần **gán target theo policy của ứng dụng**. Không phải mọi sanitizer đều có chức năng tự động gắn `rel="noopener"` cho links `_blank`; hãy kiểm tra policy/renderer thực tế.

### Link text cũng không phải HTML source

`label` trong `<a>` thường chỉ là text. Nếu người dùng đặt label bằng raw HTML và code nối thẳng vào `innerHTML`, có thể tạo HTML injection **ngay cả khi href hợp lệ**. Dùng `textContent` hoặc interpolation của framework cho label, rồi xử lý URL như một giá trị riêng.

## 16. Link target policy với download, upload và dữ liệu nhạy cảm

Một link có thể dẫn đến **file được tải xuống**, **file được browser preview** hoặc **nội dung upload của người dùng**:

```html
<a href="/files/receipt-123">Xem biên nhận</a>
```

Server cần kiểm tra principal có quyền tải file `receipt-123`. Việc `href` là đường dẫn nội bộ và `target="_self"` **không tự cấp quyền**.

### Download khác navigation

- Thuộc tính `download` của `<a>` có các quy tắc và giới hạn theo origin/browser. Không coi nó là biện pháp bảo mật bảo đảm nội dung sẽ chỉ được tải xuống.
- Header `Content-Disposition: attachment` có thể được dùng cho những loại file không nên render trực tiếp; kết hợp `Content-Type` phù hợp và `X-Content-Type-Options: nosniff` theo kiến trúc.
- Với **HTML/SVG hoặc nội dung upload không tin cậy**, cân nhắc phân phối từ origin cách ly không có cookies/credentials nhạy cảm, thay vì để browser diễn giải trên chính origin của ứng dụng.
- Tên file hiển thị hoặc tên được đề xuất khi download có thể do user tạo; phải xử lý theo contract và không dùng nó làm HTML source hoặc đường dẫn filesystem tùy ý.
- Không dùng link `/download?path=...` để cho client đọc arbitrary server file; server phải lấy file từ ID được cấp quyền.

### Liên kết chứa token

Ví dụ `https://app.example.org/invite?token=...` có thể phải được gửi trong một lời mời. **Link policy không thể tự giải quyết rủi ro token bị sao chép hoặc rò rỉ**. Khi nghiệp vụ dùng bearer token trong URL, cần vòng đời ngắn, scope hẹp, thu hồi/one-time use khi thích hợp, HTTPS, giảm logging và referrer policy phù hợp. Không đưa token sang link khác như query parameter chỉ để giữ trạng thái.

### Link mở tài nguyên tenant khác

Ngay cả khi URL chỉ chứa một ID hợp lệ và thuộc cùng origin, **server phải xác minh quyền object** tại endpoint. Đừng suy rằng một link đã được render cho user thì user tự động được phép truy cập tài nguyên đích; quyền có thể thay đổi sau khi trang tải hoặc người dùng có thể sửa URL.

## 17. Xử lý lỗi và observability: URL bị từ chối không nên được mở bằng fallback

Một giá trị URL có thể không parse được, không thuộc allowlist, sai scheme, host/port không được duyệt, hoặc route không còn tồn tại. Những trường hợp này cần **fail closed** theo contract:

| Tình huống | Hành vi đề xuất |
| --- | --- |
| URL không parse được | Reject, hoặc render link label thành text |
| Scheme không được phép | Không tạo navigation tới scheme đó |
| Host không thuộc allowlist của link tài liệu | Không mở; giải thích lỗi nếu UX phù hợp |
| Raw target không thuộc policy | Không copy sang DOM; tự chọn target dựa trên loại link |
| Sanitizer thất bại | Không render raw input như fallback |
| Route nội bộ không có quyền | Server trả unauthorized/forbidden theo policy |
| Redirect destination không hợp lệ | Điều hướng tới fallback nội bộ **cố định**, không tới raw input |
| Popup bị chặn bởi browser | Thông báo/đưa link đã kiểm tra theo UX, không bỏ validation |
| Dịch vụ tài liệu ngoài không truy cập được | Không tự chuyển sang host ngoài policy |

**Không nới URL allowlist hoặc tắt noopener sau khi navigation thất bại.** Popup bị chặn, một site trả lỗi, hoặc redirect không hợp lệ không phải lý do chạy lại `window.open` với một URL khác lấy nguyên từ request.

### Logging vừa đủ để kiểm tra chính sách

Một event audit ở mức phù hợp có thể chứa:

```json
{
  "event": "link.navigation.rejected",
  "correlationId": "req-39b8",
  "linkKind": "documentation",
  "decision": "DENY",
  "reason": "HOST_NOT_ALLOWED",
  "policyVersion": "docs-links-v3"
}
```

Tránh ghi nguyên URL chứa token, query nhạy cảm, email hoặc thông tin người dùng vào logs phổ thông. URL parse lỗi có thể chứa ký tự xuống dòng và payload log forging; khi cần audit chi tiết, hạn chế dữ liệu, quyền xem và thời gian lưu. Với metric, dùng **loại policy/loại lỗi** làm nhãn thay vì raw hostname/url vô hạn tạo high cardinality.

### Chính sách phải có version

Khi đổi tập host được phép, cách xử lý link ngoài hoặc quyền iframe, ghi rõ **policy version** và có regression tests. Nếu một phần nội dung đã lưu theo policy cũ, lúc render lại vẫn cần xác minh rằng links được tạo theo **policy hiện tại hoặc một version được chấp thuận rõ ràng**, không tự mang theo nhãn “trusted” vĩnh viễn.

## 18. Ma trận kiểm thử link target policy

Bài test cần kiểm tra cả **URL parser**, **DOM cuối cùng**, **cách mở tab** và **quyền trên đích**. Một URL kiểm tra đúng hostname nhưng bị chèn bằng raw HTML source vẫn chưa an toàn.

| Trường hợp | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Link tài liệu hợp lệ | `https://docs.example.org/help` | Chấp nhận; target/rel theo policy |
| Host tiền tố giả | `https://docs.example.org.attacker.example/` | Từ chối |
| Userinfo gây nhầm | `https://docs.example.org@attacker.example/` | Từ chối |
| Host chỉ xuất hiện trong query | `https://attacker.example/?go=docs.example.org` | Từ chối |
| Scheme HTTP khi yêu cầu HTTPS | `http://docs.example.org/` | Từ chối |
| `javascript:` | `javascript:alert(1)` | Từ chối, không điều hướng/chạy script |
| `data:` | `data:text/html,...` | Từ chối nếu link policy không cho |
| Relative path đưa vào external validator | `/help` | Từ chối, dùng internal route policy riêng |
| Protocol-relative URL | `//attacker.example` | Không được nâng thành external URL không kiểm soát |
| Port lạ | `https://docs.example.org:8443/` | Từ chối theo policy chỉ dùng port mặc định |
| Userinfo hợp lệ về parser | `https://user:pass@docs.example.org/` | Từ chối theo policy |
| Unicode/IDN/trailing dot | Các biến thể hostname | Canonicalization và allowlist quyết định nhất quán |
| Target từ user | `_top`, `_parent`, tên cửa sổ, `_blank` | Không dùng raw target; chọn từ link kind |
| Link ngoài `_blank` | Host hợp lệ | Có `noopener` và referrer behavior theo policy |
| Link nội bộ | Key `help` hoặc `settings` | Mở `_self`, route map cố định |
| Route key lạ | `admin-debug` | Từ chối dù là chuỗi hợp lệ |
| Open redirect | `/redirect?next=external-url` | Server không redirect ra ngoài policy |
| HTML attribute injection | Link label/href có dấu quote/markup | DOM được tạo có cấu trúc, không phát sinh attributes lạ |
| Rich HTML tự đặt `target=_top` | Comment chứa anchor | Sanitizer/renderer bỏ target không được phép |
| Rich HTML có `a[href]` nguy hiểm | Script/data URLs | Bị sanitizer/URL policy loại bỏ |
| Link do queue/DB lưu từ trước | Giá trị dưới policy cũ | Kiểm tra lại tại sink trước khi render |
| Same-origin resource của tenant khác | URL nội bộ hợp lệ | Backend authorization deny |
| Token trong query/source URL | Link tới trang riêng tư | Privacy/referrer policy đúng; không ghi secret vào log |
| window.open với user URL | Click handler tạo tab | URL được validate trước, target/feature cố định |
| Iframe thiếu quyền điều hướng top | Widget cố chọn `_top` | Bị policy/sandbox/browser giới hạn đúng thiết kế |
| CSS url() có scheme/host lạ | Background image không thuộc allowlist | CSS resource policy xử lý riêng, không dùng link navigation policy |

### Phân biệt test “URL được chấp nhận” và “đích an toàn”

Một URL `https://docs.example.org` qua allowlist có thể hợp lệ ở **thời điểm parse**, nhưng phía server đó có thể thay đổi nội dung hoặc redirect trong tương lai. Test link policy nên kết luận **“đích ban đầu thuộc tập được phép”**, không kết luận **“nội dung trang đích luôn an toàn”**. Mô hình tin cậy và quy trình quản lý host được phép nằm ngoài bản thân URL parser.

## 19. Test tự động: bắt lỗi hostname, target và hành vi DOM

### 19.1. Unit tests cho URL policy bằng Node.js

Ví dụ sử dụng `node:test` và `node:assert/strict` để kiểm tra đúng hành vi của hàm `validateExternalDocsUrl` ở phần trước:

```ts
import assert from "node:assert/strict";
import test from "node:test";

test("chấp nhận đúng hostname và scheme được duyệt", () => {
  const normalized = validateExternalDocsUrl(
    "https://DOCS.EXAMPLE.ORG/help"
  );
  assert.equal(normalized, "https://docs.example.org/help");
});

test("không tin hostname chỉ vì chuỗi có tiền tố hợp lệ", () => {
  assert.throws(
    () => validateExternalDocsUrl(
      "https://docs.example.org.attacker.example/"
    ),
    /LINK_NOT_ALLOWED/
  );
});

test("không nhầm userinfo với hostname", () => {
  assert.throws(
    () => validateExternalDocsUrl(
      "https://docs.example.org@attacker.example/"
    ),
    /LINK_NOT_ALLOWED/
  );
});

test("từ chối scheme, port và URL không thuộc chính sách", () => {
  for (const url of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "http://docs.example.org/",
    "https://docs.example.org:8443/help",
    "//docs.example.org/help",
    "/help",
  ]) {
    assert.throws(() => validateExternalDocsUrl(url));
  }
});

test("từ chối loại dữ liệu sai và giá trị quá dài", () => {
  assert.throws(() => validateExternalDocsUrl(null));
  assert.throws(() => validateExternalDocsUrl({ href: "x" }));
  assert.throws(() => validateExternalDocsUrl("x".repeat(3000)));
});
```

Đây là ví dụ **test function**, không cần gửi request ra Internet. Khi đóng gói thành module thật, import `validateExternalDocsUrl` từ source code được kiểm thử. Test xác nhận điều kiện scheme/host, không chứng minh trang ngoài không chuyển hướng hoặc không có nội dung gây hại.

### 19.2. Test target được quyết định bởi loại link

Ở browser test, sau khi gọi `createPolicyLink`:

```ts
const externalLink = createPolicyLink(
  { kind: "documentation", url: "https://docs.example.org/help" },
  "Tài liệu"
);

if (externalLink.target !== "_blank") {
  throw new Error("INCORRECT_EXTERNAL_TARGET");
}
if (!externalLink.relList.contains("noopener") ||
    !externalLink.relList.contains("noreferrer")) {
  throw new Error("MISSING_LINK_REL");
}
if (externalLink.referrerPolicy !== "no-referrer") {
  throw new Error("INCORRECT_REFERRER_POLICY");
}

const internalLink = createPolicyLink(
  { kind: "internal", route: "help" },
  "Trợ giúp"
);
if (internalLink.target !== "_self") {
  throw new Error("INCORRECT_INTERNAL_TARGET");
}
```

Test này xác minh **DOM properties do ứng dụng tạo ra**, không kết luận browser tab đã mở. Browser integration test có user activation hoặc test harness phù hợp mới đánh giá được popup behavior, opener và referrer network header.

### 19.3. Browser integration test: opener và referrer

Để kiểm tra `noopener`, dùng **test page và test destination do nhóm sở hữu**, click thật một link `_blank` và quan sát rằng trang đích không có quan hệ opener hữu dụng theo policy. Với `noreferrer` hoặc `no-referrer`, quan sát request tại **test server đích** để xác nhận header referrer theo kỳ vọng. Không thử bằng một host của người khác hoặc đưa token thật vào URL.

Một test browser cần có các assertions tối thiểu:

1. Link external có URL cuối được **URL parser của code** xác nhận trước khi render.
2. Link có `target`/`rel`/`referrerpolicy` theo loại link.
3. Khi click trong bối cảnh được phép, tab mới không có quyền điều hướng tab nguồn qua opener.
4. Link nội bộ mở cùng context nếu đó là chính sách đã đặt.
5. Nội dung do user cung cấp không được tạo event handler attributes hoặc raw HTML ngoài policy.
6. Dữ liệu rich text lưu trong DB và được mở sau đó vẫn qua sanitizer và link policy.

### 19.4. Kiểm thử redirect và phân quyền server-side

Một bài test cho endpoint `/return?next=...` nên:

- Gửi destination nội bộ hợp lệ và kiểm tra `Location` được tạo đúng.
- Gửi `//attacker.example` hoặc URL absolute bên ngoài và xác minh server **không** trả `Location` tới đích đó.
- Gửi query với path không nằm trong route scope và kiểm tra fallback cố định.
- Gửi một URL có encoded characters để kiểm tra parser/canonicalization không bị bypass.
- Kiểm tra người gọi không thể xem tài liệu/tenant khác chỉ bằng cách điều hướng qua một internal URL có hình thức hợp lệ.
- Xác nhận response lỗi không đưa URL/token/stack trace nhạy cảm vào header hoặc log.

Test bằng HTTP test client trên server có giá trị hơn việc chỉ xem nút có bị vô hiệu hóa trên frontend hay không: **mọi caller có thể thử một redirect endpoint trực tiếp**.

### 19.5. Kiểm thử failure path

Không chỉ test input hợp lệ. Nếu sanitizer lỗi, URL parser ném exception, popup bị chặn hoặc browser từ chối navigation do sandbox, application phải có **phản hồi có kiểm soát**. Không mở lại link raw với `target="_self"` để “cứ cho người dùng đi tiếp”, vì hành vi fallback có thể bỏ qua chính sách cần bảo vệ.

## 20. Những lỗi phổ biến và tình huống review

### Tình huống A — Có noopener nhưng không kiểm tra href

Ứng dụng tạo:

```html
<a href="USER_VALUE" target="_blank" rel="noopener">Mở</a>
```

**Phân tích:** `noopener` giảm nguy cơ liên quan opener, nhưng `USER_VALUE` vẫn có thể chỉ định một scheme hoặc host ngoài policy. Nếu code ghép raw HTML string, còn có nguy cơ attribute injection. Cần URL parser/allowlist và DOM binding theo ngữ cảnh.

### Tình huống B — Có HTTPS và bắt đầu bằng domain công ty

Backend dùng `url.startsWith("https://docs.example.org")` để cho phép external docs link.

**Phân tích:** Một hostname dài hơn như `docs.example.org.attacker.example` cũng có prefix hợp lệ. Cần parse URL rồi so sánh `hostname` và `protocol`, đồng thời kiểm tra port, userinfo và mục đích sử dụng đường dẫn.

### Tình huống C — CMS cho người viết chọn target=_top

Nội dung trong iframe cho phép user gửi HTML có `target="_top"`. Developer nói “HTML đã được sanitize nên không còn script”.

**Phân tích:** Sanitize script là một chuyện; **quyền điều hướng browsing context** là chuyện khác. Với rich text, chỉ cho người viết định nghĩa link URL/label trong phạm vi policy; target phải do renderer quyết định, còn iframe sandbox cần giới hạn phù hợp.

### Tình huống D — Open redirect dùng làm link đáng tin

Một trang tạo link `https://app.example.org/redirect?next=https://attacker.example`. Browser nhìn thấy domain app, nên người dùng yên tâm click.

**Phân tích:** Domain ban đầu không chứng minh destination cuối. Server redirect cần exact allowlist hoặc internal route policy và không lấy arbitrary next URL. Phải đánh giá chuỗi redirect thực sự; một host allowlist ngoài vẫn có thể tự redirect.

### Tình huống E — Ứng dụng chỉ dùng noreferrer cho mọi link

Một team muốn ngăn tabnabbing nên đặt `rel="noreferrer"` cho mọi link `_blank`. Analytics báo mất dữ liệu referrer.

**Phân tích:** `noreferrer` có tác dụng riêng tư ngoài việc giảm quan hệ opener. Nếu business policy cần giữ referrer trong giới hạn phù hợp, có thể dùng `noopener` và `referrerpolicy` thích hợp. Không bỏ `noopener` chỉ để giữ dữ liệu phân tích.

### Tình huống F — HTML sanitizer giữ target do editor tự tạo

Một comment đã qua sanitizer nhưng có `target="_blank"` và không có `rel`. Code render nguyên HTML.

**Phân tích:** HTML sanitizer không nhất thiết áp một **link target policy** đầy đủ. Renderer nên kiểm tra lại `href`, gán target/rel/referrer theo quy định, và không để người viết tự quyết định attribute điều khiển navigation.

### Tình huống G — CSS background URL được kiểm như external link

User chọn URL background; developer áp validator link tài liệu rồi nối giá trị vào stylesheet.

**Phân tích:** Đây là **CSS resource sink**, không phải anchor navigation. Cần kiểm tra loại ảnh/host và tạo style qua API/allowlist phù hợp, không cho input thành CSS source. Quy tắc `target`/`noopener` không có ý nghĩa đối với `background-image`.

### Tình huống H — Link hợp lệ nhưng user không được xem file

Một link nội bộ `/files/document-987` được tạo đúng route. User thay ID bằng ID của tenant khác.

**Phân tích:** URL syntax/target policy không thay **object-level authorization**. Backend vẫn phải xác minh principal có quyền đọc file 987 và đưa response/content headers theo loại tài nguyên phù hợp.

### Tình huống I — Chatbot trả HTML anchor

Một LLM tạo chuỗi `<a href="...">Xem thêm</a>`. UI muốn đưa thẳng vào `innerHTML` vì đó là nội dung do công cụ nội bộ tạo.

**Phân tích:** Nội dung từ model có thể chịu ảnh hưởng của tài liệu bên ngoài. Không coi HTML model sinh là trusted source. Ưu tiên output có cấu trúc `{label, url, kind}`, parse và validate URL, dựng anchor bằng DOM API hoặc component an toàn, và chọn target/rel theo policy.

## 21. Checklist triển khai link target policy

1. Mọi nguồn liên kết từ request, API, DB, CMS, file, queue và AI đã được xem là **untrusted data** tới khi qua policy chưa?
2. Có phân biệt **internal route**, **approved external docs**, **general user links**, **download** và **CSS resource URL** không?
3. Có dùng URL parser chuẩn thay vì `startsWith`/`includes` hoặc regex tự tách domain không?
4. Scheme được phép có rõ ràng? Có loại bỏ `javascript:`, `data:` và các scheme không phục vụ chức năng không?
5. Hostname có được so sánh chính xác theo dạng canonical và policy quản lý subdomain không?
6. Port, userinfo, relative/path-relative và protocol-relative references có được xử lý theo contract không?
7. Internal destinations có được map từ route keys hoặc đường dẫn thuộc phạm vi ứng dụng không?
8. Có kiểm soát các endpoint redirect để không biến internal host thành cầu nối ra ngoài policy không?
9. `target` có do component chọn theo loại link, không lấy raw từ user HTML hoặc API không?
10. Với `_blank`, có thiết lập `noopener`/`noreferrer`/`referrerpolicy` theo mục đích và các browser cần hỗ trợ không?
11. Với iframe, có giới hạn `_top`/`_parent`/named targets và sandbox flags theo đúng chức năng không?
12. `<base target>`, `<base href>`, `formtarget` và `formaction` có được kiểm soát, không để HTML chưa tin cậy thay đổi không?
13. Nếu link được dựng bằng JavaScript, có tránh `innerHTML` và chỉ gán các thuộc tính DOM đã validate không?
14. Rich HTML/Markdown có sanitizer theo tag/attribute/URL policy và bước link normalization sau đó không?
15. Label của link có được render như text, không ghép thành raw HTML source không?
16. Có tránh đưa một URL đã validate cho navigation sang CSS `url()`, JavaScript, shell hoặc server-side fetch mà không kiểm tra thêm theo context không?
17. Referrer policy có xét đường dẫn/query nhạy cảm và không đặt bearer token vào URL khi có thể không?
18. Các tài nguyên nội bộ, file và route vẫn có server-side authentication/authorization không?
19. Browser test có xác minh `target`, `rel`, opener, referrer và DOM output sau khi render không?
20. Redirect/API tests có gửi những URLs lừa parser, raw targets và ID cross-tenant trực tiếp không?
21. Các failure paths có fail closed, không tự mở raw link như fallback khi parser/sanitizer/popup gặp lỗi không?
22. Policy host/target/referrer có version và được kiểm tra lại khi nội dung cũ được render ở context mới không?

## 22. Kết luận

**Link target policy không chỉ là đặt `target="_blank"` hoặc thêm `rel="noopener"`.** Một thiết kế an toàn phải trả lời cả **đích điều hướng**, **browsing context**, **quan hệ opener**, **referrer** và **quyền đối với tài nguyên được mở**.

Khi triển khai:

- **Parse URL rồi áp policy rõ ràng** cho scheme, hostname, port, path và loại link.
- **Không cho dữ liệu chưa tin cậy điều khiển target**, `rel` hoặc attribute điều hướng khác; dùng component/DOM API có cấu trúc.
- **Dùng `noopener` khi mở tab mới**, bổ sung `noreferrer`/`referrerpolicy` theo yêu cầu riêng tư và UX.
- **Kiểm soát redirect, `<base>`, form target và iframe sandbox** thay vì chỉ xử lý thẻ `a` trong một trang.
- **Giữ tách biệt navigation URL, CSS resource URL và server-side fetch URL**, vì chúng có interpreter và hậu quả khác nhau.
- **Kiểm thử với URL lừa parser, raw HTML, link từ DB/AI và tài nguyên cross-tenant**, bao gồm hành vi browser và server-side authorization.

**Ghi nhớ:** *Một link an toàn là link có địa chỉ, cách mở và quyền sử dụng được ứng dụng xác minh tại đúng ranh giới.* URL có hình thức hợp lệ hoặc một thẻ anchor có `noopener` chưa đủ để kết luận mọi tác động của việc điều hướng đã nằm trong chính sách.
