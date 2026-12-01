# Allowlist hostname: giới hạn nguồn URL trong CSS và giao diện web

## 1. Vì sao hostname allowlist là một biện pháp phòng chống injection?

Website có thể tham chiếu ảnh, font chữ, stylesheet, biểu tượng và các tài nguyên khác qua URL. Trong CSS, URL xuất hiện ở các thuộc tính như `background-image`, `mask-image`, `cursor`, hoặc chỉ thị `@font-face` và `@import`. Nếu ứng dụng cho dữ liệu không đáng tin quyết định đích URL tùy ý, trình duyệt hoặc dịch vụ backend có thể kết nối đến một máy chủ mà hệ thống không dự định sử dụng.

Ví dụ một tính năng đổi ảnh nền:

~~~css
/* Nguồn ảnh do hệ thống kiểm soát. */
.banner {
  background-image: url("/assets/banners/default.webp");
}
~~~

Nếu lập trình viên lại nhận raw URL rồi nối thành source CSS:

~~~javascript
// KHÔNG AN TOÀN: rawUrl vừa quyết định destination,
// vừa tham gia tạo cú pháp CSS.
function unsafeBanner(element, rawUrl) {
  element.style.cssText =
    "background-image: url(" + rawUrl + ")";
}
~~~

thì xuất hiện **hai ranh giới tin cậy**:

- **CSS syntax:** input được ghép vào đoạn văn bản mà CSS parser sẽ phân tích như cú pháp.
- **URL destination:** URL có thể trỏ đến một domain ngoài chính sách, làm browser hoặc server phát sinh network request không mong muốn.

**Allowlist hostname** là việc chỉ chấp nhận hostname thuộc **một tập được tổ chức định nghĩa và kiểm soát**, mặc định từ chối mọi hostname ngoài tập đó. Ví dụ, một dashboard có thể chỉ cho phép ảnh từ `static.example.org` và `images.example.org`, không phải từ mọi hostname trên Internet.

~~~text
Được phép (theo chính sách ví dụ):
    static.example.org
    images.example.org

Không được phép:
    unknown-cdn.test
    static.example.org.evil.test
    fake-static.example.org
    127.0.0.1
~~~

Hostname allowlist **không phải một bộ bảo đảm an toàn tuyệt đối**. Sau khi xác minh hostname, ứng dụng vẫn phải xem **scheme, port, đường dẫn, nguồn nội dung, quyền tài nguyên, redirects và ngữ cảnh mà URL được dùng**.

Bài **“Allowlist hostname”** thuộc chương **“CSS và URL”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu lỗ hổng khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở CSS/URL, mục tiêu là giữ URL và CSS structure do chương trình kiểm soát, hạn chế những nguồn mạng có thể được sử dụng và bảo vệ dữ liệu ở từng sink.

### Kết quả học tập

Sau bài học bạn có thể:

1. Phân biệt **hostname, domain, origin, scheme, port, path, query và fragment**.
2. Hiểu vì sao `includes`, `startsWith` hoặc `endsWith` tùy tiện không đủ để xác thực host.
3. Dùng URL parser chuẩn và allowlist chính xác theo resource type.
4. Xử lý trường hợp host giả, userinfo, IDN/Unicode, trailing dot, relative URL và IP literal.
5. Phân biệt **CSS URL grammar escaping** với **hostname validation**.
6. Thiết kế nguồn ảnh, stylesheet và font theo policy riêng.
7. Biết khi nào cần thêm CSP, quyền trên asset, network egress và chống SSRF.
8. Viết test theo đúng các tình huống dễ vượt ranh giới.

## 2. URL xuất hiện ở đâu trong CSS?

| Cú pháp CSS | Tài nguyên | Điều cần kiểm soát |
| --- | --- | --- |
| `background-image: url(...)` | Ảnh nền | Host, scheme, kích thước, tracking |
| `border-image-source: url(...)` | Ảnh viền | Nguồn ảnh và CSS grammar |
| `list-style-image: url(...)` | Ảnh ký hiệu danh sách | Nguồn ảnh |
| `cursor: url(...), auto` | Tài nguyên con trỏ | Nguồn và loại file |
| `mask-image: url(...)` | Mask | Nguồn ảnh, quyền riêng tư |
| `@font-face { src: url(...) }` | Font | Host font, CORS, kích thước |
| `@import url(...)` | Stylesheet | Độ tin cậy của **CSS code** được import |
| CSS image functions | Tài nguyên được tham chiếu | Ngữ pháp CSS ở vị trí cụ thể |

Ví dụ stylesheet do ứng dụng sở hữu:

~~~css
@font-face {
  font-family: "UiSans";
  src: url("/fonts/ui-sans.woff2") format("woff2");
}

.card {
  background-image: url("/assets/cards/neutral.webp");
}

.badge {
  mask-image: url("/assets/icons/check.svg");
}
~~~

Các URL literal trên dễ audit hơn URL được ghép từ request. Đặc biệt, **stylesheet từ `@import`** không tương đương một ảnh: CSS nhập vào có thể thay đổi nhiều selectors, tạo thêm requests và ảnh hưởng giao diện rộng hơn một file ảnh.

## 3. Hostname không phải toàn bộ URL

Một URL tuyệt đối có cấu trúc:

~~~text
https://static.example.org:443/media/banner.webp?v=2#preview
  |            |          |        |            |     |
scheme      hostname     port     path         query fragment
~~~

- **Scheme:** `https:`, `http:` hoặc scheme khác.
- **Hostname:** tên máy chủ do URL parser nhận diện.
- **Port:** cổng kết nối, có thể được parser chuẩn hóa nếu là cổng mặc định.
- **Origin:** về cơ bản là bộ `(scheme, host, port)` theo mô hình web, không chỉ hostname.
- **Path:** nơi định danh tài nguyên ở máy chủ.
- **Query:** tham số phía sau `?`.
- **Fragment:** định danh phía client sau `#`; thường không được gửi trong HTTP request.
- **Userinfo:** phần tên người dùng/mật khẩu có thể nằm trước dấu `@` trong URL.

| Loại kiểm tra | Câu hỏi |
| --- | --- |
| Hostname allowlist | Host thực sự có nằm trong tập tin cậy? |
| Origin policy | Giao thức và cổng có đúng mục đích không? |
| Resource policy | URL đang trỏ đến ảnh/font/CSS hoặc asset đã duyệt? |
| Authorization | Actor/tenant có quyền đọc tài nguyên đó? |
| Network policy | Đích IP, redirect và đường đi mạng có được phép? |
| CSS/HTML encoding | URL được biểu diễn đúng grammar của sink không? |

**Một hostname đúng không chứng minh rằng URL đúng về mọi phương diện.** Ví dụ, CDN cho phép người dùng tải file lên có thể chứa cả tài nguyên đã duyệt và nội dung không đáng tin dưới cùng hostname.

## 4. Sơ đồ các ranh giới tin cậy

~~~mermaid
flowchart TD
    A["Input URL từ HTTP / DB / CMS / AI"] --> B["Kiểm tra schema, độ dài, ký tự điều khiển"]
    B --> C["URL parser chuẩn"]
    C --> D{"Scheme, hostname, port,<br/>userinfo đúng policy?"}
    D -->|Không| E["Reject + audit metadata"]
    D -->|Có| F{"Loại sink?"}
    F -->|HTML img.src| G["DOM property + kiểm soát asset"]
    F -->|CSS url| H["CSS-safe asset builder / preset"]
    F -->|CSS import/font| I["Nguồn stylesheet/font đã duyệt"]
    F -->|Server fetch| J["SSRF controls:<br/>DNS, IP, redirects, egress"]
    G --> K["Browser request"]
    H --> K
    I --> K
    J --> L["Backend HTTP client"]
    M["Resource ID + tenant authorization"] -.-> G
    M -.-> H
    N["CSP và giới hạn tài nguyên"] -.-> K
~~~

Điểm quyết định quan trọng là **phân loại sink trước khi quyết định allowlist**. Một host hợp lệ cho ảnh không nhất thiết hợp lệ cho stylesheet, JavaScript hoặc một request mạng từ backend.

## 5. Vì sao kiểm tra substring URL là sai?

### 5.1. Kiểm tra `includes` trên raw URL

~~~javascript
// ANTI-PATTERN.
if (rawUrl.includes("static.example.org")) {
  useResource(rawUrl);
}
~~~

Những chuỗi sau đều chứa tên host tin cậy nhưng không có cùng hostname thực:

~~~text
https://static.example.org.evil.test/img/a.webp
https://evil.test/path/static.example.org/a.webp
https://static.example.org@evil.test/img/a.webp
~~~

Ở dòng cuối, `static.example.org` nằm trong **userinfo**, còn hostname là `evil.test`. Không nên xác định host bằng một chuỗi con trong URL.

### 5.2. Kiểm tra `startsWith`

~~~javascript
// ANTI-PATTERN: suffix hostname vẫn có thể thay đổi.
rawUrl.startsWith("https://static.example.org")
~~~

Một host dài hơn có thể bắt đầu bằng chính những ký tự đó. Scheme/host còn có cơ chế canonicalization riêng, vì vậy prefix raw string khó bảo đảm chính xác.

### 5.3. Kiểm tra `endsWith` thiếu ranh giới

~~~javascript
// ANTI-PATTERN: đuôi ký tự không phải ranh giới nhãn DNS.
host.endsWith("example.org")
~~~

Muốn xác định subdomain, phải có **dấu chấm ngăn cách nhãn** theo đúng domain gốc; tốt hơn nữa là dùng exact hostname nếu có thể.

## 6. Chính sách ưu tiên: hostname chính xác, deny by default

Nếu hệ thống chỉ cần hai host ảnh:

~~~javascript
const IMAGE_HOSTS = new Set([
  "static.example.org",
  "images.example.org",
]);
~~~

Sau khi parse URL, kiểm tra:

~~~javascript
if (!IMAGE_HOSTS.has(url.hostname)) {
  throw new Error("Unsupported image hostname");
}
~~~

Cách này có những lợi ích:

- Host chưa được công bố mặc định không được dùng.
- Một subdomain mới không tự có quyền.
- Tên host của môi trường staging/upload không bị lẫn vào production.
- Phù hợp với nguyên tắc **cấp quyền tối thiểu**.
- Khi thêm một đối tác mới, phải có thay đổi policy rõ ràng.

### 6.1. Khi nào dùng wildcard subdomain?

Chỉ cân nhắc nếu tổ chức **thực sự quản trị toàn bộ cây subdomain** được cho phép, bao gồm quyền tạo DNS records, CNAME, cấp phát tenant và nội dung được phục vụ.

~~~javascript
function withinApprovedSubdomain(hostname, root) {
  return hostname === root ||
    hostname.endsWith("." + root);
}
~~~

Giả sử `root="assets.example.org"`:

| Hostname | Kết quả |
| --- | --- |
| `assets.example.org` | Khớp |
| `a.assets.example.org` | Khớp |
| `a.b.assets.example.org` | Khớp |
| `notassets.example.org` | Không khớp |
| `assets.example.org.evil.test` | Không khớp |

**Cảnh báo:** hàm này chỉ kiểm tra ranh giới tên DNS, không chứng minh mọi subdomain đáng tin. `hostname` cần là giá trị đã canonicalize theo URL parser, còn `root` phải là literal do deployment quản lý. Nếu subdomain có thể được user cấp phát hoặc takeover, tránh wildcard.

## 7. Scheme, port và userinfo phải được kiểm soát

Cùng hostname không có nghĩa cùng origin hoặc cùng hành vi:

~~~text
https://static.example.org/media/a.webp
http://static.example.org/media/a.webp
https://static.example.org:8443/media/a.webp
~~~

Nếu chính sách cần HTTPS trên cổng chuẩn, phải kiểm tra thêm:

~~~javascript
function originFieldsAllowed(url) {
  return url.protocol === "https:" &&
    url.hostname === "static.example.org" &&
    url.port === "" &&
    url.username === "" &&
    url.password === "";
}
~~~

Đối với WHATWG URL parser, default port như 443 của HTTPS thường được chuẩn hóa khiến `url.port === ""`. Không dùng quy tắc này y nguyên cho mọi URL parser khác. Nếu chính sách yêu cầu nhận biết **port có được viết tường minh** hay không, cần kiểm thử và quy định riêng.

**Userinfo nên bị từ chối** trong những URL ảnh, font, stylesheet thông thường: nó hiếm khi cần và dễ tạo nhầm lẫn về hostname. Không chấp nhận vì chuỗi domain tin cậy xuất hiện ở trước ký tự `@`.

## 8. JavaScript: validator cho ảnh CDN

Ví dụ ứng dụng chỉ nhận **URL HTTPS tuyệt đối** từ hai hostname đã duyệt, không nhận userinfo, port ngoài mặc định, trailing-dot hostname hoặc raw control chars.

~~~javascript
const ALLOWED_IMAGE_HOSTS = new Set([
  "static.example.org",
  "images.example.org",
]);

function validateImageCdnUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 ||
      raw.length > 2048 ||
      raw !== raw.trim()) {
    throw new Error("Invalid URL");
  }

  // Check trước khi URL parser tự normalize một số ký tự.
  if (/[\u0000-\u001f\u007f]/u.test(raw)) {
    throw new Error("Control character");
  }

  let url;
  try {
    // Không có base: reject relative URLs.
    url = new URL(raw);
  } catch {
    throw new Error("Invalid URL syntax");
  }

  if (url.protocol !== "https:") {
    throw new Error("HTTPS is required");
  }
  if (!ALLOWED_IMAGE_HOSTS.has(url.hostname)) {
    throw new Error("Unsupported image hostname");
  }
  if (url.hostname.endsWith(".")) {
    throw new Error("Trailing-dot host not allowed");
  }
  if (url.port !== "") {
    throw new Error("Unsupported port");
  }
  if (url.username !== "" || url.password !== "") {
    throw new Error("Userinfo not allowed");
  }

  return url.href;
}
~~~

**Phạm vi:** đây là **destination validator cho ảnh được browser tải**, không phải bộ chống SSRF, không kiểm tra file thật là ảnh, không xác minh quyền asset và không cho phép dùng URL như CSS source tùy ý. Ứng dụng cần áp thêm resource/ownership policy theo nhu cầu.

### 8.1. Dùng đúng giá trị đã được parse và kiểm tra

~~~javascript
const approvedUrl = validateImageCdnUrl(userSelectedUrl);

const img = document.createElement("img");
img.alt = "Ảnh minh họa";
img.src = approvedUrl;
container.replaceChildren(img);
~~~

Ưu điểm:

- DOM property không yêu cầu dựng raw HTML source.
- Giá trị `img.src` là URL mà parser đã đánh giá.
- Scheme và host được giới hạn trước khi tạo network request.

Vẫn cần lưu ý redirect, quyền riêng tư, referrer và việc nguồn ảnh có thể thay đổi nội dung.

### 8.2. Nếu product chỉ cần ảnh từ storage nội bộ

Không cần nhận full URL từ client. Dùng `asset_id` rồi server xác thực quyền và tạo route ảnh. Một API thu hẹp chức năng thường ít rủi ro hơn cố gắng “làm sạch” URL tùy ý.

## 9. IDNA và Unicode: host nhìn giống chưa chắc cùng host

Hostname quốc tế hóa (IDN) có thể chứa Unicode và được biểu diễn trong dạng ASCII/Punycode theo quy tắc IDNA của URL parser. Một hostname có các ký tự trông tương tự Latin có thể thực ra là một tên khác.

Những điểm cần nhớ:

1. Lưu allowlist dưới dạng **hostname canonical ASCII** thuộc quyền quản trị.
2. So sánh **hostname do URL parser trả về**, không so chuỗi “nhìn có vẻ giống”.
3. Không tự thay các ký tự Unicode giống dấu chấm/dấu gạch ngang bằng regex tùy tiện.
4. Kiểm thử đồng nhất giữa frontend parser (WHATWG URL) và backend parser nếu cả hai cùng thực thi policy.
5. Không dùng fuzzy matching hoặc so sánh không phân biệt những ký tự hình dạng giống nhau.

Ví dụ validator ở mục 8 chỉ cho exact `static.example.org` và `images.example.org`. Các Unicode host khác sau parsing không trùng tập sẽ bị reject.

### 9.1. Hostname chữ hoa và dấu chấm cuối

DNS hostname thông thường không phân biệt case; URL parser sẽ canonicalize hostname của những URL phổ biến. Vì vậy raw URL `HTTPS://STATIC.EXAMPLE.ORG/...` có thể được parse thành hostname lowercase và đi qua exact allowlist.

Một host như `static.example.org.` có dấu chấm cuối có thể tương đương trong DNS, nhưng ví dụ trên **chọn từ chối** để policy đơn giản và test rõ. Một hệ thống khác có thể chuẩn hóa trailing dot trước khi so sánh; phải làm nhất quán trong toàn pipeline và không bỏ qua rủi ro parser mismatch.

## 10. IP literal, IPv6 và địa chỉ mạng nội bộ

URL có thể dùng địa chỉ IP thay tên miền:

~~~text
https://192.0.2.10/media/a.webp
https://[2001:db8::10]/media/a.webp
~~~

Các địa chỉ trên dùng dải dành cho tài liệu minh họa. Trong chính sách hostname exact, chúng **không khớp allowlist** và bị từ chối.

Nhưng có sự khác biệt lớn giữa **browser tải URL** và **backend tải URL**.

- Với browser, các network requests chịu chính sách trình duyệt và CSP trong phạm vi tương ứng. Hostname allowlist là lớp quyết định đích mà sản phẩm cho phép.
- Với backend, một HTTP client có thể truy cập mạng riêng, loopback hoặc metadata services. Hostname allowlist **chỉ là bước đầu của chống SSRF**.

Đặc biệt, một DNS name có thể được phân giải tới IP không mong muốn, theo CNAME chain hoặc thay đổi giữa lúc kiểm tra và lúc kết nối. Nếu server tự fetch, cần policy DNS/IP và network egress độc lập.

## 11. CSS url() có ngôn ngữ riêng: đừng nối raw URL

CSS `url(...)` có quy tắc tokenization, quoting và escaping khác HTML attribute hoặc URL syntax.

Ví dụ literal do code sở hữu:

~~~css
.hero {
  background-image: url("/assets/banners/hero.webp");
}
~~~

Ví dụ sai:

~~~javascript
// ANTI-PATTERN: raw input quyết định CSS source.
element.style.cssText =
  "background-image: url(" + rawUrl + ")";
~~~

**Một URL có hostname hợp lệ vẫn có thể chứa ký tự đặc biệt đối với CSS grammar.** Kiểm tra `url.hostname` không bảo đảm chuỗi `rawUrl` có thể được nội suy an toàn thành một CSS value trong mọi ngữ cảnh.

### 11.1. Ba lớp khác nhau

| Lớp | Câu hỏi | Phòng vệ |
| --- | --- | --- |
| CSS grammar | Dữ liệu có thoát khỏi `url(...)` hoặc đổi declaration? | Không ghép raw CSS; CSS-safe serialization/preset |
| URL destination | URL trỏ tới hostname, scheme và origin nào? | URL parser + allowlist |
| Resource trust | File được tải có đáng tin và thuộc quyền không? | Asset mapping, content checks, authorization |

### 11.2. Vì sao `CSS.escape` không đủ?

`CSS.escape(...)` chủ yếu dành cho escape **CSS identifiers** như tên class/ID dùng trong selectors. Nó **không phải URL validator** và không phải một encoder đa năng để đưa arbitrary string vào mọi CSS value.

`encodeURIComponent` cũng chỉ phù hợp cho **URL components**, không có chức năng validate hostname hoặc serialize toàn bộ CSS grammar. Không dùng hai API này thay cho việc kiểm soát cấu trúc source CSS.

### 11.3. Không đánh đồng CSS URL với javascript: link

Trong trình duyệt hiện đại, một `javascript:` URL trong CSS image property thông thường **không nên được đánh đồng** với một `a.href="javascript:..."` hoặc `script.src`. Các URL consumers có semantics khác nhau. Dù không thực thi JavaScript theo cách đó, CSS injection vẫn có thể làm tải tài nguyên ngoài, ảnh hưởng giao diện và quyền riêng tư.

## 12. Thiết kế mạnh hơn: dùng asset ID hoặc theme preset

Nếu một sản phẩm chỉ cần cho người dùng chọn banner, **đừng để họ nhập full URL**.

Client:

~~~json
{
  "banner": "spring_campaign"
}
~~~

Frontend mapping literal:

~~~javascript
const BANNER_ASSETS = Object.freeze({
  spring_campaign: "/assets/banners/spring.webp",
  autumn_campaign: "/assets/banners/autumn.webp",
  neutral: "/assets/banners/neutral.webp",
});

function setBanner(element, bannerKey) {
  if (!Object.prototype.hasOwnProperty.call(
    BANNER_ASSETS, bannerKey
  )) {
    throw new Error("Unsupported banner");
  }

  // URL và CSS syntax do code kiểm soát toàn bộ.
  const asset = BANNER_ASSETS[bannerKey];
  element.style.backgroundImage = 'url("' + asset + '")';
}
~~~

Với thiết kế này, giá trị bên ngoài chỉ là **key chọn một hành động đã cho phép**, không thể tự thêm hostname hay thay đổi CSS grammar. Các asset URLs được code định nghĩa bằng literal không có cú pháp CSS bất ngờ.

### 12.1. Nếu sử dụng asset ID động

~~~javascript
function bannerRoute(assetId) {
  if (typeof assetId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(assetId)) {
    throw new Error("Invalid asset ID");
  }
  return "/assets/banners/" + encodeURIComponent(assetId) + ".webp";
}
~~~

Một ID có format hợp lệ vẫn phải được **server xác minh quyền theo actor/tenant**, và endpoint phải bảo vệ truy cập mỗi lần tải. Cấu trúc URL sinh ra được cố định; tránh việc user quyết định hostname hoặc raw CSS.

Nếu URL có signed token hoặc path phức tạp, đừng copy phép nối này cho arbitrary URL; cân nhắc phần tử `img` hoặc một serializer CSS URL có contract rõ.

## 13. Khi phải hiển thị ảnh ngoài, ưu tiên DOM img.src

Nếu product thực sự cần ảnh từ hai CDN đã được duyệt:

~~~javascript
function showExternalImage(container, rawUrl) {
  const approvedUrl = validateImageCdnUrl(rawUrl);

  const image = document.createElement("img");
  image.alt = "Ảnh đã chọn";
  image.loading = "lazy";
  image.src = approvedUrl;

  container.replaceChildren(image);
}
~~~

Ở đây URL không đi qua phép nối CSS source; HTML DOM property giữ giá trị là URL. Tuy nhiên:

- Source host vẫn có thể phục vụ nội dung thay đổi.
- Request ảnh có thể tiết lộ metadata theo browser/referrer policy.
- URL có thể mang query token hoặc tracking identifier.
- Tài nguyên private vẫn cần authorization riêng.
- Browser/CSP có thể hạn chế tải, nhưng không thay app-side policy.

**`img.src` không tự lọc hostname.** Nếu bỏ bước validate, việc dùng DOM API thay `innerHTML` chỉ loại một lớp HTML injection, chưa kiểm soát đích mạng.

## 14. @import: stylesheet cần policy chặt hơn ảnh

`@import` tải **một stylesheet**:

~~~css
@import url("/css/theme-base.css");
~~~

Nếu cho khách hàng nhập một URL `@import`:

~~~css
/* KHÔNG NÊN khi source do client quyết định. */
@import url("https://unreviewed.example/theme.css");
~~~

thì ứng dụng trao cho stylesheet ngoài ảnh hưởng lớn đến UI và khả năng phát sinh những requests khác. Một hostname allowlist dành cho **images** không tự cấp quyền cho **CSS code**.

### 14.1. Dùng theme ID và source đã duyệt

~~~json
{"theme": "dark"}
~~~

Server hoặc frontend map `dark`/`light` sang class hoặc stylesheet do build/deployment quản lý. Nếu phải tải từ CDN, policy nên chỉ định **exact stylesheet assets/version** thay vì mọi file trên host.

### 14.2. CSS có thể gây tác động bảo mật dù không chạy JavaScript

Stylesheet ngoài có thể:

- Ẩn/hiện thành phần làm sai trạng thái mà người dùng thấy.
- Thay đổi trình bày nút bấm, cảnh báo, thông báo.
- Tạo các network requests tới tài nguyên trong CSS rules.
- Trong một số mô hình đe dọa, kết hợp selectors và tải tài nguyên để suy luận thông tin DOM/attribute.
- Gây tải resource lớn hoặc công việc layout/phân tích phức tạp.

Vì vậy **không được suy luận arbitrary CSS là an toàn chỉ vì khác JavaScript**.

## 15. @font-face: font hostname policy riêng

Ví dụ font do hệ thống quản lý:

~~~css
@font-face {
  font-family: "ProductSans";
  src: url("https://static.example.org/fonts/product.woff2")
       format("woff2");
  font-display: swap;
}
~~~

Font có đặc điểm tải riêng, thường cần CORS phù hợp với web fonts, file integrity/version và giới hạn kích thước. Nếu cho phép font ngoài, kiểm tra:

1. Exact host hoặc origin dành cho font.
2. Scheme HTTPS và đúng port.
3. Nguồn file/phiên bản đã phê duyệt.
4. CSP `font-src` thích hợp.
5. Không cho user thay nguyên một `@font-face` rule.
6. Privacy, consent và hiệu năng khi tải ngoài.

**Nguồn ảnh được cho phép chưa chắc là nguồn font được phép.**

## 16. CSP hỗ trợ hostname allowlist ở browser

**Content Security Policy (CSP)** có thể hạn chế nguồn tài nguyên theo loại. Một chính sách minh họa:

~~~http
Content-Security-Policy: default-src 'self'; img-src 'self' https://static.example.org https://images.example.org; font-src 'self' https://static.example.org; style-src 'self'; object-src 'none'
~~~

Ý nghĩa khái quát:

- `img-src` kiểm soát nhiều nguồn ảnh, bao gồm những ảnh được tải từ CSS.
- `font-src` hạn chế nguồn web fonts.
- `style-src` kiểm soát stylesheet và một số kiểu style sử dụng theo CSP level.
- `default-src` là fallback của những resource directives tương ứng.
- `object-src 'none'` hạn chế một loại nội dung nhúng ít khi cần.

Đây là **mẫu khái niệm**, không phải CSP production được phép copy y nguyên. Trong thực tế phải xét `style-src-attr`, `style-src-elem`, nonce/hash, framework, browser compatibility và các nguồn tài nguyên hợp lệ khác.

### 16.1. CSP không thay application policy

Ngay cả khi CSP có `img-src`, backend/frontend vẫn cần policy vì:

- Có thể lưu URL ngoài chính sách vào DB trước khi browser chặn.
- URL có thể được dùng tiếp trong endpoint không chịu CSP.
- User/tenant có thể có quyền khác nhau.
- CSP host allowlist không xác minh **đường dẫn và ownership** của asset.
- Ứng dụng nên trả lỗi rõ ràng, không chỉ dựa vào browser network failure.

### 16.2. CSP không chống SSRF ở server

Nếu backend tải ảnh từ URL, CSP không kiểm soát HTTP client của backend. Phải thiết kế **DNS/IP, redirect và egress controls** riêng.

## 17. Server-side fetch: hostname allowlist chỉ là lớp đầu chống SSRF

Một backend có thể tải ảnh từ URL để resize và lưu:

~~~text
Request image_url
    -> URL validation
    -> HTTP client fetch
    -> Image parser/processor
    -> Storage
    -> Frontend uses server-managed asset
~~~

Khi đó, các rủi ro vượt ngoài hostname:

- **Redirect:** một host được allowlist có thể trả redirect tới host/IP khác.
- **DNS:** hostname được phép có thể phân giải tới địa chỉ private, loopback, link-local hoặc metadata endpoint.
- **DNS rebinding:** địa chỉ thay đổi giữa thời điểm kiểm tra và kết nối.
- **CNAME/proxy:** đường kết nối có thể khác dự kiến.
- **Credentials:** HTTP client có thể gửi headers/token nhạy cảm tới đích ngoài.
- **Resource exhaustion:** file lớn, download chậm, decompression/image bomb.
- **Parser bugs:** thư viện xử lý ảnh có thể có lỗ hổng độc lập với URL.

### 17.1. Defense in depth

1. Parse và allowlist scheme, hostname, port.
2. Chỉ chọn hostname do tổ chức thực sự kiểm soát.
3. Chặn redirect mặc định hoặc **revalidate mọi hop** nếu cho phép.
4. Giải DNS, kiểm tra IPv4/IPv6 và chặn địa chỉ không thuộc mạng cho phép.
5. Ràng buộc kết nối với địa chỉ đã kiểm tra khi client/runtime hỗ trợ; tránh DNS TOCTOU.
6. Áp network egress firewall/proxy policy độc lập.
7. Không gửi thông tin xác thực ngoài ý định.
8. Giới hạn timeout, response bytes, content type, decode size, số redirects.
9. Process media trong worker ít quyền và có quota.
10. Sau khi import, dùng asset ID của hệ thống thay raw external URL.

Đây là kiến trúc gợi ý, không phải hướng dẫn đầy đủ để tự viết một HTTP client chống SSRF. Với hệ thống nhạy cảm, nên sử dụng thành phần/network proxy đã được thẩm định.

## 18. Python: ví dụ kiểm tra host trước bước xử lý khác

Một hàm Python chỉ kiểm tra **chuỗi URL**, không thực hiện network fetch:

~~~python
from urllib.parse import urlsplit

IMAGE_HOSTS = frozenset({
    "static.example.org",
    "images.example.org",
})

def validate_image_url_string(raw: object) -> str:
    if type(raw) is not str or not (1 <= len(raw) <= 2048):
        raise ValueError("Invalid URL")

    if raw != raw.strip():
        raise ValueError("Unexpected whitespace")
    if any(ord(c) < 0x20 or ord(c) == 0x7f for c in raw):
        raise ValueError("Control characters not allowed")

    try:
        parsed = urlsplit(raw)

        if parsed.scheme.lower() != "https":
            raise ValueError("HTTPS required")
        if parsed.hostname not in IMAGE_HOSTS:
            raise ValueError("Unsupported host")
        if parsed.hostname.endswith("."):
            raise ValueError("Trailing dot not allowed")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("Userinfo not allowed")
        if parsed.port not in (None, 443):
            raise ValueError("Unsupported port")
    except ValueError:
        raise ValueError("URL rejected") from None

    return raw
~~~

**Giới hạn:**

- `urllib.parse` không phải bộ security validation hoàn chỉnh; frontend WHATWG URL và Python có thể parse/normalize một số chuỗi khác nhau.
- Với Unicode hostname, ví dụ chỉ cho hai host ASCII exact; IDN khác không được chấp nhận.
- Hàm chưa canonicalize đầy đủ; trả raw input không thích hợp nếu code sau có thêm biến đổi.
- Nó chưa giải DNS/IP, redirects, egress hoặc quyền resource. **Không chỉ gọi hàm này rồi thực hiện HTTP request với các mặc định thiếu kiểm soát để kết luận đã chống SSRF.**
- Port mặc định có thể được các URL parsers biểu diễn khác nhau; phải test từng runtime.

Khi không cần URL tùy ý, **resource ID** là giải pháp tốt hơn.

## 19. Hostname đúng không đồng nghĩa path/asset đúng

Các URL cùng hostname có thể chỉ tới tài nguyên có quyền hoặc nội dung khác nhau:

~~~text
https://static.example.org/media/banner.webp
https://static.example.org/uploads/tenant-b/file.svg
https://static.example.org/redirect?to=...
https://static.example.org/private/document
~~~

Các route trên là giả định minh họa. Nếu host có user uploads hoặc nhiều tenant, việc cho phép hostname không bảo đảm có quyền truy cập từng asset.

### 19.1. Khi path là điều kiện bảo mật

Một phép kiểm tra `url.pathname.startsWith("/media/")` có thể là bộ lọc chức năng, nhưng **không thay** đối chiếu asset ID với quyền, nhất là nếu origin có nhiều cách normalize path hoặc redirect.

Ưu tiên API:

~~~json
{
  "asset_id": "asset_123",
  "operation": "use_as_banner"
}
~~~

Server:

1. Authenticate actor.
2. Xác minh asset thuộc đúng tenant và hợp lệ cho operation.
3. Kiểm tra media type, size, trạng thái asset.
4. Trả một route/storage URL do server quản lý.
5. Endpoint asset vẫn kiểm tra quyền khi tải file nếu tài nguyên private.

### 19.2. Query và referrer

URL ảnh có thể chứa token hoặc định danh theo dõi trong query. Một request tài nguyên có thể xuất hiện trong log/proxy hoặc gây lộ referrer tùy chính sách. Không coi allowlist hostname là cơ chế bảo vệ bí mật. Tránh nhét secret vào URL công khai, hạn chế log full query và áp referrer policy phù hợp.

## 20. Relative URLs và protocol-relative URLs

Các chuỗi:

~~~text
/assets/banner.webp
images/banner.webp
//static.example.org/media/banner.webp
~~~

không giống URL HTTPS tuyệt đối.

- URL tương đối được giải theo **base URL**.
- `//host/path` là *network-path reference*, có thể chọn một hostname khác khi được resolve.
- Một relative route nội bộ có thể phù hợp với sản phẩm, nhưng phải được quản lý theo contract khác với full external URL.

### 20.1. Hai hợp đồng rõ ràng

**A. Chỉ absolute URLs từ CDN:** dùng `new URL(raw)` không có base, rồi allowlist scheme/host/port. Relative URLs bị từ chối.

**B. Chỉ nội bộ:** nhận asset ID, server tạo path bắt đầu bằng `/assets/...`. Không dùng raw user-supplied URL để suy luận route.

Nếu cần resolve relative URL bằng `new URL(raw, base)`, base phải do ứng dụng kiểm soát và **origin cuối** phải được kiểm tra theo chính sách. Không coi mọi string bắt đầu bằng `/` là route nội bộ vì `//evil.test/...` có semantics khác.

## 21. CSS custom properties không phải URL sanitizer

CSS custom properties như `--banner-image` có thể mang các CSS tokens để tái sử dụng:

~~~css
.banner {
  background-image: var(--banner-image);
}
~~~

Nhưng điều này không an toàn nếu code chuyển raw CSS string của user vào custom property:

~~~javascript
// KHÔNG NÊN khi rawCssValue từ nguồn ngoài.
element.style.setProperty("--banner-image", rawCssValue);
~~~

`var(...)` không biến source CSS không tin cậy thành dữ liệu vô hại. Hãy map preset sang giá trị CSS literal:

~~~javascript
const IMAGE_PRESETS = {
  neutral: 'url("/assets/banners/neutral.webp")',
  spring: 'url("/assets/banners/spring.webp")',
};

const safeCssValue = IMAGE_PRESETS[requestedPreset];
if (!safeCssValue) {
  throw new Error("Unsupported image preset");
}
element.style.setProperty("--banner-image", safeCssValue);
~~~

Ở đây user chỉ chọn một **key**, không tự đặt CSS tokens hoặc hostname. Nếu sản phẩm cần dynamic URL phức tạp, dùng một CSS-safe serializer có hợp đồng phù hợp, không tự nối raw URL vào `url(...)`.

## 22. React, Vue và Jinja2 vẫn cần URL policy

Framework binding thường giúp tránh HTML string concatenation, nhưng không tự chọn hostname hợp lệ.

### 22.1. React

~~~jsx
function ApprovedImage({ rawUrl, alt }) {
  let url;
  try {
    url = validateImageCdnUrl(rawUrl);
  } catch {
    return <span>Ảnh không hợp lệ</span>;
  }

  return <img src={url} alt={alt} loading="lazy" />;
}
~~~

Điều này dùng validator dành riêng cho URL ảnh, không phải cho script, stylesheet hoặc backend fetch. Nếu user chọn banner preset, mapping class/asset ID còn đơn giản hơn.

### 22.2. Vue

~~~html
<template>
  <img :src="approvedImageUrl" :alt="altText" loading="lazy">
</template>
~~~

`approvedImageUrl` phải là giá trị do policy trả về. Không coi `:src` hoặc `:style` là một URL allowlist tự động.

### 22.3. Jinja2

~~~html
<img src="{{ approved_image_url }}" alt="{{ alt_text }}">
~~~

Khi autoescape HTML bật, value được biểu diễn an toàn trong **quoted attribute context**. Nhưng `approved_image_url` vẫn phải được kiểm tra hostname/origin và quyền asset trước khi render.

**HTML escaping, URL validation và authorization là ba biện pháp độc lập.**

## 23. Case study: dashboard cho phép đổi ảnh nền

Một dashboard nhiều tenant cho phép người dùng chọn ảnh banner.

### 23.1. Thiết kế ban đầu

~~~json
{
  "banner_url": "https://somewhere.example/image.webp"
}
~~~

~~~javascript
// ANTI-PATTERN: raw URL thành CSS source, không host policy.
dashboard.style.cssText =
  "background-image: url(" + settings.banner_url + ")";
~~~

Những vấn đề:

1. Không kiểm soát đích network request.
2. Raw input có thể tác động CSS parsing.
3. Host ngoài có thể theo dõi người xem.
4. Nội dung ảnh có thể đổi theo thời gian.
5. Nếu backend tự import, có SSRF/redirect/DNS risks.
6. URL có thể tham chiếu tài nguyên tenant khác.

### 23.2. Thiết kế sửa bằng asset ID

API:

~~~json
{
  "banner_asset_id": "asset_123"
}
~~~

Backend ràng buộc actor/tenant, xác minh asset và tạo một URL nội bộ. Frontend:

~~~javascript
function setDashboardBanner(element, approvedAssetId) {
  if (typeof approvedAssetId !== "string" ||
      !/^[A-Za-z0-9_]{1,64}$/.test(approvedAssetId)) {
    throw new Error("Invalid asset ID");
  }

  const path = "/assets/banners/" +
    encodeURIComponent(approvedAssetId) + ".webp";

  // URL shape do code cố định và ID đã ràng buộc ký tự.
  element.style.backgroundImage = 'url("' + path + '")';
}
~~~

**Giả định:** backend đã xác minh actor có quyền dùng asset, và endpoint asset tiếp tục kiểm soát quyền đọc. Regex trong frontend không thay authorization.

### 23.3. Nếu bắt buộc cho ảnh từ đối tác ngoài

Tách luồng import:

1. API nhận URL theo partner policy chặt.
2. Backend importer có SSRF controls và egress restrictions.
3. Kiểm tra content type, size, decode trong worker hạn quyền.
4. Lưu file thành asset do server quản lý.
5. Trả `asset_id`, không để frontend trực tiếp sử dụng arbitrary external URL làm CSS source.

Thiết kế này thêm chi phí vận hành nhưng có thể giảm tracking và phụ thuộc runtime vào host ngoài.

## 24. Unit test JavaScript cho hostname allowlist

Ví dụ Node.js test runner, giả định `validateImageCdnUrl` trong mục 8 đã được export từ file `image-url-policy.js`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { validateImageCdnUrl } from "./image-url-policy.js";

test("accepts an approved HTTPS image URL", () => {
  assert.equal(
    validateImageCdnUrl(
      "https://static.example.org/media/banner.webp"
    ),
    "https://static.example.org/media/banner.webp"
  );
});

test("normalizes scheme and hostname casing", () => {
  assert.equal(
    validateImageCdnUrl(
      "HTTPS://STATIC.EXAMPLE.ORG/media/banner.webp"
    ),
    "https://static.example.org/media/banner.webp"
  );
});

test("rejects misleading hosts and userinfo", () => {
  for (const raw of [
    "https://static.example.org.evil.test/media/a.webp",
    "https://notstatic.example.org/media/a.webp",
    "https://evil.test/path/static.example.org/a.webp",
    "https://static.example.org@evil.test/media/a.webp",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});

test("rejects unsupported schemes and ports", () => {
  for (const raw of [
    "http://static.example.org/media/a.webp",
    "javascript:console.log('demo')",
    "data:image/png;base64,AA==",
    "https://static.example.org:8443/media/a.webp",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});

test("rejects relative URLs and trailing dot", () => {
  for (const raw of [
    "/media/a.webp",
    "//static.example.org/media/a.webp",
    "https://static.example.org./media/a.webp",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});

test("rejects unexpected whitespace and control chars", () => {
  for (const raw of [
    " https://static.example.org/media/a.webp",
    "https://static.example.org/media/a.webp ",
    "https://static.example.org/media/a.webp\n",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});
~~~

Đây là **mẫu test**, chưa được chạy trong phạm vi bài viết. Khi tích hợp, cần export đúng hàm từ module và kiểm thử thêm URL parser trên đúng browser/runtime production.

### 24.1. Vì sao test cả negative cases?

Một unit test chỉ chấp nhận URL hợp lệ không chứng minh allowlist. Các biến thể **host giả, userinfo, port, scheme, whitespace, relative URL** mới kiểm tra các ranh giới an toàn.

### 24.2. URL parser và browser parity

Node.js `URL` và các browser hiện đại chia sẻ mô hình WHATWG URL nhưng phiên bản triển khai có thể khác. Backend Python/Java có thể có parser rules khác. Nếu policy được thực thi ở nhiều tầng, test cần xác minh sự thống nhất, tránh trường hợp backend chấp nhận một URL mà browser hiểu thành host khác.

## 25. Ma trận kiểm thử toàn diện

| Trường hợp | Đầu vào / môi trường | Kỳ vọng |
| --- | --- | --- |
| Host chính xác | `static.example.org` | Chấp nhận trong image policy |
| Host không rõ | `evil.test` | Từ chối |
| Host giả hậu tố | `static.example.org.evil.test` | Từ chối |
| Host giả tiền tố | `notstatic.example.org` | Từ chối |
| Trusted domain trong path | `evil.test/path/static.example.org` | Không được tính là hostname tin cậy |
| Userinfo | `static.example.org@evil.test` | Từ chối |
| HTTP | `http://static.example.org/...` | Từ chối nếu chỉ HTTPS |
| Port khác | `:8443` | Từ chối |
| Default port | `:443` | Theo parser normalization và policy đã định |
| Host có dấu chấm cuối | `static.example.org.` | Reject/normalize nhất quán |
| Host chữ hoa | `STATIC.EXAMPLE.ORG` | Canonicalize/compare nhất quán |
| IDN Unicode | Ký tự nhìn giống tên miền tin cậy | Không lọt qua exact canonical allowlist |
| IP literal | IPv4/IPv6 URL | Từ chối trong host-only allowlist |
| Special schemes | `javascript:`, `data:`, `blob:` | Từ chối trong HTTPS CDN policy |
| Relative URL | `/assets/a.webp` | Chỉ cho theo policy route nội bộ riêng |
| Network-path URL | `//evil.test/a.webp` | Không được xem là route nội bộ |
| CSS url() | URL có quote/parenthesis | Không nội suy raw vào CSS source |
| `@import` | External stylesheet | Không reuse image allowlist |
| `@font-face` | External font | Font policy + CORS/CSP riêng |
| CSS custom property | Raw CSS từ user | Không coi là sanitizer |
| Redirect | Host đầu hợp lệ, đích khác | Browser/CSP hoặc server redirect policy phù hợp |
| DNS private IP | Host allowlist phân giải vào mạng nội bộ | Backend fetch bị chặn theo SSRF controls |
| CDN có upload | Đúng host nhưng user-controlled path | Không tự tin cậy nội dung |
| Cross-tenant resource | Asset ID tenant khác | Backend từ chối |
| CSP | Ảnh từ host không nằm `img-src` | Browser policy chặn trong phạm vi hỗ trợ |
| Token trong query | URL nhạy cảm | Không lộ qua log/referrer |
| Normalize sau validate | URL bị transform thêm | Không dùng giá trị chưa kiểm tra ở sink cuối |
| Browser/backend mismatch | Cùng raw URL qua hai parsers | Không có host disagreement nguy hiểm |

### 25.1. Browser integration test nên xem gì?

- DOM nhận URL đã được allowlist, không phải raw URL.
- Khi dùng preset, CSS value chỉ chứa asset source literal.
- Không xuất hiện network request tới host ngoài chính sách.
- Resource CSP directives hoạt động ở môi trường thực.
- User không thể lựa chọn asset của tenant khác.
- Thay đổi source ở CMS không tự cấp quyền tải stylesheet/script.
- URL đã qua decode từ DOM không bị đưa lại vào HTML/CSS source không có bảo vệ.

## 26. Những ngộ nhận phổ biến

**“Chỉ cần URL chứa hostname tin cậy.”** Sai. Host tin cậy có thể nằm trong path, query hoặc userinfo. Phải so sánh **parsed hostname**.

**“`startsWith("https://static.example.org")` đủ chặt.”** Sai. Chuỗi hostname có thể có thêm suffix làm đổi host thực.

**“`endsWith("example.org")` kiểm tra subdomain hợp lệ.”** Sai nếu không xét ranh giới nhãn bằng dấu `.`; đồng thời subdomain phải thực sự nằm trong trust boundary.

**“Hostname đã đúng thì URL an toàn.”** Sai. Còn scheme, port, path, asset quyền và redirects.

**“HTTPS nghĩa là ảnh/CSS đã được kiểm duyệt.”** Không. HTTPS bảo vệ giao tiếp với host, không chứng minh nội dung trên host không do người khác tải lên.

**“Một hostname allowlist dùng chung cho CSS, ảnh, font và script.”** Không. Mỗi resource có mức tin cậy và hậu quả khác nhau.

**“Đã URL-encode thì có thể nối vào `url(...)`.”** Không. URL component encoding không thay CSS syntax-safe serialization.

**“`CSS.escape` là URL sanitizer.”** Không. Nó dành cho CSS identifiers/selectors trong những ngữ cảnh phù hợp.

**“`element.style.setProperty` tự đảm bảo input an toàn.”** Không. CSSOM vẫn có grammar/semantics khi gán value, và URL bên trong vẫn phải được kiểm soát.

**“CSP thay thế hostname validation.”** Không. CSP là defense in depth ở browser; policy nghiệp vụ và backend network checks vẫn cần.

**“Backend đã allowlist hostname thì cứ tự theo redirect.”** Không. Redirect/DNS có thể đưa tới host/IP ngoài phạm vi.

**“Host trong DB luôn đáng tin.”** Không. Config/URL có thể do tenant, CMS hay import tạo. Trust dựa trên provenance, quyền ghi và việc dùng ở sink mới.

**“CSS không chạy JavaScript nên không có injection risk.”** Sai. CSS vẫn có network effects, parser/syntax injection, UI tampering và rủi ro riêng tư.

**“Đã kiểm hostname thì không cần kiểm tenant.”** Sai. Hostname là policy nguồn, authorization là policy quyền truy cập từng resource.

## 27. Checklist code review

1. URL đến từ nguồn nào: request, DB, CMS, webhook, import, AI?
2. Sink cụ thể: CSS `url()`, `@import`, `@font-face`, HTML `src`, backend fetch?
3. Có thể đổi API sang **asset ID/preset** thay raw URL không?
4. URL có được parse bằng thư viện chuẩn, không kiểm substring/prefix raw?
5. Có so sánh **hostname canonical** bằng exact allowlist?
6. Nếu cho subdomains, đã kiểm tra ranh giới DNS và quyền quản trị toàn vùng?
7. Scheme, port, userinfo, trailing dot, IP literals và relative URLs có policy riêng?
8. IDNA/Unicode và các URL parser của frontend/backend có thống nhất không?
9. URL có bị decode/normalize/chắp nối lại sau khi validate?
10. Có tách chính sách cho ảnh, font, stylesheet và script?
11. Raw URL có bị nối vào **CSS source** hoặc một `style` string?
12. Có lạm dụng `CSS.escape`/`encodeURIComponent` làm validator URL không?
13. CDN host có phục vụ cả user uploads/file không được duyệt không?
14. Có kiểm tra quyền resource/tenant/role trên asset không?
15. CSP `img-src`, `style-src`, `font-src` có phù hợp không?
16. Nếu backend fetch, có kiểm soát redirects, DNS/IP, egress, timeout và size không?
17. HTTP client có thể gửi credentials hoặc headers nhạy cảm tới host ngoài không?
18. URL query/log/referrer có thể lộ token hay thông tin người dùng không?
19. Có kiểm thử negative host, userinfo, IDN, trailing dot, port, redirect?
20. Browser integration test có xác minh network requests chỉ đến các nguồn được phép?
21. Khi output được đưa sang HTML, JavaScript, template, shell, SQL hoặc AI, có đánh giá sink mới?

## 28. Bài tập vận dụng

### Bài 1 — Sửa hàm kiểm tra URL

Code:

~~~javascript
if (rawUrl.includes("static.example.org")) {
  image.src = rawUrl;
}
~~~

**Yêu cầu:** thay bằng `new URL(rawUrl)`, kiểm scheme `https:`, exact hostname, port và userinfo; đề xuất negative tests.

### Bài 2 — Subdomain boundary

Ứng dụng chỉ cho phép `assets.example.org` và các subdomain của nó.

**Yêu cầu:** viết điều kiện `host === root || host.endsWith("." + root)`; giải thích vì sao điều kiện này vẫn không đủ nếu khách hàng có thể tạo subdomain hoặc CNAME tùy ý.

### Bài 3 — URL hợp lệ nhưng CSS không an toàn

Frontend:

~~~javascript
element.style.cssText =
  "background-image: url(" + validatedUrl + ")";
~~~

**Yêu cầu:** nêu rõ hai ranh giới CSS syntax và URL hostname. Thiết kế lại bằng preset/asset ID hoặc CSS URL serializer đúng grammar.

### Bài 4 — Backend image importer

Một image importer cho phép một CDN hostname nhưng tự động theo redirect. Host đầu trả redirect tới địa chỉ nội bộ.

**Yêu cầu:** giải thích vì sao hostname check ban đầu chưa đủ chống SSRF; nêu controls về redirects, DNS/IP, connection binding, egress, timeouts và size limits.

### Bài 5 — Font không phải CSS import

Website cho phép ảnh từ `images.example.org` nhưng không muốn stylesheet của user.

**Yêu cầu:** thiết kế các allowlists tách biệt và CSP phù hợp; giải thích vì sao ảnh được phép không đồng nghĩa `@import` được phép.

### Bài 6 — Quyền nhiều tenant

Tenant A gửi URL `https://static.example.org/uploads/tenant-b/secret.webp`.

**Yêu cầu:** giải thích hostname đúng vẫn có thể sai quyền. Thiết kế API nhận `banner_asset_id`, kiểm tra owner/tenant và sinh route bảo vệ truy cập.

## 29. Tổng kết

**Allowlist hostname** giúp giới hạn URL mà trình duyệt hoặc backend được phép sử dụng vào một tập **hostname canonical và đã được tổ chức phê duyệt**. Không kiểm raw substring; hãy dùng **URL parser**, so sánh exact hostname, đồng thời kiểm tra scheme, port, userinfo và cách xử lý Unicode/IDNA, relative URLs và trailing dots.

Nhưng **hostname đúng chưa đủ**. Trong CSS, cần giữ input khỏi cú pháp `url(...)` và tránh raw stylesheet; ảnh, font và stylesheet cần policies riêng. Với backend fetch, phải phòng **SSRF qua redirect/DNS/IP/egress**. Với dữ liệu nhiều tenant, phải kiểm tra **quyền trên asset**, không suy luận từ host. CSP là lớp giảm tác động ở browser, không thay thiết kế API.

Khi sản phẩm chỉ cần chọn banner/theme, **server-controlled asset ID hoặc preset** thường an toàn và đơn giản hơn URL tự do: không cho user quyết định host, CSS grammar hay đường truy cập nội bộ. Đây chính là nguyên tắc xuyên suốt phòng chống injection: **giữ dữ liệu không đáng tin ở vai trò dữ liệu và kiểm soát cấu trúc, quyền, sink tại mỗi ranh giới**.
