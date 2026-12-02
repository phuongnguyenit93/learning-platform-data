# Phân biệt CORS với cơ chế xác thực và phân quyền

Một ứng dụng web chạy tại `https://app.example.test` gọi API tại `https://api.example.test`. Trình duyệt báo lỗi CORS, dù API có thể trả `200 OK` khi kiểm tra bằng cURL. Nhóm phát triển vội thêm `Access-Control-Allow-Origin: *`, nhưng ứng dụng vẫn có thể không gửi được cookie, trong khi một người có token của khách hàng A lại thử truy cập đơn hàng của khách hàng B.

Ba tình huống trên liên quan tới **ba cơ chế khác nhau**:

- **CORS (Cross-Origin Resource Sharing):** chính sách phối hợp giữa browser và server, quyết định khi nào **JavaScript trong một origin** được truy cập nội dung phản hồi từ **origin khác**.
- **Authentication (xác thực):** xác định caller là ai, credential có hợp lệ và thích hợp với API hay không.
- **Authorization (phân quyền):** xác định caller đã xác thực **được thực hiện hành động cụ thể trên tài nguyên cụ thể** hay không.

**CORS không thay thế authentication, authorization hoặc CSRF protection.** Cấu hình CORS đúng giúp ứng dụng trình duyệt tích hợp được với API và hạn chế một số cách đọc dữ liệu cross-origin. Nó không chặn được mọi request từ Internet, không cấp quyền người dùng và không bảo vệ API trước client phi trình duyệt.

Bài học thuộc chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu của module là thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ HTTP/request-response tới schema, bảo mật, độ tin cậy và hiệu năng. Ở đây chúng ta tập trung vào **ranh giới trách nhiệm của CORS**, cách triển khai preflight/credentials đúng, phân biệt lỗi CORS với `401`/`403`, kiểm soát CSRF và kiểm thử ở cả browser lẫn server.

Các domain, token, đường dẫn, role và chính sách dưới đây là **ví dụ học tập**, không phải dịch vụ hoặc credential thật.

## 1. Ba câu hỏi bảo mật khác nhau

Giả sử client gọi:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Có ít nhất ba quyết định phải được phân biệt:

| Câu hỏi | Chủ thể quyết định | Dữ liệu thường được xét | Kết quả |
|---|---|---|---|
| JavaScript tại `https://app.example.test` có được đọc response của `https://api.example.test`? | **Trình duyệt**, dựa vào response header CORS từ server | `Origin`, `Access-Control-Allow-Origin`, credentials mode và các header CORS khác | Cho/không cho **JS truy cập response** |
| Request có được xác thực? | **API/auth infrastructure** | Bearer token, session cookie, chữ ký, issuer/audience, expiry | Actor/session hợp lệ hoặc lỗi xác thực |
| Actor này có được đọc `ord_2048`? | **API/domain authorization** | Subject, action, resource ID, tenant, ownership, role, scope và trạng thái | Allow/deny **đọc tài nguyên cụ thể** |

Một sơ đồ khái quát:

```mermaid
flowchart TD
    A["JavaScript trên app.example.test"] --> B["Browser gửi request tới API"]
    B --> C{"Có cần CORS preflight?"}
    C -->|Có| D["Browser kiểm tra response OPTIONS"]
    D -->|Không cho phép| E["Browser không gửi actual request"]
    D -->|Cho phép| F["Gửi actual request"]
    C -->|Không| F
    F --> G["API xác thực credential"]
    G --> H["API phân quyền action + resource"]
    H --> I["API trả HTTP response"]
    I --> J{"Browser chấp nhận CORS response?"}
    J -->|Có| K["JavaScript đọc status/body/headers được expose"]
    J -->|Không| L["JavaScript không đọc được response"]
```

**Lưu ý:** với request không cần preflight, API **có thể đã thực hiện thao tác và gửi response** trước khi browser áp dụng kiểm tra CORS lên response. Vì vậy không thể xem một thông báo CORS ở frontend là bằng chứng rằng backend chưa xử lý request.

## 2. Origin và Same-Origin Policy là gì?

Một **origin** trong mô hình web thường được xác định bởi bộ ba:

```text
scheme + host + port
```

Ví dụ với trang `https://app.example.test`:

| Địa chỉ đích | Cùng origin? | Vì sao |
|---|---|---|
| `https://app.example.test/home` | Có | Cùng scheme, host, cổng mặc định |
| `https://api.example.test/orders` | **Không** | Host khác |
| `http://app.example.test/home` | **Không** | Scheme khác |
| `https://app.example.test:8443/home` | **Không** | Port khác |
| `https://app.example.test:443/home` | Có | 443 là cổng HTTPS mặc định |
| `https://sub.app.example.test/home` | **Không** | Host khác |

**Same-Origin Policy (SOP)** của trình duyệt giới hạn nhiều kiểu truy cập giữa các origin, đặc biệt việc script đọc nội dung từ origin khác. CORS là cơ chế để server **cho phép một số trường hợp cross-origin** theo các quy tắc Fetch/browser.

Hai tên miền phụ như `app.example.test` và `api.example.test` có thể cùng thuộc một **site** khi xét cookie SameSite, nhưng vẫn là **hai origin khác nhau**. **Same-site không đồng nghĩa same-origin**; đây là chỗ dễ nhầm khi cấu hình cookie và CORS.

### CORS không áp dụng cho tất cả lưu lượng theo cùng một cách

- Trình duyệt áp dụng CORS cho các yêu cầu `fetch`/`XMLHttpRequest` cross-origin và một số loại tài nguyên khác theo Fetch.
- Truy cập điều hướng thông thường, HTML form và nhiều cơ chế nhúng có quy tắc riêng; **không phải mọi request cross-origin đều bị chặn trước khi gửi**.
- cURL, Postman, backend service, scheduled job và mobile native client **không bị ràng buộc bởi chính sách CORS của browser theo cách tương tự**.
- CORS không phải firewall hay lớp kiểm tra danh tính người gọi.

Vì thế, nếu API chỉ an toàn khi “trình duyệt từ origin lạ không đọc được response”, hệ thống vẫn thiếu những lớp kiểm tra cần thiết ở server.

## 3. CORS bảo vệ điều gì — và không bảo vệ điều gì?

CORS là một cơ chế **chia sẻ cross-origin có điều kiện** trong môi trường trình duyệt. Server có thể nói: “Trang tại origin A được phép đọc response của tôi”, bằng những response header như `Access-Control-Allow-Origin`.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"id":"ord_2048","status":"confirmed"}
```

Với request từ `Origin: https://app.example.test`, browser có thể cho JavaScript đọc body khi các điều kiện CORS liên quan đều đạt. Với origin không được cho phép, browser sẽ chặn script đọc body dù server trả về các bytes trong kết nối mạng.

**CORS không tự:**

1. Xác minh JWT, API key, session cookie hoặc chữ ký request.
2. Kiểm tra `user_17` có quyền đọc `ord_2048` hay không.
3. Chặn cURL hay backend giả mạo một giá trị `Origin`.
4. Bảo đảm request từ website lạ không tới server.
5. Ngăn CSRF nếu endpoint dựa vào cookie và thiếu cơ chế chống CSRF thích hợp.
6. Chống SQL injection, SSRF, mass assignment, abuse, brute force hay DDoS.
7. Biến API công khai thành API riêng tư chỉ bằng cách không bật CORS.
8. Thay thế TLS, kiểm tra input, rate limit hoặc lưu trữ secret an toàn.

Có thể hiểu ngắn gọn: **CORS quyết định tính khả dụng của response đối với mã JavaScript cross-origin trong browser; authorization quyết định khả năng truy cập tài nguyên ở server.**

## 4. Request cross-origin đơn giản: khi nào không có preflight?

Một số request thuộc nhóm CORS **safelisted** có thể được browser gửi thẳng, không yêu cầu gửi OPTIONS preflight trước. Điều này phụ thuộc **method, header và Content-Type cùng các ràng buộc của Fetch**, chứ không chỉ số lượng header.

Ví dụ một GET từ JavaScript:

```javascript
const response = await fetch(
  "https://api.example.test/v1/catalog/products",
  { method: "GET" }
);

const products = await response.json();
```

Browser có thể gửi:

```http
GET /v1/catalog/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*
```

Nếu server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"items":[{"id":"SKU-51","name":"Notebook"}]}
```

JavaScript có thể đọc response. Nếu **thiếu** `Access-Control-Allow-Origin` hoặc giá trị không khớp chính sách, browser có thể chặn JavaScript đọc phản hồi, dù HTTP ở tầng mạng vẫn là `200`.

### Điều kiện “simple” không đồng nghĩa an toàn

Một form POST có `Content-Type: application/x-www-form-urlencoded` hoặc `text/plain` có thể không cần preflight trong những trường hợp phù hợp. **Không được suy ra “không preflight = không có nguy cơ CSRF”**. Ngược lại, preflight cũng không bảo đảm đã xác thực user.

Thực tế, có những request **được gửi tới server trước khi JavaScript biết có được đọc response hay không**. API có side effect cần tự kiểm tra authentication, authorization, anti-CSRF nếu áp dụng, idempotency và invariant.

## 5. Preflight OPTIONS: browser hỏi trước khi gửi actual request

Với request không thuộc nhóm được gửi trực tiếp — ví dụ `PATCH`, header `Authorization`, hoặc `POST` với `Content-Type: application/json` — browser thường gửi **CORS preflight** trước.

Giả sử ứng dụng muốn sửa địa chỉ đơn hàng qua bearer token:

```javascript
const response = await fetch(
  "https://api.example.test/v1/orders/ord_2048",
  {
    method: "PATCH",
    headers: {
      "Authorization": "Bearer <access-token>",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      shippingAddress: { city: "Đà Nẵng" }
    })
  }
);
```

`PATCH` và các request header trong ví dụ khiến browser cần preflight (khi chưa có kết quả preflight phù hợp trong cache). Preflight thường có dạng:

```http
OPTIONS /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type
```

Server cho phép:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PATCH, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Sau khi browser xác nhận CORS policy cho preflight, nó mới gửi **actual PATCH**:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"shippingAddress":{"city":"Đà Nẵng"}}
```

API có thể xác thực bearer token và kiểm tra quyền trên `ord_2048` rồi trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: private, no-store

{"id":"ord_2048","shippingAddress":{"city":"Đà Nẵng"}}
```

**Phải có CORS header phù hợp trên actual response** nếu frontend cần đọc response; preflight thành công **không tự làm** actual response được JS đọc.

### Preflight không phải request nghiệp vụ

- OPTIONS preflight là một bước **được browser gửi để kiểm tra CORS policy**, không phải một lần sửa đơn.
- Nó thường không gửi bearer token từ JavaScript hoặc session cookie như actual request; server không nên bắt preflight phải có quyền `orders.update`.
- Preflight không được tạo đơn, hủy đơn hoặc làm thay đổi business state.
- Server có thể quyết định cho phép method/header về mặt CORS mà **vẫn từ chối actual request** nếu không xác thực hoặc không đủ quyền.
- Browser có thể cache kết quả preflight trong thời hạn cho phép; không phải request nào cũng có OPTIONS mới.

**Cần phân biệt** `OPTIONS` dùng để tra khả năng HTTP của tài nguyên với **CORS preflight**, thường nhận biết nhờ `Origin` cùng `Access-Control-Request-Method`.

## 6. Các header CORS và ý nghĩa cụ thể

| Header | Hướng | Vai trò |
|---|---|---|
| `Origin` | Request | Origin của ngữ cảnh phát sinh request theo browser |
| `Access-Control-Request-Method` | Preflight request | Method browser định dùng cho actual request |
| `Access-Control-Request-Headers` | Preflight request | Những tên request header không safelisted mà browser muốn dùng |
| `Access-Control-Allow-Origin` | Response | Origin được phép đọc response, hoặc `*` trong trường hợp phù hợp |
| `Access-Control-Allow-Methods` | Preflight response | Những method được phép dùng cross-origin theo policy |
| `Access-Control-Allow-Headers` | Preflight response | Những request header được phép dùng cross-origin |
| `Access-Control-Allow-Credentials` | Response | Cho phép credentialed CORS response trong những điều kiện liên quan |
| `Access-Control-Expose-Headers` | Actual response | Những response header bổ sung mà JavaScript được đọc |
| `Access-Control-Max-Age` | Preflight response | Gợi ý thời gian browser cache quyền preflight |
| `Vary` | Response | Thông báo những request header ảnh hưởng lựa chọn representation/CORS để cache xử lý đúng |

### Các cặp rất dễ nhầm

- `Access-Control-Allow-Headers` **không cho phép server trả thêm response header** để JavaScript đọc; việc đó thuộc `Access-Control-Expose-Headers`.
- `Access-Control-Allow-Methods` **không nói user được quyền thực hiện method**; nó là chỉ dẫn CORS cho browser.
- `Access-Control-Allow-Origin` **không cấp quyền truy cập DB**; server vẫn phải đánh giá credentials và resource.
- `Access-Control-Max-Age` **không kéo dài session/token**; nó chỉ liên quan cache preflight.
- `Origin` không phải token tin cậy hay bằng chứng user thuộc tổ chức nào.
- `Access-Control-Allow-Origin` thông thường là **một origin cụ thể hoặc `*`**, không phải danh sách origin nối bằng dấu phẩy.

Ví dụ sai:

```http
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

Browser không hiểu đó là allowlist hợp lệ theo định dạng header này. Nếu cho phép hai origin, server cần đối chiếu `Origin` với allowlist, rồi trả **một origin tương ứng** trong response và dùng `Vary: Origin` khi response phụ thuộc Origin.

## 7. Credentials: CORS và cookie phải khớp cả hai phía

Một SPA có thể dùng **session cookie** thay vì gắn bearer token thủ công. Với request cross-origin cần gửi cookie, frontend có thể viết:

```javascript
const response = await fetch(
  "https://api.example.test/v1/me",
  { credentials: "include" }
);
```

Khi đáp ứng các điều kiện browser/cookie, actual request có thể mang:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: session=<session-value>
```

Để JavaScript đọc credentialed response, server cần trả **origin cụ thể** và cho phép credentials:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store

{"id":"u17","displayName":"Lan"}
```

**Không dùng**:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

cho một CORS response yêu cầu credentials mode `include`; wildcard `*` không đáp ứng được điều kiện credentialed CORS của browser.

### Những điều kiện bổ sung rất quan trọng

1. Browser phải được cấu hình gửi credentials (`credentials: "include"` khi thích hợp).
2. Cookie phải thực sự đủ điều kiện theo **domain/path, `Secure`, `SameSite`, browser privacy policy** và hoàn cảnh site.
3. Response phải có `Access-Control-Allow-Origin` khớp origin và `Access-Control-Allow-Credentials: true` khi dùng credentials mode `include`.
4. Server phải **xác thực session** từ cookie và phân quyền trên resource. CORS không tự chứng minh cookie hợp lệ.
5. Khi dùng cookie để xác thực thao tác thay đổi trạng thái, cần kiểm tra **CSRF protection** riêng theo mô hình đe dọa.

**Không nên** thêm `Cookie` vào `Access-Control-Allow-Headers` như thể JavaScript được tùy ý đặt `Cookie`: đây là request header do browser quản lý và bị hạn chế. `Set-Cookie` cũng không trở thành response header cho JavaScript đọc chỉ vì thêm nó vào `Access-Control-Expose-Headers`.

### Bearer token có khác không?

Một ứng dụng dùng:

```javascript
fetch("https://api.example.test/v1/orders", {
  headers: { Authorization: "Bearer <access-token>" }
});
```

thường kích hoạt preflight vì `Authorization` không thuộc nhóm request header CORS safelisted. Server phải cho phép header đó trong preflight. Nhưng **thực sự xác thực token và kiểm tra scope/resource** là việc của API khi xử lý actual request.

Không nên coi bearer token an toàn chỉ vì browser biết gửi nó; cần chống XSS, lưu trữ token phù hợp, hạn chế scope, expiry và kiểm tra token ở server.

## 8. CORS với SameSite cookie: “site” khác “origin”

Cookie có các thuộc tính khác nhau cho mục đích khác nhau:

- `Secure`: cookie chỉ được truyền qua kết nối bảo mật thích hợp theo browser policy.
- `HttpOnly`: JavaScript không thể đọc cookie qua `document.cookie`; không tự ngăn CSRF.
- `SameSite`: ảnh hưởng việc cookie được gửi trong bối cảnh cross-site.
- `Domain` và `Path`: giới hạn phạm vi cookie được gửi.

Ví dụ một cookie:

```http
Set-Cookie: session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Trong trường hợp app `https://app.example.test` và API `https://api.example.test`, chúng là **cross-origin** nhưng thường **same-site** theo mô hình site của browser khi scheme/site phù hợp. Vì vậy `SameSite=Lax` không tự giải quyết câu hỏi CORS giữa hai subdomain, và `fetch` vẫn có yêu cầu credentials mode riêng.

Nếu app và API thực sự **cross-site**, cookie `SameSite=None; Secure` thường là điều kiện cần để cho phép cookie trong bối cảnh đó, nhưng **browser có thể tiếp tục hạn chế third-party cookies**. Không thể sửa mọi vấn đề bằng cách đổi SameSite và bật CORS.

| Vấn đề | Cơ chế chính |
|---|---|
| Script ở origin A đọc response từ origin B | CORS/SOP |
| Cookie có được browser gửi trong bối cảnh site? | Cookie attributes, SameSite và browser policy |
| API biết cookie thuộc session nào? | Session authentication |
| Session được sửa đơn cụ thể? | Object/action authorization |
| Website khác lợi dụng cookie để kích hoạt request không mong muốn? | CSRF defense |
| Cookie bị đọc bởi JavaScript bị chèn vào cùng origin? | `HttpOnly` giúp giảm nguy cơ đọc trực tiếp; cần chống XSS và các biện pháp khác |

**Không đánh đồng “cookie gửi được” với “JavaScript được phép đọc response” hoặc “caller được quyền trên tài nguyên”.**

## 9. CORS không phải CSRF protection

**CSRF (Cross-Site Request Forgery)** xảy ra khi một trang/nguồn không đáng tin thúc đẩy browser gửi request tới ứng dụng khác, lợi dụng credential được browser tự gửi, thường là cookie phiên.

Giả sử API có endpoint thay đổi trạng thái và phụ thuộc session cookie. Một trang lạ có thể cố gửi yêu cầu từ browser. Nếu request thuộc nhóm có thể gửi mà **không cần preflight**, trình duyệt có thể **gửi request thật** dù không cho script trang lạ đọc response.

```mermaid
sequenceDiagram
    participant X as Trang web lạ
    participant B as Browser có session API
    participant A as API
    X->>B: Thúc đẩy request tới API
    Note over B: Có thể gửi request theo<br/>quy tắc cookie và Fetch
    B->>A: Actual request nếu được phép gửi
    A->>A: Phải xác thực + phân quyền + kiểm tra CSRF
    A-->>B: Response
    Note over B: CORS có thể chặn script<br/>đọc response, nhưng API đã nhận request
```

**Bật hoặc tắt CORS không tự bảo vệ các thao tác dựa vào cookie khỏi CSRF.** Một chính sách anti-CSRF có thể kết hợp:

1. **CSRF token** gắn session và được kiểm chứng phía server, phù hợp mô hình client.
2. Kiểm tra `Origin`, hoặc `Referer` khi cần và có chính sách rõ cho header thiếu, như **lớp phòng vệ bổ sung**.
3. `SameSite` cookie phù hợp, hiểu giới hạn cross-site/same-site.
4. Không thực hiện thao tác thay đổi trạng thái qua `GET`.
5. Kiểm tra content type, method và custom headers theo contract như **phòng vệ bổ sung**, không xem preflight là chứng nhận tuyệt đối.
6. Xác thực, phân quyền và giới hạn tác động ngay tại business operation.

Origin checking có thể hữu ích cho CSRF nhưng **không thay thế** quyền trên từng resource: nếu một user hợp lệ yêu cầu hủy đơn của người khác, same-origin vẫn không cho phép hành động đó.

### CORS có hạn chế đọc, không bảo đảm chặn side effect

Một lỗi tư duy thường gặp:

> “Website khác không nằm trong allowlist CORS, nên họ không thể gửi POST tạo thanh toán.”

Kết luận này **không được bảo đảm**. Với một số request, browser có thể gửi actual request trước khi áp dụng kiểm tra quyền đọc response; non-browser client thì không bị browser CORS policy. API phải tự ngăn request không hợp lệ, kiểm tra CSRF nếu dựa vào ambient credentials, và dùng idempotency/đối soát cho giao dịch có side effect.

## 10. Authentication: server xác minh credential, không nhìn CORS để suy danh tính

Authentication là quá trình xác định caller. Các cơ chế thường gặp trong API:

| Cơ chế | Thông tin đáng tin cần kiểm chứng | CORS đóng vai trò gì? |
|---|---|---|
| Bearer access token | Chữ ký/issuer/audience/expiry/scope hoặc introspection, theo token type | Browser phải được phép gửi `Authorization`; token vẫn do API kiểm chứng |
| Session cookie | Session ID, trạng thái session, expiry và security policy | Browser cần credentials mode/cookie policy; CORS không xác thực cookie |
| mTLS | Chứng chỉ và kết nối được xác thực, mapping danh tính | CORS không thay thế handshake; phần lớn là server-to-server |
| HMAC/signed request | Key, chữ ký, payload, timestamp/nonce, replay policy | CORS không xác minh chữ ký |
| API key | Key hợp lệ, quyền/quota và cách lưu giữ | CORS không giúp API key trở thành secret trong JS công khai |

Ví dụ với bearer token:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <invalid-token>
```

Ngay cả khi origin được cho phép, API vẫn phải từ chối authentication:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/authentication-required",
  "title":"Authentication required",
  "status":401,
  "code":"AUTHENTICATION_REQUIRED"
}
```

`Access-Control-Allow-Origin` ở đây **cho phép frontend hợp lệ đọc lỗi 401**, không phải lý do khiến authentication thất bại hoặc thành công.

## 11. Authorization: cùng token nhưng không nhất thiết được xem cùng tài nguyên

Một token hợp lệ mang scope `orders:read` cũng chưa đủ để đọc mọi đơn.

Giả sử:

- User `u17` có token hợp lệ và là chủ đơn `ord_2048` trong tenant A.
- `ord_9999` thuộc người khác trong tenant B.

Client gọi:

```http
GET /v1/orders/ord_9999 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <valid-u17-token>
```

Request có origin hợp lệ và token hợp lệ **vẫn phải bị chặn** nếu `u17` không có quyền xem `ord_9999`.

Một API có thể trả `403 Forbidden`, hoặc `404 Not Found` theo chính sách che tồn tại tài nguyên:

```http
HTTP/1.1 404 Not Found
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/resource-unavailable",
  "title":"Resource unavailable",
  "status":404,
  "code":"RESOURCE_UNAVAILABLE"
}
```

**BOLA/IDOR** không được ngăn bằng cách chỉ cấu hình CORS chặt chẽ. Một người dùng có thể gọi API từ **chính ứng dụng được allowlist** rồi thay ID trong URL. Phân quyền phải xem **subject + action + resource + tenant/ownership + context** ở server.

### Ví dụ kiểm tra ở service/data layer

```typescript
async function readOrder(actor: Actor, orderId: string) {
  requireScope(actor, "orders:read");

  const order = await db.orders.findOne({
    id: orderId,
    tenantId: actor.activeTenantId
  });

  if (!order) throw resourceUnavailable();

  authorize(actor, "orders.read", order);
  return serializeOnlyAllowedFields(actor, order);
}
```

Đây là pseudocode. Điều kiện tenant trong query cần lấy từ **ngữ cảnh được xác minh**, không tin `tenantId` do client tự gửi. Với user được xem một số đơn trong cùng tenant theo assignment, server vẫn phải kiểm tra quan hệ ở cấp object.

## 12. Phân biệt lỗi CORS, 401, 403 và 404 trong browser

Đây là phần quan trọng nhất khi debug tích hợp.

| Triệu chứng | Lỗi nằm ở đâu? | JavaScript nhìn thấy gì? | Cần sửa gì? |
|---|---|---|---|
| Preflight OPTIONS bị từ chối CORS | CORS policy hoặc proxy/gateway | Thường là lỗi network/CORS, **actual request chưa được gửi** | Sửa allow-origin/method/headers/preflight routing |
| Actual response thiếu `Access-Control-Allow-Origin` | CORS trên **actual response** | `fetch` thường reject, không đọc body/status | Sửa CORS middleware trên mọi response cần đọc |
| API trả `401` kèm CORS hợp lệ | Authentication | Đọc được `response.status === 401` | Kiểm tra credential/token/session |
| API trả `403` kèm CORS hợp lệ | Authorization/CSRF policy tùy contract | Đọc được `response.status === 403` | Kiểm tra scope/resource/action hoặc CSRF error code |
| API trả `404` kèm CORS hợp lệ | Resource không tìm thấy hoặc che tồn tại | Đọc được `response.status === 404` | Kiểm tra ID/scope mà không suy đoán tồn tại |
| API trả `429` kèm CORS hợp lệ | Rate limit/quota | Đọc được 429, các header được expose theo policy | Backoff, giảm request, `Retry-After` |
| TLS/DNS/timeout lỗi | Kết nối/transport | `fetch` reject; có thể giống CORS ở tầng JS | Debug network/TLS/log; không tự kết luận là CORS |

**Điểm cốt lõi:** khi browser chặn CORS, JavaScript **thường không nhận một response object đầy đủ để đọc status/body**; vì vậy không thể luôn dùng `error.status === 403` để nhận biết CORS. Ngược lại, một API trả `403` có CORS header đúng sẽ cho JavaScript **đọc lỗi phân quyền thật**.

### Vì sao DevTools thấy 403 nhưng code báo CORS?

Nếu actual response trả `403` **nhưng thiếu CORS header**, browser có thể hiển thị HTTP 403 ở Network panel, còn JavaScript chỉ nhận lỗi kiểu `TypeError: Failed to fetch` hoặc thông báo CORS. Hai sự kiện này không mâu thuẫn: **server đã từ chối quyền**, browser đồng thời **không cho script đọc phản hồi**.

Cần xem **Network** (OPTIONS và actual request), **Response Headers** và **server logs** để xác định nguyên nhân; không chỉ đọc một dòng Console.

## 13. Preflight thường không có phiên đăng nhập: đừng chặn OPTIONS sai chỗ

Một lỗi triển khai phổ biến là auth middleware bắt mọi request, kể cả CORS preflight, phải có `Authorization` hoặc cookie. Browser gửi OPTIONS preflight mà không có bearer từ JavaScript, server trả 401, frontend báo lỗi CORS và actual request chưa được gửi.

### Luồng sai

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway/Auth middleware
    participant A as API
    B->>G: OPTIONS + Origin + Access-Control-Request-Method
    G-->>B: 401 (yêu cầu token)
    Note over B: Preflight thất bại<br/>actual request bị ngăn
```

### Luồng đúng về phân tách trách nhiệm

1. Nhận diện **CORS preflight hợp lệ về cấu trúc**.
2. Xác định origin có trong allowlist và method/header dự kiến có được CORS policy cho phép không.
3. Trả response preflight **không yêu cầu user đã xác thực**, trong phạm vi công bố CORS policy.
4. Khi browser gửi **actual request**, áp dụng đầy đủ **authentication, authorization, validation và rate limiting**.
5. Gắn CORS header phù hợp lên actual response, kể cả lỗi 401/403/404/429/5xx nếu frontend được phép đọc.

**Không phải mọi OPTIONS đều nên được bỏ qua bảo mật**: OPTIONS nghiệp vụ hoặc API metadata nhạy cảm cần chính sách riêng. Điểm cần tách là preflight không phải một lời gọi để thực hiện thao tác tài nguyên.

Với service có chính sách chặt, gateway có thể giới hạn số lượng/chi phí preflight và không tiết lộ thông tin nhạy cảm, nhưng đừng yêu cầu một token vốn chỉ được gửi ở actual request.

## 14. Cấu hình origin allowlist đúng: không phản chiếu mọi Origin

Một allowlist minh họa:

```text
https://app.example.test
https://admin.example.test
http://localhost:3000       (chỉ dùng cho môi trường dev được cấu hình riêng)
```

Khi nhận `Origin: https://app.example.test`, server có thể trả:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

Khi nhận `Origin: https://unknown.example.test`, server **không nên tự động phản chiếu** origin đó chỉ để “hết lỗi CORS”.

### Những cách cấu hình nguy hiểm hoặc sai

| Cách làm | Vấn đề | Hướng đúng |
|---|---|---|
| Phản chiếu mọi `Origin` và đặt `Allow-Credentials: true` | Cho website bất kỳ có điều kiện đọc response credentialed | Exact allowlist + auth/CSRF |
| `Access-Control-Allow-Origin: *` với credentials mode `include` | Browser không cho đọc credentialed response | Trả đúng một origin đã cho phép và ACAC |
| Cho `Origin: null` mặc định | `null` có thể đại diện cho opaque origins như sandbox/file; dễ mở rộng quyền ngoài chủ đích | Chỉ cân nhắc nếu threat model thật sự yêu cầu |
| So khớp bằng `endsWith("example.test")` tùy tiện | Có thể bị nhầm với host tương tự hoặc parsing sai | Parse/so khớp **origin chuẩn xác** theo scheme/host/port |
| Cho mọi subdomain `*.example.test` không đánh giá | Một subdomain bị takeover/XSS có thể đọc dữ liệu theo policy | Allowlist subdomain cần thiết, quản lý vòng đời |
| Dùng origin từ query string do client cung cấp | Giá trị không chứng minh nguồn request | Sử dụng `Origin` theo browser, không coi là auth |
| Cấu hình dev origin rộng trên production | Mở rộng attack surface không cần thiết | Tách allowlist theo môi trường |
| Coi Origin là danh tính user/tenant | Có thể spoof ngoài browser; cùng origin có nhiều user | Token/session + resource authorization |

**CORS allowlist là danh sách các web origin mà bạn chấp nhận cho script đọc response theo điều kiện, không phải danh sách người dùng hoặc đối tác đã được cấp quyền nghiệp vụ.**

### Mô hình an toàn cho origin động

Nếu nhiều origin được cho phép, server có thể trả lại **chính origin được kiểm tra** thay vì `*`. Khi response thay đổi theo `Origin`, thêm `Vary: Origin` để shared cache phân biệt các biến thể.

Không lưu allowlist trong trường request do caller tự điều khiển. Nếu policy cho phép origin theo tenant, mapping tenant ↔ origin phải được cấu hình và xác thực ở phía server; **chỉ khớp origin không xác định được tenant user đang đăng nhập**.

## 15. Backend pseudocode: CORS trước, quyền nghiệp vụ sau

Mã giả TypeScript/Express-style để minh họa ranh giới trách nhiệm, không phải middleware production đầy đủ:

```typescript
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

const allowedMethods = new Set(["GET", "POST", "PATCH"]);
const allowedRequestHeaders = new Set([
  "authorization", "content-type", "x-csrf-token"
]);

function corsMiddleware(req: Request, res: Response, next: NextFunction) {
  const origin = req.headers.origin;
  const allowed = typeof origin === "string" &&
                  allowedOrigins.has(origin);

  // Trong ứng dụng thật, append Vary thay vì ghi đè Vary có sẵn.
  res.vary("Origin");

  if (allowed) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
    res.setHeader(
      "Access-Control-Expose-Headers",
      "ETag, X-Request-ID, Retry-After"
    );
  }

  const isPreflight =
    req.method === "OPTIONS" &&
    typeof req.headers["access-control-request-method"] === "string";

  if (isPreflight) {
    const requestedMethod = String(
      req.headers["access-control-request-method"]
    ).toUpperCase();

    const requestedHeaders = String(
      req.headers["access-control-request-headers"] ?? ""
    ).split(",").map(x => x.trim().toLowerCase()).filter(Boolean);

    if (!allowed ||
        !allowedMethods.has(requestedMethod) ||
        !requestedHeaders.every(h => allowedRequestHeaders.has(h))) {
      return res.status(403).end();
    }

    res.vary("Access-Control-Request-Method");
    res.vary("Access-Control-Request-Headers");
    res.setHeader(
      "Access-Control-Allow-Methods", "GET, POST, PATCH"
    );
    res.setHeader(
      "Access-Control-Allow-Headers",
      "Authorization, Content-Type, X-CSRF-Token"
    );
    res.setHeader("Access-Control-Max-Age", "600");
    return res.status(204).end();
  }

  next(); // Actual request được xử lý bởi auth + authorization.
}

// Middleware tiếp theo, chỉ cho actual requests phù hợp:
app.use(corsMiddleware);
app.use(authenticateCredential);
app.use(enforceRateLimits);
app.patch("/v1/orders/:id", async (req, res) => {
  const order = await loadScopedOrder(req.actor, req.params.id);
  authorize(req.actor, "orders.update", order, req.body);
  validateUpdateAndCsrfIfApplicable(req, order);
  const saved = await updateAtomically(order, req.body);
  res.status(200).json(toAuthorizedView(req.actor, saved));
});
```

Các lưu ý quan trọng:

- Đây là **mẫu minh họa cấu trúc**. Trong production cần xử lý route/method cụ thể, mối quan hệ giữa origin và credentials, request size, header syntax, lỗi, reverse proxy, môi trường và CDN.
- `Access-Control-Allow-Credentials: true` được thể hiện vì ví dụ giả định API có thể nhận session cookie; nếu không dùng credentialed CORS, không cần tự thêm header này.
- Middleware luôn cần kiểm tra quyền trên **actual resource**; `allowOrigin` không được dùng làm `authorize`.
- Nếu actual response là lỗi 401/403, CORS header đã được đặt cho origin hợp lệ để frontend đọc lỗi.
- Với request thiếu/không hợp lệ `Origin`, server vẫn quyết định cho phép hay từ chối **theo auth và policy riêng**; CORS không phải đường chặn non-browser client.
- Đường đi lỗi của proxy/gateway/WAF cũng cần CORS policy phù hợp nếu app phải đọc lỗi, không chỉ response từ controller.
- Nếu dùng anti-CSRF token, phải kiểm tra token theo mô hình session ở server; CORS allowlist không tự cấp token hay bảo vệ CSRF.

## 16. Frontend đúng: xử lý HTTP error riêng với network/CORS failure

Một mẫu xử lý với fetch:

```javascript
async function loadOrder(orderId, accessToken) {
  let response;
  try {
    response = await fetch(
      "https://api.example.test/v1/orders/" +
        encodeURIComponent(orderId),
      {
        method: "GET",
        headers: {
          "Authorization": "Bearer " + accessToken,
          "Accept": "application/json"
        }
      }
    );
  } catch (error) {
    // Network/TLS/CORS failure, chưa có HTTP Response để đọc.
    throw new Error("Không thể đọc phản hồi API từ trình duyệt.");
  }

  if (response.status === 401) {
    throw new Error("Cần xác thực lại theo quy trình ứng dụng.");
  }
  if (response.status === 403) {
    throw new Error("Không được phép xem tài nguyên này.");
  }
  if (response.status === 404) {
    throw new Error("Không tìm thấy tài nguyên được phép xem.");
  }

  if (!response.ok) {
    const problem = await response.json();
    throw new Error(problem.code ?? "API_ERROR");
  }

  return response.json();
}
```

Code có mục đích minh họa, không phải đầy đủ xử lý lỗi. Khi response có thể là `204`, body rỗng hoặc content type không phải JSON, client phải kiểm tra trước khi `response.json()`. Với lỗi `fetch` reject, **không thể tự suy ra chắc chắn là CORS**; còn có DNS, TLS, timeout, user offline, browser extension hoặc lỗi mạng khác.

**CORS failure không nên kích hoạt retry liên tục**. Nếu API thực sự đã thực hiện POST/PATCH nhưng response bị browser chặn, retry mù quáng có thể tạo trùng thao tác. Với side effect, dùng idempotency key/truy vấn trạng thái theo hợp đồng.

### Credentials mode tùy cơ chế auth

| Client | Thiết lập chính | Điều phải lưu ý |
|---|---|---|
| SPA dùng bearer header | `Authorization: Bearer ...` | Preflight cho Authorization; token vẫn phải xác thực và phân quyền |
| SPA dùng session cookie cross-origin | `credentials: "include"` | Cookie policy, exact ACAO, ACAC và CSRF |
| Backend gọi API | HTTP client server-to-server | Không dựa vào browser CORS; vẫn cần auth, authorization và network security |
| Public read-only API | Có thể `ACAO: *` nếu chủ đích mở cho web đọc | Không có nghĩa tài nguyên nhạy cảm được phép công khai |

Nếu ứng dụng web và API cùng origin, có thể không cần CORS cho lời gọi đó, nhưng **vẫn cần** xác thực và phân quyền đối với tài nguyên không công khai.

## 17. Response headers mà JavaScript đọc được: Expose-Headers

Giả sử API trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID, Retry-After
ETag: "order-rev-8"
X-Request-ID: req_812
Cache-Control: private, no-store

{"id":"ord_2048","status":"confirmed"}
```

Với CORS response hợp lệ, JavaScript có thể đọc những response header đã được **expose** theo quy tắc:

```javascript
const response = await fetch(
  "https://api.example.test/v1/orders/ord_2048",
  { headers: { Authorization: "Bearer <access-token>" } }
);

const etag = response.headers.get("ETag");
const requestId = response.headers.get("X-Request-ID");
```

Một số header đơn giản được browser expose theo mặc định, nhưng **ETag, X-Request-ID, Retry-After không thuộc danh sách response header CORS safelisted thông thường**, nên cần `Access-Control-Expose-Headers` nếu frontend cần đọc chúng.

**Không** đồng nhất:

- `Access-Control-Allow-Headers`: request header browser có thể **gửi**.
- `Access-Control-Expose-Headers`: response header browser cho JavaScript **đọc**.

Với `Set-Cookie`, browser có quy tắc bảo mật riêng: không thể làm nó đọc được bằng `Access-Control-Expose-Headers: Set-Cookie`.

## 18. CORS trên response lỗi, redirect và qua các tầng proxy

CORS có thể được cấu hình đúng trên `200 OK` nhưng thiếu ở những đường đi khác:

- Authentication middleware trả `401` trước khi CORS middleware chạy.
- Authorization service trả `403` với body Problem Details nhưng thiếu ACAO.
- Gateway trả `429` do rate limit.
- WAF hoặc load balancer trả `503`/`502`.
- API redirect sang login HTML ở origin khác thay vì trả 401 phù hợp cho SPA.
- Controller ném exception và middleware error handler tạo response không có CORS header.

### Chiến lược thiết kế

1. Tại gateway/edge, chọn nơi chịu trách nhiệm CORS rõ ràng; tránh hai layer trả **hai giá trị ACAO mâu thuẫn hoặc trùng header**.
2. Đảm bảo các response thực sự dành cho frontend hợp lệ — kể cả lỗi — có header CORS nhất quán.
3. Không đổi `401`/`403` thành `200` hoặc cố gắn `Access-Control-Allow-Origin` để che lỗi quyền.
4. Đối với API gọi bởi JavaScript, prefer phản hồi HTTP lỗi có cấu trúc thay vì chuyển hướng tới trang đăng nhập từ origin khác khi không phù hợp.
5. Kiểm tra cả OPTIONS preflight **và** actual request qua cùng đường đi mạng production.

Việc CORS middleware đặt trước auth thường hữu ích để gắn header lên response lỗi, nhưng **không đồng nghĩa bỏ auth cho mọi request**. Chỉ luồng preflight được xử lý riêng; actual operation vẫn phải được bảo vệ.

### Redirect có thể làm debug khó hơn

Browser áp dụng quy tắc Fetch/CORS cho redirect; login redirect không phải lúc nào cũng hoạt động như một navigation người dùng. Nếu API trả 302 sang trang login HTML, client JS có thể gặp lỗi CORS ở đích redirect và bỏ lỡ ý nghĩa xác thực. Hợp đồng API nên nêu **401 + challenge hoặc mã lỗi xác thực** phù hợp và để frontend chủ động điều hướng người dùng.

## 19. Cache: Vary Origin không thay thế cô lập dữ liệu

Khi API phản chiếu một origin **đã qua allowlist**, response có thể khác header `Access-Control-Allow-Origin` theo request `Origin`.

Ví dụ:

```http
GET /v1/catalog/products HTTP/1.1
Origin: https://app.example.test
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"items":[{"id":"SKU-51"}]}
```

`Vary: Origin` hướng dẫn cache phân biệt các biến thể khi `Origin` ảnh hưởng response. Với **preflight response** phụ thuộc method/header được yêu cầu và có cache hỗ trợ, có thể cần đưa `Access-Control-Request-Method` và `Access-Control-Request-Headers` vào `Vary`.

### Những điều không được suy ra

- `Vary: Origin` **không** ngăn dữ liệu riêng tư của user A bị trả cho user B nếu cache key hoặc chính sách cache/auth sai.
- `Access-Control-Allow-Credentials: true` không làm response an toàn để public cache.
- `Access-Control-Max-Age` dành cho **preflight caching**, khác với `Cache-Control` của nội dung nghiệp vụ.
- `Cache-Control: private, no-store` thường phù hợp với dữ liệu đơn hàng cá nhân trong các ví dụ của bài.
- `ETag` và `304 Not Modified` cũng phải tôn trọng authorization; một cache hit không được bỏ qua quyền.
- Browser privacy restrictions và cache behavior có thể khác môi trường, nên cần thử nghiệm end-to-end.

**CORS không phải cơ chế tách tenant, tách user hoặc mã hóa nội dung.**

## 20. CORS không bảo vệ API khỏi bot hoặc client ngoài browser

Một kẻ gửi request bằng cURL có thể tự đặt header `Origin`:

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Authorization: Bearer INVALID' \
  'https://api.example.test/v1/orders/ord_2048'
```

Server có thể trả ACAO tương ứng vì origin nằm trong allowlist. Điều đó **không chứng minh caller đang chạy trong trang web được phép**. cURL không tự áp SOP/CORS, và `Origin` có thể bị đặt theo ý client phi browser. Request vẫn phải bị từ chối vì credential `INVALID`.

Ngược lại, cURL có thể nhận response body từ server dù browser không cho JavaScript cross-origin đọc response đó. Việc kiểm tra API bằng cURL chỉ xác nhận **hành vi HTTP/server**, không xác nhận **CORS enforcement trong browser**.

### Những cơ chế bảo vệ API độc lập

- Authentication đúng phương thức, token/session expiry, chữ ký và rotation.
- Authorization cho từng action/resource/tenant/field.
- Schema validation và giới hạn kích thước body, query complexity, pagination.
- Rate limiting, abuse detection, quota, concurrency control, backpressure.
- TLS, network policy, WAF/DDoS defense khi cần.
- CSRF defense đối với cookie-authenticated state-changing requests.
- Input/output encoding, bảo vệ XSS và secret handling phía client.
- Audit, monitoring, anomaly detection và kiểm thử security regression.

CORS là **một thành phần** trong số này, có phạm vi được xác định rõ bởi browser web security model.

## 21. Mô hình quyết định: cần CORS, authentication hay authorization?

```mermaid
flowchart TD
    A["Thiết kế request tới API"] --> B{"Caller là JavaScript<br/>trong browser?"}
    B -->|Không| C["Không phụ thuộc CORS<br/>nhưng vẫn cần auth/authorization"]
    B -->|Có| D{"Frontend và API<br/>khác origin?"}
    D -->|Không| E["Không cần CORS cho lời gọi này"]
    D -->|Có| F["Thiết kế CORS allowlist,<br/>preflight và credentials"]
    C --> G{"Endpoint có dữ liệu/hành động<br/>không công khai?"}
    E --> G
    F --> G
    G -->|Có| H["Authentication phù hợp"]
    H --> I["Authorization theo action + resource"]
    G -->|Không| J["Chính sách public access rõ ràng"]
    I --> K{"Dùng ambient cookie cho<br/>state-changing request?"}
    J --> L["Validation + abuse protection"]
    K -->|Có| M["CSRF defense độc lập"]
    K -->|Không| L
    M --> L
    L --> N["Test browser + HTTP + security"]
```

Một hệ thống có thể cho phép nhiều origin gửi request nhưng vẫn chỉ cấp quyền đọc danh sách công khai. Một hệ thống khác chỉ phục vụ server-to-server không cần triển khai CORS, nhưng cần mTLS/OAuth/token và permission checks.

**Tính cần thiết của CORS phụ thuộc loại client và quan hệ origin; tính cần thiết của authorization phụ thuộc quyền tài nguyên, không phụ thuộc origin.**

## 22. Tình huống thiết kế: SPA, cookie, mobile và đối tác

| Bối cảnh | CORS cần thế nào? | Authentication | Authorization | Cảnh báo chính |
|---|---|---|---|---|
| SPA `app.example.test` gọi API `api.example.test` bằng bearer | Allowlist frontend origin; preflight `Authorization` | Xác minh token | Per resource/action | Không coi Origin là người dùng |
| SPA dùng session cookie cross-origin | Exact ACAO, ACAC, credentials mode | Xác minh session cookie | Per resource/action | SameSite/cookie policy + CSRF |
| Mobile native app gọi HTTPS API | Không dựa vào browser CORS | OAuth/token/device policy phù hợp | Per resource/action | App có thể bị reverse-engineer; không nhúng secret dài hạn |
| Backend đối tác gọi API | Không dựa vào CORS | OAuth client, mTLS, signed request... | Tenant/scope/resource | CORS không hạn chế cURL |
| Trang public đọc danh mục | ACAO `*` có thể hợp lý nếu không yêu cầu credentials | Có thể không cần | Public-read policy và giới hạn tài nguyên | Vẫn cần rate limit/validation |
| Trang quản trị nội bộ | Exact allowlist là lớp browser, không phải access-control chính | SSO/session/token mạnh | Phân quyền admin có scope | Origin allowlist không thay RBAC/ABAC |
| Webhook từ hệ thống khác | Không phải browser CORS request | Chữ ký/mTLS/secret phù hợp | Subscription/tenant/event permission | Xác minh chữ ký và chống replay |

**Không nên lấy chính sách CORS của SPA làm chính sách truy cập cho partner API**. Đối tác không chạy trong browser và cần cơ chế xác thực/ủy quyền riêng.

## 23. Đọc lỗi 401/403 dưới góc độ hợp đồng API

Khi CORS đã đúng, frontend mới có thể đọc response lỗi HTTP rõ ràng:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_6ab

{
  "type":"https://api.example.test/problems/action-forbidden",
  "title":"Action not permitted",
  "status":403,
  "code":"ACTION_NOT_ALLOWED",
  "requestId":"req_6ab"
}
```

Ý nghĩa:

- `403` là quyết định **server không cho phép thao tác**, không phải tình trạng bị browser chặn CORS.
- `Access-Control-Allow-Origin` cho phép **frontend đã được chỉ định đọc lỗi**; nó không chuyển lỗi thành thành công.
- `code` phục vụ logic máy; `title` có thể được dịch theo locale.
- `X-Request-ID` giúp hỗ trợ vận hành, cần `Access-Control-Expose-Headers` nếu frontend đọc header này.
- `Cache-Control: no-store` hạn chế lưu response nhạy cảm.
- Không trả detail chứa resource state nhạy cảm cho caller không có quyền.

Nếu actual response thiếu CORS header, frontend có thể không đọc được Problem Details và chỉ hiển thị lỗi giao tiếp. Vì vậy hãy **test cả tính đúng của lỗi phân quyền và khả năng browser đọc phản hồi lỗi**.

## 24. Hướng dẫn debug theo từng lớp

Khi gặp thông báo “CORS blocked”, hãy xác định:

1. **Origin thực của frontend** là gì (scheme, host, port)? API URL có khác origin không?
2. Browser đã gửi **OPTIONS preflight** hay gửi thẳng actual request?
3. Nếu có preflight, request có `Origin`, `Access-Control-Request-Method` và `Access-Control-Request-Headers` nào?
4. Preflight response có `Access-Control-Allow-Origin`, Methods, Headers, Credentials phù hợp không?
5. Middleware/gateway có trả 401 cho OPTIONS vì thiếu token không?
6. Browser đã gửi **actual request** chưa? Nếu có, status thật là gì?
7. Actual response có CORS header trên cả `200` và các lỗi `401`/`403`/`5xx` không?
8. Frontend dùng `credentials: "include"` không? Cookie có được gửi thật theo SameSite/Secure/domain và browser policy không?
9. CORS cache hoặc CDN có thiếu `Vary: Origin`, hoặc có nhiều tầng cùng gắn header mâu thuẫn không?
10. Sau khi sửa CORS, **authentication/authorization** có vẫn từ chối đúng request không?

### cURL dùng để mô phỏng preflight — nhưng chưa đủ

```bash
curl -i -X OPTIONS \
  'https://api.example.test/v1/orders/ord_2048' \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Lệnh giúp quan sát **response header server trả cho một request mô phỏng preflight**. Nó **không áp browser CORS policy**, không mô phỏng đầy đủ cookies/credentials, redirect, preflight cache và JS visibility. Cần test thật trong browser/DevTools.

### Các triệu chứng và hướng khắc phục

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| `No 'Access-Control-Allow-Origin' header` | Header thiếu/sai trên response | Kiểm tra proxy và error handlers |
| `Preflight response is not successful` | OPTIONS bị 401/403/redirect/5xx hoặc cấu hình không phù hợp | Bảo đảm preflight được xử lý đúng |
| `Request header field authorization is not allowed` | `Access-Control-Allow-Headers` không cho phép Authorization | Chỉnh allowlist request headers |
| `Credential is not supported if ACAO is '*'` | Wildcard ACAO khi credentials mode include | Exact origin + ACAC nếu thật sự cần |
| Network thấy 403, JS `Failed to fetch` | 403 **và** CORS header sai | Sửa CORS trên 403; giữ 403 nếu thực sự không có quyền |
| Browser không gửi cookie | credentials mode hoặc cookie attributes/privacy policy | Xem Cookie request, SameSite/Secure/domain |
| cURL được 200, browser bị CORS | Server xử lý request nhưng browser không cho JS đọc | Sửa CORS; không tắt auth |
| Browser được 200 cho đơn người khác | **Authorization lỗi**, không phải CORS | Kiểm tra BOLA/tenant/ownership |
| POST thực thi nhưng frontend báo CORS | Actual request có thể đã đến server | Đối soát/idempotency trước khi retry |

## 25. Kiểm thử: bảo đảm CORS và authorization độc lập

Không chỉ test “frontend gọi API thành công”. Cần ma trận với **origin, credential, role, resource và method**.

| Test | Kỳ vọng |
|---|---|
| Origin hợp lệ, GET public | Browser đọc response nếu CORS đáp ứng |
| Origin không hợp lệ, GET public | Browser không được đọc theo CORS policy; server vẫn có thể nhận request |
| Origin hợp lệ, token không có/không hợp lệ | API trả `401`; browser đọc được lỗi nếu CORS hợp lệ |
| Origin hợp lệ, token hợp lệ nhưng không có quyền resource | API trả `403/404` theo policy; browser đọc lỗi |
| Origin hợp lệ, token hợp lệ và có quyền | API trả representation đã lọc trường |
| Preflight PATCH với Authorization/Content-Type | OPTIONS trả CORS metadata chính xác trước auth actual |
| Preflight yêu cầu method/header không cho phép | Browser không gửi actual request |
| Actual `403`, `429`, `500` | CORS header phù hợp để app đọc lỗi theo policy |
| Request dùng `credentials: include` | Exact ACAO + ACAC; browser gửi cookie chỉ khi policy cho phép |
| `ACAO: *` với credentials mode include | Browser từ chối credentialed response |
| POST cookie-based thiếu CSRF token | Server từ chối theo CSRF policy dù origin được allowlist |
| cURL đặt `Origin` giống frontend hợp lệ | Không vượt qua authentication/authorization |
| User A đổi ID thành resource user B | Deny cả khi gọi từ origin được allowlist |
| Admin tenant A đọc resource tenant B | Deny; CORS không ảnh hưởng quyết định |
| Tải content qua CDN với origin khác | `Vary`/cache policy không trộn các origin hoặc user |
| Origin `null`, subdomain lạ, HTTP thay HTTPS | Không được allow ngoài chính sách rõ |
| Cookie SameSite/third-party restrictions | UI xử lý trạng thái không gửi cookie đúng, không vô hiệu auth |
| Request đã thành công nhưng response lỗi CORS | Client không tạo side effect trùng khi retry |
| Script có quyền đọc ETag/X-Request-ID | `Access-Control-Expose-Headers` cấu hình đúng |

### Kiểm thử bằng browser automation

Một kế hoạch test end-to-end có thể:

1. Mở frontend thật tại origin được phép.
2. Gửi `GET`/`PATCH` với các kiểu xác thực được hỗ trợ.
3. Quan sát Network: preflight nếu có, actual request, headers và HTTP status.
4. Kiểm tra JavaScript có đọc được body/status và header cần expose hay không.
5. Lặp lại với origin không được phép trong **browser context thật**.
6. Kiểm tra bên server rằng các request không có quyền **không gây side effect**, kể cả khi browser không cho đọc response.
7. Test mạng chập chờn, session hết hạn, cookie policy và response lỗi qua gateway.

**Không dùng cURL làm bằng chứng duy nhất rằng CORS đã hoạt động**, vì cURL không thực thi browser SOP/CORS.

## 26. Bài tập tình huống

Giả sử hệ thống có frontend `https://app.example.test`, API `https://api.example.test`, sử dụng bearer token hoặc session cookie theo từng endpoint. CORS allowlist chỉ gồm `https://app.example.test`. API đơn hàng dùng phân quyền theo tenant và chủ đơn.

**Câu 1.** Frontend gọi GET đơn hàng, API trả `200` nhưng thiếu `Access-Control-Allow-Origin`. Browser cho JavaScript đọc body không? Request đã đến server chưa?

**Câu 2.** Một user có token hợp lệ và gửi request từ origin được allowlist, nhưng `orderId` thuộc người khác. CORS được phép có nghĩa được xem đơn không?

**Câu 3.** Preflight OPTIONS cho PATCH bị middleware trả `401` vì không có bearer. Tại sao browser chưa gửi PATCH? Sửa lớp nào?

**Câu 4.** API trả `Access-Control-Allow-Origin: *` và `Access-Control-Allow-Credentials: true`, frontend dùng `credentials: "include"`. Browser có cho đọc response không?

**Câu 5.** Frontend `app.example.test` và API `api.example.test` cùng domain gốc. Chúng có cùng origin không? Cookie SameSite xử lý hoàn toàn giống CORS không?

**Câu 6.** cURL gọi API và đặt `Origin: https://app.example.test`. Có thể dùng Origin đó làm bằng chứng đã xác thực không?

**Câu 7.** Trang khác cố tạo form POST làm thay đổi trạng thái trên API dùng cookie. Không có `Access-Control-Allow-Origin` cho trang đó. Có thể kết luận đã chống CSRF không?

**Câu 8.** Actual response là `403 Forbidden` nhưng thiếu CORS headers. Tại sao Network thấy 403 còn JavaScript chỉ thấy `Failed to fetch`? Có nên đổi 403 thành 200 không?

**Câu 9.** Client cần đọc `ETag` để gửi `If-Match`. Cần `Access-Control-Allow-Headers: ETag` hay `Access-Control-Expose-Headers: ETag`?

**Câu 10.** Client gửi `Authorization` trên GET cross-origin. Vì sao browser có thể gửi preflight dù method GET thường được xem là đơn giản?

**Câu 11.** Một API công khai chỉ trả danh mục sản phẩm, không dùng cookie và có chủ đích cho mọi web origin đọc. Có thể dùng `Access-Control-Allow-Origin: *` không?

**Câu 12.** API phản chiếu Origin bất kỳ và cho phép credentials. Tại sao nguy hiểm, dù API vẫn có authentication?

**Câu 13.** Cache chung lưu response user A theo URI và phục vụ cho user B. `Vary: Origin` có giải quyết rò rỉ này không?

**Câu 14.** API đúng CORS nhưng người dùng có thể đổi `/orders/ord_1` thành `/orders/ord_2` và đọc dữ liệu. Đó là loại lỗ hổng gì?

**Câu 15.** Client gửi POST tạo đơn, response bị CORS chặn, code nghĩ request chưa chạy và tự retry ngay. Rủi ro gì?

**Câu 16.** Một endpoint trả `429 Too Many Requests`. Frontend cần đọc `Retry-After` nhưng nhận `null` khi gọi `response.headers.get("Retry-After")` dù Network có header. Khả năng thiếu gì?

**Câu 17.** Frontend từ origin hợp lệ nhưng browser chặn cookie do third-party policy. Chỉ tăng `Access-Control-Max-Age` có giải quyết authentication không?

**Câu 18.** Internal worker gọi API trực tiếp, không có `Origin`. Nó có cần fake Origin để vượt CORS không? Hệ thống cần bảo vệ bằng gì?

### Đáp án và giải thích

1. **Không** trong bối cảnh CORS response không được phép đọc. GET có thể **đã đến server và được xử lý**; lỗi thường phát sinh ở bước browser kiểm tra quyền đọc response.
2. **Không.** CORS chỉ nói frontend origin được phép đọc response theo các điều kiện; server phải kiểm tra ownership/tenant/action.
3. OPTIONS preflight cần thành công trước actual PATCH. Tách **CORS preflight handler trước auth dành cho actual request**; không yêu cầu bearer ở preflight.
4. **Không.** Credentialed CORS response không chấp nhận wildcard `*`. Cần ACAO origin cụ thể khớp và `Access-Control-Allow-Credentials: true`, cùng cookie policy phù hợp.
5. **Không**, host khác nên cross-origin. Chúng có thể same-site trong cookie policy; **site và origin là hai khái niệm khác nhau**.
6. **Không.** Non-browser caller tự đặt `Origin`; danh tính phải qua token/session/mTLS/signature và quyền resource.
7. **Không.** Một số request vẫn có thể được gửi và gây side effect; phải chống CSRF và kiểm tra auth/authorization ở server.
8. Browser chặn JavaScript đọc HTTP error vì CORS không hợp lệ. **Giữ `403`** khi không có quyền, thêm CORS header phù hợp cho origin hợp lệ.
9. **`Access-Control-Expose-Headers: ETag`** để JS đọc **response header**. `Access-Control-Allow-Headers` dành cho request header.
10. Vì `Authorization` là request header không thuộc nhóm CORS safelisted; browser phải kiểm tra preflight dù GET là safelisted method.
11. **Có thể**, nếu chính sách công khai chủ đích và không cần credentialed CORS. Vẫn phải bảo vệ rate limit và dữ liệu nhạy cảm đúng cách.
12. Trang bất kỳ có thể được browser cho đọc response credentialed trong điều kiện cookies được gửi; mở rộng khả năng lộ dữ liệu, nhất là với session auth. Dùng exact allowlist, auth, authz và CSRF.
13. **Không.** `Vary: Origin` không cô lập theo user/tenant. Cần cache policy an toàn, scope/key phù hợp hoặc không shared-cache dữ liệu riêng tư.
14. **BOLA/IDOR**, thiếu kiểm tra quyền trên object cụ thể. Khắc phục ở service/data authorization, không phải CORS.
15. **Có thể tạo đơn trùng** vì actual POST có thể đã commit. Dùng idempotency key hoặc truy vấn đối soát trước retry.
16. Có thể thiếu **`Access-Control-Expose-Headers: Retry-After`** trên response CORS. Header có thể thấy ở Network nhưng bị JS hạn chế truy cập.
17. **Không.** Max-Age là cache preflight, không điều khiển cookie SameSite/third-party policy hoặc session authentication.
18. **Không.** Internal worker không chịu browser SOP/CORS; cần xác thực machine identity, kiểm tra scope/tenant/resource, TLS/network controls và quota.

## 27. Checklist cuối bài

- [ ] Đã phân biệt **CORS**, **authentication**, **authorization** và **CSRF protection** trong tài liệu.
- [ ] Hiểu origin là scheme + host + port; **same-site** không có nghĩa **same-origin**.
- [ ] Không dùng `Origin` hoặc CORS allowlist làm bằng chứng danh tính hay quyền tài nguyên.
- [ ] Mọi endpoint nhạy cảm đều kiểm tra credential, action, resource ID, tenant và field được phép.
- [ ] CORS allowlist rõ ràng theo môi trường; không phản chiếu origin bất kỳ.
- [ ] Không dùng `Access-Control-Allow-Origin: *` với credentialed response cần `credentials: include`.
- [ ] CORS preflight OPTIONS được xử lý đúng trước actual auth, không có side effect nghiệp vụ.
- [ ] `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` phản ánh method/header browser thực sự được hỗ trợ.
- [ ] Actual response có CORS header đúng, kể cả 401/403/404/429/5xx cần frontend đọc.
- [ ] `Access-Control-Expose-Headers` bao gồm ETag, X-Request-ID, Retry-After khi frontend cần đọc.
- [ ] Cookie-based API có chính sách `credentials`, SameSite/Secure/HttpOnly và chống CSRF phù hợp.
- [ ] Tránh cho phép `Origin: null` hoặc toàn bộ subdomain nếu chưa đánh giá threat model.
- [ ] Có `Vary: Origin` khi CORS response phụ thuộc Origin, không ghi đè Vary có sẵn.
- [ ] Cache không chia sẻ nhầm dữ liệu theo user/tenant/quyền; preflight cache khác entity cache.
- [ ] Auth middleware, gateway, CDN và error handler không trả CORS mâu thuẫn/thiếu.
- [ ] Không thay `401`/`403` bằng `200` chỉ để frontend “hết lỗi CORS”.
- [ ] Không coi lỗi CORS là bằng chứng POST/PATCH chưa chạy; retry có idempotency/đối soát.
- [ ] Đã test browser thực với preflight, credentials, error responses và các origin khác nhau.
- [ ] Đã test cURL/partner/mobile để chắc chắn **không thể vượt auth/authorization bằng Origin giả**.
- [ ] Có bảo vệ abuse độc lập: input validation, rate limit, quota, concurrency, monitoring và TLS.

**Kết luận:** **CORS không phải một hệ thống xác thực hoặc phân quyền.** CORS giúp browser quyết định JavaScript ở origin nào được đọc response cross-origin, kèm quy tắc preflight, credentials và response headers. **Authentication** xác nhận caller là ai; **authorization** quyết định caller được thao tác gì trên tài nguyên nào; **CSRF protection** chống việc lợi dụng credential được browser tự gửi. Một API an toàn cần thực thi cả các ranh giới này độc lập, kiểm tra đúng ở server và kiểm thử trong browser lẫn client ngoài browser để bảo vệ dữ liệu, tính toàn vẹn nghiệp vụ và độ tin cậy khi tích hợp.
