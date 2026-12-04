# Vẽ luồng OAuth và OIDC cho một ứng dụng mẫu

Bài thực hành này yêu cầu bạn thiết kế và vẽ các luồng đăng nhập, cấp quyền và gọi API cho một ứng dụng quản lý đơn hàng. Mục tiêu là chỉ ra ai xác thực người dùng, ai cấp token, token nào được gửi đến API, API xác minh điều gì và quyền được quyết định ở đâu. Sơ đồ cần thể hiện cả luồng thành công lẫn các ranh giới bảo mật quan trọng.

OAuth 2.0 giải quyết việc **ủy quyền truy cập tài nguyên**: client xin quyền và nhận access token để gọi resource server. OpenID Connect (OIDC) bổ sung lớp **xác thực người dùng** trên OAuth 2.0: client dùng ID token đã xác minh để biết sự kiện đăng nhập gắn với subject nào tại issuer nào. Hai mục tiêu liên quan nhưng không đồng nhất. Đăng nhập người dùng bằng OIDC không làm access token tự động có quyền trên mọi API; có access token cũng không tự chứng minh người dùng đã đăng nhập qua OIDC.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài thực hành kết nối authorization code, PKCE, state, nonce, scope, access token, ID token, resource server, session, refresh và logout thành một thiết kế có thể kiểm tra. Phạm vi áp dụng cho ứng dụng web, mobile và service; các sơ đồ và ví dụ không phụ thuộc Java, Spring hay Spring Security.

## 1. Bối cảnh ứng dụng mẫu

Bạn được giao thiết kế **Order Desk**, một ứng dụng cho nhân viên xem và quản lý đơn hàng của khách hàng doanh nghiệp. Hệ thống có các thành phần sau:

| Thành phần | Vai trò | Trách nhiệm |
|---|---|---|
| Browser | Giao diện web của nhân viên | Hiển thị trang và gửi request đến BFF; không giữ client secret |
| Order Desk BFF | Backend for Frontend và OIDC relying party | Khởi tạo đăng nhập, giữ phiên web, lưu token server-side và gọi API thay browser |
| Identity Provider (OP/AS) | OpenID Provider kiêm Authorization Server | Xác thực người dùng, xử lý consent/policy và cấp code/token |
| Orders API | Resource server | Xác minh access token và quyết định quyền đọc/cập nhật đơn hàng |
| Customer API | Resource server khác | Cung cấp dữ liệu khách hàng theo audience/scope riêng |
| Fulfillment Worker | Workload nền | Gọi API giao vận bằng danh tính service, không giả danh nhân viên |
| Audit Service | Dịch vụ ghi nhận hoạt động | Nhận sự kiện audit đã được lọc dữ liệu nhạy cảm |

Nhân viên dùng browser để đăng nhập và thao tác. BFF thay mặt browser gọi Orders API và Customer API. Fulfillment Worker chạy nền để cập nhật trạng thái giao hàng. Worker có danh tính workload riêng; nó không dùng ID token của nhân viên hoặc refresh token của browser.

### Yêu cầu nghiệp vụ

- Nhân viên phải đăng nhập bằng tài khoản doanh nghiệp.
- Nhân viên có thể xem đơn hàng mà họ được phép truy cập.
- Một nhóm nhân viên được phép cập nhật trạng thái đơn hàng.
- Dữ liệu khách hàng chỉ được lấy khi nghiệp vụ cần và có quyền phù hợp.
- Fulfillment Worker được cập nhật trạng thái giao vận, không được đọc hồ sơ khách hàng ngoài phạm vi công việc.
- Khi người dùng logout, phiên web của họ phải kết thúc; quyền truy cập mới phải tuân theo trạng thái phiên/token hiện tại.

### Các giả định kỹ thuật

- BFF là confidential client vì credential được giữ ở server-side.
- BFF sử dụng Authorization Code Flow với PKCE `S256` và OIDC scope `openid`.
- Browser nhận cookie phiên của BFF; access token và refresh token được giữ server-side.
- Fulfillment Worker dùng Client Credentials Grant với client authentication phù hợp.
- Access token có thể là JWT hoặc opaque. Sơ đồ phải ghi rõ lựa chọn và cách Orders API xác minh.
- Mỗi API có resource/audience riêng; không dùng một token rộng cho mọi dịch vụ.

## 2. Nhiệm vụ của người học

Hãy tạo một bộ sơ đồ và ghi chú thiết kế cho Order Desk. Bạn cần thể hiện được:

1. Sơ đồ kiến trúc và trust boundary của Browser, BFF, OP/AS, resource servers và workload.
2. Luồng OIDC Authorization Code đăng nhập nhân viên từ lúc bắt đầu đến khi BFF tạo phiên.
3. Luồng gọi Orders API bằng access token và bước authorization ở API.
4. Luồng Client Credentials của Fulfillment Worker.
5. Luồng refresh và logout, bao gồm giới hạn thu hồi access token.
6. Các lỗi chính: state sai, PKCE verifier sai, ID token không hợp lệ, access token sai audience/scope và refresh token hết hạn hoặc bị reuse.

Với mỗi mũi tên trong sơ đồ, ghi ít nhất: **bên gửi, bên nhận, kênh front-channel/back-channel, dữ liệu hoặc credential được truyền và bên chịu trách nhiệm xác minh**. Nếu một bước không áp dụng, ghi rõ lý do.

## 3. Phân biệt OAuth 2.0 và OIDC trước khi vẽ

Điền bảng sau bằng ngôn ngữ của ứng dụng mẫu:

| Câu hỏi | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Mục tiêu | Ủy quyền client truy cập resource | Xác thực người dùng và truyền kết quả xác thực cho client |
| Credential quan trọng | Access token; có thể có refresh token | ID token cùng các thành phần OAuth cần thiết; có thể gọi UserInfo bằng access token |
| Bên nhận chính | Resource server nhận access token | OIDC client nhận và xác minh ID token |
| Phạm vi quyền | Scope/resource/audience và policy API | `openid` kích hoạt OIDC; các scope OIDC khác yêu cầu claim phù hợp |
| Điều không được suy diễn | Access token không mặc nhiên là bằng chứng đăng nhập cho client | ID token không phải access token để gọi Orders API |

Trong Order Desk, OP xác thực nhân viên và trả ID token cho BFF. BFF xác minh ID token để tạo phiên ứng dụng. BFF dùng access token dành cho Orders API khi gọi API. Orders API không dùng ID token để quyết định quyền đọc đơn hàng.

## 4. Bước 1 — Vẽ kiến trúc và trust boundary

Trước tiên vẽ các thành phần và đánh dấu vùng tin cậy. Browser là môi trường không tin cậy: người dùng có thể kiểm soát thiết bị, extension hoặc nội dung browser. BFF là backend do tổ chức vận hành. OP/AS là miền tin cậy độc lập. Orders API và Customer API phải tự xác minh token và quyền truy cập; không tin một request chỉ vì nó đi qua BFF.

```mermaid
flowchart LR
    subgraph UserZone[Thiết bị người dùng - không tin cậy]
        B[Browser]
    end
    subgraph AppZone[Miền ứng dụng Order Desk]
        F[Order Desk BFF]
        A[Audit Service]
    end
    subgraph IdentityZone[Miền danh tính]
        OP[OIDC Provider / Authorization Server]
    end
    subgraph ResourceZone[Miền API]
        O[Orders API]
        C[Customer API]
    end
    subgraph WorkloadZone[Miền workload]
        W[Fulfillment Worker]
    end
    B <-->|HTTPS: app session cookie| F
    B <-->|Browser redirect: authorization request/response| OP
    F <-->|Back-channel HTTPS: code/token/refresh| OP
    F -->|Access token for orders audience| O
    F -->|Access token for customer audience| C
    W <-->|Client authentication and access token| OP
    W -->|Access token for fulfillment API| O
    F -->|Audited business event| A
    O -->|Audit event| A
```

### Ghi chú bắt buộc trên sơ đồ

- Browser không chứa client secret hoặc private key dùng chung của BFF.
- Browser giữ session cookie của BFF; cookie cần `Secure`, `HttpOnly`, `SameSite` phù hợp và có CSRF protection.
- BFF giữ token server-side, giới hạn quyền truy cập token store và không trả refresh token cho browser.
- BFF dùng access token đúng audience cho từng API.
- Resource server xác minh token và kiểm tra quyền trên từng tài nguyên.
- Fulfillment Worker có client registration và quyền riêng, không dùng danh tính người dùng.
- Mọi kênh giữa các thành phần dùng TLS; back-channel có xác thực client khi endpoint yêu cầu.

## 5. Bước 2 — Vẽ OIDC Authorization Code Flow cho browser và BFF

BFF là OIDC client. Khi nhân viên chọn “Đăng nhập”, BFF tạo một transaction mới gồm `state`, `nonce`, `code_verifier` và `code_challenge`. BFF lưu transaction ở server-side, sau đó trả redirect để browser đến authorization endpoint của OP.

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant B as Browser
    participant F as Order Desk BFF
    participant OP as OIDC Provider / AS
    U->>B: Mở Order Desk và chọn đăng nhập
    B->>F: GET /login
    F->>F: Sinh state, nonce, code_verifier
    F->>F: Tính code_challenge = S256(verifier)
    F->>F: Lưu login transaction có TTL
    F-->>B: 302 đến authorization endpoint
    B->>OP: Authorization request (front-channel)
    OP->>U: Đăng nhập/MFA/consent theo policy
    U->>OP: Hoàn tất xác thực
    OP-->>B: Redirect callback với code + state
    B->>F: GET /oidc/callback?code=...&state=...
    F->>F: Kiểm tra state và transaction one-time
    F->>OP: POST /token với code + verifier (back-channel)
    OP->>OP: Kiểm tra code, client, redirect URI, PKCE
    OP-->>F: ID token + access token (+ refresh token nếu được cấp)
    F->>F: Xác minh ID token và nonce
    F->>F: Tạo RP session, lưu token server-side
    F-->>B: Set-Cookie session; redirect vào ứng dụng
```

### Authorization request minh họa

```http
GET /authorize?
  response_type=code&
  client_id=order-desk-bff&
  redirect_uri=https%3A%2F%2Forders.example.org%2Foidc%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

Đây là ví dụ rút gọn. Nếu triển khai dùng PAR/JAR, request có thể được đẩy qua back-channel hoặc đóng gói thành Request Object theo profile. Không đưa client secret, access token hay refresh token vào authorization URL.

### Token request minh họa

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: CLIENT_AUTHENTICATION

grant_type=authorization_code&
client_id=order-desk-bff&
code=REDACTED_AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Forders.example.org%2Foidc%2Fcallback&
code_verifier=REDACTED_ORIGINAL_VERIFIER
```

`CLIENT_AUTHENTICATION` là placeholder cho phương thức đã đăng ký, ví dụ `private_key_jwt`, mTLS hoặc client secret được giữ ở server-side. Không sao chép literal placeholder này vào request thật.

## 6. Bước 3 — Ghi rõ trách nhiệm xác minh ID token

Sau token response, BFF không được chỉ decode payload rồi tin các claim. BFF phải xác minh ID token theo OIDC Core và cấu hình issuer tin cậy.

| Kiểm tra | Điều cần xác minh | Nếu thất bại |
|---|---|---|
| Chữ ký | Chữ ký hợp lệ bằng khóa tin cậy từ JWKS của issuer đã cấu hình | Từ chối đăng nhập |
| `iss` | Khớp chính xác issuer mong đợi | Từ chối token từ issuer khác |
| `aud` | Chứa client ID của BFF; xử lý `azp` khi áp dụng | Từ chối token không dành cho client |
| `exp` | Token chưa hết hạn theo clock-skew policy | Từ chối và không tạo phiên |
| `iat` | Thời điểm phát hành hợp lệ theo policy | Từ chối token bất thường |
| `nonce` | Khớp nonce của transaction đang chờ | Từ chối ID token bị gắn nhầm/replay |
| `sub` | Có giá trị và được hiểu trong namespace của issuer | Không liên kết bằng email đơn lẻ |

Ví dụ payload ID token đã redacted:

```json
{
  "iss": "https://id.example.org",
  "sub": "employee-1042",
  "aud": "order-desk-bff",
  "iat": 1796374800,
  "exp": 1796375400,
  "nonce": "RANDOM_NONCE_FROM_LOGIN_TRANSACTION",
  "email": "staff@example.org",
  "email_verified": true
}
```

ID token xác nhận thông tin xác thực theo issuer. BFF nên định danh người dùng bằng `(iss, sub)`. Email là thuộc tính hồ sơ, không phải khóa liên kết bền vững và không tự chứng minh người dùng có quyền truy cập mọi đơn hàng.

## 7. Bước 4 — Vẽ luồng gọi Orders API

Sau khi xác minh ID token, BFF tạo phiên cục bộ và dùng access token dành cho Orders API để gọi API. Browser chỉ gửi session cookie của BFF; token OAuth không cần xuất hiện trong JavaScript/browser storage.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Order Desk BFF
    participant O as Orders API
    B->>F: GET /orders với session cookie
    F->>F: Xác minh RP session và CSRF nếu là request thay đổi dữ liệu
    F->>F: Lấy access token dành cho Orders API
    F->>O: GET /orders Authorization: Bearer access_token
    O->>O: Xác minh issuer, chữ ký/introspection, audience, exp
    O->>O: Kiểm tra scope và quyền trên từng order
    O-->>F: Chỉ trả các order được phép
    F-->>B: Render/JSON response theo session
```

Nếu hệ thống dùng DPoP-bound access token, BFF phải gửi proof phù hợp và resource server phải xác minh proof cùng token. Nếu dùng opaque token, Orders API có thể introspect với AS. Ghi rõ lựa chọn trong sơ đồ; không vẽ một token vừa JWT vừa opaque.

### Ví dụ access token dành cho Orders API

```json
{
  "iss": "https://id.example.org",
  "sub": "employee-1042",
  "aud": "https://api.example.org/orders",
  "scope": "orders.read orders.update",
  "client_id": "order-desk-bff",
  "exp": 1796375400
}
```

Payload chỉ minh họa. API cần xác minh access token theo profile thực tế. Nếu token JWT theo RFC 9068, cần tuân thủ JWT access token profile; nếu opaque, dùng introspection hoặc cơ chế được AS công bố. Không suy ra `aud` hoặc claim format chỉ từ ví dụ.

### Scope không thay thế authorization nghiệp vụ

`orders.read` có thể cho phép client gọi chức năng đọc đơn hàng, nhưng API vẫn cần kiểm tra người dùng có quyền xem **đơn hàng cụ thể** hay không. Ví dụ nhân viên thuộc tenant A không được xem đơn hàng tenant B chỉ vì access token có `orders.read`.

API cần kiểm tra tối thiểu:

- Issuer và audience đúng.
- Token còn hiệu lực và đúng loại.
- Scope/permission cho operation.
- Subject/actor và tenant context đáng tin cậy.
- Quyền sở hữu, quan hệ nhân viên/khách hàng và policy trên object.
- Trạng thái đơn hàng và quy tắc nghiệp vụ.

## 8. Bước 5 — Vẽ luồng Client Credentials cho Fulfillment Worker

Fulfillment Worker là workload chạy nền, không có người dùng tương tác. Nó dùng Client Credentials Grant để xin access token cho chính workload. Luồng này là OAuth authorization; không cần ID token vì không thực hiện đăng nhập người dùng qua OIDC.

```mermaid
sequenceDiagram
    participant W as Fulfillment Worker
    participant AS as Authorization Server
    participant O as Orders/Fulfillment API
    W->>AS: POST /token với grant_type=client_credentials
    Note over W,AS: Client authentication bằng private_key_jwt hoặc mTLS
    AS->>AS: Xác minh client, scope và resource policy
    AS-->>W: Access token cho fulfillment API
    W->>O: PATCH shipment status với access token
    O->>O: Xác minh issuer, audience, scope và workload identity
    O->>O: Kiểm tra shipment thuộc phạm vi worker
    O-->>W: Kết quả cập nhật
```

Ví dụ request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: CLIENT_AUTHENTICATION

grant_type=client_credentials&
scope=fulfillment.status.write
```

Worker không dùng refresh token như một phiên người dùng; khi access token hết hạn, workload có thể xin token mới bằng client authentication theo policy. Không nhúng secret dài hạn vào image/container; dùng workload identity, secret manager, KMS hoặc mTLS theo kiến trúc.

## 9. Bước 6 — Thiết kế scope, resource và audience

Scope mô tả quyền client xin từ AS. Resource/audience xác định API nhận token. Hai yếu tố cần được thiết kế cùng nhau.

| Client | Resource | Scope ví dụ | Ý nghĩa |
|---|---|---|---|
| Order Desk BFF | Orders API | `orders.read` | Đọc đơn hàng mà người dùng được phép xem |
| Order Desk BFF | Orders API | `orders.update` | Yêu cầu cập nhật trạng thái đơn hàng theo policy |
| Order Desk BFF | Customer API | `customers.read` | Đọc thông tin khách hàng theo nghiệp vụ |
| Fulfillment Worker | Fulfillment API | `fulfillment.status.write` | Ghi trạng thái giao vận trong phạm vi workload |

Không cấp `customers.read` cho Fulfillment Worker nếu worker không cần dữ liệu khách hàng. Không dùng scope như `admin` cho mọi thao tác. Nếu AS hỗ trợ Resource Indicators (RFC 8707), client có thể chỉ rõ resource; cách truyền resource phải theo cấu hình/provider.

## 10. Bước 7 — Vẽ refresh và xử lý access token hết hạn

Nếu AS cấp refresh token cho BFF, BFF lưu nó server-side và dùng để xin access token mới. Với refresh token rotation, mỗi lần refresh thành công có thể trả successor; BFF phải cập nhật successor nguyên tử và tránh nhiều request đồng thời dùng cùng predecessor.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Orders API
    B->>F: Request với RP session cookie
    F->>F: Access token sắp hết hạn
    F->>AS: Refresh token grant (back-channel)
    AS->>AS: Kiểm tra grant, rotation và policy
    AS-->>F: Access token mới + refresh token successor nếu có
    F->>F: Lưu token mới nguyên tử
    F->>API: Gọi API với access token mới
    API-->>F: Response
    F-->>B: Response
```

Nếu refresh trả `invalid_grant`, BFF không retry vô hạn token cũ. Kiểm tra idle/absolute lifetime, revocation, reuse detection, token store và refresh concurrency. Nếu grant không còn hợp lệ, yêu cầu người dùng xác thực lại theo policy.

Không phải client nào cũng nên có refresh token. Với BFF, token có thể được bảo vệ server-side; với SPA trực tiếp, rủi ro XSS và browser storage cần được đánh giá riêng. Access token nên có lifetime phù hợp, audience hẹp và scope tối thiểu.

## 11. Bước 8 — Vẽ logout và thu hồi

Logout tại Order Desk cần kết thúc RP session ở BFF. Nếu policy yêu cầu, BFF có thể gọi revocation endpoint để thu hồi refresh token/grant và điều hướng browser đến OP logout endpoint để kết thúc phiên SSO.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server / OP
    participant API as Orders API
    B->>F: POST /logout với session cookie + CSRF token
    F->>F: Vô hiệu hóa RP session server-side
    F->>AS: Revoke refresh token nếu policy yêu cầu
    AS-->>F: Revocation response
    F-->>B: Xóa cookie và redirect theo logout flow
    B->>AS: OP end-session endpoint nếu được cấu hình
    AS-->>B: Kết thúc OP session/redirect về ứng dụng
    Note over API: JWT access token có thể còn hợp lệ đến exp nếu API không kiểm tra trạng thái
```

Phải ghi rõ giới hạn: xóa cookie không tự động thu hồi OP session; thu hồi refresh token không luôn vô hiệu hóa access token JWT đã phát hành; logout một RP không nhất thiết logout các RP khác. Nếu cần thu hồi nhanh, cân nhắc introspection, denylist/session state, event propagation hoặc access token lifetime ngắn.

## 12. Nhánh mobile: thay browser/BFF bằng native client

Nếu Order Desk có ứng dụng mobile native, không nhúng trang đăng nhập trong embedded webview do ứng dụng kiểm soát. Native app dùng external user-agent/system browser và Authorization Code Flow với PKCE `S256`.

```mermaid
sequenceDiagram
    participant M as Mobile App (public client)
    participant BR as System Browser
    participant OP as OIDC Provider / AS
    participant API as Orders API
    M->>M: Tạo state, nonce, verifier và challenge
    M->>BR: Mở authorization request
    BR->>OP: Front-channel authorization
    OP-->>BR: Callback redirect với code + state
    BR-->>M: App Link/Universal Link/custom URI callback
    M->>M: Kiểm tra state và transaction
    M->>OP: Token request với code + verifier
    OP-->>M: ID token + access token
    M->>M: Xác minh ID token; lưu token an toàn
    M->>API: API request với access token đúng audience
    API-->>M: Response theo scope và object policy
```

Native app là public client: không nhúng client secret. Redirect URI cần đăng ký chính xác; ưu tiên claimed HTTPS link khi nền tảng hỗ trợ. PKCE bảo vệ code interception, state liên kết callback với transaction và nonce liên kết ID token với request OIDC. Các biện pháp này không thay thế nhau.

## 13. Tạo bộ sơ đồ hoàn chỉnh

Hãy nộp ít nhất bốn sơ đồ:

| Sơ đồ | Nội dung phải thể hiện |
|---|---|
| A. Architecture/trust boundary | Browser, BFF, OP/AS, APIs, worker, vùng tin cậy và loại credential giữa các vùng |
| B. User login | Authorization Code + PKCE, state, nonce, callback, token exchange và ID token validation |
| C. API authorization | Access token đúng audience, token validation, scope và object-level authorization |
| D. Lifecycle | Refresh rotation, RP/OP logout, revocation và giới hạn access token còn hiệu lực |

Nếu có mobile hoặc workload, bổ sung sơ đồ native external browser và Client Credentials. Mỗi sơ đồ cần có chú giải ký hiệu:

- Mũi tên browser redirect là front-channel.
- Mũi tên server-to-server là back-channel.
- Authorization code chỉ đi qua callback và token endpoint.
- Access token chỉ đi đến resource server có audience phù hợp.
- ID token đi đến OIDC client để xác minh đăng nhập.
- Refresh token chỉ đi đến token endpoint.
- Session cookie chỉ dùng cho phiên giữa browser và BFF.

## 14. Bảng kiểm kê thông điệp trong luồng

Điền bảng này cho mỗi mũi tên quan trọng trong sơ đồ:

| Bước | Sender → Receiver | Kênh | Dữ liệu/credential | Bên xác minh |
|---|---|---|---|---|
| Mở login | Browser → BFF | HTTPS | Request bắt đầu đăng nhập | BFF |
| Authorization request | Browser → OP/AS | Front-channel redirect | `client_id`, `redirect_uri`, scope, state, nonce, PKCE challenge | OP/AS |
| Callback | OP → Browser → BFF | Front-channel redirect | Code và state hoặc error | BFF kiểm tra state/transaction |
| Token exchange | BFF → AS | Back-channel HTTPS | Code, verifier, client authentication | AS |
| Token response | AS → BFF | Back-channel HTTPS | ID token, access token, refresh token nếu cấp | BFF xác minh ID token và lưu token an toàn |
| API request | BFF → Orders API | Back-channel HTTPS | Access token dành cho Orders API | Orders API |
| Refresh | BFF → AS | Back-channel HTTPS | Refresh token | AS |
| Logout/revoke | BFF → AS/OP | Back-channel hoặc browser redirect | Revocation request/end-session request | AS/OP và BFF |
| Workload token | Worker → AS | Back-channel HTTPS | Client authentication, Client Credentials grant | AS |

Không đưa secret/token thật vào bảng. Dùng tên loại credential hoặc giá trị giả đã redacted.

## 15. Những nhánh lỗi cần vẽ hoặc ghi chú

Một sơ đồ chỉ có happy path chưa đủ để review bảo mật. Ít nhất cần ghi cách xử lý các tình huống sau:

| Lỗi | Điểm phát hiện | Hành vi mong đợi |
|---|---|---|
| State thiếu/sai | BFF callback handler | Từ chối callback, không đổi code |
| Callback được gửi hai lần | BFF transaction store | Chỉ một handler được đổi code |
| PKCE verifier sai | AS token endpoint | Từ chối, không phát token |
| Code hết hạn/đã dùng | AS token endpoint | Từ chối; tạo authorization transaction mới nếu cần |
| ID token sai chữ ký/issuer/audience/nonce | BFF OIDC validation | Không tạo RP session |
| Access token sai audience/hết hạn | Resource server | Từ chối request |
| Scope thiếu | Resource server | Từ chối operation theo policy |
| User không sở hữu order | Orders API | Từ chối object access dù scope đúng |
| Refresh token hết hạn/revoked/reused | AS token endpoint | Dừng refresh, yêu cầu xác thực lại khi cần |
| Logout khi OP không sẵn sàng | BFF | Hoàn tất local logout; ghi nhận giới hạn OP logout/revocation |
| API không truy cập được introspection | Resource server | Áp dụng fail policy đã thiết kế, không bỏ xác minh |

## 16. Bài tập thiết kế bổ sung

Sau khi vẽ luồng cơ bản, trả lời các câu hỏi sau bằng chính sơ đồ của bạn:

1. Nếu browser bị XSS, attacker có thể lấy những credential nào? Thiết kế BFF giảm rủi ro gì và không giải quyết rủi ro gì?
2. Nếu authorization code bị chặn ở callback, PKCE bảo vệ điều gì? State bảo vệ điều gì?
3. Nếu ID token có chữ ký hợp lệ nhưng `aud` không phải client ID của BFF, BFF xử lý thế nào?
4. Nếu access token có scope `orders.read` nhưng audience là Customer API, Orders API có chấp nhận không? Vì sao?
5. Nếu scope đúng nhưng nhân viên thuộc tenant A yêu cầu đơn hàng của tenant B, API cần kiểm tra gì?
6. Nếu refresh token rotation thành công nhưng response bị mất, BFF có được retry token cũ không? Cần kiểm tra gì?
7. Khi logout, thành phần nào xóa RP session, thành phần nào kết thúc OP session và thành phần nào thu hồi grant?
8. Nếu access token là JWT tự chứa, vì sao revocation có thể không có hiệu lực tức thì?
9. Vì sao Fulfillment Worker dùng Client Credentials và không nhận ID token của nhân viên?
10. Nếu thêm mobile app, tại sao phải dùng external user-agent và PKCE?

## 17. Sản phẩm đầu ra cần nộp

Một bản thiết kế hoàn chỉnh nên có:

- Bốn sơ đồ tối thiểu theo mục 13, định dạng Mermaid, UML sequence hoặc công cụ vẽ tương đương.
- Bảng thành phần và trust boundary.
- Bảng scope/resource/audience.
- Bảng thông điệp theo sender, receiver, channel, credential và verifier.
- Mô tả ID token validation và access token validation.
- Chính sách session, refresh, logout và revocation.
- Ít nhất tám nhánh lỗi từ mục 15.
- Trả lời mười câu hỏi thiết kế ở mục 16.
- Danh sách giả định, quyết định còn mở và rủi ro cần xác nhận với nhà cung cấp IdP.

### Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Phân biệt OAuth/OIDC | Nêu đúng access token và ID token có mục đích/bên nhận khác nhau |
| Luồng đăng nhập | Thể hiện code flow, PKCE, state, nonce, callback và token exchange |
| Token validation | Có chữ ký/issuer/audience/time/nonce cho ID token; có issuer/audience/time/type cho access token theo profile |
| API authorization | Có scope và kiểm tra quyền trên object/tenant |
| Client type | Phân biệt BFF confidential client, native public client và workload |
| Lifecycle | Có refresh, rotation, logout và giới hạn revocation |
| Trust boundary | Không đặt client secret/token server-side vào browser; không tin header/identity từ client |
| Error handling | Có negative path và không retry mù one-time credential |
| Tính nhất quán | Các audience/scope/redirect/issuer giữa sơ đồ và bảng không mâu thuẫn |

## 18. Checklist review trước khi chốt sơ đồ

- [ ] Đã xác định vai trò client, AS/OP và resource server.
- [ ] Đã đánh dấu browser là môi trường không tin cậy và BFF là confidential client.
- [ ] Đã phân biệt OAuth authorization với OIDC authentication.
- [ ] Đã vẽ Authorization Code Flow và token exchange qua back-channel.
- [ ] Đã thể hiện PKCE `S256`, state và nonce với mục đích riêng.
- [ ] Đã chỉ rõ ai xác minh ID token và những claim nào được kiểm tra.
- [ ] Đã chỉ rõ access token dành cho API/audience nào.
- [ ] Đã thể hiện API xác minh token, scope và quyền trên object/tenant.
- [ ] Đã tách session cookie khỏi OAuth token.
- [ ] Đã thiết kế refresh token rotation/concurrency nếu refresh token được cấp.
- [ ] Đã ghi giới hạn logout và revocation đối với JWT tự chứa.
- [ ] Đã tách Client Credentials của workload khỏi đăng nhập người dùng.
- [ ] Đã có nhánh lỗi state, PKCE, code replay/expiry, token validation và authorization.
- [ ] Đã ghi TLS, CSRF, XSS, secret storage và logging redaction ở nơi phù hợp.
- [ ] Đã kiểm tra sơ đồ không gửi ID token đến API hoặc refresh token đến resource server.

## 19. Tài liệu chuẩn để đối chiếu

- **OAuth 2.0 – RFC 6749:** authorization framework, Authorization Code Grant, Client Credentials và refresh token.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** ràng buộc authorization code với client khởi tạo giao dịch.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo mật OAuth hiện hành.
- **OpenID Connect Core 1.0:** ID token, authentication request, nonce, UserInfo và xác minh danh tính.
- **OAuth 2.0 for Native Apps – RFC 8252:** external user-agent và Authorization Code + PKCE cho ứng dụng native.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** profile access token dạng JWT.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi token.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái opaque token.
- **OAuth 2.0 Resource Indicators – RFC 8707:** chỉ rõ resource server nhận token.
- **OpenID Connect RP-Initiated Logout 1.0:** RP khởi tạo logout tại OP.

## 20. Kết quả mong đợi

Khi hoàn thành, người học có thể trình bày một luồng end-to-end mà không nhầm lẫn giữa đăng nhập và cấp quyền: OP xác thực người dùng; OIDC client xác minh ID token; client dùng access token đúng audience để gọi resource server; resource server tự xác minh token và quyền nghiệp vụ. Bản vẽ cũng phải cho thấy PKCE bảo vệ code, state liên kết callback, nonce liên kết ID token, refresh duy trì grant và logout/revocation có giới hạn theo từng loại phiên/token.

Một thiết kế tốt không chỉ có mũi tên “login thành công”. Nó chỉ rõ dữ liệu nào đi qua browser, credential nào chỉ ở server-side, bên nào xác minh từng token và API nào chịu trách nhiệm quyết định quyền trên tài nguyên. Khi các trách nhiệm đó được thể hiện rõ, nhóm phát triển và vận hành có thể review, kiểm thử và triển khai OAuth/OIDC nhất quán trên web, mobile và service.
