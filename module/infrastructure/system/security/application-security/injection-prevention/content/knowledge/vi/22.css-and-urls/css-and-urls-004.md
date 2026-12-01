# JavaScript scheme: Ngăn URL `javascript:` trở thành đường thực thi script

## 1. Khái niệm và ranh giới bảo mật

**JavaScript scheme** thường chỉ **URL scheme `javascript:`**, một dạng URL đặc biệt mà trong một số **ngữ cảnh điều hướng được trình duyệt hỗ trợ**, phần sau dấu hai chấm có thể được xử lý như JavaScript source thay vì địa chỉ tài nguyên thông thường. Ví dụ khái niệm:

~~~text
javascript:alert(1)
~~~

Chuỗi này **không phải địa chỉ HTTP/HTTPS**. Nó có thể mang ý nghĩa **thực thi JavaScript trong browsing context** khi được sử dụng tại một navigation sink phù hợp, hành vi không bị chặn bởi chính sách trình duyệt/CSP và có điều kiện kích hoạt tương ứng. Việc chuỗi xuất hiện trong dữ liệu văn bản, log hoặc query parameter **không tự làm mã chạy**.

Lỗ hổng xuất hiện khi ứng dụng muốn xử lý một **đường dẫn hoặc liên kết do nguồn chưa tin cậy đưa vào**, nhưng lại truyền nguyên nội dung ấy đến một **URL-bearing sink** có thể diễn giải `javascript:` thành mã. Đây là một kiểu ranh giới **data → browser interpreter** thường liên quan tới cross-site scripting (XSS).

Bài thuộc chương **CSS và URL** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, có phạm vi chung là tìm hiểu injection qua SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ đúng ngữ cảnh. Ở đây, trọng tâm là **URL parser, scheme policy, sink cụ thể và cách tránh dữ liệu biến thành hành vi thực thi trong trình duyệt**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `javascript:` với `https:`, `http:`, fragment, relative URL và text chứa cùng ký tự.
2. Giải thích **source → URL parsing → sink → browser behavior** và nhận diện nơi nguy hiểm.
3. Biết rằng một liên kết `<a href>` có thể có ngữ nghĩa khác với `<img src>`, CSS `url()` hay nội dung text.
4. Dùng JavaScript `URL` API và **allowlist scheme/origin/path** phù hợp use case.
5. Giải thích vì sao **HTML escaping, URL encoding, regex blacklist** không thay thế URL scheme validation.
6. Loại bỏ thiết kế `href="javascript:void(0)"` bằng button/link đúng ngữ nghĩa.
7. Kết hợp server-side output encoding, HTML sanitizer, CSP, Trusted Types, authorization và kiểm thử.
8. Phân biệt các rủi ro liên quan như **open redirect, SSRF, CSS injection, XSS và UI redress**.

## 2. URL scheme nghĩa là gì?

Một URL thông thường gồm scheme và các phần khác tùy loại URL:

~~~text
https://docs.example.test/help?topic=security#intro
^^^^^  ^^^^^^^^^^^^^^^^^
scheme authority (host)
~~~

`https:` cho biết cách tài nguyên được truy cập qua HTTPS. Các URL có thể dùng scheme khác như `mailto:`, `tel:`, `data:` hoặc `javascript:`; **mỗi scheme có ngữ nghĩa khác nhau và phụ thuộc API nơi nó được sử dụng**.

Với `javascript:`:

~~~text
javascript:alert(1)
^^^^^^^^^^ ^^^^^^^^
scheme     chuỗi nguồn JavaScript
~~~

Trong ngữ cảnh hỗ trợ, trình duyệt xử lý URL này không giống hành động tải một trang web bằng HTTP. Cụ thể hành vi phụ thuộc **navigation API, phiên bản browser, browsing context, CSP, sandbox và các hạn chế khác**. Một URL `javascript:` trong thuộc tính link có thể trở thành đường chạy script khi người dùng kích hoạt liên kết; đừng suy luận mọi DOM attribute đều thực thi chuỗi đó như nhau.

### 2.1. JavaScript URL không phải lời gọi hàm trong mã nguồn ứng dụng

So sánh:

~~~javascript
// Developer cố định hành động trong code:
showHelp();

// Một string, chưa có hành vi nếu chỉ lưu hoặc hiển thị:
const urlText = "javascript:alert(1)";
document.querySelector("#value").textContent = urlText;
~~~

Ở đoạn thứ hai, `urlText` **chỉ là dữ liệu văn bản**. Nguy cơ xuất hiện nếu sau đó nó đi vào sink có ngữ nghĩa điều hướng/thực thi:

~~~javascript
// RỦI RO: chuỗi do nguồn ngoài quyết định sẽ trở thành link.
anchor.href = urlText;
~~~

Phân tích bảo mật phải chỉ ra **nơi thực sự dùng URL**, không chỉ tìm từ `javascript:` trong repository.

### 2.2. Chuẩn hóa không đồng nghĩa cấp quyền

Các trình duyệt sử dụng cơ chế URL parsing và normalization. Việc scheme viết hoa/thường, khoảng trắng, ký tự điều khiển, encoding hoặc cú pháp host có thể được xử lý khác với phép so sánh string thủ công. Vì vậy, không nên tự suy từ các ký tự ban đầu rằng URL chắc chắn có hoặc không có scheme.

Một ứng dụng nên:

- Parse URL với **parser chuẩn theo đúng ngữ cảnh**.
- Kiểm tra `protocol` đã được parser phân giải.
- Chọn scheme được phép dựa trên **tính năng nghiệp vụ**.
- Khi cần, kiểm tra `origin`, credentials, port, hostname, path và quyền tài nguyên.
- Chỉ đưa URL đã đạt policy đến sink tương ứng.

## 3. Mô hình DOM-based XSS từ URL source đến sink

Một ví dụ thực tế: người dùng chia sẻ đường dẫn cho phép chọn “liên kết trợ giúp” tùy ý.

~~~text
GET /help?next=<untrusted URL>
             |
             v
URLSearchParams(location.search).get("next")
             |
             v
link.href = next
             |
             v
Người xem kích hoạt link
             |
             v
Browser xử lý scheme + CSP/navigation policy
             |
             v
Nếu là javascript: và ngữ cảnh cho phép:
JavaScript có thể chạy ngoài ý định
~~~

~~~mermaid
flowchart TD
    S["Source: query, message, API, CMS, storage"] --> P["URL parser và normalization"]
    P --> D{"Ứng dụng có scheme policy?"}
    D -->|"Không / kiểm tra raw string sai"| U["URL tới navigation-capable sink"]
    U --> N{"Scheme và browser policy"}
    N -->|"javascript: được xử lý như script"| X["XSS / script execution"]
    N -->|"Khác hoặc bị chặn"| O["Điều hướng hoặc từ chối"]
    D -->|"Allowlist theo use case"| V["Kiểm tra https, origin, path, quyền"]
    V -->|"Đạt"| L["Gán URL đã duyệt vào sink"]
    V -->|"Không đạt"| R["Từ chối / fallback an toàn"]
~~~

**Một `javascript:` URL không tự động chạy chỉ vì đã có trong HTML.** Với liên kết thông thường, cần có tương tác như click hoặc một navigation action tương ứng. Ngược lại, không được dựa vào “người dùng phải click” để coi việc cung cấp liên kết thực thi script là an toàn: người tấn công có thể dẫn dụ nạn nhân kích hoạt nội dung, và UI có thể tự điều hướng trong một số luồng.

### 3.1. Những nguồn có thể đưa URL chưa tin cậy vào ứng dụng

| Source | Ví dụ | Ai có thể kiểm soát? |
| --- | --- | --- |
| URL query | `?redirect=...`, `?link=...` | Người tạo hoặc chia sẻ link. |
| URL fragment | `location.hash` | Người tạo link, router. |
| Form | Ô nhập “trang web của tôi” | Người dùng điền biểu mẫu. |
| API/JSON | `profile.website`, `helpLink` | Có thể là dữ liệu do người khác lưu hoặc backend tổng hợp. |
| Database/CMS | Link bài viết, footer, rich text | Biên tập viên, tenant, đối tác. |
| Browser storage | `localStorage.getItem("returnUrl")` | Script cùng origin, state từ phiên trước. |
| Cross-window message | `event.data.url` | Widget/iframe/frame được hoặc chưa xác thực. |
| Markdown/HTML import | Link từ tài liệu tải lên | Tác giả tài liệu hoặc bên gửi nội dung. |

**Dữ liệu từ API do server trả về không có nghĩa URL đã được duyệt.** Backend có thể đang phản hồi một giá trị mà client nhập từ tuần trước; nơi dùng link vẫn cần hiểu đúng hợp đồng.

## 4. `javascript:` trong các ngữ cảnh HTML khác nhau

Không có quy tắc “mọi chỗ nhận URL đều là JavaScript execution sink”. Hãy review từng phần tử/attribute.

| Ngữ cảnh | Ví dụ | Nhận xét bảo mật |
| --- | --- | --- |
| Link navigation | `<a href="javascript:...">` | Một ngữ cảnh có khả năng diễn giải JavaScript URL khi kích hoạt, tùy browser/CSP. |
| Navigation API | `location.assign(untrustedUrl)` | Cần scheme/origin policy; một số ngữ cảnh navigation có thể xử lý `javascript:`. |
| Open window | `window.open(untrustedUrl)` | URL bị người gọi kiểm soát; browser restrictions tùy context, tránh scheme ngoài policy. |
| Form action | `<form action="...">` | Cần giới hạn destination và scheme; nguy cơ gửi dữ liệu sai nơi, semantics khác theo browser. |
| Frame navigation | `<iframe src="...">` | Đặc biệt nhạy cảm với các URL/schemes có thể chứa active content; behavior tùy browser/sandbox/CSP. |
| Image source | `<img src="javascript:...">` | Không nên khẳng định JavaScript URL được thực thi như link; browser hiện đại thường không thực thi script bằng image source. Vẫn cần image URL policy. |
| CSS background image | `background-image: url("javascript:...")` | **Không được mặc định xem đây là đường chạy JavaScript ở browser hiện đại**; xem phần CSS riêng. |
| Text display | `element.textContent = value` | Nội dung được hiển thị như text, không tự tạo link hay chạy JavaScript. |
| Rich HTML | `innerHTML = importedHtml` | Có thể tạo nhiều phần tử và URL-bearing attributes; cần policy/sanitizer cho toàn bộ HTML. |

Điểm mấu chốt: **ngữ cảnh browser và sink** quyết định hành vi. Không dùng một chứng minh “image không thực thi” để kết luận `<a href>` hoặc HTML từ untrusted CMS là an toàn.

### 4.1. Ví dụ HTML link có scheme không được phép

~~~html
<!-- KHÔNG AN TOÀN nếu href đến từ người dùng chưa kiểm tra. -->
<a href="javascript:alert(1)">Mở trợ giúp</a>
~~~

`alert(1)` chỉ là biểu thức minh họa trong môi trường thử nghiệm; mục tiêu là chỉ ra khả năng **URL trở thành nguồn JavaScript**. Trong sản phẩm thật, link trợ giúp cần trỏ tới trang nội bộ hoặc địa chỉ HTTPS được phê duyệt.

### 4.2. Không lẫn với event handler

~~~html
<!-- Cũng rủi ro, nhưng đây là event-handler attribute, không phải URL scheme. -->
<a href="/help" onclick="alert(1)">Trợ giúp</a>
~~~

`onclick` là một **HTML event-handler sink**. `javascript:` là một **URL scheme**. Cả hai có thể dẫn tới script execution tùy chính sách nhưng **cơ chế và cách kiểm soát khác nhau**.

### 4.3. Không lẫn với script tag hoặc eval

~~~javascript
eval(untrustedText);
new Function(untrustedText)();
~~~

Đây là JavaScript code-evaluation sinks, **không cần URL scheme**. Nếu sản phẩm không có lý do chạy mã động, hãy loại bỏ chúng; scheme filtering không giải quyết những sink này.

## 5. `javascript:` trong chương CSS và URL: hiểu chính xác giới hạn

Chương này bao quát **CSS và URL**, nhưng không nên kết luận mọi cú pháp `url(...)` trong CSS có thể chạy mã từ `javascript:`.

### 5.1. CSS url() trong trình duyệt hiện đại

Ví dụ:

~~~css
/* Ví dụ chuỗi không hợp lệ cho mục đích ảnh nền, không khuyến nghị. */
.card {
  background-image: url("javascript:alert(1)");
}
~~~

Trong **các trình duyệt hiện đại**, CSS `url("javascript:...")` trong một thuộc tính như `background-image` **không được thực thi như JavaScript code** theo cơ chế navigation của link. Những thông tin lịch sử về IE proprietary `expression()` hoặc các engine cũ **không nên áp vào trình duyệt hiện đại một cách máy móc**.

Tuy nhiên, **không có nghĩa user-controlled CSS an toàn**. CSS vẫn có thể:

- Điều khiển bố cục, màu, kích thước, lớp phủ → **UI redress/phishing**.
- Làm trình duyệt yêu cầu tài nguyên từ URL bên ngoài với các điều kiện áp dụng → **tracking hoặc rò rỉ thông tin theo ngữ cảnh**.
- Phá layout, che cảnh báo hoặc tạo click target gây hiểu nhầm.
- Tương tác với HTML/DOM hoặc engine xử lý khác (ví dụ HTML-to-PDF renderer) có policy tài nguyên riêng.

**Khuyến nghị:** Nếu chức năng chỉ cần màu/nền/ảnh, dùng **class/theme token, asset ID hoặc URL allowlist**; không nhận nguyên stylesheet/CSS source từ nguồn chưa tin cậy.

### 5.2. Phân biệt CSS URL với HTML link URL

| Cú pháp | Interpreter chính | Phòng vệ chính |
| --- | --- | --- |
| `<a href="...">` | URL/navigation parser | Scheme/destination allowlist, output context, CSP bổ sung. |
| `background-image: url(...)` | CSS parser + resource loader | Asset/URL policy, hạn chế CSS capabilities, resource/network policy. |
| `element.style.backgroundImage` | CSS property parser | Không nhận raw declaration; map asset đã duyệt. |
| `innerHTML` có link và style | HTML parser, rồi URL/CSS subcontexts | Structured rendering hoặc HTML sanitizer + URL/CSS policies. |
| `textContent` | DOM text node | Hiển thị literal; không đưa output trở lại parser khác. |

**Sai lầm thường gặp:** thấy CSS parser có token `url` rồi gộp nó với `location.assign`. Chúng là **hai ngữ cảnh thực thi khác nhau**.

## 6. Vì sao HTML escaping không chặn `javascript:`?

Một developer có thể dùng server-side template:

~~~html
<a href="{{userSuppliedUrl}}">Website</a>
~~~

Template engine được cấu hình HTML-escape sẽ bảo vệ dấu nháy, `<` và `>` khỏi phá cấu trúc attribute trong nhiều tình huống. Nhưng nếu giá trị là:

~~~text
javascript:alert(1)
~~~

thì nó không cần chèn dấu nháy hay thẻ HTML mới. Nó đã là một **URL có scheme không phù hợp**.

| Biện pháp | Bảo vệ được gì? | Không bảo vệ được gì? |
| --- | --- | --- |
| HTML attribute escaping | Giữ dữ liệu không thoát khỏi attribute syntax khi serialize HTML. | Không quyết định scheme có được phép điều hướng hay không. |
| `encodeURIComponent` | Encode một **thành phần** query/path theo vị trí sử dụng. | Không phải hàm chứng thực một URL hoàn chỉnh. |
| `CSS.escape` | Escape selector identifier/fragment theo CSS grammar. | Không có tác dụng như URL scheme allowlist. |
| URL parser | Xác định scheme, host, origin, path đã normalize. | Không tự cấp quyền; cần policy đối với kết quả. |
| Scheme + origin allowlist | Chỉ chấp nhận URL phù hợp tính năng. | Không thay kiểm tra quyền của tài nguyên, redirect và output HTML context. |
| CSP/Trusted Types | Giảm tác động ở những browser/sinks được hỗ trợ. | Không thay thiết kế và validation URL. |

**Phòng vệ đúng phải kết hợp cả hai ranh giới:** encode **đúng khi serialize vào HTML attribute**, và validate **URL semantics theo mục đích sử dụng**.

### 6.1. Không tự decode HTML entity rồi coi là URL đã được duyệt

HTML parser có thể decode entities trong attribute values trước khi đưa giá trị vào DOM. Nếu một lớp kiểm tra dùng raw HTML string còn browser dùng giá trị **sau HTML entity decoding**, hai tầng có thể hiểu khác nhau.

Không xây URL policy bằng phép so sánh raw HTML source. **Parse cấu trúc HTML đúng cách**, lấy URL value theo API của sanitizer/DOM và kiểm tra bằng URL parser ở ranh giới sử dụng.

### 6.2. Không dùng “escape để cho phép mọi scheme”

Một URL `javascript:` không trở thành an toàn chỉ nhờ quote, HTML encode một vài ký tự hoặc đặt vào một biến JavaScript. Nếu ứng dụng không có use case hợp lệ cho scheme đó, **từ chối thẳng** và yêu cầu một scheme được hỗ trợ.

## 7. Anti-pattern: blacklist chuỗi `javascript:`

Một phương pháp không đáng tin cậy là:

~~~javascript
// KHÔNG NÊN: tự lọc theo substring trên raw input.
function looksSafe(rawUrl) {
  return !rawUrl.toLowerCase().includes("javascript:");
}
~~~

Cách này không phân biệt:

- Chuỗi `javascript:` là **scheme** hay chỉ nằm trong path/query/text.
- URL đã được parse/normalize thế nào.
- Các scheme **khác** ngoài `javascript:` có phù hợp tính năng không.
- URL có gửi người dùng đến origin hoặc route trái phép không.
- Input có chứa encoding, ký tự điều khiển hoặc whitespace mà parser xử lý riêng không.

Ví dụ `https://docs.example.test/article?q=javascript%3Aalert` có thể là **địa chỉ HTTPS hợp lệ** và hoàn toàn chỉ chứa một câu hỏi về `javascript:` trong query string. Chặn mọi URL có substring đó sẽ làm hỏng dữ liệu hợp lệ.

Ngược lại, **blacklist một scheme không đủ**, vì nếu tính năng chỉ cho liên kết trợ giúp HTTPS thì tất cả `data:`, `file:`, `blob:`, `ftp:` hoặc scheme không hỗ trợ đều cần được xem xét/từ chối theo policy.

### 7.1. Lựa chọn an toàn: allowlist tích cực

Với tính năng “link tài liệu trợ giúp”, hãy định nghĩa:

~~~text
Allowed scheme: https:
Allowed origins:
  https://docs.example.test
  https://support.example.test
Reject credentials in URL.
Reject URL longer than policy limit.
Optionally restrict path prefixes when product needs.
~~~

Một allowlist **được xác định bởi nghiệp vụ** dễ kiểm thử hơn một blacklist cố đoán mọi dạng URL có thể nguy hiểm.

## 8. JavaScript URL API: kiểm tra scheme và origin đúng cách

API `URL` của JavaScript hỗ trợ parse URL và cung cấp các property như `protocol`, `origin`, `hostname`, `username`, `password`, `pathname` và `searchParams`.

### 8.1. Ví dụ cho phép HTTPS tới các origin cụ thể

~~~javascript
const ALLOWED_HELP_ORIGINS = new Set([
  "https://docs.example.test",
  "https://support.example.test"
]);

function parseHelpUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 2048) {
    throw new TypeError("Invalid help URL");
  }

  let url;
  try {
    // Không có base: yêu cầu caller cung cấp URL tuyệt đối.
    url = new URL(raw);
  } catch {
    throw new TypeError("Malformed help URL");
  }

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported URL scheme");
  }
  if (!ALLOWED_HELP_ORIGINS.has(url.origin)) {
    throw new TypeError("Unapproved URL origin");
  }
  if (url.username !== "" || url.password !== "") {
    throw new TypeError("Credentials in URL are not allowed");
  }

  return url.href;
}

function setHelpLink(anchor, rawUrl) {
  const safeUrl = parseHelpUrl(rawUrl);
  anchor.href = safeUrl;
  anchor.textContent = "Mở hướng dẫn";
}
~~~

Đây là ví dụ policy **chỉ cho HTTPS ở hai origin giả định**, không phải quy tắc bắt mọi sản phẩm phải chỉ dùng hai host này.

**Điểm mạnh:**

1. `new URL(raw)` phân tích URL theo chuẩn API browser, không tự viết regex scheme parser.
2. `url.protocol` đã được parser nhận diện; chỉ `https:` được phép.
3. `url.origin` bao gồm scheme + host + port hiệu lực theo normalization; so sánh với **origin allowlist**.
4. `username` và `password` bị từ chối để tránh URL chứa credentials gây hiểu nhầm hoặc rò rỉ.
5. Gán `href` chỉ xảy ra **sau validation**.
6. Text của link được viết bằng `textContent`, không dùng HTML parsing.

**Giới hạn:** URL parser + allowlist không tự kiểm tra **server-side redirects**, hợp đồng nghiệp vụ cụ thể ở từng path, hoặc liệu nội dung trang đích có đáng tin. Nếu một origin allowlisted có open redirect, ứng dụng có thể dẫn user đi qua đó đến trang ngoài ý muốn. Cần threat model theo hành vi thực tế.

### 8.2. Tại sao không dùng `hostname.includes` hoặc `endsWith` thiếu quy tắc?

~~~javascript
// KHÔNG ĐỦ: kiểm tra chuỗi có thể nhận host không mong muốn.
if (raw.includes("example.test")) {
  anchor.href = raw;
}
~~~

Một URL chỉ **chứa text** “example.test” ở query, path hoặc userinfo không có nghĩa host thuộc domain đó. So sánh `url.origin` với allowlist là phương án rõ ràng cho use case có vài origin cụ thể. Nếu thật sự cần cho cả subdomain, phải viết chính sách so sánh hostname với **ranh giới nhãn DNS** và xử lý port/scheme/IDN đúng cách; **đừng mở rộng policy mặc định nếu sản phẩm không cần**.

### 8.3. URL userinfo và ảo giác “đúng domain”

Một URL có dạng authority:

~~~text
https://docs.example.test@other.example.test/path
~~~

có hostname thực sự là `other.example.test`; phần `docs.example.test` nằm trong **userinfo**. Một phép kiểm tra raw string prefix có thể nhìn sai. `new URL(...)` cung cấp `hostname`/`origin` đã được parser xác định, nên chính sách ở ví dụ sẽ từ chối.

## 9. Internal routes: chỉ chọn đường dẫn bên trong ứng dụng

Nếu ứng dụng chỉ cần điều hướng giữa các màn hình nội bộ, cho người dùng nhập raw absolute URL thường là năng lực **quá rộng**. Ưu tiên **route key → đường dẫn cố định**.

~~~javascript
const ROUTES = Object.freeze({
  home: "/",
  account: "/account",
  help: "/help"
});

function navigateByKey(key) {
  if (!Object.hasOwn(ROUTES, key)) {
    throw new TypeError("Unsupported route");
  }
  location.assign(ROUTES[key]);
}
~~~

Người dùng chỉ chọn `"account"`, không chọn `javascript:` hay origin bên ngoài. **Tuy nhiên**, frontend route allowlist không thay server authorization cho `/account` hoặc các API mà trang ấy gọi.

### 9.1. Nếu phải hỗ trợ relative route có kiểm soát

~~~javascript
function parseInternalRoute(rawPath) {
  if (typeof rawPath !== "string" ||
      rawPath.length === 0 ||
      rawPath.length > 1024) {
    throw new TypeError("Invalid route");
  }

  const base = location.origin; // Origin của app hiện tại.
  const parsed = new URL(rawPath, base);

  if (parsed.origin !== base ||
      (parsed.protocol !== "http:" &&
       parsed.protocol !== "https:") ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new TypeError("External or unsupported route");
  }

  // Nên giới hạn theo route/path thật của ứng dụng.
  const allowedPaths = new Set(["/", "/account", "/help"]);
  if (!allowedPaths.has(parsed.pathname)) {
    throw new TypeError("Unknown route");
  }

  return parsed.pathname + parsed.search + parsed.hash;
}
~~~

`new URL(rawPath, base)` có thể nhận URL tương đối, absolute URL hoặc dạng scheme-relative. Điều kiện origin/policy ngăn nó trở thành đường điều hướng đến scheme không cho phép. Điều kiện path minh họa một **route catalog hẹp**, còn query/hash phải được parse theo hợp đồng riêng ở trang đích.

**Lưu ý production:** Nếu app triển khai dưới reverse proxy, subpath hoặc nhiều origin, cần thiết kế base origin đáng tin theo cấu hình triển khai. Đừng suy rằng `document.baseURI` luôn là base cố định nếu untrusted HTML có thể tác động tới `<base>`.

### 9.2. Phân biệt “internal URL” với “safe action”

Ngay cả một URL cùng origin có thể trỏ đến endpoint nhạy cảm hoặc thay đổi trạng thái. Nếu có action cấp quyền, **phía server phải xác thực actor, target, method và CSRF policy** theo ngữ cảnh. URL cùng origin không phải bằng chứng quyền.

## 10. `javascript:void(0)` là một anti-pattern thiết kế UI

Trong code frontend cũ, có thể gặp:

~~~html
<a href="javascript:void(0)" onclick="openDialog()">
  Mở hộp thoại
</a>
~~~

`javascript:void(0)` thường được dùng để ngăn link điều hướng khi developer chỉ muốn một action JavaScript. Đây là **một thiết kế cần thay**, không phải một bằng chứng tự động có XSS nếu source hoàn toàn cố định và do developer kiểm soát. Tuy nhiên, nó trộn **URL/navigation semantics** với **UI action**, làm code khó review, có thể bị CSP chặn và không dùng đúng semantic HTML.

### 10.1. Sửa bằng button cho hành động

~~~html
<button type="button" id="openDialog">
  Mở hộp thoại
</button>
~~~

~~~javascript
document.querySelector("#openDialog").addEventListener(
  "click",
  () => openDialog()
);
~~~

Đây là cách phù hợp khi phần tử **thực hiện hành động trên trang** thay vì điều hướng. `button` có semantics bàn phím và accessibility tương ứng, còn handler là **hàm cố định do ứng dụng định nghĩa**, không phải code lấy từ URL.

### 10.2. Nếu phần tử dùng để điều hướng, dùng link thực sự

~~~html
<a href="/help">Đọc hướng dẫn</a>
~~~

Một liên kết phải có destination thực sự. Không thay mọi link bằng button nếu mục đích của phần tử là **đi đến một trang**, vì điều đó có thể làm mất hành vi mở tab mới, copy link và accessibility dự kiến.

### 10.3. Tránh chuỗi handler do client chọn

Không thay `javascript:void(0)` bằng một helper kiểu:

~~~javascript
// KHÔNG NÊN: caller chọn mã JS sẽ chạy.
function triggerAction(codeFromRequest) {
  new Function(codeFromRequest)();
}
~~~

Nếu cần chọn action động, dùng **enum/dispatch table allowlist**, cùng quyền actor/target/action:

~~~javascript
const ACTIONS = Object.freeze({
  openHelp: () => openHelpPanel(),
  closeHelp: () => closeHelpPanel()
});

function triggerAction(name) {
  if (!Object.hasOwn(ACTIONS, name)) {
    throw new TypeError("Unsupported action");
  }
  ACTIONS[name]();
}
~~~

## 11. DOM sinks: gán link bằng property khác gán text

Một URL có thể đến từ profile, CMS hoặc message rồi được gán trực tiếp vào DOM:

~~~javascript
// RỦI RO: href có thể nhận javascript: hoặc origin khác.
const externalUrl = profile.website;
document.querySelector("#siteLink").href = externalUrl;
~~~

Đường sửa:

~~~javascript
const link = document.querySelector("#siteLink");
link.href = parseHelpUrl(externalUrl);
link.textContent = "Website đã duyệt";
~~~

Trong code này, `parseHelpUrl` là **policy rất hẹp cho help links**; nếu đang xử lý “website cá nhân” với mọi HTTPS domain, cần một policy khác được đánh giá, không dùng tên hàm gây hiểu nhầm. Điểm chung là **không gán raw URL mà chưa xác định scheme/destination**.

### 11.1. setAttribute không tự an toàn cho mọi attribute

~~~javascript
// Vẫn là URL sink, không phải safe text sink.
link.setAttribute("href", raw);
~~~

`setAttribute("title", text)` có ngữ nghĩa khác `setAttribute("href", url)`. Và `setAttribute("onclick", code)` là một **event-handler sink** khác, không nên dùng với dữ liệu ngoài. **An toàn phụ thuộc tên attribute, data contract và interpreter xử lý value.**

### 11.2. Tránh cho client chọn tên attribute

~~~javascript
// Không nên nếu attrName và value do client tự chọn:
node.setAttribute(attrName, value);
~~~

Nếu mục đích chỉ là thêm tooltip, code chọn `title`; nếu là link, code chọn `href` và áp URL policy; nếu là class/theme, dùng allowlist class. **Client không nên có quyền chọn tùy ý ngữ cảnh interpreter**.

### 11.3. innerHTML có thể tạo link nguy hiểm ngay cả khi không có script tag

~~~javascript
// KHÔNG NÊN: raw HTML từ editor/CMS đi vào HTML parser.
container.innerHTML = cmsHtml;
~~~

Chuỗi HTML này có thể chứa `<a href="...">`, event handlers và các active attributes khác. Việc loại bỏ literal `<script>` không đủ. Nếu thật sự cần rich HTML, dùng sanitizer với chính sách link URL và thẻ/attribute được phép; tốt hơn nữa là lưu **structured document** rồi render bằng DOM API.

## 12. URL query data khác URL destination

Giả sử một website cho phép nhập từ khóa “javascript scheme” rồi điều hướng tới trang tìm kiếm. Nếu bạn xây URL bằng **query parameter API**:

~~~javascript
const searchUrl = new URL("/search", location.origin);
searchUrl.searchParams.set("q", userQuery);
location.assign(searchUrl.href);
~~~

thì `userQuery = "javascript:alert(1)"` chỉ nằm trong **giá trị của query parameter**. Scheme của URL đích vẫn là `http:`/`https:` theo origin của trang. Điều này rất khác với:

~~~javascript
// KHÔNG AN TOÀN: người dùng chọn toàn bộ navigation URL.
location.assign(userQuery);
~~~

**Đừng áp regex cấm từ `javascript` vào mọi input text**. Nếu chức năng là tìm kiếm tài liệu về bảo mật, người dùng hoàn toàn có thể muốn tìm chính chuỗi `javascript:alert(1)` như một câu truy vấn.

### 12.1. encodeURIComponent giải quyết đúng tầng nào?

`encodeURIComponent` phù hợp để encode **một thành phần URL**, nhưng nếu có `URLSearchParams` thì API tự thực hiện serialization theo grammar query. Nó không phải một bộ **kiểm tra scheme** cho URL hoàn chỉnh.

~~~javascript
const u = new URL("/search", location.origin);
u.searchParams.set("q", userQuery);
// Không cần tự encodeURIComponent trước khi gọi searchParams.set.
~~~

Việc encode thủ công trước rồi để `URLSearchParams` encode lại có thể gây **double encoding** và parser mismatch khi backend giải mã.

### 12.2. Khi user nhập một đường link từ bên ngoài

Đây là use case khác. Không đưa toàn bộ input qua `encodeURIComponent` rồi xem như đã làm sạch; hãy **parse thành URL, xác minh scheme/destination**, rồi serialize kết quả đã được duyệt.

## 13. Markdown và CMS: link syntax cũng tạo URL-bearing attributes

Nhiều hệ thống cho phép người dùng nhập mô tả, bài viết hoặc hướng dẫn bằng Markdown:

~~~markdown
[Xem hướng dẫn](https://docs.example.test/help)
~~~

Một Markdown renderer có thể tạo:

~~~html
<a href="https://docs.example.test/help">Xem hướng dẫn</a>
~~~

Nếu người soạn có thể chọn link tùy ý, họ cũng có thể nhập:

~~~markdown
[Liên kết cần chặn](javascript:alert(1))
~~~

**Hành vi thực tế phụ thuộc thư viện Markdown, phiên bản, cấu hình sanitize và browser**. Một số renderer từ chối scheme nguy hiểm; không mặc định parser Markdown nào cũng cho phép hoặc chặn chính xác trong mọi trường hợp.

### 13.1. Markdown là nguồn cấu trúc, không chỉ văn bản

Một Markdown renderer có thể sinh **liên kết, hình ảnh và HTML**. Nếu cho phép raw HTML, bề mặt còn có các thuộc tính sự kiện, iframe và tag khác. Các bước xử lý được đề xuất:

~~~text
Markdown user input
  -> Markdown parser / AST
  -> Link URL policy (scheme, origin, path)
  -> HTML component allowlist / sanitizer
  -> DOM hoặc HTML đã encode theo context
~~~

Với ứng dụng chỉ cần vài kiểu chữ, có thể chuyển từ AST thành **DOM nodes cố định**, giữ label ở dạng text node và kiểm tra URL tại node link/image. Không cần để user soạn toàn bộ HTML.

### 13.2. Tách policy cho link và hình ảnh

| Loại | Sink thường gặp | Policy nên cân nhắc |
| --- | --- | --- |
| Link trợ giúp | `a[href]` | HTTPS tới các origin tài liệu được duyệt. |
| Link hồ sơ ngoài | `a[href]` | HTTPS với scheme filtering, thông báo link ngoài nếu cần. |
| Link liên hệ | `a[href]` với `mailto:`/`tel:` | Chỉ cho nếu use case cho phép, validate contact. |
| Ảnh | `img[src]` hoặc CSS background image | Asset catalog hoặc HTTPS image origin, type/size limits. |
| Media embed | `iframe[src]` | Origin allowlist, sandbox/permissions/resource policy. |

Một scheme hợp lệ ở **link liên hệ** không tự hợp lệ cho **iframe, image hoặc form action**. Mỗi sink có ngữ nghĩa khác nhau.

### 13.3. URL hợp lệ chưa chắc là URL được phép

Một link có scheme `https:` vẫn có thể trỏ sang trang ngoài chính sách, trang phishing hoặc API chứa dữ liệu riêng tư. Nếu tính năng là “mở trang hướng dẫn”, nên giới hạn origin/path thay vì chỉ chặn `javascript:`. Nếu người dùng tự tạo bài viết liên kết ra ngoài, cần xác định rõ **policy dành cho external links**.

## 14. CSS injection và CSS `url()`: giới hạn thực tế

Ở các trình duyệt hiện đại, `background-image: url("javascript:...")` **không phải một đường chạy JavaScript tương đương `<a href="javascript:...">`**. Không nên đưa lời khẳng định lỗi thời về các engine cũ vào hướng dẫn bảo vệ trình duyệt hiện tại.

Tuy vậy, cho user tùy chỉnh raw CSS vẫn có thể gây:

- **CSS injection:** dữ liệu đổi ngữ pháp CSS, chọn thêm property hoặc selector không dự kiến.
- **UI redress:** che thông báo, giả lập nút và thay đổi bố cục.
- **Resource request/tracking:** tải ảnh/font qua URL bên ngoài theo điều kiện browser/CSP.
- **Hiệu năng hoặc khả năng truy cập:** selector/layout/animation phức tạp ảnh hưởng trải nghiệm.
- **Rủi ro renderer khác browser:** PDF/email engine có thể có resource capabilities riêng.

### 14.1. Tránh nối user input vào stylesheet

~~~javascript
// KHÔNG NÊN: raw string trở thành CSS declaration.
styleElement.textContent =
  ".card { background: url(" + userValue + "); }";
~~~

Bất kể `javascript:` có thực thi hay không, đây vẫn là đường **dữ liệu → cú pháp CSS**. Nếu chức năng chỉ yêu cầu màu hoặc ảnh nền, tránh CSS source động.

### 14.2. Theme token / asset catalog

~~~javascript
const THEMES = new Set(["light", "dark", "contrast"]);

function setTheme(root, theme) {
  if (!THEMES.has(theme)) {
    throw new TypeError("Unsupported theme");
  }

  root.classList.remove(
    "theme-light", "theme-dark", "theme-contrast"
  );
  root.classList.add("theme-" + theme);
}
~~~

~~~css
.theme-light { background-color: #ffffff; color: #111111; }
.theme-dark { background-color: #111111; color: #ffffff; }
.theme-contrast { background-color: #000000; color: #ffff00; }
~~~

User chỉ chọn **tên theme thuộc allowlist**, không chọn CSS property, URL hoặc selector bất kỳ. Với ảnh nền, nên map asset ID sang URL do ứng dụng quản lý trong stylesheet hoặc component cố định.

### 14.3. CSS.escape không phải URL validator

`CSS.escape` giúp bảo vệ **identifier fragment** khi dựng CSS selector. Nó không phải hàm kiểm tra `javascript:` hoặc hostname, và không biến một URL chưa tin cậy thành CSS value an toàn. Chọn giải pháp theo **đúng interpreter**: CSS selector, CSS declaration hoặc URL/navigation.

## 15. Server-side HTML: attribute escaping và scheme filtering

Một mẫu HTML có thể chứa:

~~~html
<a href="{{userWebsite}}">Website</a>
~~~

Nếu template engine autoescape đúng HTML attribute context, nó giúp ngăn giá trị phá cấu trúc attribute. Nhưng `javascript:alert(1)` vốn **không cần phá attribute** để được hiểu là một scheme.

Quy trình an toàn cần cả hai:

1. **Parse và validate URL semantics** khi giá trị được chấp nhận hoặc sắp đưa tới sink.
2. **Encode theo HTML attribute context** khi serialize vào HTML, hoặc dùng DOM property assignment sau validation.

### 15.1. Data-first thay raw string concatenation

Nếu API trả:

~~~json
{
  "displayName": "Alice",
  "helpUrl": "https://docs.example.test/about"
}
~~~

frontend có thể:

~~~javascript
function renderHelpCard(target, model) {
  const section = document.createElement("section");
  const label = document.createElement("span");
  label.textContent = model.displayName;

  const anchor = document.createElement("a");
  anchor.href = parseHelpUrl(model.helpUrl);
  anchor.textContent = "Hướng dẫn";

  section.append(label, anchor);
  target.replaceChildren(section);
}
~~~

Ở đây `parseHelpUrl` là hàm allowlist ở phần 8. **Tên link và destination đều có contract riêng**. Nếu chương trình bắt buộc build HTML string ở server, vẫn cần HTML escaping tại nơi serialize, không nối raw string từ dữ liệu ngoài.

### 15.2. HTML entity decoding và normalization

HTML parser có thể giải mã entities trong attribute value trước khi trình duyệt xem xét URL. Nếu một tầng lọc raw HTML source, còn browser parse entity và URL normalization ở tầng khác, hai phía có thể hiểu khác nhau.

Đừng tìm/xóa `javascript:` bằng regex trên HTML source. Nếu cho phép HTML người dùng, hãy dùng **HTML parser/sanitizer đúng ngữ cảnh** và **URL policy** cho những attribute hợp lệ.

## 16. Sanitizer cho rich HTML: kiểm soát URL-bearing attributes

Nếu thật sự cần nhận HTML từ CMS/WYSIWYG editor, HTML sanitizer được bảo trì có thể loại thẻ và attribute nguy hiểm theo policy. Ví dụ minh họa với DOMPurify:

~~~javascript
import DOMPurify from "dompurify";

function sanitizeArticleHtml(raw) {
  if (typeof raw !== "string" || raw.length > 10000) {
    throw new TypeError("Invalid HTML");
  }

  return DOMPurify.sanitize(raw, {
    USE_PROFILES: { html: true },
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href"]
  });
}
~~~

Đoạn này chỉ minh họa **thẻ và attribute allowlist hẹp**. Việc cho phép `href` còn phụ thuộc **URL scheme policy của sanitizer** ở phiên bản/cấu hình tương ứng. Nếu sản phẩm muốn chỉ nhận help links ở hai origin cụ thể, cần **origin allowlist bổ sung**, tốt nhất qua AST/DOM processing hoặc hook đã được kiểm chứng.

**Không tùy tiện tự viết một regex “an toàn” cho mọi HTML/URL syntax.** Không nên tự bật các chế độ cho phép mọi URI hoặc unsafe attributes chỉ vì content hợp lệ bị từ chối.

### 16.1. Đừng nối raw HTML sau khi sanitize

~~~javascript
// KHÔNG NÊN: giá trị mới chưa tin cậy nối sau sanitizer.
container.innerHTML =
  sanitizeArticleHtml(cmsHtml) +
  "<p>" + userCaption + "</p>";
~~~

Sửa bằng DOM construction cho caption:

~~~javascript
const caption = document.createElement("p");
caption.textContent = userCaption;
container.append(caption);
~~~

Nếu dùng `innerHTML` cho phần rich text đã sanitize, cần xem cả **Trusted Types enforcement** và rủi ro các phép biến đổi sau sanitize. Nếu chỉ cần text, dùng `textContent` vẫn tốt hơn.

### 16.2. Structured content là lựa chọn mạnh hơn

Thay vì cho editor nhập HTML tùy ý:

~~~json
{
  "blocks": [
    {"type": "text", "value": "Đọc "},
    {"type": "link", "label": "hướng dẫn", "target": "help"}
  ]
}
~~~

Ứng dụng map `target="help"` sang `/help` hoặc origin được phê duyệt, tự tạo `<a>` và dùng text node. Cách này không cho editor chọn scheme hoặc HTML grammar.

## 17. CSP giúp giảm tác động của JavaScript URLs

**Content Security Policy (CSP)** giới hạn nguồn script và nhiều capability khác của trình duyệt. Trong các ngữ cảnh/browser hỗ trợ, `javascript:` URL được coi là một dạng **inline script execution** chịu giới hạn của `script-src` và chính sách áp dụng.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
~~~

Đây là **policy minh họa**, không phải cấu hình production hoàn chỉnh. Nếu `script-src` không cho `'unsafe-inline'` và browser thực thi policy phù hợp, nhiều hành vi thực thi JavaScript URL từ link sẽ bị chặn.

**Không nên thêm `'unsafe-inline'` chỉ để một nút `href="javascript:void(0)"` hoạt động trở lại.** Sửa cấu trúc giao diện: `button` có event listener trong script được cấp quyền.

### 17.1. Những chính sách CSP liên quan

| Directive | Vai trò |
| --- | --- |
| `script-src` | Hạn chế nguồn/cách thực thi script, gồm inline JS theo policy. |
| `base-uri` | Hạn chế khả năng thiết lập base URL cho relative resource resolution. |
| `form-action` | Hạn chế đích gửi form. |
| `img-src` | Giới hạn một số nguồn ảnh. |
| `font-src` | Giới hạn nguồn font. |
| `style-src` | Giới hạn nguồn style và một số inline style. |
| `frame-src` / `frame-ancestors` | Kiểm soát các chiều embedding khác nhau. |

Không có directive nào trong bảng tự **xác thực role/tenant, cho phép hay từ chối một path theo nghiệp vụ**, hoặc thay thế scheme/origin parsing.

### 17.2. Report-Only và kiểm chứng browser

Nếu ứng dụng có legacy inline handlers, triển khai CSP có thể cần giai đoạn Report-Only để tìm các điểm phụ thuộc code string-evaluation. Sau đó chuyển sang enforcement, kiểm thử browser mục tiêu. Báo cáo CSP có thể chứa URL/referrer liên quan dữ liệu cá nhân: **giới hạn thông tin ghi log**.

## 18. Trusted Types không phải validator cho mọi link

**Trusted Types** hỗ trợ giảm truyền raw strings vào một tập DOM injection sinks như các sink HTML/script ở những browser hỗ trợ enforcement. Nó yêu cầu giá trị qua policy như `TrustedHTML` hoặc `TrustedScriptURL` tùy sink và API.

Nhưng không nên mặc định:

- Trusted Types sẽ tự từ chối mọi `anchor.href = "javascript:..."`;
- một policy tạo TrustedHTML yếu có thể thay URL allowlist nghiệp vụ;
- việc DOM sink nhận giá trị “trusted” đồng nghĩa người dùng có quyền với resource;
- CSP/Trusted Types có hỗ trợ và coverage giống nhau ở mọi trình duyệt.

**Chiến lược phối hợp:** URL parser + scheme/origin allowlist cho link; sanitizer hoặc structured rendering cho HTML; CSP/Trusted Types làm lớp bảo vệ bổ sung ở những sink áp dụng.

## 19. Scheme khác: không chỉ cấm riêng `javascript:`

Nếu tính năng chỉ cho phép HTTPS, phải từ chối **mọi scheme không nằm trong allowlist**, không chỉ một chuỗi.

| Scheme | Use case thường gặp | Quyết định chính sách |
| --- | --- | --- |
| `https:` | Web link | Cho phép khi đúng origin/path, permissions và destination policy. |
| `http:` | Web không TLS | Từ chối nếu sản phẩm yêu cầu HTTPS. |
| `javascript:` | Script thông qua URL ở ngữ cảnh navigation hỗ trợ | Không cấp từ untrusted links; dùng code action cố định. |
| `data:` | Nội dung nhúng trong URL | Xem MIME/type và sink; không cho rộng vào navigation/iframe. |
| `blob:` | Blob resource, preview file | Đánh giá nguồn tạo blob, content type, lifetime, sandbox. |
| `file:` | Tài nguyên file | Thường từ chối trong web app thông thường. |
| `mailto:` | Soạn email | Chỉ cho phép trong contact link feature, validate contact. |
| `tel:` | Gọi điện | Chỉ nếu sản phẩm yêu cầu và kiểm tra số theo contract. |
| Scheme tùy biến | Deep link tới app khác | Đánh giá riêng, allowlist rõ, không tự chấp nhận. |

### 19.1. data và blob phụ thuộc nơi nhúng

`data:` có thể mang HTML, hình ảnh hay kiểu dữ liệu khác. Một loại content có hành vi khác khi được đặt trong `<img>` so với iframe/navigation. `blob:` cũng không tự chứng minh tài nguyên an toàn nếu nguồn blob hoặc nơi hiển thị có khả năng thực thi. Phải kiểm tra **scheme + MIME + sink + browser behavior**.

### 19.2. Cho email hoặc phone links theo từng field

Một trường “website chính thức” có thể yêu cầu HTTPS; một trường “email liên hệ” có thể cho `mailto:`. Đừng xây một hàm `isSafeUrl` chung chung cho mọi component. Tên và chính sách hàm nên thể hiện **use case cụ thể** như `parseHelpUrl`, `parseContactLink` và `parseAvatarUrl`.

## 20. Open redirect, SSRF và UI redress: những rủi ro liền kề

### 20.1. Open redirect khác với JavaScript-scheme XSS

~~~text
https://app.example.test/redirect?next=https://untrusted.example.test
~~~

Nếu server/frontend redirect không giới hạn destination, người dùng có thể bị dẫn đến trang ngoài chính sách. Đây là **open redirect** khi thiếu kiểm soát. Nó **không tự đồng nghĩa script execution**, nhưng có thể góp phần phishing hoặc vượt quy tắc liên kết.

Ngay cả origin HTTPS nằm trong allowlist cũng có thể có endpoint redirect tới nơi khác; tùy use case cần kiểm tra redirect chain, chỉ cho route catalog hoặc cảnh báo link ngoài.

### 20.2. SSRF chỉ xuất hiện khi backend fetch URL

Nếu user nhập URL cho service tải metadata, ảnh hoặc HTML-to-PDF, giá trị được đưa đến **HTTP client của server**, không phải browser navigation. Khi đó cần SSRF controls: scheme, DNS/IP/resolution, redirect, network ACL và quyền process. Không khẳng định backend HTTP client “thực thi `javascript:` như browser”; interpreter khác nhau.

### 20.3. CSS UI redress cũng cần đánh giá

CSS do user kiểm soát có thể che cảnh báo, tạo layout giả hoặc điều chỉnh vị trí nút. Đây có thể là **UI redress** ngay cả khi JavaScript URL trong CSS không thực thi. Dùng component/theme catalog, giới hạn CSS capabilities và kiểm tra output ở browser/PDF client thực tế.

## 21. Framework frontend: text escaping khác URL policy

Text interpolation an toàn mặc định trong nhiều framework không có nghĩa mọi URL binding được nghiệp vụ cho phép.

### 21.1. React

~~~jsx
function HelpLink({ inputUrl }) {
  const approved = parseHelpUrl(inputUrl);
  return <a href={approved}>Xem hướng dẫn</a>;
}
~~~

Framework có thể áp một số guardrails với URL tùy phiên bản, nhưng **ứng dụng vẫn cần kiểm soát origin/path/scheme theo use case**. Nếu `inputUrl` đến từ API/route/user profile, không bỏ qua validation chỉ vì prop đã qua JSX.

### 21.2. Vue

~~~vue
<template>
  <a :href="approvedHelpUrl">Xem hướng dẫn</a>
</template>
~~~

`approvedHelpUrl` phải được tạo từ một URL policy, không copy raw query. Với `v-html` hoặc WYSIWYG data, cần thêm HTML sanitizer/structured renderer.

### 21.3. Angular

Angular xử lý một số binding context với sanitizer tích hợp, nhưng các API **bypass trust** có thể khiến dữ liệu chưa tin cậy được coi là an toàn. Không gọi các phương thức bypass như `bypassSecurityTrustUrl` trên raw user URL để tắt cảnh báo. Kiểm tra phiên bản/framework và destination policy độc lập.

### 21.4. Svelte và thư viện khác

Một thuộc tính `href`, `window.open` hoặc raw HTML feature có thể tiếp nhận giá trị qua props/stores. Khi review, theo dõi **source → state → component → URL sink**. Router/link helpers có thể parse URL nhưng không tự biết **origin nào doanh nghiệp phê duyệt**.

## 22. Ma trận kiểm thử scheme, normalization và ngữ cảnh

| Ca thử | Input / vị trí | Mong đợi |
| --- | --- | --- |
| HTTPS hợp lệ | `https://docs.example.test/help` | `parseHelpUrl` chấp nhận. |
| Origin không được phép | `https://other.example.test/help` | Từ chối. |
| URL chứa userinfo | `https://docs.example.test@other.example.test/path` | Từ chối; parser thấy host thực. |
| JavaScript scheme | `javascript:alert(1)` | Từ chối trước `href`/navigation. |
| Viết hoa scheme | `JaVaScRiPt:alert(1)` | Từ chối sau URL parsing. |
| Scheme không hỗ trợ | `data:`, `file:`, `ftp:` | Từ chối theo allowlist HTTPS. |
| Relative URL | `/help` gửi vào hàm chỉ nhận absolute URL | Từ chối, xử lý bằng internal route policy khác. |
| Scheme-relative | `//other.example.test/path` | Không vượt internal origin check. |
| Chuỗi trong query | `https://docs.example.test/help?q=javascript%3A` | Không từ chối chỉ vì keyword ở query, nếu policy đích cho phép. |
| Tên miền trong userinfo | `https://docs.example.test@other.example.test/` | Không dùng raw prefix check. |
| Chuỗi trông giống HTML entity | URL nằm trong HTML attribute/Markdown | HTML parser và URL policy xử lý đúng tầng. |
| Giá trị quá dài | Hàng nghìn ký tự | Từ chối theo field limit. |
| Asset từ CSS | `url(javascript:...)` trong background | Không gán nhãn browser JS execution nếu không chứng minh; kiểm tra CSS/resource policy. |
| Markdown link | User soạn link `javascript:` | Renderer không tạo link thực thi ngoài policy. |
| CSP test | Link script trong test fixture | Policy phù hợp chặn trong browser hỗ trợ; không bỏ URL validation. |
| Cross-tenant | Link nội bộ chọn resource tenant khác | Backend từ chối bằng authorization. |
| Redirect | Allowed origin dẫn tới external page | Chính sách redirect chain/notification được thực thi. |

### 22.1. Unit test hàm URL allowlist

~~~javascript
function mustReject(input) {
  let didReject = false;
  try {
    parseHelpUrl(input);
  } catch (error) {
    if (error instanceof TypeError) didReject = true;
  }
  if (!didReject) {
    throw new Error("URL should have been rejected");
  }
}

function testHelpUrlPolicy() {
  const good = parseHelpUrl("https://docs.example.test/help");
  if (good !== "https://docs.example.test/help") {
    throw new Error("Unexpected normalization");
  }

  for (const bad of [
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    "data:text/html,hello",
    "https://other.example.test/help",
    "https://docs.example.test@other.example.test/help",
    "/help",
    "//other.example.test/help"
  ]) {
    mustReject(bad);
  }
}
~~~

Test này kiểm tra **policy function**, không cần thực thi JavaScript URL. Nên thêm integration test với browser thực tế để xác minh link DOM, CSP enforcement và các đường đi từ CMS/Markdown.

### 22.2. Text chứa `javascript:` vẫn là dữ liệu hợp lệ

~~~javascript
function testSearchQueryIsData() {
  const query = "javascript:alert(1)";
  const url = new URL("/search", "https://app.example.test");
  url.searchParams.set("q", query);

  if (url.protocol !== "https:") {
    throw new Error("Scheme changed");
  }
  if (url.searchParams.get("q") !== query) {
    throw new Error("Query changed");
  }
}
~~~

Đây là ví dụ **tránh false positives**: người dùng có thể tìm kiếm về một URL scheme mà không điều hướng tới scheme đó.

### 22.3. Browser test phải kiểm tra chính sách thực, không chỉ không thấy alert

Trong Playwright hoặc browser test harness, có thể đưa một URL không được phép vào fixture, rồi kiểm tra:

- Link **không tồn tại** hoặc chỉ có `href` đã được allowlist.
- Không có navigation/event ngoài ý định khi tương tác.
- Browser enforcement của CSP đúng như cấu hình và đúng target browser.
- URL trong Markdown/HTML rich text được xử lý theo sanitizer.
- Dữ liệu text chứa `javascript:` vẫn hiển thị nguyên vẹn qua `textContent`.
- Không có tác dụng phụ với route, authz hoặc tài nguyên của tenant khác.

Không thử nghiệm tác động trên hệ thống không được phép; dùng fixture cô lập và dữ liệu giả.

## 23. Quy trình code review

Một reviewer có thể theo sơ đồ:

~~~text
Input source (URL / form / CMS / API / DB / postMessage)
       |
       v
Parse URL theo contract
       |
       v
Scheme allowlist + destination/origin/path checks
       |
       v
Authorization cho action/resource nếu cần
       |
       v
HTML attribute encoding / DOM property assignment
       |
       v
Browser navigation hoặc resource loading
       |
       v
CSP / monitoring / regression tests
~~~

Những câu hỏi quan trọng:

1. Input là **URL destination** hay chỉ là **text/query** chứa chữ giống URL?
2. Source có thể bị người dùng khác hoặc editor ít quyền thay đổi không?
3. Có parse bằng `new URL` thay vì regex/raw string prefix?
4. Có kiểm tra `protocol` chính xác và allowlist các schemes thực sự cần không?
5. Có kiểm tra origin, credentials, port, path và redirect theo hợp đồng không?
6. Link được serialize với HTML escaping và không có raw `innerHTML` không?
7. CMS/Markdown có tạo URL-bearing attributes qua một renderer khác không?
8. Có khác biệt giữa link, image, iframe, form, CSS image và server-side fetch không?
9. `javascript:void(0)` có thể thay bằng semantic button không?
10. CSP/Trusted Types có thực sự enforce ở browser mà sản phẩm hỗ trợ không?
11. Có kiểm tra stored links ở database khi thay đổi scheme policy không?
12. Server có thực thi authorization với resource mà URL tham chiếu không?

**Khi sửa một sink, hãy kiểm tra tất cả đường gọi dùng chung helper**. Một URL được validate ở controller A chưa đảm bảo worker B hoặc component C tái sử dụng nó trong ngữ cảnh khác.

## 24. Những ngộ nhận phổ biến

**“Mọi chuỗi chứa javascript: đều là XSS.”** Không. Chuỗi nằm trong text hoặc query parameter không tự là scheme của URL điều hướng.

**“HTML escaping đã giải quyết href.”** Không. Nó giữ cấu trúc HTML, không quyết định scheme có được phép thực thi hay không.

**“Chỉ cần encodeURIComponent cả URL.”** Không. Đây là encoder cho URL component; không phải một bộ kiểm tra scheme.

**“Regex chặn literal javascript: là đủ.”** Không. Phải để URL parser phân giải scheme, đồng thời có allowlist origin/path và xử lý normalization.

**“CSS background-image: url(javascript:...) chạy JS như href.”** Không phải mô hình hoạt động của browser hiện đại. CSS có những rủi ro khác, không nên gán nhãn sai.

**“Mọi src giống href.”** Không. Image, iframe, script và navigation URL có sink semantics khác nhau.

**“javascript:void(0) là cách chuẩn để làm nút.”** Không nên. `button` có event listener là semantic UI phù hợp hơn.

**“CSP thay URL validation.”** Không. CSP giảm tác động ở một số trường hợp, không xác thực destination, authorization hoặc mọi browser.

**“Trusted Types tự kiểm tra anchor.href.”** Không nên coi nó là scheme validator tổng quát.

**“URL HTTPS tự an toàn.”** Origin lạ, redirect/phishing, tracking hoặc backend SSRF vẫn có thể là vấn đề.

**“Markdown chỉ chứa text.”** Markdown parser có thể sinh HTML links; cần policy cho link destination và raw HTML.

**“Sanitizer quyết định mọi link có quyền.”** Sanitizer chỉ nhắm tới HTML safety; business permissions thuộc ứng dụng.

**“Nếu test không chạy alert thì không có nguy cơ.”** Phải kiểm tra đúng sink/context, CSP enforcement, link destinations và side effects.

## 25. Checklist trước khi merge

1. **Source inventory:** URL từ query, form, CMS, database, Markdown, API, storage, message?
2. **Type/usage:** Text hiển thị hay URL để điều hướng/tải resource?
3. **Parser:** Dùng URL API phù hợp với base/absolute URL contract?
4. **Scheme:** Có allowlist tích cực, mặc định từ chối `javascript:` cho user links?
5. **Origin/path:** Có giới hạn rõ theo mục đích nghiệp vụ?
6. **Credentials/port:** Có từ chối hoặc quy định rõ URL userinfo và port?
7. **String semantics:** Có phân biệt chữ `javascript:` ở query với scheme?
8. **HTML escaping:** Có encode đúng attribute context khi render phía server?
9. **DOM:** `href` chỉ nhận URL đã duyệt, label dùng text node?
10. **CSS:** Có dùng theme/asset allowlist thay raw CSS từ user?
11. **Markdown/rich text:** Parser/sanitizer có kiểm tra link schemes và active HTML?
12. **CSP:** Có script/resource policy phù hợp, không mở unsafe-inline vì legacy link?
13. **Trusted Types:** Không dùng policy bypass hoặc coi TT là bộ lọc URL toàn cục?
14. **Framework:** Có theo dõi props/store tới href/navigation/raw HTML sink?
15. **External redirect:** Có chính sách nếu allowed origin chuyển đi domain khác?
16. **SSRF/PDF:** Nếu server tải URL, có network/file/resolver policy riêng?
17. **Authorization:** Server xác minh actor/tenant/resource/action, không dựa URL nội bộ?
18. **Tests:** Có allowed/denied scheme, mixed case, userinfo, protocol-relative và text cases?
19. **Failures:** Nếu parse URL lỗi, có từ chối thay vì fallback sang raw input?
20. **Monitoring:** Có audit/tín hiệu CSP/URL rejection mà không log secrets?
21. **Browser matrix:** Có kiểm chứng behavior với browser và engine thực tế?
22. **Stored data:** Link cũ đã lưu có được kiểm tra lại ở điểm sử dụng?

## 26. Câu hỏi tự đánh giá

**Câu 1.** Vì sao `<a href="javascript:alert(1)">` có thể là XSS risk, còn text node chứa cùng chuỗi thì không?

**Trả lời:** Link `href` có navigation semantics; trong ngữ cảnh browser/policy hỗ trợ, `javascript:` có thể được diễn giải thành script khi kích hoạt. `textContent` chỉ hiển thị ký tự như văn bản.

**Câu 2.** HTML attribute escaping có tự chặn `javascript:` không?

**Trả lời:** Không. Giá trị `javascript:...` không cần phá dấu nháy hay HTML syntax. Cần URL parser và scheme allowlist.

**Câu 3.** Tại sao không nên gọi CSS `url(javascript:...)` là đường JS execution tương đương link trên browser hiện đại?

**Trả lời:** CSS image resource loading và link navigation là các sinks khác nhau. Browser hiện đại không thực thi JavaScript URL qua CSS background-image theo cơ chế link; vẫn cần kiểm soát CSS injection, tài nguyên và UI redress.

**Câu 4.** `new URL(raw).protocol === "https:"` đã đủ để gán `href` của liên kết tài liệu trợ giúp chưa?

**Trả lời:** Chưa nếu sản phẩm chỉ cho các help origins/paths. Cần origin/credentials/port/path policy, và có thể phải xét redirect chain.

**Câu 5.** Tại sao `raw.includes("example.test")` không chứng minh hostname đúng?

**Trả lời:** Chuỗi đó có thể xuất hiện ở query/path/userinfo. Phải dùng URL parser lấy hostname/origin rồi so sánh với allowlist.

**Câu 6.** Nên thay `href="javascript:void(0)"` bằng gì cho nút mở modal?

**Trả lời:** `<button type="button">` với event listener gọi hàm cố định. Nếu điều hướng thật thì dùng một link đến URL hợp lệ.

**Câu 7.** Có cần cấm người dùng tìm từ khóa `javascript:alert(1)` trong ô tìm kiếm?

**Trả lời:** Không mặc định. Nếu nó là query text được serialize qua `URLSearchParams`, scheme của URL đích không bị thay đổi. Xử lý kết quả bằng safe sinks.

**Câu 8.** Markdown renderer có thể tạo link `javascript:` mà không có script tag không?

**Trả lời:** Có thể tùy engine/config. Cần kiểm tra URL-bearing attributes và sanitize đúng HTML/link policy; chỉ cấm `<script>` không đủ.

**Câu 9.** CSP chặn JavaScript URL trên trình duyệt test; đã đủ để bỏ validate URL không?

**Trả lời:** Không. CSP là defense in depth; không kiểm tra origin/path/authorization và có thể khác theo browser/policy.

**Câu 10.** Backend dùng HTTPS fetch preview của URL; đâu là rủi ro khác browser XSS?

**Trả lời:** Đây là server-side request boundary, cần SSRF controls và quyền mạng/file. Không suy rằng HTTP client đánh giá JavaScript URL giống browser navigation.

## 27. Ghi nhớ

**`javascript:` là URL scheme đặc biệt có thể mang JavaScript source vào một số ngữ cảnh điều hướng trong trình duyệt.** Rủi ro không nằm ở sự hiện diện của chuỗi chữ trong text, log hay query, mà ở **đường từ dữ liệu chưa tin cậy đến navigation/URL sink có khả năng diễn giải nó như mã**. Cần phân biệt rõ cơ chế này với CSS `url()` trên trình duyệt hiện đại.

**Phòng vệ đúng là URL parsing + scheme/destination allowlist theo use case, rồi mới gán giá trị vào sink**, kết hợp HTML attribute escaping, safe DOM/Markdown rendering, CSP, Trusted Types, hạn chế tài nguyên và authorization. Với hành động UI, ưu tiên **button + event listener** thay vì `href="javascript:void(0)"`. Nguyên tắc của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** là **không để dữ liệu từ nguồn ít tin cậy tự quyết định cú pháp thực thi, nơi điều hướng hoặc quyền của interpreter**.
