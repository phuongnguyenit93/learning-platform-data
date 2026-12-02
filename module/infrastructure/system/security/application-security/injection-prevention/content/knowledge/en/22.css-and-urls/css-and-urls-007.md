# Contextual URL encoding

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

- Giải thích **contextual URL encoding**: dữ liệu cần được mã hóa theo vị trí thực sự sử dụng, không có một hàm “escape URL” cho mọi trường hợp.
- Phân biệt **path segment, query key/value, fragment, whole URL**, và URL được nhúng vào **HTML attribute, DOM, JavaScript hay CSS**.
- Sử dụng `URL`, `URLSearchParams` và `encodeURIComponent` trong JavaScript cùng các API tương ứng của Python/Java để tạo URL có cấu trúc.
- Xác định vì sao **percent-encoding không thay scheme/origin allowlist**, quyền truy cập tài nguyên, HTML output encoding, CSS sanitization hoặc bảo vệ SSRF.
- Nhận diện lỗi ghép chuỗi, double-encoding, double-decoding, path traversal, open redirect, URL scheme nguy hiểm và chuyển dữ liệu qua nhiều parser.
- Xây kiểm thử bảo đảm URL giữ nguyên dữ liệu `&`, `?`, `#`, `+`, `/`, `%`, Unicode và không tạo thêm cú pháp ngoài ý định.

Bài thuộc chương **CSS và URL**, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu các lỗi injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở đây, ranh giới chính là **dữ liệu → URL parser**, và ranh giới kế tiếp có thể là **URL → HTML/CSS/JavaScript/DOM parser**. Mỗi bước cần bảo vệ phù hợp với cú pháp của chính nó.

## 1. Vì sao cần URL encoding theo ngữ cảnh?

Giả sử chức năng tìm kiếm nhận:

~~~text
An & Bình? #1
~~~

Nếu ứng dụng nối thẳng thành URL:

~~~js
// CỐ Ý SAI: dữ liệu có thể bị hiểu thành cú pháp URL.
const href = "/search?q=" + userSearchTerm;
~~~

Kết quả:

~~~text
/search?q=An & Bình? #1
~~~

Dấu `&` có thể bị hiểu là ranh giới query parameters; dấu `#` bắt đầu fragment. Những ký tự mang nghĩa nghiệp vụ đã bị coi là **cú pháp điều khiển**.

Cách phù hợp:

~~~js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", "An & Bình? #1");

console.log(url.toString());
// https://app.example/search?q=An+%26+B%C3%ACnh%3F+%231
~~~

Khi dùng `URLSearchParams`, dấu cách được biểu diễn bằng `+` trong form-style query serialization; dấu `&` thành `%26`, dấu `#` thành `%23`. URL parser đọc lại sẽ trả nguyên giá trị dữ liệu.

**Định nghĩa thực dụng:** Contextual URL encoding là **biểu diễn một giá trị như dữ liệu literal ở đúng thành phần URL**, sao cho nó không tự tạo delimiter, field hay cấu trúc mà caller không định cho phép.

## 2. URL có nhiều thành phần

~~~text
https://app.example:443/profiles/u_123?tab=orders&q=An#details
└─┬─┘ └────┬─────┘ └┬┘ └───────┬──────┘ └──────┬───────┘ └──┬───┘
scheme     host     port        path            query       fragment
~~~

| Thành phần | Ví dụ | Rủi ro khi đưa raw input vào |
| --- | --- | --- |
| Scheme | `https:` | Đổi sang protocol ngoài chính sách |
| Host/port | `app.example:443` | Chuyển sang đích ngoài origin được duyệt |
| Path | `/profiles/u_123` | Thêm segment, dot-segment hoặc đổi route |
| Query key | `q` | Chọn tham số nghiệp vụ không được phép |
| Query value | `An` | Dấu `&`, `=`, `#` đổi cấu trúc query |
| Fragment | `#details` | Đổi vị trí điều hướng hoặc trạng thái phía client |
| Whole URL | `https://...` | URL hợp lệ nhưng đích không được phép |

**Origin** của HTTP(S) URL được xác định bởi **scheme, hostname, effective port**. Path/query/fragment không thuộc origin; ngược lại **origin đúng không tự đồng nghĩa người dùng có quyền vào mọi path**.

## 3. Luồng nhiều parser

~~~mermaid
flowchart TD
  U["User, DB, file, API, AI"] --> V["Parse/decode có kiểm soát"]
  V --> Q["Validate schema/range + authorization"]
  Q --> D["Business value thuần dữ liệu"]
  D --> C{"Đặt value ở đâu?"}
  C -->|"Query"| P1["URLSearchParams"]
  C -->|"Path segment"| P2["Validate ID + component encoding"]
  C -->|"Fragment"| P3["Validate/serialize fragment"]
  C -->|"Whole destination"| P4["Parse + scheme/origin policy"]
  P1 --> S["URL serialized"]
  P2 --> S
  P3 --> S
  P4 --> S
  S --> O{"Sink tiếp theo?"}
  O -->|"HTML href"| H["Attribute encoding / template"]
  O -->|"DOM"| DOM["URL property + safe DOM API"]
  O -->|"CSS url(...)"| CSS["Asset allowlist + CSS grammar"]
  O -->|"JavaScript"| JS["Serializer JS/HTML context"]
  O -->|"Redirect/fetch"| R["Destination/network policy"]
~~~

Có ba quyết định **độc lập**:

1. Value nằm ở **thành phần nào của URL** và được serialize thế nào?
2. **Destination URL** có được phép theo scheme/origin/route/resource không?
3. URL hoàn chỉnh được đưa vào **ngôn ngữ đầu ra nào** và cần encoder của ngôn ngữ đó không?

Không gọi một hàm escape duy nhất để thay cho cả ba.

## 4. Ma trận lựa chọn encoder/API

| Dữ liệu được đặt vào | Cách tiếp cận nên dùng | Điều không đủ |
| --- | --- | --- |
| Query value | `URLSearchParams.set` hoặc query builder | `encodeURI(value)` |
| Query key | Key cố định/allowlist, query builder | Nhận tên key tự do |
| Path segment | Validate public ID + component encoding | Nhận raw filesystem path |
| Fragment | Section/fragment policy + URL API | Gán fragment rồi `innerHTML` |
| Whole URL | Parse bằng `URL`, kiểm scheme/origin | Encode nguyên URL bằng `encodeURIComponent` |
| HTML `href`/`src` | URL policy rồi quoted HTML attribute encoding | Chỉ percent-encode query |
| DOM link/image | URL policy, `a.href`/`img.src` | Dựng HTML raw bằng `innerHTML` |
| CSS `url(...)` | Asset registry, CSS class/typed API | `CSS.escape` áp bừa |
| JavaScript source | Tránh nối raw data, dùng serializer theo JS/HTML | HTML escaping chung |
| HTTP redirect | URL destination policy, framework redirect API | Chỉ encode `next` query |
| Server-side fetch | Network allowlist/SSRF controls | URL hợp lệ về cú pháp |

## 5. Percent-encoding là cách biểu diễn, không phải kiểm tra quyền

Percent-encoding thể hiện byte bằng dấu `%` và hai chữ số hexadecimal:

~~~text
Dấu cách trong path component → %20
&                            → %26
#                            → %23
?                            → %3F
/ như dữ liệu của một segment→ %2F
% literal                    → %25
"ì" dưới dạng byte UTF-8     → %C3%AC
~~~

Các encoder thường chuyển Unicode sang **UTF-8**, rồi percent-encode các byte cần thiết. Không phải ký tự nào cũng cần encode ở mọi context; một số dấu là delimiter có vai trò cú pháp khi ở đúng vị trí.

Percent-encoding **không**:

- Bảo mật bí mật hoặc chứng minh nguồn dữ liệu tin cậy.
- Cấp quyền đọc file/record.
- Xác nhận URL scheme/host được phép.
- Ngăn backend decode và dùng dữ liệu như một cú pháp khác.
- Thay HTML attribute escaping, CSS/JS context protection hay SSRF policy.

## 6. `encodeURI` khác `encodeURIComponent`

~~~js
const value = "An & Bình? #1";

console.log(encodeURIComponent(value));
// An%20%26%20B%C3%ACnh%3F%20%231
~~~

`encodeURIComponent` phù hợp cho một **component** vì nó mã hóa nhiều dấu phân cách như `&`, `?`, `#` và `/`. Ngược lại, `encodeURI` giữ nhiều dấu phân cách để URL đã có cấu trúc vẫn giữ chức năng.

~~~js
// Không dùng cho một query value tùy ý:
const unsafe = "/search?q=" + encodeURI(userTerm);

// Không dùng nếu mục tiêu là một whole URL điều hướng:
const wrong = encodeURIComponent(
  "https://app.example/search?q=abc"
);
~~~

Cách ưu tiên với query là `URLSearchParams`. Đối với whole destination, cần parse/validate URL, không chỉ encode.

## 7. Query value: URLSearchParams xử lý từng thành phần

~~~js
const VALID_SORTS = new Set(["recent", "oldest", "relevant"]);

function buildSearchUrl(term, sort) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 120) {
    throw new Error("Invalid term");
  }
  if (!VALID_SORTS.has(sort)) {
    throw new Error("Invalid sort");
  }

  const url = new URL("/search", "https://app.example");
  url.searchParams.set("q", term);
  url.searchParams.set("sort", sort);

  return url.toString();
}
~~~

Ví dụ:

~~~js
const url = new URL(buildSearchUrl("An & Bình? #1", "recent"));

console.log(url.searchParams.get("q"));
// An & Bình? #1

console.log(url.searchParams.get("sort"));
// recent
~~~

`set` thay thế các value của một key, còn `append` thêm value. Nếu backend hỗ trợ repeated query keys, cần quy định hành vi cụ thể; đừng dựa vào sự khác nhau giữa các framework để cấp quyền.

## 8. Dấu cộng và dấu cách trong query

`URLSearchParams` dùng form-style encoding:

~~~js
new URLSearchParams({ q: "An Bình" }).toString();
// q=An+B%C3%ACnh

encodeURIComponent("An Bình");
// An%20B%C3%ACnh
~~~

Cả hai biểu diễn có thể đưa về giá trị khoảng trắng khi được parse đúng. Nhưng dấu cộng literal phải được mã hóa:

~~~js
new URLSearchParams({ q: "C++" }).toString();
// q=C%2B%2B

new URLSearchParams("q=C++").get("q");
// "C  " vì + trong form-encoded query được hiểu là khoảng trắng
~~~

Không nhét một raw string đã có `+` vào constructor nhận **query syntax** nếu ý định là một value. Dùng `set("q", rawValue)`.

## 9. Query key cũng là một quyết định nghiệp vụ

Một anti-pattern:

~~~js
// Query value đã encode nhưng client vẫn quyết định tên key.
const query = userChosenKey + "=" +
  encodeURIComponent(userTerm);
~~~

Nếu backend có các key nhạy cảm như `admin`, `debug` hoặc `role`, việc user tự chọn key có thể gây **parameter confusion**. Nên:

- Định nghĩa keys cố định trong code.
- Nếu cần key động, dùng enum/allowlist business fields.
- Dùng URL builder để serialize.
- Backend xác minh kiểu và repeated keys.
- Authorization theo principal + resource + action, không dựa vào query string hợp lệ.

**Kết luận phần nền tảng:** Encode đúng **value** chưa đủ nếu người dùng vẫn kiểm soát **tên field, cú pháp URL hoặc quyền hành động**.


## 10. Path segment: một giá trị không được tạo segment mới

Giả sử route có dạng `/profiles/{publicId}`. Nếu nối raw input vào path:

~~~js
// KHÔNG NÊN: /, ? và # có thể đổi cấu trúc URL.
const path = "/profiles/" + rawPublicId;
~~~

Với public ID do server cấp, dùng schema hẹp trước khi tạo segment:

~~~js
function buildProfilePath(publicId) {
  if (typeof publicId !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(publicId)) {
    throw new Error("Invalid ID");
  }
  return "/profiles/" + encodeURIComponent(publicId);
}
~~~

`encodeURIComponent` bảo vệ một component; nhưng validation ID mới giới hạn quyền chọn tên tài nguyên. Với tên Unicode/slash theo nghiệp vụ riêng, cần route contract, URL builder và test trên router thật.

## 11. Encoded slash, dot segments và path traversal

Những biến thể cần test:

~~~text
../private
%2e%2e%2fprivate
%252e%252e%252fprivate
a%2fb
~~~

Một request có thể qua **URL parser → reverse proxy → router → handler → filesystem**. Mỗi tầng có thể normalize/decode khác nhau; một validator kiểm biểu diễn A nhưng sink dùng biểu diễn B có thể bị vượt qua.

Biện pháp quan trọng:

1. Client gửi **resource ID**, không gửi raw filesystem path.
2. Server tra metadata theo ID và kiểm owner/tenant/permission.
3. File path thực được xác định trong storage server quản lý.
4. Kiểm symlink, hardlink và TOCTOU theo threat model.
5. Thống nhất chính sách decode giữa proxy/router/handler.
6. Test encoded separators và dot segments trên stack triển khai.

**Percent encoding không phải sandbox filesystem hoặc authorization.**

## 12. URL.pathname không thay validation và quyền

~~~js
const url = new URL("https://app.example/");
const id = "u_123";

if (!/^[A-Za-z0-9_-]{1,48}$/.test(id)) {
  throw new Error("Invalid ID");
}

url.pathname = "/profiles/" + encodeURIComponent(id);
// https://app.example/profiles/u_123
~~~

URL parser còn có quy tắc normalizing path; server/router có thể decode và định tuyến khác. Gán `pathname` không đủ chống traversal nếu value không được validate như business ID.

## 13. Fragment và DOM-based XSS

Fragment nằm sau `#` và thường không được gửi tới HTTP server:

~~~text
https://app.example/docs#introduction
~~~

Khi fragment chỉ là section ID, đặt hợp đồng hẹp:

~~~js
function buildSectionUrl(id) {
  if (typeof id !== "string" ||
      !/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(id)) {
    throw new Error("Invalid section");
  }
  const url = new URL("/docs", "https://app.example");
  url.hash = encodeURIComponent(id);
  return url.toString();
}
~~~

Không vì fragment không tới server mà xem nó là trusted. Tránh:

~~~js
// KHÔNG AN TOÀN: fragment thành HTML source.
preview.innerHTML = location.hash.slice(1);

// Text sink phù hợp nếu chỉ hiển thị chữ:
preview.textContent = location.hash.slice(1);
~~~

Nếu cần decode fragment thành Unicode text, xử lý lỗi percent sequence rồi vẫn dùng text sink; decoder không thay DOM protection.

## 14. Whole URL không phải một component

~~~js
encodeURIComponent(
  "https://partner.example/checkout?order=123"
);
// https%3A%2F%2Fpartner.example%2Fcheckout%3Forder%3D123
~~~

Kết quả không còn dạng absolute URL cần điều hướng. Với **whole destination**, hãy parse URL, validate scheme, origin/host/port, credentials, redirect policy và quyền, rồi serialize kết quả. Khi nhúng vào HTML/CSS/JavaScript, dùng **encoder riêng cho parser bao ngoài**.

## 15. Scheme policy: encoding không chặn destination nguy hiểm

Các scheme dưới đây thường bị cấm trong link nội bộ:

~~~text
javascript:alert(1)
data:text/html,Hello
file:///some/local/path
~~~

Một URL được HTML-escape hoàn hảo vẫn có thể trỏ tới scheme ngoài chính sách. Ví dụ chỉ cho HTTPS same-origin:

~~~js
const APP_ORIGIN = "https://app.example";

function requireInternalUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048 ||
      raw !== raw.trim() ||
      /[\u0000-\u001f\u007f]/.test(raw)) {
    throw new Error("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw, APP_ORIGIN);
  } catch {
    throw new Error("Malformed URL");
  }

  if (url.protocol !== "https:" ||
      url.origin !== APP_ORIGIN ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("Destination not allowed");
  }

  return url.toString();
}
~~~

Đây là một **policy minh họa**. Nếu sản phẩm chấp nhận external links, cần allowlist scheme/host riêng, test redirect chains, privacy và hành vi thực tế.

## 16. Origin là scheme + hostname + effective port

Với origin `https://app.example`:

| Destination | Đánh giá |
| --- | --- |
| `https://app.example/help` | Có thể cho phép |
| `https://app.example:443/help` | Cùng port HTTPS mặc định |
| `http://app.example/help` | Scheme khác |
| `https://app.example:8443/help` | Port khác |
| `https://app.example.attacker.test/help` | Host khác |
| `https://shop.app.example/help` | Subdomain khác |
| `//other.example/help` | Protocol-relative host khác |
| `https://app.example@other.example/path` | Host thực là other.example |
| `javascript:alert(1)` | Scheme không được phép |

Không dùng `startsWith("https://app.example")` để kiểm origin. Với userinfo, URL parser phân biệt username với hostname:

~~~js
const parsed = new URL(
  "https://app.example@other.example/path"
);
console.log(parsed.hostname); // other.example
console.log(parsed.username); // app.example
~~~

Việc parse URL phải dùng library chuẩn, không cắt chuỗi bằng `@` hay `/`. Origin hợp lệ cũng **không tự cấp quyền** với mọi route.

## 17. URL trong HTML href cần hai lớp encoding

Giả sử URL query đã được serialize:

~~~text
https://app.example/search?q=An+%26+B%C3%ACnh&sort=recent
~~~

Trong HTML source, giá trị attribute nên được encode theo **HTML attribute context**:

~~~html
<a href="https://app.example/search?q=An+%26+B%C3%ACnh&amp;sort=recent">
  Xem kết quả
</a>
~~~

- **URL query encoding** giữ dữ liệu `An & Bình` thành một query value.
- **HTML attribute encoding** giữ URL hoàn chỉnh bên trong `href="..."`.

Dùng template autoescape với giá trị đã qua URL policy:

~~~html
<!-- Template source do developer quản lý -->
<a href="{{ approved_href }}">Xem kết quả</a>
~~~

Tên attribute cố định, value được quote; không truyền dữ liệu vào `onclick`, `srcdoc` hoặc tên attribute do client tự chọn.

## 18. DOM URL property tránh phải dựng HTML raw

~~~js
const link = document.createElement("a");
link.href = requireInternalUrl("/help?q=abc");
link.textContent = "Trợ giúp";
document.getElementById("links").appendChild(link);
~~~

DOM property nhận URL string; textContent đưa label vào text node. Nhưng `href` không tự kiểm scheme/origin: `requireInternalUrl` vẫn cần thiết.

Tránh:

~~~js
// KHÔNG AN TOÀN: dữ liệu bị HTML parser diễn giải.
links.innerHTML = '<a href="' + userProvidedUrl + '">Mở</a>';
~~~

Tương tự với ảnh, dùng `img.src = approvedImageUrl` và đánh giá content/asset/privacy policy. HTTPS không tự chứng minh ảnh được cấp phép.

## 19. srcset là grammar danh sách resources

~~~html
<img
  src="/assets/cover-1x.webp"
  srcset="/assets/cover-1x.webp 1x, /assets/cover-2x.webp 2x"
  alt="Ảnh bìa"
>
~~~

`srcset` chứa danh sách URL, dấu phẩy và descriptors. Nếu client được gửi raw string, họ điều khiển **nhiều resource và cấu trúc danh sách**, không chỉ một URL component.

Thiết kế tốt hơn:

- Client chọn image ID hoặc variant ID.
- Server kiểm owner/tenant, loại file và asset storage.
- Ứng dụng xây các candidates từ variants cố định.
- Không cho client quyết định raw comma-separated `srcset`.
- `srcdoc` là HTML document source, không phải URL cần percent-encode.

**Kết luận phần URL/HTML:** Percent-encoding, destination validation và HTML/DOM output encoding xử lý **những ranh giới khác nhau**.


## 20. CSS url(...): URL nằm trong ngôn ngữ CSS

CSS có cú pháp:

~~~css
.banner {
  background-image: url("/assets/banner.webp");
}
~~~

Một ứng dụng cho client quyết định **raw CSS declaration** hoặc một đoạn CSS `url(...)` sẽ mở thêm ranh giới:

- **URL destination:** có được tải tài nguyên này không?
- **CSS parser:** quotes, parentheses, delimiters và escape sequences có thể đổi declaration.
- **Privacy/content policy:** resource bên ngoài có phù hợp không?

Ví dụ nên tránh:

~~~js
// KHÔNG NÊN: người dùng điều khiển toàn bộ CSS.
node.setAttribute("style", userRawStyle);

styleElement.textContent =
  ".banner { background-image: url(" + userUrl + "); }";
~~~

Thiết kế hẹp hơn: cho user chọn **theme/asset ID**, code quyết định CSS class và URL.

~~~js
const CLASS_BY_THEME = Object.freeze({
  default: "banner-default",
  ocean: "banner-ocean",
  sunset: "banner-sunset"
});

function applyTheme(node, theme) {
  if (typeof theme !== "string" ||
      !Object.hasOwn(CLASS_BY_THEME, theme)) {
    throw new Error("Unsupported theme");
  }

  node.classList.remove(
    "banner-default", "banner-ocean", "banner-sunset"
  );
  node.classList.add(CLASS_BY_THEME[theme]);
}
~~~

CSS của các class cố định được viết và review trong stylesheet. Nếu buộc nhận URL ảnh động, phải áp URL policy, CSS serialization theo đúng context và test browser; **encodeURIComponent không phải CSS escaper**.

## 21. CSS.escape chỉ dành cho những mục đích CSS cụ thể

Ví dụ `CSS.escape` có thể hữu ích khi tạo selector từ identifier:

~~~js
const selected = document.querySelector(
  "#" + CSS.escape(userControlledId)
);
~~~

Không suy rằng `CSS.escape(rawCssUrl)` biến raw URL thành một CSS value an toàn, hoặc nó có thể bảo vệ toàn bộ stylesheet.

Với style động, ưu tiên property cố định và **typed value có giới hạn**:

~~~js
function setCardWidth(node, widthPx) {
  if (!Number.isInteger(widthPx) ||
      widthPx < 120 || widthPx > 640) {
    throw new Error("Invalid width");
  }
  node.style.width = widthPx + "px";
}
~~~

Một quyền đặt số pixel không được biến thành quyền gửi CSS source tùy ý.

## 22. JavaScript source là parser khác URL

Khi đặt URL vào inline script:

~~~html
<script>
  // KHÔNG nối raw URL vào source string literal.
  const destination = "RAW_USER_URL";
</script>
~~~

dữ liệu đi qua **HTML parser** (kết thúc phần tử `script`) rồi **JavaScript parser** (quotes, backslashes, tokens). Một URL đã percent-encode không tự bảo vệ hai lớp này.

Giải pháp ưu tiên: trả JSON API và trong JavaScript client dùng URL/DOM APIs. Nếu cần bootstrap JSON trong server-rendered HTML, dùng serializer **đúng JS/HTML context**.

~~~js
function serializeForHtmlScript(value) {
  // Minh họa xử lý dấu < khi nhúng JSON vào script element.
  // Production nên dùng framework serializer đã kiểm chứng.
  return JSON.stringify(value).replace(/</g, "\\u003c");
}

const data = {
  destination: requireInternalUrl("/reports/u_123")
};

const encodedData = serializeForHtmlScript(data);
~~~

Nếu chèn `encodedData` vào script, phải đảm bảo template engine không decode/transform nó theo cách làm mất bảo vệ. Tránh raw inline interpolation khi có lựa chọn JSON endpoint.

## 23. URL nằm trong URL: mỗi lớp mã hóa có lý do

Một link wrapper:

~~~text
https://app.example/redirect?next=<destinationUrl>
~~~

Trong ví dụ này, **whole destination URL** là **query value của URL bao ngoài**.

~~~js
const destination = requireInternalUrl(
  "/dashboard?tab=recent"
);

const wrapper = new URL(
  "/redirect",
  "https://app.example"
);

wrapper.searchParams.set("next", destination);
console.log(wrapper.toString());
~~~

Khi backend lấy `next` bằng query parser, nó nhận lại **destination URL text**. Backend cần validate destination theo redirect policy, không kết luận “đã query encode nên an toàn”.

Mã hóa URL-as-query-value có chủ đích khác với lỗi encode lặp một value do nhầm raw value và serialized text.

## 24. Open redirect: query encoding không xác thực đích

Ví dụ:

~~~text
GET /redirect?next=https%3A%2F%2Fother.example%2F
~~~

Query encoding hoàn toàn hợp lệ, nhưng nếu server chuyển hướng tùy ý tới destination đó, ứng dụng có thể gặp **open redirect**.

Ví dụ Express:

~~~js
app.get("/redirect", (req, res) => {
  const next = requireInternalUrl(req.query.next);
  res.redirect(302, next);
});
~~~

Với code production:

- Xử lý query key lặp, kiểu array/object và empty values.
- Chỉ cho route phù hợp với flow, không mặc nhiên mọi path nội bộ là hợp lệ.
- Validate redirects/callbacks và authorization.
- Không tự nối raw `Location` header từ input.
- Nếu external destinations là tính năng, dùng host/origin allowlist cụ thể và kiểm chuyển hướng qua nhiều bước.

Đây là rủi ro **destination control**, không phải riêng lỗi URL encoding.

## 25. SSRF: URL hợp lệ có thể dẫn server tới tài nguyên bị cấm

Khi backend dùng URL user nhập để **fetch** dữ liệu, cần đánh giá **Server-Side Request Forgery (SSRF)**. Một URL HTTPS hợp lệ không tự có quyền truy cập mạng nội bộ.

Chính sách có thể cần:

- Scheme/hostname/port allowlist theo tính năng.
- Kiểm địa chỉ sau DNS resolution, loopback/private/link-local và mạng đặc quyền.
- Chống DNS rebinding và redirect tới destination khác, theo kiến trúc.
- Egress firewall/proxy và account OS tối thiểu.
- Không chuyển credential hoặc cookie nội bộ cho host không tin cậy.
- Timeout, số redirects, bytes tải, content type và concurrency limits.

Percent-encoding giữ URL structure, nhưng **không xác định host/IP mà server được phép gọi**.

## 26. Decode và canonicalization phải nhất quán

Một giá trị có thể có các biểu diễn:

~~~text
/    → %2F    → %252F
&    → %26    → %2526
.    → %2E    → %252E
~~~

Trong luồng:

~~~text
Client → CDN/proxy → framework router → handler → downstream service
~~~

các lớp có thể decode/normalize khác nhau. Nếu validation kiểm biểu diễn A nhưng sink cuối dùng biểu diễn B, những delimiters có thể xuất hiện trở lại sau khi đã qua kiểm tra.

Hướng phòng vệ:

1. Xác định rõ lớp decode URL/form/JSON.
2. Không tự decode nhiều lần chỉ để tìm “dữ liệu thật”.
3. Validate **business value** sau parse, trước khi sử dụng.
4. Không đưa chuỗi đã percent-encode vào API mong raw value rồi encode lại.
5. Với path/resource, kiểm route và authorization ở backend theo định danh tài nguyên thật.
6. Test cùng reverse proxy/router/version triển khai.

## 27. Double encoding làm sai dữ liệu và tạo ranh giới mới

~~~js
const once = encodeURIComponent("An & Bình");
// An%20%26%20B%C3%ACnh

const twice = encodeURIComponent(once);
// An%2520%2526%2520B%25C3%25ACnh
~~~

Nếu server decode một lần, nó nhận chuỗi vẫn có các ký hiệu `%20`, `%26` thay vì dữ liệu ban đầu; nếu downstream decode thêm, semantics lại thay đổi.

Nguyên tắc:

- Lưu **raw validated business value**.
- Đưa raw query value cho `URLSearchParams`.
- Phân biệt `rawValue`, `serializedComponent`, `wholeUrl` trong tên biến và hợp đồng.
- Chỉ mã hóa theo tầng mới nếu **URL là query value của URL khác** hoặc có yêu cầu tương tự.
- Test round-trip theo parser thật, không đoán bằng chuỗi.

## 28. Unicode và IDN

Với tiếng Việt:

~~~js
const term = "Bình".normalize("NFC");
const url = new URL("/search", "https://app.example");

url.searchParams.set("q", term);

const decoded = new URL(
  url.toString()
).searchParams.get("q");

console.log(decoded === term); // true
~~~

Ngoài percent encoding UTF-8, cần xác định:

- Unicode normalization có được dùng và dùng khi nào?
- Giới hạn kích thước theo bytes/code points/grapheme clusters?
- Public ID là ASCII opaque key hay user-provided Unicode name?
- Control/bidi/zero-width characters có được phép không?
- IDN hostname được canonicalize/Punycode như thế nào?
- URL hiển thị có khác destination thực tế không?

Dùng URL parser chuẩn, test hostname policy cụ thể. Không dựa vào substring của một hostname có Unicode.

## 29. Python: quote và urlencode có ngữ cảnh khác nhau

~~~python
from urllib.parse import quote, urlencode

term = "An & Bình? #1"

query = urlencode({
    "q": term,
    "sort": "recent"
})

url = "https://app.example/search?" + query
print(url)
# https://app.example/search?q=An+%26+B%C3%ACnh%3F+%231&sort=recent
~~~

Với path segment:

~~~python
from urllib.parse import quote

public_id = "u_123"

if not (
    isinstance(public_id, str)
    and 1 <= len(public_id) <= 48
    and public_id.isascii()
    and all(c.isalnum() or c in "_-" for c in public_id)
):
    raise ValueError("Invalid ID")

path = "/profiles/" + quote(public_id, safe="")
~~~

Lưu ý:

- `urlencode` dùng form-style query serialization (dấu cách thường thành `+`).
- `quote(value, safe="")` có thể mã hóa slash nếu là dữ liệu của một segment, nhưng **không bảo vệ path traversal/authorization** thay ứng dụng.
- `urllib.parse.urlsplit` giúp phân tích URL, không tự là scheme/origin/SSRF policy.
- URL dùng trong HTML vẫn cần HTML attribute output encoding.

## 30. Java: URLEncoder thường dành cho form-style query

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String term = "An & Bình? #1";

String queryValue = URLEncoder.encode(
    term,
    StandardCharsets.UTF_8
);

String url = "https://app.example/search?q=" + queryValue;
~~~

`URLEncoder` thường dùng `+` cho khoảng trắng theo `application/x-www-form-urlencoded`. Không dùng nó như **path segment encoder chung** hoặc whole URL validator.

Với Java, ưu tiên URI builder có API phân biệt path segments và query parameters; truyền raw component values theo hợp đồng của builder và test tránh double encoding.

Pseudocode về thiết kế API mong muốn:

~~~text
builder
  .pathSegment("profiles")
  .pathSegment(validatedId)
  .queryParam("q", rawTerm)
  .build()
~~~

Đây không phải chữ ký được bảo đảm của một thư viện Java cụ thể. Dùng API thực của dependency trong dự án và kiểm kết quả trên router/backend.

## 31. Node.js: end-to-end URL construction

Một tính năng tìm kiếm trong profile:

~~~js
const ORIGIN = "https://app.example";

function validateProfileId(id) {
  if (typeof id !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(id)) {
    throw new Error("Invalid ID");
  }
  return id;
}

function validateTerm(term) {
  if (typeof term !== "string") {
    throw new Error("Invalid term");
  }

  const value = term.normalize("NFC");
  if ([...value].length < 1 ||
      [...value].length > 120 ||
      /[\u0000-\u001f\u007f]/u.test(value)) {
    throw new Error("Invalid term");
  }
  return value;
}

function buildProfileSearchUrl(id, term) {
  const publicId = validateProfileId(id);
  const q = validateTerm(term);

  const url = new URL(
    "/profiles/" + encodeURIComponent(publicId),
    ORIGIN
  );
  url.searchParams.set("q", q);

  return url.toString();
}
~~~

Kết quả round-trip:

~~~js
const href = buildProfileSearchUrl("u_123", "An & Bình? #1");
const parsed = new URL(href);

console.log(parsed.pathname);           // /profiles/u_123
console.log(parsed.searchParams.get("q")); // An & Bình? #1
~~~

Code này **không tự thực hiện authorization** cho profile, kiểm filesystem storage hoặc xử lý URL khi đưa vào HTML/DOM/CSS/JS. Chúng là những bước riêng trong ứng dụng.

**Kết luận phần thực hành:** URL builder phải phối hợp với destination validation, output context, authorization và giới hạn tài nguyên.


## 32. Unit test: round-trip query và chống đổi cấu trúc

Với JavaScript `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("giữ đúng query value có &, ?, # và Unicode", () => {
  const term = "An & Bình? #1";
  const url = new URL(buildProfileSearchUrl("u_123", term));

  assert.equal(url.origin, "https://app.example");
  assert.equal(url.pathname, "/profiles/u_123");
  assert.equal(url.searchParams.get("q"), term);
  assert.equal(url.searchParams.has("admin"), false);
  assert.equal(url.hash, "");
});

test("delimiters không sinh tham số hay fragment mới", () => {
  const term = "x&admin=true#fragment";
  const url = new URL(buildProfileSearchUrl("u_123", term));

  assert.equal(url.searchParams.get("q"), term);
  assert.equal(url.searchParams.has("admin"), false);
  assert.equal(url.hash, "");
});

test("dấu cộng literal được giữ nguyên", () => {
  const url = new URL(buildProfileSearchUrl("u_123", "C++"));
  assert.equal(url.searchParams.get("q"), "C++");
});

test("ID không được điều khiển path grammar", () => {
  for (const id of [
    "../admin", "a/b", ".", "..", "a?b", "%2F", ""
  ]) {
    assert.throws(() => buildProfileSearchUrl(id, "hello"));
  }
});

test("type và length validation", () => {
  assert.throws(() => buildProfileSearchUrl(null, "hello"));
  assert.throws(() => buildProfileSearchUrl("u_123", ""));
  assert.throws(() => buildProfileSearchUrl("u_123", "a\nb"));
  assert.throws(() => buildProfileSearchUrl(
    "u_123", "x".repeat(121)
  ));
});
~~~

Các test bảo đảm **raw value → serialized URL → parsed value** đúng ngữ nghĩa. Chúng không chứng minh backend đã kiểm quyền hay HTML/CSS/JS output sink an toàn.

## 33. Unit test: URL destination policy

Với hàm `requireInternalUrl` ở mục 15:

~~~js
test("cho phép HTTPS internal destination", () => {
  assert.equal(
    requireInternalUrl("/help?q=abc"),
    "https://app.example/help?q=abc"
  );
});

test("từ chối scheme hoặc origin ngoài policy", () => {
  for (const raw of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "http://app.example/help",
    "https://app.example:8443/help",
    "https://app.example.attacker.test/help",
    "https://app.example@other.example/",
    "//other.example/help",
    "https://other.example/help",
    "  https://app.example/help  "
  ]) {
    assert.throws(() => requireInternalUrl(raw));
  }
});

test("URL parser chuẩn hóa HTTPS default port", () => {
  assert.equal(
    requireInternalUrl("https://app.example:443/help"),
    "https://app.example/help"
  );
});
~~~

Với chức năng cho phép destinations ngoài ứng dụng, phải định nghĩa chính sách đúng cho tính năng ấy; không áp mặc định same-origin cho mọi sản phẩm.

## 34. Kiểm thử trình duyệt và backend thực tế

Một bộ integration test nên đi từ request đầu vào đến **parser cuối cùng**:

1. Tạo link HTML có `href` chứa nhiều query parameters và `&`; kiểm DOM attribute không bị tách sai.
2. Query value có `&`, `=`, `?`, `#`, `+`, `%`, Unicode; server nhận đúng dữ liệu.
3. Với ID không hợp lệ, backend không được định tuyến sang profile/asset khác.
4. Kiểm URL có `javascript:` hoặc scheme ngoài chính sách bị chặn ngay cả khi HTML escaping đúng.
5. Kiểm fragment không đi vào `innerHTML` hoặc `eval`.
6. Kiểm raw CSS, `srcset`, JS inline interpolation không xuất hiện từ dữ liệu người dùng.
7. Test URL đã serialized khi được đưa qua query builder khác không bị double encode vô ý.
8. Kiểm proxy/router/handler xử lý encoded slash/dot segments nhất quán.
9. Redirect chain không thoát allowlist sau nhiều lượt.
10. Server fetch URL chỉ đi đến network destinations được phê duyệt.
11. URL tới file/record tenant khác bị từ chối dù định dạng hợp lệ.
12. Dữ liệu URL đến từ DB, queue, AI hoặc imported files vẫn được validate ở sink mới.

Test không nên chỉ so chuỗi. Cần quan sát **DOM, HTTP request thực, location header, route selection, quyền tài nguyên và side effects**.

## 35. Ma trận kiểm thử contextual URL encoding

| Ranh giới | Input/case | Kỳ vọng |
| --- | --- | --- |
| Query value | `An & Bình` | Không tạo query key mới |
| Query value | `x=y` | Dấu bằng giữ trong value |
| Query value | `C++` | Dấu cộng literal round-trip |
| Query value | `? # %` | Không đổi fragment/path |
| Query value | Unicode | UTF-8 round-trip đúng |
| Query key | Key không trong allowlist | Từ chối |
| Duplicate keys | `role=user&role=admin` | Backend áp policy |
| Path segment | `u_123` | Một segment hợp lệ |
| Path segment | `../admin` | Từ chối |
| Path segment | `a/b` hoặc `%2F` | Không đổi route |
| Fragment | Section ID hợp lệ | Không thành DOM HTML source |
| Whole URL | HTTPS đúng origin | Chỉ cho phép theo policy |
| Whole URL | HTTP/port khác | Từ chối |
| Whole URL | Host có prefix giống origin | Từ chối |
| Whole URL | `javascript:`, `data:` | Từ chối nếu ngoài policy |
| Whole URL | Userinfo `@` | Không nhầm host |
| HTML `href` | URL có `&` và dấu nháy | Quoted attribute + HTML encoding |
| DOM URL property | URL đã kiểm policy | Không dùng HTML string parser |
| CSS `url(...)` | Input muốn đổi declaration | Không nhận raw CSS |
| `srcset` | Dấu phẩy/descriptor tùy ý | Không điều khiển candidate list |
| JavaScript | URL chứa script-like text | Serializer đúng context |
| Redirect | `next` trỏ host ngoài | Không open redirect |
| Server fetch | Host/IP ngoài policy | Không SSRF |
| Double encode | Chuỗi chứa `%25` lặp | Không làm hỏng raw value |
| Double decode | Encoded separators | Không bypass route/permission |
| Authorization | Profile/asset tenant khác | Từ chối |
| Stored/AI source | URL đã lưu hoặc do AI gợi ý | Không tự tin cậy |

## 36. Những anti-pattern cần phát hiện

| Code/hành vi | Vấn đề |
| --- | --- |
| `"/search?q=" + rawTerm` | Chưa encode query value |
| `encodeURI(rawTerm)` | Giữ reserved delimiters |
| `encodeURIComponent(wholeUrl)` | Sai context whole URL |
| `"/files/" + userPath` | Path/traversal/access control |
| `url.pathname = rawPath` | Không validate route semantics |
| `raw.startsWith("https://app.example")` | Prefix không xác định host |
| Chỉ kiểm `hostname` | Bỏ scheme và port |
| `href="{{ userUrl }}"` mà không URL policy | HTML escaping không chặn scheme |
| `innerHTML = '<a href="' + raw + '">'` | HTML parser có dữ liệu raw |
| CSS `url(...)` nối raw value | CSS grammar bị điều khiển |
| `srcset = rawCandidates` | Client kiểm danh sách resource |
| `location.href = untrustedUrl` | Redirect/destination policy |
| Server HTTP client tải mọi URL | SSRF |
| Decode thêm sau validation | Canonicalization mismatch |
| Encode HTML/URL ngay khi lưu DB | Double encoding và sai context |
| Không kiểm permission sau parse | Authorization failure |
| Tin URL từ AI vì cú pháp hợp lệ | Không có destination/role policy |

## 37. Tình huống tự luyện

**A — Search term có dấu &:** Frontend nối `"/search?q=" + term` với `term="An & Bình"`.

*Phân tích:* Dấu `&` có thể bị query parser xem là delimiter. Dùng `URLSearchParams.set`.

**B — Query value dùng encodeURI:** Dev tin `encodeURI` tương đương `encodeURIComponent`.

*Phân tích:* `encodeURI` giữ nhiều ký tự phân cách; query value cần component encoder hoặc URLSearchParams.

**C — Encode whole URL:** Dev gọi `encodeURIComponent` trên absolute URL trước khi gán href.

*Phân tích:* Đã làm mất cú pháp absolute URL. Parse/validate whole URL, encode riêng các component dữ liệu.

**D — HTML href có scheme nguy hiểm:** HTML autoescape bật nhưng `href` chứa `javascript:...`.

*Phân tích:* HTML escaping không phải URL scheme policy. Cần kiểm destination trước khi render.

**E — Đường dẫn ../private:** Backend percent-encode tên file rồi coi như không thể traversal.

*Phân tích:* Downstream decode/normalize có thể đổi path. Dùng file ID, resource lookup, auth và storage policy.

**F — Query C++ bị đổi nghĩa:** API nối raw `q=C++`, backend đọc hai dấu cộng thành dấu cách.

*Phân tích:* Đây là form-encoding semantics; `URLSearchParams` tạo `C%2B%2B`.

**G — CSS background động:** User gửi nguyên CSS URL vào `url(...)`.

*Phân tích:* Cần policy cả CSS grammar lẫn URL destination. Ưu tiên asset/theme ID và CSS class.

**H — URL đã query encoded nhưng HTML raw:** Code nối chuỗi `href="..."` trực tiếp.

*Phân tích:* Vẫn cần quoted HTML attribute encoding hoặc DOM URL property.

**I — Redirect next sang host khác:** Query đã encode đúng, endpoint không kiểm origin.

*Phân tích:* Open redirect còn tồn tại; URL encoding không cấp quyền destination.

**J — Backend fetch HTTPS bất kỳ:** URL có cú pháp hợp lệ và đã chuẩn hóa.

*Phân tích:* Có thể vẫn là SSRF; cần DNS/IP/redirect/egress network policy.

**K — URL từ AI:** Model gợi ý URL ảnh và CSS, frontend đưa thẳng vào style.

*Phân tích:* AI output không đáng tin. Chỉ nhận asset ID hoặc URL đã qua policy, tránh raw CSS.

**L — Double-decoded path:** Frontend encode, proxy decode một lần, handler decode thêm.

*Phân tích:* Các lớp nhìn những biểu diễn khác nhau. Cần canonicalization contract và backend authorization theo ID thật.

## 38. Checklist cuối bài

- [ ] Biết value nằm ở **path segment, query key/value, fragment hay whole URL**.
- [ ] Query được xây bằng `URLSearchParams`/query builder, không nối raw.
- [ ] Không dùng `encodeURI` cho query value; không encodeURIComponent whole URL một cách máy móc.
- [ ] Query keys cố định/allowlist; repeated keys có policy backend.
- [ ] Path segment theo schema ID, không dùng user-provided raw filesystem path.
- [ ] Đã test encoded slash/dot và quy tắc proxy/router decoding.
- [ ] Input decode/normalize có chủ đích trước validation, không decode lặp ngầm.
- [ ] Không double-encode component đã serialized nếu chỉ có một lớp parser.
- [ ] Whole destination kiểm **scheme, origin/host, port, credentials, redirects**.
- [ ] Không dùng prefix/substring của URL text để xác thực host.
- [ ] Schemes ngoài chính sách như `javascript:`/`data:` bị từ chối.
- [ ] HTML `href`/`src` có name cố định, value quote và HTML attribute encoding.
- [ ] Dùng DOM URL property/textContent thay raw HTML khi phù hợp.
- [ ] `srcset`, CSS `url(...)`, JavaScript source có grammar/policy hoặc serializer riêng.
- [ ] Không coi `CSS.escape` là generic CSS URL sanitizer.
- [ ] Redirect endpoint kiểm destination và quyền của flow.
- [ ] Server-side URL fetch có SSRF/network destination policy, timeouts và quota.
- [ ] Backend kiểm **principal, tenant, resource, action** dù URL đã encode đúng.
- [ ] Dữ liệu URL từ DB, CMS, file, queue, partner, AI vẫn được validate ở sink mới.
- [ ] Có unit test round-trip cho ký tự reserved và Unicode.
- [ ] Có integration/browser tests cho HTML/DOM/CSS/JS và route/redirect.
- [ ] Có regression tests khi nâng version URL builder, framework, proxy hoặc thay URL policy.

## 39. Ghi nhớ

- **Contextual URL encoding** giữ dữ liệu ở **đúng thành phần URL**; không có một hàm escape chung cho mọi vị trí.
- **URLSearchParams** phù hợp với query key/value; **component encoding** phù hợp với thành phần cụ thể; **URL parser + destination policy** dành cho whole URL.
- **Mã hóa URL không cấp quyền truy cập hoặc xác nhận destination.** Vẫn cần kiểm scheme/origin, authorization và redirect/SSRF policy.
- **URL có thể đi qua HTML, DOM, CSS và JavaScript parser.** URL component encoding không thay HTML attribute encoding, CSS policy hoặc JavaScript serialization.
- **Decode/normalize phải nhất quán** giữa browser, proxy, router, server và downstream service; tránh double encoding/decoding làm đổi semantics.
- **Lưu dữ liệu nghiệp vụ ở dạng giá trị**, chỉ encode/serialize tại sink thực sự cần.
- Bảo vệ bền vững kết hợp **schema validation, URL builder, destination allowlist, contextual output handling, authorization và kiểm thử round-trip/end-to-end**.
