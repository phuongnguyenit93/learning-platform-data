# URL scheme validation — kiểm soát giao thức và đích URL theo ngữ cảnh CSS, HTML và ứng dụng

> **Chương:** CSS và URL  
> **Bài học:** URL scheme validation  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **URL scheme** là gì, tại sao `https:`, `javascript:`, `data:`, `blob:`, `file:`, `mailto:` và các scheme tùy biến có ý nghĩa rất khác nhau ở từng sink.
2. Xác định ranh giới **source → parse → validate → use** khi URL đến từ request, query string, QR code, HTML/CSS, database, email, webhook hoặc kết quả AI.
3. Xây dựng **allowlist scheme có chủ đích**, kết hợp kiểm tra `origin`, `hostname`, `port`, `username/password`, path và mục đích sử dụng.
4. Biết cách dùng **URL parser chuẩn** thay vì regex/prefix kiểm tra thô; nhận diện canonicalization, percent encoding, scheme-relative URL, backslash, IDN và sai khác parser.
5. Viết hàm kiểm tra URL cho **liên kết HTML, điều hướng JavaScript, ảnh, iframe, CSS `url()`, form, HTTP redirect** và yêu cầu mạng phía server.
6. Phân biệt **URL scheme validation** với HTML escaping, CSS escaping, open redirect prevention, SSRF prevention, CSP, Trusted Types và authorization.
7. Tạo ma trận kiểm thử gồm trường hợp hợp lệ, scheme bị cấm, host giả mạo, URL tương đối, redirect nhiều bước, dữ liệu qua nhiều lần decode và URL bị lưu rồi dùng lại.

## 1. URL scheme là gì?

Một URL tuyệt đối thường có dạng:

```text
scheme://authority/path?query#fragment

https://docs.example.test:443/guide?id=42#intro
^^^^^   ^^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^  ^^^ ^^^^^
scheme        authority             path query fragment
```

**Scheme** (giao thức/định danh lược đồ URI) là phần **đứng trước dấu hai chấm đầu tiên** trong một URL tuyệt đối. Nó cho trình duyệt hoặc ứng dụng biết nên giải thích phần còn lại theo một cơ chế nào.

Ví dụ:

```text
https://docs.example.test/guide
mailto:support@example.test
tel:+84900000000
data:text/plain,hello
blob:https://app.example.test/opaque-id
javascript:some-expression
file:///etc/example.conf
```

Các chuỗi trên đều có thể là URL/URI theo một nghĩa nhất định, nhưng **không cùng mức tin cậy, không cùng hành vi**.

Một ứng dụng chỉ cần mở tài liệu web không có lý do để chấp nhận đồng thời `javascript:`, `file:`, `data:` và mọi custom scheme. Vì vậy, **URL scheme validation** là kiểm tra một URL **có thuộc những scheme được phép tại sink cụ thể không**, trước khi cho nó được sử dụng.

### URL hợp lệ cú pháp không đồng nghĩa URL được phép

Một parser có thể phân tích `javascript:...` thành một URL có scheme hợp lệ. Nhưng cú pháp hợp lệ **không có nghĩa** URL phù hợp với chính sách liên kết tài liệu. Ngược lại, `mailto:` có thể là lựa chọn có chủ đích cho nút “Gửi email”, nhưng không thích hợp làm `img.src` hoặc URL yêu cầu HTTP của backend.

**Quyết định bảo mật là quyết định theo nghiệp vụ và sink**, không phải một câu hỏi “chuỗi này có giống URL không?”.

## 2. URL scheme liên quan gì đến injection?

Trong an toàn ứng dụng, dữ liệu không tin cậy trở nên nguy hiểm khi được đưa vào một **interpreter/sink** hiểu nó như cú pháp hay hành vi.

Ví dụ:

```javascript
// KHÔNG NÊN: client chọn nguyên đích và scheme của liên kết.
const raw = new URLSearchParams(location.search).get("next");
document.querySelector("#continue").href = raw ?? "";
```

Với một liên kết, browser có thể xử lý scheme bằng các hành vi điều hướng, kích hoạt ứng dụng ngoài hoặc trong một số ngữ cảnh tạo nguy cơ script execution. Với `window.location`, tác động phụ thuộc cơ chế điều hướng. Với `fetch` phía server, còn là **SSRF hoặc truy cập tài nguyên nội bộ**.

Một URL cũng có thể đi qua **CSS parser**:

```css
.avatar {
  background-image: url("https://cdn.example.test/avatar.png");
}
```

Khi ứng dụng cho người dùng tự quyết định nội dung `url(...)` hoặc một stylesheet lớn, họ có thể điều khiển nơi browser tải tài nguyên, ảnh hưởng quyền riêng tư, nội dung UI hoặc rò rỉ dữ liệu trong một số thiết kế. Các lối khai thác khác nhau theo browser và chính sách; **không khẳng định mọi CSS URL đều chạy JavaScript**.

### Ba dạng tác động cần phân biệt

| Tác động | Ví dụ bề mặt | Câu hỏi bảo mật |
| --- | --- | --- |
| **XSS / code execution trong browser** | Một số URL được dùng tại navigation/HTML/JS sinks | Scheme có thể chuyển dữ liệu thành script hoặc active content không? |
| **Open redirect / phishing** | Redirect `Location`, `window.location`, link | Đích có thuộc tập người dùng mong đợi không? |
| **SSRF / truy cập tài nguyên ngoài quyền** | Server-side HTTP client, image proxy, PDF converter | URL cuối cùng và địa chỉ mạng sau resolve/redirect có được phép không? |

Cùng một allowlist `["http:", "https:"]` **có thể loại bỏ một số scheme nguy hiểm**, nhưng **không đủ** để ngăn chuyển hướng tới host lạ hoặc SSRF tới địa chỉ nội bộ.

## 3. Mô hình bảo mật: parse, validate, then use

```mermaid
flowchart TD
    A[URL từ HTTP/DB/API/CSS/AI] --> B[Kiểm tra kiểu/kích thước/ký tự điều khiển]
    B --> C[URL parser theo môi trường dùng]
    C --> D{Scheme thuộc allowlist của sink?}
    D -->|Không| X[Từ chối an toàn]
    D -->|Có| E{Origin/host/port/credentials hợp lệ?}
    E -->|Không| X
    E -->|Có| F{Path/resource/redirect hợp đồng?}
    F -->|Không| X
    F -->|Có| G[Use canonical URL đã duyệt]
    G --> H[AuthZ/CSP/egress/monitoring tương ứng]
```

Một quy trình tốt:

1. **Xác định sink:** liên kết, hình ảnh, iframe, CSS resource, HTTP redirect hay server fetch.
2. **Định nghĩa tập URL được phép:** scheme, authority, port, path, mục tiêu network và loại dữ liệu.
3. **Giới hạn input:** kiểu dữ liệu, độ dài, khoảng trắng và ký tự điều khiển theo hợp đồng.
4. **Parse bằng API URL của môi trường:** không dùng `split(":")`, `startsWith` hoặc regex URL tự viết thay parser.
5. **Kiểm tra dữ liệu đã parse:** `protocol`, `origin`, `hostname`, `port`, userinfo, path và những trường liên quan.
6. **Sử dụng chính giá trị đã kiểm tra:** tránh kiểm tra một chuỗi rồi gán/điều hướng bằng một chuỗi khác.
7. **Áp dụng kiểm soát tầng tiếp theo:** authorization, network ACL, redirect policy, quota, CSP, logs và browser tests.

**Không thể có một allowlist đúng cho mọi sink.** Ví dụ, `mailto:` có thể là scheme được phép cho nút liên lạc nhưng không phải cho một backend HTTP client.

## 4. Sơ đồ các URL sinks thường gặp

| Sink | Ví dụ | Chính sách thường phù hợp |
| --- | --- | --- |
| HTML anchor | `a.href`, `<a href>` | HTTP(S) theo origin/host; `mailto:`/`tel:` chỉ khi feature cần |
| JS navigation | `location.assign`, `window.open` | Thường same-origin path hoặc redirect key đã duyệt |
| Image | `img.src`, `picture/source.srcset` | HTTP(S) từ CDN đã duyệt hoặc asset key |
| Iframe/document | `iframe.src`, `iframe.srcdoc` | Trusted origin + sandbox/permission; source HTML theo policy |
| Form | `form.action`, `formAction` | Action endpoint đã xác định, thường same-origin |
| CSS resource | `url()`, `@import`, font `src` | Static asset map, CSS policy, trusted host |
| Fetch/XHR trong browser | `fetch`, `XMLHttpRequest` | Endpoint được phép, CORS/CSRF/credentials policy |
| Server HTTP client | HTTP client/image proxy/URL preview | Scheme + host + IP/network egress + redirect + DNS |
| HTTP redirect | Header `Location` hoặc framework redirect | Route nội bộ hoặc trusted allowlist |
| Embedded/custom scheme | `mailto:`, `tel:`, app links | Chỉ chức năng tương ứng; validate dữ liệu riêng |

**Bảng không khẳng định mọi sink đều thực thi code.** Mỗi sink có logic, browser restrictions và hậu quả khác nhau. Một URL hợp lệ cho `a.href` không mặc nhiên hợp lệ để backend fetch hoặc đưa vào CSS.

## 5. Các scheme thường gặp: chính sách không thể dùng chung

| Scheme | Ý nghĩa chính | Hướng tiếp cận |
| --- | --- | --- |
| `https:` | Web/resource qua TLS | Thường là lựa chọn ưu tiên; vẫn kiểm tra đích |
| `http:` | Web/resource không mã hóa ở transport | Chỉ cho khi nghiệp vụ/thiết lập cho phép; có thể cấm ở production |
| `javascript:` | Cơ chế URL mang biểu thức script trong một số ngữ cảnh điều hướng | Không chấp nhận từ untrusted input ở URL sinks |
| `data:` | Nội dung nhúng trực tiếp trong URL | Mặc định không cho; cân nhắc policy riêng cho media rất giới hạn |
| `blob:` | Object URL do môi trường tạo, gắn với tài nguyên Blob | Không nhận raw blob URL tùy ý; quản lý lifecycle và origin |
| `file:` | Truy cập tài nguyên file, phụ thuộc platform/browser | Không dùng làm URL do client chọn; đặc biệt nguy hiểm ở server-side file read |
| `mailto:` | Mở ứng dụng email | Chỉ dùng cho liên hệ; validate địa chỉ, header và chiều dài |
| `tel:` / `sms:` | Liên lạc qua thiết bị/ứng dụng | Chỉ dùng khi có tính năng gọi/nhắn tin |
| `ftp:` | Truy cập FTP | Thường không cần; không cho mặc định |
| `ws:` / `wss:` | WebSocket | Chính sách riêng cho WebSocket endpoint, không coi là HTTP link |
| `about:` | Tài nguyên đặc biệt của browser | Không cho từ raw link do user điều khiển |
| Custom scheme | `myapp:`, `intent:`, deep links | Chính sách riêng; có thể mở ứng dụng ngoài |

### Không có “một scheme xấu trong mọi hoàn cảnh”

`data:` có ứng dụng hợp lệ như tài nguyên media được ứng dụng **tự sinh**; `blob:` thường hữu ích để tải file được tạo trên client; `mailto:` hỗ trợ chức năng liên hệ. Điểm bảo mật là **không trao quyền dùng scheme đó cho mọi input, tại mọi sink**.

Ngược lại, một URL `https:` vẫn có thể trỏ tới trang phishing, một host nội bộ hoặc endpoint không thuộc hợp đồng. **Scheme allowlist là điều kiện cần nhưng có thể không đủ.**

## 6. Vì sao blacklist ký tự hoặc prefix là sai mô hình?

Các cách dễ mắc:

```javascript
// KHÔNG AN TOÀN: chỉ chặn chuỗi chứa literal này.
if (!rawUrl.includes("javascript:")) {
  link.href = rawUrl;
}
```

```javascript
// KHÔNG ĐỦ: bắt đầu bằng chữ https chưa xác nhận protocol/host.
if (rawUrl.startsWith("https")) {
  link.href = rawUrl;
}
```

```javascript
// KHÔNG ĐỦ: prefix host có thể không phải authority thật.
if (rawUrl.startsWith("https://docs.example.test")) {
  link.href = rawUrl;
}
```

Nguyên nhân:

- URL parser có quy tắc canonicalization; chuỗi đầu vào có thể chứa khoảng trắng/ký tự điều khiển hoặc cách biểu diễn khác nhau.
- `https://docs.example.test.evil.test` không phải host `docs.example.test`.
- Authority có thể chứa **userinfo** và ký tự `@`; text trước `@` không phải hostname.
- Host và scheme có thể không phân biệt chữ hoa/thường theo chuẩn tương ứng.
- URL tương đối, scheme-relative và backslash được các parser xử lý theo quy tắc riêng.
- Một URL hợp lệ có thể bị **redirect** sang đích khác.
- URL sau kiểm tra có thể được decode hay chuyển sang parser khác.

**Không dùng blacklist vài từ hoặc dấu câu thay chính sách.** Hãy parse URL, xem các trường đã parse, rồi quyết định với một tập allowlist rõ ràng.

## 7. WHATWG URL parser trong trình duyệt và Node.js

Trình duyệt hiện đại và môi trường Node.js hỗ trợ API `URL` theo mô hình WHATWG URL:

```javascript
const u = new URL(
  "https://docs.example.test:443/guide?lang=vi"
);

console.log(u.protocol);  // "https:"
console.log(u.hostname);  // "docs.example.test"
console.log(u.origin);    // "https://docs.example.test"
console.log(u.pathname);  // "/guide"
console.log(u.search);    // "?lang=vi"
```

Nó giúp phân tách `scheme`, `host`, `port`, `path`, `query`, `fragment` theo quy tắc URL thực tế, thay vì tự viết regex.

### URL tuyệt đối so với URL tương đối

```javascript
const absolute = new URL("https://docs.example.test/guide");
const relative = new URL("/account", "https://app.example.test");
const protocolRelative = new URL(
  "//outside.example.test/path",
  "https://app.example.test"
);
```

Kết quả:

- `absolute` có scheme/host rõ ràng.
- `relative` sử dụng base và có thể trở thành URL same-origin.
- `protocolRelative` thừa hưởng scheme từ base nhưng **chọn host khác**.

Vì thế, không được cho rằng mọi chuỗi “bắt đầu bằng dấu `/`” đều là path nội bộ. Chuỗi bắt đầu bằng `//` là **network-path reference**, có thể trỏ tới host khác.

### Quy tắc đầu tiên: định nghĩa base có chủ đích

`new URL(raw, base)` là tiện ích tốt khi cho phép relative URL, nhưng **không tự giới hạn same-origin**. Phải kiểm tra `origin` sau khi parse.

Nếu chức năng chỉ cho URL tuyệt đối, **không truyền base** rồi yêu cầu parser chấp nhận URL có scheme hợp lệ.

## 8. Ví dụ JS: chỉ cho HTTP(S) same-origin

Đây là một utility dành cho **điều hướng trong cùng origin**:

```javascript
function parseSameOriginWebUrl(raw, currentOrigin) {
  if (typeof raw !== "string" || raw.length < 1 || raw.length > 2048) {
    throw new TypeError("URL không hợp lệ");
  }
  if (raw !== raw.trim() || /[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("Khoảng trắng biên/ký tự điều khiển không hợp lệ");
  }

  const base = new URL(currentOrigin);
  if (!["http:", "https:"].includes(base.protocol)) {
    throw new TypeError("Base origin không phải HTTP(S)");
  }

  let u;
  try {
    u = new URL(raw, base.origin);
  } catch {
    throw new TypeError("Không thể phân tích URL");
  }

  if (!["http:", "https:"].includes(u.protocol)) {
    throw new TypeError("Scheme không được phép");
  }
  if (u.origin !== base.origin) {
    throw new TypeError("Chỉ cho phép cùng origin");
  }
  if (u.username || u.password) {
    throw new TypeError("URL không được có thông tin đăng nhập");
  }
  return u;
}

function setAccountLink(anchor, raw) {
  const url = parseSameOriginWebUrl(raw, window.location.origin);
  anchor.href = url.href;
  anchor.textContent = "Xem tài khoản";
}
```

Ưu điểm:

1. Input phải là string, có giới hạn độ dài.
2. Từ chối khoảng trắng ở đầu/cuối và ký tự điều khiển để tránh nhiều cách hiểu đầu vào.
3. Parser xử lý URL và canonicalization.
4. `protocol` chỉ là HTTP(S); `javascript:`, `data:`, `file:` bị từ chối.
5. `origin` phải khớp chính xác, gồm scheme, host và port hiệu lực.
6. Từ chối userinfo.
7. Gán **`url.href` đã kiểm tra**, không dùng lại raw string.

**Giới hạn:** Hàm cho phép **mọi path cùng origin**. Nếu API chỉ cho trang `/account` hoặc `/docs`, còn cần **route allowlist/resource-ID mapping**. Không dùng một so sánh prefix path đơn giản để xác thực file hoặc object access, vì backend routing, percent encoding và path normalization có thể khác. Authorization vẫn phải ở server.

### Cùng host không có nghĩa cùng origin

`https://app.example.test` và `http://app.example.test` có cùng hostname nhưng **khác origin**. Tương tự, một port khác tạo origin khác. `origin` là lựa chọn thích hợp cho bài toán same-origin; so sánh `hostname` đơn lẻ không đủ.

## 9. Ví dụ JS: allowlist HTTPS tới host đã phê duyệt

Nếu chức năng chỉ cho link tài liệu từ một vài host, hãy định nghĩa allowlist:

```javascript
const ALLOWED_DOC_HOSTS = new Set([
  "docs.example.test",
  "help.example.test"
]);

function parseApprovedDocsLink(raw) {
  if (typeof raw !== "string" || !raw ||
      raw.length > 2048 || raw !== raw.trim() ||
      /[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("URL không hợp lệ");
  }

  let u;
  try {
    u = new URL(raw); // Bắt buộc URL tuyệt đối.
  } catch {
    throw new TypeError("URL tuyệt đối không hợp lệ");
  }

  if (u.protocol !== "https:") {
    throw new TypeError("Chỉ chấp nhận HTTPS");
  }
  if (!ALLOWED_DOC_HOSTS.has(u.hostname)) {
    throw new TypeError("Host không được duyệt");
  }
  if (u.username || u.password || u.port !== "") {
    throw new TypeError("Credentials/port không hợp lệ");
  }
  return u;
}

function setApprovedDocLink(anchor, raw) {
  const u = parseApprovedDocsLink(raw);
  anchor.href = u.href;
  anchor.target = "_blank";
  anchor.rel = "noopener noreferrer";
  anchor.textContent = "Mở tài liệu";
}
```

Ví dụ sử dụng **HTTPS trên default port**; với WHATWG `URL`, port 443 mặc định thường được canonicalize thành `u.port === ""`. Nếu deployment cho phép port khác, cần ghi rõ danh sách cổng được phép, không chỉ dùng `hostname`.

### Hostname chính xác khác suffix matching

`docs.example.test.attacker.test` không nằm trong tập trên. Nếu nghiệp vụ cho **một số subdomain**, cần quyết định domain boundary rõ, chẳng hạn chỉ host chính xác hoặc quy tắc hậu tố **có dấu chấm phân cách** và thuộc quyền quản trị của tổ chức.

Không cho phép mọi subdomain nếu người dùng khác có thể tự tạo subdomain hoặc lưu nội dung script trên đó. **Allowlist host có ý nghĩa khi trust boundary của các host thực sự tương ứng với quyền trong ứng dụng.**

## 10. `mailto:` và `tel:` — chỉ cho đúng chức năng

Một nút “Liên hệ hỗ trợ” có thể dùng `mailto:`; một nút “Gọi điện” có thể dùng `tel:`. Nhưng không nên mở chúng trong **mọi** trường `link` theo một allowlist rộng không phân biệt mục đích.

Ví dụ **ưu tiên dựng URI từ dữ liệu đã kiểm tra**, thay vì nhận nguyên `mailto:...`:

```javascript
function setSupportEmailLink(anchor, email) {
  if (typeof email !== "string" ||
      email.length < 3 || email.length > 254 ||
      /[\r\n\u0000]/.test(email)) {
    throw new TypeError("Email không hợp lệ");
  }

  // Ví dụ chỉ chấp nhận một hộp thư cấu hình sẵn.
  const APPROVED = new Set(["support@example.test"]);
  if (!APPROVED.has(email.toLowerCase())) {
    throw new TypeError("Email không được duyệt");
  }

  anchor.href = "mailto:" + email;
  anchor.textContent = "Liên hệ hỗ trợ";
}
```

Khi cho phép nhiều email người dùng, cần dùng **thư viện xác thực địa chỉ email phù hợp** và kiểm soát những phần có thể trở thành mailto header/query (`subject`, `body`, người nhận bổ sung). Việc chỉ kiểm tra chuỗi có dấu `@` không đủ cho chính sách email hoàn chỉnh.

Với điện thoại:

```javascript
function setSupportPhoneLink(anchor) {
  // Số do ứng dụng xác định; không lấy nguyên URI từ client.
  anchor.href = "tel:+84900000000";
  anchor.textContent = "Gọi hỗ trợ";
}
```

Nếu nghiệp vụ nhận số từ user, áp chính sách định dạng điện thoại và chức năng `tel:` riêng; không mặc định chấp nhận các custom scheme, `sms:` hoặc mọi ký tự.

## 11. `javascript:`, `data:` và active content

### `javascript:`

Trong một số ngữ cảnh điều hướng, browser có thể diễn giải `javascript:` như một biểu thức script. Vì vậy nó **không thuộc allowlist** của liên kết hoặc redirect nhận dữ liệu không tin cậy.

```javascript
// KHÔNG NÊN nhận raw URL bất kỳ cho một liên kết.
link.href = userProvidedUrl;
```

Việc thay bằng `link.textContent = userProvidedUrl` chỉ giải quyết hiển thị văn bản; nếu vẫn gán raw URL vào `href` thì cần kiểm tra policy riêng.

### `data:`

`data:` mang nội dung nhúng trong URL. Đích dùng, MIME type, browser restrictions và context quyết định rủi ro. Một số loại media có trường hợp sử dụng hợp lệ, nhưng **không nên cho mọi raw `data:` URL vào `href`, `iframe.src` hoặc CSS**.

Nếu ứng dụng cần hiển thị ảnh nhỏ do hệ thống tạo, ưu tiên:

- Ảnh từ CDN/asset server đã duyệt.
- Blob do ứng dụng tạo từ bytes đã kiểm tra MIME/size.
- Policy riêng cho loại ảnh, kích thước và cách render; không đồng nhất “data URL” với “ảnh an toàn”.

**Không khẳng định mọi `data:` đều tạo XSS**: browser có các cơ chế origin và hạn chế điều hướng khác nhau. Chính sách phòng vệ vẫn là không chấp nhận scheme ngoài nhu cầu.

## 12. `blob:` — object URL cần quản lý nguồn và vòng đời

`blob:` thường được tạo bởi `URL.createObjectURL` trên một `Blob` hoặc `MediaSource`. Nó không phải một URL web HTTP(S) thông thường.

Ví dụ ứng dụng tạo một file text tải xuống:

```javascript
const blob = new Blob(["Báo cáo mẫu"], {
  type: "text/plain;charset=utf-8"
});
const objectUrl = URL.createObjectURL(blob);

const a = document.createElement("a");
a.href = objectUrl;
a.download = "report.txt";
a.textContent = "Tải báo cáo";

// Chỉ dùng objectUrl do chính luồng được duyệt tạo.
document.querySelector("#downloads").append(a);

// Khi không còn cần dùng URL này:
// URL.revokeObjectURL(objectUrl);
```

Các lưu ý:

1. Không chấp nhận raw `blob:` từ request như một URL tài nguyên bất kỳ.
2. Không suy một blob URL thuộc đúng principal chỉ bằng cách xem prefix string.
3. Kiểm tra loại dữ liệu, size và mục đích tạo `Blob`.
4. Quản lý lifecycle: gọi `revokeObjectURL` khi tài nguyên thực sự không còn cần, **không hủy ngay trước khi người dùng tải**.
5. Khi dùng blob làm tài liệu HTML, iframe hoặc download, cần xét MIME/filename/origin/sandbox và nội dung active.
6. Một object URL do app tạo vẫn có thể chứa dữ liệu ngoài quyền nếu backend đã trả sai.

**Scheme policy nên gắn với cách sinh URL**, không chỉ với chuỗi `blob:`.

## 13. Link nội bộ: route builder tốt hơn raw URL validator

Nếu nút UI chỉ cần mở báo cáo theo ID, hợp đồng tốt hơn là:

```json
{
  "reportId": "report-481"
}
```

Ứng dụng xây link theo route:

```javascript
function makeReportHref(reportId) {
  if (typeof reportId !== "string" ||
      !/^report-[0-9]{1,8}$/.test(reportId)) {
    throw new TypeError("Report ID không hợp lệ");
  }

  // Chỉ nội suy path segment sau khi kiểm tra ID.
  return "/reports/" + encodeURIComponent(reportId);
}

anchor.href = makeReportHref("report-481");
```

Điều này loại bỏ khả năng user chọn scheme, origin hoặc một host bất kỳ. Dù vậy, **API GET /reports/:id** vẫn phải kiểm tra authorization trên tài nguyên.

**Không dùng `encodeURIComponent` như một “scheme validator”.** Nó mã hóa một thành phần của URL, không xác nhận URI hoàn chỉnh được phép đi đến đâu. Khi đã có resource ID, route builder có tập lựa chọn hẹp hơn và dễ review hơn rất nhiều.

## 14. `img.src`, `video.src` và media URL

Media URLs thường được đưa vào DOM bằng:

```javascript
image.src = userAvatarUrl;
video.src = mediaUrl;
```

Mục tiêu bảo vệ thường là:

- Chỉ tải tài nguyên từ **CDN / trusted origin**.
- Không phát sinh request tới host theo dõi hoặc ngoài chính sách.
- Không tải tài nguyên cực lớn, định dạng hoặc loại file không phù hợp.
- Không dùng media URL như một đường truy cập dữ liệu ngoài tenant.
- Không mở một browser document/iframe với cùng URL mà không kiểm tra lại sink.

Một URL `https:` chưa chắc là ảnh hợp lệ. **Scheme validation không xác thực MIME/byte content**. Khi ảnh được proxy qua server, cần thêm SSRF/egress/size/content-type checks ở backend.

### Chọn asset key

```javascript
const AVATARS = new Map([
  ["guest", "/assets/avatars/guest.png"],
  ["support", "/assets/avatars/support.png"]
]);

function setAvatar(img, key) {
  if (!AVATARS.has(key)) {
    throw new TypeError("Avatar không được duyệt");
  }
  img.src = AVATARS.get(key);
  img.alt = "Ảnh đại diện";
}
```

Mapping phía server/client đáng tin thường giảm nhu cầu phải validate một URL tự do.

### `srcset` và nhiều URL trong một attribute

`srcset` không phải một URL đơn mà là **danh sách candidate image sources với mô tả độ rộng/mật độ**. Không dùng:

```javascript
// KHÔNG AN TOÀN nếu rawSrcset là dữ liệu do client xây.
img.srcset = rawSrcset;
```

Nếu business cần responsive images, hãy tạo **từng candidate** từ asset URLs đã được duyệt rồi dựng `srcset` theo cấu trúc do ứng dụng sở hữu. Đừng tách raw `srcset` bằng dấu phẩy một cách máy móc và coi mỗi token như URL, vì ngữ pháp media URL và data URL có thể phức tạp.

## 15. `iframe.src`, `form.action` và các sink nhạy cảm hơn link

### Iframe

`iframe.src` có thể nạp tài liệu bên ngoài vào một vùng được nhúng. Với tài liệu do user cung cấp, phải xem xét:

- Scheme và origin nào được phép.
- `sandbox` permissions cần thiết.
- `allow` policy cho các tính năng trình duyệt.
- Cơ chế postMessage, origin checks.
- Cấp quyền cookies/session và tài nguyên của ứng dụng.
- Cross-origin isolation khi cần.

**Một iframe cùng origin không mặc nhiên an toàn hơn** nếu nội dung iframe do user viết có thể chạy script. Với tính năng preview HTML không tin cậy, thường nên dùng origin tách biệt và sandbox theo nhu cầu, không chỉ kiểm tra HTTPS.

### Form action

`form.action` hoặc thuộc tính `formaction` của submit button quyết định nơi gửi dữ liệu biểu mẫu. Không cho client tự chọn endpoint:

```javascript
// KHÔNG NÊN:
form.action = urlFromMessage;
```

Nếu form chỉ nộp báo cáo, đặt action bằng route cố định hoặc map operation key sang URL được duyệt. **Scheme/origin validation không thay CSRF protection, authorization và chính sách xử lý dữ liệu nhạy cảm**.

### Document/base URL

Nếu attacker có thể chèn `<base href=...>` vào document, việc giải quyết URL tương đối có thể bị thay đổi. HTML sanitizer cần chính sách tag phù hợp; CSP `base-uri` có thể hạn chế giá trị base được phép.

Khi parse URL cho navigation, dùng **base đáng tin** như `window.location.origin` nếu muốn same-origin, không vô tình phụ thuộc `document.baseURI` có thể chịu ảnh hưởng từ markup.

## 16. CSS `url()`: URL đi qua CSS parser trước khi tải tài nguyên

CSS có nhiều nơi sử dụng `url()`:

```css
.profile {
  background-image: url("/assets/profile.png");
}

@font-face {
  font-family: "AppFont";
  src: url("/assets/fonts/app.woff2") format("woff2");
}

.badge {
  mask-image: url("/assets/mask.svg");
}
```

Một số tính năng cũng dùng `@import` hoặc CSS property có resource references khác. Vì vậy, nếu CSS được xây từ input tùy ý:

```javascript
// KHÔNG NÊN nếu rawUrl có thể chứa CSS syntax.
el.style.cssText = "background-image: url(" + rawUrl + ")";
```

thì vấn đề không chỉ là scheme URL: **raw value còn đang được đưa vào ngữ pháp CSS**. Chỉ kiểm tra chuỗi bắt đầu bằng `https` không xử lý vấn đề quoting/delimiters và các thành phần CSS khác.

**Không nên mô tả CSS `url(javascript:...)` như một cách thực thi JS phổ quát ở trình duyệt hiện đại.** Trọng tâm thực tế là tải tài nguyên ngoài chính sách, CSS injection, rò thông tin theo bối cảnh, tác động UI và các đường browser/legacy đặc thù. HTML/JS sinks vẫn phải được bảo vệ riêng.

## 17. Chọn class hoặc asset map thay cho raw CSS URL

Nếu UI chỉ có vài theme hoặc background:

```javascript
const CLASS_BY_THEME = new Map([
  ["default", "theme-default"],
  ["sea", "theme-sea"],
  ["dark", "theme-dark"]
]);

function applyTheme(element, theme) {
  const allowedClass = CLASS_BY_THEME.get(theme);
  if (!allowedClass) throw new TypeError("Theme không hợp lệ");
  element.className = allowedClass;
}
```

Stylesheet do developer định nghĩa:

```css
.theme-default { background-image: url("/assets/bg/default.png"); }
.theme-sea { background-image: url("/assets/bg/sea.png"); }
.theme-dark { background-image: url("/assets/bg/dark.png"); }
```

Nếu cần chọn một asset ảnh từ tập lớn, map `assetId` sang URL do backend quản lý và gán **CSSOM property** bằng cấu trúc do ứng dụng tạo, không nhận nguyên `cssText` hoặc stylesheet. Nên cân nhắc cấp **CSS class** cho những trường hợp đơn giản.

### `CSS.escape` không phải URL validation

`CSS.escape` hữu ích khi cần escape một định danh dùng trong CSS selector, ví dụ một ID chứa ký tự đặc biệt. Nó **không có mục đích kiểm tra URL scheme/host**, và không thể thay sanitizer CSS hay URL parser.

Tương tự, `encodeURIComponent` là mã hóa thành phần URL, còn HTML escaping xử lý ký tự trong markup. **Không tráo các kỹ thuật theo ngữ cảnh.**

## 18. CSS `@import`, fonts, SVG và external resources

Một stylesheet có thể tham chiếu tài nguyên khác:

```css
@import url("https://styles.example.test/base.css");

@font-face {
  font-family: "Body";
  src: url("https://fonts.example.test/body.woff2");
}
```

Khi user điều khiển raw CSS hoặc những resource URLs này, cần xét:

- Browser sẽ tải request tới origin nào?
- Nội dung CSS được import có thể tiếp tục tham chiếu các URL khác không?
- Có CSP `style-src`, `font-src`, `img-src` và chính sách mạng phù hợp không?
- Tài nguyên có phụ thuộc credential/cookie hay referrer không?
- Có nguy cơ tracking, lộ dữ liệu từ URL/query hoặc làm thay giao diện một cách lừa đảo không?
- SVG được dùng như image hay document? Hai ngữ cảnh có khả năng/giới hạn khác nhau.
- Có cho URL CSS dẫn đến CSS source ở host khác không? Nếu có, ai có thể sửa nội dung tại host đó?

**CSP là lớp phòng vệ bổ sung**; nó không tự xác minh URL có đúng tài nguyên nghiệp vụ. Một asset URL vẫn cần allowlist theo chức năng hoặc map từ asset ID.

Nếu ứng dụng chỉ cho người dùng thay ảnh nền, đừng trao cho họ quyền `@import` toàn stylesheet. Hãy tách **tùy chọn dữ liệu** khỏi **cú pháp CSS được diễn giải**.

## 19. HTML URL attributes, SVG links và DOM sinks

Các thuộc tính chứa URL không chỉ có `href` của thẻ `a`:

```html
<a href="...">Mở</a>
<img src="..." alt="...">
<iframe src="..."></iframe>
<form action="..."></form>
<video poster="..."></video>
<source srcset="...">
```

SVG cũng có thể chứa các attribute liên kết hoặc tham chiếu tài nguyên như `href` trong những phần tử có ngữ nghĩa riêng. Khi sanitizing rich HTML/SVG:

1. Không cho mọi attribute chỉ vì value có vẻ là URL.
2. Đặt policy theo **tag + attribute + loại URL**.
3. Không mặc định bật SVG/MathML nếu tính năng chỉ cần HTML cơ bản.
4. Kiểm tra URL schemes và namespaces phù hợp.
5. Không thêm raw attributes sau khi sanitize.
6. Test cả parser/mutation behavior trên browser mục tiêu.

Một HTML sanitizer có thể giúp loại bỏ nhiều URL nguy hiểm, nhưng **business-specific host allowlist** và quyền điều hướng vẫn cần được quản lý rõ ràng.

## 20. Redirect: URL scheme validation khác open redirect prevention

HTTP redirect thường trả header `Location` với URL hoặc relative reference.

Anti-pattern:

```javascript
// Server pseudocode: KHÔNG NÊN redirect raw next từ client.
const next = request.query.next;
response.redirect(next);
```

Ngay cả khi bạn chỉ cho `https:`, user vẫn có thể chọn một host ngoài tổ chức. Họ có thể lợi dụng miền hợp pháp của ứng dụng làm điểm trung chuyển sang trang giả mạo.

### Hướng ưu tiên: redirect theo route key

```javascript
const REDIRECTS = new Map([
  ["dashboard", "/dashboard"],
  ["reports", "/reports"],
  ["profile", "/account/profile"]
]);

function approvedRedirectDestination(key) {
  const path = REDIRECTS.get(key);
  if (!path) throw new TypeError("Đích chuyển hướng không được phép");
  return path;
}
```

Server chỉ trả một relative path cố định. Nếu phải cho redirect URL động, cần parser và chính sách **same-origin hoặc tập external origins được duyệt**, không chỉ kiểm tra scheme.

**Redirect do server tạo vẫn không thay authorization.** Một path `/reports/secret` cùng origin không có nghĩa caller được phép xem tài nguyên ở đó.
## 21. Server-side URL fetch và SSRF: kiểm tra scheme mới là bước đầu

Khi backend tải một URL do client cung cấp để tạo preview, import CSV, download ảnh hoặc chuyển tài liệu thành PDF, nguy cơ chính không chỉ là XSS. Một **Server-Side Request Forgery (SSRF)** có thể khiến process gửi request tới địa chỉ hoặc dịch vụ nằm ngoài phạm vi được phép.

Ví dụ anti-pattern:

```javascript
// KHÔNG AN TOÀN nếu endpoint proxy được cho dùng raw URL tùy ý.
const raw = req.body.url;
const response = await fetch(raw);
```

Đặt một điều kiện `url.protocol === "https:"` vẫn chưa đủ: hostname có thể là dịch vụ nội bộ, tên DNS có thể phân giải tới địa chỉ không được phép, hoặc server có thể theo redirect đến địa chỉ khác.

**Một chính sách SSRF đầy đủ phải kiểm soát:**

1. **Scheme:** thường chỉ `https:`, có thể `http:` nếu lý do nghiệp vụ rõ ràng.
2. **Đích nghiệp vụ:** hostname/origin đã phê duyệt hoặc map resource ID sang endpoint cố định.
3. **Port:** chỉ port cần thiết.
4. **Credentials:** không nhận userinfo tùy ý hoặc đưa credential nội bộ tới host lạ.
5. **DNS/IP:** xử lý địa chỉ sau resolution và DNS rebinding; không truy cập loopback, link-local, metadata, mạng riêng hoặc phạm vi bị cấm khi không có quyền.
6. **Redirect:** kiểm tra lại mọi đích chuyển hướng hoặc tắt tự động follow.
7. **Egress network policy:** giới hạn mạng nơi process được phép kết nối.
8. **Response:** timeout, kích thước body, content type, số kết nối, decompress ratio, quota.
9. **Proxy/cookie/header:** không chuyển token/cookie/Authorization của server sang đích do user chọn.
10. **Logging:** không lộ URL chứa secret/token hoặc dữ liệu nội bộ.

**Host allowlist là cần thiết nhưng không phải bảo đảm tuyệt đối nếu DNS, proxy, redirect hoặc tầng HTTP client có hành vi không kiểm soát.** Cần thực thi policy ở lớp kết nối/network phù hợp với threat model, không chỉ ở biểu thức string.

## 22. Ví dụ Node.js: endpoint được chọn từ allowlist, không nhận raw URL

Một API chỉ cần tải tài nguyên của một đối tác nên nhận **resource ID**:

```json
{
  "partner": "catalogA",
  "resourceId": "item-482"
}
```

Server tạo URL từ cấu hình tin cậy:

```javascript
const ENDPOINTS = new Map([
  ["catalogA", "https://api.partner.example.test/v1/items/"]
]);

function buildPartnerUrl(partner, resourceId) {
  if (typeof partner !== "string" || !ENDPOINTS.has(partner)) {
    throw new TypeError("Partner không được hỗ trợ");
  }
  if (typeof resourceId !== "string" ||
      !/^item-[0-9]{1,8}$/.test(resourceId)) {
    throw new TypeError("Resource ID không hợp lệ");
  }

  const base = ENDPOINTS.get(partner);
  // Server sở hữu cả host lẫn cấu trúc path.
  return new URL(encodeURIComponent(resourceId), base);
}

async function fetchApprovedPartnerItem(partner, resourceId) {
  const url = buildPartnerUrl(partner, resourceId);
  const response = await fetch(url, {
    method: "GET",
    redirect: "error",
    signal: AbortSignal.timeout(3000)
  });

  if (!response.ok) {
    throw new Error("Partner request failed");
  }

  return response;
}
```

Ví dụ này minh họa cách **loại bỏ nguyên raw URL input** và không tự động theo redirect. Nó **chưa phải một SSRF-hardened HTTP client hoàn chỉnh**: triển khai thật cần giới hạn tổng byte response, content type, concurrency, egress, DNS/IP/proxy, credentials và cách reader dừng stream. Quyền truy cập `partner`/`resourceId` của principal cũng phải kiểm tra tại API.

**Đừng chỉ kiểm tra hostname trước khi connect rồi mặc định địa chỉ sau DNS resolution vẫn an toàn.** Với yêu cầu chống SSRF mạnh, lớp network/HTTP connector phải kiểm soát đích kết nối thực tế, bao gồm redirect và thay đổi DNS.

## 23. Redirect nhiều bước: validate từng hop hoặc chặn redirect

Một yêu cầu ban đầu có thể tới URL được phép nhưng nhận HTTP redirect:

```text
https://api.partner.example.test/start
        |
        | HTTP 302 Location: ...
        v
https://another.example.test/next
        |
        | HTTP 302 Location: ...
        v
[Đích cuối cùng]
```

Nếu client tự động theo redirect, sơ đồ policy chỉ kiểm tra URL ban đầu sẽ không chứng minh **đích cuối cùng** được phép.

Hai chiến lược:

### Không theo redirect

Khi nghiệp vụ không yêu cầu redirect, cấu hình HTTP client để **không tự động follow** và coi 3xx là phản hồi được phân loại. Cách này thường đơn giản nhất và dễ kiểm toán.

### Follow có kiểm soát

Nếu cần follow:

1. Giới hạn số hop.
2. Parse `Location` với base là URL hiện tại.
3. Áp lại scheme/host/port/credential policy trên **mỗi đích**.
4. Kiểm tra DNS/IP và egress cho **mỗi kết nối**.
5. Xóa/giới hạn Authorization và headers nhạy cảm khi cross-origin theo policy.
6. Xem lại phương thức HTTP và xử lý 301/302/303/307/308 phù hợp, tránh chuyển dữ liệu ghi nhầm đích.
7. Chặn loop và số lần redirect bất thường.
8. Áp giới hạn thời gian/tài nguyên cho **toàn chuỗi**, không cấp vô hạn ở mỗi hop.

**URL được phép ở hop đầu không cấp quyền cho mọi hop sau.** Đây là ranh giới rất quan trọng khi backend fetch tài nguyên ngoài.

## 24. DNS rebinding, địa chỉ IP và giới hạn của hostname validation

Có trường hợp hostname đã được parser xác nhận hợp lệ nhưng DNS trả về địa chỉ không được phép, ví dụ loopback, link-local, mạng riêng hoặc metadata services.

Các phạm vi cần đánh giá theo hệ thống:

- Loopback và địa chỉ local của host.
- Link-local, bao gồm địa chỉ dành cho metadata service trên một số môi trường.
- Mạng riêng của doanh nghiệp, container, VPC hoặc cluster.
- IPv4, IPv6 và các cách biểu diễn địa chỉ khác nhau.
- DNS name trả về nhiều bản ghi A/AAAA.
- Chuyển đổi kết quả DNS giữa **bước kiểm tra** và **bước kết nối**.
- Proxy, service discovery và NAT làm thay đổi đích thực tế.

Không nên tự viết một regex "chặn IP nội bộ" rồi tin nó giải quyết SSRF. Đặc biệt, một số HTTP clients và URL parsers có thể diễn giải địa chỉ IP theo quy tắc khác nhau.

### Mô hình tốt hơn cho dịch vụ nhạy cảm

- Không chấp nhận arbitrary URLs nếu chức năng chỉ cần một số partner endpoints.
- Egress firewall/network policy chỉ cho kết nối tới đích đã phê duyệt.
- Resolver/connector đảm bảo địa chỉ đang dùng khi connect vẫn thuộc tập địa chỉ được phép.
- Không tin các header/proxy settings do user cung cấp.
- Không gửi service credentials tới URL do user tự chọn.
- Dùng monitoring và test trên môi trường cloud/VPC tương tự production.

**Scheme validation là một lớp của SSRF protection, không phải tên gọi khác của SSRF protection.**

## 25. Canonicalization: kiểm tra URL đã được parse, không so chuỗi gốc

URL có thể có những khác biệt biểu diễn:

```text
HTTPS://DOCS.EXAMPLE.TEST/guide
https://docs.example.test:443/guide
https://docs.example.test/guide
https://user@docs.example.test/guide
https://docs.example.test.evil.test/guide
https://docs.example.test@evil.test/guide
//evil.test/path
/relative/path
```

Trên các parser tương thích WHATWG, scheme/hostname được canonicalize theo quy tắc cụ thể; port mặc định có thể bị loại khỏi biểu diễn canonical. Nhưng một số thư viện theo RFC 3986 có semantics khác.

**Các ca cần nhận diện:**

| Chuỗi hoặc dạng | Câu hỏi quan trọng |
| --- | --- |
| Mixed-case scheme/host | Parser normalize thế nào? |
| Port `:443` trong HTTPS | Có được canonicalize thành port mặc định không? |
| `user@host` | Userinfo có được phép không? |
| `trusted@evil` | Host thực tế nằm sau `@` là gì? |
| `trusted.evil` | Có thực sự là trusted host không? |
| `//host/path` | Có phải reference chọn host mới không? |
| Backslash trong URL | Browser/parser có chuẩn hóa thành separator không? |
| Host Unicode/IDN | Punycode và tên hiển thị có khác nhau không? |
| IPv6 literal | Host/port/địa chỉ có được xử lý đúng không? |
| Encoded slash/dot | Backend routing có decode khác không? |

**Phương pháp:** parse bằng API dùng cho sink cuối cùng, áp allowlist lên fields sau parse, sử dụng canonical output đã duyệt. Với URL đi qua nhiều parser khác nhau, cần hiểu chỗ khác biệt và **tránh chấp nhận một representation mơ hồ**.

## 26. Userinfo và ký tự `@`: host không nằm ở prefix

Trong URL:

```text
https://someone@example.test/path
```

`someone` là **username**, còn `example.test` là host. Một chuỗi:

```text
https://docs.example.test@evil.test/path
```

không trỏ tới host `docs.example.test`.

Vì vậy:

```javascript
// KHÔNG AN TOÀN: chỉ so khớp chuỗi trước khi parse.
const ok = raw.startsWith("https://docs.example.test");
```

Cách đúng với tài liệu host cụ thể:

```javascript
const url = new URL(raw);
if (
  url.protocol !== "https:" ||
  url.hostname !== "docs.example.test" ||
  url.username !== "" ||
  url.password !== ""
) {
  throw new TypeError("URL không được phê duyệt");
}
```

Ngay cả khi host cuối là trusted host, nhiều tính năng không cần **userinfo trong URL**. Từ chối `username`/`password` giúp tránh hành vi nhập nhằng và rò credential.

Tuy nhiên, URL được parse là một phần. **Quyền truy cập tài nguyên**, redirect, HTTPS certificate, DNS/egress và nội dung response vẫn cần chính sách riêng.

## 27. Encoded path, query và fragment: không thay authorization bằng prefix

Một URL có thể chứa encoded characters trong path hoặc query:

```text
https://app.example.test/reports/item-1
https://app.example.test/reports/%2e%2e/private
https://app.example.test/route?next=%2Faccount
https://app.example.test/page#section-1
```

Không nên tự quyết rằng một URL được phép truy cập tài nguyên chỉ vì:

```javascript
url.pathname.startsWith("/reports/")
```

Điều này chỉ kiểm tra một **chuỗi path của URL parser hiện tại**, không bảo đảm backend router, reverse proxy, filesystem hoặc các middleware xử lý percent encoding và path traversal giống nhau.

Một mô hình tốt hơn:

- API nhận **resource ID**, server map ID sang route/tài nguyên thuộc quyền.
- Nếu cần path allowlist, phải xác nhận cách **parser cuối cùng và backend router** xử lý canonicalization.
- Không decode lặp hoặc "decode tới khi không đổi" rồi dùng kết quả như path đáng tin.
- Với query, validate từng field bằng `URLSearchParams`/typed schema, không lấy raw query để cấu thành expression/query/HTML.
- Fragment chủ yếu được xử lý ở browser; nếu frontend đọc fragment rồi đưa vào HTML sink, cần xử lý như input không tin cậy.
- Không coi same-origin là đủ: **authorization** vẫn quyết định có được xem/sửa mỗi tài nguyên.

**Path validation và scheme validation là hai kiểm tra khác nhau**. Cùng origin không có nghĩa mọi route và object trong origin được cấp quyền.

## 28. URL parser khác nhau giữa trình duyệt, Python, Java và Go

Các thư viện có thể tuân theo chuẩn hoặc mô hình parser khác nhau:

- **Browser/Node WHATWG URL**: có các quy tắc canonicalization cho “special schemes” như HTTP(S).
- **Python `urllib.parse`**: cung cấp tách cấu phần URL nhưng không tự chứng nhận URL đáng tin và không tương đương toàn bộ WHATWG behavior.
- **Java `java.net.URI`**: parser URI với quy tắc riêng; `URI` không tự đồng nhất với `URL` hoặc browser navigation parser.
- **Go `net/url`**: URI parsing theo cách của thư viện Go; không bảo đảm cùng normalization với browser cho mọi input.
- **Reverse proxy / HTTP client**: có thể normalize path/headers và follow redirects theo policy riêng.

Nếu một hệ thống:

```text
Client URL parser → API gateway → Java backend → HTTP client → proxy
```

thì **một URL có thể được diễn giải nhiều lần**. Không dựa vào giả định rằng regex ở frontend đủ đảm bảo backend hiểu cùng nghĩa.

Hướng thiết kế:

1. Tránh raw arbitrary URL đi xuyên qua nhiều layer nếu có thể.
2. Chỉ truyền resource ID hoặc endpoint key qua API.
3. Cấu hình allowlist tại **chính sink cuối cùng**.
4. Từ chối URL mơ hồ với backslash, control chars hoặc representation không cần thiết.
5. Dùng test cross-parser cho những loại URL hệ thống thực sự chấp nhận.
6. Áp egress/authorization tại backend, không chuyển trách nhiệm cho JavaScript ở client.

## 29. Python: urllib.parse + allowlist scheme/authority hẹp

Ví dụ Python sau dành cho tính năng **tạo link tài liệu HTTPS** tới một host cố định. Nó **không dùng để bảo vệ server fetch tùy ý**.

```python
from urllib.parse import urlsplit, urlunsplit

APPROVED_HOST = "docs.example.test"

def approved_docs_url(raw: object) -> str:
    if not isinstance(raw, str) or not 1 <= len(raw) <= 2048:
        raise ValueError("URL không hợp lệ")
    if raw != raw.strip() or any(
        ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw
    ):
        raise ValueError("Ký tự URL không hợp lệ")

    try:
        parts = urlsplit(raw)
        # So khớp netloc chính xác loại bỏ userinfo/port bất ngờ.
        if parts.scheme.lower() != "https":
            raise ValueError("Scheme không được phép")
        if parts.netloc.lower() != APPROVED_HOST:
            raise ValueError("Authority không được phép")
        if parts.username is not None or parts.password is not None:
            raise ValueError("URL không được có credentials")
        if parts.hostname != APPROVED_HOST or parts.port is not None:
            raise ValueError("Host/port không hợp lệ")
    except ValueError:
        raise ValueError("URL không được phép") from None

    # Kết quả dùng authority cố định thay vì raw netloc.
    return urlunsplit((
        "https",
        APPROVED_HOST,
        parts.path or "/",
        parts.query,
        parts.fragment,
    ))
```

**Lợi ích:** Chỉ nhận URL tuyệt đối có scheme HTTPS và **authority chính xác** `docs.example.test`, không có userinfo hoặc port tùy ý.

**Giới hạn cần hiểu:**

- `urllib.parse` là parser cấu phần, không tự làm security validation hay bảo đảm tương đương browser.
- Ví dụ cho phép path/query/fragment bất kỳ trên host đã duyệt; muốn kiểm soát tài nguyên cụ thể phải dùng route/resource mapping.
- Một đường dẫn có percent encoding hoặc ký tự không ASCII có thể được HTTP client/browser xử lý thêm; phải test khi mang sang sink khác.
- Khi server **fetch** URL, còn bắt buộc có DNS/IP, redirect, egress, response-size, timeout và credential policy.

Với một API chỉ chọn tài liệu bằng ID, thiết kế hẹp hơn là xây URL từ host và path template cố định, không nhận raw URL để kiểm tra.

## 30. Java: dùng URI có kiểm tra scheme và authority

Ví dụ Java dành cho **liên kết HTTPS tuyệt đối tới một host**:

```java
import java.net.URI;
import java.net.URISyntaxException;

public final class ApprovedLinks {
    public static URI docsLink(String raw) {
        if (raw == null || raw.isEmpty() || raw.length() > 2048) {
            throw new IllegalArgumentException("URL không hợp lệ");
        }

        for (int i = 0; i < raw.length(); i++) {
            char ch = raw.charAt(i);
            if (Character.isISOControl(ch)) {
                throw new IllegalArgumentException("Ký tự điều khiển");
            }
        }
        if (!raw.equals(raw.trim())) {
            throw new IllegalArgumentException("Khoảng trắng biên");
        }

        try {
            URI uri = new URI(raw).parseServerAuthority();
            if (!"https".equalsIgnoreCase(uri.getScheme()) ||
                !"docs.example.test".equalsIgnoreCase(uri.getHost()) ||
                uri.getRawUserInfo() != null ||
                uri.getPort() != -1 ||
                uri.isOpaque()) {
                throw new IllegalArgumentException("URL ngoài policy");
            }

            return uri;
        } catch (URISyntaxException e) {
            throw new IllegalArgumentException("Cú pháp URL không hợp lệ", e);
        }
    }
}
```

**Giới hạn:** `URI` không tự chứng minh destination network an toàn, không ngăn redirect hoặc SSRF. Ví dụ từ chối cả explicit port `:443` bằng điều kiện `getPort() != -1`; đây là chính sách nghiêm ngặt có chủ đích để giảm số biểu diễn được phép, không phải yêu cầu của mọi hệ thống.

Tùy luồng dùng, Java HTTP client/proxy có thể xử lý URL khác browser. **Đừng chuyển raw input qua nhiều parser rồi giả định một lần kiểm tra đã đủ**.

## 31. Go: net/url và allowlist hẹp

Go dùng package `net/url` cho URI parsing:

```go
package links

import (
    "errors"
    "net/url"
    "strings"
)

func ApprovedDocsLink(raw string) (string, error) {
    if len(raw) == 0 || len(raw) > 2048 ||
        strings.TrimSpace(raw) != raw {
        return "", errors.New("url invalid")
    }

    for _, ch := range raw {
        if ch < 0x20 || ch == 0x7F {
            return "", errors.New("url invalid")
        }
    }

    u, err := url.Parse(raw)
    if err != nil {
        return "", errors.New("url invalid")
    }

    if !strings.EqualFold(u.Scheme, "https") ||
        !strings.EqualFold(u.Hostname(), "docs.example.test") ||
        u.User != nil || u.Opaque != "" ||
        u.Port() != "" {
        return "", errors.New("url outside policy")
    }

    return u.String(), nil
}
```

Đoạn Go này phù hợp làm minh họa cho **link validation**, không phải cơ chế SSRF hoàn chỉnh. Nếu request đi tới HTTP client, cần thêm network policy, kiểm tra redirect và resolution thực tế. Nếu chỉ cần tài nguyên nội bộ, hãy nhận **resource ID** rồi dựng URL ở server.

Go `net/url` không thay thế hoàn toàn WHATWG URL parser của browser. Test tương tác giữa frontend, API gateway và backend khi đường đi qua nhiều hệ khác nhau.

## 32. URL scheme và HTML sanitizer

Nội dung rich text có thể chứa:

```html
<p>Đọc tài liệu tại <a href="https://docs.example.test/guide">đây</a>.</p>
```

Một **HTML sanitizer** tốt cần quyết định những tag và attribute nào được phép. Khi cho phép `href` hoặc `src`, còn phải có policy về URL schemes.

Ví dụ với DOMPurify ở **browser**, giới hạn tag/attribute:

```javascript
import DOMPurify from "dompurify";

function sanitizeRichText(html) {
  if (typeof html !== "string" || html.length > 20000) {
    throw new TypeError("HTML không hợp lệ");
  }

  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "a"],
    ALLOWED_ATTR: ["href", "title"],
    RETURN_DOM_FRAGMENT: true
  });
}

function renderRichText(target, html) {
  const fragment = sanitizeRichText(html);

  for (const link of fragment.querySelectorAll("a[href]")) {
    try {
      const raw = link.getAttribute("href");
      const u = parseApprovedDocsLink(raw);
      link.href = u.href;
      link.rel = "noopener noreferrer";
    } catch {
      link.removeAttribute("href");
    }
  }

  target.replaceChildren(fragment);
}
```

Trong ví dụ, `parseApprovedDocsLink` là hàm JS ở mục 9 (sẵn có trong module nếu dùng đoạn này). Cần gọi URL policy **trước khi insert fragment vào DOM**. Một tài liệu ứng dụng thật có thể cho phép same-origin links hoặc `mailto:`; mỗi loại cần handler riêng.

**HTML sanitizer không tự biết host nào thuộc nghiệp vụ của bạn.** Scheme validation cũng không thay thế sanitizer HTML, bởi một chuỗi HTML có thể còn event attributes, SVG hoặc các cú pháp không liên quan URL.

Khi sanitize server-side, phải kiểm tra thư viện DOM/parser đang sử dụng; bản browser và server không nhất thiết có cùng security behavior.

## 33. CSS sanitization và URL scheme: hai lớp độc lập

Giả sử ứng dụng cho phép theme CSS tùy chỉnh. Việc cấm `javascript:` trong CSS string không bảo đảm mọi CSS declaration được phép:

```css
/* CSS source có thể tác động tới giao diện hoặc tải resource. */
.banner {
  background-image: url("https://outside.example.test/track");
}
```

Rủi ro ở đây có thể là browser request sang host ngoài policy, dùng CSS để thay đổi giao diện hoặc CSS-based data leakage theo threat model. **Không mặc nhiên coi mọi CSS url() là JavaScript execution**.

Biện pháp:

- **Tốt nhất:** người dùng chọn theme enum/class hoặc asset ID, ứng dụng giữ toàn bộ CSS source.
- **Nếu phải cho custom CSS:** dùng parser và **property/value allowlist**, giới hạn `url()`/`@import`, kích thước, selector scope và tài nguyên.
- Dùng scheme/origin/host policy riêng cho những resource URL được phép.
- CSP `style-src`, `img-src`, `font-src` là defense-in-depth, không thay whitelist.
- Không dùng CSS escaping hoặc `CSS.escape` thay cho URI scheme validation.
- Không chỉ "sanitize CSS" rồi nối một đoạn raw user CSS sau bước đó.

### Style property từ dữ liệu có kiểu

```javascript
const BANNER_COLORS = new Map([
  ["blue", "#2563eb"],
  ["orange", "#ea580c"],
  ["gray", "#6b7280"]
]);

function setBannerColor(el, key) {
  const color = BANNER_COLORS.get(key);
  if (!color) throw new TypeError("Color không hợp lệ");
  el.style.backgroundColor = color;
}
```

Không có nhu cầu cho user quyết định `url()` hay nguyên CSS string ở ví dụ này.

## 34. CSP, HSTS và Trusted Types: không thay URL policy

**Content Security Policy (CSP)** giúp hạn chế nguồn tài nguyên và hành vi script trong browser, chẳng hạn:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; img-src 'self' https://cdn.example.test; font-src 'self'; connect-src 'self'
```

Đây chỉ là **ví dụ minh họa**, cần điều chỉnh theo chức năng thực và test browser support. CSP có thể giảm tác động của một số URL không mong đợi, nhưng không tự chứng minh một link `https:` có đúng nghiệp vụ hay không.

- **`form-action`**: hạn chế nơi form được gửi theo chính sách browser hỗ trợ.
- **`img-src`, `font-src`, `style-src`**: kiểm soát nguồn resource tương ứng.
- **`connect-src`**: kiểm soát một số kết nối script-side như fetch/WebSocket.
- **`base-uri`**: giúp ngăn `<base>` ngoài ý định thay đổi resolution URL.
- **`frame-src`**: hạn chế những frame được nhúng.

**HSTS** giúp browser ưu tiên HTTPS cho host đã cấu hình, nhưng không thay allowlist host/path hoặc kiểm soát SSRF ở server. **Trusted Types** tập trung vào một số injection sinks như HTML/script-related sinks trên các browser hỗ trợ; nó không tự là một validator hoàn chỉnh cho mọi `href`, `src`, CSS URL hoặc server-side HTTP client.

**Đừng dùng CSP như lý do tiếp tục gán raw untrusted URL vào sink.** Hãy sửa boundary đầu tiên, sau đó dùng CSP/HSTS/Trusted Types như lớp bổ sung.

## 35. Authorization, dữ liệu riêng và URL có chữ ký

Một URL có thể trỏ tới tài nguyên nhạy cảm: hóa đơn, hồ sơ, file tải về, ảnh riêng hoặc một liên kết có token.

**URL scheme và host được phép không có nghĩa quyền truy cập được phép.** Các trường hợp:

- Một link cùng origin trỏ tới dữ liệu tenant khác.
- Một signed URL có token được log/ghi trong analytics hoặc gửi qua referer.
- Một ảnh riêng được render bằng URL public không có hạn sử dụng.
- Một redirect chuyển signed URL sang một host ngoài chính sách.
- Một thư viện CSS/font/ảnh gửi request kèm referrer chứa thông tin nhạy cảm.

Nguyên tắc:

1. Resource access phải được **authorization ở server**.
2. Nếu dùng signed URL, đặt hạn sử dụng, quyền và resource scope phù hợp.
3. Không log toàn bộ URL có token/query nhạy cảm.
4. Xem xét `Referrer-Policy` và thiết kế query string.
5. Không đưa URL riêng của tenant khác vào context/DOM.
6. Khi mở link ngoài, cân nhắc `rel="noopener noreferrer"` và chính sách `referrerpolicy` phù hợp.
7. Không tái sử dụng URL từ cache giữa tenant/principal ngoài policy.

Tương tự, một frontend có thể validate `https:` hoàn hảo nhưng backend lại cung cấp một URL tài nguyên ngoài quyền: đây là lỗi authorization độc lập.

## 36. Stored URL và second-order injection

Một hệ thống có thể cho người dùng nhập URL khi lưu cấu hình, rồi worker hoặc frontend sử dụng nhiều giờ sau:

```text
User nhập URL trong form
     ↓
Database lưu chuỗi
     ↓
Background worker / email renderer / frontend đọc lại
     ↓
Dùng URL trong href, CSS, redirect hoặc server fetch
     ↓
Browser/network diễn giải scheme và destination
```

Tại thời điểm lưu, chuỗi có thể trông vô hại; rủi ro xuất hiện khi nó đi đến **sink có quyền**. Đây là hình thức **second-order injection**.

Cần:

- Lưu **loại URL và mục đích**, không chỉ một string tự do.
- Ưu tiên lưu `resourceId` hoặc `partnerKey` thay vì raw URL.
- Validate lại tại **sink cuối cùng**, vì policy, origin, permission và DNS có thể đổi.
- Không tái sử dụng một validator viết cho `a.href` để bảo vệ backend fetch.
- Migrate hoặc từ chối saved URLs không còn đáp ứng policy sau khi thay version.
- Không tin URL từ DB, queue, CSV hay tài liệu chỉ vì được hệ thống khác tạo.
- Áp quota và audit với job gửi request ra ngoài.

## 37. AI tool và URL do nội dung bên ngoài đề xuất

Một trợ lý AI có thể được yêu cầu “xem trước URL”, “gửi báo cáo qua webhook” hoặc “đính kèm ảnh từ link trong tài liệu”. Nội dung ngoài có thể chứa URL hoặc chỉ dẫn cố gắng thay đích của tool.

Không tạo tool tổng quát không phân quyền:

```json
{
  "tool": "fetch_any_url",
  "arguments": {
    "url": "arbitrary input",
    "headers": {"Authorization": "arbitrary"},
    "followRedirects": true
  }
}
```

Với nghiệp vụ chỉ cần kết nối đối tác, thiết kế:

```json
{
  "tool": "fetch_partner_resource",
  "arguments": {
    "partnerKey": "catalogA",
    "resourceId": "item-482"
  }
}
```

Server kiểm tra key/resource/quyền rồi tự dựng URL, cấu hình HTTP client và egress. Văn bản từ email, tài liệu hoặc output mô hình **không có quyền thay scheme, credential, host, redirect policy hoặc HTTP headers**.

**Prompt injection và URL injection là hai ranh giới khác nhau.** Tool schema/authorization cần hoạt động độc lập với prompt; URL scheme/destination policy cần hoạt động độc lập với ý định do mô hình mô tả.

## 38. Ma trận kiểm thử URL scheme validation

| Đầu vào/tình huống | Sink/policy | Kết quả mong đợi |
| --- | --- | --- |
| `https://docs.example.test/guide` | External docs link | Chấp nhận |
| `HTTPS://DOCS.EXAMPLE.TEST/guide` | WHATWG parser | Canonicalize rồi so policy |
| `https://docs.example.test:443/guide` | Default HTTPS port | Quyết định theo canonical URL/policy |
| `http://docs.example.test/guide` | HTTPS-only | Từ chối |
| `javascript:...` | Link/navigation | Từ chối |
| `data:text/html,...` | Link/frame | Từ chối theo policy thường |
| `blob:...` từ request | Link/frame | Từ chối; nếu cần, chỉ object URL app sinh |
| `file:///...` | Browser/backend | Từ chối |
| `ftp://...` | Web link | Từ chối nếu không có chức năng FTP |
| `mailto:support@example.test` | Email-only sink | Chỉ chấp nhận qua email policy |
| `tel:+...` | Phone-only sink | Chỉ chấp nhận qua phone policy |
| `//evil.test/path` | Same-origin relative | Từ chối do origin khác |
| `/account` | Same-origin relative | Chấp nhận nếu route được phép |
| `https://app.example.test@evil.test` | Host allowlist | Từ chối |
| `https://user@docs.example.test` | No-userinfo | Từ chối |
| `https://docs.example.test.evil.test` | Exact hostname | Từ chối |
| `https://other.test` | Host allowlist | Từ chối |
| URL có đầu/cuối là whitespace | Input policy | Từ chối |
| URL chứa control chars | Input policy | Từ chối |
| URL có backslash trong authority | Cross-parser policy | Từ chối hoặc xác minh browser/parser cuối |
| Host Unicode/IDN | Host canonicalization | So sánh theo quy tắc đã duyệt |
| IPv4/IPv6 private hoặc loopback | Server fetch | Không kết nối nếu ngoài egress policy |
| DNS đổi giữa check và connect | SSRF hardening | Đích kết nối vẫn phải thuộc policy |
| Allowed URL redirect tới host lạ | Redirect policy | Chặn hoặc revalidate hop |
| Allowed URL redirect tới IP nội bộ | SSRF | Chặn kết nối |
| CSS `url(...)` có external host | CSS resource | Chỉ chấp nhận asset đã duyệt |
| Raw `@import` do user gửi | CSS injection | Không dùng/loại bỏ |
| `srcset` nhiều candidate | Image URL policy | Xác thực từng candidate theo grammar |
| `form.action` tùy ý | Form action | Route/action cố định |
| Saved URL trong DB | Second-order | Validate lại khi dùng |
| Signed URL ngoài tenant | Authorization | Không cung cấp/truy cập |
| AI đề xuất URL lạ | Tool policy | Không được tự đổi đích/hành vi |

Các kiểm thử cần chạy trên **đúng ngữ cảnh**. Một test với `a.href` không chứng minh server fetch cùng URL sẽ an toàn trước SSRF.

## 39. Unit test JS: chỉ chấp nhận đúng protocol và origin

Với `parseSameOriginWebUrl` và `parseApprovedDocsLink` đã định nghĩa:

```javascript
import { describe, it, expect } from "vitest";

describe("same-origin URL policy", () => {
  const origin = "https://app.example.test";

  it("cho phép relative path trên cùng origin", () => {
    const u = parseSameOriginWebUrl("/account", origin);
    expect(u.href).toBe("https://app.example.test/account");
  });

  it("cho phép URL tuyệt đối cùng origin", () => {
    const u = parseSameOriginWebUrl(
      "https://app.example.test/reports", origin
    );
    expect(u.origin).toBe(origin);
  });

  it.each([
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///etc/example",
    "//evil.test/path",
    "https://app.example.test.evil.test/",
    "https://user@app.example.test/",
    "http://app.example.test/",
    " https://app.example.test/",
    "https://app.example.test/\nnext"
  ])("từ chối URL ngoài chính sách: %s", (candidate) => {
    expect(() => parseSameOriginWebUrl(candidate, origin)).toThrow();
  });
});

describe("approved docs URL policy", () => {
  it("cho phép đúng host HTTPS", () => {
    expect(
      parseApprovedDocsLink("https://docs.example.test/guide").hostname
    ).toBe("docs.example.test");
  });

  it.each([
    "http://docs.example.test/guide",
    "https://docs.example.test.evil.test/",
    "https://docs.example.test@evil.test/",
    "https://other.test/",
    "https://user@docs.example.test/",
    "ftp://docs.example.test/",
    "/relative"
  ])("từ chối link không thuộc allowlist: %s", (candidate) => {
    expect(() => parseApprovedDocsLink(candidate)).toThrow();
  });
});
```

Các test tập trung vào **điều kiện parser và allowlist**. Khi có URL được biểu diễn dưới những dạng đặc biệt, bổ sung regression theo browser/runtime thực tế. Nếu cho phép port riêng, `mailto:` hay relative URL ở một sink khác, dùng **bộ test riêng cho sink đó**, không nới hàm chung.

## 40. Kiểm thử Python và API redirect

Ví dụ với `approved_docs_url` ở mục 29:

```python
import pytest

@pytest.mark.parametrize("url", [
    "http://docs.example.test/guide",
    "https://docs.example.test.evil.test/guide",
    "https://docs.example.test@evil.test/guide",
    "https://user@docs.example.test/guide",
    "javascript:example",
    "file:///etc/example",
    "//docs.example.test/guide",
    "/guide",
    " https://docs.example.test/guide",
    "https://docs.example.test:443/guide",
])
def test_disallowed_urls(url):
    with pytest.raises(ValueError):
        approved_docs_url(url)

def test_approved_docs_link():
    assert (
        approved_docs_url("https://docs.example.test/guide")
        == "https://docs.example.test/guide"
    )
```

Trong ví dụ Python này, explicit `:443` bị từ chối do policy `netloc` phải đúng chính xác. Hàm JS WHATWG ở mục 9 có thể normalize default port và chấp nhận URL tương ứng. **Đó là khác biệt chủ ý của hai policy minh họa**; khi một URL đi qua cả frontend và backend, phải xác định **hợp đồng chung** (ví dụ chỉ dùng resource keys hoặc dạng canonical do backend phát hành), không giả định hai parser sẽ cho kết quả giống nhau.

### Integration test cho redirect và SSRF

Trong môi trường kiểm thử được cấp quyền, tạo fake partner server và fake redirect endpoint:

1. URL ban đầu thuộc host allowlist.
2. Server trả 302 sang host không được phép.
3. HTTP client cấu hình `redirect: "error"` hoặc redirect handler có chính sách sẽ **không gửi request** tới host lạ.
4. Redirect loop vượt số hop bị dừng.
5. Response quá lớn hoặc chậm bị dừng theo quota.
6. Logs không ghi raw credential/secret URL.
7. Egress policy chặn kết nối tới mạng không được phép.

Không cần truy cập metadata service thật hoặc host riêng tư thật để kiểm thử. Dùng fixture server/network nội bộ dành riêng cho test.

## 41. Kiểm thử trình duyệt với Playwright

Một kiểm thử browser xác nhận **UI chỉ tạo liên kết theo policy**:

```javascript
import { test, expect } from "@playwright/test";

test("liên kết tài liệu chỉ trỏ tới host được duyệt", async ({ page }) => {
  await page.goto("/docs-demo");

  // Giả định UI có input #linkInput và button #applyLink.
  await page.locator("#linkInput").fill(
    "https://docs.example.test/guide"
  );
  await page.locator("#applyLink").click();

  await expect(page.locator("#documentLink")).toHaveAttribute(
    "href",
    "https://docs.example.test/guide"
  );
});

test("URL ngoài allowlist không được gán vào link", async ({ page }) => {
  await page.goto("/docs-demo");

  await page.locator("#linkInput").fill(
    "https://docs.example.test.evil.test/"
  );
  await page.locator("#applyLink").click();

  const href = await page.locator("#documentLink").getAttribute("href");
  expect(href).not.toBe(
    "https://docs.example.test.evil.test/"
  );
});
```

Đây là **test minh họa**, giả định ứng dụng có route và selectors tương ứng. Nên còn assert UI hiển thị lỗi phù hợp và không điều hướng ra khỏi ứng dụng. Không cần click vào host không được phê duyệt hoặc truy cập website ngoài trong test.

Đối với browser CSP, kiểm tra `Content-Security-Policy` header thực và hành vi ở browser mục tiêu. Đừng dựa duy nhất vào DOM test giả lập để kết luận CSP hoặc URL navigation đã được cưỡng chế đúng.

## 42. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "URL parser chấp nhận nên URL an toàn." | Parse hợp lệ khác permission và destination policy. |
| "Chỉ cần HTTPS là chống XSS và SSRF." | Host/port/path/redirect/DNS/IP/quyền vẫn cần kiểm tra. |
| "Chặn `javascript:` bằng `includes` là đủ." | Cần parser, scheme allowlist và chính sách sink. |
| "Một chuỗi bắt đầu bằng `/` chắc chắn same-origin." | `//host` có thể chỉ sang host mới. |
| "Host bắt đầu bằng `docs.example.test` là trusted." | Có thể là domain giả hoặc userinfo. |
| "`https://trusted@evil` có host trusted." | Host thực tế sau `@` là evil. |
| "Gọi `encodeURIComponent` đã validate scheme." | Nó chỉ encode một thành phần URL. |
| "HTML escaping sẽ chặn `javascript:` trong href." | URL scheme validation là lớp riêng. |
| "`CSS.escape` sửa URL trong CSS." | `CSS.escape` dành cho selector identifiers. |
| "Mọi CSS `url()` với `javascript:` đều chạy JS trên browser hiện đại." | Hành vi phụ thuộc engine/sink; không được suy rộng. |
| "`data:` và `blob:` luôn phải bị cấm trong mọi ứng dụng." | Có use case hợp lệ, nhưng cần policy và nguồn tạo riêng. |
| "Cùng origin là cùng quyền truy cập mọi resource." | Authorization theo object/tenant vẫn bắt buộc. |
| "Host allowlist đủ chống SSRF." | Còn DNS/IP/egress/redirect/credential/response controls. |
| "Validate URL đầu tiên là đủ cho redirect chain." | Mỗi hop cần policy hoặc chặn redirect. |
| "Frontend validate URL nên backend không cần." | Backend là sink độc lập, có quyền/network khác. |
| "Python/Java/Go parse URL giống browser." | Các parser/normalization có khác biệt. |
| "CSP làm raw URL ở mọi sink an toàn." | CSP defense-in-depth, không thay allowlist. |
| "Một URL từ DB đáng tin hơn URL từ request." | Stored URL có thể là second-order injection. |
| "Signed URL có HTTPS nên có thể log toàn bộ." | Query có thể chứa bearer token hoặc dữ liệu riêng. |
| "Một HTML sanitizer là đủ cho mọi href, src, CSS." | Còn chính sách tag, scheme, host và mục tiêu nghiệp vụ. |
| "Chỉ cần regex chung cho URL." | URL parsing phức tạp, phải có policy theo sink. |

## 43. Tình huống tổng hợp: ứng dụng hiển thị tài liệu, ảnh và webhook

Một ứng dụng đa tenant có các tính năng:

- Mở hướng dẫn sản phẩm ở host tài liệu.
- Hiển thị ảnh đại diện từ CDN.
- Cho người dùng chọn theme CSS.
- Xuất báo cáo và tải file bằng signed URL.
- Kết nối webhook với một số đối tác.
- Tạo link “Quay lại” sau đăng nhập.

### Thiết kế an toàn theo chức năng

1. **Docs link:** Chỉ HTTPS tới `docs.example.test` hoặc `help.example.test`, không userinfo/port khác.
2. **Avatar:** Client gửi asset ID, backend trả URL CDN từ bộ nhớ/metadata đã kiểm tra quyền; frontend không nhận arbitrary image URL.
3. **Theme:** Enum `default/sea/dark` map sang CSS classes; không cho raw `@import` hoặc `url()`.
4. **Tải báo cáo:** Server xác minh report và tenant, cấp signed URL ngắn hạn hoặc truyền file qua API được phân quyền.
5. **Webhook:** Nếu chỉ tích hợp các nhà cung cấp cố định, dùng partner key; nếu cho URL tùy chỉnh, phải có SSRF hardening mạnh gồm DNS/IP/redirect/egress.
6. **Post-login redirect:** Dùng route key hoặc same-origin policy, không cho phép arbitrary HTTPS URL.
7. **HTML rich text:** Sanitizer loại bỏ tag/attribute không phép; mọi link được duyệt scheme và host theo policy.
8. **Browser:** CSP/Trusted Types, referrer policy và iframe sandbox được cấu hình theo nhu cầu, không thay server checks.
9. **Jobs:** Worker validate lại saved URLs trước khi dùng.
10. **Testing:** Browser, frontend unit, backend URL policy và integration network/redirect đều có ca riêng.

```mermaid
flowchart LR
    A[Request / saved URL / AI output] --> B[Typed schema + AuthZ]
    B --> C{URL dùng để làm gì?}
    C -->|Docs link| D[HTTPS + host allowlist]
    C -->|Avatar| E[Asset ID → CDN URL]
    C -->|Theme| F[Enum → CSS class]
    C -->|Redirect| G[Route key / same-origin]
    C -->|Server fetch| H[Partner key / SSRF egress]
    D --> I[Validate before use]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J[Browser / HTTP client / audit]
```

**Không dùng một flag chung `isSafeUrl` cho mọi loại dữ liệu.** URL tài liệu được phép mở trên browser có thể không được phép fetch từ server; ảnh CDN không phải form action; CSS theme không nên chứa raw stylesheet source.

## 44. Checklist review URL scheme validation

- [ ] Đã xác định URL đến từ request, query/hash, postMessage, DB, queue, CMS, API, webhook hay AI tool?
- [ ] Sink thật là `href`, `src`, `srcset`, CSS `url()`, iframe, form, browser navigation, HTTP redirect hay server fetch?
- [ ] Mỗi sink có **scheme allowlist riêng**, không chỉ blacklist `javascript:`?
- [ ] Nếu chỉ cần resource ID/route key, có thể loại bỏ raw URL input không?
- [ ] URL được parse bằng API chuẩn của chính môi trường sẽ dùng nó?
- [ ] Có kiểm tra kiểu, độ dài, leading/trailing whitespace và control characters?
- [ ] Scheme đã parse có thuộc allowlist, có phân biệt HTTP/HTTPS theo policy?
- [ ] Origin/hostname/port có được so chính xác, không chỉ dùng `startsWith`?
- [ ] Có chặn userinfo/credentials ngoài nhu cầu?
- [ ] Có xét URL relative, scheme-relative, backslash, IDN, IPv6 và canonicalization?
- [ ] Có hiểu sự khác biệt parser giữa browser, backend, proxy và HTTP client?
- [ ] Path/query/fragment có được kiểm tra theo nghiệp vụ, không dùng string prefix thay authorization?
- [ ] Đã dùng chính canonical URL được duyệt ở sink, tránh kiểm tra một giá trị rồi dùng giá trị khác?
- [ ] `mailto:`/`tel:`/`data:`/`blob:` có chính sách theo tính năng thay vì mở chung?
- [ ] Ảnh, iframe, form và CSS có URL policy theo ngữ nghĩa riêng?
- [ ] `srcset` và stylesheet imports có được kiểm soát như những cấu trúc nhiều URL?
- [ ] CSS user customization có thể chuyển thành enum/class hoặc asset ID không?
- [ ] Rich HTML sanitizer có policy tag/attr/scheme, và có thêm host allowlist khi cần?
- [ ] Có tránh raw URL/HTML/CSS concatenation sau bước validation/sanitize?
- [ ] Browser có CSP phù hợp và các ranh giới khác như iframe sandbox, referrer policy?
- [ ] HTTP redirect có chặn open redirect, route key và xác nhận target?
- [ ] Backend fetch có DNS/IP/egress/redirect/credential/response-size/timeout controls?
- [ ] Mỗi redirect hop có được revalidate hoặc auto-follow bị tắt?
- [ ] Dữ liệu object/tenant và signed URLs có được authorization, scope, TTL và che trong log?
- [ ] Saved URLs từ DB/queue có được validate lại ở lúc sử dụng?
- [ ] AI tool không cho prompt/content ngoài tự chọn URL, headers hoặc quyền service?
- [ ] Có unit tests theo sink, integration tests bằng browser và HTTP test server, regression khi upgrade parsers?
- [ ] Error response/log/APM không lộ raw URLs có token, credentials hoặc network topology?

## 45. Ghi nhớ

**URL scheme validation** là kiểm tra **loại URL được phép sử dụng ở một sink cụ thể**, bằng cách parse URL rồi áp dụng allowlist cho scheme và các thành phần cần thiết như **origin, hostname, port, credentials, path và đích nghiệp vụ**. Chỉ dùng `https:` không đủ để bảo vệ mọi luồng; `javascript:`, `data:`, `blob:`, `file:`, `mailto:` và custom schemes phải được xử lý theo **mục đích rõ ràng**.

Đối với liên kết và navigation, ưu tiên **route/resource ID** hoặc URL parser với policy same-origin/approved hosts. Đối với CSS, ưu tiên **class/asset allowlist**, không dùng raw `url()`/`@import` từ user. Đối với backend fetch, cần **SSRF hardening**, gồm DNS/IP/egress, redirect và resource limits. **HTML escaping, CSS escaping, CSP, HSTS, Trusted Types và sanitizer là các lớp khác, không thay thế nhau**.

**Bất biến quan trọng:** Người dùng chỉ được yêu cầu **một hành động hoặc tài nguyên được phép**; họ không được tự quyết định **giao thức, host, tài nguyên nội bộ, nơi điều hướng hay quyền mạng** mà trình duyệt và server sẽ sử dụng.


