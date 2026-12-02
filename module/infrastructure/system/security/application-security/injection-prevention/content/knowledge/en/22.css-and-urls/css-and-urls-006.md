# Open redirect liên quan: kiểm soát URL đích trong CSS, HTML và luồng điều hướng

> **Chương:** CSS và URL  
> **Bài học:** Open redirect liên quan  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **open redirect** là gì, vì sao nó liên quan tới **URL injection**, **XSS/HTML injection** và các ranh giới tin cậy trong trình duyệt, nhưng không đồng nhất với những lỗ hổng đó.
2. Phân biệt **HTTP redirect** qua header `Location` với **client-side navigation** bằng JavaScript, meta refresh hoặc link.
3. Nhận biết những đầu vào dễ gây sai lệch URL: `//host`, dấu gạch chéo ngược, userinfo `@`, tên miền gần giống, percent encoding, Unicode, port, scheme và chuỗi điều hướng qua nhiều bước.
4. Thiết kế chính sách ưu tiên **route ID/đích cố định**, hoặc chỉ cho phép origin/path đã xác định sau khi parse URL đúng chuẩn.
5. Áp dụng các ví dụ Node.js/Express, Python/Flask và Java/Spring, xử lý login return path và liên kết đối tác mà không tin raw redirect URL từ request.
6. Đánh giá trường hợp OAuth/OIDC, SSO, password reset, tracking links, short links, proxy và các API tự động theo redirect.
7. Phân biệt **CSS `url()` gây tải tài nguyên** với **điều hướng trang**; đánh giá đồng thời CSS/URL injection và nguy cơ XSS ở những sink khác.
8. Thiết kế unit, integration, browser, property-based tests và checklist review để kiểm tra **đích cuối, quyền và dữ liệu được truyền đi**.

## 1. Open redirect là gì?

**Open redirect** (chuyển hướng mở, CWE-601) là một điểm trong ứng dụng cho phép **đầu vào chưa đáng tin cậy chọn đích điều hướng** ngoài chính sách mà ứng dụng chủ đích cho phép. Một ví dụ thường gặp là trang login có tham số `next`:

```text
https://app.example.test/login?next=https://outside.example.test
```

Sau khi xử lý, server trả:

```http
HTTP/1.1 302 Found
Location: https://outside.example.test
```

Nếu ứng dụng luôn cho phép giá trị `next` điều khiển nguyên vẹn header `Location`, ai có thể tạo URL request có thể khiến website hợp lệ chuyển người truy cập tới một địa chỉ do họ chọn.

Rủi ro không chỉ là "người dùng bị chuyển tới trang khác": một link bắt đầu trên **domain đáng tin** có thể được lợi dụng để **đánh lừa người nhận**, phá các giả định trong luồng xác thực, làm rối các bộ lọc URL hoặc đưa ứng dụng tự động sang đích ngoài dự kiến.

**Không phải mọi external redirect đều là lỗ hổng.** Một ứng dụng thương mại có thể chủ động đưa người dùng đến cổng thanh toán hoặc tài liệu đối tác. Sự khác biệt là **đích có nằm trong chính sách, được kiểm tra quyền và xuất phát từ cấu hình đáng tin hay không**.

## 2. Open redirect liên quan gì tới chương CSS và URL?

Chương **CSS và URL** có nhiều điểm dữ liệu từ người dùng được đưa vào **URL-valued sinks**:

- `<a href>` và nút điều hướng: URL mà browser sẽ mở khi người dùng tương tác.
- `window.location.assign(...)`, `location.href = ...` hoặc `location.replace(...)`: chuyển trang bằng JavaScript.
- HTTP `Location`: server trả redirect response.
- `<meta http-equiv="refresh">`: điều hướng theo cấu hình của trang.
- `<form action>`: URL nhận dữ liệu form; không nhất thiết là redirect nhưng có thể làm dữ liệu được gửi sang origin khác.
- CSS `url(...)` và `@import`: tham chiếu tài nguyên (ảnh, font, stylesheet); **thường không phải chuyển hướng top-level**.
- URL trong SVG, iframe, media elements và các thuộc tính khác: mỗi sink có khả năng riêng.

Điểm chung là **dữ liệu URL không chỉ là text hiển thị**. Nó có thể quyết định đích kết nối, đích điều hướng hoặc nơi gửi dữ liệu.

**Open redirect** tập trung vào **quyền quyết định đích điều hướng**. **URL injection** có phạm vi rộng hơn, bao gồm cả URL tải tài nguyên, form submission và các API dùng URL. **CSS injection** liên quan tới khả năng điều khiển CSS grammar; một `url()` gây tải ảnh ngoài không tự biến thành HTTP redirect.

## 3. Luồng dữ liệu: từ request đến browser navigation

```text
Người dùng / request ngoài
         |
         |  ?next=..., form returnUrl, HTTP header
         v
    Server/controller
         |
     +---+-------------------+
     |                       |
     v                       v
Raw next làm Location   Route ID được kiểm tra
     |                       |
     v                       v
HTTP 30x Location        Internal fixed path
     |                       |
     +-----------+-----------+
                 |
                 v
          Trình duyệt nhận URL
                 |
          Parse scheme / host /
          path / query / fragment
                 |
                 v
       Điều hướng tới đích thực tế
                 |
          +------+-------+
          |              |
          v              v
     Cùng origin       Origin ngoài
       dự kiến         ngoài chính sách
```

Cần bảo vệ ba lớp:

1. **Input → redirect target:** không để raw user input chọn một URL ngoài phạm vi.
2. **URL parsing → target thực tế:** dùng URL parser phù hợp thay vì so sánh substring hoặc nối chuỗi sai.
3. **Navigation → business security:** không gửi token, mã xác thực, nội dung form hoặc dữ liệu người dùng tới đích ngoài ý định.

Một redirect không có script injection vẫn có thể nguy hiểm. Ngược lại, một URL được parse an toàn chưa chứng minh việc chuyển trang hợp lệ về **quyền và nghiệp vụ**.

## 4. HTTP redirect: Location và các mã 3xx

Một số response HTTP chuyển hướng:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
```

Browser/client có thể đi theo URL trong `Location`. Các status phổ biến:

| Mã | Ý nghĩa quan trọng khi thiết kế |
|---|---|
| `301 Moved Permanently` | Redirect lâu dài; browser/cache có thể ghi nhớ; không dùng tùy tiện cho đích động |
| `302 Found` | Redirect tạm thời; lịch sử client có thể chuyển POST sang GET trong một số ngữ cảnh |
| `303 See Other` | Phù hợp sau nhiều POST form khi muốn điều hướng sang GET để hiển thị kết quả |
| `307 Temporary Redirect` | Giữ nguyên method/body theo semantics HTTP; phải cẩn thận đích ngoài |
| `308 Permanent Redirect` | Giữ method/body và mang tính lâu dài; cần chính sách cache rõ |

Không dùng các mã này theo thói quen nếu việc chuyển tiếp **request body** có thể mang thông tin nhạy cảm. Ví dụ một POST chứa dữ liệu người dùng mà nhận `307`/`308` sang origin ngoài có thể dẫn tới việc client gửi lại method/body theo quy tắc của nó.

**Exit status HTTP 3xx không tự chứng minh an toàn.** Yếu tố quyết định là `Location`, hành vi client thực và chính sách chọn đích.

Nếu redirect phát sinh sau login hoặc form POST, một pattern phổ biến là **POST/Redirect/GET** với `303` về một path nội bộ được duyệt.

## 5. Client-side redirect khác server redirect

Ngoài HTTP `Location`, JavaScript có thể chuyển trang:

```javascript
// Không an toàn nếu nextUrl do client tùy ý điều khiển.
const nextUrl = new URLSearchParams(location.search).get("next");
window.location.assign(nextUrl);
```

Các API thường gặp:

- `location.href = url`: thay đổi URL, thường tạo navigation.
- `location.assign(url)`: điều hướng và thường giữ lịch sử để back.
- `location.replace(url)`: điều hướng thay entry lịch sử hiện tại.
- `window.open(url, ...)`: mở một browsing context mới, còn phụ thuộc popup policy và target/rel.
- `<a href=url>`: người dùng nhấn link; không phải chuyển trang ngay khi render.
- `<meta http-equiv="refresh" content="0; url=...">`: browser có thể điều hướng theo nội dung meta tag.

Nếu `url` đến từ query parameter và được chuyển thẳng vào API điều hướng, đó là **client-side open redirect** khi đích nằm ngoài policy. Nó có thể tồn tại dù backend không bao giờ trả HTTP 30x.

Một link đến site ngoài có thể là tính năng hợp lệ. Nhưng nếu ứng dụng tạo một link tự nhận là "Trở về ứng dụng" trong khi `href` do người dùng khác điều khiển, đó là **mất kiểm soát đích**.

## 6. Anti-pattern: phản chiếu thẳng returnUrl

Ví dụ Express không an toàn:

```javascript
app.post("/login", (req, res) => {
  // Giả sử xác thực đã thành công.
  const next = req.body.next || "/dashboard";
  res.redirect(302, next);
});
```

Điểm yếu:

1. `next` là dữ liệu từ request, không phải đích được xác thực.
2. Thay đổi `next` có thể chuyển người dùng sang website khác.
3. Một số giá trị trông giống path nội bộ nhưng URL parser có thể coi là **network-path reference** hoặc URL absolute.
4. Không có phân biệt origin/path được phép.
5. Nếu dùng trong luồng login, ứng dụng tạo cho link điều hướng **vỏ bọc của domain đáng tin**.

Tương tự, các mẫu cần xem xét:

```python
return redirect(request.args["next"])
```

```javascript
window.location.href = queryParams.get("returnUrl");
```

```java
return "redirect:" + userProvidedTarget;
```

Những đoạn trên là **anti-pattern khi giá trị có thể bị bên ngoài chọn tùy ý**. Không phải bản thân `redirect`, `Location` hoặc `location.href` luôn không an toàn.

## 7. Hậu quả và điều kiện khai thác

Hậu quả có thể gồm:

- **Phishing/brand abuse:** URL bắt đầu ở domain quen thuộc rồi chuyển tới website lừa đảo.
- **Vượt qua kiểm tra URL sơ sài:** một công cụ chỉ nhìn initial URL mà không xét đích sau redirect có thể bị đánh lừa.
- **Sai luồng đăng nhập/SSO:** các bước điều hướng bị đổi và có thể làm lộ dữ liệu xác thực nếu kiến trúc hoặc cấu hình có đường truyền token/code không an toàn.
- **Leaking qua URL/referrer:** query/fragment hoặc dữ liệu được đưa vào đích redirect ngoài policy có thể chứa thông tin nhạy cảm, tùy cơ chế và chính sách browser.
- **Kết hợp với SSRF:** một HTTP client tự động follow redirect có thể kết nối tới địa chỉ mà chính sách chỉ kiểm tra ở hop ban đầu.
- **Giao diện giả/nhầm tin cậy:** người dùng có thể nghĩ đích cuối vẫn thuộc ứng dụng vì link bắt đầu bằng domain thật.

Không nên khẳng định open redirect **mặc nhiên** đọc được cookie, chiếm tài khoản hoặc thực thi mã. Trình duyệt có chính sách cookie theo origin/site; credential không được tự động trao cho domain không liên quan chỉ vì có redirect. Tác động thực tế cần được đánh giá theo luồng dữ liệu và quyền.

Đặc biệt, đừng đặt mật khẩu, access token, session token hoặc mã bí mật trong URL `next` hay các query parameters được phép chuyển sang bên ngoài.

## 8. Những trường URL dễ khiến người review nhầm

Các chuỗi dưới đây là **test fixtures** để kiểm tra parser/validator, không phải lời mời chuyển người dùng thật đến website không được phép.

| Input ví dụ | Điều cần kiểm tra |
|---|---|
| `/dashboard` | Path nội bộ được phép hay không |
| `//outside.example.test/path` | Network-path reference có thể chọn host ngoài |
| `///outside.example.test` | Slash normalization và parser differences |
| `\\outside.example.test\path` | Backslash có thể được URL parser xử lý đặc biệt với một số scheme |
| `https://outside.example.test` | Absolute URL chọn origin ngoài |
| `https://app.example.test.outside.example.test` | Subdomain/suffix giả trông gần giống host đáng tin |
| `https://app.example.test@outside.example.test` | `app.example.test` nằm ở phần userinfo, host thực ở sau `@` |
| `https://app.example.test:444/path` | Port khác với origin chuẩn |
| `http://app.example.test/path` | Scheme không phải HTTPS |
| `https://APP.EXAMPLE.TEST/path` | Case normalization với hostname |
| `/dashboard/../admin` | Dot-segment normalization có thể đổi path |
| `/%2F%2Foutside.example.test` | Encoded slashes; các tầng decode có thể khác nhau |
| `%2F%2Foutside.example.test` | Có decode trước khi validation/navigation không? |
| `/dashboard?next=...` | Query ở đích nội bộ có mở redirect ở bước tiếp không? |
| `/dashboard#fragment` | Fragment có mang dữ liệu nhạy cảm/ảnh hưởng client JS không? |
| Input chứa CR/LF/control chars | Header handling và URL parsing có khác nhau không? |
| Hostname Unicode/IDN | Canonicalization/punycode và policy tên miền |

Không phải **mọi chuỗi** đều được browser hoặc backend diễn giải thành redirect ngoại vi. Kết quả phụ thuộc parser, scheme, framework và URL của document hiện tại. Bài test phải quan sát **URL đã parse và đích thực** trên stack production, không gán một semantics duy nhất cho toàn bộ runtime.

## 9. Dấu gạch chéo kép: `//host`

Một URL bắt đầu bằng `//` thường là **network-path reference**. Khi được resolve tương đối với một URL HTTP(S), nó có thể giữ scheme của base và thay **host**.

Ví dụ minh họa theo WHATWG URL parser:

```javascript
const base = "https://app.example.test/login";
const candidate = "//outside.example.test/welcome";

const parsed = new URL(candidate, base);

console.log(parsed.href);
// https://outside.example.test/welcome
```

Vì vậy validator kiểu:

```javascript
// Sai: chỉ kiểm tra có bắt đầu bằng '/'.
if (next.startsWith("/")) {
  res.redirect(next);
}
```

không đủ để khẳng định redirect chỉ đi trong ứng dụng.

Cách phòng vệ:

- Tốt nhất **không nhận raw path**: nhận route ID do server map.
- Nếu phải nhận path, parse URL đúng với một base cố định và so sánh **origin**.
- Kiểm tra path theo allowlist và tránh parser mismatch/double decoding.
- Không chấp nhận giá trị do người dùng tùy ý thêm scheme, host hoặc port.

## 10. Userinfo `@`: tên miền đáng tin có thể không phải host thực

Một absolute URL có thể có dạng:

```text
https://user-info@host.example.test/path
```

Phần trước `@` thuộc **userinfo**, không nhất thiết là hostname. Ví dụ:

```text
https://app.example.test@outside.example.test/
```

Trong cấu trúc URL này, host thực là `outside.example.test`. Một kiểm tra substring kiểu:

```javascript
if (next.includes("app.example.test")) {
  // CHƯA đủ an toàn.
}
```

có thể chấp nhận URL sai đích.

Tương tự, `endsWith("example.test")` trên raw URL có thể bị đánh lừa bởi path/query hoặc bởi một hostname khác tùy cách viết. **Luôn parse thành URL object trước khi so sánh các trường có cấu trúc**, và so sánh host/origin theo chính sách rõ ràng.

Nếu ứng dụng không cần username/password trong URL, nên reject URL có `url.username` hoặc `url.password` không rỗng, kể cả khi origin nằm trong allowlist.

## 11. Canonicalization: parse một lần, kiểm tra đúng thành phần

URL có nhiều lớp biểu diễn:

- Scheme và host có quy tắc case-insensitive ở những nơi tương ứng.
- Hostname Unicode có thể được ánh xạ sang dạng ASCII (IDNA/punycode), tùy parser.
- Port mặc định có thể được chuẩn hóa.
- Dot segments có thể được rút gọn.
- Percent-encoded characters có thể được giữ encoded hoặc decode ở các tầng khác nhau.
- Backslash có ý nghĩa khác nhau tùy loại URL/scheme.
- Forwarded headers/reverse proxies có thể khiến server tự dựng base URL không đúng.

**Sai lầm thường gặp:**

```text
raw string -> decodeURIComponent nhiều lần -> kiểm tra bằng regex
           -> đưa raw/phiên bản khác vào Location
```

Điều này tạo nguy cơ **validate một giá trị nhưng navigate một giá trị khác**.

Cách tiếp cận tốt:

1. Định nghĩa input contract: route ID, relative path hay absolute URL?
2. Parse bằng thư viện URL phù hợp với **hệ thống sẽ sử dụng URL**.
3. Kiểm tra scheme, origin/host/port, path, query, fragment theo chính sách.
4. **Dùng chính kết quả đã kiểm tra** hoặc URL được tái tạo từ các thành phần an toàn để tạo `Location`.
5. Tránh tự decode/encode nhiều lần; kiểm thử mọi biến đổi ở proxy, router, framework và browser.
6. Nếu có backend/proxy khác resolve lại URL, xác minh canonicalization xuyên tầng.

**Không có regex duy nhất** bảo đảm sự tương thích giữa mọi URL parser. Khi đường điều hướng cần độ bảo đảm cao, route ID/constant target đơn giản hơn việc chấp nhận URI tùy ý.

## 12. Thiết kế ưu tiên: route ID thay cho URL

Thay vì nhận:

```json
{
  "next": "https://somewhere.example.test/path"
}
```

hãy nhận một lựa chọn nghiệp vụ có schema:

```json
{
  "continueTo": "orders"
}
```

Server tự ánh xạ:

```text
home    -> /home
orders  -> /orders
profile -> /account/profile
```

Bảng route này:

- Không cho người dùng chọn scheme, hostname hoặc port.
- Không cho URL parser quyết định một đích ngoài từ input thô.
- Dễ kiểm tra quyền với một route business cụ thể.
- Không làm thay đổi policy khi domain/hosting có refactor.
- Có thể dùng lại cho login, logout, profile update hoặc flow checkout.

**Route ID là phương án mặc định tốt nhất** khi số đích hữu hạn. Nếu cần deep links phức tạp, dùng typed route+parameters, không chuyển sang raw URL chỉ để giảm code.

## 13. Node.js/Express: redirect an toàn bằng allowlist route

Ví dụ minh họa:

```javascript
const express = require("express");
const app = express();

app.use(express.urlencoded({ extended: false }));

const ROUTES = new Map([
  ["home", "/home"],
  ["orders", "/orders"],
  ["profile", "/account/profile"]
]);

app.post("/login/finish", (req, res) => {
  // Giả định middleware xác thực đã tạo req.user đáng tin.
  if (!req.user) {
    return res.sendStatus(401);
  }

  const choice = req.body.continueTo ?? "home";

  if (typeof choice !== "string") {
    return res.status(400).json({
      error: { code: "INVALID_CONTINUATION" }
    });
  }

  const destination = ROUTES.get(choice);

  if (destination === undefined) {
    return res.status(400).json({
      error: { code: "INVALID_CONTINUATION" }
    });
  }

  // Đích đến từ constant server, không nối raw request URL.
  return res.redirect(303, destination);
});
```

Điểm bảo vệ:

1. Không có lời gọi `res.redirect(choice)`.
2. `Map` chỉ chứa giá trị do ứng dụng xác định.
3. Lựa chọn không hợp lệ bị từ chối thay vì silently đi ra ngoài.
4. `303` phù hợp với luồng POST/Redirect/GET đang minh họa.
5. `req.user` phải xuất phát từ middleware xác thực và session management; đoạn code không mô tả toàn bộ login implementation.
6. Một route hợp lệ vẫn cần kiểm tra **authorization** trước khi trả dữ liệu nhạy cảm ở trang đích.

Với route cần ID như `/orders/:id`, server phải kiểm tra ID theo schema, kiểm tra quyền rồi dựng URL từ route builder. Không chuyển nguyên `req.body.next` thành đích.

## 14. Python/Flask: url_for với endpoint được duyệt

Flask có `url_for` để tạo URL từ endpoint và tham số:

```python
from flask import Flask, abort, redirect, request, url_for

app = Flask(__name__)

ALLOWED_DESTINATIONS = {
    "home": "home",
    "orders": "orders",
    "profile": "profile"
}

@app.post("/login/finish")
def finish_login():
    # Giả định current_user đã được xác thực bởi middleware.
    if not current_user.is_authenticated:
        abort(401)

    # getlist cho phép phát hiện parameter lặp, tránh ambiguity.
    values = request.form.getlist("continueTo")
    if len(values) > 1:
        abort(400)

    choice = values[0] if values else "home"
    if choice not in ALLOWED_DESTINATIONS:
        abort(400)

    endpoint = ALLOWED_DESTINATIONS[choice]
    return redirect(url_for(endpoint), code=303)
```

Các endpoint `home`, `orders`, `profile` và biến `current_user` là thành phần ứng dụng giả định, phải được định nghĩa trong project thật.

Lợi ích của thiết kế:

- Input chỉ chọn **một khóa trong bảng được duyệt**.
- `url_for` mặc định tạo đường dẫn ứng dụng thay vì lấy external target từ request.
- Việc tạo path do framework/router chịu trách nhiệm, không phải nối URI string.
- Không dựa vào HTTP `Host` do client gửi để dựng absolute redirect nếu chức năng không cần.
- Kiểm thử xử lý parameter trùng và sai kiểu trước khi chuyển trang.

Đối với một route có tham số, hãy validate dữ liệu trước, sau đó gọi `url_for("order_detail", order_id=validated_id)` và kiểm tra quyền riêng tại endpoint đích.

## 15. Java/Spring: tránh raw redirect prefix

Một ví dụ không an toàn:

```java
// Không an toàn nếu next do HTTP request điều khiển.
return "redirect:" + next;
```

Có thể dùng enum/allowlist để tránh lấy URL thô từ request:

```java
private static final Map<String, String> ROUTES = Map.of(
    "home", "/home",
    "orders", "/orders",
    "profile", "/account/profile"
);

@PostMapping("/login/finish")
public String finishLogin(
        @RequestParam(defaultValue = "home") String continueTo,
        Principal principal) {

    if (principal == null) {
        throw new ResponseStatusException(
            HttpStatus.UNAUTHORIZED
        );
    }

    String destination = ROUTES.get(continueTo);
    if (destination == null) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST
        );
    }

    return "redirect:" + destination;
}
```

Dù đoạn cuối còn nối `"redirect:"` với string, **string đó đến từ bảng constant server**, không phải từ input tùy ý. Đây là khác biệt bảo mật quan trọng.

Ví dụ là snippet ở mức controller, cần imports và cấu hình Spring Security/CSRF thích hợp để dùng trong ứng dụng thật. Khi POST liên quan login, cần xem redirect status/method thực tế của framework và kiểm thử browser; không suy từ tên return value rằng `303` luôn được dùng.

## 16. Khi phải hỗ trợ path nội bộ do người dùng đề xuất

Một sản phẩm có thể cần deep links sau login. Nếu không đủ dùng route ID, cần hợp đồng chặt hơn:

- Chỉ chấp nhận **root-relative path**.
- Bắt buộc bắt đầu bằng `/`, nhưng **không** là `//`.
- Từ chối backslash và control characters trước khi parse.
- Parse bằng base origin **do server sở hữu**, không dựa vào Host header chưa xác thực.
- So sánh **origin** với base.
- Chỉ cho các **path đã được liệt kê** hoặc route template có tham số được kiểm tra.
- Query chỉ được chứa những keys và values đúng schema.
- Không cho raw fragment nếu chức năng không yêu cầu.
- Dùng kết quả đã được xây lại, không phát lại input nguyên văn.

Một policy càng rộng thì số trường hợp canonicalization/routing phải test càng lớn. **Same-origin không đồng nghĩa an toàn nghiệp vụ** nếu path dẫn tới endpoint redirect khác hoặc hành động không được phép.

## 17. Node.js: helper cho phép một tập path nội bộ hữu hạn

Ví dụ chính sách chặt cho ba path, không có query/fragment:

```javascript
const APP_ORIGIN = "https://app.example.test";
const SAFE_PATHS = new Set([
  "/home",
  "/orders",
  "/account/profile"
]);

function safeInternalPath(input) {
  if (typeof input !== "string" ||
      input.length < 1 || input.length > 300) {
    return null;
  }

  // Không chấp nhận control chars, backslash hoặc slash kép.
  if (/[\u0000-\u001F\u007F\\]/u.test(input) ||
      !input.startsWith("/") ||
      input.startsWith("//")) {
    return null;
  }

  let parsed;
  try {
    parsed = new URL(input, APP_ORIGIN);
  } catch {
    return null;
  }

  if (parsed.origin !== APP_ORIGIN) return null;
  if (parsed.username || parsed.password) return null;
  if (parsed.search || parsed.hash) return null;
  if (!SAFE_PATHS.has(parsed.pathname)) return null;

  // Tránh trả chính string đã trải qua normalization lạ.
  if (input !== parsed.pathname) return null;

  return parsed.pathname;
}
```

Đoạn này **cố ý khắt khe**, chỉ nhận đúng ba literal path. Nó không cố "sanitize" một deep link tùy ý.

Tình huống:

- `/orders` → `/orders`.
- `//outside.example.test` → reject.
- `/orders?next=...` → reject vì query không thuộc contract.
- `/orders/../admin` → reject do path không khớp.
- `https://outside.example.test` → reject.
- Input Unicode hay percent-encoding trong một path thuộc allowlist có thể bị từ chối vì không có trong route contract.

Nếu yêu cầu query theo một schema, hãy parse `searchParams`, kiểm tra từng key/value, rồi dựng query bằng `URLSearchParams`; không mở `parsed.search` tùy ý. **Đừng nới helper để accept mọi same-origin URL** chỉ vì một tính năng mới cần thêm đích — hãy cập nhật route policy có kiểm thử.

## 18. Redirect đối tác: dùng identifier và cấu hình đáng tin

Không phải mọi redirect đều phải ở cùng origin. Ví dụ thanh toán yêu cầu chuyển sang cổng được duyệt.

Không nên:

```javascript
// Không an toàn: client chọn absolute URL của đối tác.
res.redirect(req.query.paymentUrl);
```

Thay bằng identifier:

```javascript
const PARTNERS = new Map([
  ["billing", "https://billing.partner.example.test/checkout"],
  ["support", "https://support.partner.example.test/visit"]
]);

function buildPartnerLink(partnerId, publicReference) {
  const configuredTarget = PARTNERS.get(partnerId);
  if (!configuredTarget) {
    throw new Error("Unsupported partner");
  }

  if (typeof publicReference !== "string" ||
      !/^[A-Za-z0-9_-]{1,32}$/.test(publicReference)) {
    throw new Error("Invalid reference");
  }

  const url = new URL(configuredTarget);

  if (url.protocol !== "https:" ||
      url.username || url.password) {
    throw new Error("Invalid configured partner URL");
  }

  url.searchParams.set("ref", publicReference);
  return url.toString();
}
```

Chú ý:

- Partner URL phải đến từ **cấu hình đáng tin đã được review**, không do caller nhập.
- `publicReference` là ID **không bí mật**; không đưa access token/session secret vào external URL.
- Quyền gọi partner workflow phải được server kiểm tra riêng.
- Nếu partner URL cấu hình từ admin panel, quyền sửa cấu hình cũng cần được bảo vệ.
- Nếu callback của partner quay về, xác thực response/state/signature theo protocol, không coi việc quay về domain ứng dụng là bằng chứng payment success.

Với các flow nhạy cảm, ưu tiên **server-to-server confirmation** để kiểm tra trạng thái thanh toán thay vì tin query parameters trên trang trở về.

## 19. Nếu cần allowlist absolute URL, so sánh origin thật

Trong trường hợp phải nhận absolute URL cho một số origin được phép, hãy kiểm tra **parsed URL**, không kiểm tra raw substring.

Ví dụ Node.js:

```javascript
const ALLOWED_ORIGINS = new Set([
  "https://docs.example.test",
  "https://help.example.test"
]);

function approvedExternalUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048) {
    return null;
  }

  if (/[\u0000-\u001F\u007F\\]/u.test(raw)) {
    return null;
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (url.username || url.password) return null;
  if (!ALLOWED_ORIGINS.has(url.origin)) return null;

  // Ví dụ contract: chỉ phép xem tài liệu, không query/fragment.
  if (url.search || url.hash) return null;
  if (!url.pathname.startsWith("/articles/")) return null;

  return url.toString();
}
```

**Giới hạn cần hiểu:**

- Đây là kiểm soát đích ở **origin và một prefix path**, không phải authorization cho toàn bộ trang.
- `startsWith("/articles/")` chỉ là giới hạn sơ bộ; nếu route tài liệu có IDs/ACL, hãy validate thêm **từng path segment** hoặc build từ ID.
- URL có thể chứa percent-encoding, Unicode và dot-segments; cần integration test với **router thực tế của origin đích** nếu dựa vào path để áp chính sách.
- Nếu đích allowed **tự có open redirect**, việc đi tới origin allowed chưa chắc bảo đảm **đích cuối** nằm trong policy.
- HTTPS và tên miền nằm trong allowlist không thay đánh giá rủi ro khi chia sẻ dữ liệu qua query/path.

Với URL đối tác cụ thể, **constant URL + schema parameters** vẫn đơn giản và vững chắc hơn chấp nhận mọi URL trên origin đó.

## 20. Host header và reverse proxy: đừng lấy base URL từ nơi không tin cậy

Một lỗi thiết kế khác là xây redirect bằng `Host` hoặc `X-Forwarded-Host` trực tiếp:

```text
Client-controlled Host/X-Forwarded-Host
                |
                v
        App dựng absolute URL
                |
                v
         Location: https://...
```

Ví dụ đáng review:

```javascript
const origin = "https://" + req.headers.host;
res.redirect(origin + "/dashboard");
```

Nếu deployment không giới hạn Host header và proxy forwarded headers, giá trị này có thể bị ảnh hưởng bởi request ngoài.

Phòng vệ:

- Dùng **public base URL cố định trong cấu hình** khi cần absolute URL.
- Nếu phải dựa vào forwarded headers, chỉ tin chúng từ **reverse proxy đã định danh** và cấu hình trusted proxy đúng.
- Từ chối Host ngoài allowlist theo hạ tầng/framework.
- Không cho input tùy ý chọn protocol, hostname hay port.
- Với redirect cùng ứng dụng, ưu tiên root-relative path `/dashboard`, không cần dựng absolute URL.
- Test trực tiếp app sau proxy và đường truy cập không qua proxy nếu deployment cho phép.

Đây có thể là **Host header injection / redirect poisoning** hơn là open redirect qua `next`; nhưng chung nguyên nhân là **lấy URL authority từ nguồn sai mức tin cậy**.

## 21. Query string, fragment và dữ liệu nhạy cảm

URL không chỉ gồm host/path. Query và fragment có thể chứa dữ liệu mà ứng dụng đọc hoặc chuyển tiếp.

Ví dụ:

```text
https://app.example.test/continue?next=/dashboard&state=...
```

Lưu ý:

- Không đưa token/password/session ID vào `next`, kể cả khi dự định chỉ redirect nội bộ.
- Không tự append toàn bộ `request.query` lên URL đối tác; chỉ copy **những field đã duyệt**.
- Không coi fragment `#...` là dữ liệu server luôn nhìn thấy: fragment thường được browser xử lý và **không gửi trong HTTP request-target**.
- Client-side JavaScript có thể đọc `location.hash` rồi điều hướng hoặc dùng nó ở DOM sink; cần validate ở client/policy nơi dùng.
- Redirect chain có thể làm query/fragment được bảo toàn hoặc xử lý theo các quy tắc khác nhau; test browser/protocol cụ thể khi dữ liệu nhạy cảm có mặt.
- Một số hệ thống dùng signed state hoặc short-lived authorization codes; không tự xây một "mã xác thực" bằng cách encode raw URL.

**Đừng làm lộ mã OAuth, reset password token hoặc dữ liệu riêng qua public URL và logs** chỉ vì cần "quay lại màn hình trước".

## 22. OAuth/OIDC: redirect_uri phải có chính sách riêng

OAuth/OIDC dùng redirect để đưa trình duyệt từ ứng dụng tới authorization server rồi quay về **redirect URI** của client. Đây là một luồng có đặc quyền, không thể áp dụng mẫu `res.redirect(req.query.next)` tùy ý.

Những nguyên tắc quan trọng:

1. Client cần đăng ký/sử dụng các **redirect URIs hợp lệ theo quy tắc của provider**; không cho attacker chọn một URI bất kỳ.
2. Authorization server cần kiểm tra redirect URI đúng chính sách; với web clients, đăng ký URI cụ thể và **so khớp chính xác** là lựa chọn quan trọng, ngoại lệ nào phải tuân đúng tiêu chuẩn/provider.
3. OAuth client không nên đưa code/token nhận được tới raw `next` sau callback.
4. Sử dụng `state` đúng mục đích chống CSRF/ràng buộc phiên; khi cần quay về màn hình trong app, gắn state với một **route ID đã duyệt** ở server.
5. PKCE giúp bảo vệ authorization code flow trong những tình huống phù hợp; nó **không thay** kiểm tra redirect URI và authorization state.
6. Không tin query `redirect_uri` hoặc `returnUrl` từ người dùng làm URL callback chính thức của client.
7. Không truyền thông tin bí mật qua redirect đối tác chỉ vì domain trông đáng tin.

Một open redirect trên origin liên quan OAuth có thể làm tăng rủi ro trong **một số cấu hình luồng, URI matching hoặc cách truyền credentials**. Nhưng không phải mọi open redirect đều tự động dẫn đến đánh cắp authorization code: cần đánh giá **các bước và chính sách thực tế**.

## 23. Mẫu OAuth login flow an toàn hơn với state và route ID

Một thiết kế ở mức hệ thống:

```text
User chọn "continueTo=orders"
          |
          v
App validate route ID
          |
          v
App tạo OAuth transaction:
  state = opaque random value
  allowedReturnRoute = "orders"
  session binding + expiry
          |
          v
Authorization request dùng redirect_uri cố định
          |
          v
Provider xác thực/redirect tới callback đã đăng ký
          |
          v
App kiểm tra state, PKCE và exchange code
          |
          v
App tạo session đúng principal
          |
          v
App redirect tới constant route "/orders"
```

Lưu ý:

- `state` phải có tính không đoán được và được kiểm tra một lần theo phiên/transaction.
- Nếu state là signed payload thay vì server-side reference, phải kiểm tra integrity, expiry, audience/session binding và **không nhúng bí mật** không cần thiết.
- Route đích không nên được lấy lại từ raw `next` ở callback.
- Callback không cho phép lựa chọn arbitrary domain/port từ query.
- Thông tin lỗi xác thực không được in nguyên request/redirect URI chứa secrets ra HTML/logs công khai.

**Tách hai quyền:** authorization server quyết định quay về **callback nào**, còn ứng dụng quyết định người dùng sau login được đi tới **route nào trong app**.

## 24. SSO, SAML, magic link và password reset

Open redirect cũng có thể xuất hiện trong những flow không dùng OAuth:

- SAML RelayState / return target.
- Email magic link có tham số `continue`.
- Đường dẫn xác minh email rồi quay lại ứng dụng.
- Password reset page có nút "Trở về".
- Deep link từ mobile sang web.
- Link mời tham gia workspace, link chia sẻ tài liệu.

Phải phân biệt:

1. **Token dùng để xác thực/hành động:** phải giới hạn thời hạn, audience, usage và không lộ.
2. **Đích điều hướng:** phải nằm trong route/origin policy, không được chọn tự do chỉ vì token hợp lệ.
3. **Tài nguyên cuối:** vẫn phải kiểm tra quyền người dùng đối với tenant/file/order sau khi redirect.

Một `returnUrl` hợp lệ về cú pháp không có nghĩa người dùng có quyền xem tài nguyên đó. Đồng thời, chặn external redirect không tự ngăn tài khoản bị truy cập sai nếu authentication/authorization có lỗi khác.

## 25. Open redirect chain: đích ban đầu an toàn có thể dẫn tiếp ra ngoài

Giả sử chỉ cho phép:

```text
https://docs.example.test
```

nhưng trang trong origin này có endpoint:

```text
/leave?target=...
```

Nếu nó cho phép chuyển tiếp tùy ý, URL ban đầu vẫn thuộc allowlist nhưng có thể dẫn tới origin khác **qua hop thứ hai**.

Khi đánh giá redirect chain:

- Browser thường tự follow nhiều HTTP 3xx.
- HTTP client/server-to-server cũng có thể tự follow nếu cấu hình cho phép.
- Link scanner, preview generator và security checks có thể chỉ kiểm tra **first hop**.
- URL final có thể khác host/protocol/port ngay cả khi request đầu được duyệt.
- Một hop nội bộ có thể thay method/body (xem `303`, `307`, `308`).
- Một chain có thể tạo redirect loop hoặc tiêu tốn nhiều request.

**Nếu cần cam kết đích cuối chỉ thuộc một tập origin**, không chỉ allowlist first hop; thiết kế redirect policy cho từng bước hoặc không follow redirects tự động trong những tác vụ nhạy cảm.

Đối với người dùng trong browser, cách vững chắc là **không nhận arbitrary target**, kể cả khi target đi qua một "trang chuyển tiếp đáng tin".

## 26. Open redirect và SSRF: giống ở URL, khác ở chủ thể thực thi

**Server-Side Request Forgery (SSRF)** xảy ra khi server bị điều khiển gửi request đến địa chỉ mà người dùng không được phép chọn. Open redirect xảy ra khi một bên bị đưa tới đích không được phép, thường là browser/client.

Hai lớp có thể kết hợp:

```text
Server fetcher nhận URL được cho phép
                  |
                  v
             Initial URL
                  |
             HTTP 302/307
                  |
                  v
          Destination ngoài policy
                  |
                  v
       Fetcher tự follow redirect
```

Một server fetcher cần:

- Kiểm tra URL ở **mỗi hop**, không chỉ initial URL.
- Kiểm soát scheme, hostname, port, resolved IP và DNS/redirect policy phù hợp.
- Chặn truy cập địa chỉ loopback, link-local, metadata, private ranges ngoài policy.
- Không follow redirect tự động nếu ứng dụng cần tự kiểm tra từng hop.
- Có timeout, max redirects, size limits và network egress policy.
- Không gửi credentials/Authorization headers tới origin mới nếu không được phép.

Đây là **SSRF defense** ở phía fetcher, bổ trợ cho open redirect defense ở phía server phát `Location`. Đừng kết luận CSS `url()` dẫn đến SSRF chỉ vì browser tải một ảnh: **chủ thể thực hiện request** và quyền network khác nhau.

## 27. CSS `url()`: tải tài nguyên không đồng nghĩa chuyển trang

Ví dụ CSS:

```css
.hero {
  background-image: url("https://assets.example.test/banner.png");
}

@font-face {
  font-family: "AppFont";
  src: url("/fonts/app.woff2") format("woff2");
}
```

CSS `url()` thường chỉ định **tài nguyên** như ảnh, font, cursor hoặc stylesheet import trong những property hỗ trợ; nó **không mặc nhiên điều hướng top-level page** như HTTP `Location` hoặc `window.location.assign`.

Nhưng nếu người dùng điều khiển URL bên trong CSS, vẫn có rủi ro:

- Browser gửi request ngoài dự kiến, có thể gây lộ metadata/referrer tùy policy.
- Tải tài nguyên không mong muốn hoặc tác động hiệu năng.
- Thay hình ảnh/kiểu hiển thị tạo UI deception.
- Các URL parser/CSS escape sequences và context injection khó xử lý bằng HTML encoding.
- Nếu style text được ghép raw, dữ liệu có thể thay **CSS grammar**, mở rộng tác động ngoài một URL value.

Vì vậy:

- Không nhận raw CSS source nếu tính năng chỉ cần chọn theme.
- Dùng enum/allowlist cho theme, màu, tên asset và resource ID.
- Nếu cần URL resource, server tạo URL từ **asset ID đã kiểm tra**.
- Xem `Content-Security-Policy` như `img-src`, `font-src`, `style-src` theo nhu cầu.
- Phân biệt **CSS injection / resource loading** với **open redirect** và **XSS**.

## 28. CSS style injection: đừng ghép raw cssText

Ví dụ JavaScript không tốt:

```javascript
const userValue = new URLSearchParams(location.search).get("bg");
document.querySelector(".card").style.cssText =
  "background-image: url(" + userValue + ")";
```

Dữ liệu ngoài đi thẳng vào **CSS declaration string**. Ngoài chuyện URL đích, giá trị có thể ảnh hưởng grammar CSS hoặc các declarations lân cận nếu ứng dụng xây source sai.

Một lựa chọn tốt hơn khi chỉ cần chọn ảnh đã duyệt:

```javascript
const THEMES = new Map([
  ["blue", "/assets/themes/blue.png"],
  ["green", "/assets/themes/green.png"],
  ["neutral", "/assets/themes/neutral.png"]
]);

function applyTheme(card, requestedTheme) {
  const assetPath = THEMES.get(requestedTheme);

  if (!assetPath) {
    throw new Error("Unsupported theme");
  }

  // Chỉ dùng path hằng từ allowlist do server kiểm soát.
  card.style.backgroundImage = "url(" + JSON.stringify(assetPath) + ")";
}
```

Ở đây, input chỉ là khóa `requestedTheme`. Danh sách asset paths đã được review, nên không cần parse/sanitize CSS raw từ user.

Một assignment vào `element.style.backgroundImage` vẫn được CSS parser xử lý; nó **không phải một URL sanitizer chung**. Chính sách an toàn đến từ **allowlist của assetPath**, không chỉ việc chuyển từ `cssText` sang property.

## 29. Link HTML, base URL và redirect UI

Một URL được gắn vào `<a href>` là **đích điều hướng khi người dùng nhấn**, không phải HTTP 30x. Nhưng nếu label nói "Tiếp tục tới tài khoản" trong khi href từ raw query trỏ ra ngoài, đó có thể là luồng gây nhầm lẫn.

Ví dụ thiếu kiểm soát:

```javascript
link.textContent = "Quay về trang chính";
link.href = new URLSearchParams(location.search).get("next");
```

Biện pháp:

- Với link nội bộ, chọn đích từ route ID hoặc path server-built.
- Với link ngoài, cho người dùng thấy **hostname đích thật** khi phù hợp.
- Không tin title/label như bằng chứng URL đúng.
- Với `target="_blank"`, áp các thuộc tính `rel` phù hợp như `noopener`/`noreferrer` theo nhu cầu; chúng không thay URL allowlist.
- Kiểm tra HTML `<base href>`: một `base` bị thay đổi có thể khiến link tương đối resolve sang nơi ngoài dự kiến.
- Dùng CSP `base-uri` để hạn chế nguồn base URL khi cần.

**HTML attribute escaping** ngăn dữ liệu thoát khỏi dấu nháy của `href` trong source HTML; nó **không** xác minh protocol hoặc destination của URL được đặt vào attribute.

## 30. `javascript:`, `data:` và các URL scheme khác

Một số URL schemes không giống HTTP(S). Nếu application cho raw input vào navigation/link sink, cần hiểu semantics:

- `https:` và `http:`: URL mạng, phải kiểm tra origin, HTTPS policy.
- `javascript:`: có semantics đặc biệt trong một số navigation contexts và có thể liên quan **DOM XSS**, dù browser/CSP có nhiều hạn chế.
- `data:`: có thể mang inline content, rủi ro phụ thuộc element và browser policy.
- `file:` và custom schemes: không nên được chấp nhận nếu chức năng chỉ cần link web.
- `mailto:`, `tel:`: có thể là hành động hợp lệ cho một số UI, nhưng không thay bằng allowlist HTTP đơn giản mà không xét use case.

Ví dụ:

```javascript
const url = new URL(rawExternalUrl);
if (url.protocol !== "https:") {
  throw new Error("Unsupported URL scheme");
}
```

Đây là **một điều kiện cần** cho external web links; còn phải giới hạn host/origin/path/query và tránh userinfo.

Không khẳng định mọi `Location: javascript:...` đều được trình duyệt thực thi: HTTP redirect tới scheme đặc biệt có cách xử lý và hạn chế tùy browser. Tuy vậy, chính sách tốt vẫn là **không cho scheme lạ** đi vào redirect API.

## 31. Response splitting và open redirect là hai lỗi khác

Nếu header `Location` được tạo từ dữ liệu chứa newline/control characters, có thể phát sinh **header injection/HTTP response splitting** trên những stack yếu hoặc tự xây HTTP response sai.

Ví dụ pattern cần review:

```text
HTTP/1.1 302 Found
Location: <raw user value>
```

Framework hiện đại thường có cơ chế reject/normalize header values nguy hiểm, nhưng **không nên coi framework sẽ sửa mọi redirect policy**.

Phân biệt:

- **Open redirect:** client có thể chọn destination ngoài policy.
- **Response splitting:** dữ liệu thay đổi ranh giới header/response.
- **URL parser mismatch:** validator và navigation target hiểu khác nhau.
- **XSS:** dữ liệu được browser diễn giải như script/markup.

Phòng vệ tổng hợp: không phản chiếu raw URL, reject control characters, dùng API response của framework, build Location từ route/URL object đã xác minh, test qua proxy và các HTTP versions được hỗ trợ.

## 32. Redirect không nên trở thành bộ lọc security hoặc kiểm soát quyền

Một hệ thống có thể nghĩ rằng chỉ cần chuyển người dùng đến trang login trước rồi trở lại URL đích là đã an toàn.

Sai lầm:

```text
GET /admin/export
       |
       v
Nếu chưa login: /login?next=/admin/export
       |
       v
Login xong: redirect tới /admin/export
       |
       v
Không kiểm tra authorization ở endpoint export
```

**Redirect không có vai trò cấp quyền.** `/admin/export` phải kiểm tra actor, role, tenant và resource **ngay khi xử lý request**, dù người dùng đến từ login, bookmark hay một redirect khác.

Điều tương tự với:

- Payment return URLs.
- File download links.
- Dashboard của tenant khác.
- Admin-only screens.
- Password reset completion.
- Link mời/đăng ký tài khoản.

Không đặt **thao tác thay đổi trạng thái** như một GET URL rồi coi việc người dùng được redirect đến URL đó là xác thực ý định. CSRF, idempotency và HTTP method semantics là những lớp khác.

## 33. Referrer-Policy, link previews và khả năng rò rỉ

Khi trình duyệt điều hướng, một số thông tin về trang nguồn có thể đi qua header `Referer` tùy **Referrer-Policy**, context và browser.

Các biện pháp:

- Không chứa secrets trong query/fragment của URL hiển thị.
- Cấu hình `Referrer-Policy` phù hợp, ví dụ `strict-origin-when-cross-origin` hoặc chặt hơn khi nghiệp vụ cần.
- Đánh giá từng trường hợp `rel="noreferrer"` khi mở link ngoài.
- Không copy raw request query sang Location bên ngoài.
- Với previews/link scanners và hệ thống analytics, kiểm soát việc follow redirect và lưu URL cuối.
- Tránh log toàn bộ query string chứa state, reset tokens hoặc mã nhạy cảm.

**Referrer-Policy là defense in depth**, không phải cách cho phép redirect tới arbitrary origin. Browser khác nhau và những thư viện HTTP không phải browser có thể xử lý referrer hoặc redirects khác.

## 34. Trải nghiệm lỗi an toàn: fail closed nhưng không làm hỏng UX

Khi nhận `next` không hợp lệ, ứng dụng có vài lựa chọn:

1. **Reject** request với mã lỗi được công bố khi API yêu cầu đích hợp lệ.
2. **Fallback** về một **route constant** như `/home` nếu UX đã quy định "nếu không chọn được thì về trang chính".
3. Hiển thị trang xác nhận rời website **chỉ khi external navigation là tính năng được phép**, có URL đã parse và chính sách rõ.

Không nên:

- Tự "sửa" URL xấu bằng các phép replace rồi redirect sang kết quả không được kiểm tra lại.
- Chấp nhận mọi đích nhưng chỉ hiện một warning dễ bị click bỏ qua.
- In raw `next` vào HTML error page không escape, tạo **reflected XSS** ngay trên đường xử lý lỗi.
- Dựa vào CSP để chữa lỗi Location.
- Chuyển người dùng tới site ngoài chỉ vì giá trị không parse được theo contract.
- Ghi raw URLs có token vào logs để "debug".

Một phản hồi lỗi có thể có mã `INVALID_CONTINUATION` và request ID do server kiểm soát. Chi tiết parsing cần nằm trong log có phân quyền, không tiết lộ credential/query nhạy cảm.

## 35. Bộ test phân loại URL tối thiểu

Trước khi chạy test, xác định rõ contract. Ví dụ cho helper `safeInternalPath` ở phần 17:

| Candidate | Kỳ vọng |
|---|---|
| `/home` | Allow: `/home` |
| `/orders` | Allow: `/orders` |
| `/account/profile` | Allow: `/account/profile` |
| `/admin` | Reject: path không thuộc allowlist |
| `//outside.example.test` | Reject: network-path |
| `https://outside.example.test` | Reject: absolute origin ngoài |
| `https://app.example.test/home` | Reject: contract chỉ nhận root-relative path |
| `/orders?sort=recent` | Reject: helper không nhận query |
| `/orders#details` | Reject: helper không nhận fragment |
| `/orders/../admin` | Reject: dot segment/path ngoài allowlist |
| `/orders/..` | Reject: normalized khác input |
| `/orders%2F..` | Reject: path không đúng literal allowlist |
| `/orders` có CR/LF | Reject: control character |
| `/orders` có backslash | Reject: input bị cấm |
| `""`, `null`, object | Reject: input không hợp lệ |
| String quá dài | Reject: quota |
| `%2F%2Foutside.example.test` | Reject: không bắt đầu bằng root slash thật |

Bảng này **cố ý dùng allowlist ba path**, nên không thể áp nó nguyên văn cho ứng dụng cần dynamic paths. Khi chức năng mở rộng, cập nhật policy và tests cùng lúc.

## 36. Node.js unit test: internal redirect path

Một ví dụ theo Node test runner, giả định `safeInternalPath` được export từ module `redirect-policy.js`:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");
const { safeInternalPath } = require("./redirect-policy");

test("accepts only designated internal paths", () => {
  assert.equal(safeInternalPath("/home"), "/home");
  assert.equal(safeInternalPath("/orders"), "/orders");
  assert.equal(
    safeInternalPath("/account/profile"),
    "/account/profile"
  );
});

test("rejects external and ambiguous URL forms", () => {
  const badCases = [
    "//outside.example.test",
    "///outside.example.test",
    "https://outside.example.test",
    "https://app.example.test/home",
    "\\\\outside.example.test\\path",
    "/orders/../admin",
    "/orders?next=https://outside.example.test",
    "/orders#details",
    "/orders%2F..",
    "%2F%2Foutside.example.test",
    "/orders\r\nX-Test: bad",
    "",
    null,
    { toString: () => "/home" }
  ];

  for (const value of badCases) {
    assert.equal(safeInternalPath(value), null);
  }
});
```

Điểm quan trọng:

- Test không cần gửi request tới domain ngoài.
- Test kiểm tra **output của policy** chứ không chỉ phản hồi một framework exception.
- Nếu test với URL parser khác, phải test **runtime thật**, không tin kết quả browser và Node luôn giống mọi phiên bản.
- Khi thay đổi danh sách route, thêm test cập nhật cho route mới, không bỏ kiểm tra origin/structure.

Test này chưa chứng minh Express/controller **thực sự gọi helper**, nên cần thêm integration test.

## 37. Express integration test: Location luôn thuộc policy

Ví dụ ý tưởng với test client như Supertest; ứng dụng test có middleware gắn `req.user` giả và route `/login/finish` từ phần 13:

```javascript
const request = require("supertest");
const assert = require("node:assert/strict");

async function expectLocation(choice, expected) {
  const response = await request(app)
    .post("/login/finish")
    .type("form")
    .send({ continueTo: choice })
    .redirects(0);

  assert.equal(response.status, 303);
  assert.equal(response.headers.location, expected);
}

await expectLocation("home", "/home");
await expectLocation("orders", "/orders");
```

Đối với input ngoài policy:

```javascript
const bad = await request(app)
  .post("/login/finish")
  .type("form")
  .send({ continueTo: "https://outside.example.test" })
  .redirects(0);

assert.equal(bad.status, 400);
assert.equal(bad.headers.location, undefined);
```

**Đây là snippet minh họa, không phải file test hoàn chỉnh:** `app` phải được cấu hình với auth fixture trước, và các đoạn `await` cần chạy trong async test/function theo module mode phù hợp.

Một integration test nên kiểm tra **exact Location header** thay vì tự động follow redirect đến website ngoài; kiểm tra thêm cache headers, cookie behavior, auth và method sau POST ở test phù hợp.

## 38. Flask/Python unit tests cho redirect policy

Với helper route ID, có thể tách policy thành hàm đơn giản:

```python
ALLOWED_TARGETS = {
    "home": "/home",
    "orders": "/orders",
    "profile": "/account/profile",
}

def target_for(choice):
    if type(choice) is not str:
        raise ValueError("Invalid continuation")
    try:
        return ALLOWED_TARGETS[choice]
    except KeyError:
        raise ValueError("Unsupported continuation") from None
```

Và kiểm thử:

```python
import pytest

@pytest.mark.parametrize("choice,target", [
    ("home", "/home"),
    ("orders", "/orders"),
    ("profile", "/account/profile"),
])
def test_allowed_targets(choice, target):
    assert target_for(choice) == target

@pytest.mark.parametrize("choice", [
    "https://outside.example.test",
    "//outside.example.test",
    "../admin",
    "",
    None,
    [],
    {"url": "/home"},
])
def test_unapproved_targets_are_rejected(choice):
    with pytest.raises(ValueError):
        target_for(choice)
```

Sau đó integration test Flask `test_client` cần xác minh response trả `Location` đúng path và không có branch khác dùng raw `next`. Đừng chỉ test helper rồi kết luận toàn bộ login/OAuth/callback flow an toàn.

## 39. Browser test: xác minh URL cuối và hành vi điều hướng

Với client-side navigation, browser test giúp phát hiện chỗ code gọi `location.assign` trực tiếp.

Ví dụ Playwright TypeScript trên **local/staging origin được phép**:

```typescript
import { test, expect } from "@playwright/test";

test("continue route stays on the app", async ({ page }) => {
  await page.goto("http://127.0.0.1:3000/continue?to=orders");

  // Giả định /continue dùng route ID và /orders có thật.
  await expect(page).toHaveURL(
    "http://127.0.0.1:3000/orders"
  );
});

test("unknown continuation does not leave origin", async ({ page }) => {
  // Route này phải reject hoặc fallback theo contract ứng dụng.
  await page.goto(
    "http://127.0.0.1:3000/continue?to=" +
    encodeURIComponent("https://outside.example.test")
  );

  const finalUrl = new URL(page.url());
  expect(finalUrl.origin).toBe("http://127.0.0.1:3000");
});
```

Trong test thật, nên **block các network destinations ngoài allowlist** bằng routing/network policy của harness, để test lỗi không tự gửi request ra Internet. Browser test cần kiểm tra **đích cuối** và từng hop đáng chú ý; không chỉ status của response đầu.

Nếu route sai contract và trả page lỗi 400 trong cùng origin, đó có thể là PASS. Nhưng cần kiểm tra **có phát sinh request ngoài nào trước khi hiển thị lỗi không**, đặc biệt với client-side redirect và third-party scripts.

## 40. Property-based/fuzz testing có giới hạn

Kiểm thử thủ công khó bao quát mọi cách mã hóa URL. Có thể dùng property-based testing để sinh:

- Prefix `/`, `//`, `\` và tổ hợp slash/backslash.
- Scheme/host có chữ hoa/thường, port và userinfo.
- Percent-encoded delimiters.
- Unicode hostname/path và ký tự kết hợp.
- Whitespace/control characters.
- Query/fragment lồng URL khác.
- Chuỗi rỗng, null, sai kiểu và độ dài biên.
- Đường dẫn có `.`/`..` hoặc slash lặp.

Một property quan trọng cho redirect policy:

```text
For every accepted input:
    output is one of the server-approved destinations
    output has no attacker-selected scheme/host/port
    output does not contain arbitrary query/fragment
    server authorization still applies at destination
```

Với absolute URL allowlist:

```text
For every accepted URL:
    parsed protocol is HTTPS
    parsed origin belongs to exact allowlist
    no userinfo is present
    path/query satisfy destination-specific schema
```

**Không fuzz một live production redirect endpoint bằng cách tự động follow hàng nghìn URLs lạ.** Test policy bằng pure functions; integration test qua local server và browser có network allowlist.

Nếu phát hiện sai khác parser giữa browser, frontend và backend, hãy lưu **input tối giản + OS/runtime/browser versions** thành regression fixture.

## 41. Test redirect chain và first-hop trust

Một trường hợp integration quan trọng:

```text
/continue?to=docs
       |
       v
https://docs.example.test/start
       |
       v
HTTP 302 Location: another origin
```

Nếu sản phẩm yêu cầu đích cuối là docs origin, một open redirect ở docs có thể làm policy **first-hop allowlist** không đủ. Tùy use case:

- Không cho phép user cung cấp arbitrary path trên docs origin.
- Dùng URL constant và kiểm tra logic downstream.
- Nếu server HTTP client follow redirects, tự xác minh từng hop bằng policy rõ.
- Nếu browser external redirect được phép, hiển thị hostname đích, cân nhắc cơ chế xác nhận rời site theo UX và quyền.
- Test redirect loops, maximum redirects, method preservation và cookie/credential forwarding.
- Không tin return URL từ partner như xác nhận thành công của giao dịch.

**Một external origin trong allowlist vẫn là hệ thống có trách nhiệm/khả năng khác.** Cần hợp đồng liên kết và giới hạn dữ liệu được gửi sang đó.

### 41.1. Second-order open redirect qua dữ liệu đã lưu

Đích chuyển hướng có thể bắt nguồn từ một request cũ nhưng chỉ được sử dụng **nhiều giờ/ngày sau**:

```text
Người dùng lưu "returnUrl" trong profile / database
                 |
                 v
API lưu bằng prepared statement (không có SQL injection)
                 |
                 v
Email worker / notification đọc lại giá trị
                 |
                 v
Hệ thống dựng nút "Tiếp tục" hoặc HTTP Location
                 |
                 v
Browser điều hướng theo URL đã lưu
```

Việc chuỗi URL được lưu trong DB, object storage hay queue **không làm nó đáng tin đối với navigation sink**. Đừng cho rằng parameterized SQL hoặc một bước kiểm tra lúc ghi sẽ đủ mãi mãi: chính sách origin có thể thay đổi, user có thể sửa cấu hình, hoặc worker có đường xử lý khác.

Phòng vệ: lưu **route ID/partner ID có schema** thay vì raw URL khi có thể; validate lại tại **thời điểm sử dụng**, dựng Location/link từ destination policy hiện hành, kiểm tra tenant/authorization và xử lý mọi output HTML theo đúng context. Thêm integration test cho bản ghi cũ hoặc cấu hình di trú, không chỉ test query parameter trong request mới.

## 42. Mã lỗi và log không được tạo lỗ hổng mới

Một anti-pattern:

```javascript
// Sai: raw next được đưa vào HTML, tạo thêm XSS risk.
res.status(400).send(
  "<p>Không thể chuyển đến " + req.query.next + "</p>"
);
```

Ngay cả khi policy redirect đã chặn đích ngoài, **error response** có thể trở thành reflected XSS nếu trả raw input vào HTML parser.

Giải pháp:

- Trả mã lỗi chung JSON hoặc template HTML với contextual output encoding.
- Không đưa raw redirect URL vào error message trừ khi thật sự cần.
- Log structured event gồm `requestId`, route policy ID, classification và timestamp.
- Redact query parameters chứa `token`, `code`, `state` hoặc dữ liệu riêng tư theo policy.
- Giới hạn độ dài input, không để CR/LF làm giả log lines.
- Nếu dashboard hiển thị log, dùng `textContent`/HTML encoding đúng context.

Cùng một input có thể là **URL navigation hazard** ở `Location` và **HTML injection hazard** ở trang lỗi. Mỗi sink cần phòng vệ riêng.

## 43. Các hiểu nhầm phổ biến

### "Bắt đầu bằng / chắc chắn là relative path nội bộ"

Sai. `//outside.example.test` có thể là network-path reference. Phải parse theo base và kiểm tra origin hoặc dùng route IDs.

### "Chỉ cần contains tên miền công ty"

Sai. Host đáng tin có thể nằm trong userinfo, path hoặc hostname trông giống nhau. So sánh parsed `origin`/`hostname` theo policy.

### "Chỉ cần endsWith domain là đủ"

Không luôn đúng. Raw URL khác parsed hostname; subdomain policy, dots, IDN, userinfo và separators phải được xét. Exact origin allowlist là phương án rõ nhất khi chỉ có vài đích.

### "Đã dùng HTTPS nên redirect ngoài không nguy hiểm"

HTTPS bảo vệ kênh truyền tới **origin đang kết nối**; không chứng minh origin ấy thuộc chính sách hoặc đáng tin với nghiệp vụ.

### "Open redirect là XSS"

Không. Open redirect đổi đích điều hướng; XSS làm browser diễn giải dữ liệu như script/markup. Chúng có thể kết hợp nhưng khác nguyên nhân và biện pháp sửa.

### "CSS url() là open redirect"

Không. CSS `url()` thường tải resource, không điều hướng top-level. Tuy nhiên URL resource ngoài policy vẫn có thể gây rủi ro riêng về network, privacy hoặc UI.

### "Kiểm tra đích đầu tiên là đủ"

Không với HTTP clients tự follow redirect hoặc các flow có chain. Nếu đích cuối bị ràng buộc, phải xem tất cả hop liên quan.

### "CSP có thể vá open redirect"

CSP giúp kiểm soát một số cách tải/thực thi tài nguyên và một số hành vi navigation tùy browser/directive, nhưng **không thay allowlist đích ở server**. Các directive như `form-action`, `base-uri` có phạm vi riêng.

### "Redirect sau login đồng nghĩa user được quyền"

Sai. Trang/tài nguyên đích vẫn phải thực hiện authorization tại nơi xử lý.

### "Redirect URI đã hợp lệ nên không cần state/PKCE"

Sai. OAuth/OIDC cần nhiều kiểm soát riêng; redirect URI, state, PKCE và server-side session handling giải quyết những vấn đề khác nhau.

### "Chỉ cần encodeURIComponent toàn bộ URL"

Sai. `encodeURIComponent` dùng để encode **một URL component**; nó không xác minh scheme/host hoặc thay thế URL parser.

### "Kiểm tra IP/hostname một lần đủ chống SSRF qua redirect"

Không. Nếu server fetcher follow redirect, đích các hop sau có thể thay đổi; cần kiểm tra policy khi thực hiện mỗi network request và theo resolved destination.

## 44. Case study: login tiếp tục tới trang đơn hàng

### 44.1. Bối cảnh

Một nền tảng thương mại cho người dùng truy cập `/orders`. Nếu chưa đăng nhập, hệ thống đưa người dùng tới `/login` và muốn quay lại `/orders` sau khi xác thực.

Thiết kế cũ lưu nguyên URL:

```text
GET /login?next=<raw destination>
        |
        v
Form ẩn chứa next
        |
        v
POST /login
        |
        v
res.redirect(next)
```

### 44.2. Root cause

- Input `next` không thuộc một allowlist.
- Server phản chiếu nó vào `Location`.
- URL có thể chứa scheme/host ngoài hoặc network-path.
- Thông báo lỗi có thể in raw `next` vào HTML.
- Một số luồng OAuth/SSO cũng reuse trường `next` mà không ràng buộc với transaction state.
- Người dùng có thể tin domain ban đầu dù đích cuối đã bị thay đổi.

### 44.3. Thiết kế cải thiện

```text
GET /orders
    |
    v
Middleware lưu continuation = "orders" vào session
    |
    v
GET /login
    |
    v
POST /login (authentication + CSRF protections)
    |
    v
Resolve continuation bằng server route table
    |
    v
303 Location: /orders
    |
    v
GET /orders (authorization được kiểm tra tại đây)
```

Nếu người dùng tự chọn một mục điều hướng, client chỉ gửi enum `home/orders/profile`, không gửi raw URL.

### 44.4. Test hồi quy

| Ca | Kỳ vọng |
|---|---|
| ContinueTo `orders` | Redirect tới `/orders` |
| ContinueTo `home` | Redirect tới `/home` |
| ContinueTo URL absolute ngoài | Reject hoặc fallback constant |
| ContinueTo `//outside.example.test` | Không rời origin |
| ContinueTo path không thuộc allowlist | Reject |
| ContinueTo sai kiểu/không có dữ liệu | Theo contract; không có raw redirect |
| Form có duplicated continueTo | Không parser ambiguity |
| User không có quyền xem orders | Endpoint `/orders` trả lỗi quyền |
| POST login có body nhạy cảm | Không dùng 307/308 sang external URL |
| Trang lỗi nhận raw next | Không tạo HTML injection |
| OAuth callback có next raw | Không tin; dùng stored state và route ID |
| Browser test ở staging | Không có external network request ngoài policy |

### 44.5. Kết quả mong muốn

Người dùng sau login được đưa về đúng trang trong ứng dụng; URL đích không do request raw tự định nghĩa; xác thực và phân quyền vẫn ở đúng tầng; không có bí mật trong redirect; mọi đường lỗi sử dụng encoding phù hợp.

**Bài học:** một tính năng "tiếp tục nơi đang xem" nên được mô hình hóa như **trạng thái nghiệp vụ**, không phải một quyền cho caller điều khiển URL tùy ý.

## 45. Quy trình review codebase

Khi review một hệ thống có URL navigation:

1. **Inventory sources:** query/path/body `next`, `returnUrl`, `continue`, `redirect`, `url`, database, queue, OAuth state và headers.
2. **Inventory server sinks:** `res.redirect`, `Location`, Spring redirect views, Flask/Django redirect APIs, gateway rules.
3. **Inventory client sinks:** `location.href`, `assign`/`replace`, `window.open`, anchor/form URLs, meta refresh, router navigation.
4. **Phân loại chức năng:** path nội bộ, partner link, OAuth callback, redirect chung hay resource URL.
5. **Thu hẹp input contract:** route IDs, typed parameters, exact configured external destinations.
6. **Parse/canonicalize:** kiểm tra origin, scheme, userinfo, port, path, query và fragment nếu còn nhận URL.
7. **Kiểm tra proxy/host headers:** base URL tin cậy, route builder và forwarded header policy.
8. **Xử lý redirect chains:** first hop vs final destination, browser và HTTP clients có behavior khác.
9. **Kiểm soát dữ liệu:** không chuyển token/secret/query nhạy cảm sang origin ngoài.
10. **Kiểm tra auth:** user có quyền thực hiện hành động và truy cập tài nguyên đích?
11. **Test error routes:** input bị từ chối không bị phản chiếu raw sang HTML/CSS/JS hoặc logs.
12. **Test CSS/HTML URL sinks:** `url()`, `href`, `src`, `action`; không áp cùng chính sách cho mọi sink.
13. **Thêm regression fixtures:** network-path, userinfo, Unicode, percent encoding, backslash, dot segments và control chars.
14. **Giám sát:** số lần redirect ngoài policy bị chặn và luồng đáng ngờ, không log secrets.

Chỉ tìm kiếm string `"redirect"` chưa đủ: một helper/router/proxy có thể phát sinh navigation mà code controller không có tên hàm đó. Ngược lại, một redirect constant là hành vi hợp lệ và không phải open redirect.

## 46. Checklist kiểm thử và triển khai

- [ ] Đã xác định rõ mọi navigation sink ở server và client.
- [ ] Đã phân biệt open redirect, URL injection, CSS resource loading, XSS và SSRF.
- [ ] Nếu đích hữu hạn, dùng route ID/enum và URL constant do server sở hữu.
- [ ] Không phản chiếu raw `next/returnUrl/redirect` vào `Location` hoặc `location.assign`.
- [ ] Không chấp nhận network-path `//host` chỉ vì nó bắt đầu `/`.
- [ ] Không dùng substring/regex raw làm kiểm tra hostname/origin.
- [ ] Nếu nhận URL, parse bằng thư viện đúng và xác minh protocol, origin, userinfo, port, path, query, fragment.
- [ ] Có policy xử lý dấu `\`, dot segments, Unicode/IDN, percent encoding, control chars và duplicate parameters.
- [ ] Dùng chính URL đã validate hoặc URL được dựng lại từ trusted components để redirect.
- [ ] Không để client-controlled Host/forwarded headers quyết định public base origin.
- [ ] Absolute external URL chỉ đến từ trusted configuration/allowlist chính xác.
- [ ] External navigation có kiểm tra tác vụ, đối tác, quyền và dữ liệu chuyển tiếp.
- [ ] OAuth/OIDC redirect_uri được đăng ký/xác minh theo protocol và client implementation.
- [ ] OAuth state/PKCE/session và app continuation route được xử lý độc lập.
- [ ] Không đưa secrets/auth codes/reset tokens vào external URL/query logs không cần thiết.
- [ ] Không dùng 307/308 vô ý để forward sensitive POST body sang đích ngoài.
- [ ] Login/SSO/password reset/deep link không coi redirect là authorization.
- [ ] Nếu HTTP fetcher tự follow redirect, kiểm tra mỗi hop theo SSRF/egress policy.
- [ ] Không coi CSS `url()` là top-level navigation; CSS resource URLs có chính sách nguồn riêng.
- [ ] Nếu CSS được tạo từ input, không ghép raw `cssText`; dùng enum/typed style values.
- [ ] HTML `href/src/action` và CSS `url()` có policy theo từng sink, không chỉ HTML escaping.
- [ ] Trang lỗi không in raw URL vào HTML; có contextual encoding và request ID.
- [ ] Unit test route policy; integration test exact `Location`; browser test final URL và external network requests.
- [ ] Regression tests bao gồm `//`, `@`, port, scheme, backslash, Unicode, encoded slash, query, fragment, CR/LF.
- [ ] Test multi-step redirect chain, redirect loops và cache/method semantics.
- [ ] Có giám sát và xử lý logs an toàn, không lưu secrets trong full URLs.
- [ ] Khi thay proxy/router/framework/URL library, chạy lại test theo runtime/browser thật.

## 47. Liên hệ với các nhóm injection khác

Open redirect thường là vấn đề **điều khiển URL/navigation** chứ không phải yêu cầu interpreter thực thi mã, nhưng nó có thể là một mắt xích trong chuỗi injection.

| Nhóm | Ranh giới chính | Kỹ thuật phòng vệ |
|---|---|---|
| **Open redirect** | User data → navigation target | Route IDs, exact origin/path policy, URL parsing |
| **HTML/XSS** | User data → browser HTML/JS parser | Output encoding, safe DOM APIs, HTML sanitizer khi cần |
| **CSS injection** | User data → CSS grammar/resource URLs | Typed style API, theme/asset allowlist, resource CSP |
| **DOM XSS** | Client data → `innerHTML`/JS sink | `textContent`, DOM construction, Trusted Types |
| **SQL injection** | Data → SQL syntax | Prepared statements, allowlist structure |
| **NoSQL injection** | Data → filter/update operator tree | Schema/DSL allowlist |
| **OS command injection** | Data → shell syntax | No raw shell, fixed executable/argv |
| **Argument injection** | Data → CLI options/subcommands | Option/operand grammar kiểm soát |
| **LDAP injection** | Data → LDAP filter/DN grammar | Filter binding/escape, DN builder |
| **XPath/XQuery injection** | Data → XML query expression | Variable binding, query templates |
| **Template injection** | Data → template source | Template cố định, context binding |
| **Prompt injection** | Untrusted content → agent/tool commands | Phân quyền tool, schema và kiểm tra hành động |

Ví dụ một API dùng SQL parameterization để đọc `returnUrl` đã lưu **không đồng nghĩa** redirect an toàn; vấn đề nằm ở **navigation sink**. Ngược lại, một URL từ tool/LLM có thể chứa nội dung thuyết phục, nhưng server phải tự xác minh destination trước khi dùng nó ở trình duyệt hoặc HTTP client.

## 48. Tổng kết

**Open redirect liên quan** là chủ đề giao nhau giữa quản lý URL, điều hướng, HTML và CSS resource references. Một tham số `next` hoặc `returnUrl` không được kiểm soát có thể khiến website đáng tin chuyển người dùng tới origin ngoài dự kiến, ngay cả khi ứng dụng không có SQL injection hay XSS trực tiếp.

Ưu tiên giải pháp theo thứ tự:

1. **Không nhận raw URL nếu không cần:** dùng route ID hoặc destination được cấu hình.
2. **Nếu buộc phải nhận URL:** parse đúng, so sánh origin/scheme/path theo policy, kiểm soát canonicalization và không cấp quyền cho query/fragment tùy ý.
3. **Giữ quyền và bí mật ở tầng riêng:** authorization tại tài nguyên đích, OAuth redirect/state/PKCE đúng, không phát tán token.
4. **Đánh giá từng sink:** HTTP `Location`, JavaScript navigation, HTML links và CSS `url()` có semantics khác nhau.
5. **Kiểm thử đích cuối và chuỗi redirect** bằng unit, integration và browser tests; đối chiếu hành vi của proxy/runtime thật.

Một URL hợp lệ về cú pháp chưa chắc là một **đích được phép**. Một link bắt đầu trên domain tin cậy chưa chắc kết thúc tại đó. Và một CSS `url()` tải tài nguyên không đồng nghĩa với open redirect. Phòng vệ vững chắc là **ràng buộc đích theo chính sách sản phẩm, kiểm tra dữ liệu ở đúng nơi sử dụng và không cho nguồn ngoài tự chọn những khả năng điều hướng vượt quyền**.
