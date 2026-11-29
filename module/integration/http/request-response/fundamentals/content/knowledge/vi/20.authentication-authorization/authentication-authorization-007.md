# API key, cookie phiên và bearer token: các cách truyền thông tin truy cập

Một HTTP API có thể nhận thông tin truy cập bằng **API key**, **session cookie** hoặc **Bearer access token**. Ba cơ chế có vẻ giống nhau vì đều khiến client gửi một giá trị bí mật trong request, nhưng chúng khác đáng kể về **ai được nhận diện**, **nơi đặt credential**, **cách cấp và thu hồi**, **hành vi tự động của trình duyệt** và **cách server quyết định quyền**.

Chẳng hạn ba request sau có thể đều yêu cầu cùng một tài nguyên, nhưng không nên tự coi chúng tương đương:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
X-API-Key: <API_KEY>

```

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Cookie: __Host-session=<OPAQUE_SESSION_ID>

```

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Trong cả ba ví dụ, giá trị đặt giữa `<...>` là **placeholder**, không phải credential hoạt động. Domain `example.test` cũng chỉ dùng để minh họa.

Bài **“API key, cookie phiên và bearer token: các cách truyền thông tin truy cập”** thuộc chương **Xác thực và phân quyền** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo mục tiêu module, ta sẽ đọc toàn bộ hành trình HTTP request–response qua **method, URL, header, body, status code, HTTP version và kết nối**, rồi phân tích hệ quả của **cache, redirect, content negotiation, proxy, CORS và lỗi truyền tải** với từng loại credential.

> **Nguyên tắc xuyên suốt:** Credential cho biết client đang trình bày **bằng chứng truy cập** theo một cơ chế đã thỏa thuận; **server còn phải xác minh credential và kiểm tra quyền trên hành động, tài nguyên, tenant và ngữ cảnh cụ thể**. Việc có API key, cookie hoặc token không tự cho phép đọc mọi bản ghi.

## 1. Ba cách mang thông tin truy cập khác nhau thế nào?

| Tiêu chí | API key | Session cookie | Bearer access token |
|---|---|---|---|
| **Vị trí request điển hình** | Header do API quy định như `X-API-Key` | `Cookie: session=...` | `Authorization: Bearer ...` |
| **Nguồn phát** | Hệ thống quản lý API/key hoặc developer portal | Server ứng dụng sau khi thiết lập phiên | Authorization server/identity platform hoặc cơ chế cấp token |
| **Thường đại diện cho** | Ứng dụng, dự án, service account, tích hợp | Một phiên người dùng/browser hoặc principal gắn với session | Quyền truy cập của client, service hoặc truy cập thay mặt người dùng |
| **Lưu trạng thái** | Có thể tra key và policy trên server | Thường tra session store; một số hệ thống dùng cookie chứa dữ liệu được bảo vệ | Có thể là opaque token cần tra cứu, hoặc token tự chứa như JWT |
| **Vòng đời** | Thường dài hạn hơn, cần rotation/revocation | Hết hạn, logout, thu hồi phiên, rotation ID | Thường có thời hạn và scope/audience; thu hồi tùy kiến trúc |
| **Browser tự gửi?** | Không mặc định; JavaScript hoặc client phải chủ động đặt header | Có thể tự gửi theo domain/path/SameSite/credentials mode | Không mặc định; ứng dụng phải đặt header |
| **Mối nguy điển hình** | Rò khóa trong source/frontend/log, khóa quá rộng | CSRF, session fixation/hijacking, cookie scope sai | Đánh cắp/replay token, sai audience, scope quá rộng |
| **Authorization tài nguyên** | Vẫn bắt buộc nếu API có đối tượng/quyền | Vẫn bắt buộc | Vẫn bắt buộc |

**Đây là các cách triển khai thường gặp, không phải luật cứng.** Ví dụ một API key có thể đại diện cho người dùng cá nhân nếu hệ thống định nghĩa như vậy, hoặc một session cookie có thể chứa dữ liệu được ký/mã hóa thay vì chỉ là ID. Chính **API contract và cách server xác minh** quyết định ý nghĩa thực tế.

### 1.1. Authentication và authorization vẫn là hai bước

```text
Request:
  PATCH /v1/orders/812
  Credential: API key / session cookie / Bearer token

Authentication:
  Xác minh credential theo đúng cơ chế
  Thiết lập principal đáng tin

Authorization:
  principal có quyền orders:write?
  Có được sửa order 812?
  Đúng tenant, owner, state và field?

Response:
  2xx nếu thành công theo contract
  401 / 403 / 404 / mã khác nếu không
```

Ví dụ client có Bearer token với scope `orders:read`. Token hợp lệ **không đủ** cho `PATCH` yêu cầu `orders:write`. Tương tự, session cookie hợp lệ của Alice **không** cho phép xem order của Bob ở tenant khác.

### 1.2. Ai là principal?

**Principal** có thể là end user, application, service account hoặc một chủ thể được hệ thống xác minh. Đặc biệt:

- API key thường xác định **client ứng dụng** hoặc một tích hợp; không nhất thiết xác định user đang bấm nút.
- Cookie phiên thường liên kết tới **session**, có thể lưu principal và mức xác thực của người dùng.
- Access token có thể đại diện cho **ứng dụng** trong luồng service-to-service, không phải lúc nào cũng có người dùng cuối.

Không lấy `userId`, `role` hay `tenantId` từ query/body hoặc custom header do bên ngoài tự khai rồi coi đó là principal đã xác thực.

## 2. Nơi đặt credential và vai trò của HTTP

HTTP không có một “header chứa mọi loại secret” với ý nghĩa chung. Mỗi cách truyền có quy tắc riêng:

| Header/địa điểm | Ai gửi? | Mục đích |
|---|---|---|
| `X-API-Key` (ví dụ) | Client trong request | Khóa API theo contract riêng; không phải header auth tiêu chuẩn của HTTP |
| `Authorization` | Client trong request | Credentials cho origin theo authentication scheme |
| `Cookie` | Client/browser trong request | Gửi các cặp tên/giá trị cookie trong phạm vi phù hợp |
| `Set-Cookie` | Server trong response | Đặt/sửa/xóa cookie ở client |
| `WWW-Authenticate` | Server trong response | HTTP authentication challenge, đặc biệt trên `401` |
| `Proxy-Authorization` | Client tới forward proxy | Credential cho proxy, khác origin |
| `Proxy-Authenticate` | Proxy trong response | Challenge của proxy đi với `407` |

Đừng nhầm `Authorization` request với **quyết định phân quyền** ở server. Trường đó chỉ mang một credential theo cơ chế xác thực.

### 2.1. Không đưa bí mật vào URL cho tiện

Tránh các request như:

```http
GET /v1/orders/812?api_key=<API_KEY> HTTP/1.1
Host: api.example.test

GET /v1/orders/812?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: api.example.test

GET /v1/orders/812?session=<SESSION_ID> HTTP/1.1
Host: api.example.test

```

URL dễ đi vào **browser history, access log, telemetry, analytics, cache key, URL được copy hoặc hệ thống theo dõi**. TLS bảo vệ nội dung trên đường truyền, nhưng không xóa bí mật đã được ghi vào log ở endpoint/proxy. Có những giao thức hoặc API legacy cho phép query token trong ngữ cảnh hạn chế; **đừng xem chúng là mặc định an toàn**.

### 2.2. Body cũng không mặc nhiên là nơi an toàn hơn

Không tự chuyển token sang JSON body như:

```json
{"token":"<ACCESS_TOKEN>","orderId":812}
```

rồi cho rằng đã triển khai Bearer theo HTTP authentication. Bearer usage có các phương thức được quy định và hạn chế; **phải tuân thủ contract**. Body cũng có thể bị ghi log hoặc lưu trong telemetry. Với GET, body không phải cách vận chuyển credentials được thiết kế chung cho mọi API.

### 2.3. HTTP version không thay cơ chế

Trong HTTP/1.1, headers thường được minh họa bằng các dòng văn bản. Trong HTTP/2 và HTTP/3, header fields được đóng gói thành header blocks và tên header trên wire được viết thường, nhưng ngữ nghĩa không đổi:

```text
HTTP/1.1: Authorization: Bearer <TOKEN>
HTTP/2:   authorization: Bearer <TOKEN>
HTTP/3:   authorization: Bearer <TOKEN>
```

Tên HTTP header không phân biệt hoa/thường, **giá trị secret không được tự ý đổi hoa/thường**. HTTP/2/3 không tự khắc phục lỗi API key bị hard-code hay token bị ghi log.

## 3. API key: khóa ứng dụng theo contract của API

**API key** thường là một giá trị đủ khó đoán được server cấp cho một ứng dụng hoặc một tích hợp. Client trình bày khóa ở nơi API quy định và server **tra cứu/xác minh khóa cùng chính sách**.

Ví dụ custom header:

```http
GET /v1/usage HTTP/1.1
Host: api.example.test
X-API-Key: <API_KEY>
Accept: application/json

```

Tên `X-API-Key` chỉ là **quy ước**. Có API dùng `Api-Key`, `x-api-key`, header riêng khác, hoặc:

```http
Authorization: ApiKey <API_KEY>
```

Ví dụ sau chỉ có ý nghĩa khi API **công bố và triển khai scheme ApiKey**. HTTP không mặc định định nghĩa một scheme `ApiKey` phổ quát. **Không tự đổi** từ `X-API-Key` sang `Authorization: Bearer` trừ khi contract xác nhận khóa ấy thực sự là Bearer credential.

### 3.1. API key thường chứng minh điều gì?

Một key có thể giúp server biết:

- Ứng dụng nào đang gọi.
- Chính sách quota/rate limit hoặc billing nào áp dụng.
- Service account hay project nào đã được cấp quyền.
- Những API products/endpoint nào key được phép sử dụng.
- Key đã hết hạn, bị khóa, xoay vòng hay chưa.

**API key không nhất thiết chứng minh danh tính người dùng cuối.** Ví dụ website có cùng API key cho mọi người dùng thì server không thể suy ra ai đang sở hữu order 812 chỉ từ key đó.

### 3.2. Tra cứu và xác minh key trên server

Luồng minh họa:

```mermaid
sequenceDiagram
    participant C as Client tích hợp
    participant G as API Gateway
    participant S as Orders API
    C->>G: GET /v1/orders/812 + X-API-Key
    Note over G: Kiểm tra key, trạng thái, quota, audience/policy nếu có
    G->>S: Chuyển context client đã xác minh qua trust boundary
    Note over S: Kiểm tra action + object + tenant
    S-->>G: 200 / 403 / 404 hoặc kết quả khác
    G-->>C: HTTP response
```

Gateway có thể kiểm tra key nhưng không biết order 812 thuộc tenant nào. **Origin vẫn cần chính sách theo object** nếu có dữ liệu/tác vụ riêng tư.

### 3.3. Phát hành, giới hạn và rotation API key

Một vòng đời quản lý key phù hợp nên có:

1. **Tạo key khó đoán** bằng nguồn ngẫu nhiên mật mã an toàn, không dùng username hoặc số tăng dần.
2. **Gắn key vào đúng client/project/service** cùng phạm vi và môi trường.
3. **Chỉ hiển thị bí mật khi cần**; lưu tại secret manager hoặc nơi quản lý credential phù hợp.
4. **Không lưu plaintext ngoài nhu cầu**; có thể lưu hash/verifier của key khi thiết kế cho phép, tương tự xử lý secret.
5. **Cấp quyền tối thiểu** và quota; key dùng để đọc không mặc nhiên có quyền xóa.
6. **Rotate** qua quy trình phát hành key mới, chuyển client, thu hồi key cũ; tránh gián đoạn khi rollout.
7. **Thu hồi ngay khi nghi ngờ lộ** và kiểm tra những hệ thống có thể vẫn cache kết quả xác minh.
8. **Audit** việc sử dụng theo ID/key prefix không nhạy cảm, không ghi nguyên key vào log.

API key **không phải password hash**. Việc lưu một giá trị hash của key tại server là một quyết định bảo mật, không làm key trên client trở nên công khai được.

### 3.4. API key trong frontend có thật sự là bí mật?

Một API key nằm trong JavaScript bundle hoặc HTML tải xuống trình duyệt **có thể được người dùng và bên khác xem**. Vì vậy không được coi key đó là secret bảo vệ tài nguyên nhạy cảm. Một số public client keys chỉ dùng để nhận diện project/quota và được kết hợp với **origin restrictions, policy và các kiểm soát khác**, nhưng bản thân chúng **không xác thực được user**.

Nếu API key cần giữ bí mật, nên đặt nó ở backend/BFF đáng tin thay vì gửi tới browser:

```text
Browser -> Backend/BFF -> Third-party API
                   |
                   +-- API key được quản lý phía server
```

Backend vẫn phải kiểm tra quyền người dùng trước khi dùng key thay mặt người đó. Không xây một proxy “ai cũng gọi được” chỉ vì key không xuất hiện ở frontend.

### 3.5. API key hết hạn hoặc không hợp lệ trả mã gì?

**Không có một status duy nhất được HTTP chuẩn hóa cho mọi custom API key header**. Một API có thể dùng `401` khi thiếu/sai credential, `403` khi key đã được nhận diện nhưng bị chặn/không đủ quyền, hoặc mã khác theo contract.

Nếu endpoint áp dụng **HTTP authentication framework** và trả `401`, response phải có `WWW-Authenticate` challenge phù hợp. Nhưng custom header `X-API-Key` **không tự trở thành một scheme có challenge chuẩn**. Thiết kế rõ contract để client không đoán hành vi từ tên key.

### 3.6. Quota không đồng nghĩa quyền

Một API key hợp lệ nhưng vượt quota thường có thể gặp `429 Too Many Requests` và `Retry-After` khi phù hợp. Nó **không chứng minh** caller bị thiếu quyền đọc dữ liệu; ngược lại, còn quota không có nghĩa key đủ quyền cho mọi endpoint.

## 4. Session cookie: trình duyệt mang định danh phiên

Với **session-based authentication**, server thường tạo một phiên sau khi người dùng đăng nhập thành công và gửi một cookie trong response. Browser lưu cookie theo quy tắc của mình rồi đính kèm nó trong các request đủ điều kiện.

Một response đăng nhập thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-session=<RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax

{"authenticated":true}
```

Request sau đó:

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<RANDOM_SESSION_ID>
Accept: application/json

```

**`Set-Cookie` là response header** dùng để tạo/cập nhật cookie. **`Cookie` là request header** gửi tên và giá trị cookie hiện có. Browser không gửi các thuộc tính `Secure`, `HttpOnly`, `SameSite` hay `Path` trong request `Cookie`; chúng là **quy tắc lưu/gửi** được áp dụng ở phía client.

### 4.1. Session ID là gì?

Trong cách triển khai stateful phổ biến:

```text
Cookie:
  __Host-session = opaque, unpredictable identifier

Server session store:
  session ID -> principal=alice
             -> authenticated_at=...
             -> expires_at=...
             -> security context

Resource policy:
  Alice có được GET /v1/orders/812 không?
```

Session ID cần đủ **ngẫu nhiên, khó đoán**, được liên kết với trạng thái do server quản lý. Không dùng chuỗi `alice:admin`, số thứ tự tăng dần hoặc Base64 của email làm session ID.

**Cookie không phải session store**: cookie là cơ chế HTTP/browser để vận chuyển một cặp name/value. Một ứng dụng cũng có thể đặt token có cấu trúc trong cookie (chẳng hạn dữ liệu được ký/mã hóa); khi đó nó phải xác minh token và tuân thủ đầy đủ quy tắc cookie/session của kiến trúc đó.

### 4.2. Các thuộc tính Set-Cookie và giới hạn của chúng

| Thuộc tính | Cách hiểu đúng | Không giải quyết điều gì? |
|---|---|---|
| **`Secure`** | Hạn chế gửi cookie trên kết nối không an toàn theo quy tắc user agent | Không ngăn rò sau khi TLS terminate hoặc qua logs |
| **`HttpOnly`** | Ngăn JavaScript đọc cookie qua `document.cookie` | Không ngăn browser **gửi** cookie và không tự chặn CSRF |
| **`SameSite=Lax`** | Hạn chế nhiều trường hợp gửi cookie cross-site; cho phép một số top-level navigation theo quy tắc | Không thay thế mọi cơ chế CSRF |
| **`SameSite=Strict`** | Hạn chế gửi cookie chặt hơn trong ngữ cảnh cross-site | Có thể ảnh hưởng trải nghiệm navigation/login |
| **`SameSite=None`** | Cho phép sử dụng cookie trong các ngữ cảnh cross-site theo chính sách browser; trình duyệt hiện đại yêu cầu `Secure` | Không bảo đảm third-party cookies luôn được phép |
| **`Path`** | Giới hạn đường dẫn mà browser gửi cookie | Không phải một ranh giới authorization đáng tin |
| **`Domain`** | Giới hạn host/domain scope; vắng thuộc tính thường tạo host-only cookie | Không nên mở rộng sang mọi subdomain nếu không cần |
| **`Max-Age`/`Expires`** | Quản lý thời gian lưu cookie ở client | Không thay thế expiration/revocation tại server |

**Site khác origin:** hai subdomain có thể khác origin nhưng cùng site theo quy tắc schemeful same-site. Vì vậy **SameSite và CORS không phải hai tên của cùng cơ chế**. CORS giới hạn JavaScript đọc/cấp quyền cross-origin theo response, còn SameSite ảnh hưởng việc browser gửi cookie trong ngữ cảnh site.

### 4.3. Prefix __Host- để giảm phạm vi cookie

Ví dụ tên `__Host-session` dùng prefix được các browser hỗ trợ áp dụng quy tắc chặt hơn:

```http
Set-Cookie: __Host-session=<SESSION_ID>; Secure; Path=/; HttpOnly; SameSite=Lax
```

Đối với `__Host-`, cookie phải dùng `Secure`, `Path=/` và **không có thuộc tính Domain**. Nhờ đó cookie là host-only và tránh một số lỗi phạm vi cookie từ subdomain. Prefix là **biện pháp tăng cường**, không thay thế bảo vệ session, TLS hoặc authorization.

Đừng chỉ copy prefix vào tên rồi thêm `Domain=.example.test`: cấu hình này không thỏa ràng buộc của `__Host-`.

### 4.4. Nhiều cookie và tên trùng

Request có thể chứa nhiều cặp cookie:

```http
Cookie: theme=dark; __Host-session=<SESSION_ID>; locale=vi
```

Client không tự gửi thông tin `SameSite` của từng cookie trong header. Server phải dùng cookie parser đáng tin, xác định đúng tên session, và xử lý các trường hợp tên trùng/path/domain mơ hồ một cách an toàn.

Trong response, nhiều cookie thường được đặt bằng **nhiều trường `Set-Cookie` riêng biệt**:

```http
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Secure; SameSite=Lax
```

Không gộp mọi `Set-Cookie` thành một trường dùng dấu phẩy đơn giản: cú pháp cookie, đặc biệt `Expires`, có thể chứa dấu phẩy; thư viện HTTP cần xử lý đúng semantics.

## 5. Vòng đời session: đăng nhập, dùng, làm mới và đăng xuất

Session-based login là một quy trình ứng dụng; **HTTP Cookie chỉ vận chuyển trạng thái cần thiết**, không tự định nghĩa toàn bộ quy trình authentication.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Web Application
    participant ST as Session Store
    B->>A: POST /login + thông tin đăng nhập qua TLS
    Note over A: Xác minh credential và chính sách login
    A->>ST: Tạo session ID ngẫu nhiên gắn với principal
    ST-->>A: Session mới
    A-->>B: 200/303 + Set-Cookie: __Host-session=...
    B->>A: GET /account + Cookie: __Host-session=...
    A->>ST: Tra session, hết hạn, trạng thái tài khoản
    ST-->>A: principal hợp lệ
    Note over A: Kiểm tra quyền trên tài nguyên
    A-->>B: 200 hoặc 403/404 theo policy
    B->>A: POST /logout + Cookie + CSRF protection khi cần
    A->>ST: Invalidate session
    A-->>B: Set-Cookie: __Host-session=; Max-Age=0; ...
```

### 5.1. Session fixation và rotation ID

**Session fixation** xảy ra nếu kẻ tấn công có thể ép client dùng một session ID đã biết và server giữ nguyên ID đó sau khi người dùng đăng nhập. Bảo vệ thường gồm **tạo/đổi session ID khi nâng mức xác thực** (ví dụ sau login, step-up), và không chấp nhận session ID do attacker áp đặt từ nguồn không tin cậy.

Không dùng session ID liên tục vô hạn chỉ vì browser chưa đóng tab; hãy áp dụng **idle timeout, absolute lifetime, revocation** và policy theo mức độ nhạy cảm.

### 5.2. Đăng xuất cần cả server và client

Ví dụ xóa cookie phía client:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

Để browser xóa đúng cookie, cần khớp các thuộc tính scope quan trọng như **name, Path, Domain** (nếu đã có Domain). Nhưng chỉ xóa cookie phía browser **chưa đủ**: session ID bị sao chép trước đó vẫn có thể được dùng nếu server không thu hồi phiên.

### 5.3. CSRF: vì sao cookie tự động gửi vừa tiện vừa có rủi ro?

Khi browser tự gắn cookie cho một request phù hợp, một website không đáng tin có thể cố khiến browser gửi **request thay đổi trạng thái** thay mặt người dùng. Đó là nhóm rủi ro **Cross-Site Request Forgery (CSRF)**.

Ví dụ một ứng dụng không nên cho phép thay email chỉ dựa trên việc cookie tồn tại:

```http
POST /v1/profile/change-email HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>
Content-Type: application/x-www-form-urlencoded

email=new%40example.test
```

Những lớp bảo vệ thường được kết hợp:

- **CSRF token** ngẫu nhiên, ràng buộc phiên hoặc theo thiết kế đã kiểm chứng.
- Kiểm tra `Origin` (và `Referer` khi thích hợp) cho các request ghi.
- `SameSite` theo mô hình navigation và SSO/cross-site cần hỗ trợ.
- Không dùng `GET` để thực hiện hành động có side effect.
- Không thiết kế endpoint cho phép thay đổi trạng thái từ request thiếu kiểm soát chỉ vì browser đã có cookie.

**HttpOnly không ngăn CSRF**: JavaScript bên ngoài không cần đọc cookie nếu browser đã tự gửi nó. **SameSite giảm nguy cơ nhưng không phải bảo vệ duy nhất**, nhất là các mô hình có nhiều subdomain hoặc exception browser.

### 5.4. XSS khác CSRF

**Cross-Site Scripting (XSS)** là việc script không đáng tin chạy trong ngữ cảnh trang. `HttpOnly` giúp hạn chế script đọc trực tiếp cookie phiên, nhưng script có thể vẫn **gửi request bằng quyền của browser** và quan sát response được phép trong origin đó.

Vì thế bảo mật session cần chống XSS (sanitization/escaping, CSP thích hợp), CSRF controls, đúng cookie attributes và authorization ở server. Không quảng bá `HttpOnly` như một công tắc “chống được mọi tấn công phiên”.

### 5.5. Cookie không cấp quyền cho mọi tài nguyên

Ngay khi server tra được principal Alice từ session:

```text
Cookie session hợp lệ: alice, tenant shop-a
GET /v1/orders/812 thuộc alice/shop-a -> có thể 200
GET /v1/orders/913 thuộc bob/shop-b   -> 403 hoặc masked 404
```

Server không được nhận `orderId` từ URL rồi trả luôn object nếu thiếu **object-level authorization**. Một ứng dụng session-based vẫn có thể mắc **BOLA/IDOR** giống API dùng Bearer token hoặc API key.

## 6. Bearer access token: trình bày quyền truy cập được cấp

**OAuth 2.0 Bearer Token Usage (RFC 6750)** mô tả cách client gửi một access token tới protected resource bằng HTTP `Authorization`:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

**Bearer** là authentication scheme. Client trình bày **token do nó đang nắm giữ**; một bên khác lấy được token thuần Bearer thường có thể phát lại token đó trong phạm vi được chấp nhận. Bởi vậy Bearer token phải được bảo vệ như secret, không phải thông tin hiển thị công khai.

### 6.1. Bearer token không nhất thiết là JWT

| Định dạng | Ví dụ hình thức | Server thường xác minh thế nào? |
|---|---|---|
| **Opaque token** | Một chuỗi ngẫu nhiên không có claims đọc được | Tra cứu trạng thái/metadata trong kho token hoặc introspection đáng tin |
| **JWT access token** | Ba phần base64url theo profile JWT được dùng | Xác minh signature/algorithm, issuer, audience, thời hạn, token purpose và các điều kiện |
| **Sender-constrained access token** | Có cơ chế ràng buộc với khóa/chứng chỉ của client | Ngoài token, xác minh bằng chứng sở hữu khóa theo protocol thích hợp |

Không tự tách mọi Bearer token theo dấu chấm rồi đọc `scope`; opaque token không cung cấp cấu trúc đó. Đối với JWT, **decode payload khác verify chữ ký và các claims**.

### 6.2. Scope là một điều kiện, không phải giấy phép toàn cục

Giả sử token được cấp scope `orders:read`:

```text
GET /v1/orders/812 (đơn của Alice)  -> có thể được phép
PATCH /v1/orders/812                -> có thể 403 thiếu orders:write
GET /v1/orders/913 (đơn của Bob)   -> có thể 403/404 do owner/tenant
```

Chuỗi scope như `orders:read` là **quy ước của API**, không phải quyền định nghĩa sẵn trong mọi HTTP server. Resource server phải kiểm tra action, permission, tenant, ownership, state và field-level policy.

### 6.3. Audience/issuer/time quan trọng

Khi chấp nhận access token, server có thể cần kiểm tra:

- **Issuer** (ví dụ `iss`) là nguồn đáng tin được cấu hình.
- **Audience** (`aud` nếu profile dùng) dành cho đúng resource server.
- **Expiration** (`exp`) và **not-before** (`nbf` nếu có).
- **Chữ ký/token protection** theo thuật toán và key đã được cho phép.
- **Token type/purpose**: access token, không nhầm OIDC ID token dành cho client.
- **Scope và các chính sách** liên quan; revocation/user disable khi hệ thống yêu cầu.

Token có chữ ký hợp lệ nhưng `aud=payments-api` **không nên được Orders API chấp nhận** chỉ vì mọi API cùng chia sẻ issuer. Việc kiểm tra signature một mình không đủ.

### 6.4. Bearer, OAuth 2.0 và OIDC có vai trò khác nhau

**OAuth 2.0** cung cấp framework về authorization và cấp quyền truy cập. **Bearer** mô tả một cách dùng access token. **OpenID Connect (OIDC)** bổ sung lớp identity/authentication cho client dựa trên OAuth 2.0.

Phân biệt:

| Credential | Gửi cho ai? | Mục đích |
|---|---|---|
| **Access token** | Resource API có audience phù hợp | Gọi protected resources |
| **Refresh token** | Authorization server/token endpoint, theo flow đã cấp | Xin access token mới |
| **OIDC ID token** | Client trong ngữ cảnh OIDC | Chứng minh thông tin về sự kiện đăng nhập/identity theo contract |

**Không gửi refresh token trực tiếp tới Orders API** vì access token hết hạn. **Không dùng ID token như access token** chỉ vì cả hai có thể chứa JWT claims.

### 6.5. Vòng đời token và giới hạn thu hồi

Một access token có thể được cấp thời hạn tương đối ngắn, còn refresh token (nếu có) được quản lý với điều kiện chặt hơn. Khi access token hết hạn, client **chỉ được xin token mới theo flow hợp lệ** và giới hạn retry.

Với opaque token, resource server có thể tra trạng thái trung tâm. Với JWT tự xác minh tại API, **việc thu hồi trước thời hạn không tự động có hiệu lực** nếu server không có policy lookup, revocation/invalidation hoặc lifetime phù hợp.

Đừng cam kết “logout lập tức hủy mọi JWT” khi kiến trúc chỉ chờ token hết hạn. Khác với session cookie tham chiếu session store, chiến lược thu hồi JWT cần thiết kế rõ.

### 6.6. Token bị đánh cắp có thể bị replay

Bearer thuần túy không yêu cầu client chứng minh sở hữu một private key trong từng request. Vì vậy:

- Giữ token trong storage thích hợp.
- Dùng TLS với xác minh hostname/certificate đúng.
- Hạn chế scope, audience, thời gian sống và quyền của principal.
- Redact header Authorization trong logs.
- Không đưa token vào URI hoặc gửi qua redirect sang origin khác.
- Khi threat model yêu cầu, nghiên cứu sender-constrained tokens như mTLS-bound tokens hoặc DPoP theo giao thức phù hợp; đó **không phải** tính năng tự có của mọi Bearer token.

## 7. Chọn cơ chế nào cho từng dạng client?

Không có một cơ chế tối ưu tuyệt đối. Nên bắt đầu từ **kiểu client**, **ai cần được nhận diện**, **nguy cơ chính** và **độ phức tạp vận hành**.

| Bối cảnh | Cách thường hợp lý | Điều kiện không thể bỏ qua |
|---|---|---|
| Browser web app phục vụ người dùng | Session cookie HttpOnly/Secure/SameSite, có thể qua BFF | CSRF/XSS, session lifecycle, object-level authorization |
| Backend gọi dịch vụ đối tác theo project | API key hoặc access token theo contract | Secret management, rotate, least privilege, quota |
| Service-to-service có identity platform | OAuth access token/workload identity hoặc mTLS theo kiến trúc | Đúng audience, principal, token lifetime, permissions |
| Mobile/native app | Access token theo flow phù hợp | Secure storage, refresh, không hard-code secrets trong binary |
| SPA gọi API thay mặt người dùng | OAuth/OIDC flow phù hợp hoặc BFF/session tùy thiết kế | XSS, CSRF nếu cookie, PKCE/redirect integrity khi thích hợp |
| Public SDK từ trình duyệt | Key công khai *chỉ* cho identification/quota nếu contract cho phép | Không coi key công khai là bí mật hay user authentication |

### 7.1. Khi API key và cookie/token được dùng đồng thời

Một API có thể yêu cầu **nhiều yếu tố hoặc nhiều tầng**:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
X-API-Key: <CLIENT_PROJECT_KEY>
Authorization: Bearer <USER_ACCESS_TOKEN>

```

Theo một contract như vậy:

- API key có thể xác định **ứng dụng/project**, quota và môi trường.
- Bearer token có thể xác định **quyền truy cập của client hoặc người dùng**.
- Resource server vẫn phải kiểm tra **quyền trên order 812**.

Điều này chỉ hợp lệ nếu API **chủ động công bố hai trường cùng được dùng**. Không tự thêm nhiều credential không được yêu cầu; chúng tăng bề mặt rò rỉ và có thể tạo lỗi parse/thứ tự ưu tiên.

Tương tự, một browser có cookie phiên và Bearer token trong cùng request cần một **chính sách chọn identity rõ ràng**: không để server chọn “user quyền cao hơn” tùy header/cookie nào được parse trước.

### 7.2. Sơ đồ lựa chọn theo nhu cầu

```mermaid
flowchart TD
    A["Client cần truy cập protected resource"] --> B{"Cần định danh user cuối?"}
    B -- "Có, app browser với backend tin cậy" --> C["Cân nhắc session cookie + BFF"]
    B -- "Có, client gọi API thay mặt user" --> D["Cân nhắc OAuth/OIDC và access token theo flow"]
    B -- "Không, chỉ project/service" --> E{"API contract hỗ trợ gì?"}
    E -- "API key" --> F["Quản lý key, quota, rotation, quyền tối thiểu"]
    E -- "Access token/workload identity" --> G["Quản lý issuer, audience, lifetime, scope"]
    C --> H["Áp dụng CSRF/XSS và session controls"]
    D --> I["Bảo vệ token và refresh flow"]
    F --> J["Resource-level authorization"]
    G --> J
    H --> J
    I --> J
```

Sơ đồ không thay thế threat modeling: một app có thể sử dụng đồng thời nhiều cơ chế hoặc lựa chọn khác theo compliance, SSO, proxy và nền tảng triển khai.

## 8. HTTP status: thiếu credential, sai credential, thiếu quyền

Việc truyền secret ở header hay cookie **không tự định nghĩa status**. Cần hiểu semantics chung của HTTP và contract của từng cơ chế.

| Tình huống | Kết quả HTTP phổ biến | Cách hiểu |
|---|---|---|
| Protected API dùng HTTP auth, không có credentials | **`401 Unauthorized`** + `WWW-Authenticate` | Chưa có authentication hợp lệ |
| Bearer token sai/hết hạn | **`401`** với Bearer `invalid_token` khi phù hợp | Credential không được chấp nhận |
| Bearer token hợp lệ nhưng thiếu scope | **`403 Forbidden`**, có thể `insufficient_scope` | Authorization failure |
| Session hết hạn ở web app | Có thể 401, hoặc redirect login cho navigation | Phụ thuộc contract web/session |
| API key custom header bị thiếu/sai | Thường 401/403 theo contract | Không có một challenge chuẩn mặc định cho mọi API key |
| Đã nhận diện principal nhưng thiếu quyền object | **`403`** hoặc masked **`404`** | Resource policy từ chối |
| Proxy yêu cầu credential | **`407 Proxy Authentication Required`** | Proxy, không phải origin |
| Quá nhiều requests/quota | **`429 Too Many Requests`** | Rate limit, có thể `Retry-After` |
| TLS/DNS/timeout trước khi có headers | **Không có HTTP response status** | Transport failure, không tự gọi là 401/403 |

### 8.1. 401 cần challenge khi dùng HTTP authentication

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Theo RFC 9110, **response 401 phải kèm ít nhất một `WWW-Authenticate` challenge áp dụng cho tài nguyên đích**. Đây là trách nhiệm của HTTP authentication framework; API key custom header và session-cookie login **không tự định nghĩa sẵn một challenge tương ứng**.

Vì vậy một ứng dụng cookie-based có thể chọn response 401 hoặc redirect cho luồng browser tùy contract, nhưng nếu nó gửi **401** thì vẫn cần cân nhắc yêu cầu `WWW-Authenticate` của HTTP. Đừng chế một schema Bearer challenge chỉ để “hợp thức hóa” API key custom header khi server không hỗ trợ Bearer.

### 8.2. 401 khác 403, và 404 có thể che giấu

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

Ở đây Bearer token có thể đã được chấp nhận nhưng thiếu quyền `orders:write`. Nếu order thuộc tenant khác, server còn có thể trả **404 để không tiết lộ resource tồn tại**.

**Không phải mọi 403 đều yêu cầu `WWW-Authenticate`**: 403 có thể do owner/tenant policy, WAF hoặc các quy tắc khác. Status 403 nói server hiểu request nhưng từ chối thực hiện; nó **không tuyệt đối đòi hỏi authentication trước đó** trong mọi hoàn cảnh.

### 8.3. Body lỗi không thay status/headers

Một API có thể dùng **Problem Details (RFC 9457)**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Access denied",
  "status": 403,
  "code": "ORDER_READ_DENIED"
}
```

`code` trong JSON là **extension riêng** của API. `status` bên trong Problem Details chỉ là thông tin advisory; client phải xử lý theo **HTTP status thực nhận**. Gateway/WAF có thể trả HTML hoặc body rỗng thay vì JSON, nên luôn kiểm tra `Content-Type`.

### 8.4. GET, HEAD, POST và 204/304 vẫn có quy tắc riêng

Cookie, key hoặc token không đổi HTTP method semantics:

- `HEAD` thường chịu cùng chính sách truy cập representation với GET nhưng **không có response content**.
- `204 No Content` không mang content dù client đã gửi credential.
- `304 Not Modified` không có content và **không cấp quyền** trên bản lưu cache.
- `POST`/`PATCH` có thể có side effect; authentication retry và lỗi mạng phải xét idempotency/contract.

Không cố parse JSON body sau `204`/`304` hoặc HEAD; không tự kết luận `200` nghĩa operation đã thành công ở cấp nghiệp vụ nếu body thể hiện một kết quả nghiệp vụ âm hợp lệ.

## 9. Trình duyệt, CORS và CSRF: ba credential hoạt động khác nhau

Browser thường **không tự đặt** `Authorization: Bearer ...` hoặc custom `X-API-Key` chỉ vì người dùng đang truy cập một trang. Nhưng browser có thể **tự đính kèm cookie** nếu domain, path, SameSite, Secure và request credentials mode cho phép.

### 9.1. Ba request JavaScript khác nhau

**Dùng API key qua custom header** (chỉ hợp lý khi key được phép công khai cho browser hoặc môi trường có kiểm soát):

```javascript
fetch("https://api.example.test/v1/public-usage", {
  headers: { "X-API-Key": publicProjectKey }
});
```

**Dùng Bearer token đã được cấp đúng audience**:

```javascript
fetch("https://api.example.test/v1/orders/812", {
  headers: { "Authorization": "Bearer " + accessToken }
});
```

**Dùng cookie session mà browser được phép gửi**:

```javascript
fetch("https://app.example.test/v1/account", {
  credentials: "include"
});
```

Ví dụ chỉ cho thấy **cách truyền**. Nó không giới thiệu cách an toàn để lưu/key/token hay xác thực người dùng. Với cross-origin fetch, server còn phải có chính sách CORS phù hợp.

### 9.2. Authorization và custom header có thể gây preflight

Một browser script muốn gửi `Authorization` hoặc `X-API-Key` tới một origin khác có thể kích hoạt **CORS preflight**:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization,x-api-key

```

Một preflight response minh họa:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization, X-API-Key
Vary: Origin

```

Preflight **không phải request GET thực** và thông thường **không mang credential của request chính**. Thành công ở preflight chỉ cho phép browser tiếp tục theo **cross-origin policy**, **không** có nghĩa token/key hợp lệ hoặc user có quyền đọc order 812.

Một gateway buộc Authorization trên **mọi OPTIONS** mà không xử lý preflight phù hợp có thể khiến frontend báo lỗi CORS trước khi GET được gửi. Điều chỉnh đúng CORS/preflight policy **không có nghĩa mở mọi endpoint OPTIONS cho Internet mà không có kiểm soát**.

### 9.3. Cookie cross-origin cần credentials mode và CORS riêng

Với cookie session trong browser, JavaScript cross-origin có thể dùng:

```javascript
const response = await fetch("https://app.example.test/v1/account", {
  credentials: "include"
});
```

Server cần response CORS phù hợp, ví dụ:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Ví dụ áp dụng khi frontend đang chạy tại `https://portal.example.test` và origin đó được server cho phép. **Không dùng `Access-Control-Allow-Origin: *` cùng credentialed browser requests**; browser không chấp nhận tổ hợp này để script đọc response theo cơ chế CORS credentials.

Quan trọng: CORS cho phép JS đọc response **không tự làm cookie được gửi**. Browser còn xét cookie scope/SameSite/Secure, chính sách third-party cookies và credentials mode. Nếu cookie bị chặn, thêm `Access-Control-Allow-Credentials: true` một mình không sửa được.

### 9.4. Vì sao không đặt Cookie header bằng JavaScript fetch?

`Cookie` là một trong những **forbidden request headers** đối với JavaScript trong browser; browser tự quyết định cookie nào được đính kèm. Vì vậy đoạn sau **không phải** cách đúng để thiết lập phiên:

```javascript
// Ví dụ cố ý sai trong browser:
fetch("/account", {
  headers: { Cookie: "session=<ID>" }
});
```

Để browser dùng session cookie, server gửi `Set-Cookie`; browser tuân thủ cookie policy và request credentials mode. Nếu cần dùng cookie trên server-side HTTP client, thư viện có cookie jar/handler riêng theo hợp đồng.

### 9.5. CORS không phải cơ chế phân quyền

Kẻ gọi bằng cURL hoặc một backend không cần browser CORS để gửi request. CORS bảo vệ một phần **khả năng đọc response của JavaScript cross-origin**, không chứng minh user là ai hoặc có quyền trên object.

Với một request có cookie session, **CSRF protection** xử lý nguy cơ browser gửi request không mong muốn. Với Bearer do JS chủ động gắn, cần đặc biệt chú ý **XSS và token storage**; nếu token lại nằm trong cookie tự động gửi thì vẫn phải đánh giá CSRF như cookie session.

### 9.6. Status thực nhận có thể bị browser che bởi CORS error

Một gateway có thể thật sự trả `403 Forbidden` nhưng **không thêm `Access-Control-Allow-Origin` đúng chính sách**. Browser sẽ không expose response cho frontend, nên JavaScript có thể chỉ thấy lỗi kiểu network/CORS.

Không kết luận “HTTP request không tới server” chỉ vì fetch reject. Dùng logs của gateway/origin và quan sát network theo quyền phù hợp; kiểm tra CORS headers trên **cả nhánh thành công và nhánh lỗi**.

Nếu frontend cần đọc `WWW-Authenticate` từ 401/403 của Bearer, server có thể cần:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

Việc expose header chỉ nên thực hiện theo chính sách, không đưa token hoặc bí mật vào challenge. `Access-Control-Expose-Headers` không cấp quyền mới cho user.

## 10. Bảo mật đường truyền, gateway, logs và redirect

### 10.1. Cả ba loại credential đều cần bảo vệ trên đường truyền

| Cơ chế | Nếu bị nghe lén/đánh cắp sẽ thế nào? |
|---|---|
| API key | Bên khác có thể dùng key theo quyền/quota mà key được cấp |
| Cookie session | Bên khác có thể chiếm phiên nếu session ID còn hợp lệ |
| Bearer access token | Bên khác có thể replay token trong phạm vi nó được server chấp nhận |

**HTTPS/TLS được xác minh đúng** là nền tảng: bảo vệ HTTP request headers, body và response trên chặng kết nối đã mã hóa; xác minh hostname/certificate giúp giảm nguy cơ gửi credential cho endpoint giả.

Không dùng:

- Kết nối HTTP plaintext để gửi credential thật.
- Tùy chọn bỏ xác minh chứng chỉ như `curl -k` hoặc trust-all certificate manager.
- URL query chứa API key/session ID/Bearer token.
- Proxy không tin cậy có thể đọc hoặc ghi log các trường bí mật mà không có chính sách bảo vệ.

**TLS không bảo vệ credential sau khi proxy terminate TLS và ghi nó vào log.** Mỗi chặng client → gateway → origin → downstream có trust boundary riêng.

### 10.2. Gateway chỉ nên chuyển đúng thông tin cần thiết

```text
Client
  | HTTPS + credential theo contract
  v
API Gateway / Reverse Proxy
  | kiểm tra API key / Bearer token / session khi có trách nhiệm
  | strip identity headers do client tự khai
  v
Origin Application
  | principal/context đáng tin từ trust boundary
  | object/tenant/field-level authorization
  v
Data Store / Downstream
```

Một số gateway kiểm tra API key, token hoặc cookie; một số chỉ reverse proxy tới app. **Không mặc định gateway đã xác thực** nếu thiết kế thực tế không quy định.

Nếu chuyển identity context qua headers như `X-User-ID` hoặc `X-Tenant-ID`, gateway phải **xóa/ghi đè dữ liệu do Internet client gửi** và origin chỉ tin chúng qua kết nối đã xác thực/bảo vệ. Đừng để client tự khai role `ADMIN` rồi bypass object-level policy.

### 10.3. Phân biệt Origin và Proxy credentials

Một forward proxy có thể đòi:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Client dùng `Proxy-Authorization` khi xác thực với proxy; đây **không phải** API key, session cookie hoặc Bearer token dành cho origin theo request thông thường. Không forward proxy credential tới origin hay gửi access token của Orders API cho proxy chỉ vì thấy `407`.

### 10.4. Redirect có thể chuyển secret sai đích

Giả sử client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Server trả:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

Request theo `Location` tới **origin mới** phải được xử lý riêng. Không tự động gắn lại Bearer token hoặc API key cho host khác; một số HTTP clients sẽ xóa Authorization khi đổi origin nhưng **hành vi cụ thể phụ thuộc thư viện/cấu hình**.

Cookies do browser quản lý phạm vi theo domain/path/SameSite, song cấu hình cookie quá rộng cũng có thể đưa cookie tới nhiều hosts hơn cần thiết. Tránh `Domain` mở rộng khi không có nhu cầu và sử dụng cookie scope phù hợp.

Khi redirect, xét đồng thời:

1. Scheme có bị hạ từ HTTPS xuống HTTP không?
2. Host/port có khác origin được phép nhận credential không?
3. Có giữ hay đổi method/body theo loại `301`/`302`/`303`/`307`/`308` không?
4. Có phát lại payload nhạy cảm hoặc non-idempotent operation không?
5. Có loop hoặc quá nhiều hops không?

Đối với SDK nhạy cảm, **tắt auto-follow redirect** để kiểm tra Location thủ công là một lựa chọn hữu ích.

### 10.5. Logs, traces và audit cần redaction

Không ghi nguyên:

```http
X-API-Key: <API_KEY>
Cookie: __Host-session=<SESSION_ID>
Authorization: Bearer <ACCESS_TOKEN>
Set-Cookie: __Host-session=<SESSION_ID>; Secure; HttpOnly
```

vào access logs, debug traces, APM spans, exception messages, crash dumps hay CI artifacts. Các trường này có thể **tái sử dụng để truy cập** khi chưa bị thu hồi.

Nên ghi các metadata không nhạy cảm như **request ID, mã client/key ID an toàn, tenant đã được xác minh, loại credential, route, status, policy decision và thời gian**, với quyền truy cập log được kiểm soát. Không dùng token nguyên văn làm correlation ID.

## 11. HTTP caching và dữ liệu tùy người gọi

Cache có thể làm sai kết quả xác thực/phân quyền nếu một response cá nhân được lưu và phục vụ cho principal khác.

Một response đơn hàng nhạy cảm có thể chọn:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept

{"id":812,"owner":"alice","state":"PAID"}
```

`no-store` yêu cầu cache không lưu response; `private` cho biết shared cache không được lưu response theo quy tắc. Đây là ví dụ lựa chọn chặt, không phải mọi tài nguyên có authentication đều phải cấm cache tuyệt đối.

### 11.1. Authorization và shared cache có quy tắc riêng

Theo **RFC 9111**, shared cache có các hạn chế khi request chứa `Authorization`. Một response của request như vậy chỉ được chia sẻ/tái sử dụng trong những trường hợp mà HTTP caching directives cho phép rõ theo chuẩn.

Đừng hiểu theo hai cực đoan:

- “Có Bearer token nên shared cache chắc chắn luôn an toàn.”
- “Không bao giờ có thể cache bất kỳ response nào có Authorization.”

Chính sách thực phải xét **Cache-Control, freshness, cache key, Vary, trạng thái quyền và nội dung representation**.

### 11.2. Cookie và API key không tự cho shared cache cùng một bảo đảm

Request có `Cookie` hoặc một **custom API key header** không tự động kích hoạt chính xác những quy tắc đặc biệt dành cho header HTTP `Authorization`. Vì vậy proxy/CDN có thể lưu và tái sử dụng response nếu policy/config cho phép, dù nội dung thực tế là riêng tư.

**Không dựa vào việc response có `Set-Cookie` để tin nó tự động không thể cache**. Hãy đặt `Cache-Control` và thiết kế cache key theo yêu cầu bảo mật, đặc biệt ở login/session endpoints và các route trả dữ liệu cá nhân.

### 11.3. Vary không thay thế authorization

`Vary: Accept` hoặc `Vary: Origin` xử lý những chiều khác nhau của representation/chính sách, không tạo một security boundary giữa Alice và Bob.

Nếu một resource được phép cache theo người dùng, cần thiết kế rõ **cách cô lập bản lưu, trạng thái credential/session, invalidation khi quyền thay đổi**. Việc thêm `Vary: Cookie` hoặc `Vary: Authorization` mà không xét mọi quy tắc cache khác chưa đủ để chứng minh an toàn.

### 11.4. 304 không cấp quyền truy cập

Client gửi conditional GET:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v3"

```

Nếu token đã bị thu hồi hoặc principal không còn được xem order, không dùng ETag khớp để trả `304 Not Modified` rồi cho client lấy lại dữ liệu cache trái phép. **Revalidation vẫn phải tuân thủ authentication, authorization và cache rules**.

### 11.5. Content negotiation và body lỗi

`Accept: application/json`, `Accept-Language: vi` hoặc `Accept-Encoding: gzip` có thể ảnh hưởng representation, nhưng **không thay đổi principal hay cấp quyền**.

Một lỗi `401`/`403` có thể dùng `Content-Type: application/problem+json`, HTML do gateway tạo hoặc body rỗng. Khi xử lý, cần đọc **status, headers và Content-Type thực nhận**, không tin request `Accept` đảm bảo server trả JSON.

### 11.6. Lỗi truyền tải khác lỗi credentials

| Tín hiệu | Cách diễn giải |
|---|---|
| Response đầy đủ `401` | Authentication challenge hoặc credential không hợp lệ theo contract |
| Response đầy đủ `403` | Từ chối request theo policy, có thể do API/WAF/gateway |
| `429` với `Retry-After` | Giới hạn tần suất, không tự quy thành key/token sai |
| `502`/`503`/`504` | Lỗi origin/upstream/hạ tầng, không tự chứng minh thiếu quyền |
| TLS certificate failure trước headers | Chưa có HTTP status đáng tin |
| Timeout sau POST | Server **có thể đã thực hiện thao tác**, cần idempotency hoặc tra trạng thái |
| Body bị cắt sau khi nhận `200` | Status đã đến nhưng representation có thể chưa hoàn tất |

Không tự thử lại thao tác ghi với credential khác chỉ vì timeout; idempotency là vấn đề **tách biệt** với lựa chọn API key/cookie/Bearer.

## 12. Java 11+: ba cách gọi bằng HttpClient

Ví dụ dưới đây dùng `java.net.http.HttpClient` của Java 11+ để minh họa **API key header, Bearer token và session cookie qua CookieManager**. Tất cả URI đều là domain giả định; code không tạo key/token/session thực. Các biến môi trường đại diện cho **credential thử nghiệm** được cấp theo contract.

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CompareHttpCredentialTransport {
    private static final URI API =
            URI.create("https://api.example.test/v1/orders/812");

    public static void main(String[] args) {
        HttpClient apiClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        String apiKey = System.getenv("API_KEY");
        if (apiKey != null && !apiKey.isBlank()) {
            HttpRequest keyRequest = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("X-API-Key", apiKey) // Chỉ khi API yêu cầu header này.
                    .header("Accept", "application/json")
                    .GET().build();
            sendAndReport(apiClient, keyRequest, "API key");
        }

        String token = System.getenv("ACCESS_TOKEN");
        if (token != null && !token.isBlank()) {
            HttpRequest tokenRequest = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("Authorization", "Bearer " + token)
                    .header("Accept", "application/json")
                    .GET().build();
            sendAndReport(apiClient, tokenRequest, "Bearer");
        }

        // Client dùng cookie jar riêng. Giả định ứng dụng có /login
        // sử dụng application/x-www-form-urlencoded qua HTTPS.
        CookieManager cookieJar =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        HttpClient sessionClient = HttpClient.newBuilder()
                .cookieHandler(cookieJar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        String user = System.getenv("TEST_USER");
        String password = System.getenv("TEST_PASSWORD");
        if (user != null && password != null) {
            String form =
                    "username=" + URLEncoder.encode(
                            user, StandardCharsets.UTF_8)
                    + "&password=" + URLEncoder.encode(
                            password, StandardCharsets.UTF_8);

            HttpRequest login = HttpRequest.newBuilder()
                    .uri(URI.create("https://app.example.test/login"))
                    .timeout(Duration.ofSeconds(10))
                    .header("Content-Type",
                            "application/x-www-form-urlencoded")
                    .POST(HttpRequest.BodyPublishers.ofString(form))
                    .build();

            try {
                HttpResponse<Void> loginResult = sessionClient.send(
                        login, HttpResponse.BodyHandlers.discarding());
                System.out.println("Session login HTTP: "
                        + loginResult.statusCode());

                if (loginResult.statusCode() >= 200
                        && loginResult.statusCode() < 300) {
                    // CookieManager sẽ gửi các cookies phù hợp đã nhận
                    // qua Set-Cookie trên response login.
                    HttpRequest account = HttpRequest.newBuilder()
                            .uri(URI.create(
                                    "https://app.example.test/v1/account"))
                            .timeout(Duration.ofSeconds(10))
                            .GET().build();
                    sendAndReport(sessionClient, account, "Session cookie");
                }
            } catch (IOException e) {
                System.err.println("Lỗi mạng đăng nhập: "
                        + e.getClass().getSimpleName());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void sendAndReport(
            HttpClient client, HttpRequest request, String label) {
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println(label + ": HTTP " + status);

            if (status == 401) {
                System.out.println("Cần credential hợp lệ theo contract.");
                // Với HTTP auth, xem WWW-Authenticate nếu có.
            } else if (status == 403) {
                System.out.println("Bị từ chối theo quyền/policy.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Kiểm tra Location/redirect trước.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success; xem nghiệp vụ nếu cần.");
            }
        } catch (IOException e) {
            System.err.println(label + ": network/I/O error "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
```

### 12.1. Giới hạn của ví dụ

1. **API key:** `X-API-Key` chỉ hợp lệ nếu contract yêu cầu; không phải một header được chuẩn hóa cho mọi API.
2. **Bearer:** token có sẵn trong môi trường; đoạn code không phát token, không xác minh signature, không refresh và không tự suy ra user.
3. **Cookie:** `CookieManager` giúp Java HTTP client giữ/sử dụng cookie từ `Set-Cookie`. Điều này **không tái hiện đầy đủ browser security policy** như SameSite, preflight hay CSRF; ví dụ login endpoint là giả định.
4. **Cookie scope:** chỉ reuse sessionClient cho origin được tin; không gộp tất cả sessions của nhiều người dùng vào một cookie jar.
5. **TLS:** các URL dùng HTTPS, không cấu hình trust-all certificate. Production phải kiểm soát certificate/hostname.
6. **Response body:** `BodyHandlers.discarding()` tiêu thụ rồi bỏ nội dung, thích hợp với response hữu hạn khi chỉ cần status. Với streaming/large bodies cần body handler và quản lý tài nguyên phù hợp.
7. **Credentials:** không in `apiKey`, `token`, `password`, `Cookie` hoặc `Set-Cookie`. Environment variables chỉ minh họa; trong production cân nhắc secret management và giới hạn log/heap dump.
8. **Retry:** ví dụ không auto retry hoặc auto redirect; một `403` không nên khiến client thử credential quyền cao hơn hoặc lặp request vô hạn.

### 12.2. Java HttpClient không ném lỗi chỉ vì HTTP 403

Khi server trả `401`/`403`/`404`, `client.send()` thường trả `HttpResponse` chứa `statusCode()`, **không tự ném IOException chỉ vì mã 4xx**. Ngược lại, DNS/TLS/connect timeout có thể ném `IOException` mà không có response status.

Điều này giúp phân biệt rõ **status HTTP** và **transport exception**. Khi sử dụng body handler trả `InputStream`, cần đọc hết hoặc đóng stream trước khi bỏ request; đừng để các nhánh lỗi liên tục làm cạn connection pool.

## 13. JavaScript: so sánh ba cách truyền trong frontend

Các hàm dưới đây minh họa cách đặt credentials trong request, **không đề xuất hard-code key hoặc token thật vào mã frontend**.

### 13.1. Public API key dành cho quota/project

```javascript
async function readPublicUsage(projectKey) {
  const response = await fetch(
    "https://api.example.test/v1/public-usage",
    {
      headers: { "X-API-Key": projectKey },
      redirect: "error"
    }
  );
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}
```

**Chỉ dùng với key được API chủ động thiết kế cho public/browser client.** Một key bí mật dùng cấp quyền admin hoặc truy cập dữ liệu riêng không được nhúng vào JavaScript tải về trình duyệt.

### 13.2. Bearer access token theo flow hợp lệ

```javascript
async function readPrivateOrder(orderId, accessToken) {
  const response = await fetch(
    "https://api.example.test/v1/orders/"
      + encodeURIComponent(orderId),
    {
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json, application/problem+json"
      },
      redirect: "error"
    }
  );
  if (response.status === 401) {
    throw new Error("Access token thiếu hoặc không hợp lệ");
  }
  if (response.status === 403) {
    throw new Error("Không có quyền với order này");
  }
  if (response.status === 404) {
    throw new Error("Không tìm thấy/không thể truy cập order");
  }
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}
```

Token đã được cấp bởi một luồng được phép với đúng audience/scope; mã không xử lý cấp token hay lưu trữ an toàn. Không dựa trên việc token xuất hiện trong frontend để tin nó là credential bí mật **chống XSS**.

### 13.3. Session cookie do browser quản lý

```javascript
async function readOwnProfile() {
  const response = await fetch(
    "https://app.example.test/v1/account",
    {
      credentials: "include",
      headers: { "Accept": "application/json" },
      redirect: "error"
    }
  );
  if (response.status === 401) {
    throw new Error("Phiên không còn hợp lệ");
  }
  if (response.status === 403) {
    throw new Error("Không có quyền xem hồ sơ này");
  }
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}
```

Không có header `Cookie` do JavaScript tự đặt. Browser chọn cookies theo policy. Vì URI này có thể cross-origin so với trang đang chạy, cần **CORS và credentials mode phù hợp**.

### 13.4. Vì sao fetch có thể reject dù server đã trả 403?

`fetch()` thông thường **resolve với một Response** cho HTTP 401/403/500, sau đó code đọc `response.status`. Nhưng với lỗi TLS/network, redirect bị chặn hoặc CORS không cho script đọc response, Promise có thể **reject trước khi script có HTTP status**.

Khi debug, không hiển thị mọi lỗi `TypeError: Failed to fetch` như “Sai mật khẩu”. Phân loại CORS, network, request aborted, timeout và HTTP status qua telemetry thích hợp.

## 14. Thực hành cURL: API key, Bearer, cookie jar

Cú pháp dưới đây là ví dụ dành cho **shell Unix** và server giả định. Không chạy với credential thật trong terminal chia sẻ; không kiểm tra bằng cách sửa tài nguyên production.

```bash
# A. API key theo custom header của một API có contract tương ứng.
curl --http1.1 -i \
  -H "X-API-Key: $API_KEY" \
  https://api.example.test/v1/usage

# B. Bearer token dành cho API.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# C. Session cookie từ một cookie jar thử nghiệm an toàn
#    đã được tạo bởi luồng đăng nhập được phép.
curl --http1.1 -i \
  --cookie cookie-jar.txt \
  https://app.example.test/v1/account

# D. Không credentials: quan sát challenge/status.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# E. Chỉ in HTTP status; bỏ body trên shell Unix.
curl --http1.1 -sS -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

**Lưu ý bảo mật về cookie jar:** `cookie-jar.txt` chỉ là tên file minh họa đã có từ bước login thử nghiệm, không phải tập tin được tạo sẵn trong module. Nó có thể chứa session IDs tái sử dụng được, nên cần **giới hạn quyền truy cập và xóa/thu hồi sau bài tập**; không commit vào git hoặc gửi kèm ticket.

Một số thao tác cURL khác:

- `--cookie-jar <file>` có thể lưu cookies từ `Set-Cookie` khi API login đã được thực hiện; file lưu đó là dữ liệu nhạy cảm.
- `-i` in response headers/body; dữ liệu cá nhân có thể xuất hiện.
- `-I` gửi **HEAD**, không phải GET thông thường.
- `-v` và trace có thể làm lộ Authorization, API key, cookie và query string trong logs.
- `-L` tự follow redirects; phải hiểu chính sách chuyển credential/host trước khi sử dụng với secret.
- `-k`/`--insecure` bỏ kiểm tra TLS, không dùng để “sửa” lỗi certificate trên production.
- Environment variables được shell expand vào command line của process, đôi khi lộ trong process inspection/debug; dùng phương thức cấp secret phù hợp với threat model.

Trên Windows PowerShell, cú pháp biến môi trường khác (ví dụ `$env:ACCESS_TOKEN`) và `/dev/null` có thể cần đổi thành `NUL`. Đừng đem nguyên lệnh Unix rồi bỏ qua cảnh báo khi shell khác báo lỗi.

### 14.1. Bảng đọc kết quả nhanh

| Khi thử | Có thể thấy | Cần kiểm tra |
|---|---|---|
| Không API key | 401/403 theo contract | Header đúng tên? API key scheme? |
| API key bị thu hồi | 401/403 | Key state, project, environment, quota |
| Cookie session hết hạn | 401 hoặc redirect login | Session store, cookie scope, logout |
| Bearer token hết hạn | 401 `invalid_token` | Issuer, audience, exp/revocation |
| Bearer hợp lệ thiếu scope | 403 `insufficient_scope` | Permission của action |
| Credential hợp lệ nhưng object ngoài tenant | 403/404 | Ownership, tenant policy |
| Browser lỗi CORS | Có thể không đọc được status | Preflight, allow-origin/credentials |
| TLS handshake thất bại | Không có HTTP status | Certificate/hostname/trust |

Không phán đoán chỉ từ response body; theo dõi **status thực, media type, challenge và tầng đã tạo response**.

## 15. Thiết kế kiểm thử so sánh cả ba phương thức

Một hệ thống kết hợp API key, cookie và Bearer cần **kiểm thử cả con đường thành công và bị từ chối**. Chỉ test “có credential thì 200” sẽ bỏ sót nhiều lỗi phân quyền.

| Ca kiểm thử | Điều cần xác minh |
|---|---|
| Không có credential trên protected resource | HTTP status/challenge đúng contract |
| API key sai, key của môi trường khác, key bị thu hồi | Không cho phép; không leak key trong logs |
| API key có quota nhưng thiếu quyền dữ liệu | Key hợp lệ không tự đọc/sửa mọi object |
| Frontend lộ key trong JavaScript bundle | Key không được dùng như một secret cấp quyền nhạy cảm |
| Cookie session chưa đăng nhập/hết hạn | Không còn principal hợp lệ; redirect/401 đúng contract |
| Session ID bị thay đổi trước login | Có rotation ID/chống session fixation |
| Logout từ một thiết bị | Server invalidate đúng session, browser xóa cookie đúng scope |
| Cookie thiếu Secure/HttpOnly/SameSite theo policy | Cấu hình bị test/linter phát hiện |
| POST có cookie nhưng thiếu CSRF proof | Bị từ chối theo chính sách, không gây side effect |
| CORS preflight có Authorization hoặc X-API-Key | Preflight phù hợp và **request thật vẫn AuthN/AuthZ** |
| Bearer hết hạn hoặc sai audience | 401 + challenge phù hợp; không chấp nhận token sai mục đích |
| Bearer đủ scope nhưng khác tenant/owner | 403/404, không rò representation |
| Refresh token gửi tới resource API | Bị từ chối; chỉ token đúng purpose được dùng |
| Cùng request có cookie và Bearer khác principal | Không tự chọn principal có quyền cao hơn; xử lý theo contract |
| Redirect sang HTTPS origin khác | Không forward credentials ngoài phạm vi cho phép |
| Shared cache phục vụ dữ liệu riêng | Không trộn response giữa users/tenants |
| Gateway chèn hoặc client giả mạo identity header | Origin không tin dữ liệu chưa qua trust boundary |
| Response 401/403 từ WAF khác body API | Client đọc status/Content-Type thực nhận |
| TLS failure hoặc timeout | Không tạo status giả; retry theo idempotency |
| HEAD/204/304 | Không parse body không tồn tại; không bỏ qua quyền |

### 15.1. Test ma trận principal × action × object

Ví dụ:

```text
Principals:
  alice: customer của shop-a
  bob: customer của shop-b
  service-reporting: service account được cấp read-only

Actions:
  GET /v1/orders/{id}
  PATCH /v1/orders/{id}
  DELETE /v1/orders/{id}

Objects:
  order-812: owner=alice, tenant=shop-a, state=DRAFT
  order-913: owner=bob, tenant=shop-b, state=SHIPPED

Expected:
  Alice GET order-812     -> allow nếu policy phù hợp
  Alice GET order-913     -> deny/masked 404
  Reporting PATCH any    -> deny
  Bob PATCH order-913    -> deny nếu state policy không cho sửa
```

Chạy cùng ma trận với **API key/service credential**, **session cookie** và **Bearer token** khi những cơ chế đó thực sự được API hỗ trợ. Mục tiêu là chứng minh **credential không bypass object-level authorization**.

### 15.2. Test không gây side effect ngoài quyền

Nếu một `POST`/`PATCH` bị 403, kiểm thử không chỉ xem status:

1. Database chưa bị thay đổi trái phép.
2. Không có event, email, webhook hoặc payment phát sinh ngoài quyền.
3. Không trả field nhạy cảm trong response body.
4. Logs không chứa nguyên key, cookie, token hoặc password.
5. Các route khác truy cập cùng operation vẫn bị kiểm soát.
6. Lỗi policy engine không tự động biến `DENY` thành `ALLOW`.

**Một response 403 sau khi đã thực hiện side effect** vẫn là lỗ hổng: status không thu hồi được hành động đã xảy ra.

## 16. Bài tập tình huống

### A — Key public nằm trong frontend

```javascript
const API_KEY = "PUBLIC_PROJECT_KEY_EXAMPLE";
fetch("https://api.example.test/v1/orders/812", {
  headers: { "X-API-Key": API_KEY }
});
```

**Hỏi:** Có thể dùng chuỗi được tải về browser này làm bí mật đảm bảo chỉ Alice truy cập order 812 không?

### B — Cookie mang session còn hiệu lực

```http
GET /v1/orders/913 HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ALICE>

```

Order 913 thuộc Bob. **Hỏi:** Cookie hợp lệ có cho phép trả 200 và dữ liệu Bob không?

### C — Token đủ scope nhưng sai audience

```text
Token có signature hợp lệ và chưa hết hạn.
scope = orders:read
aud   = payments-api
Request: GET /v1/orders/812 tại orders-api
```

**Hỏi:** Resource server có nên chấp nhận token không?

### D — Token hợp lệ, thiếu scope ghi

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Hỏi:** Nên retry cùng token vô hạn hay xin quyền qua luồng được phép?

### E — Cookie bị gửi tự động

```http
POST /v1/profile/change-email HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>
Content-Type: application/x-www-form-urlencoded

email=attacker%40example.test
```

**Hỏi:** `HttpOnly` có tự ngăn CSRF không? Server cần bảo vệ gì?

### F — Custom API key và Bearer khác nhau

```http
X-API-Key: <APP_KEY>
Authorization: Bearer <USER_ACCESS_TOKEN>
```

**Hỏi:** Khi nào có thể dùng cả hai trong một request? Có phải hai trường này tự động cùng đại diện cho một user không?

### G — Trình duyệt báo lỗi CORS

```text
Frontend gửi Authorization tới một origin khác.
OPTIONS preflight bị gateway trả 401 vì thiếu token.
GET thực không được gửi.
```

**Hỏi:** Có phải resource server đã xác thực GET thất bại không? Nên kiểm tra gì?

### H — Cookie đã bị xóa khi logout

```text
Browser xóa cookie session theo Set-Cookie Max-Age=0.
Server không xóa session tương ứng.
Kẻ tấn công đã sao chép session ID trước logout.
```

**Hỏi:** Kẻ tấn công có thể vẫn truy cập không? Cần hành động gì ở server?

### I — API key trong URL qua HTTPS

```http
GET /v1/usage?api_key=<SECRET_KEY> HTTP/1.1
Host: api.example.test

```

**Hỏi:** HTTPS có đủ để URL này không bao giờ lộ key không?

### J — Gateway đã xác minh API key

```text
Gateway thấy API key của project shop-a hợp lệ.
Origin nhận GET /orders/913, order thuộc shop-b.
Origin bỏ qua kiểm tra tenant và trả 200.
```

**Hỏi:** Lỗi ở đâu? Key hợp lệ có thay thế authorization của order không?

### K — Session cookie và JWT trong cookie

```text
Ứng dụng lưu JWT được ký dưới tên Cookie: session=...
Browser tự gửi cookie này khi request phù hợp.
```

**Hỏi:** Có thể khẳng định không còn nguy cơ CSRF chỉ vì giá trị cookie là JWT không?

### L — Refresh token bị dùng nhầm

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

**Hỏi:** Vì sao resource server không nên nhận token này thay access token?

### M — Redirect sang origin khác

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Hỏi:** Client có được gửi lại API key/Bearer token dùng cho `api.example.test` đến origin mới không?

### N — Cache phục vụ nhầm người

```text
Alice GET /v1/account bằng cookie phiên -> 200 JSON của Alice.
Một CDN cache theo URL, không tách principal.
Bob GET /v1/account -> nhận JSON của Alice.
```

**Hỏi:** Lỗi thuộc authentication, cache hay authorization? Có thể sửa chỉ bằng thêm `Vary: Accept` không?

### O — TLS timeout khi POST thanh toán

```text
Client POST /v1/payments với Bearer token hợp lệ.
Client mất kết nối sau khi gửi request, chưa nhận HTTP headers.
```

**Hỏi:** Có thể coi đây là 401 và xin token mới rồi POST lại ngay không?

### P — Multiple Set-Cookie

```http
Set-Cookie: __Host-session=<SID>; Secure; HttpOnly; SameSite=Lax; Path=/
Set-Cookie: locale=vi; Secure; SameSite=Lax; Path=/
```

**Hỏi:** Request `Cookie` sau đó có gửi lại chữ `Secure; HttpOnly; SameSite=Lax` như những cặp cookie thông thường không?

### Đáp án và giải thích

1. **A:** Không. Key trong frontend có thể được quan sát, chỉ nên dùng như project/public identifier khi API cho phép; server phải xác thực và phân quyền người dùng riêng.
2. **B:** Không. Session xác định Alice nhưng object của Bob thuộc tenant khác; kiểm tra owner/tenant và trả 403/masked 404 theo policy.
3. **C:** Không. Audience sai nghĩa là token không được cấp cho orders-api, dù signature/expiry đúng.
4. **D:** `403 insufficient_scope` nói quyền token không đủ; retry cùng token không tạo quyền mới. Phải tuân thủ luồng cấp quyền/consent hợp lệ.
5. **E:** Không. HttpOnly ngăn đọc cookie trực tiếp từ JS, không ngăn browser gửi cookie. Cần CSRF token/Origin check/SameSite và authorization phù hợp.
6. **F:** Có thể dùng đồng thời **nếu contract chủ động yêu cầu** API key xác định project và Bearer token xác định principal/quyền. Không tự suy hai credential có cùng chủ thể.
7. **G:** GET thực có thể chưa được gửi. Kiểm tra gateway xử lý preflight và CORS policy; preflight không thay thế authentication của GET.
8. **H:** Có thể, nếu session vẫn còn hợp lệ tại server. Cần invalidate phiên phía server, đồng thời xóa cookie đúng scope.
9. **I:** Không. HTTPS bảo vệ đường truyền nhưng URL có thể lưu vào access logs, analytics, history và bản sao.
10. **J:** Object-level authorization/tenant check bị bỏ qua ở origin. API key đúng không cho phép xem dữ liệu shop-b.
11. **K:** Không. Nếu browser tự gửi JWT trong cookie, mô hình CSRF còn liên quan đến cách request được gửi. JWT cần verify và áp dụng CSRF controls nếu phù hợp.
12. **L:** Refresh token dành cho authorization server, không phải resource API. API phải kiểm tra token purpose/audience.
13. **M:** Không tự động. Kiểm tra host, scheme, port, audience, cookie scope và redirect policy để tránh lộ credential.
14. **N:** Lỗi nghiêm trọng ở shared caching/policy phân tách responses. `Vary: Accept` không phân tách theo principal; cần cache controls và key/isolation phù hợp.
15. **O:** Không biết chắc server đã thực hiện payment chưa. Không có HTTP status; cần idempotency key hoặc tra trạng thái trước khi retry.
16. **P:** Không. Browser gửi `Cookie: __Host-session=<SID>; locale=vi` khi đủ điều kiện; các attributes chỉ ảnh hưởng lưu/gửi ở user agent.

## 17. Checklist chọn và vận hành cách truyền credentials

1. **Chọn đúng phạm vi nhận diện:** user, browser session, service account hay project.
2. **Đọc đúng contract:** API key header tùy hệ thống; Bearer theo `Authorization`; cookie theo `Set-Cookie`/`Cookie`.
3. **Đừng đưa credentials vào URL:** key, token và session ID đều là secret có thể bị ghi log.
4. **Dùng TLS được xác minh:** không tắt certificate/hostname checks, bảo vệ mọi chặng tin cậy.
5. **Bảo vệ key:** secret manager, rotation, revocation, quyền tối thiểu, quota và audit.
6. **Bảo vệ session:** ID khó đoán, timeout, ID rotation, logout/invalidation và cookie attributes.
7. **Hiểu Secure/HttpOnly/SameSite:** mỗi thuộc tính giải quyết một phần nguy cơ, không thay thế AuthZ.
8. **Chống CSRF cho cookie-based writes:** Origin/CSRF token/SameSite và safe methods phù hợp.
9. **Chống XSS và rò token:** không coi frontend key/token storage là nơi bí mật tuyệt đối.
10. **Xác minh Bearer đầy đủ:** issuer, audience, expiry, signature/introspection, token purpose và revocation theo profile.
11. **Phân quyền theo tài nguyên:** scope/role + owner/tenant/state/field, không chỉ kiểm tra credential hợp lệ.
12. **Không nhầm OAuth ID token, access token và refresh token:** mục đích/bên nhận khác nhau.
13. **CORS không phải authentication:** preflight chỉ là cross-origin policy, không cấp quyền trên object.
14. **Chọn status hợp lý:** 401/challenge, 403, masked 404, 407 proxy, 429 quota, 5xx upstream.
15. **Phân biệt cookie và Authorization:** header Cookie tự gửi trong browser có chính sách khác token do JS đặt.
16. **Chú ý hỗn hợp credentials:** API key + Bearer hoặc cookie + token cần precedence/trust policy rõ.
17. **Kiểm soát proxy/gateway:** strip identity headers tự khai, bảo vệ metadata nội bộ và tránh log secrets.
18. **Kiểm soát cache:** response riêng không bị trộn giữa principals; không dựa chỉ vào `Vary`.
19. **Kiểm soát redirect:** không forward key/token sang origin ngoài danh sách được phép.
20. **Phân biệt HTTP status và lỗi transport:** TLS/DNS/timeout có thể xảy ra trước bất kỳ response nào.
21. **Bảo đảm side effects không xảy ra sau deny:** test POST/PATCH/DELETE từ các principal không đủ quyền.
22. **Dọn response streams:** 401/403 có body; đọc/đóng/hủy đúng cách để bảo vệ connection pool.
23. **Đo được nhưng không lộ secret:** dùng request ID, client ID an toàn, policy decision, audit logs đã redact.
24. **Kiểm thử vòng đời:** key rotation, session logout, token expiry, revoke và permission change.

**Kết luận:** **API key**, **session cookie** và **Bearer access token** đều có thể truyền thông tin truy cập qua HTTP nhưng **không thay thế nhau**. API key thường gắn với ứng dụng/project và contract riêng; cookie mang trạng thái phiên theo quy tắc browser và cần quản lý CSRF/session; Bearer token trình bày quyền truy cập đã cấp qua `Authorization`, cần kiểm tra issuer/audience/scope/vòng đời và bảo vệ khỏi replay. Dù chọn cách nào, server vẫn phải **xác minh đúng credential, xác định principal đáng tin, kiểm tra quyền trên action/object/tenant**, chọn status đúng và bảo vệ secret qua TLS, logs, gateway, cache và redirect.
