# CORS, CSRF và xác thực: ba phạm vi bảo vệ khác nhau

Một người dùng đã đăng nhập vào `https://bank.example.test` bằng cookie phiên. Trong một tab khác, họ mở website không đáng tin `https://attacker.example.org`. Website này không được phép đọc số dư qua CORS, nhưng liệu nó có thể khiến browser gửi yêu cầu chuyển tiền?

Ngược lại, nếu một backend cấu hình:

```http
Access-Control-Allow-Origin: https://partner.example.org
Access-Control-Allow-Credentials: true
```

thì có nghĩa website đối tác được phép **đọc credentialed response** từ browser trong những điều kiện phù hợp. Điều đó **không có nghĩa** server đã xác minh đúng người dùng, người dùng có quyền chuyển tiền, hay request vừa gửi không phải CSRF.

Đây là ba ranh giới cần phân biệt:

1. **CORS**: Khi JavaScript chạy ở một *origin* khác gọi HTTP API, **browser có cho nó đọc response hay cho gửi request cần preflight hay không?**
2. **CSRF protection**: Một request mang **credentials mà browser tự đính kèm**, như session cookie, có thực sự được tạo trong luồng hành động tin cậy chứ không bị website khác lợi dụng không?
3. **Authentication/authorization**: **Ai đang gọi?** Credential/session/token có hợp lệ không? Và **người đó có quyền** thao tác tài nguyên cụ thể hay không?

Bài học thuộc chương **Nguồn gốc và CORS** của mô-đun **HTTP request–response fundamentals**. Ta sẽ đi theo toàn bộ hành trình **URL → origin/site → method → request headers/body → CORS preflight → cookie/token → HTTP status → response headers/body → cache/redirect/transport**, với ví dụ JavaScript, Spring Security, `curl`, Mermaid và bài tập có đáp án.

> **Ý chính:** **CORS không phải authentication**, **CORS không phải CSRF protection**, và **CSRF token không thay authorization**. Ba cơ chế thường phải phối hợp trong hệ thống có browser và đăng nhập bằng cookie.

## 1. Một bảng đặt đúng câu hỏi bảo vệ

| Cơ chế | Câu hỏi trọng tâm | Tài sản/ranh giới chính | Ví dụ |
|---|---|---|---|
| **Same-Origin Policy (SOP)** | Script ở origin A có được truy cập dữ liệu của origin B không? | Ranh giới dữ liệu giữa origins trong browser | Script không được tự đọc response cross-origin nếu thiếu permission |
| **CORS** | Server có cho browser chia sẻ cross-origin response, và cho method/header names dự kiến qua preflight không? | Browser response visibility và preflight policy | ACAO/ACAC/ACAM/ACAH |
| **CSRF protection** | Request thay đổi trạng thái dùng ambient credentials có được khởi tạo từ luồng tin cậy không? | Ý định/nguồn thực hiện state-changing action | CSRF token, Origin checks, SameSite, Fetch Metadata |
| **Authentication** | Credential chứng minh danh tính hoặc phiên nào? | Danh tính request/user | Xác minh session cookie, bearer token, HTTP auth |
| **Authorization** | Danh tính này được thao tác tài nguyên này không? | Quyền truy cập theo đối tượng/chức năng | User A không sửa đơn hàng của user B |
| **Input validation** | Dữ liệu, method, content type, precondition hợp lệ không? | Tính đúng đắn của xử lý | 400/415/422/412 |
| **HTTP cache policy** | Response có được lưu/tái sử dụng cho client khác không? | Cách chia sẻ representation | Cache-Control, Vary, ETag |

Điểm thường bị nhầm là **authentication không đủ để chống CSRF**: chính vì browser có thể tự đính kèm cookie xác thực, một trang độc hại có thể cố lợi dụng phiên đăng nhập đó. Ngược lại, **CSRF token hợp lệ không phải quyền admin**; server vẫn phải kiểm tra authorization.

### Chọn lớp bảo vệ theo mối đe dọa

| Đe dọa | Lớp kiểm soát quan trọng |
|---|---|
| Website khác muốn đọc JSON tài khoản qua Fetch | SOP/CORS, auth, cookie policy |
| Website khác dụ browser gửi POST gây side effect với session cookie | CSRF protection + auth/authorization |
| Không có session/token nhưng gọi API riêng tư | Authentication |
| Có session user A nhưng truy cập dữ liệu user B | Object-level authorization |
| Website đã được CORS cho phép nhưng bị XSS | XSS mitigation, CSP, auth/authorization; CORS không ngăn script cùng origin bị xâm nhập |
| Dữ liệu user A bị CDN trả nhầm user B | HTTP cache isolation/Cache-Control và auth |

## 2. URL, origin và site: ba khái niệm liên quan nhưng khác nhau

Với URL HTTP(S), **origin** là:

> **(scheme, hostname, effective port)**.

Path, query và fragment **không** thuộc origin. **Site** thường được xác định từ scheme và registrable domain theo quy tắc schemeful same-site của browser.

| Trang nguồn | API đích | Same-origin? | Same-site thông thường? |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | Có | Có |
| `https://app.example.test` | `https://app.example.test:443` | Có | Có |
| `https://app.example.test` | `https://api.example.test` | **Không** | Có thể có |
| `https://app.example.test` | `https://partner.example.org` | **Không** | Không |
| `https://app.example.test` | `http://app.example.test` | **Không** | Có thể khác do scheme |
| `http://localhost:5173` | `http://localhost:8080` | **Không** | Thường được coi same-site theo các quy tắc tương ứng |
| `https://app.example.test` | `https://app.example.test:8443` | **Không** | Có thể có |

**CORS xét origin; SameSite cookie policy xét site.** Hai HTTPS subdomain có thể **same-site nhưng cross-origin**, vì vậy browser Fetch vẫn áp dụng CORS khi trang `app.example.test` gọi `api.example.test`.

### Hình dung trên URL

```text
https://api.example.test:8443/v1/orders/42?expand=items#section
-----   ----------------   ----  ---------------- ----------------
scheme       hostname      port        path          query

Origin: https://api.example.test:8443
```

```js
const a = new URL('https://app.example.test/dashboard?tab=1');
const b = new URL('https://api.example.test/v1/orders');
console.log(a.origin); // https://app.example.test
console.log(b.origin); // https://api.example.test
console.log(a.origin === b.origin); // false
```

Không dùng “cùng tên miền cha” như một bằng chứng đủ để đặt ACAO wildcard hoặc tin tưởng mọi subdomain: sibling subdomains, tenant domains và staging có thể có mức độ tin cậy khác nhau.

## 3. SOP là mặc định, CORS là cơ chế cho phép chia sẻ có kiểm soát

Browser giữ ranh giới origin để một script ở website A không tùy ý đọc dữ liệu HTTP từ website B. **CORS** là cơ chế do server tham gia để chỉ rõ khi nào một browser có thể chia sẻ cross-origin response.

Ví dụ trang:

```text
Frontend: https://app.example.test
API:      https://api.example.test
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/profile');
console.log(response.status);
console.log(await response.json());
```

Browser gửi request có `Origin` phù hợp:

```http
GET /v1/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*

```

Server cho phép browser chia sẻ response với frontend:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json
Cache-Control: private, no-store

{"displayName":"Người dùng"}
```

Nếu mọi điều kiện CORS tương ứng đạt, JavaScript có thể đọc status/body. Nhưng **server không xác thực user nhờ ACAO**: nếu endpoint phải riêng tư, authentication/authorization vẫn phải kiểm tra độc lập.

### Hai giai đoạn cần tách

- **Request gửi được hay không**: một số cross-origin requests gửi trực tiếp; một số cần preflight.
- **Response đọc được hay không**: browser kiểm tra CORS trên actual response phù hợp.

Vì vậy một HTTP request **có thể đã được gửi và xử lý**, nhưng response bị browser chặn không cho JavaScript đọc. Đây là lý do **CORS không phải cơ chế bảo vệ duy nhất chống CSRF**.

## 4. Threat model 1: website khác muốn đọc response tài khoản

Giả sử user đăng nhập API `https://bank.example.test` bằng session cookie. Website độc hại:

```js
// Script trên https://attacker.example.org
const response = await fetch('https://bank.example.test/account/balance', {
  credentials: 'include'
});
const data = await response.json();
console.log(data);
```

Server **không cấp credentialed CORS permission** cho attacker origin. Nếu actual response không có ACAO phù hợp, browser **không cho script đọc balance response**.

**Tuy nhiên:** browser có gửi cookie hay không còn tùy credentials mode, `SameSite`, cookie scope, expiry và privacy policy. Một request có thể đến backend; việc JavaScript không đọc được response là một câu chuyện khác với việc server nhận request hay không.

### CORS sai có thể làm lộ dữ liệu

Một cấu hình nguy hiểm là **phản chiếu Origin bất kỳ** rồi cho phép credentials:

```http
Access-Control-Allow-Origin: https://attacker.example.org
Access-Control-Allow-Credentials: true
```

Nếu attacker script có thể gửi credentialed request với cookie hợp lệ theo chính sách browser và server phản hồi nội dung riêng tư, browser có thể cho phép script đó **đọc dữ liệu người dùng**. Do vậy exact-origin allowlist phải được lựa chọn theo trust model, không phản chiếu mọi Origin vô điều kiện.

### Trường hợp ACAO wildcard

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

không cho phép browser đọc response với Fetch **credentials mode `include`**: wildcard ACAO không hợp lệ cho mode đó. Không dựa vào hành vi này để bảo vệ API; còn nhiều kiểu client/request và rủi ro khác.

## 5. Threat model 2: website khác chỉ muốn gây side effect

Website tấn công **không cần đọc response** nếu mục tiêu là thay đổi một setting hoặc tạo giao dịch.

Ví dụ mô phỏng một trang HTML ngoài origin:

```html
<!-- Mô phỏng để hiểu CSRF; không dùng để tấn công hệ thống thực. -->
<form method="post" action="https://bank.example.test/account/preferences">
  <input name="emailNotifications" value="off">
  <button type="submit">Gửi</button>
</form>
```

Nếu backend:

1. Nhận form POST tại route đó,
2. Browser gửi session cookie theo cookie policy,
3. Backend chỉ kiểm tra “cookie hợp lệ” mà không xác minh request là hành động tin cậy,

thì **side effect có thể xảy ra**. Website tấn công vẫn **không nhất thiết đọc được response** do SOP/CORS.

### Điểm then chốt

**CORS không cấm browser gửi tất cả request cross-origin.** HTML forms, navigations, images và một số requests khác có quy tắc riêng; nhiều loại request có thể **không có CORS preflight**. Do đó:

> “Website bên ngoài không được ACAO” **không có nghĩa** “server sẽ không bao giờ nhận request gây side effect”.

Đây là lý do có **CSRF protection** độc lập: kiểm tra bằng chứng request xuất phát từ luồng hợp lệ của người dùng, và không đặt thao tác thay đổi trạng thái trên những endpoints dễ bị kích hoạt vô ý.

### Đừng giả định ví dụ luôn thành công

Cookie `SameSite=Lax/Strict` thường hạn chế cookie trong nhiều cross-site contexts; `SameSite=None`, dạng navigation, chính sách browser và các thuộc tính khác quyết định cookie có được gửi không. Ví dụ chỉ cho thấy **CORS một mình không phải hàng rào CSRF**, không khẳng định mọi cross-site POST luôn mang cookie.

## 6. Thí nghiệm tư duy: CORS fail nhưng backend đã ghi dữ liệu

```mermaid
sequenceDiagram
    participant A as Trang bên ngoài
    participant B as Browser
    participant S as API Server
    A->>B: Kích hoạt form POST
    B->>S: POST + session cookie nếu cookie policy cho phép
    S->>S: Xác minh session, thiếu CSRF check
    S->>S: Có thể ghi thay đổi vào DB
    S-->>B: HTTP 200, không ACAO cho attacker
    Note over B,A: Browser không chia sẻ response cho script attacker
    Note over S: Side effect đã có thể xảy ra
```

**Hai câu hỏi độc lập:**

- **Server đã làm gì với HTTP request?** Đây là auth/authorization/CSRF/business semantics.
- **Browser cho JavaScript đọc response không?** Đây là SOP/CORS.

Với `fetch()` ở CORS mode, thiếu ACAO có thể làm Promise reject dù server đã xử lý. Với HTML form navigation, browser có thể điều hướng và hiển thị response theo quy tắc navigation; **không coi form navigation giống Fetch response-read API**. Mục tiêu CSRF là **side effect**, không phải đọc response.

## 7. Preflight không đồng nghĩa kiểm tra CSRF

Một request `PUT` JSON cross-origin:

```js
await fetch('https://api.example.test/account/preferences', {
  method: 'PUT',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': '<csrf-token>'
  },
  body: JSON.stringify({ emailNotifications: false })
});
```

Browser thông thường gửi **OPTIONS preflight** vì `PUT` và những request headers không safelisted:

```http
OPTIONS /account/preferences HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, x-csrf-token

```

Server có thể cho phép CORS policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Preflight chứng minh điều gì?

Chỉ rằng **browser được phép gửi request dự kiến theo CORS policy** trong điều kiện tương ứng. Preflight:

- **Không gửi body JSON nghiệp vụ**.
- **Không chứng minh user là ai**.
- Thông thường **không mang session cookie hoặc bearer token value**.
- `Access-Control-Request-Headers` chỉ nêu **tên request headers** dự kiến, không mang giá trị CSRF token.
- `Access-Control-Allow-Headers: X-CSRF-Token` **chỉ cho phép tên header**, không xác minh giá trị token.
- Có thể được browser cache qua `Access-Control-Max-Age` mà auth/CSRF checks trên actual request vẫn phải chạy mỗi lần.

### Actual PUT mới là nơi kiểm tra CSRF token

```http
PUT /account/preferences HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
X-CSRF-Token: <csrf-token>
Content-Type: application/json

{"emailNotifications":false}
```

Backend phải **so sánh CSRF token hợp lệ theo session/secret/thiết kế**, kiểm tra auth/authorization và validation trên request chính; không thể lấy response `204 OPTIONS` làm giấy phép thay đổi dữ liệu.

## 8. Authentication xác minh danh tính, authorization xác minh quyền

Authentication trả lời **“request gắn với danh tính nào?”**; authorization trả lời **“danh tính đó được làm gì trên resource này?”**.

Ví dụ:

```http
GET /v1/orders/481 HTTP/1.1
Host: api.example.test
Cookie: sid=<session-for-user-A>

```

Backend xác thực được **user A**. Nhưng đơn `481` có thể thuộc **user B**. Nếu backend chỉ cần session hợp lệ rồi trả đơn, đó là lỗi **broken object-level authorization**; CORS hay CSRF token không sửa được.

### Các phản hồi thường gặp

| Tình trạng | HTTP status có thể phù hợp | Ghi chú |
|---|---|---|
| Không có/không hợp lệ authentication credentials | `401 Unauthorized` | Với HTTP authentication, `WWW-Authenticate` theo semantics/scheme |
| User đã xác thực nhưng không có quyền | `403 Forbidden` | Authn pass, authz fail |
| Muốn ẩn resource không được phép truy cập | `404 Not Found` có thể được chọn | Không tiết lộ tồn tại tài nguyên |
| Session hợp lệ nhưng CSRF token thiếu/sai | Thường `403 Forbidden` | Framework/API contract quyết định |
| Method không hỗ trợ | `405 Method Not Allowed` | `Allow` là HTTP semantics, không phải ACAM |
| Content-Type không hỗ trợ | `415 Unsupported Media Type` | Không phải CORS error |
| ETag precondition không khớp | `412 Precondition Failed` | Khác CSRF |

**Không có một “HTTP status CORS” cố định.** Browser thường biến CORS failure thành lỗi mà JavaScript không có `Response` để đọc. `401`, `403` và `412` là **response status thật** do server quyết định; muốn frontend cross-origin đọc chúng, actual error response cũng cần CORS headers phù hợp.

## 9. Đường đi đầy đủ của một request có cookie và CSRF token

```mermaid
flowchart TD
    J["JS gọi PUT JSON với credentials include"] --> B["Browser xác định target origin, cookie policy"]
    B --> P["OPTIONS preflight nếu cần"]
    P --> PC{"CORS preflight policy hợp lệ?"}
    PC -->|"Không"| PX["Không gửi actual PUT"]
    PC -->|"Có"| R["Browser gửi actual PUT + Cookie nếu hợp lệ"]
    R --> AU{"Authentication hợp lệ?"}
    AU -->|"Không"| E401["401 hoặc auth error theo API"]
    AU -->|"Có"| CS{"CSRF check hợp lệ?"}
    CS -->|"Không"| E403["403 / CSRF error"]
    CS -->|"Có"| AZ{"Authorization cho resource?"}
    AZ -->|"Không"| E403
    AZ -->|"Có"| VA{"Validation, state, precondition?"}
    VA -->|"Không"| ER["400 / 409 / 412 / 422 ..."]
    VA -->|"Có"| OK["Thực thi nghiệp vụ; 2xx/3xx/4xx/5xx phù hợp"]
    E401 --> F["Actual response: ACAO/ACAC theo trusted origin"]
    E403 --> F
    ER --> F
    OK --> F
    F --> CC{"Browser actual CORS check đạt?"}
    CC -->|"Có"| RESP["JS nhận Response: status/headers/body"]
    CC -->|"Không"| FAIL["JS không đọc được response"]
```

**Trình tự minh họa** có thể khác tùy framework: CORS filters, authentication middleware, CSRF checks và authorization có thể chạy theo thứ tự riêng. Nhưng **tất cả kiểm tra nghiệp vụ/bảo mật cần thiết phải được thực hiện**, không được lược bỏ chỉ vì preflight cache còn hợp lệ.

### Hai phản hồi khác nhau cho cùng URL

Khi user không đăng nhập:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Authentication required","status":401}
```

Khi user đăng nhập nhưng thiếu CSRF token:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"CSRF validation failed","status":403}
```

Cả hai có thể **vượt qua CORS** và được JS đọc status, nhưng hành động bị **server từ chối vì lý do khác**. Không mở CORS để “chữa” hai lỗi này.

> **Lưu ý về HTTP `401`:** Ví dụ `401` rút gọn ở trên tập trung vào CORS và authentication. Theo RFC 9110, server phát `401 Unauthorized` cần gửi ít nhất một `WWW-Authenticate` challenge áp dụng được cho target resource khi sử dụng HTTP authentication (chẳng hạn `WWW-Authenticate: Bearer realm="api"` nếu endpoint thực sự hỗ trợ Bearer). Với ứng dụng đăng nhập bằng session/form, backend có thể lựa chọn login redirect hoặc một HTTP authentication/error contract thích hợp; không sao chép một response `401` thiếu challenge như mẫu hoàn chỉnh.

## 10. Cookie session: vì sao phát sinh rủi ro CSRF?

Một server có thể tạo phiên đăng nhập:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"signedIn":true}
```

Trong những request tiếp theo, **browser có thể tự gắn cookie** khi target URL và cookie policies phù hợp. Ứng dụng không cần tự đặt header `Cookie`; thực tế browser JavaScript bị hạn chế không được tự tùy tiện thiết lập `Cookie` request header.

### Các thuộc tính cần nhớ

| Cookie attribute | Tác dụng chính | Giới hạn |
|---|---|---|
| **`Secure`** | Giới hạn gửi cookie qua kênh an toàn theo quy tắc browser | Không thay TLS validation/HTTPS enforcement |
| **`HttpOnly`** | Ngăn JS đọc cookie qua `document.cookie` | Không ngăn browser tự đính kèm cookie |
| **`SameSite=Strict`** | Hạn chế cookie trong cross-site contexts | Không chặn requests từ sibling origin cùng site |
| **`SameSite=Lax`** | Hạn chế cross-site subresource requests; cho phép một số top-level navigations phù hợp | Không phải biện pháp CSRF duy nhất |
| **`SameSite=None`** | Cho phép cookie trong một số cross-site contexts | Thường đòi `Secure`, còn chịu third-party-cookie policies |
| **`Domain`** | Mở rộng hoặc giới hạn hostname scope | Không phân vùng theo port như SOP |
| **`Path`** | Phạm vi path dùng để gửi cookie | Không phải một ranh giới an ninh toàn diện |
| **`Max-Age`/`Expires`** | Tuổi thọ cookie | Không phải `Access-Control-Max-Age` preflight |
| **`Partitioned`** | Cookie được phân vùng khi browser hỗ trợ | Không thay CORS hoặc CSRF validation |

**Không có thuộc tính nào trong bảng tự thay authentication, authorization và CSRF defense đầy đủ**.

### Host-only và Domain cookie

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

Khi do `api.example.test` phát mà **không có `Domain`**, cookie thông thường là **host-only**. Nếu dùng:

```http
Set-Cookie: sid=abc; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
```

cookie có scope rộng hơn tới các subdomains phù hợp. Mở rộng Domain chỉ khi thực sự cần: sibling subdomains không đáng tin có thể tạo rủi ro cookie injection/tossing hoặc tương tác khác. Cookie scope không được xác định từ origin đầy đủ giống CORS.

## 11. SameSite và CORS bảo vệ những chiều khác nhau

Hai cặp URL:

```text
Trang: https://app.example.test
API:   https://api.example.test

Cross-origin: có
Same-site: thông thường có (schemeful site)
```

và:

```text
Trang: https://attacker.example.org
API:   https://api.example.test

Cross-origin: có
Cross-site: thông thường có
```

Với cặp đầu, cookie dành cho `api.example.test` có `SameSite=Lax`/`Strict` **có thể vẫn được gửi** nếu request là same-site và thỏa scope, credentials mode, browser policy. Với cặp thứ hai, cookie Lax/Strict thông thường **không đi theo cross-site Fetch subresource**.

### Fetch mặc định không tương đương SameSite

```js
// Trang chạy ở https://app.example.test
await fetch('https://api.example.test/account/me');
```

Fetch mặc định sử dụng `credentials: 'same-origin'`: mặc dù request **same-site**, nó là **cross-origin**, nên browser-managed cookie thường không tự đi theo mặc định. Nếu API hỗ trợ cookie session cross-origin:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Browser mới được phép cân nhắc gửi cookie theo policy. **`credentials: 'include'` không buộc browser bỏ qua `SameSite` hoặc third-party-cookie blocking**.

### Một website cùng site chưa chắc đáng tin

Giả sử website `https://user-content.example.test` cho phép users tự đăng HTML/JavaScript. Nó có thể **same-site** với API nhưng **khác origin**. Cookie SameSite có thể không chặn một số requests đến API từ website đó. Vì vậy chính sách **CSRF/Origin allowlist** cần phân biệt origins tin cậy, không xem mọi subdomain cùng site là trusted.

### Trường hợp Lax không được đơn giản hóa

Một số browser khi không có thuộc tính SameSite có các behavior mặc định và ngoại lệ tương thích, ví dụ thời gian ngắn cho một số top-level POST navigations. Không dựa vào khẩu quyết “mọi cookie Lax đều an toàn trước mọi POST” để bỏ CSRF tokens.

## 12. Bearer token: có phải luôn cần CSRF token?

Một ứng dụng có thể dùng bearer token do JavaScript tự gắn:

```js
const response = await fetch('https://api.example.test/orders', {
  method: 'POST',
  credentials: 'omit',
  headers: {
    Authorization: 'Bearer <access-token>',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
```

Nếu **chỉ** chấp nhận một bearer token được ứng dụng **chủ động gắn**, không có ambient cookies/HTTP auth tương tự, một website tấn công từ origin khác **không thể tự khiến browser gắn token mà nó không biết**. Khi đó **rủi ro CSRF truyền thống giảm đáng kể**; API có thể dùng chiến lược bảo vệ khác, không nhất thiết áp dụng synchronizer CSRF token cho mọi stateless bearer endpoint.

Nhưng **đừng suy “JWT = không có CSRF”**:

- Nếu token được lưu trong **cookie và browser tự gửi**, request vẫn có thể chịu CSRF threat.
- Nếu ứng dụng dùng đồng thời **session cookies và bearer tokens**, phải xem endpoint thực sự chấp nhận credential nào.
- Nếu browser có HTTP Basic/Digest auth hoặc client certificates tự đính kèm, cũng cần đánh giá ambient credentials.
- Nếu attacker khai thác **XSS** và lấy token từ JS-accessible storage, đó là mối đe dọa khác mà CORS/CSRF tokens có thể không chống được.
- Token cần được backend kiểm tra signature, expiry, audience, issuer, scope, resource permissions.

### `Authorization` thường gây preflight, nhưng không phải “CSRF protection”

`Authorization` không thuộc CORS-safelisted request header names, nên cross-origin Fetch thường hỏi preflight. **Preflight là một lớp browser policy hữu ích**, nhưng không thay validation/auth trên backend và không phải biện pháp CSRF duy nhất cho mọi thiết kế.

### Một câu kết luận chính xác

**Nhu cầu CSRF protection phụ thuộc vào việc browser có thể tự đính kèm credential được server chấp nhận hay không và cách side effects được kích hoạt** — không chỉ phụ thuộc tên công nghệ “JWT” hoặc “cookie”.

## 13. CORS request headers không phải authentication headers

Một preflight cho bearer API:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

```

Preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Đây là **cho phép tên request header Authorization**, không phải xác nhận bearer token.

Actual POST:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"productId":42,"quantity":1}
```

Backend mới kiểm tra token, quyền tạo order, product tồn tại, inventory và business invariants. `Access-Control-Allow-Headers: Authorization` **không thay việc xác minh token**.

### Phân biệt ba hướng của CORS header

| Header | Đặt ở request/response | Chức năng |
|---|---|---|
| `Origin` | Browser request | Source origin |
| `Access-Control-Request-Method` | Preflight request | Method dự kiến |
| `Access-Control-Request-Headers` | Preflight request | Tên headers dự kiến |
| `Access-Control-Allow-Origin` | Response | Origin có thể được đọc response theo CORS |
| `Access-Control-Allow-Credentials` | Response | Điều kiện credentialed CORS response |
| `Access-Control-Allow-Methods` | Preflight response | Methods được CORS permission |
| `Access-Control-Allow-Headers` | Preflight response | Request header names được CORS permission |
| `Access-Control-Expose-Headers` | Actual response | Response header names JS đọc thêm |
| `Access-Control-Max-Age` | Preflight response | Cache permission tiền kiểm |

Không tự thêm `Access-Control-Allow-Credentials` vào request như một cách “xin xác thực”.

## 14. `Access-Control-Allow-Credentials` và wildcard ACAO

Khi Fetch dùng `credentials: 'include'`:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

server muốn cho frontend tin cậy đọc response thì cần phản hồi phù hợp:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Không dùng**:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

để mong browser đọc credentialed response: **ACAO wildcard không hợp lệ với credentials mode include**. Kiểm tra được thực hiện theo **mode**, không phải quan sát xem cookie có xuất hiện thực tế hay không.

### ACAC không xác thực user

`Access-Control-Allow-Credentials: true` nói về **browser response sharing**, không phải `session.valid === true`. API có thể trả `401` kèm ACAO/ACAC đúng để frontend được phép nhận biết phiên hết hạn.

### Không phản chiếu mọi `Origin`

```js
// Không làm: phản chiếu mọi Origin rồi cho credentials.
res.setHeader('Access-Control-Allow-Origin', req.headers.origin);
res.setHeader('Access-Control-Allow-Credentials', 'true');
```

Cần allowlist origins đáng tin **theo scheme, hostname, port**. Đừng dựa vào `includes("example.test")` hay suffix glob để cấp quyền cho subdomain/tenant chưa xác minh.

## 15. CSRF token: synchronizer token pattern

Một chiến lược truyền thống khi dùng session ở server:

1. Server tạo CSRF token khó dự đoán, **liên kết với session hoặc state server quản lý**.
2. Token được phân phối tới frontend đáng tin qua HTML hoặc API được bảo vệ.
3. Client gửi token trên **state-changing requests** trong một field/header riêng.
4. Server kiểm tra token theo session/policy **trước khi thực hiện side effect**.
5. Request thiếu/sai token bị từ chối, dù session cookie hợp lệ.

### Luồng minh họa

```mermaid
sequenceDiagram
    participant B as Browser/Frontend tin cậy
    participant S as Server
    B->>S: GET /form + Cookie session
    S-->>B: HTML hoặc JSON có CSRF token
    B->>S: POST /settings + Cookie + CSRF token
    S->>S: Check session + CSRF token + authorization
    alt Hợp lệ
        S-->>B: 200/204 thành công
    else Token thiếu/sai
        S-->>B: 403 Forbidden hoặc error contract
    end
```

### Vì sao attacker khác origin không dễ lấy token?

Website ngoài origin không được SOP/CORS đọc một form/JSON protected chỉ vì nó gửi request. CSRF token phải được **phân phối đúng kênh**, có entropy và được ràng buộc phù hợp; nếu token lộ qua URL logs, cache công khai hoặc CORS misconfiguration, cơ chế suy yếu.

**Không đưa CSRF token vào URL query**, nơi giá trị có thể rò qua Referer, history, access logs hoặc analytics. Tránh lưu token trong các response có thể bị shared cache phát sang user khác.

## 16. Double-submit cookie và signed token

Một thiết kế khác dùng **double-submit cookie**:

1. Server đặt một cookie/token phục vụ CSRF.
2. Frontend đáng tin lấy token theo cách được thiết kế và gửi lại giá trị đó trong một **request header** hoặc form field.
3. Backend kiểm tra **tương quan token ở cookie và header/form field**; trong biến thể **signed double-submit**, token được ký/buộc với session hoặc giá trị bí mật phù hợp.

Ví dụ khái niệm:

```http
POST /account/settings HTTP/1.1
Host: api.example.test
Cookie: sid=<session-cookie>; XSRF-TOKEN=<csrf-cookie-value>
X-XSRF-TOKEN: <csrf-header-value>
Content-Type: application/json

{"theme":"dark"}
```

### Tại sao ưu tiên thiết kế có ràng buộc/ký?

**Naive double-submit** chỉ so hai giá trị không ràng buộc có thể bị tấn công trong những mô hình attacker có khả năng **inject/set cookie trên domain liên quan**. Signed double-submit hoặc synchronizer token với session binding giúp xử lý rủi ro này khi được thiết kế đúng.

### JS đọc token không đồng nghĩa đọc session cookie

Cookie session nên được bảo vệ `HttpOnly` khi phù hợp. Một CSRF token dành riêng cho SPA có thể **được thiết kế để JS đọc**, nhưng đừng đặt secret session tương đương bearer token vào một cookie có thể đọc dễ dàng.

Nếu frontend ở `app.example.test` còn CSRF cookie **host-only** do `api.example.test` phát, `document.cookie` của app **không tự đọc được cookie thuộc api**. Cần chiến lược phân phối token thực tế (ví dụ endpoint bootstrap có CORS chính xác và JSON response, cùng-origin BFF, hoặc cookie scope phù hợp với threat model); **không chỉ thêm `HttpOnly=false` rồi cho rằng cross-origin JS đọc được mọi cookie**.

### Không gửi CSRF token cho mọi origin

Nếu API expose token qua JSON với ACAO phản chiếu mọi origin cùng ACAC true, website không tin cậy có thể đọc token khi cookie policy cho phép — làm vô hiệu hóa mục tiêu CSRF. Hãy xác định **trusted origins** và security policy trước khi cung cấp token.

## 17. `Origin` và `Referer` verification cho unsafe methods

Một lớp phòng vệ có thể kiểm tra HTTP `Origin` (và `Referer` khi phù hợp) trên requests thay đổi trạng thái:

```http
POST /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: sid=<session-cookie>

theme=dark
```

Backend có thể chỉ chấp nhận source origins được phép cho loại thao tác đó. Khi request không có `Origin` hoặc có `Origin: null`, cần **một chính sách rõ ràng**, không tự coi là “same-origin tin cậy”.

### Lưu ý an toàn

- Browser kiểm soát `Origin` theo các thuật toán tương ứng, nhưng **client ngoài browser có thể tự đặt Origin**.
- Việc xác định origin mục tiêu sau reverse proxy cần tránh tin `X-Forwarded-Host`/`Forwarded` từ nguồn không trusted.
- Nếu dùng `Referer`, cần xử lý trường hợp bị rút gọn/loại bỏ do privacy/referrer policy.
- `Origin: null` có thể xuất phát từ opaque/sandboxed origin; không mặc định trusted.
- Kiểm tra **scheme, hostname và port**, không chỉ nhìn host suffix.
- Nếu API cho phép nhiều trusted origins, điều kiện chống CSRF có thể **khác** CORS allowlist tùy luồng nghiệp vụ.

**Origin/Referer validation có thể là một lớp CSRF defense hiệu quả trong bối cảnh browser**, nhưng không phải thứ thay thế authentication, authorization hoặc token validation ở mọi mô hình.

## 18. Fetch Metadata: `Sec-Fetch-Site` bổ sung ngữ cảnh

Browser có thể gửi các Fetch Metadata request headers như:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
```

Hoặc khi gọi từ same-origin:

```http
Sec-Fetch-Site: same-origin
```

Đây là tín hiệu cho backend biết **ngữ cảnh nguồn request**. Server có thể dùng một **resource isolation policy** để từ chối một số cross-site requests có rủi ro, nhất là unsafe methods.

| `Sec-Fetch-Site` | Ý nghĩa khái quát |
|---|---|
| `same-origin` | Request xuất phát cùng origin |
| `same-site` | Cùng site nhưng có thể khác origin |
| `cross-site` | Nguồn cross-site |
| `none` | Một số requests do người dùng trực tiếp khởi tạo |

### Không đơn giản hóa thành “same-site luôn trusted”

Website trên sibling subdomain do user kiểm soát có thể gửi `Sec-Fetch-Site: same-site`. Do đó policy có thể phải phân biệt **same-origin trusted** với **same-site untrusted**.

### Không thay CSRF token bằng một header thiếu độ bao phủ

- Một số clients/browsers cũ hoặc non-browser clients không gửi Fetch Metadata.
- Các context như navigation, cross-origin embedding, CORS/fetch, service worker có cách gắn metadata khác.
- Browser ngoài web có thể không tuân thủ chính sách bạn mong đợi.
- Backend phải định nghĩa **fallback khi headers vắng mặt**.

Fetch Metadata là **một lớp phòng vệ bổ sung**; áp dụng theo threat model và các routes cụ thể.

## 19. HTTP safe methods và idempotency không phải CSRF tokens

HTTP định nghĩa **safe methods** như `GET`, `HEAD`, `OPTIONS`, `TRACE` theo ý nghĩa người dùng không yêu cầu thay đổi trạng thái ứng dụng. `PUT` và `DELETE` có semantics **idempotent**, nhưng **không safe**: một request PUT/DELETE vẫn có thể thay đổi dữ liệu.

| Method | Safe theo HTTP semantics? | Idempotent theo HTTP semantics? | CSRF concern |
|---|---|---|---|
| `GET` | Có | Có | Không được thiết kế endpoint GET gây side effect theo ý định |
| `HEAD` | Có | Có | Thường chỉ metadata; không được dùng để thay đổi dữ liệu |
| `OPTIONS` | Có | Có | Preflight không nên thực thi nghiệp vụ |
| `POST` | Không | Không mặc định | Cần kiểm soát state-changing action |
| `PUT` | Không | Có | Vẫn cần CSRF protection nếu dùng ambient credentials |
| `PATCH` | Không | Không mặc định | Vẫn cần kiểm tra nguồn và quyền |
| `DELETE` | Không | Có | Vẫn là unsafe method |

### Ví dụ thiết kế sai

```http
GET /account/delete?confirm=true HTTP/1.1
Host: api.example.test
Cookie: sid=<session-cookie>

```

Endpoint GET gây xóa tài khoản là **sai ngữ nghĩa safe method** và nguy hiểm: ảnh, link, prefetch, bot hoặc navigation có thể kích hoạt GET. **Không dựa vào CORS hoặc SameSite để “bảo vệ” endpoint sai như vậy**.

### Idempotent không đồng nghĩa an toàn

`DELETE /orders/42` có thể idempotent về *intended effect* nhưng vẫn xóa đơn hàng ở lần đầu. Nếu attacker khiến browser gửi request có credentials và server không chống CSRF, tính idempotent **không ngăn side effect**.

### HTTP method override

Nếu backend hỗ trợ form POST mang `_method=DELETE` hoặc header override như `X-HTTP-Method-Override`, hãy đánh giá CSRF protection theo **method có side effect thật**, không chỉ tên HTTP method ban đầu.

## 20. Vì sao “chỉ nhận JSON” giúp giảm một số CSRF nhưng chưa đủ?

Một form HTML thông thường sử dụng các encodings như:

```http
Content-Type: application/x-www-form-urlencoded
```

hoặc:

```http
Content-Type: multipart/form-data
```

Một API chỉ chấp nhận `application/json`, từ chối các media types khác bằng `415 Unsupported Media Type` và không có parser fallback **có thể giảm khả năng bị một form POST đơn giản lợi dụng**.

Tuy nhiên:

- **Không nên coi Content-Type restriction là CSRF defense duy nhất**.
- Có các trường hợp request từ môi trường browser khác, endpoint bị cấu hình chấp nhận nhiều loại body, hoặc method override.
- Một số endpoints xử lý body dù Content-Type không khớp, dẫn tới lỗ hổng.
- API vẫn phải kiểm tra **authorization và CSRF policy thích hợp** nếu dựa vào ambient credentials.
- Những requests `GET` mang side effect vẫn nguy hiểm dù endpoint khác chỉ nhận JSON.

### Đừng nhầm “preflight làm khó attacker” với “token chứng minh ý định”

Nếu backend yêu cầu một custom header `X-CSRF-Token` và **kiểm tra token value** đúng, đó là CSRF defense. Nếu chỉ yêu cầu một custom header tùy ý như `X-Requested-With: XMLHttpRequest` mà không kiểm chứng nguồn/giá trị liên quan session, có thể có giá trị phòng vệ khi CORS chặt, nhưng **không đạt độ bảo đảm như token được ràng buộc đúng** trong mọi kiến trúc.

## 21. Login CSRF và logout CSRF cũng cần được nghĩ tới

CSRF không chỉ là “chuyển tiền” hoặc “xóa tài khoản”.

### Login CSRF

Attacker có thể cố khiến nạn nhân đăng nhập vào **tài khoản do attacker kiểm soát** trên một site, rồi nạn nhân thực hiện hành động trong phiên đó. Dù người dùng không nhập mật khẩu của họ, hệ quả có thể là trộn dữ liệu, lưu thông tin cá nhân vào tài khoản attacker hoặc sai phiên.

Vì vậy đăng nhập dùng cookie session cần đánh giá:

- Kiểm tra nguồn và/hoặc token trong login flow.
- Session fixation protections và session rotation sau xác thực.
- Chính sách cookie, rate limiting và error disclosure.
- Redirect sau login có đến URL tin cậy không.

### Logout CSRF

Một website khác ép browser gọi endpoint logout có thể khiến user bị thoát phiên. Mức độ nguy hiểm thấp hơn chuyển tiền nhưng có thể gây khó chịu hoặc tạo điều kiện cho các luồng tấn công khác.

**Không thiết kế `GET /logout` có side effect chỉ vì “logout không quan trọng”**. Xem quy tắc CSRF của framework, method và hành vi UI; logout thường nên là thao tác state-changing được bảo vệ phù hợp.

### Không bảo vệ login/logout bằng ACAO đơn độc

Một form navigation không cần đọc response mới có thể gây login/logout side effect. CORS “không chia sẻ response cho attacker” **không đủ** để ngăn request.

## 22. Một chính sách đúng có thể chấp nhận CORS nhưng từ chối CSRF

Giả sử frontend tin cậy là `https://app.example.test` và API là `https://api.example.test`.

Preflight hợp lệ:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600

```

Actual request:

```http
POST /account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
Content-Type: application/json
X-CSRF-Token: invalid-token

{"theme":"dark"}
```

Server trả:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"CSRF validation failed","status":403}
```

**Kết luận đúng:** **CORS đạt**, **session có thể hợp lệ**, nhưng **CSRF check không đạt**, vì vậy server không thực hiện thay đổi. Response `403` được phép chia sẻ cho frontend tin cậy để báo lỗi.

### Một chính sách đúng cũng có thể từ chối CORS nhưng request đã đến server

Một cross-origin request không cần preflight có thể đi đến backend từ origin không được phép; backend vẫn phải **tự từ chối thao tác có side effect theo CSRF/auth policy**. Không dựa vào việc response thiếu ACAO để xác định có được ghi dữ liệu hay không.

## 23. Một chính sách đúng có thể chấp nhận CSRF nhưng từ chối authorization

Xét user A với session hợp lệ, token CSRF đúng:

```http
PUT /v1/orders/481 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<user-A-session>
X-CSRF-Token: <valid-token-for-A>
Content-Type: application/json

{"shippingAddress":"Địa chỉ mới"}
```

Nhưng order `481` thuộc user B. Backend phải trả response lỗi quyền phù hợp:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Access denied","status":403}
```

**CORS và CSRF đều đạt không có nghĩa user A được sửa tài nguyên B.** Đây là object-level authorization, cần kiểm tra ở API/database layer theo hợp đồng.

### Ma trận ba kiểm tra

| CORS response access | CSRF check | Authn/Authz | Kết quả khái niệm |
|---|---|---|---|
| Đạt | Đạt | Đạt | Có thể xử lý nghiệp vụ và JS đọc response |
| Đạt | Trượt | Đạt | Server từ chối side effect, JS có thể đọc HTTP error |
| Đạt | Đạt | Trượt | Server từ chối quyền, JS có thể đọc HTTP error |
| Trượt | Đạt | Đạt | Request có thể đã chạy nhưng JS không đọc response |
| Trượt | Trượt | Đạt | Server nên từ chối side effect, JS không đọc response |
| Đạt | Không áp dụng do request chỉ đọc | Trượt | Server trả 401/403 khi auth không đạt |

Bảng giả định request chính đã được gửi đến server; nếu **preflight trượt**, browser không phát request chính trong luồng đó.

## 24. XSS làm thay đổi mô hình tin cậy

Một website tin cậy bị **Cross-Site Scripting (XSS)** cho phép attacker chạy JavaScript **ngay trong origin của ứng dụng**. Script đó có thể:

- Gửi requests tới API với session cookie theo browser policy.
- Đọc CSRF token mà frontend hợp lệ có thể đọc.
- Gọi endpoints được CORS cho phép cho origin đó.
- Đọc response chứa dữ liệu mà app được cấp quyền.
- Thực hiện side effects trong quyền của victim nếu backend không có bảo vệ bổ sung.

Do đó **CSRF token không phải biện pháp ngăn XSS**, và CORS allowlist cũng không phát hiện “script độc hại nhưng đang chạy trong trusted origin”.

### Phòng vệ nhiều lớp

| Vấn đề | Hướng xử lý |
|---|---|
| XSS từ HTML injection | Output encoding/escaping đúng ngữ cảnh, templating an toàn |
| DOM-based XSS | Không dùng unsafe DOM sinks với dữ liệu không tin cậy |
| Script nguồn ngoài | CSP phù hợp, supply-chain controls, Subresource Integrity khi áp dụng |
| Session cookie theft qua JS | `HttpOnly` hữu ích nhưng không ngăn mọi authenticated actions |
| Token storage trong localStorage | Đánh giá khả năng bị script cùng origin truy cập |
| Quyền quá rộng | Least privilege, object-level authorization, step-up authentication cho tác vụ nhạy cảm |

**Không hứa rằng HttpOnly hoặc CSRF token tự ngăn attacker đã chạy script cùng origin**. Đây là threat model khác với CSRF từ website bên ngoài.

## 25. CORS header exposure và error visibility

Một API có thể muốn frontend tin cậy đọc:

- `ETag` để gửi `If-Match` khi cập nhật đồng thời.
- `Retry-After` để xử lý `429`/`503`.
- `Location` sau `201 Created`.
- `WWW-Authenticate` sau `401` nếu API dùng HTTP authentication scheme thích hợp.
- `X-Request-ID` để hỗ trợ truy vết.

Những response headers này **không nhất thiết được JavaScript đọc sẵn** từ CORS-filtered response. Server có thể trả:

```http
Access-Control-Expose-Headers: ETag, Retry-After, Location, X-Request-ID
```

### `Set-Cookie` vẫn không thể đọc qua Fetch response headers

`Set-Cookie` là **forbidden response-header name**, không được `response.headers.get('Set-Cookie')` công bố dù liệt kê trong ACEH. Browser xử lý cookie theo policy riêng.

### Không nhầm ACAH với ACEH

| Header | Dùng cho |
|---|---|
| `Access-Control-Allow-Headers` | Cho phép **request header names** như `X-CSRF-Token` trong preflight |
| `Access-Control-Expose-Headers` | Cho JS đọc thêm **response header names** như `Retry-After` |

Expose `X-CSRF-Token` ở response **không tự chứng minh token hợp lệ**. Và cho phép `X-CSRF-Token` ở preflight **không thay backend verification**.

## 26. CORS, CSRF và cache: một response có thể đúng lớp này, sai lớp khác

Giả sử response tài khoản:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"accountId":7,"balance":"example-only"}
```

Ý nghĩa:

1. **ACAO**: Browser có thể cho script từ `app.example.test` đọc response nếu điều kiện CORS khác đạt.
2. **ACAC**: Điều kiện credentialed CORS cho mode include.
3. **Vary: Origin**: Hỗ trợ HTTP cache chọn đúng response variant nếu ACAO thay đổi theo request Origin.
4. **Cache-Control**: Hạn chế caching representation chứa dữ liệu người dùng.
5. **Authentication/authorization**: Backend vẫn phải xác định user và chỉ trả tài khoản được phép.

### `Vary: Origin` không phân tách theo user

User A và user B đều có:

```http
Origin: https://app.example.test
```

Nếu CDN cache JSON của A và phát cho B, `Vary: Origin` **không ngăn rò rỉ**. Cần cache controls và identity isolation đúng.

### `Access-Control-Max-Age` không kéo dài phiên

```http
Access-Control-Max-Age: 600
```

trên preflight cho phép browser có thể cache CORS permission một khoảng thời gian; **không phải session TTL, CSRF token TTL, authentication success hoặc quyền PUT trong 600 giây**. Backend xét mỗi actual request.

## 27. Redirect và chuyển origin: CORS không bảo vệ secret tự động

Ví dụ API:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/orders
Content-Length: 0

```

Redirect có thể thay đổi target origin. Fetch có quy tắc cho redirects, credentials, sensitive request headers và CORS. **Không giả định cookie dành cho `api.example.test` luôn gửi sang `api-v2.example.test`**, hoặc Authorization được giữ nguyên qua mọi cross-origin redirect.

### Redirect sau đăng nhập

Một endpoint chấp nhận `returnUrl` tùy ý rồi redirect có thể gây **open redirect**. Nếu frontend/website gửi credentials hoặc CSRF-related token qua URL, một redirect không kiểm soát có thể làm lộ dữ liệu. Kiểm soát redirect destinations và không đưa tokens vào query strings.

### `307`/`308` và side effects

`307`/`308` giữ nguyên HTTP method khi client theo redirect, nên POST/PUT có thể được gửi lại với body tới destination mới theo các quy tắc client. Đừng coi một chuyển hướng là chứng cứ CSRF/auth đã được kiểm tra ở target.

### API version và gateway

Một gateway có thể trả `401`, `403`, `429`, `502` hoặc `504` trước controller. Nếu frontend tin cậy cần đọc status, tầng gateway cũng phải phát CORS headers đúng. Nhưng gateway **không nên cho origin không được tin cậy đọc những error payloads tiết lộ thông tin nội bộ**.

## 28. HTTP/1.1, HTTP/2 và HTTP/3 không làm thay đổi ba ranh giới

Một HTTP/1.1 request:

```http
POST /api/account/settings HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-cookie>
X-CSRF-Token: <csrf-token>
Content-Type: application/json

{"theme":"dark"}
```

Trong HTTP/2/HTTP/3, các request fields có thể được hiển thị logic:

```text
:method: POST
:scheme: https
:authority: api.example.test
:path: /api/account/settings
origin: https://app.example.test
cookie: sid=<session-cookie>
x-csrf-token: <csrf-token>
content-type: application/json
```

Đây là **biểu diễn logic, không phải raw frame dump**. Tên HTTP fields không phân biệt hoa/thường; trong HTTP/2/3 chúng dùng chữ thường. **SOP/CORS, CSRF threat model, cookie policies và authentication/authorization không bị bỏ đi** khi chuyển giao thức.

### Lỗi truyền tải khác lỗi HTTP status và lỗi CORS

DNS failure, TLS handshake failure, TCP reset, QUIC stream failure, CSP `connect-src`, mixed content hay request abort có thể khiến browser Fetch **reject mà không có Response**. Không biến mọi rejection thành `401`, `403` hoặc “server chặn CSRF”; cần quan sát logs và Network.

## 29. Kiến trúc BFF/same-origin proxy có làm CSRF biến mất?

Một frontend có thể gọi API qua **Backend-for-Frontend (BFF)**:

```text
Browser: https://app.example.test
    GET/POST https://app.example.test/api/...
                 |
                 v
        Same-origin BFF server
                 |
                 v
        https://internal-api.example.test
```

Browser nhìn hop tới `/api` là **same-origin**; CORS không cần cho hop browser→BFF chỉ để đọc response. BFF có thể gọi internal API bằng server-side HTTP client không chịu browser CORS.

**Nhưng nếu BFF dùng cookie session để xác thực browser**, website ngoài vẫn có thể cố kích hoạt state-changing requests đến BFF. **CSRF protection vẫn cần theo threat model**, cùng authentication/authorization và cookie policy.

### Ưu điểm và chi phí

| Ưu điểm BFF | Điều vẫn phải kiểm soát |
|---|---|
Giảm complexity credentialed cross-origin Fetch | CSRF trên cookie-authenticated BFF |
Giữ OAuth/access tokens phía server khi thiết kế như vậy | BFF session security và token storage |
Tập trung HTTP cache/headers/logging | Không để shared cache trộn dữ liệu users |
Có thể hạn chế browser direct API exposure | Authn/authz giữa BFF và backend |

Không xem việc **loại bỏ CORS** là “đã loại bỏ CSRF”. Hai vấn đề có ranh giới khác nhau.

## 30. Spring Security 6: CORS và CSRF trong một ứng dụng session cookie

Một cấu hình Spring Security minh họa với **Spring Security 6 / Spring Boot phù hợp**:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SessionApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .cors(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository())
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "Authorization", "If-Match"
        ));
        cors.setExposedHeaders(List.of("ETag", "X-Request-ID"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

### Cấu hình này thể hiện điều gì?

| Dòng cấu hình | Phạm vi |
|---|---|
| `http.cors(...)` | Tích hợp CORS với security filter chain |
| `setAllowedOrigins(...)` | Chỉ origins được cấp response access qua CORS |
| `setAllowCredentials(true)` | Cho credentialed CORS response |
| `setAllowedMethods/Headers` | Quyền method/header names trong preflight |
| `csrfTokenRepository(new HttpSessionCsrfTokenRepository())` | Dùng CSRF token gắn với HTTP session server-side |
| `authorizeHttpRequests(...)` | Authentication/authorization theo routes |
| `formLogin(...)` | Cơ chế login form mẫu của Spring Security; không tự tạo API login JSON |

**Đây là mẫu học thuật, không phải cấu hình copy-paste để triển khai trọn hệ thống SPA/login.** Các routes ngoài `/api/**`, đặc biệt `/login`, phải có CORS/CSRF/login flow phù hợp nếu muốn dùng cross-origin SPA; có thể chọn BFF/same-origin login để đơn giản. Spring Security 6 có các hành vi liên quan **deferred CSRF token**, token rotation và BREACH protection cần kiểm tra theo kiến trúc thực tế.

### Không tắt CSRF chỉ để hết `403`

Một lỗi thường gặp: bật Spring Security cho session-cookie app, frontend POST thiếu CSRF token, server trả `403`, developer **tắt toàn bộ CSRF**. Điều này có thể loại bỏ một lớp bảo vệ quan trọng.

Thay vào đó, cần:

1. Xác định client lấy token từ đâu.
2. Xác định tên header/form field thực tế server mong đợi.
3. Cho phép tên CSRF request header trong **preflight CORS policy** khi cross-origin.
4. Gửi token value trên **actual unsafe request**.
5. Kiểm tra token rotation sau login/logout và session renewal.
6. Đảm bảo CSRF verification chạy **trước side effect**.

## 31. Spring: endpoint bootstrap token cho frontend tin cậy

Với Spring Security, có thể cấp một CSRF token qua endpoint được thiết kế rõ ràng, không dựa vào việc JS đọc host-only cookie của API:

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/api/csrf")
    public ResponseEntity<Map<String, String>> csrf(CsrfToken token) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken()
            ));
    }
}
```

Frontend ở **origin được phép**, dùng credentials mode phù hợp:

```js
async function getCsrfToken() {
  const response = await fetch('https://api.example.test/api/csrf', {
    credentials: 'include',
    headers: { Accept: 'application/json' }
  });
  if (!response.ok) throw new Error('CSRF bootstrap HTTP ' + response.status);
  return response.json();
}

async function changeTheme(theme) {
  const csrf = await getCsrfToken();
  const response = await fetch('https://api.example.test/api/account/settings', {
    method: 'PUT',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ theme })
  });
  return response;
}
```

### Cần chú ý

- Đây là **một contract minh họa**; frontend nên refresh token theo chính sách ứng dụng, nhất là sau login/logout hoặc CSRF token rotation.
- Với mode include, API cần exact ACAO/ACAC đúng trên cả **bootstrap response, preflight và actual response**.
- `/api/csrf` trả token trong **JSON body**; không cần expose một response header riêng chỉ để đọc body.
- **`Cache-Control: no-store`** giúp tránh lưu token vào HTTP cache; không tự thay các lớp bảo vệ khác.
- `/api/csrf` public trong ví dụ có thể tạo/duy trì session ẩn danh và phải được thiết kế chống abuse; không cho origin không tin cậy đọc token.
- Kiểm tra **session fixation, deferred CSRF loading, token lifecycle** và cách UI/form login hoạt động trong phiên bản Spring cụ thể.
- Nếu không dùng session-cookie security, **đừng sao chép cơ chế này như yêu cầu mặc định cho mọi bearer API**.

### Vì sao không chỉ đọc cookie `XSRF-TOKEN`?

`document.cookie` ở `https://app.example.test` không tự đọc được **host-only cookie `api.example.test`**. Một `CookieCsrfTokenRepository.withHttpOnlyFalse()` có thể phục vụ một số SPA patterns, nhưng frontend cross-origin khác host còn vướng **cookie scope**, và Spring Security có thể yêu cầu request handler phù hợp cho token gửi qua header. Không chỉ đổi `HttpOnly=false` rồi coi như hoàn thành.

## 32. Spring Security và API stateless bearer: đánh giá riêng

Một service có thể chỉ chấp nhận:

```http
Authorization: Bearer <access-token>
```

do client chủ động gửi, và **không nhận session cookie/HTTP auth ambient credentials** cho các endpoints thay đổi trạng thái. Trong kiến trúc thực sự stateless như vậy, nhà phát triển có thể **đánh giá** việc không sử dụng synchronizer CSRF token cho các routes đó, đồng thời giữ:

- Token signature/issuer/audience/expiry validation.
- Scope/role/object-level authorization.
- HTTPS/TLS và token storage protections.
- Exact CORS policy theo trust model.
- Rate limiting, input validation, audit và idempotency.

**Không tắt CSRF toàn hệ thống chỉ vì API dùng JWT ở một số endpoints.** Một ứng dụng có thể vẫn dùng cookie session cho login, refresh token, admin panel hoặc BFF; **những routes dựa vào ambient credentials vẫn cần CSRF assessment/protection**.

### Spring Security nhiều filter chains

Ở hệ thống có cả session UI và stateless API, có thể định nghĩa các security filter chains khác nhau theo `securityMatcher`, mỗi chain có auth/CSRF/CORS policy phù hợp. Cần xác định rõ thứ tự chains và endpoints để không có khoảng trống bảo vệ.

### Không nhầm stateless với “không có cookie”

Một “JWT stateless” được đặt vào cookie tự gửi vẫn tạo ra ambient credentials; **CSRF threat có thể còn nguyên** dù server không lưu session trong database.

## 33. Spring MVC `@CrossOrigin` không thay `@PreAuthorize`

Một controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    @CrossOrigin(origins = "https://app.example.test")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    @GetMapping("/api/orders/{id}")
    public ResponseEntity<String> readOrder(@PathVariable long id) {
        // Ví dụ chỉ minh họa annotations; production phải
        // kiểm tra user có quyền trên order với id cụ thể.
        return ResponseEntity.ok("{\"id\":" + id + "}");
    }
}
```

**`@CrossOrigin` chỉ cấu hình CORS**, còn `@PreAuthorize` là một cách khai báo authorization khi Spring method security được kích hoạt. **Ngay cả `hasAuthority('SCOPE_orders.read')` vẫn chưa bảo đảm object-level authorization**; backend phải xác minh order thuộc tenant/user nào.

Không copy một controller trả ID bất kỳ vào production mà không thực hiện ownership checks, authentication và validation thực tế.

## 34. JavaScript Fetch: phân biệt HTTP status và không có readable Response

Một client nên xử lý ba khả năng:

1. **Có readable HTTP response**: `status` có thể là 200, 201, 401, 403, 409, 429 hoặc 500; CORS đã cho phép browser chia sẻ response nếu cross-origin.
2. **Không có readable Response vì CORS/network/security policy**: Fetch Promise reject, không thể dùng `response.status`.
3. **Response có status/body nhưng dữ liệu ứng dụng sai**: JSON lỗi hoặc business error, xử lý theo API contract.

Ví dụ:

```js
async function apiJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      credentials: 'include',
      ...options,
      headers: {
        Accept: 'application/json',
        ...options.headers
      }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      note: 'CORS, DNS/TLS, CSP, mixed content, abort hoặc lỗi mạng đều có thể gây ra'
    };
  }

  const metadata = {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    requestId: response.headers.get('X-Request-ID')
  };

  if (response.status === 204) {
    return { kind: 'no_content', metadata };
  }
  if (response.status === 401) {
    return { kind: 'authentication_required', metadata };
  }
  if (response.status === 403) {
    return {
      kind: 'forbidden',
      metadata,
      note: 'Có thể authorization/CSRF/business policy; cần contract hoặc logs'
    };
  }
  if (!response.ok) {
    return { kind: 'http_error', metadata };
  }
  if (!(metadata.contentType || '').includes('application/json')) {
    return { kind: 'unexpected_content_type', metadata };
  }

  try {
    return { kind: 'success', metadata, data: await response.json() };
  } catch {
    return { kind: 'invalid_json_response', metadata };
  }
}
```

**Đoạn code không thể biết chính xác “403 do CSRF hay quyền” chỉ từ số 403**; cần error contract, server logs hoặc thông tin đủ an toàn được API cung cấp. `X-Request-ID` cần được expose qua `Access-Control-Expose-Headers` nếu frontend cross-origin phải đọc nó.

### Không retry các thao tác ghi khi Fetch reject mà chưa xác minh outcome

Nếu frontend gửi `POST /orders`, backend đã ghi đơn hàng nhưng gateway thiếu ACAO khi trả response, Fetch có thể reject. **Retry mù quáng có thể tạo đơn trùng**. Với side effects quan trọng, dùng idempotency key, endpoint tra cứu trạng thái và hợp đồng retry đúng.

## 35. `curl`: HTTP request kiểm thử không thể thay browser CORS

Các URL `example.test` là **minh họa**, không đại diện cho dịch vụ chạy thực. Chỉ thay bằng endpoint kiểm thử được phép; không dùng session/token thật trong lệnh có thể bị lưu vào shell history.

### A — Kiểm tra CORS preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type, x-csrf-token' \
  https://api.example.test/api/account/settings
```

Kết quả mong đợi về CORS policy cho frontend được phép:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Đừng gắn `Cookie` vào OPTIONS chỉ để giả lập browser preflight có credentials; preflight thông thường không gửi credentials.

### B — Test một request không CSRF token ở môi trường cô lập

```bash
curl -i -X PUT \
  -H 'Origin: https://app.example.test' \
  -H 'Content-Type: application/json' \
  -H 'Cookie: sid=TEST_SESSION_ONLY' \
  --data '{"theme":"dark"}' \
  https://api.example.test/api/account/settings
```

Nếu test session hợp lệ và policy yêu cầu CSRF token, server **nên từ chối side effect**. Status có thể là `403` hoặc theo error contract. **Tránh test thiếu token trên dữ liệu thật; token/route mẫu ở đây không hợp lệ để chạy trên production.**

### C — Test source Origin không được phép

```bash
curl -i \
  -H 'Origin: https://untrusted.example.org' \
  https://api.example.test/api/account/me
```

Server không nên cấp ACAO credentialed permission cho origin không tin cậy. Tuy nhiên **curl có thể vẫn đọc HTTP body** dù thiếu ACAO, vì curl **không thực thi browser CORS filtering**.

### D — Test authentication không có credential

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/api/account/me
```

Nếu route yêu cầu session và không có credentials, có thể nhận `401` hoặc redirect tới login tùy contract. `Origin` **không chứng minh user đã đăng nhập**.

### E — Test response có header lỗi

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/api/rate-limited
```

Nếu có `Retry-After`, curl in được header nhưng browser Fetch chỉ đọc thêm header đó nếu CORS response hợp lệ và `Access-Control-Expose-Headers: Retry-After` phù hợp.

## 36. Java `HttpClient` không chịu browser SOP/CORS

Java 11+ có HTTP client cho backend hoặc công cụ thử nghiệm:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsHttpDiagnostic {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/account/me"))
            .header("Origin", "https://app.example.test")
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("ACAO: " +
            response.headers()
                .firstValue("Access-Control-Allow-Origin")
                .orElse("(missing)"));
        System.out.println("ACAC: " +
            response.headers()
                .firstValue("Access-Control-Allow-Credentials")
                .orElse("(missing)"));
    }
}
```

Code **không gửi session cookie** nên có thể được server trả `401`; đó không phải lỗi CORS. Java HttpClient có thể đọc response headers/body mà browser script cross-origin không đọc được nếu không có ACAO phù hợp.

### Không phải lỗ hổng do thiếu CORS ở Java client

CORS/SOP là một bộ quy tắc do browser thực thi, **không phải firewall của API**. Backend vẫn phải tự giới hạn private resource access qua TLS, authentication, authorization, validation và network controls.

## 37. DevTools: gỡ lỗi theo từng lớp thay vì mở toàn bộ CORS

Khi API được gọi từ browser, mở **Network**, **Console** và **Application/Storage → Cookies**, kiểm tra:

| Bước | Thông tin cần lấy | Lỗi tương ứng |
|---|---|---|
| 1 | `window.location.origin` và request URL | Cross-origin/same-site nhầm lẫn |
| 2 | Fetch `credentials` mode | Cookie không gửi vì default same-origin |
| 3 | Cookie Domain/Path/Secure/SameSite/expiry | Cookie không phù hợp hoặc bị chặn |
| 4 | Request Origin | CORS/CSRF source origin |
| 5 | Có preflight OPTIONS không? | Method/header names không safelisted |
| 6 | OPTIONS request ACRM/ACRH | Tên header/method dự kiến |
| 7 | Preflight response ACAO/ACAC/ACAM/ACAH | CORS policy không phù hợp |
| 8 | Actual request `Cookie`/`Authorization` | Auth credential có được gửi? |
| 9 | Actual request `X-CSRF-Token` | Token có được gửi, tên đúng không? |
| 10 | Actual response HTTP status | 401/403/409/412/5xx |
| 11 | Actual response ACAO/ACAC | JS được phép đọc response không? |
| 12 | `Set-Cookie` và blocked reasons | Cookie có được lưu không? |
| 13 | `Vary: Origin`/Cache-Control | CDN/cache có trả nhầm response không? |
| 14 | Gateway/security filter logs | Lớp nào trả 403/401/502? |
| 15 | CSP, TLS, mixed content, redirects | Lỗi transport/browser policy khác |

### Trường hợp A — CORS error nhưng đơn hàng được tạo

Xem actual request có được gửi và backend có thực hiện side effect không. **Sửa actual response CORS đúng trusted origin**, đồng thời thiết kế idempotency; không chỉ tăng Max-Age hoặc retry mù quáng.

### Trường hợp B — OPTIONS 401 trước POST

Preflight thường không có cookie. Kiểm tra CORS processing trước auth filter; **không loại bỏ authentication trên POST chính**.

### Trường hợp C — POST trả 403 sau OPTIONS 204

Preflight có thể đã đạt; **403 có thể do CSRF token thiếu/sai hoặc authorization**. Xác định filter và error contract, không mặc định “CORS bị chặn”.

### Trường hợp D — GET account 401 với CORS hợp lệ

Authentication thất bại. Kiểm tra credentials mode, cookie scope, session expiry và auth mechanism; **không đổi ACAO thành `*`**.

### Trường hợp E — Cookie được gửi nhưng response không đọc được

Kiểm tra ACAO exact origin và ACAC `true` với credentials include. Cookie hiện diện không chứng minh CORS check đã đạt.

### Trường hợp F — `Set-Cookie` xuất hiện trong Network nhưng JS đọc `null`

Đây là hành vi đúng: `Set-Cookie` là forbidden response-header name trong Fetch. Xem cookie store/blocked reasons thay vì thêm ACEH.

### Trường hợp G — Dữ liệu của user khác hiện ra

Đừng coi đây là “CORS mismatch bình thường”. Kiểm tra **object-level authorization, cache leak, session mix-up**; mức độ nghiêm trọng cao hơn việc header không được expose.

### Trường hợp H — Chỉ localhost proxy chạy, production lỗi

Dev proxy có thể khiến browser thấy same-origin trong development. Production frontend/API khác origin cần ACAO/ACAC/CORS policy, cookie scope và CSRF token bootstrap phù hợp.

## 38. Bảng chẩn đoán 32 tình huống

| # | Quan sát | Lớp cần kiểm tra trước |
|---|---|---|
| 1 | Fetch GET cross-origin bị chặn đọc JSON | ACAO/ACAC/CORS check |
| 2 | GET account trả 401 nhưng JS đọc được response | Authentication/session |
| 3 | PUT trả 403 sau preflight pass | CSRF/authorization/business policy |
| 4 | PUT preflight OPTIONS 401 | CORS filter ordering |
| 5 | Browser gửi Cookie, API vẫn 401 | Session validity/cookie matching |
| 6 | Cookie không gửi với default Fetch | `credentials: 'same-origin'` vs target origin |
| 7 | Same-site subdomain vẫn bị CORS | Origin khác nhau |
| 8 | Cross-site POST form gây side effect | CSRF protection |
| 9 | Website khác không đọc được response nhưng backend ghi dữ liệu | CORS vs CSRF scope |
| 10 | ACAO wildcard với credentials include | CORS configuration sai |
| 11 | Partner được CORS permission nhưng không có quyền sửa order | Authorization |
| 12 | User A đọc được order B | Object-level authorization |
| 13 | JWT trong HttpOnly cookie vẫn bị CSRF concern | Ambient credential |
| 14 | Bearer trong Authorization do JS đặt, không dùng cookies | CSRF threat model riêng |
| 15 | Authorization preflight pass nhưng token sai | Authentication |
| 16 | CSRF token value thiếu, ACAH có X-CSRF-TOKEN | CSRF validation |
| 17 | CSRF token GET cache public | Token confidentiality/cache policy |
| 18 | Token ở API host-only cookie, app sibling không đọc được | Cookie scope/token bootstrap |
| 19 | `Origin: null` được chấp nhận cùng ACAC true | CORS/CSRF allowlist risk |
| 20 | Same-site user-content subdomain tạo unsafe request | Origin trust/CSRF policy |
| 21 | GET route xóa tài khoản | HTTP safe-method semantics |
| 22 | DELETE idempotent nhưng có side effect | CSRF still relevant |
| 23 | App dùng `Content-Type: application/json` nhưng server vẫn nhận form | Media type enforcement/CSRF |
| 24 | Form login bị gắn session của attacker | Login CSRF/session fixation |
| 25 | GET logout làm user bị đăng xuất | Unsafe action/CSRF |
| 26 | DevTools thấy 502, Fetch reject | Gateway CORS and transport |
| 27 | CDN trả profile của user khác | Cache isolation/auth |
| 28 | Script cùng trusted origin bị XSS | XSS mitigation |
| 29 | Curl đọc response dù thiếu ACAO | CORS chỉ do browser thực thi |
| 30 | HTTP/2 request field names lowercase | HTTP field semantics, không phải CORS fail |
| 31 | POST tạo order rồi Fetch reject | Idempotency/outcome before retry |
| 32 | `Sec-Fetch-Site: same-site` từ untrusted sibling | Fetch Metadata policy phải xét trust |

## 39. Những ngộ nhận thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “CORS là xác thực người dùng.” | CORS điều khiển browser cross-origin response access; authentication do server làm. |
| “Nếu ACAO đúng thì user có quyền truy cập.” | Authorization vẫn phải kiểm tra user/resource. |
| “CORS chặn tất cả cross-origin HTTP requests.” | Nhiều requests có thể được gửi mà không cần preflight; response read là việc khác. |
| “Thiếu ACAO nghĩa backend chưa nhận request.” | Side effect có thể đã xảy ra. |
| “CSRF cần attacker đọc được response.” | CSRF thường chỉ cần gây state-changing request. |
| “Có session cookie hợp lệ nên không cần CSRF token.” | Cookie tự đính kèm chính là nguồn rủi ro CSRF. |
| “CSRF token thay authorization.” | Token không cho user A sửa tài nguyên B. |
| “Authn và authz là một.” | Authn xác minh danh tính, authz kiểm tra quyền. |
| “Mọi 403 đều là lỗi CORS.” | Có thể do CSRF, authorization hoặc policy khác. |
| “401 là lỗi CORS.” | 401 là HTTP authentication status khi response đọc được. |
| “Preflight pass chứng minh bearer token hợp lệ.” | OPTIONS chỉ hỏi policy method/header names. |
| “Preflight có CSRF token value.” | ACRH chỉ liệt kê header names. |
| “Cứ cho ACAH X-CSRF-TOKEN là đủ chống CSRF.” | Actual token value phải được backend kiểm tra. |
| “GET có side effect vẫn an toàn vì CORS.” | GET phải giữ safe semantics; không xóa dữ liệu qua GET. |
| “DELETE idempotent nghĩa không cần chống CSRF.” | DELETE vẫn là unsafe method có side effect. |
| “POST JSON luôn miễn nhiễm CSRF.” | Cần kiểm tra actual accepted media types, ambient credentials và policy khác. |
| “Mọi JWT API đều không cần CSRF.” | JWT ở cookie tự gửi vẫn có CSRF concern. |
| “Bearer token tự gắn đồng nghĩa credentials include.” | App-supplied Authorization và browser credentials mode là các vấn đề riêng. |
| “Same-site đồng nghĩa same-origin.” | Hai subdomains có thể same-site nhưng cross-origin. |
| “SameSite=Strict/Lax bảo vệ khỏi mọi sibling subdomain.” | Cùng site chưa chắc cùng trust; cần origin-level security. |
| “HttpOnly ngăn browser gửi cookie.” | HttpOnly ngăn JS đọc cookie, không ngăn browser gửi. |
| “SameSite=None buộc third-party cookie luôn được gửi.” | Browser privacy/partitioning policies vẫn áp dụng. |
| “Cookie được phân vùng theo port như SOP.” | Cookie scope không dùng port giống origin. |
| “Bật credentials include sẽ tạo cookie.” | Browser chỉ cân nhắc credentials hiện có, không tự tạo. |
| “ACAO `*` + ACAC true hợp lệ khi gửi cookie.” | Không hợp lệ với Fetch credentials mode include. |
| “ACAC true chứng minh user đăng nhập.” | ACAC chỉ là một response CORS permission. |
| “Có thể phản chiếu mọi Origin nếu đã kiểm tra session.” | CORS open reflection có thể làm lộ credentialed response cho origin không trusted. |
| “Origin không thể bị client giả.” | Non-browser clients có thể tự gửi Origin; không coi là credential. |
| “`Origin: null` mặc nhiên trusted.” | Opaque origins có thể serialize null; cần chính sách rõ ràng. |
| “CSRF token nên đặt trong URL cho tiện.” | Dễ rò qua history/Referer/logs. |
| “Double-submit chỉ cần cookie value trùng là luôn đủ.” | Naive token có thể bị cookie injection; cần thiết kế signed/session-bound phù hợp. |
| “API host-only cookie JS ở app sibling đọc được.” | `document.cookie` chịu cookie host/domain scope, không phải CORS header. |
| “Tắt CSRF trên toàn Spring Security sẽ giải quyết dứt điểm lỗi.” | Có thể mở rủi ro side effects; cần sửa token flow/filter đúng. |
| “Bật CSRF là không cần xác thực.” | CSRF không chứng minh user là ai. |
| “CORS cho partner đọc dữ liệu nghĩa partner có quyền ghi.” | Endpoint vẫn cần authorization và CSRF policies riêng. |
| “Token CSRF ngăn XSS.” | Script đã chạy trong trusted origin có thể lấy token app đọc được. |
| “HttpOnly chống mọi XSS action.” | XSS có thể gửi request với cookie ngay trong browser. |
| “Vary: Origin phân biệt user A và B.” | Origin không phải identity; cần cache controls và auth. |
| “Access-Control-Max-Age kéo dài session auth.” | Nó lưu preflight permission, không gia hạn session. |
| “Cookie bị block nghĩa CORS chắc chắn sai.” | Có thể do SameSite/Secure/expiry/third-party restrictions. |
| “CORS pass nghĩa request phải thành công.” | Server có thể trả 401/403/409/412/429/5xx. |
| “Curl hoặc Java đọc được response nghĩa browser cũng đọc được.” | Non-browser clients không thực thi SOP/CORS giống browser. |
| “Fetch reject nghĩa POST chắc chắn chưa chạy.” | Server có thể đã thực hiện side effect trước khi response bị chặn. |
| “HTTP/3 bỏ CSRF/CORS.” | HTTP version/framing không thay security semantics. |

## 40. Bài tập tình huống có đáp án

**Tình huống 1 — Hai phạm vi.** Website ngoài gửi được POST bằng form nhưng không đọc được response. Đây là CORS thành công hay CSRF thất bại?

**Đáp án:** Browser có thể **không chia sẻ response theo SOP/CORS**, trong khi POST đã đến backend. Nếu backend thực hiện thao tác khi không đủ CSRF defense, đây có thể là **rủi ro CSRF**. Cần xác minh side effect tại server.

**Tình huống 2 — ACAO và auth.** API trả `Access-Control-Allow-Origin: https://app.example.test`. User không có session có đọc dữ liệu riêng không?

**Đáp án:** **Không được phép nếu backend auth đúng**. ACAO không thay session/token verification.

**Tình huống 3 — CSRF token và quyền.** User A có session và CSRF token đúng, gọi PUT sửa order của user B. Có cho phép không?

**Đáp án:** **Không** nếu A không có quyền. Backend phải kiểm tra **object-level authorization**.

**Tình huống 4 — Auth hợp lệ, CSRF sai.** POST cookie session hợp lệ nhưng CSRF token thiếu; HTTP 403 có phải lỗi CORS?

**Đáp án:** **Không nhất thiết**; có thể server chủ động từ chối CSRF. Nếu actual response có ACAO/ACAC phù hợp, JavaScript vẫn đọc được status 403.

**Tình huống 5 — Preflight 204.** OPTIONS trả 204 với ACAO/ACAM/ACAH đúng. Có chứng minh user được tạo order không?

**Đáp án:** **Không**. Auth, CSRF, authorization và validation chạy trên actual POST.

**Tình huống 6 — Token ở ACRH.** Preflight có `Access-Control-Request-Headers: x-csrf-token`. Server đã nhận CSRF token value chưa?

**Đáp án:** **Chưa**. Preflight chỉ nêu tên header, actual request mới có giá trị.

**Tình huống 7 — OPTIONS không cookie.** Preflight không mang session cookie và bị auth filter trả 401. Sửa thế nào?

**Đáp án:** Cấu hình CORS processing đúng trước/auth riêng cho actual request; không tắt authentication/CSRF trên API.

**Tình huống 8 — Form POST.** Trang ngoài dùng HTML form submit `application/x-www-form-urlencoded`. Có chắc browser preflight không?

**Đáp án:** **Không**. Form submission thường không dùng CORS preflight; backend vẫn cần CSRF protection.

**Tình huống 9 — JSON-only.** API chỉ nhận JSON và trả 415 cho form bodies. Có thể bỏ toàn bộ CSRF defense?

**Đáp án:** **Không nên mặc định**. Cần xác minh strict content-type enforcement, routes khác, ambient credentials và các request paths thực tế.

**Tình huống 10 — GET xóa dữ liệu.** Endpoint `GET /delete-account` gây side effect. CORS có giúp đủ an toàn?

**Đáp án:** **Không**. Thiết kế sai safe-method semantics; chuyển sang unsafe method và bảo vệ CSRF/auth/authorization.

**Tình huống 11 — DELETE idempotent.** DELETE có cần CSRF protection khi dùng session cookie?

**Đáp án:** **Có theo threat model**; idempotent không đồng nghĩa safe.

**Tình huống 12 — Cookie HttpOnly.** Cookie có `HttpOnly`, JS không đọc được. Nó có ngăn CSRF không?

**Đáp án:** **Không**. Browser vẫn có thể tự gửi cookie trong request phù hợp.

**Tình huống 13 — Same-site khác origin.** `app.example.test` gọi `api.example.test`, cookie Lax có thể gửi. Có cần CORS?

**Đáp án:** **Có** vì khác origin; cookie SameSite và SOP/CORS dùng ranh giới khác nhau.

**Tình huống 14 — Sibling untrusted.** `user-content.example.test` đăng nội dung do user tạo. Có nên coi nó trusted chỉ vì SameSite?

**Đáp án:** **Không**. Origin trust/ownership và CSRF policy cần chính xác hơn site relation.

**Tình huống 15 — Bearer tự gắn.** API chỉ chấp nhận bearer trong Authorization, không cookies. CSRF threat giống session cookie không?

**Đáp án:** **Không hoàn toàn**. Attacker không biết token thì không thể tự buộc browser gắn token. Vẫn cần authz/token validation/XSS assessment, và kiểm tra không có ambient credential paths.

**Tình huống 16 — JWT trong cookie.** JWT được browser tự gửi qua `Cookie`. Có thể bị CSRF concern không?

**Đáp án:** **Có**. Stateless token format không loại bỏ ambient credential behavior.

**Tình huống 17 — Authorization preflight pass.** ACAH cho `Authorization`, nhưng bearer token hết hạn. Server nên cho tài nguyên không?

**Đáp án:** **Không**. Backend trả authentication error phù hợp.

**Tình huống 18 — ACAO wildcard.** Fetch `credentials: 'include'` nhận ACAO `*` + ACAC true. Có đọc được response không?

**Đáp án:** **Không**. CORS wildcard ACAO không hợp lệ với mode include.

**Tình huống 19 — Cookie bị block.** Browser dùng `credentials: 'include'` nhưng không có Cookie do SameSite. ACAO `*` có trở thành hợp lệ?

**Đáp án:** **Không**. CORS check dựa vào credentials mode include.

**Tình huống 20 — Set-Cookie.** Server expose Set-Cookie trong ACEH. JS đọc session ID bằng `headers.get('Set-Cookie')` được không?

**Đáp án:** **Không**. Set-Cookie là forbidden response-header name.

**Tình huống 21 — Host-only XSRF cookie.** API trên `api.example.test` đặt cookie `XSRF-TOKEN` host-only; SPA ở `app.example.test` gọi `document.cookie`. Có đọc được không?

**Đáp án:** **Không tự động**. Cookie host scope không cho app sibling đọc host-only cookie của API. Cần thiết kế token bootstrap đúng.

**Tình huống 22 — Signed double submit.** Vì sao không chỉ so CSRF cookie và header giống nhau?

**Đáp án:** Một biến thể naive có thể chịu cookie injection. Signed/session-bound token có thể cải thiện security tùy threat model.

**Tình huống 23 — Origin null.** API chấp nhận `Origin: null` cùng ACAC true cho mọi session users. Có rủi ro?

**Đáp án:** **Có**. Opaque origins khác nhau serialize thành null; không nên mặc định trusted.

**Tình huống 24 — Fake Origin.** Java client tự gửi `Origin: https://app.example.test`. Server có thể coi Origin đó là chứng thực user?

**Đáp án:** **Không**. Non-browser clients có thể tùy ý gửi field; cần auth.

**Tình huống 25 — Fetch Metadata.** Request có `Sec-Fetch-Site: same-site`. Có chứng minh source origin đáng tin không?

**Đáp án:** **Không**; sibling origin có thể do bên không trusted kiểm soát.

**Tình huống 26 — XSS.** Attacker chạy script ngay trên app trusted origin, lấy CSRF token mà app đọc được. CORS/CSRF có chặn hết không?

**Đáp án:** **Không**. Đây là XSS threat model; phải phòng chống XSS và giới hạn quyền.

**Tình huống 27 — Logout GET.** Site dùng `GET /logout` để thay đổi session. Có nên làm thế?

**Đáp án:** **Không nên**; logout là state-changing action, cần method và CSRF protection phù hợp.

**Tình huống 28 — Login CSRF.** Nạn nhân bị đưa vào phiên tài khoản attacker, sau đó lưu thông tin cá nhân vào đó. Có phải CSRF concern?

**Đáp án:** **Có**, đây là một dạng login CSRF/session confusion risk.

**Tình huống 29 — 401 vs 403.** Session không hợp lệ khác user không có quyền thế nào?

**Đáp án:** Authentication failure thường liên quan `401` hoặc login flow; authorization denial thường `403`. Contract/framework có thể quyết định chi tiết.

**Tình huống 30 — 412.** PUT có If-Match nhận 412. Có phải CSRF token sai?

**Đáp án:** **Không**. `412 Precondition Failed` thường liên quan HTTP precondition như ETag không khớp.

**Tình huống 31 — Vary Origin.** User A và B cùng origin; response A bị CDN trả cho B dù có `Vary: Origin`. Vì sao?

**Đáp án:** `Vary: Origin` không phân biệt user identity. Cần cache privacy/authorization.

**Tình huống 32 — Access-Control-Max-Age.** Server trả Max-Age 600. User mất quyền PUT sau một phút. Backend vẫn phải từ chối?

**Đáp án:** **Có**. Preflight cache không giữ quyền user; authz kiểm tra trên actual request.

**Tình huống 33 — Gateway.** Controller có ACAO nhưng gateway trả 502 thiếu ACAO. JS chỉ thấy Fetch reject. Nên kiểm tra tầng nào?

**Đáp án:** **Gateway/error-response path** cùng Network/logs; không kết luận controller đã chạy.

**Tình huống 34 — Curl.** Curl đọc được response profile với Origin giả, mặc dù browser CORS chặn. Có chứng minh CORS có lỗ hổng?

**Đáp án:** **Không tự nó**. Curl không áp dụng SOP/CORS như browser; server phải dùng auth để bảo vệ dữ liệu.

**Tình huống 35 — POST và retry.** POST đã tạo đơn nhưng browser không đọc được response do ACAO sai. Có nên retry ngay?

**Đáp án:** **Không**. Xác minh outcome/idempotency key trước để tránh side effects lặp.

**Tình huống 36 — API qua BFF.** Browser gọi same-origin BFF nhưng BFF dùng session cookie. Có hết nguy cơ CSRF không?

**Đáp án:** **Không**. CORS cho hop browser có thể không cần nhưng CSRF threat với cookie vẫn cần đánh giá.

**Tình huống 37 — HTTP/3.** API chuyển từ HTTP/1.1 sang HTTP/3. Có thay đổi quy tắc ACAO hoặc việc server kiểm tra CSRF token không?

**Đáp án:** **Không**. Giao thức truyền tải/framing thay đổi, security semantics vẫn cần giữ.

## 41. Bài lab tổng hợp: ba phép thử độc lập

**Chỉ thực hiện trong môi trường thử nghiệm do bạn sở hữu hoặc được phép sử dụng.** Các endpoints trong bài lab phải là mock/staging, không phát sinh chuyển tiền, thay đổi quyền, xóa dữ liệu hoặc tài nguyên thật.

### Chuẩn bị mô hình

```text
Trusted frontend:  https://app.example.test
Untrusted origin:  https://untrusted.example.org
API mock:          https://api.example.test

GET  /api/public/ping          → 200 JSON không cần auth
GET  /api/account/me           → Session cookie, trả 200/401
PUT  /api/account/preferences  → Session + CSRF token + authorization
GET  /api/csrf                 → Trả CSRF token đúng session/context
```

Mọi endpoint cần có logic mock phù hợp, logs, không dùng người dùng hoặc secrets thật.

### Vòng A — CORS response visibility

Từ **trusted frontend**:

```js
const response = await fetch('https://api.example.test/api/public/ping', {
  credentials: 'omit'
});
console.log(response.status, await response.json());
```

Server trả ACAO cho trusted frontend hoặc `*` nếu endpoint thật sự public. Từ **untrusted origin**, quan sát behavior theo policy đã cấu hình. Nếu server không cấp ACAO cho untrusted, JS **không được đọc** response CORS.

**Mục tiêu học:** CORS kiểm soát **browser response access** chứ không quyết định backend có tài nguyên công khai hay user có quyền không.

### Vòng B — Authentication/authorization

Trong trusted frontend, so sánh:

1. Request `GET /api/account/me` **không có session**.
2. Request với **session hợp lệ**.
3. Request với **session user A** đến mock order thuộc user B.

Expected conceptual results:

| Request | Server nên xử lý |
|---|---|
| Không session | Authentication failure hoặc login flow |
| Có session đúng user | Có thể trả dữ liệu user đã xác thực |
| User A truy cập resource B | Authorization denial hoặc resource hiding phù hợp |

**Mục tiêu học:** ACAO/ACAC có thể giống nhau trên cả ba responses, nhưng HTTP status/body khác nhau vì authn/authz.

### Vòng C — CSRF protection

Với session test hợp lệ, gửi `PUT` mock endpoint:

```js
const url = 'https://api.example.test/api/account/preferences';

// 1) Không có CSRF token: kỳ vọng server từ chối.
const withoutToken = await fetch(url, {
  method: 'PUT',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ theme: 'dark' })
});
console.log('Without token:', withoutToken.status);

// 2) Có CSRF token đúng, theo contract của backend mock.
const bootstrap = await fetch('https://api.example.test/api/csrf', {
  credentials: 'include'
});
if (!bootstrap.ok) throw new Error('CSRF bootstrap failed');
const csrf = await bootstrap.json();
const withToken = await fetch(url, {
  method: 'PUT',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ theme: 'dark' })
});
console.log('With token:', withToken.status);
```

**Mục tiêu học:** Browser có thể preflight cả hai PUTs, nhưng **server chỉ thực hiện side effect khi CSRF check, authentication, authorization và validation đạt**. CORS permission không thay token verification.

### Đọc kết quả theo ma trận

| Quan sát | Đánh giá đúng |
|---|---|
| Fetch reject, không có Response | Kiểm tra CORS/network/transport/CSP, không tự suy 403 |
| Response 401 đọc được | Auth/session failure, CORS có thể vẫn hợp lệ |
| Response 403 đọc được khi thiếu CSRF token | CSRF check có thể đã chặn |
| Response 403 đọc được với token đúng nhưng sai quyền | Authorization denial |
| Response 200 nhưng JS không đọc được | CORS visibility có thể sai, **backend có thể đã chạy** |
| OPTIONS 204 rồi PUT 403 | Preflight pass không cấp quyền thực hiện nghiệp vụ |

**Không tạo một trang tấn công thật hay thử cross-site requests trên dịch vụ không được phép.** Chỉ dùng mock/staging để kiểm tra các tình huống trên.

## 42. Checklist thiết kế và triển khai

1. **Xác định source origin** chính xác theo scheme, hostname, effective port.
2. **Phân biệt same-origin và same-site**; cùng registrable domain chưa bảo đảm cùng trust.
3. **Phân loại endpoint**: public read, private read, state-changing, login, logout, CSRF bootstrap.
4. **Định nghĩa CORS allowlist** theo trusted origins, không phản chiếu mọi `Origin` với ACAC true.
5. **Không dùng ACAO `*` với Fetch credentials mode include**.
6. **Với include, ACAO phải khớp origin cụ thể và ACAC là `true`** khi API cho phép.
7. **Cho preflight ACAM/ACAH đúng method/header names**, đặc biệt Authorization/CSRF custom headers.
8. **Không xem preflight như authentication hoặc CSRF token verification**.
9. **Hiểu preflight OPTIONS thông thường không mang credentials**.
10. **Kiểm tra credentials mode Fetch**: omit, same-origin, include.
11. **Kiểm tra Cookie Domain/Path/Secure/HttpOnly/SameSite/expiry/partitioning**.
12. **Không kỳ vọng `Set-Cookie` đọc được từ Fetch Response.headers**.
13. **Không suy cookie HttpOnly tự chống CSRF**, vì browser vẫn có thể gửi cookie.
14. **Không dùng SameSite làm lớp phòng vệ CSRF duy nhất** nếu threat model cần bảo vệ thêm.
15. **Không coi same-site sibling subdomain mặc nhiên trusted**.
16. **Xác định ambient credentials** nào backend thực sự chấp nhận: cookie, HTTP auth, TLS client cert hoặc credential mechanisms khác.
17. **Phân biệt JWT trong cookie với Bearer token do JS tự gắn**.
18. **Không quyết định CSRF policy chỉ dựa vào tên công nghệ JWT**.
19. **Dùng CSRF token có entropy và binding phù hợp** cho mô hình dựa trên session.
20. **Kiểm tra CSRF token trên actual unsafe request trước side effect**.
21. **Không đưa CSRF tokens vào URLs/logs/shared caches**.
22. **Cân nhắc signed/session-bound double-submit** thay naive token comparison nếu theo mô hình đó.
23. **Thiết kế bootstrap token rõ ràng** cho cross-origin SPA; kiểm tra host-only cookie scope.
24. **Xem CSRF token lifecycle sau login/logout/session rotation**.
25. **Không tắt Spring Security CSRF vô điều kiện để sửa 403**.
26. **Tích hợp Spring CORS trước/đúng với security filter chain** để OPTIONS được xử lý.
27. **Áp authentication cho mọi private endpoints**, không dựa vào ACAO.
28. **Áp authorization theo resource/tenant/user**, tránh object-level access flaws.
29. **Giữ HTTP safe methods thật sự safe**; không dùng GET/HEAD cho side effects theo ý định.
30. **Không xem PUT/DELETE idempotent là miễn CSRF**.
31. **Kiểm tra form-encoded/multipart/text/plain routes**; đừng nghĩ JSON-only tự giải quyết mọi CSRF.
32. **Sử dụng Origin/Referer checks khi phù hợp**, có fallback rõ cho missing/null.
33. **Cân nhắc Fetch Metadata resource isolation policy**, nhưng kiểm tra sibling subdomain trust.
34. **Phòng chống XSS riêng**; CORS/CSRF token không chặn script đã chạy trong trusted origin.
35. **Giữ Cache-Control private/no-store thích hợp cho dữ liệu riêng và token responses**.
36. **Sử dụng Vary: Origin khi ACAO thay đổi theo Origin và HTTP cache liên quan**.
37. **Không dùng `Vary: Origin` để phân biệt người dùng**, vì hai users có thể cùng source origin.
38. **Đọc 401/403 theo error contract**, không mặc định CORS failure.
39. **Cấu hình ACAO/ACAC cho error responses của gateway/security filters** khi trusted frontend cần đọc.
40. **Không retry POST/PUT mù quáng khi Fetch reject**, xác minh outcome/idempotency trước.
41. **Kiểm tra redirect chain và cookie/Authorization forwarding** khi URL đổi origin.
42. **Dùng browser DevTools để xác nhận browser CORS behavior**, curl/Java để kiểm tra HTTP riêng.
43. **Kiểm thử HTTP/1.1–HTTP/3 nếu cần**, nhưng không giả định phiên bản giao thức thay CORS/CSRF.
44. **Thêm logging/audit có request ID nhưng không lộ session/token/CSRF secrets**.
45. **Định kỳ kiểm thử ba lớp độc lập**: CORS visibility, CSRF side-effect denial, authentication/authorization.

## 43. Tóm tắt nhanh theo vai trò

| Vai trò | Những câu hỏi phải trả lời |
|---|---|
| **Frontend developer** | Fetch credentials mode đúng chưa? Có lấy/gửi CSRF token theo contract? Phân biệt HTTP 401/403 và Fetch rejection chưa? |
| **Backend developer** | Có kiểm tra authn/authz trên từng resource? CSRF guard chạy trước side effects? Origin/CORS allowlist đúng chưa? |
| **Security engineer** | Trust boundaries, sibling subdomains, XSS, cookie policy, login/logout CSRF và token binding đã được đánh giá? |
| **Platform/gateway team** | OPTIONS preflight, actual errors, ACAO/ACAC, Vary/cache và redirects có nhất quán qua mọi tầng? |
| **QA engineer** | Đã thử happy path và denied origin, missing/invalid token, expired session, wrong user/tenant, CDN errors và network failures? |

**Kết luận:** Trong hành trình HTTP request–response của ứng dụng browser:

- **CORS/SOP** điều chỉnh việc **browser chia sẻ dữ liệu response giữa các origins** và khi nào một request cần preflight.
- **CSRF protection** bảo vệ **ý định thực hiện thao tác thay đổi trạng thái**, đặc biệt khi browser tự gắn session cookies hoặc ambient credentials.
- **Authentication** xác minh danh tính; **authorization** xác minh quyền trên **resource cụ thể**.

Một request có thể **qua CORS nhưng bị từ chối vì CSRF**, **qua CSRF nhưng bị từ chối vì không có quyền**, hoặc **đã gây side effect nhưng JavaScript không đọc được response do CORS**. Những trường hợp đó không mâu thuẫn: mỗi cơ chế giải quyết **một câu hỏi khác nhau**. Thiết kế tốt phải phối hợp cả ba cùng HTTP method semantics, cookie policies, cache/redirect controls và bảo mật Java backend, thay vì cố “sửa tất cả” bằng một header ACAO hoặc bằng cách tắt CSRF.

### Tài liệu tham khảo

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, credentials mode và preflight.
- [WHATWG Fetch Standard — Credentials mode](https://fetch.spec.whatwg.org/#concept-request-credentials-mode): `omit`, `same-origin`, `include`.
- [WHATWG Fetch Standard — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): request/response preflight và permissions.
- [WHATWG Fetch Standard — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): lý do `Set-Cookie` không đọc được qua Fetch.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): xác định/serialize origin.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): safe/idempotent methods, 401/403, redirects và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): private/no-store, `Vary` và shared caches.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): ranh giới đọc dữ liệu giữa origins.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): ACAO, preflight và credentialed responses.
- [MDN — Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): credentials mode trong Fetch.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): cookie attributes và SameSite.
- [MDN — Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site): Fetch Metadata request context.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer token, signed double-submit, Origin checks, Fetch Metadata, SameSite.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): lý do chống XSS cần thiết song song CSRF.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): phân quyền theo tài nguyên/ngữ cảnh.
- [Spring Security — Cross Site Request Forgery](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF trong Spring Security 6, token repositories và SPA considerations.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): tích hợp CORS và SecurityFilterChain.
- [Spring Framework — Web MVC CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): cấu hình origins, headers, methods và credentials.
