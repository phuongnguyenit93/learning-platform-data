# OAuth 2.0, OpenID Connect và JWT: nhận diện vai trò khác nhau

Một ứng dụng hiển thị nút **“Đăng nhập”**, nhận một chuỗi có ba phần ngăn cách bởi dấu chấm, rồi gửi chuỗi đó trong header `Authorization: Bearer ...` khi gọi API. Nhiều người vội kết luận: “Đây là đăng nhập bằng JWT/OAuth”. Kết luận ấy nhập nhằng ba khái niệm **không cùng một tầng**.

**OAuth 2.0**, **OpenID Connect (OIDC)** và **JSON Web Token (JWT)** giải quyết ba câu hỏi khác nhau:

| Câu hỏi | Khái niệm liên quan nhất | Vai trò cốt lõi |
|---|---|---|
| **Một ứng dụng được phép gọi tài nguyên nào, bằng quy trình cấp quyền nào?** | **OAuth 2.0** | Framework ủy quyền và cấp/sử dụng access token |
| **Ứng dụng có thể biết người dùng đã được xác thực là ai theo một giao thức liên thông không?** | **OpenID Connect** | Lớp xác thực danh tính xây trên OAuth 2.0, sử dụng ID token và các thành phần OIDC |
| **Các claims trong một token được biểu diễn theo định dạng nào?** | **JWT** | Định dạng dữ liệu token/claims; có thể được ký hoặc mã hóa theo các profile phù hợp |

Ví dụ HTTP:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Trong request này, HTTP chỉ cho ta biết client **trình bày Bearer credential**. Ta **chưa thể kết luận** token đó có phải JWT hay không, có được cấp qua OAuth 2.0 hay không, có đại diện cho người dùng hay ứng dụng, và có quyền xem order 812 hay không.

Bài **“OAuth 2.0, OpenID Connect và JWT: nhận diện vai trò khác nhau”** thuộc chương **Xác thực và phân quyền** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo mục tiêu module, bài đi qua **URL, method, headers, body, status, phiên bản HTTP và kết nối**, rồi dùng ví dụ để hiểu **redirect, cache, content negotiation, gateway, proxy và lỗi truyền tải** trong các luồng ủy quyền và xác thực.

Các hostname `example.test`, token, mã, secret, khóa, ID và thông tin người dùng bên dưới **chỉ để minh họa**. Không có thông tin đăng nhập hoặc endpoint hoạt động thật.

> **Ý chính:** OAuth 2.0 là **framework/luồng cấp quyền**; OIDC là **giao thức xác thực danh tính trên OAuth 2.0**; JWT là **định dạng token**. Một access token có thể là JWT hoặc opaque. Một OIDC ID token là JWT dành cho client; **không tự dùng ID token làm access token gọi API**.

## 1. Sơ đồ tư duy: ba khái niệm giao nhau nhưng không đồng nhất

```mermaid
flowchart TD
    A["Ứng dụng cần nhận diện user hoặc gọi API"] --> B{"Mục tiêu là gì?"}
    B -- "Ủy quyền truy cập tài nguyên" --> C["OAuth 2.0"]
    B -- "Xác thực danh tính người dùng cho client" --> D["OpenID Connect (OIDC)"]
    D --> C
    C --> E["Có thể cấp access token"]
    D --> F["Cấp ID token cho OIDC client"]
    E --> G{"Định dạng access token?"}
    G -- "Opaque" --> H["Token không tự mô tả cho client"]
    G -- "JWT theo profile" --> I["JWT access token"]
    F --> J["JWT ID token"]
    I --> K["Resource server xác minh + phân quyền"]
    H --> K
    J --> L["OIDC client xác minh danh tính"]
```

**Chú ý mũi tên:** OIDC dùng nền tảng OAuth 2.0 nhưng thêm chức năng danh tính. JWT có thể xuất hiện trong **cả access token và ID token**, song **định dạng giống nhau không khiến mục đích sử dụng giống nhau**.

### 1.1. Những câu nói đúng và sai

| Phát biểu | Đánh giá | Vì sao? |
|---|---|---|
| “OAuth 2.0 là giao thức đăng nhập để lấy username.” | **Thiếu chính xác** | OAuth 2.0 chủ yếu giải quyết ủy quyền, không chuẩn hóa kết quả nhận diện end user cho client |
| “OIDC bổ sung xác thực danh tính trên OAuth 2.0.” | **Đúng** | OIDC định nghĩa ID token, claims, discovery và các quy tắc xác minh liên quan |
| “Mọi access token OAuth đều là JWT.” | **Sai** | Có thể là opaque token, JWT hoặc định dạng theo contract khác |
| “JWT luôn chứng minh người dùng đã đăng nhập.” | **Sai** | JWT là định dạng; payload có thể là access token/service token hay loại assertion khác |
| “ID token có thể là JWT nhưng không thay thế access token API.” | **Đúng** | Token purpose và audience khác nhau |
| “Giải mã payload JWT là đã xác minh token.” | **Sai** | Base64URL decode không xác minh chữ ký/issuer/audience/time |
| “Bearer token hợp lệ là có quyền mọi tài nguyên.” | **Sai** | Resource server vẫn kiểm tra scope, owner, tenant và policy |

### 1.2. Từ authentication tới authorization

Hai bước có thể liên quan nhưng cần tách:

```text
OIDC authentication:
  Client xác minh ID token từ issuer đáng tin
  => biết chủ thể được xác thực theo OIDC

OAuth 2.0 authorization:
  Client có access token dành cho Orders API
  => có thể yêu cầu Orders API truy cập trong phạm vi token

Resource authorization:
  API xác minh access token và policy
  => quyết định GET/PATCH trên order 812 có được phép không
```

ID token có thể xác nhận chủ thể đăng nhập với **client**, nhưng nó không tự giải quyết **quyền của chủ thể trên mỗi đơn hàng**.

## 2. OAuth 2.0: framework ủy quyền, không phải tên một token

**OAuth 2.0** được mô tả nền tảng trong RFC 6749, với các chuẩn và thực hành bảo mật được cập nhật riêng. Nó cho phép một **client** nhận quyền truy cập một **protected resource** theo quy trình đã định, thay vì buộc client phải biết mật khẩu của resource owner.

### 2.1. Các vai trò logic

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| **Resource owner** | Bên có thẩm quyền đối với tài nguyên | Alice sở hữu dữ liệu đơn hàng |
| **Client** | Ứng dụng muốn dùng protected resource | Web app, mobile app, batch job |
| **Authorization server (AS)** | Thực hiện các bước cấp quyền và phát token | `identity.example.test` |
| **Resource server (RS)** | API giữ tài nguyên, nhận và kiểm tra access token | `api.example.test` |

Một sản phẩm có thể đảm nhiệm nhiều vai trò; đây là **vai trò giao thức**, không buộc triển khai thành bốn hệ thống độc lập.

### 2.2. Access token được dùng như thế nào?

Một client được cấp access token có thể gọi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Resource server cần:

1. Parse credential theo scheme mà endpoint hỗ trợ.
2. Xác minh **token hợp lệ** cho API này (issuer, audience, time, signature/introspection và các ràng buộc theo profile).
3. Thiết lập principal/context đáng tin (user hoặc service).
4. Kiểm tra scope/permission dành cho **method và resource**.
5. Kiểm tra owner, tenant, trạng thái object và các ràng buộc bổ sung.
6. Chỉ thực hiện thao tác hoặc gửi representation khi được phép.

**Có Bearer header không tự chứng minh token do OAuth phát hành**. Bearer là một authentication scheme và access token usage được mô tả ở RFC 6750; ý nghĩa token do issuer/resource server contract quy định.

### 2.3. Delegated access: ủy quyền có giới hạn

Ví dụ Alice dùng một ứng dụng kế toán muốn **đọc** báo cáo bán hàng nhưng không được **xóa** đơn:

```text
Client: accounting-app
Resource owner: alice
Access token:
  audience = reports-api
  scope = reports:read

GET /v1/reports/weekly -> có thể được phép
DELETE /v1/reports/weekly -> phải xét quyền, có thể 403
GET /v1/orders/812 ở orders-api khác -> từ chối nếu sai audience
```

Chuỗi `reports:read` hay `orders:write` là **scope names do hệ thống định nghĩa**, không phải danh sách permission bắt buộc trong RFC 6749. Scope giới hạn quyền được cấp; vẫn cần **object-level authorization**.

### 2.4. OAuth không nhất thiết có end user

Luồng **client credentials** cho phép một client được xác thực xin access token cho **quyền của chính client**, khi authorization server và policy cho phép:

```text
Backend reporting-worker
    -- client authentication/grant --> Authorization server
    <-- access token -----------------
    -- Bearer token -----------------> Reporting API
```

Trong trường hợp đó có thể **không có Alice/Bob đang đăng nhập**. Dùng token client credentials rồi suy từ `sub` rằng một end user đã xác thực là nhầm vai trò.

## 3. OIDC: lớp nhận diện danh tính trên OAuth 2.0

**OpenID Connect (OIDC)** là giao thức xác thực danh tính dựa trên OAuth 2.0. Trong OIDC, **OpenID Provider (OP)** thường đảm nhiệm chức năng tương ứng authorization server cùng các endpoint OIDC; **Relying Party (RP)** là client muốn biết danh tính người dùng.

OIDC chuẩn hóa cách client nhận và xác minh thông tin về một **authentication event** và chủ thể, thay vì phải suy đoán danh tính từ một access token dùng để truy cập resource.

### 3.1. Tín hiệu nhận biết yêu cầu OIDC

Một authorization request OIDC thường có **scope `openid`**:

```http
GET /authorize?response_type=code&client_id=web-app&scope=openid%20profile&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&state=<RANDOM_STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test

```

Request được minh họa gọn trên một dòng dài; trong thực tế URI có thể được xây bởi thư viện OAuth/OIDC. Client vẫn phải dùng HTTPS và các giá trị state/PKCE ngẫu nhiên an toàn.

Trong OIDC:

- `openid` làm rõ **yêu cầu OpenID Connect**.
- `profile` có thể yêu cầu một số thông tin profile chuẩn nếu được cấp theo chính sách.
- Các scopes riêng như `orders:read` vẫn có thể được dùng cho resource API.
- Các thuộc tính user được trả thực tế phụ thuộc **scopes, claims request, consent và chính sách issuer**.

Chỉ có từ `profile` hoặc `email` trong scope **không bảo đảm** mọi claim chắc chắn hiện diện trong token.

### 3.2. ID token là trung tâm của OIDC login

Trong authorization code flow OIDC, sau khi client đổi authorization code ở token endpoint, response có thể có cả **access token** và **ID token**:

```json
{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "id_token": "<SIGNED_OR_ENCRYPTED_ID_TOKEN>",
  "scope": "openid profile"
}
```

**ID token** là JWT chứa claims về authentication/chủ thể dành cho **OIDC client**. Client phải **xác minh** ID token theo yêu cầu của OIDC, không chỉ decode rồi tin.

Trong authorization code flow thông thường, ID token được trả ở **token response**. Đừng nhầm với authorization code hay access token. Các OIDC response types khác có quy tắc riêng; bài tập trung vào **Authorization Code Flow** hiện đại.

### 3.3. Các claims quan trọng của ID token

Ví dụ payload **đã giải mã để minh họa** (không phải ID token thực):

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-7f2c",
  "aud": "web-app",
  "exp": 1796092800,
  "iat": 1796089200,
  "auth_time": 1796089180,
  "nonce": "nonce-example",
  "name": "Alice"
}
```

| Claim | Vai trò | Lưu ý kiểm tra |
|---|---|---|
| **`iss`** | Issuer của ID token | Phải khớp issuer đáng tin được client cấu hình |
| **`sub`** | Subject identifier tại issuer | Không mặc nhiên là email hoặc ID toàn cục của mọi hệ thống |
| **`aud`** | Audience; phải chứa client ID của RP | ID token thường dành cho **client**, không phải Orders API |
| **`exp`** | Thời điểm token hết hiệu lực | Từ chối nếu không còn hiệu lực theo quy tắc OIDC |
| **`iat`** | Thời điểm phát hành | Kiểm tra theo yêu cầu và chính sách thời gian |
| **`nonce`** | Liên kết authentication response với yêu cầu trước đó khi được dùng | Kiểm tra khớp giá trị lưu ở client theo yêu cầu flow |
| **`auth_time`** | Thời điểm user xác thực | Quan trọng nếu dùng `max_age` hoặc yêu cầu về độ mới xác thực |
| **`name`** | Claim hồ sơ tùy điều kiện | Có thể vắng; không dùng làm định danh duy nhất |

Các giá trị timestamp chỉ là số minh họa, **không dùng như token thật**. Claim `nonce` không phải luôn bắt buộc cho mọi cấu hình authorization code flow; khi client gửi nonce hoặc flow yêu cầu, phải xác minh đúng.

### 3.4. ID token trả lời được gì?

Sau khi xác minh đầy đủ một ID token hợp lệ, OIDC client có thể biết **issuer đã xác thực subject nào**, với các điều kiện và dữ liệu mà token thực sự cung cấp.

Nhưng ID token **không trả lời**:

- User có được xóa order 812 hay không?
- Bearer access token hiện tại có scope `orders:write` không?
- User có được truy cập dữ liệu ở tenant khác không?
- Một API bất kỳ có nên chấp nhận ID token này làm credential không?

Các câu hỏi trên thuộc **authorization và contract của resource API**, không thuộc việc client đọc `sub` trên ID token.

### 3.5. UserInfo endpoint không thay access token

OIDC có thể cung cấp **UserInfo endpoint** để RP lấy claims được phép theo protocol:

```http
GET /userinfo HTTP/1.1
Host: identity.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_USERINFO>
Accept: application/json

```

RP dùng **access token phù hợp** để gọi endpoint đó. Cần kiểm tra claims được trả, đặc biệt đảm bảo `sub` khớp với subject của ID token theo quy tắc OIDC. **UserInfo không biến access token thành ID token**, và không đồng nghĩa với endpoint Orders API.

### 3.6. Discovery và JWKS: biết tin issuer nào và key nào

Một OIDC provider có thể công bố metadata ở endpoint discovery như:

```text
https://identity.example.test/.well-known/openid-configuration
```

Metadata thường chỉ ra issuer, authorization endpoint, token endpoint, JWKS URI và khả năng hỗ trợ. Client chỉ nên dùng **issuer/provider được tin cậy**, xác minh issuer/metadata đúng cấu hình và key lấy từ nguồn thích hợp.

**Không lấy tùy ý `jku` hoặc URL được token tự đề xuất rồi tải key từ nơi không tin** để chấp nhận chữ ký. Dùng thư viện OIDC được bảo trì và thiết lập trust rõ ràng.

## 4. JWT: định dạng claims, không phải giao thức login

**JSON Web Token (JWT)** được định nghĩa trong RFC 7519. JWT biểu diễn một tập **claims** và có thể được bảo vệ bằng **JSON Web Signature (JWS)** hoặc **JSON Web Encryption (JWE)** theo các cấu hình/profile tương ứng.

Một JWT phổ biến ở dạng **JWS Compact Serialization** có ba phần:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Ví dụ logic:

```json
{
  "header": {"alg": "RS256", "typ": "JWT", "kid": "signing-key-1"},
  "payload": {
    "iss": "https://identity.example.test/",
    "aud": "orders-api",
    "sub": "user-7f2c",
    "scope": "orders:read"
  },
  "signature": "<SIGNATURE_BYTES>"
}
```

Đây là **mô hình minh họa** chứ không phải serialized JWT hợp lệ. Không copy JSON này vào `Authorization` rồi coi là access token.

### 4.1. Ba phần JWS là gì?

1. **Header:** metadata về bảo vệ JWT (ví dụ thuật toán/kid, typ).
2. **Payload:** các claims như issuer, subject, audience, thời hạn, scope theo profile.
3. **Signature:** dữ liệu chữ ký để verifier kiểm tra tính toàn vẹn/tính xác thực của JWS khi dùng khóa và thuật toán hợp lệ.

**Base64URL không mã hóa bí mật.** Ai có JWT JWS compact thường có thể decode header/payload mà không cần khóa. **Chỉ kiểm tra chữ ký mới giúp phân biệt token có bị thay đổi và có được ký bởi nguồn đã tin hay không**.

### 4.2. JWT có thể được mã hóa

Một JWT dùng **JWE Compact Serialization** thường có **năm phần**, không phải ba. Vì vậy phát biểu “mọi JWT luôn có ba phần và payload ai cũng đọc được” là quá rộng.

Dù JWE có khả năng bảo mật nội dung, hệ thống vẫn phải xử lý **issuer, audience, expiration, purpose và các chính sách authorization**. Không tự dùng mã hóa thay cho việc xác minh claims.

### 4.3. JWT không tự có quyền

Ví dụ:

```json
{"sub":"alice","role":"admin","aud":"orders-api"}
```

Mọi người đều có thể **tự viết JSON này**. Nó không có quyền chỉ vì có tên `role`. Resource server chỉ sử dụng claims sau khi đã:

- Kiểm tra token đúng định dạng/profile được hỗ trợ.
- Xác minh bảo vệ mật mã bằng nguồn khóa và thuật toán tin cậy.
- Kiểm tra issuer, audience, thời hạn và token type/purpose.
- Áp dụng policy hiện hành và quyền trên resource cụ thể.

Ngay cả khi `role=admin` được issuer tin cậy xác minh, server vẫn cần hiểu role ấy áp dụng **cho tenant/resource/action nào**, và quyền có còn hiệu lực theo hệ thống hay không.

### 4.4. JWT access token khác JWT ID token

| Tiêu chí | JWT access token | JWT ID token |
|---|---|---|
| Vai trò | Credential để gọi resource API theo profile | Chứng minh thông tin authentication cho OIDC client |
| Audience điển hình | Resource server/API | OAuth/OIDC client ID |
| Nơi sử dụng | `Authorization: Bearer ...` tới API nếu API yêu cầu | RP/client xác minh và tạo session nội bộ khi phù hợp |
| Claim quyền truy cập | Có thể có scope/permissions | Không phải tài liệu cấp quyền API |
| Bên xác minh | Resource server | Relying Party |
| Tác hại khi dùng nhầm | Sai token purpose, audience và có thể token substitution | API chấp nhận nhầm ID token có thể bỏ qua security boundary |

**Đừng gửi ID token tới Orders API dưới dạng Bearer** chỉ vì ID token là JWT và chứa `sub` của người dùng đã đăng nhập.

## 5. Hành trình OAuth 2.0 Authorization Code + PKCE

Để thấy OAuth và OIDC dùng HTTP ra sao, hãy đi qua một **Authorization Code Flow với PKCE** cho ứng dụng web. Đây là một mô hình phổ biến hiện nay và giúp tránh nhầm authorization code, access token và ID token.

**PKCE** (*Proof Key for Code Exchange*, RFC 7636) giúp ràng buộc **authorization code** với client đã khởi tạo yêu cầu thông qua một verifier bí mật tạm thời. PKCE có lợi với public clients và được khuyến nghị rộng rãi cho authorization code flows; confidential clients cũng được lợi từ lớp bảo vệ này. Với OAuth 2.0 truyền thống, confidential client còn có thể phải xác thực tại token endpoint theo chính sách issuer.

### 5.1. Sơ đồ các lượt HTTP

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Client / Web app
    participant AS as Authorization Server / OIDC OP
    participant RS as Orders API
    B->>C: GET /login
    Note over C: Tạo state, code_verifier, code_challenge S256
    C-->>B: 302 Location: AS /authorize?response_type=code...
    B->>AS: GET /authorize (state, PKCE challenge, openid scope)
    Note over AS: Xác thực user + consent/policy nếu cần
    AS-->>B: 302 Location: client /callback?code=...&state=...
    B->>C: GET /callback?code=...&state=...
    Note over C: Kiểm tra state và session đã khởi tạo
    C->>AS: POST /token + code + code_verifier
    Note over AS: Xác minh code, redirect, client, PKCE
    AS-->>C: 200 JSON access_token (+ id_token với OIDC)
    Note over C: Xác minh ID token cho chính client khi dùng OIDC
    C->>RS: GET /v1/orders/812 + Authorization: Bearer access_token
    Note over RS: Xác minh access token + object policy
    RS-->>C: 200 hoặc 401/403/404
    C-->>B: Response/session theo thiết kế ứng dụng
```

Các bước này có **nhiều HTTP requests độc lập**. Không có chuyện browser nhận HTTP 302 rồi “tự biến” authorization code thành access token; client phải thực hiện **token exchange** đúng protocol.

### 5.2. Bước A — Client tạo state và PKCE

Client tạo:

- **`state`:** giá trị khó đoán, gắn với giao dịch authorization/phiên của client để kiểm tra callback và ngăn một số tấn công CSRF/response injection.
- **`code_verifier`:** chuỗi ngẫu nhiên khó đoán do client giữ riêng cho transaction.
- **`code_challenge`:** giá trị được tính từ code_verifier theo `S256`, về khái niệm `BASE64URL(SHA256(ASCII(code_verifier)))`, không có padding.
- **`redirect_uri`:** URI callback đã được đăng ký/cho phép chính xác theo chính sách authorization server.
- **`nonce` (nếu dùng/theo yêu cầu OIDC):** giá trị ràng buộc ID token vào giao dịch để giảm replay, được kiểm tra khi ID token được trả về.

Không nhầm `state` với `code_verifier` hoặc `nonce`. Ba giá trị có **mục tiêu và cách kiểm tra riêng**; một authorization library đáng tin nên quản lý chúng theo transaction.

### 5.3. Bước B — Chuyển browser tới authorization endpoint

Client trả một response redirect:

```http
HTTP/1.1 302 Found
Location: https://identity.example.test/authorize?response_type=code&client_id=web-app&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<RANDOM_STATE>&code_challenge=<PKCE_CHALLENGE>&code_challenge_method=S256
Cache-Control: no-store
Content-Length: 0

```

HTTP `302 Found` ở đây là **điều hướng**, không phải response `401` hay bằng chứng user đã đăng nhập. Browser đi tới authorization endpoint, nơi issuer áp dụng login, consent và policy phù hợp.

Về quyền, `scope=openid profile orders:read` cho biết client đang yêu cầu **OIDC + profile + API scope minh họa**. Authorization server không buộc phải cấp tất cả scopes đã yêu cầu; client phải dùng những gì **thực sự được cấp**.

### 5.4. Bước C — Authorization server trả code tới callback

Sau khi xử lý thành công, authorization server có thể trả:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=<AUTHORIZATION_CODE>&state=<RANDOM_STATE>
Cache-Control: no-store
Content-Length: 0

```

**Authorization code không phải access token** và không nên được gửi cho Orders API. Nó là **giá trị tạm thời, dùng cho token exchange**, thường ngắn hạn và chỉ sử dụng một lần.

Lưu ý bảo mật:

1. Client phải **kiểm tra state** trùng transaction trước khi chấp nhận code.
2. Redirect URI phải được kiểm soát nghiêm; tránh wildcard/open redirect và các đường điều hướng không tin cậy.
3. Không ghi code/state/redirect callback đầy đủ vào logs, analytics, browser telemetry hoặc `Referer` một cách không cần thiết.
4. PKCE bảo vệ chống một số tình huống authorization code bị chặn rồi đem đổi ở token endpoint nếu attacker **không có code_verifier**.
5. Code được cấp cho client/redirect cụ thể, không tái sử dụng tự do qua các client khác.

### 5.5. Bước D — Client đổi code tại token endpoint

Client backend hoặc client có cơ chế tương ứng gửi:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=web-app&code_verifier=<PKCE_CODE_VERIFIER>
```

Trong ví dụ, client định danh bằng `client_id`; **cách xác thực client** (nếu là confidential client) do authorization server contract quy định và **không được tự bỏ** chỉ vì có PKCE.

Đặc biệt:

- `POST /token` gửi form-urlencoded theo protocol, **không tự chuyển thành GET query**.
- `code_verifier` **không xuất hiện trong authorization request trước đó**; nó phải được client giữ an toàn cho transaction.
- `redirect_uri` phải thỏa quy tắc đã dùng khi xin code.
- Browser public client **không thể giấu client secret thật** nếu secret được nhúng vào JavaScript/native binary.
- Việc token exchange thành công yêu cầu authorization server xác minh code, client, redirect, PKCE và các điều kiện khác.

### 5.6. Bước E — Token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid profile orders:read",
  "id_token": "<OIDC_ID_TOKEN>"
}
```

Đây là response **minh họa** trong ngữ cảnh OIDC. Những trường bắt buộc/tùy chọn của response phụ thuộc grant và protocol:

- **Access token** là credential cho protected resource.
- **ID token** (khi OIDC response yêu cầu) là credential xác thực danh tính cho **OIDC client**.
- **Refresh token**, nếu được cấp, dành cho quá trình xin token mới theo chính sách, **không mặc nhiên có trong mọi response**.
- **`token_type`** cho biết cách dùng access token (ví dụ Bearer).
- **`expires_in`** diễn đạt thời gian hiệu lực tính bằng giây theo token response; nó không có nghĩa mọi token đều dài một giờ.
- **`scope`** phản ánh phạm vi được cấp theo contract, có thể khác phạm vi client đề nghị.

Nếu token endpoint trả lỗi HTTP, client phải xử lý theo quy tắc OAuth error response, không mặc định body luôn là Problem Details. `Cache-Control: no-store` giúp tránh token bị cache trái phép; client và server vẫn phải bảo vệ **logs, memory và transport**.

### 5.7. Bước F — Gọi resource API bằng access token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Orders API không cần xem client đã hiển thị trang login ra sao; nó cần **xác minh access token được phát cho chính API**, sau đó kiểm tra chính sách object:

```text
Token:
  issuer  = identity.example.test
  aud     = orders-api
  scope   = orders:read
  subject = alice

Request:
  GET /v1/orders/812

Policy:
  tenant/order owner?
  account/client status?
  permissions/field restrictions?

Response:
  200 nếu được phép, hoặc 401/403/404 phù hợp
```

Nếu một SDK gửi **ID token** thay cho access token, resource server phải từ chối khi token purpose/audience không phù hợp, kể cả chữ ký ID token vẫn hợp lệ.

## 6. Client Credentials: tại sao OAuth không luôn là đăng nhập người dùng?

Một service chạy batch có thể dùng **Client Credentials Grant** để xin access token cho **quyền của chính client**, không qua trang login của người dùng cuối.

### 6.1. Request và response ví dụ

Một confidential client có thể xác thực bằng cơ chế được authorization server hỗ trợ. Ví dụ sử dụng Basic client authentication tại token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.test
Authorization: Basic <BASE64_OF_CLIENT_ID_COLON_CLIENT_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread
```

Authorization server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<SERVICE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

**Không có ID token trong ví dụ này**, vì không có OIDC user login đang diễn ra. Không tự suy ra user thật từ token của `reporting-worker`.

Client authentication qua Basic ở đây mang **client_id/client_secret**, khác mục đích với HTTP Basic của end user login. Vẫn phải dùng TLS và giữ client secret an toàn.

### 6.2. Quyền của service account vẫn bị giới hạn

```text
reporting-worker:
  client identity hợp lệ
  scope=reports:read
  aud=reports-api

GET /v1/reports/weekly    -> có thể 200
DELETE /v1/reports/weekly -> có thể 403
GET /v1/orders/812       -> sai audience nếu token chỉ cho reports-api
```

**Service identity không tự là admin identity**. Dùng nguyên tắc least privilege, token audience restriction, lifetime hợp lý và kiểm soát đối tượng theo tenant/project.

### 6.3. Không dùng password grant như giải pháp mặc định

Các thiết kế hiện đại thường tránh luồng **Resource Owner Password Credentials** vì nó khiến client biết trực tiếp password và giảm các lợi ích phân tách bảo mật. Tương tự, **Implicit Grant** không phải lựa chọn mặc định cho SPA mới.

Đối với ứng dụng tương tác với user, ưu tiên **Authorization Code + PKCE** theo chuẩn, security BCP và năng lực issuer hiện tại. Không tự nhận “OAuth 2.1 đã là chuẩn cuối cùng” khi thiết kế không dựa vào một tài liệu ổn định; cần kiểm tra profile/security requirements của authorization server thực tế.

## 7. So sánh authorization code, access token, ID token và refresh token

Một lỗi phổ biến là gọi tất cả chúng là “OAuth token”. Trên thực tế chúng có **nguồn phát, đối tượng nhận và vòng đời khác nhau**.

| Giá trị | Xuất hiện khi nào? | Bên nhận/kiểm tra chủ yếu | Có dùng làm Bearer tới resource API không? |
|---|---|---|---|
| **Authorization code** | Authorization endpoint redirect về client sau bước cấp quyền | Token endpoint, kèm PKCE/client/redirect checks | **Không** |
| **Access token** | Token endpoint hoặc grant phù hợp cấp | Resource server/API được chỉ định | **Có**, nếu token type Bearer và đúng API |
| **ID token** | OIDC authentication flow cấp cho client | OIDC relying party/client | **Không dùng thay access token** |
| **Refresh token** | Được cấp có điều kiện theo grant/policy | Authorization server/token endpoint | **Không** |
| **Session cookie** | Web application phát sau login theo thiết kế | Application/session middleware | Không phải OAuth token; browser gửi theo cookie policy |
| **API key** | API platform phát cho project/service | Gateway/API theo contract | Chỉ khi API định nghĩa scheme/cách dùng tương ứng |

### 7.1. Token purpose và audience giúp chống dùng nhầm

Giả sử:

```text
ID token:
  aud = web-app
  iss = identity.example.test
  sub = alice

Access token:
  aud = orders-api
  iss = identity.example.test
  sub = alice
  scope = orders:read
```

Nếu Orders API chỉ kiểm tra cùng issuer và chữ ký, nó có thể **chấp nhận nhầm ID token** dành cho web-app. Đây là một dạng **token substitution/confused deputy**. Vì vậy phải xác minh **audience + token type/purpose + các claims theo profile**.

### 7.2. Ai được đọc, ai được gửi?

- **Authorization code:** đi về callback của client, không gửi cho resource API, không lưu trong log.
- **Access token:** client gửi cho resource server có đúng audience, không đưa vào link redirect tùy ý.
- **ID token:** OIDC client kiểm tra và chỉ chia sẻ theo những quy tắc protocol/ứng dụng cần thiết, không dùng để gọi API.
- **Refresh token:** client chỉ sử dụng tại token endpoint cho flow được cho phép; bảo vệ nghiêm ngặt vì có thể xin thêm token.

**Định dạng JWT không thay đổi các quy tắc trên**. Một refresh token nếu được serialize như JWT cũng vẫn là refresh token, không trở thành access token.

### 7.3. Lifetime và thu hồi khác nhau

- Authorization code: thường **ngắn hạn, một lần**, bị ràng buộc với transaction.
- Access token: thường có **thời hạn giới hạn**, tùy issuer; có thể bị thu hồi trước khi hết hạn nếu hệ thống hỗ trợ.
- ID token: có `exp` và rules xác minh theo OIDC; không dùng thời hạn ID token để quyết định quyền tại resource API.
- Refresh token: nếu có, có policy rotation, expiry, reuse detection/revocation theo triển khai.
- Session: có thể được thu hồi ngay tại store nếu hệ thống quản lý phiên phù hợp.

**Không thể khẳng định một JWT tự xác minh cục bộ sẽ ngừng hoạt động tức thì sau logout** nếu resource server không có cơ chế revocation, denylist hoặc policy cập nhật. Chọn lifetime/cache/state phù hợp với độ trễ thu hồi chấp nhận được.

## 8. Xác minh JWT: decode được không có nghĩa tin được

Đây là phần quan trọng nhất khi JWT xuất hiện trong OAuth/OIDC. Trên một website bất kỳ, một người có thể dán JWT JWS compact, decode Base64URL payload và thấy tên, email, role, thời hạn. **Các claims ấy chỉ là dữ liệu cho tới khi được verifier kiểm tra đúng protocol và trust model.**

### 8.1. Ba mức cần phân biệt

| Thao tác | Làm được gì? | Chưa chứng minh điều gì? |
|---|---|---|
| **Parse/decode** | Đọc các byte/JSON của header và payload khi không mã hóa | Không chứng minh ai tạo token, có bị sửa hay không |
| **Cryptographic verify/decrypt** | Xác minh chữ ký/JWE protection theo profile và khóa tin cậy | Chưa chứng minh issuer/audience/purpose/time phù hợp với ứng dụng |
| **Application validation + authorization** | Kiểm tra các claims bắt buộc, token purpose, scope và policy | Chỉ sau bước này mới có cơ sở cho phép thao tác |

Một JWT với chữ ký hợp lệ nhưng `aud=payments-api` **không được Orders API nhận** chỉ vì cùng nhà phát hành. Một JWT hợp lệ với `scope=orders:read` vẫn không cho phép sửa order của Bob.

### 8.2. Kiểm tra chữ ký theo cấu hình tin cậy

Với signed JWT (JWS) dành cho một resource server, quy trình logic:

```text
token = parseJWT(input)
reject if malformed or wrong token profile

trustedIssuer = configured "https://identity.example.test/"
trustedKeys   = configured JWKS / key source for that issuer
allowedAlgs   = issuer/client-specific allow-list

verify JWS signature using trusted key and allowed algorithm
reject if signature invalid, alg disallowed, key untrusted

validate iss == trustedIssuer
validate aud includes this intended API/client, by token purpose
validate exp / nbf / required time claims
validate token type/profile and any required claims

for access token at API:
    map verified subject/client and scopes
    enforce object/tenant/field-level authorization

for ID token at OIDC client:
    apply OIDC ID Token validation rules
    ensure nonce/authentication context when required
```

Đây là **mã giả**, không phải thư viện xác minh JWT. Với production, dùng **JWT/OIDC library được bảo trì** và cấu hình rõ trust sources/algorithms; không tự cài đặt JWS/JWE cryptography.

### 8.3. Các lỗi verify thường gặp

1. **Chấp nhận `alg=none`** dù contract yêu cầu chữ ký.
2. **Tin giá trị `alg` do token đưa ra** để chọn verification mode mà không có allowlist của server.
3. **Dùng khóa ký từ URL do token đề xuất** mà không xác minh nguồn/issuer.
4. **Không kiểm tra audience** hoặc coi mọi token cùng issuer đều dùng được tại mọi API.
5. **Tin ID token như access token**, hoặc ngược lại, do không kiểm tra token type/purpose.
6. **Chỉ đọc `exp` trong payload chưa xác minh**.
7. **Cho phép clock skew quá lớn**, vô tình chấp nhận token hết hạn trong thời gian dài.
8. **Dùng claims role/tenant từ nơi khác** ngoài issuer/subject đáng tin.
9. **Tin `email` là user ID bất biến toàn cục**; email có thể thay đổi, trong khi `sub` có phạm vi gắn với issuer.
10. **Lạm dụng `kid`** như một path hoặc giá trị SQL không kiểm soát, hoặc coi `kid` là bảo đảm rằng key đáng tin.

### 8.4. Phân biệt `iss + sub` với email

Với OIDC, `sub` định danh subject theo issuer. Có thể có **public** hoặc **pairwise subject identifiers** theo chính sách OP. Hai ứng dụng có thể thấy hai giá trị `sub` khác nhau đối với cùng một người.

Do đó:

- Không lấy email làm unique account ID trong mọi tình huống.
- Khi cần liên kết tài khoản, định danh **issuer + subject** theo mô hình tin cậy phù hợp.
- Kiểm tra `email_verified` khi ứng dụng thật sự dựa vào việc email đã được xác minh, nhưng đừng coi claim email là một authorization role.
- Không suy ra người có cùng `name` hoặc ảnh đại diện là cùng tài khoản.

### 8.5. JWKS rotation và caching

Authorization server/OIDC provider có thể thay đổi khóa ký. Client/resource server thường lấy **JWKS** từ nguồn tin cậy được cấu hình, lưu cache hợp lý và cập nhật khi cần.

Không coi việc dùng một key mới là lý do **tự tải key từ host bất kỳ** hoặc bỏ bước issuer/audience checks. Việc cache JWKS khác cache access token:

- **JWKS:** danh sách public keys metadata; quản lý freshness và rotation theo provider.
- **Access token:** credential có khả năng cấp quyền; bảo vệ bí mật, lifetime và revocation.
- **Introspection results:** metadata trạng thái opaque token; nếu cache quá lâu, việc thu hồi có thể phản ánh chậm.

### 8.6. JWT có thể gây lộ dữ liệu dù signature đúng

Payload của signed JWT JWS compact thường có thể đọc bởi bất kỳ bên nào nhận token:

```json
{
  "sub": "user-7f2c",
  "email": "alice@example.test",
  "address": "Example Street",
  "roles": ["customer"]
}
```

Không đưa dữ liệu riêng không cần thiết vào access token chỉ vì JWT có signature. **Ký không mã hóa**. Nếu cần bí mật payload, cân nhắc JWE hoặc kiến trúc token opaque/claims tối thiểu theo profile và yêu cầu thực tế.

## 9. Resource server đọc HTTP 401/403 như thế nào?

OAuth 2.0 access token thường được sử dụng theo Bearer token usage (RFC 6750). Cần phân biệt kết quả **authentication của token** và **authorization của tài nguyên**.

### 9.1. Thiếu access token: 401 với challenge

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0
Cache-Control: no-store

```

`401 Unauthorized` trong HTTP authentication framework có nghĩa request **chưa có thông tin xác thực hợp lệ** cho protected resource. Một response `401` phải có ít nhất một `WWW-Authenticate` challenge phù hợp.

Nếu client hoàn toàn chưa gửi token, server thường **không cần thông báo `invalid_token`**, vì không có token để kiểm tra.

### 9.2. Token không được chấp nhận: 401 invalid_token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DA_HET_HAN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401
}
```

Token có thể hết hạn, bị thu hồi, sai issuer/audience, sai signature/profile hoặc bị từ chối bởi chính sách token. **Không cần công bố lý do mật mã chi tiết** hoặc token nguyên văn trong response.

Phân biệt:

- **`WWW-Authenticate`:** response header có challenge và mã lỗi của Bearer.
- **`Content-Type: application/problem+json`:** loại body lỗi theo RFC 9457.
- **`HTTP/1.1 401`:** status HTTP thực nhận, không được thay bằng trường `"status"` trong JSON.

### 9.3. Token hợp lệ nhưng thiếu scope: 403 insufficient_scope

Client cố sửa order với token chỉ có quyền đọc:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_ONLY_ORDERS_READ>
Content-Type: application/json

{"note":"Giao buổi chiều"}
```

API có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Forbidden",
  "status": 403
}
```

Trong trường hợp này **token có thể hợp lệ** nhưng quyền token không đủ. Không tự refresh rồi retry cùng scope không đổi vô hạn; cần xin quyền theo luồng cấp quyền được phép hoặc dừng.

### 9.4. Token có scope nhưng object ngoài tenant: 403 hoặc masked 404

Giả sử Alice có `orders:read` nhưng order 913 thuộc Bob ở tenant khác. Server vẫn phải kiểm tra **owner, tenant, state và object policy**:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

HTTP cho phép server **che giấu sự tồn tại** của tài nguyên cấm bằng `404`. Điều đó **không phải** lý do để bỏ qua authorization. Các logs và body cần hạn chế tiết lộ thông tin về tài nguyên ngoài phạm vi.

### 9.5. Token request và resource request có thể có lỗi khác nhau

Đừng nhầm:

| Nơi phát sinh | Request | Response lỗi thường gặp |
|---|---|---|
| **Authorization endpoint** | Browser xin code/login | Redirect với OAuth error parameters theo protocol, hoặc giao diện user interaction |
| **Token endpoint** | Client đổi code/refresh/client credentials | OAuth token error JSON với status phù hợp |
| **Resource server** | Client gửi Bearer access token tới API | HTTP 401/403 với `WWW-Authenticate` khi phù hợp |
| **Gateway/Proxy/WAF** | Request bị chặn trước origin | 401/403/407/429/5xx hoặc HTML tùy tầng |

Một token endpoint có thể trả lỗi `invalid_grant` khi code sai/hết hạn; resource server có thể trả `invalid_token` khi access token sai. Hai mã lỗi **không cùng một ngữ cảnh**.

### 9.6. Ví dụ token endpoint từ chối code

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

`invalid_grant` tại token endpoint có thể liên quan code không hợp lệ, hết hạn, không đúng redirect/client hoặc bị sử dụng lại, tùy trường hợp. Không biến response này thành `403 insufficient_scope` tại Orders API.

### 9.7. Proxy authentication vẫn là trường hợp riêng

Nếu forward proxy đòi credentials:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Đây là vấn đề **Proxy-Authenticate/Proxy-Authorization**, không phải ID token OIDC hay access token của Orders API. Không gửi Bearer token của origin cho proxy chỉ vì xuất hiện `407`.

## 10. Security checklist cho Authorization Code + PKCE

### 10.1. Những giá trị phải được ràng buộc với nhau

```text
Client transaction:
  expected issuer
  client ID
  redirect URI
  state
  code_verifier
  nonce (nếu có)
  user-agent/session liên quan

Authorization callback:
  code
  returned state
  expected issuer/AS context

Token exchange:
  code + client identity + redirect URI + code_verifier

OIDC validation:
  trusted issuer, intended client audience, signature, exp/iat,
  nonce/auth_time khi flow và request yêu cầu
```

Không xử lý callback của **authorization server bất kỳ** chỉ vì URI có `code=...`. Các hệ thống hỗ trợ nhiều issuer cần phòng **authorization server mix-up**, dùng issuer/transaction binding và các biện pháp theo OAuth security BCP.

### 10.2. Redirect URI có thể trở thành lỗ hổng nghiêm trọng

Nếu server cho phép redirect wildcard hoặc client có một endpoint open redirect, authorization code hoặc response data có thể bị gửi sang đích không tin cậy. Hãy:

1. Đăng ký callback URIs chính xác theo policy.
2. Không đưa một `returnUrl` do user tự khai vào `redirect_uri` mà thiếu kiểm soát.
3. Ràng buộc state/callback với login transaction.
4. Không log authorization code, state hoặc ID token nguyên văn.
5. Dùng HTTPS với ngoại lệ chuẩn/nền tảng cụ thể được kiểm soát.

PKCE **giảm tác hại khi authorization code bị chặn mà attacker không có verifier**, nhưng không biến một client có XSS hoặc một issuer giả mạo thành an toàn.

### 10.3. State và nonce không thay thế nhau

**`state`** gắn với client authorization transaction, đặc biệt hữu ích chống authorization response CSRF/injection. **`nonce`** gắn OIDC authentication request với ID token khi flow yêu cầu hoặc client gửi nonce.

Nếu client gửi nonce, nó phải kiểm tra nonce trong ID token theo rules phù hợp. Không coi việc state khớp là đủ để bỏ qua signature/audience/expiry của ID token.

### 10.4. Public client không giấu được client secret

JavaScript ở browser, mobile app và native binary **không có khả năng bảo đảm giữ bí mật một client secret được nhúng tĩnh**. Vì vậy:

- Đừng đưa `client_secret` trong source/frontend bundle.
- Dùng PKCE và public-client authentication assumptions phù hợp.
- Với backend/BFF có môi trường bảo vệ bí mật, client authentication tại token endpoint có thể dùng confidential-client methods theo provider contract.
- Bảo vệ tokens, callback, session và CORS/CSRF nếu web app dùng cookie.

### 10.5. Access token trong browser và backend

Một frontend trực tiếp giữ Bearer token phải xét **XSS, extension độc hại, token storage và lifetime**. Một mô hình khác là **Backend-for-Frontend (BFF)**:

```text
Browser -- session cookie --> BFF/backend
BFF -- access token --> Resource API
```

Trong mô hình này, backend có thể giữ access token thay vì gửi nó vào JavaScript frontend. **Nhưng browser session cần CSRF/session controls**, còn backend vẫn phải kiểm tra principal và quyền trên object.

### 10.6. Refresh token rotation và replay

Nếu client được cấp refresh token, xử lý phải tuân thủ issuer policy (rotation, reuse detection, expiration, revocation và sender constraint khi được yêu cầu).

Nếu một token bị đánh cắp và bị replay, đối với **Bearer thuần túy**, bên cầm token thường có thể dùng nó trong phạm vi token còn hiệu lực. Các cơ chế **sender-constrained tokens** như mTLS-bound access tokens hoặc DPoP (RFC 9449) có thể giảm replay bằng yêu cầu bằng chứng khóa/chứng chỉ, nhưng chỉ khi được triển khai và xác minh đầy đủ.

Sender constraint **không** có nghĩa bỏ qua scope/owner/tenant checks.

## 11. Caching, redirect, CORS và content negotiation trong OAuth/OIDC

OAuth/OIDC sử dụng các HTTP methods và headers bình thường, nên mọi cơ chế cache, redirect, trình duyệt và proxy vẫn có ý nghĩa. **Không vì token “chuẩn OAuth” mà bỏ qua các thuộc tính cơ bản của HTTP.**

### 11.1. Token response và dữ liệu nhạy cảm cần no-store

Một token endpoint thành công có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"<ACCESS_TOKEN>","token_type":"Bearer","expires_in":900}
```

`Cache-Control: no-store` yêu cầu cache không lưu nội dung response theo HTTP caching rules. Đây là chính sách đặc biệt quan trọng vì **token có thể được dùng để truy cập API**, không chỉ là một giá trị JSON vô hại.

Tuy nhiên, directive này **không xóa được** token đã bị:

- In vào application/proxy debug logs.
- Ghi vào APM spans hoặc exception.
- Lưu vào browser storage không phù hợp.
- Đưa vào URL analytics hoặc gửi sang host khác.

### 11.2. Shared cache của resource response có Authorization

Một API trả dữ liệu riêng có thể chọn:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept

{"orderId":812,"owner":"alice"}
```

Theo **RFC 9111**, shared cache chịu hạn chế đặc biệt với response của request có `Authorization`; một số cache directives có thể cho phép tái sử dụng theo những điều kiện chuẩn.

Không kết luận:

- “Có Bearer token nên CDN chắc chắn không cache dữ liệu của người dùng.”
- “Thêm `Vary: Authorization` là đủ cho mọi private response.”
- “Token hợp lệ trước đây thì bản cache luôn được dùng sau khi user mất quyền.”

Chính sách phải xét **Cache-Control, cache key, tenant, scopes, revocation và freshness/revalidation**. ETag/`304 Not Modified` không thay authorization: token bị thu hồi hoặc user không còn được phép thì không được phục vụ lại representation của người khác chỉ vì validator khớp.

### 11.3. Redirect trong OAuth là chuyện có chủ đích nhưng vẫn phải kiểm soát

Authorization Code Flow dùng **302/303 redirect** qua browser để đi tới authorization endpoint và callback. Điều đó **không cấp phép** cho một HTTP API client tự chuyển:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

sang bất kỳ host nào xuất hiện trong `Location`.

Ví dụ nguy hiểm nếu library tự forward token:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

Request tiếp theo tới `other.example.test` khác **origin**; phải kiểm tra URL, scheme, host, port, audience, authentication scope và chính sách chuyển credential. Một số clients sẽ bỏ Authorization khi đổi origin, nhưng **không tự giả định mọi library/config đều giống nhau**.

Ngoài ra, `307 Temporary Redirect` và `308 Permanent Redirect` thường bảo toàn method/body theo HTTP semantics; cần đặc biệt thận trọng với việc phát lại `POST /token` chứa `code_verifier`, client credential hoặc refresh token.

### 11.4. CORS đối với browser gửi Authorization

Browser script ở `https://app.example.test` gọi `https://api.example.test` với Authorization thường cần preflight:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Server có thể trả CORS policy phù hợp:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

**Preflight không xác thực user** và không quyết định object-level permission. Một browser được phép gửi GET vẫn có thể nhận HTTP `401` hoặc `403` từ Orders API.

Không coi `Access-Control-Allow-Origin` là cơ chế chặn cURL hoặc backend clients. CORS là chính sách browser, không thay authentication/authorization ở server.

### 11.5. OIDC login bằng browser có thể dùng cookie session

Một backend sau khi xác minh ID token có thể tạo **session riêng** cho browser:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

Cookie session của ứng dụng này **không phải ID token** và browser có thể tự gửi cookie theo Domain/Path/SameSite/credentials mode. Khi dùng cookie cho thao tác ghi, còn cần chống **CSRF**; `HttpOnly` hạn chế JavaScript đọc cookie trực tiếp, **không tự chặn CSRF**.

Không gộp `Set-Cookie` từ nhiều field như một header list tách đơn giản bằng dấu phẩy. Prefix `__Host-` đòi `Secure`, `Path=/` và không có `Domain` khi được browser hỗ trợ.

### 11.6. Content-Type, Accept và body

Mỗi endpoint có representation khác nhau:

| Bước | Request/response tiêu biểu |
|---|---|
| Authorization request | Browser GET URL với query params và 302 redirect |
| Token request | `POST /token` với `Content-Type: application/x-www-form-urlencoded` |
| Token response | JSON với `Content-Type: application/json` và `Cache-Control: no-store` |
| Orders API success | Có thể `application/json` |
| Orders API lỗi | Có thể `application/problem+json` (RFC 9457), JSON riêng, HTML hoặc body rỗng |
| OIDC discovery | JSON metadata theo issuer |
| JWKS endpoint | JSON Web Key Set theo profile |

`Accept: application/json` trên request **không buộc** mọi response phải là JSON; gateway có thể trả HTML lỗi. Client phải xét **HTTP status + Content-Type thực nhận** trước khi parse.

Đối với `HEAD`, response không có content. `204 No Content` và `304 Not Modified` cũng không có content để parse. OAuth/OIDC không làm thay đổi quy tắc này.

### 11.7. Các header phải được xử lý đúng qua gateway

Một triển khai có thể có:

```text
Browser / Backend Client
      |
      | HTTPS
      v
CDN/WAF/API Gateway
      | có thể xác minh Bearer token hoặc tạo 401/403/429
      v
Orders API
      | object/tenant-level policy
      v
Database
```

Origin không được tự tin `X-User-ID: admin` do client gửi nếu một gateway có khả năng chuyển verified principal context. Gateway phải **strip/overwrite** các headers từ bên ngoài, origin chỉ tin kết nối/trust boundary được bảo vệ và vẫn phải kiểm tra quyền theo tài nguyên.

Một `401` có thể do gateway tạo trước khi request tới ứng dụng. Nếu không có origin log, cần tra request ID/trace theo chặng thay vì kết luận “JWT library trong controller tự ném 401”.

## 12. HTTP/1.1, HTTP/2 và HTTP/3: status và token giữ ngữ nghĩa

Ngữ nghĩa `Authorization`, `WWW-Authenticate` và HTTP status không đổi giữa các phiên bản:

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Header mang Bearer | `Authorization: Bearer ...` | `authorization: Bearer ...` trong header block | Cùng ngữ nghĩa, header block trên QUIC |
| 401 | Status line: `HTTP/1.1 401 Unauthorized` | `:status: 401` | `:status: 401` |
| 403 | Status line: `HTTP/1.1 403 Forbidden` | `:status: 403` | `:status: 403` |
| Framing body | Content-Length, chunked hoặc close theo trường hợp | DATA frames + END_STREAM | HTTP/3 DATA/stream completion |
| Connection | Có thể tái sử dụng TCP/TLS | Streams multiplexed trên HTTP/2 connection | QUIC streams của HTTP/3 |

HTTP/2/3 không mang reason phrase như `Unauthorized` trên wire. Client chỉ cần đọc status code thực, không dựa vào một chuỗi mô tả.

### 12.1. TLS failure không phải authentication failure

| Quan sát của client | Phân loại |
|---|---|
| HTTP `401` với Bearer challenge | Có HTTP response, credential thiếu/sai theo contract |
| HTTP `403` với `insufficient_scope` | Có HTTP response, quyền token không đủ |
| HTTP `400` + `invalid_grant` từ token endpoint | Lỗi OAuth token exchange |
| DNS lookup thất bại | Lỗi trước response HTTP |
| TLS certificate/hostname verification thất bại | Lỗi thiết lập kết nối; **không phải 401** |
| Connect/read timeout trước headers | Có thể **không có HTTP status** |
| Body bị ngắt sau khi nhận 200 | Status đã tới nhưng response content chưa hoàn chỉnh |
| 502/504 do gateway | Lỗi trung gian/upstream, không tự chứng minh JWT sai |

### 12.2. Retry cần phân biệt token mới với idempotency

Trường hợp client POST tạo payment rồi timeout trước khi nhận response:

```text
Client --> API: POST /v1/payments + valid access token
Origin: có thể đã tạo payment
Client: mất kết nối trước khi nhận status
```

Không có cơ sở khẳng định “đó là 401 và token hết hạn”. Nếu tự động lấy token mới rồi POST lại, có thể tạo **hai payments**. Cần idempotency key hoặc tra trạng thái theo API contract, tách khỏi vấn đề OAuth.

Với response 401 rõ ràng, client có thể xin token mới **nếu flow cho phép**, nhưng phải giới hạn số lần và kiểm tra request có an toàn để replay không. Với 403 thiếu scope, retry cùng token không tạo quyền.

### 12.3. Dọn response body trong mọi nhánh

Một response `401`/`403` có thể có body JSON hoặc HTML. Với HTTP streaming clients, **đọc hết hoặc đóng/hủy stream** trước khi bỏ response hoặc retry. Nếu bỏ mặc response streams, nhiều lỗi liên tiếp có thể làm cạn connection pool hoặc giữ stream/flow-control resources, dù logic OAuth của ứng dụng đúng.

Với Java `HttpClient.BodyHandlers.discarding()`, body hữu hạn được tiêu thụ rồi bỏ. Với `BodyHandlers.ofInputStream()`, cần đóng stream đúng cách. Với browser `fetch`, response body cũng có lifecycle; tránh giữ/chờ stream mãi khi không sử dụng.

## 13. Java 11+: tính PKCE S256 đúng cách

Mục tiêu của ví dụ là minh họa PKCE S256 với **SecureRandom**, **SHA-256** và **Base64URL without padding**, không tự triển khai OAuth/OIDC client đầy đủ.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceS256Example {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder URL_ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private static String randomUrlSafe(int byteCount) {
        byte[] bytes = new byte[byteCount];
        RANDOM.nextBytes(bytes);
        return URL_ENCODER.encodeToString(bytes);
    }

    private static String challengeS256(String codeVerifier)
            throws NoSuchAlgorithmException {
        byte[] bytes = codeVerifier.getBytes(StandardCharsets.US_ASCII);
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        return URL_ENCODER.encodeToString(digest);
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        String codeVerifier = randomUrlSafe(32);
        String codeChallenge = challengeS256(codeVerifier);
        String state = randomUrlSafe(32);
        String nonce = randomUrlSafe(32);

        // Không log verifier, state hay nonce trong production.
        System.out.println("code_verifier length: " + codeVerifier.length());
        System.out.println("code_challenge length: " + codeChallenge.length());
        System.out.println("state/nonce đã được tạo cho transaction.");

        // Lưu verifier, state và nonce qua cơ chế transaction an toàn.
        // Gửi code_challenge + state tới authorization endpoint.
        // Chỉ gửi code_verifier tới token endpoint khi đổi code.
    }
}
```

### 13.1. Giải thích từng thành phần

- **SecureRandom:** sinh bytes khó dự đoán, thay vì dùng `Random` thông thường cho giá trị bảo mật.
- **Verifier:** 32 byte ngẫu nhiên được Base64URL-encode không padding cho ra chuỗi 43 ký tự, phù hợp độ dài PKCE verifier (43–128 ký tự).
- **Challenge:** SHA-256 của **ASCII bytes** của verifier, rồi Base64URL không padding.
- **State:** một giá trị ngẫu nhiên **khác** verifier, gắn với transaction authorization.
- **Nonce:** giá trị riêng để dùng trong OIDC khi flow yêu cầu hoặc client gửi nó, và kiểm tra ID token khi được trả.

PKCE verifier không phải mật khẩu vĩnh viễn hoặc client secret. Nhưng **phải giữ bí mật trong transaction**: nếu attacker có cả authorization code và verifier, PKCE không còn bảo vệ trước attacker đó.

### 13.2. Vì sao không in URL đầy đủ của flow ra log?

Authorization request chứa `state`, `code_challenge`, redirect URI, scopes; callback chứa **authorization code**. Một hệ thống không nên ghi URL đầy đủ nếu nó làm lộ thông tin giao dịch hoặc secret. Có thể log **request ID, flow phase, issuer ID an toàn và kết quả**, không log nguyên code/verifier/token.

### 13.3. Vì sao không tự viết lớp xác minh ID token bằng Java thuần?

ID token validation gồm:

1. Cryptographic signature/JWE processing.
2. Issuer và source keys đáng tin.
3. Audience chứa client ID.
4. Expiration/issued-at và claims bắt buộc.
5. Nonce, auth_time/max_age, azp và các quy tắc khác **khi áp dụng cho flow/profile**.
6. Khả năng key rotation, discovery, lỗi protocol và issuer mix-up protections.

Chỉ dùng `Base64.getUrlDecoder()` rồi parse JSON **không đủ** và dễ tạo lỗ hổng. Dùng OIDC/JWT library được bảo trì, có validation theo profile; không copy một ví dụ decode payload để “đăng nhập”.

## 14. Java 11+: gửi access token cho API và phân biệt status

Ví dụ tiếp theo cho thấy client đã được cấp **access token** dành cho Orders API, gửi bằng Bearer header, đọc HTTP status và challenge. Nó **không** giả lập một OIDC login hoặc tự phát access token.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public final class OrdersApiBearerClient {
    public static void main(String[] args) {
        String accessToken = System.getenv("ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.err.println("Thiếu ACCESS_TOKEN của môi trường thử nghiệm.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println("HTTP status: " + status);

            if (status == 401) {
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("Authentication challenges: " + challenges);
                // Token thiếu/sai/hết hạn: chỉ xin token mới qua
                // flow được phép, có giới hạn retry.
            } else if (status == 403) {
                System.out.println("Không được cấp quyền cho resource này.");
                // Có thể thiếu scope hoặc object-level authorization.
            } else if (status == 404) {
                System.out.println("Không tìm thấy hoặc bị che giấu resource.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Xem Location, không tự forward token.");
            } else if (status >= 200 && status < 300) {
                System.out.println("Thành công ở cấp HTTP.");
            } else {
                System.out.println("Xử lý theo API contract.");
            }
        } catch (IOException e) {
            System.err.println("Lỗi mạng/truyền tải: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request bị ngắt.");
        }
        // Không ghi Authorization/accessToken vào logs.
    }
}
```

### 14.1. Điều gì được và không được chứng minh bởi ví dụ?

Được minh họa:

- Dùng `Authorization: Bearer` theo API contract.
- Phân biệt `401`, `403`, `404`, `3xx` và lỗi mạng.
- Đọc `WWW-Authenticate` khi 401.
- Không tự động gửi token sang Location chưa xem.
- Tiêu thụ một response body hữu hạn rồi bỏ nội dung khi chỉ cần status/headers.

Không được minh họa:

- Cách đăng nhập/consent với authorization server.
- Cách xác minh JWT signature ở server.
- Cách refresh token.
- Cách quyết định quyền trên order ở resource server.
- Cách lưu token an toàn cho mọi nền tảng.

**Java `HttpClient.send()` không tự ném `IOException` chỉ vì status 401/403.** Nó trả `HttpResponse`; exception thường liên quan transport/I/O. Đây là khác biệt quan trọng khi viết retry logic.

### 14.2. Xử lý nhiều WWW-Authenticate challenges

Một response có thể mang:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

Java `headers().allValues("WWW-Authenticate")` trả các field values, **không có nghĩa đã parse đúng danh sách challenges/params**. Vì dấu phẩy còn phân tách auth-params trong Bearer/Digest, đừng gọi `split(",")` rồi coi mọi phần là một challenge.

Client phải lựa chọn scheme theo **API contract và policy**, không tự đổi access token thành Basic hoặc gửi hai credentials mâu thuẫn trong một request.

## 15. JavaScript fetch: phân biệt response lỗi với lỗi mạng

Một browser frontend được cấp access token cho API có thể gọi:

```javascript
async function getOrder(orderId, accessToken) {
  const url = "https://api.example.test/v1/orders/"
    + encodeURIComponent(orderId);

  const response = await fetch(url, {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json, application/problem+json"
    },
    redirect: "error"
  });

  if (response.status === 401) {
    throw new Error("Access token không được chấp nhận");
  }
  if (response.status === 403) {
    throw new Error("Không có quyền đọc order này");
  }
  if (response.status === 404) {
    throw new Error("Không tìm thấy hoặc không thể truy cập order");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const contentType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    throw new Error("Body không phải JSON theo API contract");
  }
  return await response.json();
}
```

**Không coi mã này là ví dụ đăng nhập OAuth/OIDC hoàn chỉnh.** Nó chỉ minh họa request API **sau khi** client đã có access token hợp lệ. Cấp token cho browser, storage và refresh phải theo flow/security model đã chọn.

### 15.1. Fetch không tự reject vì HTTP 401/403

Với HTTP response hợp lệ, `fetch` thường **resolve một Response**, ngay cả khi status là 401, 403 hoặc 500. Ngược lại, lỗi DNS/TLS/network, CORS policy hoặc redirect bị chặn có thể khiến Promise reject **mà script không có HTTP status để đọc**.

Không map mọi `TypeError: Failed to fetch` thành “token hết hạn”. Kiểm tra network/CORS/config và request ID/telemetry theo quyền truy cập phù hợp.

### 15.2. CORS có thể khiến script không đọc được challenge

Trong cross-origin fetch, `WWW-Authenticate` **không phải header mặc định luôn được JavaScript đọc**. Nếu ứng dụng cần đọc thông tin challenge và chính sách cho phép, server có thể expose:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

Điều này không cấp quyền truy cập vào order; nó chỉ điều khiển việc browser script đọc response header. Không lộ token hoặc dữ liệu mật trong `WWW-Authenticate`.

### 15.3. Session cookie sau OIDC login là vấn đề khác

Nếu app dùng BFF:

```javascript
async function getProfileFromBff() {
  const response = await fetch("/v1/account", {
    credentials: "same-origin",
    headers: { "Accept": "application/json" }
  });
  if (response.status === 401) {
    throw new Error("Phiên ứng dụng không hợp lệ");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return await response.json();
}
```

Browser gửi cookie theo scope/policy; JavaScript không cần có access token. Tuy nhiên **cookie session còn cần CSRF/XSS protections**, logout/invalidation, cookie attributes và resource-level authorization tại backend.

## 16. Thực hành cURL: quan sát từng vai trò

Các URI đều giả định. Lệnh dành cho shell Unix và chỉ nên dùng với **API, tài khoản và tokens thử nghiệm mà bạn được phép sử dụng**.

```bash
# A. Xem metadata công khai của một OIDC provider giả định.
curl --http1.1 -i \
  https://identity.example.test/.well-known/openid-configuration

# B. Xem JWKS từ URL do discovery của issuer tin cậy cung cấp.
# Đây là URI minh họa, không được tự suy là jwks_uri thực.
curl --http1.1 -i \
  https://identity.example.test/.well-known/jwks.json

# C. Gọi Orders API mà không có token: xem status và challenge.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# D. Gọi resource API bằng access token dành riêng cho API.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# E. Thử thao tác cần orders:write trong môi trường sandbox.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Test note"}' \
  https://api.example.test/v1/orders/812

# F. Client credentials ví dụ tại token endpoint.
# curl hỏi client secret một cách tương tác nếu --user chỉ có user ID.
curl --http1.1 -i \
  --user "$CLIENT_ID" \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'scope=reports:read' \
  https://identity.example.test/token
```

Lưu ý:

1. URI `.well-known/jwks.json` chỉ là đường dẫn minh họa; **sử dụng chính xác `jwks_uri` từ metadata đáng tin**, không mặc định JWKS luôn ở đường dẫn này.
2. Metadata/JWKS response không chứng minh issuer tin cậy chỉ vì URL có HTTPS; client phải kiểm tra **issuer đã cấu hình** và trust.
3. `curl --user "$CLIENT_ID"` phù hợp **chỉ nếu provider hỗ trợ client authentication qua HTTP Basic**. Các providers có thể dùng `private_key_jwt`, mTLS hoặc phương pháp khác.
4. Nếu client secret bị cung cấp trực tiếp trong command line, nó có thể bị lưu trong shell history/process listing; ví dụ không làm điều đó.
5. `curl -v` hoặc trace có thể in Authorization, token, secret, code/callback URL. **Làm sạch logs** trước khi chia sẻ.
6. Không dùng `curl -k`/`--insecure` để bỏ xác minh TLS.
7. Không dùng `-L` follow redirect vô điều kiện khi có credentials; kiểm tra origin, scheme và chính sách chuyển tiếp.
8. `$ACCESS_TOKEN` và ký tự xuống dòng `\` là cú pháp shell Unix. PowerShell dùng biến môi trường `$env:ACCESS_TOKEN` và cơ chế nối dòng khác.

### 16.1. Một bảng quan sát khi chạy thử

| Request | Response có thể gặp | Ý nghĩa cần kiểm tra |
|---|---|---|
| GET issuer discovery | 200 JSON metadata | Đúng issuer? endpoints/JWKS phù hợp? |
| GET protected API không token | 401 + WWW-Authenticate Bearer | Cần credential thích hợp |
| GET protected API token hết hạn | 401 `invalid_token` | Token không được chấp nhận |
| PATCH token chỉ có read | 403 `insufficient_scope` | Authorization không đủ |
| GET order ngoài tenant | 403/masked 404 | Object policy, không chỉ scope |
| POST /token code sai | 400 `invalid_grant` | OAuth token exchange failure |
| Callback state sai | Client từ chối transaction | Không được đổi code chỉ vì callback có code |
| TLS/DNS timeout | Có thể không có status | Transport, không gán lỗi token |

Để điều tra, có thể ghi **status code, request ID, loại endpoint, issuer ID và kết quả policy**, nhưng không ghi nguyên access token, authorization code, verifier, refresh token, client secret hoặc cookie.

## 17. Các tình huống giúp nhận diện đúng vai trò

### Tình huống A — App muốn đăng nhập bằng nhà cung cấp danh tính

Một web app muốn người dùng đăng nhập qua một OpenID Provider, nhận một subject identifier đáng tin để tạo session của ứng dụng.

**Hỏi:** Nên chọn OAuth 2.0 thuần túy hay OIDC? Kết quả nào ở client quan trọng?

### Tình huống B — Backend muốn đọc báo cáo không có người dùng cuối

```text
reporting-worker chạy lúc 02:00.
Không có browser và không có Alice/Bob đăng nhập.
Service được cấp reports:read.
```

**Hỏi:** OAuth có thể dùng client credentials không? Có bắt buộc phải có ID token/user profile không?

### Tình huống C — Access token có ba phần

```text
eyJ... . eyJ... . AbC...
```

**Hỏi:** Thấy ba phần có đủ kết luận JWT hợp lệ, issuer được tin và user có quyền admin không?

### Tình huống D — ID token gửi tới Orders API

```text
ID token:
  iss = identity.example.test
  aud = web-app
  sub = alice
  signature = valid

Request:
  GET /v1/orders/812
  Authorization: Bearer <ID_TOKEN>
```

**Hỏi:** Orders API có nên chấp nhận vì signature hợp lệ không?

### Tình huống E — Access token JWT sai audience

```text
Token có chữ ký đúng, chưa hết hạn.
aud = payments-api
scope = orders:read

Request gửi tới orders-api.
```

**Hỏi:** Scope `orders:read` có “cứu” được token không?

### Tình huống F — Code xuất hiện ở callback

```http
GET /callback?code=<CODE>&state=<RETURNED_STATE> HTTP/1.1
Host: app.example.test

```

**Hỏi:** Có thể gửi code này trong Authorization Bearer tới Orders API không? Client cần kiểm tra gì?

### Tình huống G — PKCE challenge/verifier

```text
Client tạo code_verifier và code_challenge(S256).
Trên authorization request, client gửi code_challenge.
Trên token request, client gửi code_verifier.
```

**Hỏi:** Vì sao client không gửi verifier ngay ở authorization request? Nếu code bị đánh cắp nhưng verifier còn bí mật, chuyện gì xảy ra?

### Tình huống H — State không khớp

```text
Authorization request có state = A.
Callback có state = B.
Callback có vẻ đến từ domain được biết.
```

**Hỏi:** Client có được đổi code và đăng nhập user ngay không?

### Tình huống I — Nonce trong OIDC

```text
Client đã gửi nonce = N1.
ID token trả về chứa nonce = N2.
Chữ ký ID token hợp lệ.
```

**Hỏi:** Có được chấp nhận ID token vì chữ ký đúng không?

### Tình huống J — Decode payload JWT

```json
{"sub":"alice","role":"admin","aud":"orders-api"}
```

**Hỏi:** Một script decode Base64URL thấy claim role=admin. Có thể nâng quyền user không?

### Tình huống K — JWT có năm phần

```text
a.b.c.d.e
```

**Hỏi:** Có thể kết luận đây chắc chắn không phải JWT vì JWT “luôn ba phần” không?

### Tình huống L — UserInfo trả về subject khác

```text
ID token đã verify: sub=user-001.
UserInfo response: sub=user-999.
```

**Hỏi:** OIDC client nên gộp các profile claims vào cùng user hay từ chối?

### Tình huống M — Token chỉ đọc, request PATCH

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Hỏi:** Đây là lỗi authentication hay authorization? Có nên refresh cùng scope vô hạn không?

### Tình huống N — Đọc object ngoài tenant

```text
Alice có access token hợp lệ scope=orders:read.
GET /v1/orders/812 thuộc Alice -> 200.
GET /v1/orders/913 thuộc Bob ở tenant khác -> 200 kèm JSON của Bob.
```

**Hỏi:** JWT library hay object-level authorization đang có vấn đề gì?

### Tình huống O — Client credentials nhưng giao diện hiển thị Alice

```text
Backend lấy token bằng grant_type=client_credentials.
Frontend hiển thị "Đã đăng nhập dưới tên Alice"
dựa duy nhất vào token của backend.
```

**Hỏi:** Vì sao diễn giải này không có cơ sở?

### Tình huống P — Refresh token gửi nhầm

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

**Hỏi:** Resource server phải xử lý token purpose thế nào?

### Tình huống Q — Logout với JWT chưa hết hạn

```text
Ứng dụng xóa cookie client và hiển thị "Đã đăng xuất".
Orders API vẫn chấp nhận signed JWT access token
đã bị sao chép, trong 10 phút còn lại.
```

**Hỏi:** Vì sao logout giao diện không tự thu hồi mọi access token? Cần thiết kế gì?

### Tình huống R — Redirect khác origin sau Bearer

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Hỏi:** Có nên tự gửi token dành cho `api.example.test` tới host này không? Redirect OIDC có cho phép làm thế không?

### Tình huống S — CORS preflight thành công

```text
Browser gửi OPTIONS preflight cho GET có Authorization.
Gateway trả 204 và cho phép header Authorization.
GET thực sau đó dùng token thiếu scope.
```

**Hỏi:** Preflight có cấp quyền GET không?

### Tình huống T — Token endpoint `invalid_grant`

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

**Hỏi:** Đây có phải Orders API trả 403 insufficient_scope không?

### Tình huống U — Backend tin `kid` trong token là URL

```text
JWT header có kid = "https://attacker.example.test/key".
Backend tự tải key từ địa chỉ đó rồi xác minh JWT.
```

**Hỏi:** Vì sao đây là cách xây trust model nguy hiểm?

### Tình huống V — Cache phục vụ response của Alice cho Bob

```text
Alice GET /v1/orders/812 -> 200 dữ liệu riêng.
CDN cache chỉ theo path.
Bob GET cùng path -> nhận dữ liệu Alice.
```

**Hỏi:** Có phải OAuth scope sai, hay cache/authorization đang bị phá vỡ?

### Tình huống W — POST thanh toán timeout

```text
Client POST /v1/payments với token hợp lệ.
Không nhận response do timeout.
Client muốn lấy token mới và POST lại ngay.
```

**Hỏi:** Có thể xác định request trước chắc chắn chưa xử lý không?

### Đáp án và diễn giải

1. **A:** Dùng **OIDC** cho authentication liên thông; client xác minh **ID token** (issuer, audience, signature, expiry và các kiểm tra theo flow) để nhận diện subject, rồi có thể tạo session riêng.
2. **B:** Có thể dùng **OAuth 2.0 client credentials** theo issuer/policy; grant này không yêu cầu end user hay ID token OIDC.
3. **C:** Không. Ba phần gợi ý JWS Compact nhưng không đảm bảo JSON/signature hợp lệ, issuer đáng tin, audience đúng hoặc permission.
4. **D:** Không. `aud=web-app` là client audience, không phải Orders API. ID token không phải access token cho API nghiệp vụ.
5. **E:** Không. Sai audience phải bị từ chối dù scope và chữ ký có vẻ hợp lệ.
6. **F:** Không. **Authorization code** chỉ dùng để đổi token tại token endpoint, sau khi client kiểm tra state/transaction và dùng PKCE/client/redirect binding.
7. **G:** Verifier được giữ riêng để code bị chặn không tự đổi được thành token. Client chỉ gửi challenge trước, cung cấp verifier tại token endpoint. Điều này không bảo vệ nếu attacker cũng chiếm được verifier.
8. **H:** Không. State không khớp là tín hiệu transaction bị lỗi hoặc bị can thiệp; phải từ chối, không đổi code mù quáng.
9. **I:** Không. Khi nonce được gửi/yêu cầu, client phải kiểm tra khớp với ID token; signature hợp lệ không thay bước ràng buộc giao dịch.
10. **J:** Không. Decode chỉ đọc JSON chưa verify; và kể cả role đáng tin cũng cần policy trên resource/tenant/action.
11. **K:** Không. JWT có thể dùng **JWE Compact** năm phần; profile mới quyết định parse/validation.
12. **L:** Phải từ chối/không gộp UserInfo claims vào user của ID token khi `sub` không khớp theo OIDC.
13. **M:** `403 insufficient_scope` là authorization failure theo Bearer. Gửi lại token/scope cũ không tạo quyền.
14. **N:** **BOLA/IDOR**: thiếu kiểm tra object/tenant ở API. JWT verify thành công không thay việc kiểm tra quyền.
15. **O:** Client credentials đại diện cho **client/service**, không chứng minh một người dùng cuối là Alice.
16. **P:** Refresh token dùng tại authorization server/token endpoint, không ở resource API; phải kiểm tra token purpose/audience và từ chối token sai.
17. **Q:** Nếu API xác minh JWT cục bộ không có revocation lookup, token có thể còn hiệu lực đến exp. Thiết kế lifetime, revocation, session state và logout semantics rõ.
18. **R:** Không tự forward credential sang origin khác; OIDC redirect trong browser có ràng buộc client/issuer và không biến access token thành secret gửi tới mọi Location.
19. **S:** Không. Preflight chỉ cho phép browser gửi request theo CORS policy. GET thực vẫn phải AuthN/AuthZ và có thể nhận 403.
20. **T:** Không. Đây là **OAuth token endpoint error** `invalid_grant`, khác Resource API Bearer `insufficient_scope`.
21. **U:** `kid` là key identifier **trong nguồn key đáng tin**, không phải chỉ thị tải key từ URL do attacker đề xuất. Phải ràng buộc JWKS/issuer và thuật toán.
22. **V:** Shared cache phục vụ representation riêng sai principal. Cần cache isolation/policy/authorization; không giải quyết bằng scope token một mình.
23. **W:** Không. Origin có thể đã tạo payment. Dùng **idempotency key** hoặc tra trạng thái theo API contract trước khi retry, tách khỏi OAuth.

## 18. Checklist phân biệt OAuth 2.0, OIDC và JWT

1. **Nêu đúng mục tiêu:** ủy quyền gọi API, xác thực user, hay định dạng token.
2. **Dùng OAuth 2.0 cho quyền truy cập:** xác định client, authorization server, resource server, resource owner nếu có.
3. **Dùng OIDC khi cần identity login liên thông:** yêu cầu `openid` và xác minh ID token theo OIDC.
4. **Không coi JWT là login protocol:** JWT chỉ là định dạng claims có bảo vệ theo profile.
5. **Không coi access token luôn là JWT:** opaque token cần xử lý theo issuer/resource contract.
6. **Đừng dùng ID token làm access token:** audience/purpose và bên nhận khác nhau.
7. **Đừng dùng refresh token gọi business API:** refresh chỉ qua authorization server khi được phép.
8. **Đừng dùng authorization code gọi API:** code là dữ liệu tạm cho token exchange.
9. **Với browser/native apps, dùng grant được khuyến nghị:** thường Authorization Code + PKCE theo security requirements hiện hành.
10. **Tạo state, verifier và nonce an toàn:** dùng secure randomness và ràng buộc transaction.
11. **Kiểm tra callback:** state, issuer context, redirect URI, code/PKCE và bảo vệ khỏi mix-up.
12. **Giữ client secret ở confidential client:** không hard-code trong public frontend/native app.
13. **Xác minh ID token đầy đủ:** signature/JWE, issuer, client audience, exp, iat và các checks theo flow.
14. **Xác minh JWT access token theo profile:** trusted keys, allowed algorithms, issuer, audience, expiry, token purpose.
15. **Không tin claims trước verify:** decode Base64URL không chứng minh quyền.
16. **Phân biệt subject với email:** issuer + sub theo OIDC; email/name không tự là identity bất biến.
17. **Phân quyền tại resource API:** scope, action, owner, tenant, resource state và field-level policy.
18. **Chọn đúng HTTP status:** 401/challenge cho thiếu/sai token, 403 khi thiếu quyền, masked 404 nếu cần che giấu.
19. **Phân biệt token endpoint và resource API errors:** `invalid_grant` khác `invalid_token`/`insufficient_scope`.
20. **Bảo vệ token/code/verifier:** TLS đúng, không ghi logs, không đặt token trong query URI ngoài protocol/case đã đánh giá.
21. **Đừng tự follow redirect với credentials:** kiểm tra origin, scheme, host/port và method/body.
22. **Thiết kế token lifetime/revocation:** refresh token rotation nếu được cấp, giới hạn token reuse và độ trễ thu hồi.
23. **Xem nguy cơ browser:** XSS với token JS, CSRF với cookie session, CORS/preflight không thay authorization.
24. **Bảo vệ gateway trust boundary:** strip identity headers tự khai và kiểm tra policy ở object layer.
25. **Không để shared cache lộ representation:** Cache-Control/key/isolation và rules dành cho Authorization.
26. **Tách transport errors khỏi HTTP responses:** TLS/DNS/timeouts không tự tương đương 401 hoặc 403.
27. **Retry đúng contract:** phân biệt token không hợp lệ, thiếu quyền, rate limit, lỗi mạng và idempotency.
28. **Đóng/tiêu thụ response streams:** tránh lỗi connection pool/flow control sau phản hồi 401/403.
29. **Kiểm thử các nhầm lẫn phổ biến:** ID token gọi API, JWT sai audience, cross-tenant BOLA, state/nonce sai, PKCE mismatch và code replay.
30. **Ghi audit không lộ bí mật:** request ID, client ID an toàn, issuer/policy decision/status, không ghi token hoặc code.

**Kết luận:** **OAuth 2.0** trả lời cách một client **được ủy quyền sử dụng protected resources**; **OpenID Connect** bổ sung cơ chế **xác thực danh tính người dùng cho client** và dùng **ID token**; **JWT** là một **định dạng claims/token**, có thể được dùng cho ID token hoặc access token nhưng **không tự định nghĩa quyền truy cập hay đăng nhập**. Trong hành trình HTTP, browser có thể nhận `302` và authorization code, client đổi code bằng `POST /token` rồi nhận access token và, khi dùng OIDC, ID token; resource API mới nhận `Authorization: Bearer <ACCESS_TOKEN>` và quyết định quyền trên method/resource/tenant. **Chọn đúng token cho đúng bên nhận, xác minh đầy đủ và phân quyền tại tài nguyên** quan trọng hơn việc token trông có giống JWT hay không.
