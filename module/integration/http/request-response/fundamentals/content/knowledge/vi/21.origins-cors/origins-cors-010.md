# Yêu cầu có thông tin xác thực và Access-Control-Allow-Credentials

Một trang `https://app.example.test` muốn gọi API `https://api.example.test/account/me` bằng cookie phiên đăng nhập. Developer viết:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
console.log(await response.json());
```

Server vẫn trả JSON bình thường, nhưng browser báo lỗi CORS nếu response ghi:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

**Vì sao?** Với Fetch có **credentials mode `include`**, ACAO **không được là wildcard `*`**. Server phải cấp CORS permission cho **origin cụ thể**, đồng thời trả **`Access-Control-Allow-Credentials: true`** khi muốn cho JavaScript đọc credentialed response. CORS hợp lệ **không thay** xác thực, phân quyền và chính sách cookie.

Bài học thuộc chương **Nguồn gốc và CORS** trong mô-đun **HTTP request–response fundamentals**. Chúng ta sẽ đọc trọn hành trình từ URL, method, request headers, body, preflight, status và response headers đến cookie policies, cache, redirect, HTTP/2/3, gateway và lỗi truyền tải.

> **Điểm trọng tâm:** `credentials: 'include'` là yêu cầu từ phía browser về **credentials mode**. `Access-Control-Allow-Credentials: true` (**ACAC**) là response header cho browser biết **server cho phép chia sẻ credentialed CORS response**, khi ACAO và những điều kiện khác phù hợp. Chúng **không chứng minh user đã đăng nhập**, cũng không cấp quyền truy cập tài nguyên.

## 1. Bốn câu hỏi không được gộp thành một

Đối với một request có thông tin xác thực, luôn tách rõ:

| Câu hỏi | Cơ chế trả lời | Ai thực thi? |
|---|---|---|
| Browser **có gửi cookie/thông tin xác thực** đến API không? | Fetch credentials mode, cookie attributes, browser policies | Browser |
| Browser **có cho JavaScript đọc response cross-origin** không? | ACAO, ACAC và CORS check | Browser |
| Credential đó **có hợp lệ** không? | Session/token verification, authentication | Server |
| Người gọi **được phép thao tác tài nguyên** không? | Authorization, CSRF protection, validation, business rules | Server |

**ACAC chỉ liên quan câu hỏi thứ hai**. Nó không làm một cookie hết hạn trở nên hợp lệ, không cấp role admin, không bảo đảm browser đã gửi cookie, và không có tác dụng với một server-side HTTP client như Java `HttpClient` theo cách CORS browser áp dụng.

### Sơ đồ luồng rút gọn

```mermaid
flowchart TD
    A["Frontend gọi Fetch tới API"] --> B{"Cùng origin?"}
    B -->|"Có"| C["Credentials mode và auth/cookie policy same-origin"]
    B -->|"Không"| D["Cross-origin: áp dụng mode/CORS và cookie policy"]
    D --> E{"Request cần preflight?"}
    E -->|"Có"| F["OPTIONS không kèm credentials thông thường"]
    F --> G["Server cho phép Origin/Method/Headers; ACAC nếu cần"]
    G --> H["Nếu preflight đạt: request chính"]
    E -->|"Không"| H
    H --> I["Server kiểm tra auth, quyền, CSRF, validation"]
    I --> J["Actual response với ACAO/ACAC phù hợp"]
    J --> K{"Browser CORS check đạt?"}
    K -->|"Có"| L["JS được đọc Response"]
    K -->|"Không"| M["JS không nhận Response đọc được"]
    C --> I
```

Sơ đồ là **mô hình khái niệm**, không mô tả chính xác thứ tự mọi network stack hoặc framework middleware. Một request có thể đã gây tác dụng phụ trước khi JavaScript biết CORS response thất bại.

## 2. Origin là scheme + host + port, không phải site

`Origin` của URL HTTP(S) được xác định bằng:

> **(scheme, hostname, port hiệu dụng)**.

| Trang | API | Same-origin? | Hệ quả |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/api` | **Có** | CORS không cần cho Fetch same-origin thông thường |
| `https://app.example.test` | `https://app.example.test:443/api` | **Có** | 443 là default port HTTPS |
| `https://app.example.test` | `https://api.example.test` | **Không** | Khác hostname |
| `https://app.example.test` | `http://app.example.test` | **Không** | Khác scheme |
| `https://app.example.test` | `https://app.example.test:8443` | **Không** | Khác port |
| `http://localhost:5173` | `http://localhost:8080` | **Không** | Dev frontend và API khác port |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Không** | Host khác |

**Same-site không đồng nghĩa same-origin**. `https://app.example.test` và `https://api.example.test` có thể thuộc cùng *schemeful site*, nhưng vẫn là **cross-origin**. Điều này đặc biệt quan trọng: **cookie `SameSite=Lax`/`Strict` có thể hợp lệ trong một request same-site tới subdomain khác**, còn Fetch mặc định **không gửi cookie cross-origin** nếu không đổi credentials mode.

### Origin không chứa path và query

```text
Trang: https://app.example.test/dashboard?tab=billing#main
Origin: https://app.example.test

API: https://api.example.test/account/me
API origin: https://api.example.test
```

Vì vậy ACAO chính xác cho request khởi tạo từ trang ở trên là:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Không phải `https://app.example.test/dashboard` hoặc `https://example.test`.

## 3. “Thông tin xác thực” trong Fetch gồm những gì?

Trong ngữ cảnh Fetch, các **credentials** có thể liên quan:

- **HTTP cookies**, như cookie `sid` cho một session.
- **HTTP authentication entries**, ví dụ thông tin xác thực HTTP do browser quản lý.
- **TLS client certificates** trong một số hệ thống sử dụng xác thực hai chiều.

Những credentials này có thể được browser xử lý theo chính sách và môi trường cụ thể. **Không nhầm credentials mode với một HTTP header duy nhất.**

### `Authorization` do JavaScript chủ động thiết lập là trường hợp cần tách

```js
await fetch('https://api.example.test/private', {
  headers: {
    Authorization: 'Bearer <access-token>'
  }
});
```

Đoạn code có **`Authorization` request header do ứng dụng cung cấp**. Nó thường gây **CORS preflight** vì header name không safelisted. Nhưng **đừng suy rằng mọi request có `Authorization` đều có `credentials: 'include'`**, cũng đừng dùng ACAC làm bằng chứng bearer token hợp lệ.

*Điểm kỹ thuật:* Fetch credentials mode chi phối những credentials mà browser quản lý và việc xử lý `Set-Cookie`; việc ứng dụng **tự gắn `Authorization`** có quy tắc header/request riêng. Vì vậy cần xem **cả credentials mode và request headers thực tế**, không chỉ nhìn vào chữ “token”.

## 4. Ba giá trị `credentials` của JavaScript Fetch

Đối với `fetch()`, ba giá trị chính là:

| Giá trị | Ý nghĩa cơ bản | Khi nào thường dùng? |
|---|---|---|
| **`omit`** | Không gửi credentials do browser quản lý; không dùng response để nhận credentials theo mode này | API công khai, request chủ động không dùng cookie/session |
| **`same-origin`** | Gửi/nhận credentials theo mode khi request cùng origin; **mặc định của Fetch** | Frontend và API cùng origin |
| **`include`** | Cho phép credentials trong cả cross-origin requests khi các quy tắc khác cho phép | API ở origin khác dùng session cookie/các credentials phù hợp |

### Ví dụ cùng một URL API, ba mode

```js
const url = 'https://api.example.test/account/me';

await fetch(url, { credentials: 'omit' });
await fetch(url, { credentials: 'same-origin' }); // default của fetch
await fetch(url, { credentials: 'include' });
```

Nếu trang đang ở `https://app.example.test`, API `https://api.example.test` là **cross-origin**. Chỉ request thứ ba **chủ động cho phép browser gửi cookies cross-origin** khi cookie policies thỏa. Điều đó **không bảo đảm cookie thực tế tồn tại hoặc được gửi**.

### Không có giá trị `same-site`

```js
// KHÔNG phải giá trị credentials mode được Fetch hỗ trợ:
fetch(url, { credentials: 'same-site' });
```

`same-site` là khái niệm trong cookie/Fetch Metadata; **`same-origin`** mới là một giá trị `Request.credentials`. Đây là điểm dễ nhầm khi frontend và API dùng hai subdomain chung một site.

## 5. Request same-origin: thường không cần ACAO/ACAC

Một trang và API cùng origin:

```text
Trang: https://app.example.test/dashboard
API:   https://app.example.test/api/account/me
```

```js
const response = await fetch('/api/account/me');
console.log(response.status);
```

`fetch()` mặc định dùng `credentials: 'same-origin'`, nên cookie hợp lệ dành cho origin đích có thể được gửi trong request same-origin. **Không cần cấu hình ACAO hoặc ACAC chỉ để script same-origin đọc response**.

Điều này **không loại bỏ** authentication, authorization, CSRF protection, cookie policy hoặc rate limiting. Một server cũng không nên biến “same-origin” thành “user đã được phép”.

## 6. Cross-origin: cookie không tự đi theo Fetch mặc định

Frontend:

```text
Trang: https://app.example.test
API:   https://api.example.test
Cookie session do API đặt cho api.example.test
```

```js
// Request cross-origin: mặc định không bao gồm browser credentials.
const response = await fetch('https://api.example.test/account/me');
```

Mặc dù `app.example.test` và `api.example.test` có thể **same-site**, request của Fetch vẫn **cross-origin**. Với mode mặc định `same-origin`, browser không gửi cookie/session thuộc API theo cách credentials include.

Muốn sử dụng session cookie trong ứng dụng được thiết kế cho cross-origin Fetch:

```js
const response = await fetch('https://api.example.test/account/me', {
  method: 'GET',
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

Việc gửi cookie còn phải vượt qua **Cookie Domain/Path, Secure, SameSite, expiry, phân vùng cookies và privacy controls**.

### Cookie không tự làm request phải preflight

`GET` ở trên **thường không cần preflight** chỉ vì `credentials: 'include'` hoặc vì browser gửi `Cookie`. Browser-controlled cookie không giống việc ứng dụng tùy ý thêm một author request header không safelisted.

## 7. ACAC là response header gì?

Server có thể trả:

```http
Access-Control-Allow-Credentials: true
```

**`Access-Control-Allow-Credentials`** cho biết server **cho phép browser làm việc với credentialed CORS response** khi yêu cầu từ origin phù hợp. Với credentials mode `include`, browser kiểm tra:

1. `Access-Control-Allow-Origin` có **một serialized origin cụ thể** khớp `Origin` khởi tạo không?
2. `Access-Control-Allow-Credentials` có giá trị chính xác **`true`** không?
3. Các điều kiện CORS khác, bao gồm preflight nếu có, có đạt không?

### Giá trị đúng là `true`

```http
Access-Control-Allow-Credentials: true
```

Không dùng:

```http
Access-Control-Allow-Credentials: false
```

để kỳ vọng browser hiểu đây là “cấm credentials” theo một cú pháp giá trị hợp lệ. Theo CORS, **`true` là token có ý nghĩa cho phép**; nếu không cho phép credentialed CORS, server thường **bỏ header** hoặc không cấp permission. `True`, `TRUE`, `1` và các biến thể khác không thay giá trị chính xác này.

### ACAC không phải request header

```http
# SAI HƯỚNG: Client không xin quyền bằng cách đặt header này.
Access-Control-Allow-Credentials: true
```

ACAC là **response header của server**. Client chọn credentials mode qua Fetch options, còn browser đánh giá server response.

## 8. Luồng GET có cookie: không preflight nhưng vẫn cần ACAC

JavaScript:

```js
const response = await fetch('https://api.example.test/account/me', {
  method: 'GET',
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
const account = await response.json();
```

Browser có thể gửi trực tiếp:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
Accept: application/json

```

*Cookie ở đây chỉ xuất hiện nếu browser thực sự có cookie phù hợp và chính sách cho phép gửi.*

Server xác minh session/quyền rồi trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

Browser CORS check đạt thì JavaScript đọc được status/body. **Không cần một `OPTIONS` trong trường hợp GET safelisted thông thường**; ACAC vẫn cần trên **actual response** vì credentials mode là `include`.

### Nếu session không hợp lệ?

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

**CORS có thể thành công dù authentication thất bại**. Frontend được đọc `401` nhưng không được truy cập tài nguyên. Cần thiết kế `WWW-Authenticate` phù hợp loại cơ chế xác thực thực tế; ví dụ Bearer ở trên chỉ minh họa một scheme cụ thể, không bắt buộc cho cookie-based session.

## 9. Vì sao ACAO wildcard bị cấm với credentials mode include?

Một response cấu hình sai:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"id":7,"displayName":"Người dùng"}
```

Khi request dùng `credentials: 'include'`, browser **không cho script đọc response** qua CORS với ACAO `*`, kể cả ACAC là `true`.

Phản hồi cần là:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

với `https://app.example.test` là origin đã được server **xác định và cho phép**.

### Kể cả khi cookie thực tế không được gửi?

**Vẫn không dùng ACAO wildcard cho Fetch có credentials mode `include`.** Fetch CORS check dựa trên **credentials mode**, không chờ quan sát xem request đã mang cookie nào hay chưa.

### Nếu request non-include?

Với API công khai, một request có `credentials: 'omit'` có thể nhận:

```http
Access-Control-Allow-Origin: *
```

và JavaScript có thể đọc response nếu những quy tắc khác thỏa. **ACAC không cần thiết để một non-include CORS request đọc dữ liệu công khai**. Đừng bật ACAC cho mọi endpoint theo phản xạ.

## 10. Bảng các cấu hình ACAO + ACAC

Giả định request khởi tạo từ `https://app.example.test` và không có lỗi CORS khác:

| Credentials mode | ACAO | ACAC | Cho JS đọc? |
|---|---|---|---|
| `omit` | `*` | Không có | **Có thể** |
| `same-origin` với request cross-origin | `*` | Không có | **Có thể** |
| `include` | `*` | `true` | **Không** |
| `include` | `*` | Không có | **Không** |
| `include` | `https://app.example.test` | `true` | **Có thể** |
| `include` | `https://app.example.test` | Không có | **Không** |
| `include` | `https://app.example.test` | `false` | **Không** |
| `include` | `https://app.example.test` | `True` | **Không** |
| `include` | `https://api.example.test` | `true` | **Không** do sai source origin |
| `include` | `https://example.test` | `true` | **Không** do khác hostname |
| `include` | `http://app.example.test` | `true` | **Không** do khác scheme |
| `include` | `https://app.example.test:8443` | `true` | **Không** do khác port |
| `include` | Hai origins phân tách dấu phẩy | `true` | **Không**; ACAO không nhận danh sách kiểu đó |

**“Có thể”** nghĩa là **riêng các điều kiện ACAO/ACAC đã phù hợp**; request vẫn phải vượt qua CORS preflight khi cần, redirect rules, network security và backend authentication/authorization.

## 11. Vì sao không phản chiếu mọi `Origin` với ACAC?

Pseudo-code nguy hiểm:

```js
// KHÔNG dùng: cho bất kỳ website nào đọc credentialed response.
res.setHeader('Access-Control-Allow-Origin', req.headers.origin);
res.setHeader('Access-Control-Allow-Credentials', 'true');
```

Nếu server phản chiếu tùy ý `Origin` và trả ACAC `true`, một website không đáng tin cậy có thể được browser cho **đọc response mang cookie/session** trong những điều kiện cookie và request phù hợp.

### Allowlist exact origins

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function applyCorsForTrustedOrigin(req, res) {
  const origin = req.headers.origin;
  if (typeof origin !== 'string' || !allowedOrigins.has(origin)) return;

  res.setHeader('Access-Control-Allow-Origin', origin);
  res.setHeader('Access-Control-Allow-Credentials', 'true');
  res.setHeader('Vary', 'Origin');
}
```

Đây là **pseudo-code minh họa**, chưa phải middleware production: còn phải bảo toàn các `Vary` values có sẵn, parse/canonicalize Origin, xử lý preflight, error paths, cache, multiple headers, ports và reverse proxies.

Không dùng:

```js
// SAI: chuỗi chứa domain chưa xác minh ownership/trust.
origin.includes('example.test')

// SAI: có thể nhận hostname lạ hoặc bỏ qua scheme/port.
origin.endsWith('example.test')
```

**Cùng tên miền cha không mặc nhiên có cùng mức độ tin cậy.** Subdomain bị chiếm quyền, môi trường staging hoặc tenant-controlled domain có thể biến một allowlist suffix thành quá rộng.

## 12. Cookie Domain, Path, Secure, SameSite và HttpOnly

Một response từ API có thể gửi:

```http
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Các thuộc tính chính:

| Thuộc tính | Vai trò | Liên hệ tới credentials/CORS |
|---|---|---|
| **`Domain`** | Phạm vi hostname/domain được gửi cookie | Không phải origin, không chứa port |
| **`Path`** | Giới hạn đường dẫn để gửi cookie | Không thay ranh giới bảo mật auth |
| **`Secure`** | Gửi cookie qua kết nối an toàn theo quy tắc browser | Quan trọng cho HTTPS và SameSite=None |
| **`HttpOnly`** | Không cho `document.cookie` đọc cookie này | Không cấm browser tự gửi cookie trong request |
| **`SameSite=Strict`** | Giới hạn cookie theo ngữ cảnh same-site | Không tự biến cross-origin thành same-origin |
| **`SameSite=Lax`** | Chính sách same-site và một số top-level navigations phù hợp | Cross-site subresource Fetch thường không nhận cookie từ Lax |
| **`SameSite=None`** | Cho phép cookie trong các cross-site contexts khi điều kiện khác thỏa | Thông thường cần `Secure`; còn chịu third-party policies |
| **`Max-Age`/`Expires`** | Quyết định thời gian hiệu lực | Cookie hết hạn không thể được ACAC “làm sống lại” |
| **`Partitioned`** | Cơ chế cookie phân vùng khi browser hỗ trợ | Không bảo đảm tương thích/hành vi giống nhau mọi browser |

### Host-only cookie và Domain cookie

Cookie do `api.example.test` đặt **không có `Domain`** là host-only cookie (theo phạm vi host). Browser có thể gửi nó cho `api.example.test` theo các điều kiện phù hợp, dù trang khởi tạo ở `app.example.test`.

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

Nếu có:

```http
Set-Cookie: sid=abc; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

cookie có phạm vi domain rộng hơn, **có thể đến những subdomain phù hợp**. Không mở rộng `Domain` nếu không cần; cân nhắc nguy cơ sibling subdomains và cookie tossing.

### Cookie không phân vùng theo port như SOP

`http://localhost:5173` và `http://localhost:8080` là **khác origin** vì port, nhưng cookie scoping không sử dụng port giống SOP. Khi debug localhost cần xem đầy đủ `Domain`, `Path` và cookie store thay vì kết luận “khác port nghĩa là không thể dùng chung cookie”.

## 13. SameSite: cross-origin có thể vẫn same-site

Ví dụ:

```text
Trang: https://app.example.test
API:   https://api.example.test

Cross-origin: có, khác hostname.
Schemeful same-site: có thể, cùng https và registrable domain.
```

Với cookie dành cho `api.example.test`, `SameSite=Lax` hoặc `SameSite=Strict` **có thể vẫn cho gửi trong same-site Fetch** nếu các điều kiện khác hợp lệ, kể cả trang và API khác origin. **Fetch vẫn cần `credentials: 'include'`** để chủ động gửi browser-managed cookies cross-origin.

Ngược lại:

```text
Trang: https://partner.example.org
API:   https://api.example.test

Cross-origin: có.
Cross-site: thông thường có.
```

Một cookie `SameSite=Lax`/`Strict` thường **không được gửi trong cross-site Fetch subresource**. `SameSite=None; Secure` có thể được thiết kế cho tình huống cross-site khi browser cho phép, nhưng **third-party-cookie restrictions** vẫn có thể ngăn nó.

### Bảng so sánh

| Quan hệ trang → API | Cookie SameSite=Strict/Lax | CORS có cần khi Fetch cross-origin? |
|---|---|---|
| Same-origin HTTPS | Có thể được gửi nếu scope phù hợp | Thường không |
| Same-site HTTPS, khác subdomain | Có thể được gửi khi `credentials: 'include'` và scope phù hợp | **Có** |
| Cross-site HTTPS | Thường không trong subresource Fetch | **Có** |
| Khác scheme HTTP ↔ HTTPS | Schemeful site có thể khác | CORS theo origin, thêm mixed-content/TLS constraints |

**SameSite không phải một phép kiểm tra origin chính xác**, và **ACAC không thể ép browser bỏ qua SameSite**.

## 14. Cross-site cookies và hạn chế của trình duyệt

Giả sử một frontend bên đối tác chạy ở `https://partner.example.org` gọi `https://api.example.test`:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Kể cả khi API trả:

```http
Access-Control-Allow-Origin: https://partner.example.org
Access-Control-Allow-Credentials: true
```

cookie **vẫn có thể không đi kèm** vì:

- Cookie `SameSite` không cho phép cross-site subresource context.
- Cookie thiếu `Secure` khi chính sách yêu cầu HTTPS.
- Browser chặn hoặc phân vùng third-party cookies.
- Cookie đã hết hạn, bị xóa hoặc không phù hợp Domain/Path.
- Request không thực sự đến host/protocol mong đợi, ví dụ sau redirect.

**ACAC là điều kiện cho CORS response visibility, không phải cách vượt privacy controls.**

### Không coi cookie partitioning là CORS permission

Cookie partitioned/CHIPS giải quyết một số tình huống state trong third-party contexts; nó **không mở quyền đọc response cross-origin**. CORS ACAO/ACAC vẫn cần đánh giá riêng.

## 15. `Set-Cookie`: nhận cookie khác việc JS đọc cookie

Một response đăng nhập có thể trả:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"message":"Signed in"}
```

Frontend:

```js
const response = await fetch('https://api.example.test/login', {
  method: 'POST',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username: 'learner', password: '<password>' })
});

console.log(response.status);
console.log(response.headers.get('Set-Cookie')); // null trong browser Fetch
```

**`Set-Cookie` là forbidden response-header name** trong browser Fetch. JavaScript **không đọc được Set-Cookie từ `Response.headers`**, kể cả khi API thêm:

```http
Access-Control-Expose-Headers: Set-Cookie
```

Việc browser **chấp nhận/lưu cookie** là một quá trình khác, chịu credentials mode, CORS và cookie policies. Không kết luận “cookie không được lưu” chỉ vì `response.headers.get('Set-Cookie') === null`.

### Kiểm tra cookies ở đâu?

Trong DevTools, dùng **Network → Cookies** hoặc khu vực **Application/Storage → Cookies** (tên mục thay đổi theo browser). Xem **blocked/excluded reasons**, Domain, Path, SameSite, Secure, HttpOnly và trạng thái cookie storage thực tế.

Không khuyên người dùng **bỏ `HttpOnly`** để JavaScript đọc session ID; HttpOnly là cơ chế phòng vệ quan trọng và không giải quyết CORS.

## 16. Preflight có gửi cookie không?

**CORS preflight `OPTIONS` thông thường không gửi credentials**, ngay cả khi request chính dùng `credentials: 'include'`. Browser hỏi **policy cho method và request headers dự kiến**, không phải gửi body hoặc session cookie để xin quyền nghiệp vụ.

Ví dụ request chính:

```js
await fetch('https://api.example.test/account/settings', {
  method: 'PUT',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': '<csrf-token>'
  },
  body: JSON.stringify({ theme: 'dark' })
});
```

Browser có thể gửi trước:

```http
OPTIONS /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

Không có `Cookie: sid=...` và **không có giá trị CSRF token** trong `Access-Control-Request-Headers`, vì header đó chỉ liệt kê **tên các trường dự kiến**.

### Ngoại lệ thực thi

Một số trình duyệt từng có hành vi không hoàn toàn thống nhất liên quan **TLS client certificates** trong preflight. Đừng thiết kế hệ thống giả định preflight chắc chắn mang cookie/token/client certificate; mô hình Fetch/CORS chuẩn vẫn là **tiền kiểm chính sách** trước actual request.

## 17. Preflight response cho credentialed request

Server đánh giá:

- `Origin: https://app.example.test` có trong allowlist không?
- `PUT` có được CORS policy cho phép trên route này không?
- `content-type` và `x-csrf-token` có được phép làm request header names không?
- API có hỗ trợ **credentialed CORS** cho origin đó không?

Nếu có:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Response preflight cũng cần chính sách ACAO/ACAC phù hợp với credentialed actual request**. `204 No Content` phổ biến nhưng chưa đủ nếu ACAO, ACAM, ACAH hoặc ACAC không hợp lệ.

### Request chính sau preflight

```http
PUT /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
Content-Type: application/json
X-CSRF-Token: <csrf-token>

{"theme":"dark"}
```

Server xác thực session, kiểm tra CSRF token, quyền và dữ liệu rồi mới xử lý:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"theme":"dark"}
```

**ACAC phải được xét trên actual response nữa**. Preflight thành công **không thay thế CORS check của response nghiệp vụ**, và không bảo đảm PUT sẽ thành công.

## 18. Vì sao auth middleware không nên chặn preflight sai cách?

Một anti-pattern phổ biến:

```text
OPTIONS /account/settings
  -> Authentication filter yêu cầu Cookie: sid=...
  -> Không có cookie
  -> 401 Unauthorized
  -> Browser không gửi PUT chính
```

Preflight thường không mang credentials; vì thế security filters/gateway cần **xử lý OPTIONS preflight theo CORS policy** trước khi bắt buộc kiểm tra session nghiệp vụ.

Điều đó **không có nghĩa “cho phép mọi OPTIONS từ mọi origin”**:

- Chỉ trả CORS permission cho **origins/methods/header names được cấu hình cho phép**.
- Không chạy controller thay đổi dữ liệu trong preflight.
- Không lộ dữ liệu tài khoản trong response OPTIONS.
- Actual request vẫn phải qua **authentication, authorization, CSRF và validation**.

**Đừng tắt authentication, CSRF hoặc mở toàn bộ API chỉ để xử lý lỗi CORS**. Cần sửa thứ tự/chính sách middleware cho đúng.

## 19. `Authorization` bearer token không phải cookie session

Một frontend có thể dùng bearer token thay vì cookie:

```js
const response = await fetch('https://api.example.test/private/report', {
  method: 'GET',
  headers: {
    Authorization: 'Bearer <access-token>',
    Accept: 'application/json'
  }
});
```

Điều cần phân biệt:

| Đặc điểm | Cookie session | Bearer token trong `Authorization` do JS gửi |
|---|---|---|
| Credential thường ở đâu? | Browser cookie store | Biến/app state hoặc nguồn token ứng dụng |
| Cách gửi trên Fetch cross-origin | Thường cần `credentials: 'include'` và cookie policy phù hợp | Ứng dụng chủ động thiết lập `Authorization` |
| Tự kích hoạt CORS preflight? | **Không chỉ vì cookie** | **Thường có** vì `Authorization` không safelisted |
| Server cần làm gì? | Xác minh session và quyền | Xác minh token, scope, audience và quyền |
| Rủi ro tiêu biểu | CSRF với ambient cookie; session theft | Token exfiltration/XSS; sai scope/audience |
| Có đồng nghĩa ACAC luôn phải bật? | Nếu cross-origin Fetch dùng mode include và cần đọc response: **có** | **Không tự động**; xét credentials mode thực tế |

### Luồng preflight cho bearer token

```http
OPTIONS /private/report HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Authorization header name được phép ở preflight không có nghĩa token đã được xác minh.** Browser chỉ gửi token **ở actual request** sau preflight đạt.

### Không suy CORS credentials mode từ sự hiện diện của Bearer

Một request có `Authorization` **không đồng nghĩa** đã bật `credentials: 'include'`. Không dựa vào chữ “credential” trong tên token để tự bật ACAC. CORS check về wildcard/ACAC dùng **Fetch credentials mode**, trong khi backend authentication xử lý **token trong HTTP request** theo cơ chế khác.

Nếu request thuộc credentialed mode include, phải tuân thủ exact ACAO + ACAC `true` dù auth mechanism là gì.

## 20. Auth token khác credentialed browser response

Giả sử API là dịch vụ đọc dữ liệu với bearer token, server phát:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json

{"report":"..."}
```

Một request Fetch ở **credentials mode không phải include** có thể đọc response với ACAO khớp và không cần ACAC để đạt **điều kiện credentials của CORS check**. Nhưng nếu frontend cố dùng:

```js
await fetch('https://api.example.test/private/report', {
  credentials: 'include',
  headers: {
    Authorization: 'Bearer <access-token>'
  }
});
```

thì browser đòi **ACAC `true`**, bất kể backend auth dựa vào bearer token thay vì session cookie.

### Tại sao không khuyên dùng wildcard cho dữ liệu riêng?

Một bearer-protected API không nên trả ACAO wildcard một cách thiếu suy xét chỉ vì browser Fetch ở mode non-include có thể chấp nhận wildcard. Khi mở ACAO cho mọi origins, **bất kỳ JavaScript origin nào sở hữu credential hợp lệ** có thể được browser cho đọc response. Tùy threat model, điều này có thể vượt mức tin cậy mong muốn; hãy xét origin policy riêng bên cạnh token verification.

**CORS không phải auth**: kẻ có token hợp lệ trong một HTTP client ngoài browser cũng có thể gửi request trực tiếp nếu mạng cho phép, bất kể ACAO.

## 21. Đăng nhập và nhận session cookie cross-origin

Giả sử frontend và backend được thiết kế cho session cookie:

```text
Frontend: https://app.example.test
Login:    https://api.example.test/login
```

Frontend:

```js
async function login(username, password) {
  const response = await fetch('https://api.example.test/login', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password })
  });
  if (!response.ok) throw new Error('Login HTTP ' + response.status);
  return response.json();
}
```

`Content-Type: application/json` thường làm request POST cross-origin cần preflight:

```http
OPTIONS /login HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type

```

Server trả preflight:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Sau đó browser gửi POST JSON, API xác minh mật khẩu, áp dụng rate limit và tạo session nếu hợp lệ:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"signedIn":true}
```

Tại sao `SameSite=Lax` trong ví dụ? **Hai HTTPS subdomains này có thể same-site**. Với **cross-site** frontend thực sự, cookie có thể cần chính sách `SameSite=None; Secure` và vẫn chịu third-party-cookie restrictions. Đừng sao chép cookie attributes mà không xác định site relation/trust model.

**Login là thao tác nhạy cảm và có thể liên quan login CSRF.** Tùy kiến trúc, cần xác thực nguồn, CSRF/rate limiting/captcha hay các biện pháp phù hợp. CORS headers không tự giải quyết các rủi ro đó.

## 22. Xử lý `401 Unauthorized` và `403 Forbidden` có ACAC

Giả sử session hết hạn:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

Frontend với `credentials: 'include'` có thể đọc `response.status === 401` khi CORS check hợp lệ. **ACAC không xác nhận session đang hợp lệ**; nó chỉ cho browser cung cấp response cho JS.

Nếu user đã xác thực nhưng thiếu quyền:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Access denied","status":403}
```

`401` thường liên quan **authentication**; `403` liên quan **không cho thực hiện theo quyền/chính sách**. Hai status không phải mã “CORS failure”.

### Nếu response lỗi thiếu ACAO/ACAC

Browser có thể **không cung cấp Response đọc được** cho JavaScript; `fetch()` có thể reject, trong khi Network hoặc gateway logs cho thấy `401`/`403` thật. **Không tự thay `401` bằng `200` hoặc bỏ auth để chữa lỗi CORS**.

### `WWW-Authenticate`

Với cơ chế HTTP authentication thích hợp, response `401` có thể có:

```http
WWW-Authenticate: Bearer realm="api"
Access-Control-Expose-Headers: WWW-Authenticate
```

`WWW-Authenticate` không thuộc các CORS-safelisted response headers, nên **có thể phải expose** nếu frontend cần đọc chi tiết. Không tùy tiện đưa token/secret vào thông điệp lỗi.

## 23. `Access-Control-Expose-Headers` với credentials

Một response API có thể chứa:

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: req-429
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit reached","status":429}
```

Frontend:

```js
const response = await fetch('https://api.example.test/account/activity', {
  credentials: 'include'
});
console.log(response.status);
console.log(response.headers.get('Retry-After')); // "30" nếu exposed
```

`Access-Control-Expose-Headers` cho JavaScript đọc **response header names** ngoài safelist như `Retry-After`, `ETag`, `Location`, `Content-Disposition` hoặc `X-Request-ID` khi cần.

### Wildcard `*` không mở toàn bộ với include

```http
Access-Control-Expose-Headers: *
```

Theo Fetch, với **credentials mode `include`**, `*` trong Expose-Headers **không mang nghĩa wildcard**; nó được coi là tên literal. Muốn đọc `Retry-After` hoặc `ETag`, **liệt kê cụ thể**.

**`Set-Cookie` vẫn không đọc được**, kể cả khi được liệt kê trong Expose-Headers hoặc wildcard. Không nhầm expose response fields với quyền gửi request fields.

## 24. ACAM, ACAH và wildcard khi có credentials

Với preflight cho PUT mang CSRF token:

```http
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token
```

Server nên trả danh sách rõ ràng:

```http
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
```

Khi **credentials mode `include`**, các ký tự `*` trong `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` **không tự hoạt động như wildcard cho mọi method/header**. Vì vậy không dựa vào:

```http
Access-Control-Allow-Methods: *
Access-Control-Allow-Headers: *
```

để kỳ vọng browser cho request có credentials đi qua. Khai báo **explicit methods/header names** phù hợp route. `Authorization` còn là header name cần được **cho phép tường minh** trong những tình huống quan trọng; đừng phụ thuộc wildcard.

### Phân biệt các header có tiền tố Access-Control

| Header | Request/response | Mục đích |
|---|---|---|
| `Origin` | Request | Origin khởi tạo |
| `Access-Control-Request-Method` | Preflight request | Method dự kiến |
| `Access-Control-Request-Headers` | Preflight request | Header names dự kiến |
| `Access-Control-Allow-Origin` | Response | Origin được cho phép qua CORS |
| `Access-Control-Allow-Credentials` | Response | Cho phép credentialed CORS response khi điều kiện khác đạt |
| `Access-Control-Allow-Methods` | Preflight response | Methods cho CORS |
| `Access-Control-Allow-Headers` | Preflight response | Request header names cho CORS |
| `Access-Control-Max-Age` | Preflight response | Cache kết quả preflight |
| `Access-Control-Expose-Headers` | Actual response | Response header names JS được đọc |

**Không cần ACAM/ACAH ở mọi actual GET response** chỉ để JavaScript đọc JSON, nhưng **ACAO/ACAC phải phù hợp với credentials mode**.

## 25. `Origin: null`, không có Origin và spoofed Origin

Ba tình huống không được đồng nhất:

```http
Origin: https://app.example.test
```

```http
Origin: null
```

và request **không có `Origin`**.

| Trường hợp | Ý nghĩa/cảnh báo |
|---|---|
| Origin cụ thể | Browser/client nêu origin khởi tạo |
| `Origin: null` | Có thể là opaque origin như sandboxed document; **không mặc định trusted** |
| Thiếu `Origin` | Có thể do loại request hoặc client ngoài browser; **không suy same-origin** |

### `Access-Control-Allow-Origin: null` với ACAC là nguy hiểm

Nếu API trả:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

những ngữ cảnh opaque khác nhau cùng serialize `null` có thể nằm trong phạm vi response được đọc khi điều kiện credentials phù hợp. Đây thường là chính sách quá rộng đối với dữ liệu tài khoản. **Không cho phép `null` theo mặc định**.

### Client ngoài browser giả được Origin

`curl`, Java `HttpClient` hoặc hệ thống backend khác có thể tự gắn `Origin: https://app.example.test`. Vì vậy **Origin allowlist là chính sách browser CORS**, không phải chữ ký nguồn request hay thay thế xác minh session/token.

## 26. CORS và CSRF: credentialed requests cần lớp bảo vệ riêng

CSRF xảy ra khi một website không đáng tin cậy có thể khiến browser gửi một request mang **ambient credentials** như session cookie, gây thay đổi dữ liệu ngoài ý muốn.

### Biểu mẫu HTML có thể gửi POST mà không preflight

```html
<form action="https://account.example.test/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Gửi</button>
</form>
```

Browser có thể gửi một form POST trong những điều kiện phù hợp **mà không cần CORS preflight kiểu Fetch PUT/JSON**. Server có thể đã xử lý side effect trước khi browser hạn chế trang ngoài đọc response. **Thiếu ACAO/ACAC không bảo vệ mọi thao tác ghi**.

### Chính sách CSRF nên cân nhắc

| Lớp | Vai trò |
|---|---|
| **CSRF token** | Ràng buộc thao tác ghi với session/luồng hợp lệ |
| **`Origin`/`Referer` verification** | Từ chối một số nguồn khởi tạo không được tin cậy, xử lý missing/null rõ ràng |
| **`SameSite` cookie** | Hạn chế một số trường hợp cookie trong cross-site context |
| **`Sec-Fetch-Site`** và Fetch Metadata | Tín hiệu hỗ trợ ngữ cảnh same-origin/same-site/cross-site |
| **Authentication** | Kiểm tra session/token |
| **Authorization** | Kiểm tra quyền của user trên resource |
| **CORS** | Kiểm soát browser đọc response cross-origin và preflight khi cần |

**Cùng site không đồng nghĩa cùng mức tin cậy.** Một sibling subdomain bị chiếm quyền vẫn có thể khởi tạo **same-site nhưng cross-origin** requests; `SameSite=Strict` không nhất thiết bảo vệ khỏi mọi nguồn cùng site.

### CSRF token trên custom request header

```js
await fetch('https://api.example.test/account/settings', {
  method: 'POST',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': '<csrf-token>'
  },
  body: JSON.stringify({ theme: 'dark' })
});
```

Browser thường preflight do JSON và `X-CSRF-Token`, nhưng **server phải xác minh giá trị token ở actual request**. Bản thân việc `Access-Control-Allow-Headers` cho phép tên `X-CSRF-Token` **không xác minh giá trị**.

## 27. Cache: `Vary: Origin` và dữ liệu cá nhân

Giả sử API chỉ cho hai frontend, và ACAO phụ thuộc request Origin:

```text
Origin: https://app.example.test
  -> ACAO: https://app.example.test

Origin: https://admin.example.test
  -> ACAO: https://admin.example.test
```

Khi có response variants theo Origin, server nên cân nhắc:

```http
Vary: Origin
```

để HTTP cache phân biệt các biến thể. Nhưng **`Vary: Origin` không phân vùng response theo user/session**. Tài khoản A và B có thể cùng origin, nên dữ liệu cá nhân vẫn cần authentication, authorization và **Cache-Control phù hợp**.

### Ví dụ response tài khoản

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":7,"balance":"redacted-example"}
```

Tùy chính sách bảo mật, `private` hoặc `no-store` có thể phù hợp; ví dụ dùng kết hợp để nhấn mạnh **không lưu response tài khoản nhạy cảm**. Không xem ACAO/ACAC là bảo đảm shared caches không bao giờ lộ dữ liệu.

### Preflight cache khác HTTP cache

| Header | Tác dụng |
|---|---|
| `Access-Control-Max-Age: 600` | Browser có thể cache **CORS preflight result** |
| `Cache-Control: max-age=600` | HTTP response có freshness theo semantics caching |
| `Vary: Origin` | Cache xét `Origin` khi chọn response variant |
| `ETag` và `If-None-Match` | HTTP conditional request/revalidation |

**`Access-Control-Max-Age` không kéo dài hiệu lực session/token, không cache JSON và không bảo đảm tài nguyên còn được phép sửa trong 600 giây.**

## 28. Retry, timeout và credentialed side effects

Giả sử frontend gửi:

```http
POST /orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
Content-Type: application/json

{"productId":42,"quantity":1}
```

Backend tạo đơn hàng xong nhưng gateway trả response **thiếu ACAO/ACAC**, hoặc kết nối bị đóng trước khi browser đọc được status.

```text
Browser POST /orders → Gateway → Order Service
                                 |
                                 +→ Đã ghi đơn #481 thành công
Browser thấy CORS/network error hoặc HTTP gateway timeout
```

**Không suy “request thất bại về nghiệp vụ” chỉ vì Fetch Promise reject**. Retry `POST` mù quáng có thể tạo đơn trùng. Với thao tác ghi, thiết kế **idempotency key**, endpoint tra cứu outcome, transaction semantics và chính sách retry phù hợp.

Nếu server trả `429 Too Many Requests` hoặc `503 Service Unavailable` với `Retry-After`, frontend chỉ đọc được header này nếu response CORS hợp lệ và tên header được expose:

```http
Access-Control-Expose-Headers: Retry-After
Retry-After: 30
```

`30` là **30 giây**, không phải 30 ms. Retry cần xét idempotency/backoff/jitter và tải server; CORS headers không làm retry an toàn hơn.

## 29. Redirect có thể đổi origin và credential handling

Ví dụ request đến:

```text
https://api.example.test/account/me
    ↓ HTTP redirect
https://api-v2.example.test/account/me
```

Browser áp dụng quy tắc Fetch redirect, CORS và credentials theo origin đích. Không giả định cookie dành cho `api.example.test` luôn được gửi tới `api-v2.example.test`, hoặc Authorization header được giữ nguyên qua mọi redirect khác origin.

### `307`/`308` với body nhạy cảm

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/orders
Content-Length: 0

```

Khi client tự theo redirect, `307`/`308` yêu cầu **giữ method**; một `POST` chứa body nhạy cảm có thể phải gửi lại đến URL mới theo quy tắc client. Chỉ redirect sang đích được tin cậy và cân nhắc `redirect: 'error'` khi ứng dụng muốn từ chối redirect từ đầu.

### Đừng trông đợi ACAC ở URL đầu là đủ

Những responses trên redirect chain chịu Fetch/CORS checks liên quan; **origin đích và actual response cuối** vẫn cần cấu hình phù hợp. DevTools có thể hiển thị nhiều hops trong khi JavaScript chỉ nhận filtered response cuối cùng hoặc lỗi.

## 30. Reverse proxy, gateway và HTTP/1.1–HTTP/3

### Dev proxy có thể biến hop browser thành same-origin

```mermaid
sequenceDiagram
    participant B as Browser localhost:5173
    participant P as Dev proxy localhost:5173
    participant A as Java API localhost:8080
    B->>P: GET /api/account/me
    Note over B,P: Same-origin đối với browser
    P->>A: Proxy GET tới API
    A-->>P: HTTP response
    P-->>B: HTTP response
```

Nếu browser gọi `/api/account/me` ngay trên origin frontend và proxy server-side chuyển request tới API, browser thấy **same-origin**; không cần ACAO/ACAC chỉ để đọc hop đó. Nhưng **proxy cần xử lý cookies, forwarding và bảo mật cẩn thận**; không tùy tiện forward credentials đến backend lạ.

Nếu frontend nhận HTTP `302` rồi **browser tự chuyển tới `localhost:8080`**, đó là **cross-origin request mới**, chịu CORS.

### Gateway có thể phát lỗi trước Java controller

```text
Browser
  → CDN/WAF
  → API Gateway
  → Spring Security
  → Controller
  → Database/Upstream
```

Gateway có thể tự phát `401`, `429`, `502` hoặc `504`; security filter có thể phát `403` trước controller. Muốn frontend được phép đọc status/body của những responses đó, **tầng phát response phải có ACAO/ACAC phù hợp**. CORS controller annotation không tự bảo đảm mọi gateway error path có headers đúng.

### HTTP versions không đổi quy tắc CORS

HTTP/1.1 request:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>

```

Trong HTTP/2 và HTTP/3, cấu trúc logic sử dụng pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /account/me
origin: https://app.example.test
cookie: sid=<session-cookie>
```

Đây là **biểu diễn logic**, không phải raw frame dump. `Access-Control-Allow-Origin` và `Access-Control-Allow-Credentials` giữ nguyên ý nghĩa qua các phiên bản HTTP. DNS/TCP/TLS/QUIC hoặc stream reset có thể gây lỗi **không có HTTP response** để JS đọc; không gọi đó là HTTP status CORS.

## 31. Java Spring Web MVC: cấu hình credentialed CORS rõ ràng

Giả sử production:

```text
Frontend: https://app.example.test
API:      https://api.example.test
Xác thực: session cookie cho API
```

Một cấu hình Spring Web MVC minh họa:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class BrowserCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins(
                "https://app.example.test",
                "https://admin.example.test"
            )
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders(
                "Content-Type", "Authorization",
                "If-Match", "X-CSRF-Token"
            )
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

### Ánh xạ cấu hình thành response headers

| Spring API | HTTP CORS header | Ý nghĩa |
|---|---|---|
| `allowedOrigins(...)` | `Access-Control-Allow-Origin` | Chỉ origins được allowlist |
| `allowCredentials(true)` | `Access-Control-Allow-Credentials: true` | Cho phép credentialed CORS response |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` | Methods preflight được cho phép |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` | Request header names được phép |
| `exposedHeaders(...)` | `Access-Control-Expose-Headers` | Response header names JS được đọc |
| `maxAge(600)` | `Access-Control-Max-Age: 600` | Preflight cache duration gợi ý |

**Không dùng `allowedOrigins("*").allowCredentials(true)` làm cấu hình credentialed CORS.** Chọn origins cụ thể; các trường hợp origin patterns động cần thiết kế và xác minh rõ scheme, hostname, port, tenant ownership và trust.

### CORS chưa tạo session hay phân quyền

Đoạn cấu hình trên không:

- Tạo cookie session.
- Kiểm tra mật khẩu, session expiry hoặc bearer token.
- Cài đặt cookie `Secure`/`HttpOnly`/`SameSite`.
- Bảo vệ CSRF mặc định cho mọi endpoint.
- Quyết định user có được sửa `/api/orders/42` hay không.
- Chặn shared cache lưu dữ liệu riêng.

Những chức năng đó cần được ứng dụng và hệ thống bảo mật thực thi độc lập.

## 32. Spring Security: xử lý CORS trước authentication phù hợp

Khi có Spring Security, CORS nên được tích hợp vào security filter chain để preflight `OPTIONS` không bị authentication middleware chặn sai cách.

Một cách khai báo `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SecurityCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        policy.setAllowedHeaders(List.of(
            "Content-Type", "Authorization",
            "If-Match", "X-CSRF-Token"
        ));
        policy.setExposedHeaders(List.of(
            "ETag", "Retry-After", "X-Request-ID"
        ));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

Với Spring Security 6, trong `SecurityFilterChain` cần tích hợp CORS theo cấu hình dự án:

```java
// Đoạn minh họa trong cấu hình HttpSecurity:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization và CSRF protection
// vẫn phải cấu hình theo threat model/session API.
// Không tắt chúng chỉ để OPTIONS hoạt động.
```

**Hai ví dụ Spring MVC và Spring Security là các cách cấu hình trong những ngữ cảnh khác nhau**, không phải hướng dẫn copy cả hai vô điều kiện vào production để phát headers lặp. Kiểm tra thứ tự filter, gateway và controller, rồi giữ **một nguồn chính sách CORS đáng tin cậy**.

### Kiểm tra một luồng security filter

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway
    participant S as Spring Security/CORS
    participant C as Controller
    B->>G: OPTIONS /api/settings + Origin + ACR*
    G->>S: OPTIONS preflight
    S-->>G: 204 ACAO + ACAC + ACAM + ACAH
    G-->>B: Preflight response
    B->>G: PUT + Cookie + CSRF token + JSON
    G->>S: PUT actual request
    S->>S: Validate session/CSRF/roles
    alt Authorized
        S->>C: Dispatch PUT
        C-->>G: 200 + ACAO/ACAC
        G-->>B: Actual response
    else Rejected
        S-->>G: 401/403 + ACAO/ACAC
        G-->>B: Actual error response
    end
```

Sơ đồ đơn giản hóa các lớp để dễ nhìn. Trong ứng dụng thực tế, CORS headers có thể được thêm bởi chính filter/gateway sau khi controller trả status, không nhất thiết controller tự tạo chúng.

## 33. JavaScript Fetch: client có xử lý HTTP, CORS và session

Frontend không thể tự phân biệt chắc chắn mọi Fetch rejection là do CORS hay lỗi mạng. Hàm minh họa sau phân tách **HTTP response đọc được** với **không có response để JS đọc**:

```js
async function credentialedJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      credentials: 'include',
      headers: {
        Accept: 'application/json',
        ...options.headers
      }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      possibleCauses: ['CORS', 'TLS/DNS', 'CSP', 'mixed content', 'abort', 'network']
    };
  }

  const metadata = {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    retryAfter: response.headers.get('Retry-After'),
    requestId: response.headers.get('X-Request-ID')
  };

  if (response.status === 204) {
    return { kind: 'no_content', metadata };
  }

  if (response.status === 401) {
    return { kind: 'authentication_required', metadata };
  }

  if (response.status === 403) {
    return { kind: 'access_denied', metadata };
  }

  if (!response.ok) {
    return { kind: 'http_error', metadata };
  }

  const type = metadata.contentType || '';
  if (!type.includes('application/json')) {
    return { kind: 'unexpected_content_type', metadata };
  }

  try {
    return {
      kind: 'success',
      metadata,
      data: await response.json()
    };
  } catch {
    return { kind: 'invalid_json_response', metadata };
  }
}
```

Sử dụng:

```js
const result = await credentialedJson(
  'https://api.example.test/account/me'
);

if (result.kind === 'authentication_required') {
  console.log('Cần thực hiện luồng đăng nhập hợp lệ');
} else if (result.kind === 'no_readable_response') {
  console.log('Kiểm tra Network/Console/gateway logs');
} else if (result.kind === 'success') {
  console.log(result.data);
}
```

**Hàm này cố ý không tự retry** vì một Fetch rejection với `POST`/`PUT` có thể xảy ra sau khi backend đã xử lý side effect. Production client cần chiến lược idempotency/error telemetry phù hợp và không tự hiển thị thông tin nhạy cảm ra logs.

### Vì sao không chỉ dùng `response.ok`?

`response.ok` là true cho HTTP **2xx**, false với 4xx/5xx; nó **không chỉ ra CORS**. Nếu browser từ chối CORS, Promise thường reject trước khi code nhận `response`.

### Đọc thêm metadata của credentialed response

Nếu frontend cần ETag và Retry-After:

```http
Access-Control-Expose-Headers: ETag, Retry-After, X-Request-ID
```

Với `credentials: 'include'`, không dùng `Access-Control-Expose-Headers: *` để kỳ vọng expose wildcard.

## 34. XMLHttpRequest `withCredentials`

Một số codebase dùng XHR thay Fetch. Khi gửi cross-origin request với credentials theo cơ chế XHR:

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', 'https://api.example.test/account/me');
xhr.withCredentials = true;

xhr.onload = () => {
  console.log('HTTP status:', xhr.status);
  console.log('Content-Type:', xhr.getResponseHeader('Content-Type'));
};

xhr.onerror = () => {
  console.log('CORS hoặc network error');
};

xhr.send();
```

**`xhr.withCredentials = true`** thể hiện yêu cầu gửi/nhận cross-origin credentials theo XHR. Server vẫn cần ACAO origin cụ thể và ACAC `true` cho credentialed CORS response, cookie policies vẫn áp dụng và `Set-Cookie` vẫn không tự thành header JS đọc được.

Không đặt `xhr.withCredentials` sau khi request đã được gửi rồi kỳ vọng nó tác động ngược về preflight/cookie.

### So sánh nhanh

| Fetch | XMLHttpRequest |
|---|---|
| `credentials: 'include'` | `xhr.withCredentials = true` |
| `response.headers.get('ETag')` | `xhr.getResponseHeader('ETag')` |
| Promise reject khi không có response đọc được | `onerror` hoặc event liên quan khi network/CORS failure |
| CORS-filtered response | CORS header filtering tương ứng |

XHR **không vượt được** same-origin/CORS restrictions chỉ vì là API cũ.

## 35. `curl`: mô phỏng credentialed request và preflight

Các URL `example.test` là **địa chỉ minh họa**; chỉ thay bằng môi trường thử nghiệm được phép, không in session tokens thật ra terminal logs chia sẻ.

### Actual GET với Origin và cookie thử nghiệm

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Cookie: sid=demo-session-only' \
  https://api.example.test/account/me
```

Nếu API cho phép CORS từ frontend, kiểm tra response chứa:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"Test user"}
```

**Curl không thực thi browser CORS**. Nó đọc response dù ACAO/ACAC vắng mặt; tự đặt `Origin` và `Cookie` cũng không chứng minh request đến từ browser hoặc cookie store hợp lệ.

### Kiểm tra ACAO wildcard sai với credentials

Nếu API trả:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

`curl` vẫn có thể in body, **nhưng browser Fetch `credentials: 'include'` sẽ không cho JS đọc**. Đây là lý do test CORS phải có browser, không chỉ terminal.

### Mô phỏng preflight cho PUT JSON với CSRF token

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type, x-csrf-token' \
  https://api.example.test/account/settings
```

Response cần tương ứng:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Không tự thêm cookie vào preflight chỉ vì request chính dùng cookie**. Mục đích ở đây là kiểm tra server phản hồi CORS policy.

### Origin không được allowlist

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://untrusted.example.org' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type' \
  https://api.example.test/account/settings
```

Server không nên cấp credentialed CORS permission cho origin này nếu không được tin cậy. Có thể trả HTTP error theo policy hoặc không phát CORS headers cho phép; **CORS failure không có mã HTTP cố định bắt buộc là `403`**.

## 36. Java `HttpClient`: không có browser CORS enforcement

Java 11+ `java.net.http.HttpClient` có thể quan sát HTTP response:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/account/me"))
            .header("Origin", "https://app.example.test")
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("ACAO: " +
            response.headers().firstValue("Access-Control-Allow-Origin")
                .orElse("(missing)"));
        System.out.println("ACAC: " +
            response.headers().firstValue("Access-Control-Allow-Credentials")
                .orElse("(missing)"));
    }
}
```

Code này **không gửi cookie**, nên nếu endpoint cần authentication có thể nhận `401`. Điều chính là **Java HttpClient không tự thực thi SOP/CORS của browser** để chặn Java code đọc response; nó chịu mạng, HTTP, TLS và chính sách auth của server.

**Không dùng kết quả Java/curl làm chứng cứ browser chắc chắn sẽ gửi cookie, chấp nhận ACAC hay đọc được JSON.** Browser còn có Fetch credentials mode và cookie policies.

## 37. DevTools: chẩn đoán vì sao credentialed Fetch thất bại

Mở **Network**, **Console** và khu vực **Application/Storage → Cookies** trong browser. Đi theo thứ tự:

| Bước | Cần xem | Câu hỏi |
|---|---|---|
| 1 | **Page origin** | Trang thật sự là `https://app.example.test` hay localhost/port khác? |
| 2 | **Request URL** | API là origin nào? Có redirect không? |
| 3 | **Fetch credentials mode** | `omit`, mặc định `same-origin` hay `include`? |
| 4 | **Request Origin** | Browser gửi `Origin` đúng trang khởi tạo không? |
| 5 | **Request Cookie** | Cookie có được gửi không? Nếu không, có blocked reason? |
| 6 | **Cookie scope** | Domain/Path/expiry/Secure/SameSite/partitioning thế nào? |
| 7 | **Preflight OPTIONS** | Có xảy ra vì method/headers không safelisted không? |
| 8 | **Preflight response** | ACAO cụ thể, ACAC `true`, ACAM/ACAH đúng không? |
| 9 | **Actual response ACAO** | Trùng đúng source origin không, có wildcard không? |
| 10 | **Actual response ACAC** | Có `true` chính xác không? |
| 11 | **HTTP status** | `200`, `401`, `403` hay gateway error? |
| 12 | **Set-Cookie** | Server có gửi? Browser chấp nhận hay chặn theo policy? |
| 13 | **Cache controls** | `Vary: Origin`, Cache-Control/private/no-store đúng không? |
| 14 | **Error path** | Response do controller, security filter hay gateway tạo? |
| 15 | **Network/CSP** | DNS/TLS/mixed content/CSP/abort/timeout? |

### Triệu chứng A — Login trả `200` nhưng cookie không lưu

Kiểm tra Fetch `credentials: 'include'`, cookie attributes, blocked reasons, ACAO/ACAC, browser privacy controls. **Đừng kiểm tra bằng `headers.get('Set-Cookie')` rồi kết luận không lưu**; Fetch luôn lọc tên đó.

### Triệu chứng B — Cookie được gửi nhưng CORS vẫn lỗi

Kiểm tra **ACAO wildcard**, thiếu ACAC `true` hoặc sai origin/port. Cookie được gửi **không chứng minh CORS check đã thành công**.

### Triệu chứng C — ACAO/ACAC đúng nhưng server vẫn trả `401`

CORS có thể đã thành công; session có thể hết hạn/không hợp lệ, thiếu quyền hoặc không gửi đúng cookie. Xử lý **authentication**, không tiếp tục mở CORS.

### Triệu chứng D — Preflight bị `401`, PUT không xuất hiện

Auth filter có thể đang yêu cầu cookie trên OPTIONS. Tách xử lý preflight đúng policy; đừng bỏ session validation trên PUT.

### Triệu chứng E — GET không có OPTIONS, vẫn bị CORS

`GET` dùng `credentials: 'include'` có thể không preflight. Nhưng **actual response vẫn phải có ACAO exact + ACAC true**.

### Triệu chứng F — Lần đầu PUT có OPTIONS, lần sau không

Browser có thể đang dùng **preflight cache**. Không kết luận PUT đã trở thành method safelisted hoặc hệ thống không còn dùng CORS.

### Triệu chứng G — Fetch reject sau POST login

Có thể server đã tạo session/side effect rồi response không đọc được vì CORS/network. Trước khi retry hãy kiểm tra trạng thái thực tế và hợp đồng idempotency/login.

### Triệu chứng H — `Set-Cookie` hiện ở Network nhưng JS đọc `null`

Đó là hành vi mong đợi: `Set-Cookie` là **forbidden response-header name**. Kiểm tra cookie store/blocked reasons, không cố expose.

### Triệu chứng I — Chỉ production lỗi, dev proxy vẫn chạy

Dev proxy có thể làm browser thấy **same-origin** nên không kiểm tra credentialed CORS. Production API ở subdomain khác buộc thiết lập ACAO/ACAC, cookie scoping và security filters phù hợp.

## 38. Bảng quyết định 20 tình huống

Giả định trang ở `https://app.example.test`, API ở `https://api.example.test`, các điều kiện không nêu đều bình thường:

| # | Tình huống | Nhận định |
|---|---|---|
| 1 | Fetch default `same-origin` gọi API khác origin | Không tự gửi cookies cross-origin |
| 2 | Fetch `omit` gọi API công khai | Có thể dùng ACAO `*` khi hợp lệ |
| 3 | Fetch `include`, ACAO `*` + ACAC `true` | **CORS thất bại** |
| 4 | Fetch `include`, ACAO exact + ACAC `true` | Có thể đọc nếu CORS khác đạt |
| 5 | Fetch `include`, ACAO exact nhưng không ACAC | **CORS thất bại** |
| 6 | Fetch `include`, ACAC `True` | Không phải giá trị `true` chính xác |
| 7 | Fetch `include`, ACAO là domain cha | Không khớp source origin |
| 8 | Fetch `include`, ACAO exact nhưng cookie hết hạn | CORS có thể đạt; authentication vẫn `401` |
| 9 | Fetch `include`, GET safelisted, cookie hợp lệ | Thường **không preflight** do cookie một mình |
| 10 | Fetch `include`, PUT JSON | Thường cần preflight |
| 11 | Preflight OPTIONS thiếu cookie | Thông thường **đúng mô hình** |
| 12 | OPTIONS `401` vì thiếu session | Preflight có thể thất bại; kiểm tra filter |
| 13 | Preflight pass, actual PUT `403` | CORS pass không thay authorization |
| 14 | ACAO exact + ACAC `true` nhưng SameSite chặn cookie | CORS không ép cookie gửi |
| 15 | Cùng HTTPS site, khác subdomain, cookie Lax phù hợp | Cookie có thể gửi với mode include, vẫn cần CORS |
| 16 | Cross-site Fetch với SameSite=Lax | Cookie thường không gửi trong subresource |
| 17 | ACEH `*` với include | Không expose wildcard; liệt kê tên |
| 18 | ACEH `Set-Cookie` | JS vẫn không đọc Set-Cookie |
| 19 | `curl` tự đặt Origin + Cookie, đọc được body | Không chứng minh browser CORS đạt |
| 20 | Response `500` do gateway không có ACAC | Browser có thể không cung cấp status cho JS |

## 39. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “ACAC true làm browser tự gửi cookie.” | Browser còn xét credentials mode và cookie policies. |
| “ACAC tự xác thực user.” | Không; authentication do server thực hiện. |
| “ACAC true cấp role admin.” | Không; authorization hoàn toàn khác. |
| “Origin giống site là khỏi CORS.” | Same-site không đồng nghĩa same-origin. |
| “Fetch có `credentials: 'same-site'`.” | Fetch hỗ trợ omit/same-origin/include, không có same-site. |
| “Fetch default gửi cookie đến mọi subdomain same-site.” | Default same-origin không gửi browser credentials cross-origin. |
| “`credentials: include` bảo đảm cookie tồn tại.” | Cookie có thể không có, hết hạn hoặc bị chặn. |
| “`credentials: include` tự làm request preflight.” | Credentials mode một mình không bắt buộc OPTIONS. |
| “GET credentialed luôn phải preflight.” | GET với headers safelisted thường không cần preflight. |
| “Preflight phải mang session cookie.” | OPTIONS preflight thông thường không gửi credentials. |
| “Nếu preflight không có cookie, nên tắt toàn bộ auth.” | Chỉ xử lý OPTIONS theo CORS policy; actual request vẫn cần auth. |
| “ACAO `*` + ACAC true là cấu hình tốt nhất.” | Không hợp lệ cho credentials mode include. |
| “ACAO exact origin không cần ACAC.” | Với include, browser cần ACAC `true` phù hợp. |
| “`Access-Control-Allow-Credentials: false` là lệnh từ chối chuẩn.” | Chỉ giá trị `true` có ý nghĩa cho phép; có thể bỏ header. |
| “`True` và `true` tương đương.” | ACAC phải có giá trị `true` chính xác. |
| “Cùng domain cha thì có thể dùng ACAO domain cha.” | ACAO phải khớp serialized origin. |
| “Có thể gửi nhiều ACAO ngăn dấu phẩy.” | Không; một origin cụ thể hoặc wildcard hợp lệ. |
| “Origin trong browser không giả được nên server coi nó là credential.” | Client ngoài browser có thể tự đặt header. |
| “Cho ACAO null mặc định an toàn.” | Opaque origins có thể cùng serialize thành null. |
| “Bearer Authorization tự động nghĩa là Fetch include.” | Token header và credentials mode là hai vấn đề phải xét riêng. |
| “ACAH Authorization nghĩa token hợp lệ.” | Chỉ cho phép tên header ở preflight; backend kiểm tra token. |
| “SameSite=Lax nghĩa không bao giờ gửi cross-origin.” | Có thể cross-origin **nhưng same-site** và cookie vẫn phù hợp. |
| “SameSite=None luôn ép browser gửi third-party cookie.” | Privacy/partitioning rules vẫn có thể chặn. |
| “Cookie được chia theo port giống SOP.” | Cookie scope không sử dụng port như origin. |
| “HttpOnly ngăn browser gửi cookie.” | HttpOnly ngăn JS đọc qua document.cookie; browser vẫn có thể gửi. |
| “Expose Set-Cookie sẽ cho JS đọc session ID.” | Set-Cookie vẫn forbidden response-header name. |
| “CORS chặn được mọi CSRF.” | Request có thể gây side effect dù browser không cho đọc response. |
| “OPTIONS đạt thì PUT đã cập nhật DB.” | Preflight là hỏi policy; PUT chính có thể chưa gửi. |
| “401 sau OPTIONS pass là lỗi CORS.” | Có thể là authentication failure của actual request. |
| “403 sau OPTIONS pass là lỗi ACAO.” | Có thể do authorization; đọc status nếu CORS hợp lệ. |
| “`Vary: Origin` bảo vệ dữ liệu tài khoản.” | Vary chỉ giúp cache chọn variant, không thay auth/quyền. |
| “Access-Control-Max-Age giữ session trong 10 phút.” | Nó cache preflight, không điều khiển session TTL. |
| “No-cors sửa credentialed CORS.” | Opaque response không cho JS đọc body/status thật. |
| “Curl gọi thành công chứng minh browser sẽ có cookies.” | Curl không áp dụng Fetch credentials/cookie policy giống browser. |
| “HTTP/3 bỏ quy tắc ACAC.” | CORS semantics không phụ thuộc HTTP version. |
| “Fetch reject nghĩa POST chắc chắn chưa chạy.” | Side effect có thể đã xảy ra trước lỗi response. |

## 40. Bài tập tình huống và đáp án

**Tình huống 1 — Credentials mode mặc định.** Trang `https://app.example.test` gọi API `https://api.example.test` bằng `fetch(url)`. Cookie của API có tự gửi không?

**Đáp án:** **Không mặc định**; Fetch có mode `same-origin`, còn API ở origin khác. Nếu API dùng cookie, cần chọn `include` và đáp ứng cookie/CORS policies.

**Tình huống 2 — Cùng site khác origin.** `https://app.example.test` và `https://api.example.test` có thể same-site. Có cần CORS cho Fetch cross-origin không?

**Đáp án:** **Có**. Same-site không loại bỏ ranh giới origin.

**Tình huống 3 — Wildcard.** `credentials: 'include'` nhận ACAO `*` và ACAC `true`. Đọc body được không?

**Đáp án:** **Không**. ACAO wildcard không hợp lệ cho credentials mode include.

**Tình huống 4 — ACAC vắng.** ACAO khớp exact origin, nhưng server không trả ACAC trên response mà request mode là include. Kết quả?

**Đáp án:** **Browser từ chối CORS response** nếu thiếu ACAC `true` cần thiết.

**Tình huống 5 — ACAC viết hoa.** Response có `Access-Control-Allow-Credentials: True`. Có tương đương `true` không?

**Đáp án:** **Không**. Giá trị cho phép là `true` chính xác.

**Tình huống 6 — Token bearer.** JS gắn `Authorization: Bearer ...` vào request. Có thể suy `credentials: 'include'` không?

**Đáp án:** **Không**. Header Authorization do ứng dụng gắn và credentials mode cần xét riêng.

**Tình huống 7 — GET với Authorization.** Vì sao GET cross-origin có thể preflight?

**Đáp án:** `Authorization` không CORS-safelisted request header, dù GET là safelisted method.

**Tình huống 8 — Cookie GET.** GET cross-origin `credentials: 'include'` với headers thông thường, cookie hợp lệ. Có chắc browser gửi OPTIONS không?

**Đáp án:** **Không.** Cookie/credentials mode một mình không làm preflight bắt buộc.

**Tình huống 9 — OPTIONS không cookie.** Preflight cho PUT có ACAC nhưng không Cookie. Đó là lỗi?

**Đáp án:** **Không** trong mô hình preflight thông thường. OPTIONS hỏi CORS policy, actual PUT mới mang cookie khi được phép.

**Tình huống 10 — Auth filter 401.** OPTIONS bị 401 vì không có session cookie, PUT chưa xuất hiện. Nên làm gì?

**Đáp án:** Cấu hình CORS/security filter xử lý preflight đúng thứ tự, **không bỏ auth trên PUT**.

**Tình huống 11 — Preflight pass, PUT 403.** Đây có phải preflight sai?

**Đáp án:** **Không nhất thiết**. Có thể auth/authorization từ chối request chính; kiểm tra actual status và response.

**Tình huống 12 — Sai origin.** Browser gửi `Origin: https://app.example.test` nhưng ACAO là `https://example.test`. Hợp lệ không?

**Đáp án:** **Không**. Origin phải khớp scheme/host/port hiệu dụng.

**Tình huống 13 — Port.** Frontend `localhost:5173` gọi `localhost:8080` có cần cấu hình CORS không?

**Đáp án:** **Có** khi browser gọi trực tiếp cross-origin; khác port nghĩa là khác origin.

**Tình huống 14 — Cookie và port.** Cookie cho localhost có tự phân biệt theo port như SOP không?

**Đáp án:** **Không**. Cookie scope không dựa vào port như origin; cần kiểm tra Domain/Path/attributes.

**Tình huống 15 — SameSite Lax.** HTTPS sibling subdomains dùng cookie SameSite=Lax có thể gửi cookie cross-origin không?

**Đáp án:** **Có thể**, nếu request vẫn same-site và các điều kiện scope/`credentials: 'include'` khác phù hợp. CORS vẫn cần.

**Tình huống 16 — Third-party cookie.** API có ACAO exact và ACAC đúng nhưng browser chặn third-party cookie. ACAC có ép gửi không?

**Đáp án:** **Không.** Browser privacy/cookie policy độc lập.

**Tình huống 17 — SameSite=None.** Dùng `SameSite=None; Secure` có bảo đảm cookie cross-site luôn gửi?

**Đáp án:** **Không**. Browser có thể chặn hoặc phân vùng third-party cookies.

**Tình huống 18 — HttpOnly.** Cookie có HttpOnly nhưng request Fetch include vẫn có Cookie. Có mâu thuẫn không?

**Đáp án:** **Không**. HttpOnly ngăn JS đọc cookie qua document.cookie, không ngăn browser gửi request phù hợp.

**Tình huống 19 — Set-Cookie.** Login response có Set-Cookie, JS đọc `response.headers.get('Set-Cookie')` là null. Cookie chắc chắn chưa lưu?

**Đáp án:** **Không thể kết luận**. Set-Cookie là forbidden response-header; kiểm tra cookie store và blocked reasons.

**Tình huống 20 — ACEH wildcard.** Fetch include nhận `Access-Control-Expose-Headers: *`. Có đọc được Retry-After bằng wildcard không?

**Đáp án:** **Không theo wildcard semantics**. Liệt kê `Retry-After` tường minh.

**Tình huống 21 — ACAH wildcard.** Preflight credentialed PUT có `X-CSRF-Token` nhưng ACAH chỉ `*`. Có nên trông chờ tất cả header names được phép?

**Đáp án:** **Không** với credentials mode include. Khai báo `Content-Type, X-CSRF-Token` cụ thể.

**Tình huống 22 — CSRF.** Form POST cross-site có thể được gửi dù server không cấp ACAO. CORS đã bảo vệ side effect chưa?

**Đáp án:** **Chưa**. Backend cần xác minh CSRF và quyền, phối hợp cookie policy.

**Tình huống 23 — Sibling subdomain bị chiếm quyền.** Có nên tin mọi `*.example.test` khi dùng credentialed CORS?

**Đáp án:** **Không**. Cần exact-origin allowlist hoặc mô hình xác minh tenant chặt chẽ.

**Tình huống 24 — Origin null.** Server muốn cho `Origin: null` với ACAC true. Rủi ro?

**Đáp án:** Opaque origins khác nhau có thể serialize `null`; quyền đọc có thể mở rộng ngoài ý muốn.

**Tình huống 25 — Thiếu Origin.** Server nhận GET không có Origin, có thể suy request same-origin đáng tin cậy không?

**Đáp án:** **Không**. Có thể do loại request hoặc client ngoài browser.

**Tình huống 26 — Client Java.** Java HttpClient đọc body dù server thiếu ACAO. Đây là lỗi browser CORS?

**Đáp án:** **Không**. Java client ngoài browser không thực thi SOP/CORS của browser.

**Tình huống 27 — HTTP 401.** Fetch include đọc status 401 nhờ ACAO/ACAC đúng. Có chứng minh session đã hợp lệ?

**Đáp án:** **Không**. CORS thành công, nhưng authentication thất bại.

**Tình huống 28 — Cache.** Response tài khoản có `Vary: Origin` nhưng được public cache theo URL. Có đủ bảo mật không?

**Đáp án:** **Không**. Vary chỉ phân biệt origin; dữ liệu riêng cần cache controls và phân quyền riêng.

**Tình huống 29 — Max-Age.** `Access-Control-Max-Age: 600` nghĩa cookie sống thêm 600 giây?

**Đáp án:** **Không**. Nó chỉ gợi ý cache kết quả CORS preflight.

**Tình huống 30 — Redirect.** Cookie được gửi đến API A rồi redirect sang API B. Có chắc B nhận cookie của A không?

**Đáp án:** **Không**. Cookie scope, redirect, credentials và browser policies quyết định.

**Tình huống 31 — Fetch reject sau POST.** Có chắc server chưa tạo đơn?

**Đáp án:** **Không**. Backend có thể đã thực hiện side effect; xác minh outcome/idempotency trước khi retry.

**Tình huống 32 — HTTP/2.** `:authority: api.example.test` và `origin: https://app.example.test` có nghĩa gì?

**Đáp án:** `:authority` mô tả host đích, `Origin` mô tả nguồn khởi tạo. HTTP/2 không thay CORS semantics.

## 41. Checklist triển khai credentialed CORS an toàn

1. **Xác định source origin chính xác**: scheme, host, port hiệu dụng.
2. **Phân biệt same-site và same-origin** khi frontend/API ở sibling subdomains.
3. **Chọn credentials mode**: `omit`, mặc định `same-origin` hay `include` theo nhu cầu thật.
4. **Không dùng `credentials: 'same-site'`**: Fetch không hỗ trợ giá trị đó.
5. **Chỉ bật `include` khi ứng dụng cần browser-managed credentials cross-origin**; không dùng như tùy chọn mặc định cho mọi public API.
6. **Với include, ACAO phải là origin cụ thể hợp lệ**, không phải `*`.
7. **Với include, trả ACAC giá trị `true` chính xác**, không `True`/`false`.
8. **Không phản chiếu Origin tùy ý** cùng ACAC true; dùng exact-origin allowlist.
9. **Không mặc định cho `Origin: null` hoặc thiếu Origin** như trường hợp trusted.
10. **Không nhầm Authorization header với Fetch credentials mode**; bearer token vẫn cần server xác minh.
11. **Xem cookie Domain/Path/expiry/Secure/HttpOnly/SameSite**, đặc biệt ở HTTPS subdomains.
12. **Xem third-party-cookie blocking và partitioning** trước khi kết luận ACAO/ACAC đã sai.
13. **Nhớ cookie scope không dựa trên port giống SOP**, quan trọng trong localhost debugging.
14. **Không dùng Set-Cookie trong Response.headers để kiểm tra lưu cookie**; xem DevTools cookie store.
15. **Nếu request cần preflight**, đọc `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`.
16. **Cho preflight response ACAO/ACAC và ACAM/ACAH phù hợp**, không yêu cầu session cookie ở OPTIONS thông thường.
17. **Khai báo methods/header names cụ thể khi credentials include**, tránh dựa vào wildcard ACAM/ACAH.
18. **Không mặc định ACAH `*` cho phép Authorization**; khai báo rõ nếu cần.
19. **Request chính phải được auth, authorization và CSRF validation**, kể cả sau preflight đạt.
20. **Actual response phải có ACAO/ACAC phù hợp**, bao gồm `401`, `403`, `429` và `5xx` khi frontend cần đọc.
21. **Phân biệt `401`/`403` với CORS failure**; đừng mở quyền để chữa lỗi auth.
22. **Expose response headers cần thiết bằng ACEH**; không dựa vào wildcard với include.
23. **Không kỳ vọng expose Set-Cookie**; đó là forbidden response-header name.
24. **Cấu hình `Vary: Origin` khi ACAO thay đổi theo Origin**, nhưng không dùng Vary thay auth/cache privacy.
25. **Dùng `Cache-Control` bảo vệ dữ liệu tài khoản** khỏi shared caching không phù hợp.
26. **Phân biệt preflight cache và HTTP response cache**, không gán Max-Age vào session TTL.
27. **Kiểm tra redirect chain và domain scope** trước khi giả định cookie/Authorization được giữ nguyên.
28. **Kiểm thử gateway, security filter và controller**, bao gồm lỗi mà controller không phát.
29. **Dùng browser DevTools kiểm tra Cookie blocked reasons và CORS**, không dựa riêng vào curl/Java.
30. **Không dùng `mode: 'no-cors'` để vượt CORS**; opaque response không cho đọc body/status.
31. **Không retry POST/PUT mù quáng sau CORS/network error**, vì side effect có thể xảy ra.
32. **Giữ API contract và HTTP semantics đúng** qua URL, method, headers, body, status, cache và HTTP versions.

**Kết luận:** **`Access-Control-Allow-Credentials: true` là lời công bố của server để browser cho phép JavaScript đọc credentialed CORS response trong điều kiện thích hợp**, không phải công tắc buộc browser gửi cookie hoặc chứng nhận session hợp lệ. Với `credentials: 'include'`, cần **ACAO khớp một origin cụ thể và ACAC đúng `true`**; wildcard ACAO không hợp lệ. Cookie còn phải thỏa **Domain/Path/Secure/SameSite/privacy policies**, preflight thông thường **không mang credentials**, và request chính vẫn phải vượt qua **authentication, authorization, CSRF protection**. Hiểu đúng các tầng này giúp xử lý login, API tài khoản, caching, redirect, lỗi 401/403 và lỗi CORS trên HTTP client–server an toàn.

### Tài liệu tham khảo

- [WHATWG Fetch Standard — Credentials mode](https://fetch.spec.whatwg.org/#concept-request-credentials-mode): định nghĩa `omit`, `same-origin` và `include`.
- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): ACAO/ACAC, wildcard, preflight và browser CORS checks.
- [WHATWG Fetch Standard — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): OPTIONS, credentials và kiểm tra policy method/headers.
- [WHATWG Fetch Standard — CORS-exposed header-name list](https://fetch.spec.whatwg.org/#cors-exposed-header-name-list): wildcard ACEH theo credentials mode.
- [WHATWG Fetch Standard — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): Set-Cookie không được JavaScript đọc.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): serialized origin scheme/host/port.
- [RFC 6265bis — HTTP State Management Mechanism](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html): cookie attributes và chính sách gửi cookie.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, request/response headers và HTTP status.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Vary, Cache-Control, private và no-store.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): credentials mode của Fetch.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials): cú pháp và credentialed CORS response.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, cookie/credentials và hướng dẫn gỡ lỗi.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Domain, Path, SameSite, Secure, HttpOnly và Partitioned.
- [MDN — XMLHttpRequest.withCredentials](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/withCredentials): credentials trong XHR.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): xử lý CORS trong Spring Security filter chain.
