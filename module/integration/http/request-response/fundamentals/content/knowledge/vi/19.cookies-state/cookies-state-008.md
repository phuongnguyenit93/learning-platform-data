# SameSite và quan hệ giữa site với origin

Một người dùng đăng nhập tại `https://app.example.com`. Trình duyệt đã lưu session cookie `sid`, nhưng khi người dùng mở liên kết từ một website khác, tải iframe hoặc ứng dụng gọi API ở `https://api.example.com`, cookie có thể **được gửi hoặc không được gửi** tùy theo **ngữ cảnh site của request**, không chỉ hostname của URL đích. Thuộc tính **`SameSite`** của `Set-Cookie` giúp hạn chế những tình huống trình duyệt tự gắn cookie vào request xuất phát từ **ngữ cảnh cross-site**, qua đó giảm một số nguy cơ CSRF và cross-site tracking.

Ba giá trị quan trọng:

- **`SameSite=Strict`**: hạn chế mạnh; cookie chỉ được gửi trong những ngữ cảnh được trình duyệt xác định là **same-site** theo thuật toán áp dụng.
- **`SameSite=Lax`**: cho phép các request same-site và, trong điều kiện nhất định, một số **top-level cross-site navigations** dùng phương thức safe như GET.
- **`SameSite=None`**: không áp dụng ràng buộc same-site của Strict/Lax; các browser hiện đại thường yêu cầu **`Secure`** và vẫn có thể áp dụng chính sách chặn/partition third-party cookies.

Điểm dễ nhầm nhất: **`site` không phải `origin`**. Hai URL `https://app.example.com` và `https://api.example.com` thường là **same-site nhưng cross-origin**; ngược lại, `https://app.example.com` và `http://app.example.com` có cùng hostname nhưng trong mô hình **schemeful same-site** hiện đại lại được xem là **cross-site** vì khác scheme. `SameSite` không phải thay thế cho `CORS` hoặc xác thực/phân quyền.

Bài thuộc chương **Cookie và trạng thái** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo phạm vi module, chúng ta theo dõi hành trình HTTP request–response qua URL, method, status code, headers, body, phiên bản giao thức và kết nối; qua đó thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Trọng tâm là **quan hệ site/origin, lựa chọn cookie theo ngữ cảnh request và ranh giới bảo mật của SameSite**.

Sau bài học, bạn có thể:

1. Tính **origin = scheme + host + port** và xác định **schemeful site** từ scheme và **registrable domain** dựa trên Public Suffix List.
2. Phân biệt `same-origin`, `same-site`, `cross-origin`, `cross-site` trong những ví dụ subdomain, port, scheme và public suffix.
3. Đọc `Set-Cookie` và dự đoán khi nào `Strict`, `Lax`, `None` có thể cho phép cookie trong navigation, form, fetch/XHR hoặc iframe.
4. Hiểu khác biệt giữa **SameSite được ghi rõ** và **SameSite bị bỏ trống**, kể cả ngoại lệ mặc định mang tính tương thích ở một số browser.
5. Phân tích độc lập `Domain`/host-only, `Path`, `Secure`, `HttpOnly`, tuổi cookie, `SameSite`, cookie partition và Fetch credentials.
6. Hiểu vì sao **CORS cho phép đọc response không đồng nghĩa cookie được gửi**, cũng như vì sao SameSite không chặn CSRF từ mọi subdomain.
7. Thiết kế luồng login, SSO/OAuth callback, BFF, logout và API khác origin an toàn.
8. Kiểm chứng bằng DevTools, các request/response mẫu, cURL và Java mà không tiết lộ SID thật.

## 1. Vì sao phải phân biệt “site” và “origin”?

Browser sử dụng **origin** để thực thi nhiều chính sách cách ly web, nổi bật là same-origin policy và CORS. Trong khi đó, SameSite cookies xét quan hệ **site** giữa ngữ cảnh khởi tạo request và tài nguyên đích, theo thuật toán *site for cookies* của user agent.

| Khái niệm | Thành phần chủ yếu | Dùng cho |
|---|---|---|
| **Origin** | Scheme + hostname + port hiệu lực | Same-origin policy, CORS, quyền đọc response, nhiều Web APIs |
| **Schemeful site** | Scheme + registrable domain (hoặc quy tắc fallback phù hợp) | SameSite cookies, site context, một số privacy policies |
| **Host** | Tên máy trong URL, ví dụ `api.example.com` | Host-only/Domain cookie matching |
| **Domain cookie** | `Domain=example.com` hợp lệ | Chọn những request hosts được gửi cookie |
| **Top-level site** | Site của trang ở cấp trên cùng (có xét ngữ cảnh) | Phân biệt first-party/third-party và partition |
| **Site for cookies** | Site được user agent tính từ client/ancestor/navigational context | Quyết định request same-site hay cross-site cho SameSite |

**Bằng cùng một tổ chức sở hữu không có nghĩa là cùng origin hay site.** Ngược lại, nhiều subdomain của cùng registrable domain có thể same-site nhưng vận hành bởi các nhóm/đối tác có mức tin cậy khác nhau.

### 1.1. Ví dụ khởi đầu

Giả sử người dùng ở `https://app.example.com/dashboard`:

- Gọi `https://app.example.com/api/me`: **same-origin và same-site**.
- Gọi `https://api.example.com/me`: **cross-origin nhưng same-site**.
- Gọi `https://evil.example.net/collect`: **cross-origin và cross-site**.
- Gọi `http://app.example.com/me`: **cross-origin và cross-site theo schemeful site**, đồng thời URL HTTP không an toàn.
- Gọi `https://app.example.com:8443/api/me` từ origin mặc định port 443: **cross-origin nhưng same-site**.

Đây là những cách phân loại URL có tính nền tảng. Với request thực tế, browser còn tính **nguồn khởi tạo, site for cookies, redirect chain, sandboxed/opaque origins và ancestor contexts**; không phải mọi tình huống có thể suy đầy đủ chỉ từ hai hostname.

## 2. Origin: scheme, host và port

Một origin trên web thường được biểu diễn:

```text
origin = (scheme, host, port)

https://app.example.com             -> (https, app.example.com, 443)
https://app.example.com:443         -> (https, app.example.com, 443)
https://app.example.com:8443        -> (https, app.example.com, 8443)
http://app.example.com              -> (http,  app.example.com, 80)
https://api.example.com             -> (https, api.example.com, 443)
```

Hai origin bằng nhau khi **cả scheme, host và port hiệu lực bằng nhau**; khác bất kỳ thành phần nào thì **cross-origin**.

### 2.1. Origin khác port

Trang tại `https://app.example.com` gọi `https://app.example.com:8443`: tên host và scheme giống nhau, nhưng port khác, nên browser xem đây là **cross-origin request**. CORS có thể cần được xử lý khi frontend script đọc response. **Cookie không dùng port làm boundary như origin**, nên cookie phù hợp vẫn có thể được gửi nếu các chính sách khác cho phép.

### 2.2. Origin khác subdomain

`https://app.example.com` và `https://api.example.com` là hai origin khác nhau vì hostname khác. Một response API không tự được JavaScript ở app đọc nếu chính sách same-origin/CORS không cho phép, dù hai URL **cùng site**.

### 2.3. Origin khác scheme

`http://app.example.com` và `https://app.example.com` khác origin. TLS/`Secure` còn ảnh hưởng việc cookie có được gửi; không được biến một request HTTP thành an toàn chỉ nhờ nó cùng hostname.

## 3. Registrable domain và Public Suffix List

Để hiểu **site**, không thể luôn lấy **hai nhãn cuối của hostname**:

```text
shop.example.com     -> registrable domain thường là example.com
shop.example.co.uk   -> registrable domain thường là example.co.uk
```

`co.uk` là một public suffix. Lấy hai nhãn cuối của `shop.example.co.uk` sẽ cho `co.uk`, trong khi nhiều tổ chức không liên quan cùng đăng ký domain dưới hậu tố này.

Các trình duyệt thường sử dụng kiến thức về **Public Suffix List (PSL)** hoặc quy tắc tương đương để xác định registrable domain/eTLD+1 cho các trường hợp web thông dụng. PSL có thể chứa cả những miền do một nhà cung cấp vận hành và cho nhiều người tạo subdomains; các kết quả cần tuân đúng chính sách/thư viện của user agent.

### 3.1. eTLD+1 là cách nói tắt, không phải tách chuỗi

`eTLD+1` nghĩa là public suffix cộng thêm một nhãn bên trái tạo thành domain có thể đăng ký theo quy tắc áp dụng.

| Host | Public suffix điển hình | Registrable domain |
|---|---|---|
| `app.example.com` | `com` | `example.com` |
| `api.example.com` | `com` | `example.com` |
| `shop.example.co.uk` | `co.uk` | `example.co.uk` |
| `docs.example.co.uk` | `co.uk` | `example.co.uk` |

Không tự viết `hostname.split(".").slice(-2)` để quyết định SameSite hoặc Domain cookie cho mọi tên miền. Với `localhost`, IP literal, file URLs hoặc một số opaque origins, thuật toán có nhánh đặc biệt; cần kiểm tra chuẩn/user agent thay vì áp dụng eTLD+1 một cách mù quáng.

## 4. Schemeful site: scheme cũng là một phần của site

Trong mô hình **schemeful same-site** của browser hiện đại, một site thường có dạng:

```text
site = (scheme, registrable domain)

https://app.example.com  -> (https, example.com)
https://api.example.com  -> (https, example.com)
http://app.example.com   -> (http,  example.com)
https://docs.example.net -> (https, example.net)
```

Do vậy, `https://app.example.com` và `https://api.example.com` là **same-site**, còn `http://app.example.com` và `https://app.example.com` **khác scheme nên cross-site** trong mô hình này.

### 4.1. Site không bao gồm port như origin

| URL A | URL B | Same-origin? | Schemeful same-site? |
|---|---|---|---|
| `https://app.example.com` | `https://app.example.com/api` | Có | Có |
| `https://app.example.com` | `https://api.example.com` | **Không** | **Có** |
| `https://app.example.com` | `https://app.example.com:8443` | **Không** | **Có** |
| `https://app.example.com` | `http://app.example.com` | **Không** | **Không** |
| `https://app.example.com` | `https://example.com` | **Không** | **Có** |
| `https://shop.example.co.uk` | `https://docs.example.co.uk` | **Không** | **Có** |
| `https://shop.example.co.uk` | `https://shop.other.co.uk` | **Không** | **Không** |
| `https://app.example.com` | `https://app.example.net` | **Không** | **Không** |

Những dòng trong bảng là **so sánh hai URL thông thường**, không mô tả hết thuật toán chọn cookie khi request bị redirect hay được tạo trong iframe có các ancestor sites khác nhau.

### 4.2. Schemeful site và chuyển HTTP → HTTPS

Nếu một website có trang HTTP tải tài nguyên HTTPS cùng hostname, request có thể được xem là **cross-site** theo schemeful model. Điều đó không có nghĩa nên bỏ SameSite để hỗ trợ HTTP cũ. Thiết kế production nên dùng HTTPS nhất quán, certificate validation, `Secure` cookies và HSTS khi phù hợp.

## 5. Site for cookies: không phải lúc nào cũng là URL đích

Một request có **target URL** và một **ngữ cảnh tạo request**. Khi browser quyết định SameSite, nó phải tính quan hệ của các site trong ngữ cảnh đó, chứ không chỉ hỏi “target có cùng domain với target không?”.

Ba kịch bản khác nhau:

1. User đang ở `https://app.example.com`, script gọi `https://api.example.com`. Hai host có thể **same-site**.
2. User đang ở `https://evil.test`, trang này tạo một form hoặc iframe tới `https://app.example.com`. Dù URL đích là app, request được tạo trong **cross-site context**.
3. User truy cập một trang app được nhúng trong iframe trên `https://portal.other.test`. Một số quyết định *site for cookies* có thể phụ thuộc **top-level site và chuỗi ancestor contexts**, không chỉ origin của frame app.

### 5.1. Top-level navigation khác subresource

- **Top-level navigation:** người dùng click link hoặc trình duyệt điều hướng **trang cấp trên cùng** tới URL khác.
- **Subresource request:** script, ảnh, font, iframe hoặc dữ liệu được tải trong context của một trang đang mở.
- **Iframe navigation:** điều hướng một **nested browsing context**, không phải top-level navigation chỉ vì nội dung iframe có địa chỉ riêng.
- **fetch/XHR:** request do script khởi tạo, có credentials mode và SOP/CORS rules riêng.

Sự khác biệt này **quyết định nhánh cho phép của `SameSite=Lax`** đối với cross-site requests. Không phải mọi GET đều được Lax cho phép; *cross-site GET bằng fetch hoặc image* khác *top-level cross-site GET navigation*.

### 5.2. Sơ đồ hai phép so sánh

```mermaid
flowchart TD
    A["Trang/chương trình tạo request"] --> B["Browser xác định site for cookies"]
    C["Target request URL"] --> D["Browser xác định site đích"]
    B --> E{"Ngữ cảnh được xét same-site?"}
    D --> E
    E -->|Có| F["SameSite gate có thể cho Strict/Lax/None"]
    E -->|Không| G{"Cookie Lax và top-level navigation với safe method?"}
    G -->|Có| H["Lax có thể cho phép; Strict vẫn chặn"]
    G -->|Không| I["Chỉ None có thể vượt SameSite gate"]
    F --> J["Tiếp tục kiểm tra Domain/Path/Secure/expiry/policy"]
    H --> J
    I --> J
    J --> K{"Cookie được browser chọn?"}
    K -->|Có| L["Request Cookie: name=value"]
    K -->|Không| M["Không gửi cookie"]
```

Sơ đồ nêu quy tắc lõi để học. Thực tế còn có redirect taint, default-Lax compatibility, browser policies và các điều kiện khác; nhánh “None có thể” **không có nghĩa browser chắc chắn gửi** trong third-party contexts.

## 6. SameSite được viết trong Set-Cookie, không phải trong Cookie request

Server phát:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Strict
Set-Cookie: widget=opaque-id; Path=/; Secure; SameSite=None
Cache-Control: no-store

```

Browser lưu các metadata nếu Set-Cookie hợp lệ và policy cho phép. Khi tạo request, cookie được chọn **theo request context, URL và attributes** rồi gửi:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id; locale=vi

```

`Cookie` request **không mang lại** chuỗi `SameSite=Lax`, `SameSite=Strict` hay `SameSite=None`. Server không thể chỉ nhìn `Cookie: __Host-sid=...` mà biết user agent đã áp dụng SameSite nào, hoặc request có thực sự do trình duyệt chuẩn gửi không.

### 6.1. SameSite là attribute cookie, không phải header áp dụng mọi credential

Một token được gửi trong `Authorization: Bearer ...` **không tự bị SameSite cookie attribute chi phối**. Một HTTP client không phải browser có thể gắn Cookie thủ công. Server luôn cần xác thực/ủy quyền dựa trên trust model, không coi SameSite là chữ ký chứng minh request từ nguồn được tin.

### 6.2. Nhiều cookie, nhiều Set-Cookie response fields

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Strict
```

Không gộp nhiều `Set-Cookie` response headers bằng dấu phẩy như list-valued header; thuộc tính `Expires` cũng có thể chứa dấu phẩy trong chuỗi ngày.

## 7. SameSite=Strict: ưu tiên hạn chế cross-site

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Strict
```

Cookie Strict **có thể được gửi** trong same-site contexts đủ điều kiện, nhưng **thường không được gửi** cho một request được browser phân loại là cross-site, kể cả khi đó là **top-level GET navigation** từ một website khác.

Ví dụ người dùng đang ở `https://news.example.net` và click:

```html
<a href="https://app.example.com/account">Mở tài khoản</a>
```

Request đầu tiên tới app trong navigation từ news khác site thường **không mang cookie Strict**. Người dùng có thể thấy giao diện chưa đăng nhập ở lần tải đầu, dù browser vẫn lưu cookie Strict và có thể gửi trong các request same-site tiếp theo.

### 7.1. Strict vẫn được gửi trong cross-origin nhưng same-site request

Trang `https://app.example.com` gọi `https://api.example.com`, nếu **cookie thuộc API host hoặc có Domain scope bao phủ API** và các điều kiện khác thỏa, `SameSite=Strict` vẫn có thể được browser chọn. **Strict nói về site, không yêu cầu same-origin.**

### 7.2. Strict và UX

Strict phù hợp khi muốn bảo vệ cookie trong những luồng nhạy cảm và hệ thống chấp nhận việc **cross-site entry/navigation** không tự có session cookie ngay từ request đầu. Nhưng có thể làm một số login redirect, deep-link hoặc liên kết từ email/website khác cần thiết kế rõ:

- Không tự đổi cookie thành None chỉ vì một request deep-link thiếu SID.
- Có thể dùng kiến trúc phiên đa lớp hoặc flow tạo session trong ngữ cảnh phù hợp.
- Cần kiểm tra toàn bộ redirect/SSO callback và browser behavior thực tế.
- Server vẫn cần authorization cho mọi operation.

### 7.3. Strict không chữa CSRF từ sibling subdomain

Nếu một subdomain `preview.example.com` bị attacker kiểm soát, request do trang đó khởi tạo tới `app.example.com` có thể được browser phân loại **same-site** trong schemeful site cùng `https://example.com`. Strict cookie vẫn có thể được gửi nếu host/path/credentials và những điều kiện khác cho phép. Vì vậy **SameSite không cô lập các subdomain có trust level khác nhau**.

## 8. SameSite=Lax: mặc định thực dụng cho nhiều session flows

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Lax cho phép cookie trong same-site contexts và **một số cross-site top-level navigations sử dụng phương thức safe**. Một ví dụ quan trọng là khi user click liên kết GET từ một website khác sang trang app.

### 8.1. Cross-site top-level GET navigation

Đang ở `https://blog.other.net`, người dùng click:

```html
<a href="https://app.example.com/account">Xem tài khoản</a>
```

Với `SameSite=Lax`, browser **có thể gửi session cookie phù hợp** trong top-level GET navigation (theo những điều kiện còn lại). Vì vậy Lax thường giảm ảnh hưởng UX của Strict đối với inbound links.

### 8.2. Cross-site subresource GET không giống top-level navigation

Khi một trang attacker-hosted nhúng:

```html
<img src="https://app.example.com/track">
<iframe src="https://app.example.com/account"></iframe>
```

đây **không phải** top-level navigation sang app. Với cross-site context thông thường, cookie **Lax không được gửi** cho những kiểu request này chỉ nhờ method GET. Đây là chỗ thường bị hiểu sai thành “Lax cho mọi GET”.

### 8.3. Cross-site fetch GET cũng không được ngoại lệ top-level

```javascript
// Script chạy trên https://evil.test:
fetch("https://app.example.com/account", {
  method: "GET",
  credentials: "include"
});
```

`credentials: "include"` không biến cross-site fetch thành top-level navigation. Cookie Lax **thường không được gửi** trong ngữ cảnh này, dù HTTP method là GET. CORS còn điều khiển việc script có thể đọc response, nhưng **không thể ép Lax cookie vượt qua SameSite restriction**.

### 8.4. Cross-site POST form không thuộc ngoại lệ Lax tường minh

```html
<form action="https://app.example.com/transfer" method="POST">
  <input name="amount" value="100">
  <button type="submit">Gửi</button>
</form>
```

Đây là cross-site POST. Cookie được đặt **tường minh `SameSite=Lax`** thông thường **không được gửi** vì POST không phải safe method. Không vì thế kết luận transfer endpoint đã an toàn: hệ thống vẫn phải dùng CSRF protection và kiểm tra quyền, vì browser defaults/edge cases, sibling subdomains hoặc những cách credential khác có thể tồn tại.


## 9. Mặc định khi thiếu SameSite: không nên trông chờ hành vi giống mọi browser

Ví dụ cookie không ghi thuộc tính:

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly
```

Nhiều browser hiện đại áp dụng chính sách **Lax-by-default**: cookie không nêu SameSite được đối xử *gần giống* Lax. Nhưng không nên đánh đồng tuyệt đối với **cookie được đặt tường minh `SameSite=Lax`**.

### 9.1. Ngoại lệ “Lax-allowing-unsafe” khi SameSite không được khai báo

Để tương thích, một số browser có thể áp dụng phiên bản Lax mặc định **nới lỏng với cookie mới được đặt gần đây**: cho phép cookie đó trong một số **top-level cross-site navigations bằng unsafe method** (chẳng hạn POST) trong một cửa sổ ngắn, thường được mô tả là **khoảng hai phút**.

Ví dụ ngữ cảnh:

```text
T0: app.example.com trả Set-Cookie sid=...; Secure; HttpOnly
    (KHÔNG khai báo SameSite).

T0 + 30 giây:
    Một top-level cross-site POST navigation tới app.example.com.

Một số browser có thể gửi cookie vừa đặt trong tình huống này
theo chính sách Default/Lax-allowing-unsafe.
```

Những giới hạn:

- Đây là **hành vi tương thích của một số user agents**, không phải bảo đảm mọi browser/version sẽ áp dụng.
- Ngoại lệ liên quan cookie **thiếu SameSite**, **không được mặc định áp dụng cho `SameSite=Lax` tường minh**.
- Không nên dùng nó để triển khai SSO/CSRF flow, vì hành vi có thể thay đổi theo browser và thời gian tạo cookie.
- Không suy rằng mọi POST mới, mọi iframe POST hoặc fetch POST đều được nới lỏng.
- **Nên khai báo SameSite rõ ràng**, thiết kế CSRF protection server-side và kiểm thử callback/redirect thật.

### 9.2. Unknown/invalid SameSite không là chính sách an toàn đáng tin

Nếu dùng giá trị sai cú pháp hoặc không được user agent hiểu, hành vi fallback có thể khác giữa các triển khai và thời kỳ. Không kỳ vọng `SameSite=Off` là tương đương `None`. Chỉ dùng `Strict`, `Lax` hoặc `None` theo tài liệu client/tiêu chuẩn áp dụng, với `Secure` khi cần.

### 9.3. Không dùng cookie mặc định thay quyết định thiết kế

Đối với SID:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

nêu rõ Lax có thể giúp hành vi nhất quán hơn so với phụ thuộc default. Tuy nhiên lựa chọn Lax/Strict/None vẫn phải dựa vào luồng thực tế và threat model.

## 10. SameSite=None: bỏ giới hạn same-site, không bỏ tất cả các giới hạn khác

Cookie:

```http
Set-Cookie: widgetState=opaque-id; Path=/; Secure; HttpOnly; SameSite=None
```

`None` nghĩa là cookie có thể được xét gửi cả trong **cross-site contexts**, không bị chặn riêng bởi Strict/Lax gate. Nó có thể cần cho một số widget nhúng hoặc identity flow thực sự cross-site.

**Nhưng None không phải “luôn gửi cookie”:**

1. Browser hiện đại thường yêu cầu **`SameSite=None` kèm `Secure`**, được đặt từ một ngữ cảnh bảo mật phù hợp.
2. Cookie vẫn phải còn hạn và **Domain/Path** phải khớp request URL.
3. Request phải đi qua kênh phù hợp với `Secure`.
4. Fetch/XHR còn tuân **credentials mode**.
5. Browser privacy policies có thể chặn **third-party cookies**.
6. Cookie `Partitioned` nếu có chỉ phù hợp trong partition được phép.
7. Chính sách người dùng, browser extension và giới hạn storage có thể loại cookie.

### 10.1. None thiếu Secure có thể bị từ chối

```http
Set-Cookie: widgetState=x; Path=/; SameSite=None
```

Nhiều browser hiện đại chặn Set-Cookie này khi không có Secure. Không “sửa” bằng cách bỏ `SameSite=None` rồi kỳ vọng third-party usage hoạt động; hãy cấu hình HTTPS và kiểm tra privacy restrictions.

### 10.2. None không là một phương pháp xác thực

`SameSite=None; Secure; HttpOnly` không chứng minh SID chưa bị đánh cắp, không làm server tự kiểm tra quyền, không phòng XSS và **có thể tăng khả năng cookie xuất hiện trong cross-site requests**. Nếu dùng để xác thực qua iframe, cần CSRF protection và quản lý third-party privacy/partition đúng.

## 11. Bảng hành vi Strict/Lax/None theo các loại request

Giả sử:

- User đã có cookie của `https://app.example.com`, mọi cookie đều còn hạn, có Domain/Path/Secure phù hợp, không bị browser privacy policy hoặc partition block.
- Request được tạo từ trang **`https://other.test`**, tức **cross-site** với `https://app.example.com`.
- **None** đã có `Secure` và được browser chấp nhận.
- Bảng mô tả **SameSite gate**, không tự chứng minh request thành công hay response được JS đọc.

| Cross-site request context | `Strict` | `Lax` tường minh | `None` |
|---|---|---|---|
| Top-level navigation bằng **GET** qua link | Không | **Có thể** | **Có thể** |
| Top-level navigation bằng **POST** form | Không | Không theo ngoại lệ Lax thường | **Có thể** |
| `fetch` GET tới app | Không | Không | **Có thể**, với credentials mode phù hợp |
| `fetch` POST tới app | Không | Không | **Có thể**, với credentials mode phù hợp |
| `<img src=...>` GET | Không | Không | **Có thể** |
| `<iframe src=...>` navigation GET | Không | Không | **Có thể** |
| Tải font/script/subresource | Không | Không | **Có thể** |
| Navigation được browser xác định **same-site** | Có thể | Có thể | Có thể |

Hai nhắc nhở quan trọng: **Lax cho top-level cross-site navigation bằng safe method**, không phải mọi GET; và “None có thể” **chưa xét browser chặn third-party cookie**. Khi request đổi method/URL qua redirect, phải đánh giá cả **redirect context** thay vì coi bảng là công thức tuyệt đối cho chuỗi redirect phức tạp.

### 11.1. Chỉ cách phân biệt navigation và resource load

```html
<!-- Trang https://other.test -->
<a href="https://app.example.com/account">
  Mở trang tài khoản (top-level nếu click mặc định)
</a>

<img src="https://app.example.com/pixel" alt="">

<iframe src="https://app.example.com/embedded"></iframe>
```

Dù cả ba có thể dùng GET, chỉ link điều hướng trang trên cùng là **top-level navigation** trong tình huống click mặc định. `target`, sandbox, script navigation và browsing context có thể thay đổi loại điều hướng thực tế; cần kiểm tra trong DevTools.

## 12. Browser tự chọn cookie theo nhiều điều kiện độc lập

Browser không chỉ nhìn SameSite để gắn `Cookie`. Xét cùng lúc:

```mermaid
flowchart TD
    A["Set-Cookie đã được chấp nhận/lưu?"] --> B{"Cookie còn hạn và đúng partition?"}
    B -->|Không| X["Không gửi"]
    B -->|Có| C{"Host-only/Domain match?"}
    C -->|Không| X
    C -->|Có| D{"Path-match?"}
    D -->|Không| X
    D -->|Có| E{"Secure và channel phù hợp?"}
    E -->|Không| X
    E -->|Có| F{"SameSite gate cho context?"}
    F -->|Không| X
    F -->|Có| G{"Credentials/privacy/user policy cho phép?"}
    G -->|Không| X
    G -->|Có| H["Gắn Cookie name=value vào HTTP request"]
    H --> I["Server xác thực SID và kiểm tra quyền"]
```

Sơ đồ thể hiện **lớp điều kiện độc lập** để debug, không mô tả chính xác từng bước thứ tự của mọi browser. Nếu thiếu cookie, phải xác định **điều kiện nào chặn**; không mặc định do SameSite.

### 12.1. Domain và site cùng là “miền” nhưng có vai trò khác

Giả sử response từ `api.example.com` đặt:

```http
Set-Cookie: apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Strict
```

Không có Domain nên cookie là **host-only cho api.example.com**. Trang `app.example.com` cùng site gọi API bằng fetch có `credentials: "include"`; browser **có thể gửi cookie Strict của API** vì request đích khớp host và ngữ cảnh same-site.

Ngược lại, cookie host-only **của app.example.com** không tự gửi tới API chỉ vì two sites giống nhau. **Site matching không nới rộng host matching.**

### 12.2. Path và thời hạn

`Path=/billing` không khớp `/cart`, bất kể SameSite. `Max-Age=0` làm cookie hết hạn ngay, bất kể Strict/Lax/None. `Expires` và backend session TTL là hai loại thời hạn khác nhau; session có thể đã revoke trong khi browser vẫn còn cookie.

## 13. Cross-origin nhưng same-site: frontend gọi API

Xét:

```text
Trang frontend: https://app.example.com
API:            https://api.example.com
```

Hai origin khác nhau, nhưng thông thường cùng **schemeful site `https://example.com`**. API trả sau khi login:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Cookie host-only này thuộc **api.example.com** vì API phát response. Khi frontend gọi:

```javascript
const response = await fetch("https://api.example.com/me", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // Phiên thiếu, hết hạn hoặc không hợp lệ.
} else if (response.ok) {
  const profile = await response.json();
  console.log(profile.displayName);
}
```

Cookie `SameSite=Lax`, thậm chí `Strict`, **có thể được gửi** vì context same-site, nếu browser credentials/URL/policy phù hợp.

### 13.1. Vì sao cần credentials include dù same-site?

`fetch` mặc định thường sử dụng `credentials: "same-origin"`. **Same-site không đồng nghĩa same-origin**: request từ app tới api vẫn cross-origin, nên mặc định không sử dụng cookie cross-origin theo mode này. `credentials: "include"` cho phép browser xem xét credentials đến API, nhưng không bỏ qua cookie scope/expiry/SameSite/Secure/privacy.

### 13.2. CORS vẫn cần cho response được JS đọc

Ví dụ một response API phù hợp:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42"}
```

Không dùng `Access-Control-Allow-Origin: *` để cho script đọc một credentialed response theo CORS thông thường. Nhưng **CORS thành công không chứng minh SID hợp lệ hoặc user có quyền**; backend vẫn xác minh và authorization.

### 13.3. Có thể cùng site mà CORS vẫn thất bại

Nếu API không trả `Access-Control-Allow-Origin` phù hợp, browser có thể chặn frontend script đọc response, mặc dù **request đã đến server và có thể đã mang cookie**. Đừng mô tả vấn đề là “SameSite chặn cookie” khi thực tế lỗi ở CORS response visibility.

### 13.4. Same-site nhưng khác port cũng phải xét CORS

`https://app.example.com` gọi `https://app.example.com:8443` là cross-origin dù same-site. Với Fetch, đừng bỏ CORS chỉ vì hostname giống nhau.

## 14. Cross-site fetch: SameSite và CORS là hai cổng khác nhau

Giả sử mã JavaScript chạy ở `https://partner.other.test` gọi `https://app.example.com/api/me`:

```javascript
const response = await fetch("https://app.example.com/api/me", {
  credentials: "include",
  method: "GET"
});
```

Browser quyết định **gửi request với cookie hay không** theo SameSite, host/path, Secure, credentials và privacy policy. Sau đó **CORS** kiểm soát script có được đọc response theo điều kiện thích hợp hay không.

| Tình huống | Cookie gửi? | Script đọc response? |
|---|---|---|
| Cookie Strict, cross-site fetch | Thường **không** | Phụ thuộc CORS, nhưng không vì Strict mà tự được đọc |
| Cookie Lax, cross-site fetch GET | Thường **không** | Phụ thuộc CORS |
| Cookie None + Secure, policy cho phép | **Có thể**, nếu include và scope đúng | Chỉ nếu CORS cho phép credentialed response |
| Cookie None bị third-party block | Không theo policy | Có thể có response không credential; vẫn xét CORS |

**CORS không thể buộc browser gửi một cookie Lax bị chặn theo SameSite.** Cũng vậy, cookie None đã được gửi **không tự cho phép JS đọc response** nếu CORS bị từ chối.

### 14.1. Preflight OPTIONS không phải phép xác thực cookie

Với cross-origin PATCH chứa custom headers, browser có thể gửi `OPTIONS` preflight:

```http
OPTIONS /profile HTTP/1.1
Host: app.example.com
Origin: https://partner.other.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type

```

Preflight thông thường **không mang credentials**; một response preflight thành công chỉ cho biết điều kiện CORS để tiến hành actual request. Nó **không chứng minh session hợp lệ hay user được quyền PATCH**. Preflight cache theo `Access-Control-Max-Age` là cơ chế khác cookie `Max-Age` và HTTP response cache.

### 14.2. CORS error không luôn có nghĩa POST chưa chạy

Với những request mà browser có thể gửi đến server, origin có thể đã xử lý/commit rồi browser mới chặn JavaScript đọc response vì CORS. Tránh retry POST không idempotent chỉ vì frontend thấy lỗi CORS; cần đối soát operation và `Idempotency-Key` nếu API hỗ trợ.

## 15. Iframe và third-party contexts: None cũng có thể không đủ

Một trang `https://merchant.example` nhúng widget `https://payments.partner.test`:

```html
<iframe src="https://payments.partner.test/widget"></iframe>
```

Từ góc nhìn top-level site `https://merchant.example`, widget là **cross-site**. Cookie `SameSite=Strict`/`Lax` của partner thường không được gửi cho cross-site iframe navigation chỉ vì nó dùng GET. Cookie `SameSite=None; Secure` có thể được xét gửi, **nhưng browser có thể hạn chế third-party cookies**.

### 15.1. Ancestor chain và site for cookies

Nếu một trang cùng origin với app nằm bên trong **cross-site iframe**, request fetch mà trang nhúng tạo ra **không mặc nhiên được xem same-site** chỉ vì request URL cũng là app. Browser còn xét chuỗi ancestor/top-level site khi tính *site for cookies*. Đây là lý do cần test luồng widget ở đúng top-level embedding site chứ không chỉ mở iframe URL trực tiếp trong một tab.

### 15.2. Storage Access API hoặc các chính sách cho nội dung nhúng

Một số browser cung cấp cơ chế như **Storage Access API** để request quyền truy cập cookie trong các ngữ cảnh nhúng theo điều kiện và tương tác người dùng. Khả năng hỗ trợ, UX và restrictions khác nhau; không coi `SameSite=None` hay một lời gọi API là bảo đảm iframe luôn có session.

### 15.3. Không đưa SID qua query để “chữa” SameSite

Sai về bảo mật:

```http
GET /widget?sid=real-secret HTTP/1.1
Host: payments.partner.test

```

SID trong URL có thể lộ qua logs, history, analytics và referrers trong những điều kiện. Hãy dùng flow auth/session phù hợp với cross-site embedding, có giới hạn origin, CSRF và privacy policy.

## 16. Partitioned cookies: top-level site có thể là một phần khóa lưu trữ

Một số browser hỗ trợ **CHIPS/`Partitioned`**:

```http
Set-Cookie: widgetState=opaque-id; Path=/; Secure; SameSite=None; Partitioned
```

Ngoài cookie host/domain/path, user agent có thể lưu cookie theo **partition key** liên quan top-level site. Khi widget từ cùng `payments.partner.test` được nhúng trên hai website khác nhau, cookie có thể **khác nhau theo top-level site**, dù cookie name và URL đích giống nhau.

### 16.1. Partitioned khác SameSite

- `SameSite` nói về **ngữ cảnh request same-site/cross-site** và điều kiện gửi cookie.
- `Partitioned` phân vùng **state/cookie store** theo một khóa ngữ cảnh bổ sung ở client hỗ trợ.
- `Secure` vẫn là yêu cầu quan trọng, và `SameSite=None` thường được dùng cho thực tế cross-site widget, nhưng **không phải mọi trình duyệt hỗ trợ giống nhau**.
- `Domain`/`Path` vẫn phải phù hợp; partition không biến cookie của host A thành cookie của host B.

### 16.2. Không coi Partitioned là đường vòng vượt CORS/authorization

Một cookie partitioned được chọn đúng không tự làm response cross-origin đọc được, không bảo đảm user có quyền và không bỏ qua quy tắc CSRF. Đây là cơ chế cô lập state ở browser, không phải chữ ký xác thực.

## 17. Redirect và SameSite: không chỉ nhìn mỗi URL cuối

Một request có thể trải qua:

```text
https://portal.other.test
  └─ click link → https://login.idp.test/start
                  └─ 302 → https://app.example.com/callback
                             └─ 303 → /account
```

Những bước này có thể bao gồm cross-site navigation và thay đổi method. Cookie Strict/Lax/None được browser xét theo **site context và redirect handling**, không đơn giản “nếu Location cuối cùng trùng app thì tất cả Strict cookies tự gửi”.

### 17.1. Redirect 303 khác 307/308 về method

| Response | Hành vi quan trọng |
|---|---|
| `301`/`302` | Có quy tắc tương thích lịch sử, một số POST được chuyển GET khi follow |
| `303 See Other` | Dùng để điều hướng sang GET lấy kết quả sau POST |
| `307 Temporary Redirect` | Giữ method và body |
| `308 Permanent Redirect` | Giữ method và body, redirect lâu dài |

Một cross-site **POST** top-level navigation được 307/308 giữ POST có thể không thỏa điều kiện Lax; nếu chuyển sang GET bằng 303, việc cookie được gửi vẫn phải xét redirect chain và browser semantics. **Không dùng redirect như một cách cố vượt SameSite**.

### 17.2. HttpOnly và response 3xx

`Set-Cookie` có thể xuất hiện trên response 3xx và được browser xử lý theo cookie policy. Trong redirect kế tiếp, user agent **chọn lại cookie theo URL và context**, không chép nguyên `Cookie` của request trước sang host mới.

### 17.3. HTTPS → HTTP thay đổi site và độ an toàn

Với schemeful site, thay `https` bằng `http` có thể đổi đánh giá same-site và làm cookie `Secure` không được gửi. Không thiết kế auth flow dựa vào HTTP downgrade; HTTPS, certificate validation và HSTS phù hợp là hướng đúng.

## 18. OAuth/OIDC callback: Lax thường hợp GET callback, form_post cần xem lại

Ứng dụng `https://app.example.com` redirect user tới identity provider `https://idp.identity.test`. Sau xác thực, IdP có thể redirect về callback của app.

### 18.1. Authorization Code callback qua top-level GET

Một flow thường dùng URL callback như:

```text
GET https://app.example.com/oauth/callback?code=...&state=...
```

Đây có thể là **cross-site top-level navigation bằng GET**. Một cookie `SameSite=Lax` dùng để liên kết trạng thái login/correlation **có thể được gửi** theo Lax exception nếu các điều kiện khác thỏa. Cookie `Strict` có thể không được gửi ở lần callback cross-site đầu tiên.

Nhưng callback vẫn phải kiểm tra **`state`, PKCE, redirect URI, nonce khi cần, token validation** và các ràng buộc OIDC/OAuth khác. SameSite không thay các kiểm tra này.

### 18.2. Form Post response mode

Một số flow dùng **cross-site top-level POST** về callback:

```http
POST /oauth/callback HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

code=example-code&state=example-state
```

Cookie đặt tường minh `SameSite=Lax` thường **không được gửi** cho cross-site top-level POST này, nên correlation cookie có thể bị thiếu. Thiết kế có thể phải điều chỉnh response mode, cách quản lý state hoặc cookie policy (và CSRF/third-party mitigations) **theo threat model**, không dựa vào ngoại lệ mặc định hai phút.

### 18.3. Login thành công không làm mọi subdomain tự có session

Một cookie host-only của `idp.identity.test` không tự gửi tới `app.example.com`. IdP trả kết quả xác thực theo flow được kiểm chứng; app tạo **session cookie riêng của app host**. Mở `Domain=example.com` để dùng SID IdP ở mọi app **không tự tạo SSO an toàn**.

## 19. SameSite không thay CSRF defense

CSRF là tình huống một trang/nguồn không đáng tin gây request tới ứng dụng mà browser tự đính kèm credentials được lưu, khiến server nhầm đó là ý định của user. SameSite giúp hạn chế **một số** request cross-site, nhưng không giải quyết toàn bộ:

1. **Lax có ngoại lệ top-level GET**, nên GET phải giữ safe.
2. **Cookie thiếu SameSite** có thể chịu nới lỏng mặc định ở một số browser.
3. **Same-site không có nghĩa trustworthy**: sibling subdomain bị chiếm vẫn có thể tạo same-site request.
4. Một số flow cần `SameSite=None` hoặc browser policy khác nhau.
5. Người dùng/client không nhất thiết là browser chuẩn; có thể gửi Cookie tự tạo.
6. **XSS** ở same-origin có thể gọi endpoint và đọc dữ liệu; SameSite không chữa XSS.
7. Token trong Authorization header/các credential khác không tự bị SameSite điều khiển.

### 19.1. Đặt CSRF token theo hợp đồng

Mô hình phổ biến:

- **Synchronizer token pattern**: server tạo token gắn với session và kiểm tra nó ở unsafe requests.
- **Signed double-submit cookie**: token có chữ ký, ràng buộc với session/ngữ cảnh, kiểm tra đúng trên server; tránh chỉ so hai giá trị plaintext dễ bị subdomain/cookie injection ảnh hưởng.
- **Origin/Referer/Fetch Metadata validation** khi phù hợp, lưu ý header có thể vắng/khác ở một số request.
- **User confirmation/reauthentication** cho thao tác nhạy cảm.
- Phòng XSS và authorization server-side độc lập.

### 19.2. Token CSRF và HttpOnly SID có thể cùng tồn tại

Một ứng dụng có thể giữ **SID trong HttpOnly cookie** và cung cấp CSRF token riêng qua HTML/JSON phù hợp để frontend đính kèm trong một header. Không cần bỏ HttpOnly của SID chỉ để script có thể lấy token CSRF.

### 19.3. GET phải safe

Anti-pattern:

```http
GET /payments/42/confirm HTTP/1.1
Host: app.example.com
Cookie: sid=opaque-id

```

Nếu GET này **thực sự xác nhận thanh toán** thì thiết kế sai safe semantics. Cross-site top-level GET có thể mang Lax cookie; browser prefetch/link scanners cũng có thể tạo GET. Dùng method unsafe phù hợp, CSRF/authorization và idempotency policy.


## 20. Sibling subdomain cùng site không đồng nghĩa cùng mức tin cậy

Giả sử hệ thống vận hành các host:

```text
app.example.com      Ứng dụng giao dịch
api.example.com      API
docs.example.com     CMS
preview.example.com  Môi trường do nhà thầu vận hành
```

Chúng có thể thuộc cùng schemeful site `https://example.com` dù **khác origin và khác mức độ tin cậy**. Nếu `preview.example.com` bị chiếm, trang đó có thể tạo **same-site request** tới `app.example.com`.

```html
<!-- Ví dụ mối đe dọa từ một sibling subdomain kém tin cậy -->
<form method="POST" action="https://app.example.com/settings/email">
  <input name="email" value="unwanted@example.invalid">
  <button type="submit">Submit</button>
</form>
```

Nếu người dùng đang đăng nhập app, browser **có thể gửi cookie SameSite=Strict hoặc Lax** vào request này khi site context được phân loại same-site và cookie scope đủ điều kiện. CORS không phải rào chắn cho HTML form submissions hay mọi state-changing requests.

### 20.1. SameSite khác same-origin policy

Script ở preview **không tự được phép đọc response JSON của app** nếu SOP/CORS ngăn cản. Tuy nhiên, server app có thể **đã xử lý POST** dù script bên ngoài không đọc được kết quả. Do đó:

- **SameSite**: ảnh hưởng một phần quyết định *có gửi ambient cookie không*.
- **SOP/CORS**: ảnh hưởng một phần quyết định *script có đọc response không*.
- **CSRF token, Origin validation, authorization**: bảo vệ *thao tác có được thực hiện hay không*.

### 20.2. Domain cookie làm tăng phạm vi lộ SID

```http
Set-Cookie: sid=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Strict
```

Cookie này có thể được gửi tới docs/preview qua request phù hợp, dù Strict; server nhận request có thể đọc `Cookie`. `HttpOnly` chỉ ngăn mã trang đọc cookie API, **không giấu SID khỏi server nhận HTTP request**. Với phiên quan trọng, ưu tiên host-only/`__Host-` và tránh Domain quá rộng.

### 20.3. Cookie tossing/shadowing

Một subdomain ít tin cậy có thể cố đặt Domain cookie trùng tên với SID. Request Cookie có thể chứa duplicate names mà không kèm Domain/Path gốc; parser server chọn sai có thể gây lỗi hoặc tăng nguy cơ fixation. **SameSite không ký hoặc xác minh cookie value.** Dùng session validation, rotation, scope chặt và migration cookie cũ.

## 21. Sec-Fetch-Site, Origin và Referer giúp gì?

Một số browser gửi **Fetch Metadata** trong request:

```http
POST /transfer HTTP/1.1
Host: app.example.com
Origin: https://other.test
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Content-Type: application/x-www-form-urlencoded

amount=100
```

`Sec-Fetch-Site` có thể là:

| Giá trị | Diễn giải khái quát |
|---|---|
| `same-origin` | Request được phân loại cùng origin |
| `same-site` | Cùng site nhưng không nhất thiết cùng origin |
| `cross-site` | Khác site |
| `none` | Một số request không có một website initiator cụ thể |

**`Sec-Fetch-Site: same-site` không phải `SameSite=Lax`.** Trường thứ nhất là request metadata; cái thứ hai là thuộc tính trên response Set-Cookie dùng khi browser lựa chọn cookie.

### 21.1. Origin khác site

`Origin` chứa origin (scheme + host + port), không phải registrable domain và không phản ánh mọi chi tiết site for cookies. `Referer` có thể bị rút gọn hoặc vắng theo `Referrer-Policy`. Không kỳ vọng mọi GET/navigation đều có Origin header.

### 21.2. Sử dụng như defense in depth

Một server có thể kết hợp Fetch Metadata, Origin/Referer checks, CSRF token và session validation để hạn chế unsafe requests. Nhưng:

1. Headers có thể vắng mặt hoặc khác nhau theo browser/client.
2. Client tự viết có thể tự gửi các header thông thường, nên chúng **không phải authentication**.
3. `same-site` có thể là sibling subdomain không đáng tin.
4. CORS preflight không chứng minh user được phép thao tác.
5. Policy cần có ngoại lệ rõ và được kiểm chứng cho SSO, callback/webhook hợp lệ.

Với giao dịch nhạy cảm, **kiểm soát exact allowed origins** có thể cần thiết ngay cả khi các origins nằm cùng một site.

## 22. Chọn SameSite cho từng loại cookie và flow

| Tình huống | Giá trị cân nhắc | Hệ quả cần kiểm thử |
|---|---|---|
| Web app session thông thường | `Lax` tường minh | Inbound top-level GET hoạt động, vẫn phải chống CSRF |
| Session đặc biệt nhạy cảm | `Strict` | Cross-site navigation đầu có thể thiếu SID |
| Cross-site embedded widget | `None; Secure`, có thể `Partitioned` | Third-party blocking/permission vẫn có thể ngăn |
| SPA app gọi API sibling subdomain | `Lax`/`Strict` có thể đủ nếu same-site | Cần credentials include và CORS cross-origin |
| OAuth/OIDC GET callback | Có thể dùng `Lax` cho correlation | Phải kiểm tra state, PKCE và token |
| OAuth/OIDC form_post callback | Xem xét flow-specific design | Explicit Lax thường không theo cross-site POST |
| Locale preference | `Lax` hoặc `Strict` | Không phải credential, xét nhu cầu chia sẻ |
| BFF giữ SID cùng app host | Host-only + `Lax`/`Strict` | BFF vẫn cần CSRF/XSS/authz/caching |

### 22.1. Không hạ toàn bộ session cookies xuống None vì một callback

Nếu một cross-site POST callback không nhận Lax cookie, chuyển **mọi SID sang None** có thể tăng ambient credentials trong cross-site requests và vẫn không giải quyết third-party blocking. Cần xét response mode, state validation, server correlation, OAuth/OIDC threat model và kiểm thử thực tế.

### 22.2. BFF giảm cross-origin session cookies

Backend for Frontend ở `app.example.com` có thể giữ HttpOnly host-only SID và nhận các request same-origin từ browser, sau đó gọi API nội bộ server-to-server. BFF vẫn phải chống CSRF, kiểm tra quyền, bảo vệ token và cache; đây là lựa chọn kiến trúc, không phải quy định bắt buộc của HTTP.

## 23. Browser DevTools: kiểm tra site context và cookie được gửi

Nên dùng **lab với dữ liệu giả**, không dùng SID thật trong ảnh/bug report. UI thay đổi theo browser nhưng thường có Network và Application/Storage → Cookies.

1. Mở trang tại **origin khởi tạo**, ghi nhận **top-level site** và iframe ancestors nếu có.
2. Xem request URL đích: scheme, hostname, port, path và method.
3. Phân loại same-origin/same-site dựa trên scheme + PSL registrable domain.
4. Ghi request initiator, navigation/subresource/fetch, redirect chain.
5. Xem response `Set-Cookie` tạo cookie và có `SameSite` tường minh không.
6. Kiểm tra cookie jar: Domain/host-only, Path, Secure, HttpOnly, expiry và partition.
7. Trong Network request thực, kiểm tra có `Cookie` không (chỉ theo **tên** với credential thật).
8. Nếu bị chặn, xem blocked reason: SameSite, third-party cookie policy, credentials mode, scope hoặc expiry.
9. Nếu có Cookie mà `401`, kiểm tra SID validation; nếu `403`, kiểm tra quyền.
10. Nếu CORS error, tách **request đã được gửi** và **script có được đọc response**.
11. Với redirect, xem từng hop/method và Cookie trên **mỗi** request.
12. Chỉ chia sẻ metadata được redact, không gửi session values.

### 23.1. So sánh hai thử nghiệm

**A — same-site cross-origin:** `https://app.example.com` gọi `https://api.example.com` bằng fetch có credentials include. Cookie Strict/Lax **của API** có thể được gửi; CORS cần cho response script đọc.

**B — cross-site fetch:** `https://other.test` gọi `https://api.example.com`. Cookie Lax/Strict thường không đi theo; None có thể nếu policy cho phép. CORS vẫn độc lập.

### 23.2. document.cookie không phải bằng chứng SameSite

Session cookie HttpOnly không xuất hiện trong `document.cookie` dù browser có thể gửi nó. Browser Fetch cũng lọc `Set-Cookie` khỏi `Response.headers`, nên `response.headers.get("Set-Cookie")` thường là `null`. Hai điều này khác việc SameSite chặn cookie.

## 24. Thực hành cURL: quan sát headers, không giả lập browser SameSite

Các URL ví dụ không được khẳng định tồn tại; chỉ thử trên lab được cấp quyền.

### 24.1. Xem response header

```bash
curl -i 'https://app.example.com/login'
```

Đọc `Set-Cookie`, `SameSite`, `Secure`, `Domain`, `Path`, status và `Location`. GET login không bắt buộc đặt cookie.

### 24.2. Ghi cookie jar bằng tài khoản demo

```bash
curl -i \
  --cookie-jar cookies-samesite-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường chọn POST. **Không nhập password thật trên command line** vì shell history/process list; không chia sẻ jar chứa SID.

### 24.3. Gửi cookie jar và cập nhật state

```bash
curl -i \
  --cookie cookies-samesite-lab.txt \
  --cookie-jar cookies-samesite-lab.txt \
  'https://app.example.com/account'
```

### 24.4. Origin header trong cURL không tạo browser context

```bash
curl -i \
  -H 'Origin: https://other.test' \
  'https://api.example.com/public'
```

Lệnh này giúp quan sát **server CORS headers**, nhưng không tạo top-level site/iframe/Fetch credentials context. cURL không thực thi browser SameSite gate, CORS, default-Lax, third-party blocking hoặc partitioned-cookie rules giống một browser cụ thể. **cURL gửi Cookie được không chứng minh browser sẽ gửi cookie trong cross-site iframe/fetch.**

Không chia sẻ `curl -v` logs thô: chúng có thể chứa `Cookie`, `Set-Cookie` và `Authorization`. Trên Windows PowerShell 5.1, dùng `curl.exe` nếu `curl` là alias; dấu `\` nối dòng là cú pháp shell Unix.

## 25. Java 11+ HttpClient với CookieManager: khác browser

`java.net.http.HttpClient` có thể dùng `CookieManager` để xử lý cookie theo URI. Nó **không tự có top-level site, ancestor iframe chain, SameSite default-Lax hoặc browser CORS/third-party policies**.

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SameSiteCookieHttpClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Endpoint giả định, không cam kết example.com phục vụ login.
        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"username\":\"student\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        System.out.println("Login status: " + loginResponse.statusCode());
        // Không log Set-Cookie hoặc SID thật.

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .GET().build();

        HttpResponse<String> result = client.send(
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        System.out.println("Account status: " + result.statusCode());
    }
}
```

`Redirect.NEVER` giúp quan sát 303 riêng. CookieManager dùng lại cookie jar nhưng **không chứng minh cookie Strict/Lax sẽ hoạt động giống Chrome/Firefox/Safari trong cross-site context**. `IOException` có thể xảy ra trước khi có HTTP status. Không bỏ TLS certificate validation chỉ để chạy demo.

## 26. Jakarta Servlet: phát SameSite từ server

Ví dụ Jakarta Servlet 6.0+ hỗ trợ `Cookie.setAttribute`:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public final class SameSiteSessionCookies {
    private SameSiteSessionCookies() {}

    public static void write(HttpServletResponse response, String sid) {
        // SID do session manager sinh và xác minh, không do client chọn.
        Cookie cookie = new Cookie("__Host-sid", sid);
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setAttribute("SameSite", "Lax");
        // Không setDomain: host-only theo __Host-.
        response.addCookie(cookie);
    }

    public static void clear(HttpServletResponse response) {
        Cookie cookie = new Cookie("__Host-sid", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setAttribute("SameSite", "Lax");
        cookie.setMaxAge(0);
        response.addCookie(cookie);
    }
}
```

Khi browser nhận trên HTTPS hợp lệ, response về mặt ngữ nghĩa:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Nếu dùng `HttpSession`/`JSESSIONID` do container quản lý, cấu hình flags/scope ở framework/container; không đặt cookie trùng tên gây xung đột. Logout cần **revoke session phía server** và xóa cookie đúng scope; `SameSite=Lax` không thay CSRF token hoặc authorization.

## 27. Cache, content negotiation và SameSite là ba cơ chế khác nhau

Ví dụ server docs chọn tiếng Việt từ một cookie locale đã được browser gửi:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Trợ giúp tiếng Việt</body></html>
```

- **SameSite**: có thể ảnh hưởng việc browser đính kèm `locale`.
- **Content negotiation**: server chọn representation theo Accept-Language/cookie/URI theo contract.
- **Cache-Control**: quy định freshness và các hạn chế cache.
- **Vary**: báo những request headers dùng chọn representation.
- **Authorization**: server kiểm tra quyền, hoàn toàn không được thay bằng cookie preference.

### 27.1. Cookie Max-Age khác HTTP Cache-Control max-age

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=120
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax

```

`Cache-Control: max-age=120` liên quan độ tươi response khoảng hai phút; `Set-Cookie: Max-Age=2592000` liên quan tuổi cookie khoảng 30 ngày. Không điều khiển nhau.

### 27.2. Set-Cookie không tự cấm mọi cache

Cookie trong request hoặc Set-Cookie trong response **không mặc nhiên làm mọi shared cache không thể lưu response**. Dữ liệu cá nhân cần cache policy/key rõ ràng (ví dụ `private`/`no-store` tùy yêu cầu) và server authorization; `Vary: Cookie` có thể gây rất nhiều cache variants.


## 28. HTTP versions, redirect và transport errors không thay nghĩa SameSite

`SameSite` là quy tắc **cookie selection của user agent**, không phải cơ chế chỉ có trong HTTP/1.1. Các phiên bản HTTP khác cách đóng khung và truyền thông điệp nhưng cùng sử dụng ngữ nghĩa `Set-Cookie` response và `Cookie` request.

| Phiên bản | Biểu diễn request/response | Ý nghĩa đối với SameSite |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; có thể persistent TCP | Browser áp dụng SameSite theo request context |
| **HTTP/2** | Pseudo-headers, HEADERS/DATA frames trên multiplexed streams | Vẫn chọn cookie theo URL/site context |
| **HTTP/3** | HEADERS/DATA trên QUIC streams | Không tự biến QUIC connection thành user session |
| **HTTP/2 cleartext (h2c) ở một số môi trường** | HTTP/2 không có TLS | Không đủ điều kiện cho Secure cookie chỉ vì version 2 |

Một request HTTP/2 có thể được diễn giải:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /me
cookie = __Host-apiSid=opaque-id
```

Sự hiện diện của `cookie` không chứng minh request same-site, cũng không chứng minh cookie đó được user agent chuẩn gửi; client có thể tự tạo header. Với HTTP/2, Cookie có thể được biểu diễn qua nhiều field để tối ưu nén theo quy tắc chuyển giao thức, nhưng **không được gộp nhiều response `Set-Cookie` bằng dấu phẩy**.

### 28.1. QUIC/TCP connection không phải session identity

Hai requests cùng socket/QUIC connection không mặc nhiên cùng người dùng; proxy và connection pools có thể multiplex/reuse. Backend phải xác thực credential và kiểm tra quyền trên từng protected request. **SameSite không gắn session với socket**.

### 28.2. HTTP status khác lỗi network

| Kết quả | Có HTTP status? | Diễn giải |
|---|---|---|
| `200 OK` | Có | Endpoint xử lý thành công theo hợp đồng, không chứng minh SID được đọc bởi JS |
| `401 Unauthorized` | Có | Thiếu/sai/hết hiệu lực credential hoặc cần login |
| `403 Forbidden` | Có | Thiếu quyền với resource/operation |
| `400 Bad Request` | Có | Cú pháp/request contract lỗi |
| `431 Request Header Fields Too Large` | Có | Header quá lớn, có thể gồm Cookie |
| `502 Bad Gateway` | Có | Gateway/upstream failure |
| `504 Gateway Timeout` | Có | Gateway timeout; origin có thể đã commit |
| CORS error trên browser JS | Có thể server đã trả response | Script không được phép đọc hoặc request lỗi; xem Network |
| DNS failure/TLS certificate error | Có thể chưa có response | Không tự có status HTTP |
| TCP reset/QUIC transport error | Có thể chưa có response | Không thể suy từ lỗi transport rằng cookie đã bị SameSite chặn |

Nếu browser không gửi cookie, hãy xác định đúng **nguyên nhân browser policy**; nếu server trả `401` dù có cookie, kiểm tra **session validation**; nếu `403`, kiểm tra **authorization**. Không xử lý tất cả bằng `SameSite=None`.

### 28.3. POST timeout và retry không được bảo vệ bởi SameSite

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as App Server
    participant D as Database
    B->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Thành công
    S--xB: Response bị mất
    Note over B: Không rõ order đã commit hay chưa
    B->>S: Retry POST với cùng Cookie sid
    S->>D: Có thể tạo Order O-102
```

`SameSite` chỉ giới hạn một số ngữ cảnh gửi cookie, **không cung cấp idempotency**. Nếu API có `Idempotency-Key`, client/server phải dùng theo contract, lưu/đối soát operation và áp dụng unique constraints phù hợp. Không retry POST có side effects một cách mù quáng sau timeout hoặc CORS error.

## 29. Ba ca phân tích end-to-end

### 29.1. Ca A — SPA gọi API ở cùng site, nhưng khác origin

```text
Top-level page: https://app.example.com
Fetch target:    https://api.example.com/me
API cookie:      __Host-apiSid=...; Secure; HttpOnly; SameSite=Lax
```

**Dự đoán:**

1. Site của cả hai URL thường là `https://example.com`, nên **same-site**.
2. Hostnames khác nhau, nên **cross-origin**.
3. Cookie API là host-only cho `api.example.com`; request tới chính API có thể khớp host.
4. `SameSite=Lax` không chặn một request được phân loại same-site.
5. `fetch` cross-origin cần `credentials: "include"` để browser xem xét cookie.
6. Frontend muốn đọc response cần API trả CORS headers phù hợp; không dùng wildcard cùng credentialed response.
7. Server có thể trả `401` nếu SID không còn hợp lệ dù cookie được gửi.

**Kết luận:** đổi `SameSite=Lax` thành None **không phải cách chữa mặc định** cho lỗi CORS hoặc thiếu credentials mode.

### 29.2. Ca B — Một external link GET so với iframe GET

```text
Nguồn: https://news.other.test
Đích:  https://app.example.com/account
Cookie: sid=...; Secure; HttpOnly; SameSite=Lax
```

Người dùng **click link để điều hướng top-level GET**: cookie Lax **có thể được gửi** vì ngoại lệ cross-site top-level navigation với safe method.

Nếu trang news thay vì vậy nhúng **iframe** tới cùng URL `/account` hoặc tải `img`/fetch GET: cookie Lax **thường không được gửi** vì không phải top-level navigation. Cả hai dùng GET nhưng khác context. Server vẫn phải có kiểm soát frame embedding, authorization và CSRF phù hợp.

### 29.3. Ca C — OIDC callback qua POST không nhận correlation cookie

```text
App: https://app.example.com
IdP: https://idp.identity.test
Response mode: form_post
Correlation cookie: oauth_state=...; Secure; HttpOnly; SameSite=Lax
```

Top-level cross-site POST về app thường **không được explicit Lax cookie gửi theo**. Backend không thấy cookie rồi báo login flow invalid. Cần kiểm tra:

1. Callback thực sự là **POST**, không phải GET sau 303.
2. Cookie đã được chấp nhận/lưu, đúng host/Path và chưa hết hạn.
3. SameSite có tường minh Lax hay bị bỏ trống; không dựa vào ngoại lệ mặc định ngắn hạn.
4. Redirect chain và browser site context.
5. State/PKCE/nonce/correlation contract của auth flow.
6. Có thể đổi response mode sang GET callback đúng chuẩn ứng dụng, hoặc xây correlation/credential policy riêng theo threat model.
7. Không bật None cho mọi session cookie một cách thiếu đánh giá CSRF và browser privacy policy.

**Kết luận:** callback failure không đồng nghĩa cookie bị browser “mất”; nó có thể **vẫn lưu nhưng không được chọn cho request đó**.

### 29.4. Ca D — Same-site sibling subdomain gây unsafe request

```text
Trang nguồn: https://preview.example.com
Đích POST:  https://app.example.com/change-email
Cookie:     __Host-sid=...; Secure; HttpOnly; SameSite=Strict
```

Dù hai URL khác origin, chúng có thể **same-site**. Strict không tự ngăn browser đính kèm cookie trong request này nếu các điều kiện khác thỏa. Backend phải xác minh CSRF token, Origin allowlist/resource authorization và tránh tin `same-site` như quyền thực hiện thao tác.

## 30. Bảng chẩn đoán sự cố SameSite và origin

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra/sửa |
|---|---|---|
| Cookie Strict thiếu ở lần click link từ site ngoài | Strict chặn cross-site top-level navigation | Kiểm tra UX/flow, cân nhắc Lax theo threat model |
| Cookie Lax có ở inbound GET link, không có ở iframe | Top-level navigation khác nested iframe | Đọc context/initiator, không bỏ Lax tùy tiện |
| Cookie Lax không có trong cross-site fetch GET | Fetch không phải top-level navigation | Đúng SameSite behavior, xem kiến trúc API |
| Cookie None không được lưu | Thiếu Secure hoặc nguồn không hợp lệ | HTTPS, Secure, blocked reason |
| None + Secure vẫn không gửi trong third-party iframe | Browser privacy/partition restriction | Test browser thật, Storage Access/partition flow |
| Cookie thiếu SameSite đôi khi đi theo POST mới tạo | Lax-allowing-unsafe compatibility ở một số UA | Khai báo explicit SameSite, không dựa ngoại lệ |
| Callback OAuth GET có SID Lax, POST không có | Method/response mode khác | Thiết kế correlation/state/PKCE phù hợp |
| SPA app gọi API sibling mà cookie thiếu | Fetch default credentials same-origin hoặc sai host scope | `credentials: "include"`, API-owned cookie |
| SPA có Cookie nhưng vẫn CORS error | ACAO/ACAC/Vary/Origin sai | CORS explicit origin, kiểm tra response visibility |
| API trả `401` dù Cookie có | SID hết hạn/revoked/sai | Session store/token validation |
| API trả `403` dù SameSite hợp lệ | Không đủ quyền | Authorization/tenant/resource |
| SameSite Strict vẫn gửi từ preview subdomain | Request được phân loại same-site | Origin/CSRF protections, subdomain trust |
| Cookie Domain=example.com đi tới docs | Domain cookie scope rộng | Host-only/`__Host-` khi phù hợp |
| HTTPS và HTTP cùng hostname nhưng cookie khác | Schemeful site và Secure check | Không downgrade, dùng HTTPS |
| Khác port nhưng cookie vẫn đi | Cookie không tách theo port | Không dùng port làm security boundary |
| `Sec-Fetch-Site` là same-site nhưng origin khác | Hai subdomains khác origin | SOP/CORS vẫn áp dụng |
| Script đọc không được Set-Cookie | Browser Fetch lọc response header | DevTools Network/Storage |
| `document.cookie` không có SID | Cookie HttpOnly | Xem request Cookie, không bỏ HttpOnly |
| cURL gửi được Lax cookie cross-site | cURL không mô phỏng browser SameSite | Test browser top-level context thật |
| Java CookieManager khác Chrome | Library không có browser site-for-cookies đầy đủ | Không suy Java behavior sang browser |
| CDN trả account của user khác | Cache policy/key hoặc authz sai | `private`/`no-store`, kiểm soát CDN |
| 431 sau nhiều login flows | Cookie header quá lớn | Giảm số lượng/size/scope cookie |
| 502/504 sau POST | Gateway/upstream lỗi, có thể đã commit | Đối soát, idempotency |
| Redirect chain gửi/mất cookie khó hiểu | Method, scheme, redirect taint/site context | Kiểm tra từng Network hop, cookie policy |
| Session cookie mất sau browser restart | Browser lifecycle/storage behavior | Không trộn cookie lifetime với backend TTL |
| Chọn None để “fix” mọi lỗi rồi vẫn không có cookie | Privacy blocking, scope, credentials, CORS | Phân loại từng lớp trước khi đổi policy |

### 30.1. Checklist điều tra 15 bước

1. Xác định **origin của trang đang chạy** và **URL đích** (scheme, host, port, path).
2. Tính **site theo scheme + registrable domain/PSL**, lưu ý localhost/IP/sandbox.
3. Ghi **top-level site và iframe ancestor context** nếu có.
4. Xác định request là **top-level navigation, iframe, subresource, fetch hay form**.
5. Xem HTTP **method** thật và redirect chain; POST có bị đổi GET/giữ POST không?
6. Đọc response `Set-Cookie` gốc: Strict/Lax/None hay thiếu SameSite?
7. Kiểm tra cookie jar: host-only/Domain, Path, Secure, HttpOnly, Max-Age/Expires, partition.
8. Kiểm tra browser đã chấp nhận cookie và có blocked reason không.
9. Dùng Network request **Cookie** và thông tin bị chặn để biết nó có được gửi không.
10. Với cross-origin Fetch/XHR, kiểm tra `credentials` mode/`withCredentials` và CORS.
11. Nếu iframe/third-party, kiểm tra browser privacy/partition/Storage Access policies.
12. Với unsafe requests, kiểm tra CSRF token, Origin/Referer và Fetch Metadata policy.
13. Nếu request mang cookie mà server `401/403`, điều tra authn/authz thay vì SameSite.
14. Nếu frontend bị CORS error/timeout sau POST, đối soát operation trước retry.
15. Khi ghi ticket, chỉ giữ metadata, status, request ID và dữ liệu đã redact; **không đưa SID thật**.

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Origin gồm những thành phần nào?

*Đáp án:* Scheme, hostname và port hiệu lực. Khác một thành phần thì thường khác origin.

**Câu 2.** Schemeful site chủ yếu gồm những gì?

*Đáp án:* Scheme và registrable domain xác định theo quy tắc áp dụng/PSL; có fallback cho các trường hợp đặc biệt.

**Câu 3.** `https://app.example.com` và `https://api.example.com` same-origin không?

*Đáp án:* Không, vì hostname khác.

**Câu 4.** Hai URL ở câu 3 có thể same-site không?

*Đáp án:* Có, chúng có cùng scheme HTTPS và registrable domain example.com trong mô hình thông thường.

**Câu 5.** `https://app.example.com` và `http://app.example.com` same-site theo schemeful model không?

*Đáp án:* Không, vì khác scheme.

**Câu 6.** `https://app.example.com:443` và `https://app.example.com:8443` same-origin không?

*Đáp án:* Không, vì khác port hiệu lực.

**Câu 7.** Hai URL ở câu 6 same-site không?

*Đáp án:* Có thể có vì site không dùng port làm thành phần như origin.

**Câu 8.** Vì sao không luôn lấy hai nhãn cuối hostname để tính site?

*Đáp án:* Một số public suffix nhiều nhãn như co.uk; phải xét PSL/registrable domain.

**Câu 9.** SameSite là attribute của request Cookie hay response Set-Cookie?

*Đáp án:* Là thuộc tính response Set-Cookie; request Cookie chỉ mang cặp name=value.

**Câu 10.** `SameSite=Strict` có được gửi trong mọi cross-origin request không?

*Đáp án:* Không; nếu request cross-origin nhưng **same-site** và các điều kiện khác thỏa thì Strict có thể được gửi.

**Câu 11.** Strict có đi cùng một top-level GET được click từ website cross-site không?

*Đáp án:* Thông thường không ở request cross-site đầu tiên.

**Câu 12.** Lax có thể theo một top-level cross-site GET navigation không?

*Đáp án:* Có, đây là ngoại lệ quan trọng của Lax với top-level navigation dùng safe method.

**Câu 13.** Lax có tự theo mọi cross-site GET `fetch` hoặc image không?

*Đáp án:* Không, vì chúng không phải top-level navigation.

**Câu 14.** Explicit Lax có tự theo cross-site top-level POST không?

*Đáp án:* Không theo ngoại lệ Lax thông thường; POST là unsafe method.

**Câu 15.** Thiếu SameSite có luôn giống explicit Lax không?

*Đáp án:* Không tuyệt đối. Một số browser có nới lỏng mặc định cho cookie mới trong thời gian ngắn; không dựa vào nó.

**Câu 16.** Ngoại lệ nới lỏng với cookie mới được mô tả khoảng bao lâu ở một số browser?

*Đáp án:* Thường khoảng hai phút, không phải cam kết chung và không áp dụng mặc định cho explicit Lax.

**Câu 17.** `SameSite=None` có bảo đảm cookie luôn đi trong iframe không?

*Đáp án:* Không. Còn Secure, Domain/Path, expiry, credentials, third-party blocking và partitioning.

**Câu 18.** Browser hiện đại thường yêu cầu gì với `SameSite=None`?

*Đáp án:* Thuộc tính Secure và nguồn/kết nối an toàn phù hợp.

**Câu 19.** Cross-origin Fetch từ app sang sibling API có nhất thiết cross-site không?

*Đáp án:* Không. Hai HTTPS subdomains cùng registrable domain có thể same-site.

**Câu 20.** Với API khác origin nhưng same-site, Fetch mặc định `same-origin` có tự dùng credentials API không?

*Đáp án:* Không; thường cần `credentials: "include"` nếu muốn browser xét cookie cross-origin.

**Câu 21.** `credentials: "include"` có vượt SameSite=Lax của một cross-site fetch GET không?

*Đáp án:* Không. Mode này không bỏ qua SameSite gate.

**Câu 22.** CORS thành công có chứng minh cookie đã gửi hay SID hợp lệ không?

*Đáp án:* Không. CORS response visibility, cookie selection và server authorization là các lớp khác nhau.

**Câu 23.** CORS preflight OPTIONS `204` có xác thực user không?

*Đáp án:* Không. Nó nói về permission để thực hiện actual cross-origin request theo Fetch/CORS.

**Câu 24.** SameSite=Strict có ngăn mọi CSRF từ sibling subdomain không?

*Đáp án:* Không. Sibling host có thể same-site dù khác origin và kém tin cậy.

**Câu 25.** Cookie host-only của app tự được gửi tới sibling API vì same-site không?

*Đáp án:* Không. Host-only chỉ khớp chính host phát cookie.

**Câu 26.** `Domain=example.com` có nghĩa request từ `other.test` không bao giờ gửi cookie đó tới app không?

*Đáp án:* Không. Domain kiểm tra request **host đích**; SameSite kiểm tra context. Với top-level GET, Lax có thể vẫn gửi cookie đến app.

**Câu 27.** `Sec-Fetch-Site: same-site` và `SameSite=Lax` có phải một không?

*Đáp án:* Không. Một cái là request metadata; cái kia là cookie attribute.

**Câu 28.** `Origin` chứa registrable domain hay origin đầy đủ?

*Đáp án:* Origin đầy đủ theo scheme, host và port hiệu lực; không phải phép tính site.

**Câu 29.** OAuth/OIDC callback top-level GET cross-site có thể nhận Lax correlation cookie không?

*Đáp án:* Có thể; nhưng vẫn phải xác minh state, PKCE và các điều kiện flow.

**Câu 30.** Callback cross-site form_post có tự nhận explicit Lax cookie không?

*Đáp án:* Thông thường không; cần thiết kế correlation/response mode thích hợp.

**Câu 31.** Một response Set-Cookie có HttpOnly có làm JavaScript đọc được Set-Cookie header qua Fetch không?

*Đáp án:* Không; browser lọc response Set-Cookie khỏi script bất kể flag HttpOnly.

**Câu 32.** Partitioned cookie có thay thế SameSite/Domain/Path không?

*Đáp án:* Không. Nó có thêm partition key; các rule còn lại vẫn áp dụng.

**Câu 33.** Java CookieManager gửi cookie có chứng minh browser sẽ gửi trong cross-site iframe không?

*Đáp án:* Không. Java client không mô phỏng đầy đủ browser site context và privacy policies.

**Câu 34.** Cookie SameSite có tự ngăn một POST bị retry gây hai đơn sau timeout không?

*Đáp án:* Không. Cần idempotency key/operation correlation và kiểm soát server.

**Câu 35.** Nếu có Cookie mà response là `403`, có phải SameSite lỗi không?

*Đáp án:* Không mặc định. 403 thường liên quan authorization/resource policy, cần kiểm tra quyền.

## 32. Ghi nhớ để áp dụng

**Origin = scheme + hostname + port**; **schemeful site** của URL web thông thường dựa trên **scheme + registrable domain/PSL**. Vì vậy hai HTTPS subdomains có thể **same-site nhưng cross-origin**; khác port có thể cross-origin nhưng same-site; đổi HTTPS sang HTTP làm khác site trong mô hình schemeful. Quyết định SameSite còn xét **site for cookies, top-level/iframe ancestor context và redirect chain**, không chỉ so sánh hai hostnames.

**`SameSite=Strict`** thường chỉ gửi trong same-site contexts; **`Lax`** cho thêm một số cross-site **top-level navigations bằng safe method**, đặc biệt GET; **`None; Secure`** có thể hỗ trợ cross-site contexts nhưng vẫn chịu privacy/third-party/partition restrictions. Cookie **thiếu SameSite** có thể chịu Lax-by-default và ngoại lệ nới lỏng ngắn hạn ở một số browsers — **đừng dựa vào đó để thiết kế auth flow**.

**SameSite không phải same-origin policy, CORS, CSRF token hay authorization**. Một sibling subdomain có thể same-site nhưng kém tin cậy; Lax có ngoại lệ inbound GET; XSS ở origin vẫn nguy hiểm. Đối với session, phối hợp `Secure`, `HttpOnly`, host-only/`__Host-`, session validation, CSRF/Origin checks, logout/rotation/revocation và quyền theo resource. Với SPA gọi API sibling, xác định đúng **host nào sở hữu cookie**, Fetch credentials mode và CORS response visibility.

Khi debug, đi theo **top-level site + initiator → request URL/origin/site → method/navigation type → redirect chain → Set-Cookie attributes → cookie jar/blocked reason → request Cookie → server authn/authz → status/body/cache**. HTTP/1.1/2/3 khác cách truyền, **không thay thuật toán SameSite**; lỗi DNS/TLS/QUIC và CORS/timeout cần được phân biệt với HTTP status và operation outcome.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): nền tảng cookie, Set-Cookie/Cookie, Domain/Path, Secure/HttpOnly và lưu trữ.
- [HTTPbis — draft-ietf-httpbis-rfc6265bis](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): mô hình SameSite, cookie site context, Lax/Strict/None và hiện đại hóa cookie semantics; kiểm tra phiên bản draft/RFC hiện hành khi triển khai.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): SameSite, default-Lax, Secure, Partitioned và cookie prefixes.
- [MDN — Same-site and same-origin](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy#origin_definition): định nghĩa origin và các khái niệm liên quan; đối chiếu với tài liệu site.
- [MDN — Third-party cookies](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies): hành vi của cookie trong các ngữ cảnh third-party.
- [Public Suffix List](https://publicsuffix.org/): dữ liệu về public suffix phục vụ xác định registrable domain.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, Fetch Metadata và request/response handling.
- [HTML Standard](https://html.spec.whatwg.org/): browsing contexts, navigation và ngữ cảnh site của document/iframe.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, safe semantics, status và redirect behavior.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache-control, Vary và shared cache.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF token, Origin/Referer, SameSite và Fetch Metadata.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): quản lý phiên, session cookie, rotation/revocation.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): XSS và lý do SameSite không thay phòng XSS.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): phương thức truyền HTTP cùng ngữ nghĩa cookies.
