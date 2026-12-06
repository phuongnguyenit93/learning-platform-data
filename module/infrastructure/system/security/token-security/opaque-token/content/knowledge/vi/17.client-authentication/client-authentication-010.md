# Lỗi xác thực client trong OAuth 2.0

## 1. Lỗi xác thực client là gì?

Trong OAuth 2.0, **Client** là ứng dụng hoặc dịch vụ yêu cầu Authorization Server (AS) cấp token. Khi một Client thuộc loại phải xác thực tại token endpoint, AS cần kiểm tra rằng bên đang gửi request **thực sự sở hữu thông tin xác thực đã đăng ký** — ví dụ client secret, khóa riêng tương ứng public key hoặc chứng chỉ mTLS. Nếu kiểm tra thất bại, AS từ chối request; một mã lỗi điển hình là **`invalid_client`**.

Ví dụ backend `report-worker` đang xin **opaque access token** theo `client_credentials`. Đột nhiên token endpoint trả HTTP `401` vì secret của Client đã bị xoay nhưng service còn dùng secret cũ. Đây là **lỗi xác thực Client với AS**, không phải bằng chứng một access token cụ thể đã bị thu hồi.

Cần tách ngay ba câu hỏi:

1. **Client authentication:** AS có xác thực được ứng dụng/dịch vụ yêu cầu token không?
2. **Grant authorization:** Client đã được xác thực hoặc nhận diện có được phép dùng grant type, xin scope và audience đó không?
3. **Access token validation:** Resource Server (RS) có chấp nhận access token được trình khi gọi API hay không?

Ba lớp này có những mã lỗi, HTTP status, nguyên nhân và cách xử lý khác nhau. Một hệ thống an toàn **không được thử bỏ xác thực Client, dùng Client ID làm mật khẩu hoặc tự cho qua introspection** khi gặp lỗi `invalid_client`.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, mối liên hệ là: AS cấp opaque access token sau khi hoàn tất các điều kiện OAuth; RS xác minh token qua **introspection** và kiểm scope, audience, thời hạn, revocation, cache. Nếu chính **RS không xác thực được với introspection endpoint**, lỗi này cũng cần được phân loại như **lỗi xác thực của bên gọi AS**, chứ không được nhầm với `active=false` của access token mà người dùng gửi đến API.

> **Nguyên tắc:** `invalid_client` nghĩa là **Client authentication thất bại hoặc không được AS chấp nhận** tại endpoint đang gọi. Nó **không đồng nghĩa** với `invalid_token` tại RS, `invalid_grant` của authorization code/refresh token, hay `insufficient_scope` khi Client thiếu quyền gọi API.

## 2. Các bên liên quan và vị trí phát sinh lỗi

| Thành phần | Vai trò | Lỗi liên quan |
|---|---|---|
| **Client** | Ứng dụng web, mobile, backend hoặc batch service tham gia OAuth. | Gửi sai credential, dùng phương thức xác thực không được đăng ký, thiếu cấu hình. |
| **Authorization Server** | Xác thực Client khi cần, kiểm grant, scope/audience, cấp token, bảo vệ introspection. | Trả `invalid_client` và lỗi giao thức phù hợp; bảo vệ thông tin về Client. |
| **Token endpoint** | Nhận grant và phát access token/refresh token. | `invalid_client`, `invalid_grant`, `unauthorized_client`, `invalid_scope`... |
| **Introspection endpoint** | Nhận token từ RS/bên được phép và trả `active` cùng metadata theo RFC 7662. | Có thể từ chối **xác thực RS như một Client của endpoint**, khác với token inactive. |
| **Resource Server** | Xác minh opaque token qua introspection, kiểm audience/scope/thời hạn và policy dữ liệu. | Trả `401 invalid_token` hoặc `403 insufficient_scope` cho request API; lỗi AS có thể dẫn đến `5xx` khi không thể xác minh. |
| **Identity/secret/key infrastructure** | Lưu secret, private key, certificate và chính sách xoay vòng. | Có thể làm Client authentication lỗi vì secret cũ, khóa sai, cert hết hạn hoặc issuer config lệch. |

### 2.1. Luồng Client Credentials bình thường

```mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: POST /token + client authentication + grant
    AS->>AS: Xác thực Client và kiểm grant/scope/audience
    AS-->>C: 200 + opaque access token
    C->>RS: Request với Bearer access token
    RS->>AS: Introspection đã xác thực bằng credential RS
    AS-->>RS: active=true + metadata được phép
    RS->>RS: Kiểm audience, scope, hạn và quyền nghiệp vụ
    RS-->>C: API response theo quyết định
```

Nếu Client authentication **thất bại ở token endpoint**, Client không nhận access token mới. Nếu **RS authentication thất bại ở introspection endpoint**, RS không nhận được bằng chứng đáng tin về access token mà nó đang kiểm. Hai sự cố có thể biểu hiện bằng HTTP `401` từ AS, nhưng xảy ra ở **các giao diện và bên gọi khác nhau**.

## 3. Client authentication và Client identification không giống nhau

### 3.1. Confidential client

**Confidential Client** có khả năng giữ thông tin xác thực bí mật trong môi trường được kiểm soát. Ví dụ: backend service giữ client secret ở secret manager, hoặc lưu khóa riêng phục vụ `private_key_jwt`. AS có thể yêu cầu Client xác thực tại token endpoint bằng một phương thức đã đăng ký.

`client_id` chỉ **định danh** Client; riêng giá trị đó **không chứng minh** người gửi request sở hữu Client. Một request chứa `client_id=report-worker` nhưng không có bằng chứng xác thực hợp lệ có thể bị từ chối `invalid_client` nếu Client phải xác thực.

### 3.2. Public client

**Public Client** như ứng dụng chạy trong trình duyệt hoặc mobile app **không có cách giữ một static client secret an toàn như confidential backend**. Trong Authorization Code flow, public client thường sử dụng **PKCE** và định danh `client_id` tại token endpoint, theo profile AS hỗ trợ.

**PKCE không phải Client authentication bằng client secret**. PKCE chứng minh bên đổi authorization code biết `code_verifier` gắn với authorization request, giúp giảm nguy cơ code interception/injection; nó không biến mã frontend thành một confidential client.

Ví dụ với public Client, việc không gửi `Authorization: Basic ...` có thể **hoàn toàn đúng**. Nếu AS cấu hình Client đó là confidential rồi đòi secret không tồn tại, sự cố là **mismatch giữa loại Client, đăng ký và phương thức token endpoint**, không phải lý do nhét một client secret vào JavaScript bundle.

### 3.3. Phân biệt bằng bảng

| Thuộc tính | Confidential Client | Public Client |
|---|---|---|
| Có thể giữ shared secret/khóa riêng an toàn? | Có, khi triển khai đúng hạ tầng. | Không được giả định có thể giữ secret không lộ. |
| Có Client authentication tại token endpoint? | Thường có, theo phương thức đã đăng ký. | Thường được nhận diện bằng `client_id`, không dùng shared secret dài hạn để chứng minh Client. |
| PKCE có vai trò gì? | Nên/được yêu cầu trong Authorization Code theo profile hiện đại. | Rất quan trọng để ràng buộc authorization code, nhưng không thay Client authentication. |
| Lỗi thường gặp | Sai secret, key/cert, authentication method, tenant/endpoint. | Cấu hình nhầm confidential, sai `client_id`, `code_verifier`, `redirect_uri` hoặc authorization code. |
| Có thể xin mọi scope không? | Không; vẫn chịu client registration và policy. | Không; vẫn chịu client registration, user consent và policy. |

**Không sử dụng loại Client làm cách bỏ qua quyền.** Xác thực Client chỉ là một điều kiện; AS còn kiểm grant type, redirect URI khi áp dụng, scope, audience, sự đồng ý và chính sách rủi ro.

## 4. Các lỗi OAuth dễ bị nhầm với `invalid_client`

### 4.1. Bảng phân biệt quan trọng

| Mã lỗi | Vị trí phổ biến | Nội dung và nguyên nhân tiêu biểu |
|---|---|---|
| **`invalid_client`** | Token endpoint, theo RFC 6749 mục 5.2 | Client authentication thất bại: Client không được nhận biết, thiếu credential khi phải xác thực, credential sai, hoặc phương thức xác thực không được hỗ trợ. |
| **`unauthorized_client`** | Authorization/token endpoint | Client được nhận diện/xác thực nhưng **không được phép dùng grant type** hoặc cách cấp quyền yêu cầu. |
| **`invalid_grant`** | Token endpoint | Authorization code/refresh token/grant không hợp lệ, hết hạn, bị thu hồi, không khớp Client hoặc redirect URI, hoặc bị sử dụng lại. |
| **`invalid_request`** | OAuth endpoint | Thiếu/sai định dạng tham số bắt buộc, lặp tham số, nhiều cơ chế authentication không hợp lệ hoặc request malformed. |
| **`invalid_scope`** | Authorization/token endpoint | Scope không biết, không hợp lệ, vượt phạm vi được phép hoặc có vấn đề về yêu cầu scope theo profile. |
| **`unsupported_grant_type`** | Token endpoint | AS không hỗ trợ giá trị `grant_type` mà Client yêu cầu. |
| **`access_denied`** | Authorization endpoint | Resource Owner hoặc AS từ chối ủy quyền trong authorization flow, không phải lỗi chứng minh Client tại token endpoint. |
| **`invalid_token`** | RS qua Bearer challenge, RFC 6750 | Access token thiếu, hết hạn, bị thu hồi, không hợp lệ hoặc không được RS này chấp nhận. |
| **`insufficient_scope`** | RS qua Bearer challenge, RFC 6750 | Access token đã được chấp nhận nhưng không có scope cần cho API. |

Vị trí báo lỗi và profile cụ thể rất quan trọng. Một Client có thể gặp nhiều lỗi nối tiếp nhau trong cùng một sự cố tích hợp; không nên sửa theo **chữ `401`** mà không xem request đang gửi đến **endpoint nào**.

### 4.2. Ví dụ phân biệt lỗi

**Ví dụ A:** `report-worker` gửi sai client secret đến token endpoint. AS trả `invalid_client`.

**Ví dụ B:** secret đúng, Client đã được AS xác thực, nhưng chỉ được dùng `authorization_code` mà lại xin `client_credentials`. AS có thể trả `unauthorized_client` theo RFC 6749.

**Ví dụ C:** Client auth đúng, nhưng refresh token đã bị thu hồi hoặc authorization code được dùng lần thứ hai. Token endpoint có thể trả `invalid_grant`.

**Ví dụ D:** Client được cấp access token cho Tasks API; Client gửi nó tới Billing API. Billing API có thể trả `401 invalid_token` do sai audience, **không phải `invalid_client`**.

**Ví dụ E:** RS introspection request mang credential đã hết hạn. AS trả HTTP `401` cho **RS**. RS chưa xác minh được bearer token của Client nên phải **fail closed**, không suy ra bearer token đã bị thu hồi.

## 5. HTTP response cho lỗi xác thực Client tại token endpoint

### 5.1. `invalid_client` trong RFC 6749

Theo RFC 6749 mục 5.2, khi token endpoint không chấp nhận Client authentication, AS có thể trả một JSON error response chứa `error=invalid_client`. **Mã HTTP không phải lúc nào cũng cố định là 401**.

Quy tắc quan trọng của tiêu chuẩn:

- Với token endpoint error nói chung, HTTP `400 Bad Request` là cách phản hồi thường thấy.
- Đối với `invalid_client`, AS **có thể** dùng HTTP `401 Unauthorized` để chỉ ra các sơ đồ HTTP authentication được hỗ trợ.
- **Nếu Client đã thử xác thực bằng HTTP `Authorization` request header, AS phải trả HTTP `401` và có `WWW-Authenticate` phù hợp với authentication scheme mà Client sử dụng**, theo RFC 6749.
- Token/error response nhạy cảm cần chống cache, ví dụ `Cache-Control: no-store` và `Pragma: no-cache` theo yêu cầu token endpoint.

Ví dụ confidential Client dùng **HTTP Basic** nhưng secret sai:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-cua-client-credential-minh-hoa>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=tasks%3Aread
```

AS có thể phản hồi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

Các giá trị Client credential chỉ là placeholder. Trong môi trường thật, mã hóa HTTP Basic phải tuân đúng giao thức và cấu trúc OAuth, không tự gắn secret thô vào URL.

### 5.2. Khi HTTP `400` có thể xảy ra

Một request có phương thức xác thực không nằm trong HTTP Authorization header hoặc một cấu hình khác có thể khiến AS trả `400` với `invalid_client` theo triển khai/profile hợp lệ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

**Không nên khẳng định “`invalid_client` luôn là HTTP 401”**. Để xử lý đúng, Client nên đọc **OAuth error code**, HTTP status và ngữ cảnh phương thức authentication đã sử dụng. Provider có thể bổ sung `error_description`, nhưng không nên tin rằng description sẽ tiết lộ đầy đủ lý do.

### 5.3. `error_description` và thông tin nhạy cảm

Một response lỗi có thể có:

```json
{
  "error": "invalid_client",
  "error_description": "Client authentication failed"
}
```

Đây là **mô tả an toàn**. AS không nên tiết lộ cho bên gọi chưa xác thực rằng Client ID có tồn tại không, secret dài bao nhiêu, chứng chỉ có subject nào, hoặc cấu hình khóa riêng đang sai ở đâu. Chi tiết phục vụ điều tra nên được ghi vào **audit nội bộ có kiểm soát quyền**, không đưa nguyên ra response cho Client ngoài.

## 6. Các phương thức Client authentication và lỗi đặc thù

Không có một kiểu client credential duy nhất cho mọi hệ thống. Phương thức phải được **AS hỗ trợ**, đăng ký phù hợp với Client và được dùng nhất quán tại đúng endpoint.

### 6.1. `client_secret_basic`

Confidential Client gửi thông tin xác thực qua HTTP Basic `Authorization` header ở token endpoint.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Các nguyên nhân phổ biến gây lỗi:

- Secret sai, đã hết hiệu lực hoặc chưa được triển khai ở service.
- Lấy nhầm secret của môi trường staging cho production.
- `client_id` không khớp secret, có ký tự đặc biệt và được encode không đúng quy tắc.
- Gateway/proxy vô tình loại bỏ header `Authorization`.
- Provider chỉ cho Client dùng phương thức khác, ví dụ `private_key_jwt` hoặc mTLS.
- Client gửi thêm credential ở request body, tạo request có **nhiều phương thức xác thực** không hợp lệ.

**RFC 6749 mục 2.3.1:** khi dùng HTTP Basic với client password, Client ID và secret cần được mã hóa bằng `application/x-www-form-urlencoded` theo đặc tả trước khi tạo credential Basic. Lỗi encoding có thể khiến mật khẩu đúng về mặt ký tự nhưng request vẫn không xác thực được.

### 6.2. `client_secret_post`

Một số AS hỗ trợ đưa `client_id` và `client_secret` trong form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=report-worker&client_secret=<secret-placeholder>
```

Theo RFC 6749, cách gửi client password ở body **không được khuyến khích** và nên bị giới hạn trong những Client không dùng được HTTP Basic hoặc phương thức mạnh hơn theo profile. Secret trong body dễ lọt vào request capture, proxy logs và debug traces nếu logging không được kiểm soát.

Nếu Client đăng ký `client_secret_basic` mà lại gửi `client_secret_post`, AS có thể từ chối. **Không tự động fallback sang phương thức yếu hơn** sau khi gặp `invalid_client`; cần kiểm Client registration và policy AS.

### 6.3. `private_key_jwt`

Client dùng **private key** để ký một JWT client assertion, AS xác minh bằng public key được đăng ký cho Client. Đây là cơ chế trong hệ sinh thái OAuth dựa trên RFC 7523 và các profile/metadata liên quan.

Ví dụ request minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=report-worker&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=<signed-client-assertion-placeholder>
```

Dòng form được xuống hàng cho dễ đọc; request thật phải dùng encoding hợp lệ của `application/x-www-form-urlencoded`. **Không sử dụng placeholder này làm assertion thật.**

Một client assertion hợp lệ phải thỏa các điều kiện AS/profile yêu cầu, thường gồm:

- `iss` và `sub` liên kết với Client ID theo cơ chế client authentication.
- `aud` nhắm đúng audience của AS/token endpoint theo chính sách đã công bố.
- `exp` ngắn, `iat`/`nbf` phù hợp thời gian khi được sử dụng.
- `jti`/cơ chế chống replay khi profile và policy yêu cầu.
- Chữ ký/thuật toán được chấp nhận, public key thuộc Client đã đăng ký.

Các nguyên nhân lỗi điển hình:

| Triệu chứng | Vấn đề có thể xảy ra |
|---|---|
| Signature verification failed | Ký bằng khóa sai, AS chưa nhận khóa mới, thuật toán không được cho phép. |
| Assertion audience invalid | `aud` không khớp audience mà AS yêu cầu, đặc biệt khi đổi URL/issuer. |
| Assertion expired/not yet valid | `exp` hoặc `nbf` sai, clock skew, ký assertion quá sớm rồi tái sử dụng lâu. |
| Issuer/subject mismatch | `iss`/`sub` không khớp Client ID hoặc profile. |
| Assertion replay detected | Tái sử dụng assertion/JTI ngoài policy. |
| Unsupported authentication method | AS hoặc Client registration chưa bật `private_key_jwt`. |

**Không giải quyết lỗi chữ ký bằng cách tắt signature verification hoặc cho phép `alg=none`.** Khóa phải lấy từ nguồn đăng ký tin cậy của Client, không từ URL `jku` do assertion tự chỉ định một cách vô điều kiện.

### 6.4. Mutual TLS (mTLS)

Với mTLS Client authentication (RFC 8705), Client chứng minh danh tính bằng chứng chỉ trong TLS handshake theo profile AS hỗ trợ. Có các kiểu đăng ký như `tls_client_auth` và `self_signed_tls_client_auth`, nhưng **không đồng nghĩa** mọi Client có certificate đều được AS chấp nhận.

Lỗi có thể đến từ:

- Không gửi client certificate hoặc certificate chain không được tin cậy.
- Certificate đã hết hạn, chưa có hiệu lực hoặc bị thu hồi theo chính sách PKI.
- Certificate subject/SAN/thumbprint không khớp Client registration theo phương thức đã chọn.
- Reverse proxy chấm dứt TLS nhưng không truyền trạng thái client cert an toàn tới AS.
- Endpoint mTLS alias/port hoặc truststore khác với endpoint thông thường.
- Client dùng cert mới nhưng AS chưa cập nhật đăng ký hoặc trust anchor.

**Client authentication bằng mTLS** và **sender-constrained access token** liên quan nhưng không phải cùng một phép kiểm: xác thực Client tại AS không tự động chứng minh RS đã kiểm certificate binding của access token. Nếu token bị ràng buộc người gửi, RS phải xác minh bằng chứng tương ứng khi API được gọi.

### 6.5. Các phương thức mở rộng khác

Một AS có thể hỗ trợ `client_secret_jwt`, các phương thức JWT assertion khác hoặc cơ chế được profile tổ chức chấp thuận. Dù cơ chế nào, cách xử lý lỗi cần dựa trên:

- Metadata/phương thức đã đăng ký cho Client.
- Endpoint và audience của assertion.
- Khóa/chứng chỉ, TTL và phòng chống replay.
- Yêu cầu tương thích profile đã thỏa thuận.

**Không tự phát minh thuật toán fallback** như “Basic sai thì thử POST, POST sai thì bỏ auth”. Việc giảm mức xác thực sau thất bại là nguy cơ **downgrade**.

## 7. Những lỗi từ Client registration và cấu hình môi trường

Rất nhiều `invalid_client` là lỗi **cấu hình**, không phải lỗi mật mã khó hiểu. Cách chẩn đoán nên bắt đầu với bối cảnh đơn giản và có thể xác minh.

### 7.1. Sai môi trường

```text
AS STAGING:     https://auth-staging.example.com
AS PRODUCTION:  https://auth.example.com

client_id:      report-worker
secret staging: <staging-only>
secret prod:    <production-only>
```

Ngay cả khi Client ID trùng tên, **secret, key, cert, grant và registration** có thể hoàn toàn khác giữa các môi trường. Gửi credential staging tới token endpoint production thường thất bại xác thực. Không copy secret production sang staging chỉ để “cho chạy được”.

### 7.2. Sai tenant, realm hoặc issuer

Một hệ thống nhiều tenant có thể có nhiều AS instance/realm:

```text
https://auth.example.com/realms/tenant-a
https://auth.example.com/realms/tenant-b
```

Đừng chọn endpoint chỉ bằng Client ID. Cần ràng buộc **Client registration với issuer/tenant đã cấu hình**. Sai realm có thể tạo `invalid_client` ngay cả khi credential đúng ở realm khác.

### 7.3. Đăng ký phương thức authentication không đồng nhất

Ví dụ Client được đăng ký:

```json
{
  "client_id": "report-worker",
  "token_endpoint_auth_method": "private_key_jwt"
}
```

Nếu service gửi `Authorization: Basic ...`, AS có thể trả `invalid_client` vì method không được phép. Metadata trên mang tính minh họa theo hệ sinh thái OAuth client registration; cần đối chiếu với cấu hình thật của AS.

**Cách sửa:** đồng bộ Client configuration, AS registration, khóa/chứng chỉ và endpoint theo phương thức mong muốn. Không đổi registration thành `none` chỉ để bỏ lỗi nếu Client là confidential và đang cần xác thực mạnh.

### 7.4. Client bị vô hiệu hoặc không còn tin cậy

AS có thể từ chối một Client bị khóa, hết hạn đăng ký, bị vô hiệu do sự cố bảo mật hoặc chưa được phê duyệt. Phản hồi công khai có thể chỉ là `invalid_client` để hạn chế lộ thông tin. Chi tiết nguyên nhân thuộc **audit/policy của AS**, không được suy từ response của Client.

## 8. Trình tự chẩn đoán lỗi `invalid_client`

Khi gặp lỗi trong production, nên kiểm tra theo thứ tự giảm rủi ro và không lộ credential.

```mermaid
flowchart TD
    A[Nhận OAuth lỗi từ AS] --> B{Đang gọi endpoint nào?}
    B -->|Token endpoint| C[Đọc HTTP status và error code]
    B -->|Introspection endpoint| I[Kiểm xác thực của RS với AS]
    C --> D{error = invalid_client?}
    D -->|Không| E[Phân loại invalid_grant / unauthorized_client / lỗi khác]
    D -->|Có| F[Kiểm client type, issuer/tenant, endpoint]
    F --> G[Kiểm auth method đã đăng ký]
    G --> H[Kiểm credential/khóa/cert còn đúng và hiện hành]
    H --> J[Kiểm proxy, TLS, encoding, clock]
    J --> K[Đối chiếu audit AS bằng request ID]
    K --> L[Sửa cấu hình an toàn và xác minh với credential hợp lệ]
    I --> M[Phân biệt AS không xác minh được và token inactive]
    M --> N[RS fail closed nếu không có metadata/cache tin cậy]
```

### Bước 1 — Xác định endpoint đang lỗi

- `/oauth2/token`: vấn đề có thể ở Client authentication, grant hoặc token issuance.
- `/oauth2/introspect`: vấn đề có thể ở **RS credentials/introspection permissions**, không phải bearer token.
- `/oauth2/revoke`: tùy profile, endpoint thu hồi cũng có thể đòi Client authentication.
- `/authorize`: authorization request có cơ chế nhận diện Client và các lỗi riêng; không mặc định có secret authentication như token endpoint.
- `GET /v1/tasks` tại RS: `401 invalid_token` là lỗi Resource Server chấp nhận access token, không đồng nghĩa `invalid_client` tại AS.

### Bước 2 — Đọc đồng thời HTTP status và OAuth error

Ghi nhận **status, error, endpoint, Client ID đã được phép log, request ID, AS issuer/environment và thời điểm**. Không ghi raw `Authorization`, `client_secret`, JWT assertion còn hiệu lực hoặc nội dung private key.

Một HTTP `401` **không đủ** để kết luận nguyên nhân. Cũng có thể có proxy/WAF trả HTML 401 trước khi request tới AS, dẫn đến lỗi ứng dụng báo “invalid client” sai lệch. Phải xác nhận nguồn response.

### Bước 3 — Kiểm Client type, grant và phương thức

Client là public hay confidential? `token_endpoint_auth_method`/profile có khớp request không? Grant có được Client đăng ký dùng không? PKCE có được áp dụng khi cần không? Đừng bỏ qua bước này rồi thử secret ngẫu nhiên.

### Bước 4 — Kiểm issuer/tenant/resource endpoint

Xác minh Client đang gọi **đúng AS tenant/environment**. Với private-key JWT, kiểm `aud` của assertion có đúng giá trị mà AS yêu cầu; với mTLS, kiểm endpoint alias và cert chain đã đến AS.

### Bước 5 — Kiểm credential an toàn

- Với secret, so phiên bản/identifier trong secret manager và AS registration, **không in secret**.
- Với JWT, kiểm key ID, public key đã đăng ký, alg allowlist, claims thời gian/audience.
- Với mTLS, kiểm certificate subject/SAN, validity, chain, truststore, policy và đường truyền tới AS.
- Với public Client, không thêm secret; kiểm Client ID và PKCE/authorization code binding.

### Bước 6 — Kiểm đường đi mạng và biến đổi request

Proxy có thể xóa `Authorization`, thay host/scheme khiến audience JWT sai hoặc chấm dứt mTLS sai cách. Kiểm cấu hình ở từng trust boundary bằng công cụ được phép, nhưng **không dump token hoặc secret** trong log production.

### Bước 7 — Đối chiếu audit AS

Nếu AS cung cấp reason code nội bộ, dùng **request ID/correlation ID** để tìm sự kiện đã được phân quyền. Không cần phơi bày Client secret để xác minh lỗi. Audit có thể cho biết “method mismatch”, “key not found”, “assertion expired” hoặc “Client disabled” mà public response vẫn là `invalid_client`.

### Bước 8 — Khắc phục và kiểm lại

Sau khi sửa, thử qua **đúng token flow** bằng credential test hoặc bản secret/khóa hợp lệ. Xác minh token mới được cấp đúng `scope`, `aud`, TTL; sau đó RS introspect được token và thực thi API policy. Không chỉ dựa vào việc lỗi 401 đã biến mất.

## 9. Case study 1: secret rotation làm nhiều dịch vụ xin token thất bại

### 9.1. Bối cảnh

`report-worker` là confidential Client dùng `client_secret_basic`. Tại thời điểm T0, đội vận hành đổi secret ở AS và secret manager.

```text
T0: AS nhận secret mới
T1: một số pod vẫn dùng secret cũ
T2: token endpoint trả invalid_client cho các pod đó
T3: access token cũ của một số pod vẫn còn hiệu lực
T4: token cũ hết hạn; các pod không xin được token mới
T5: job/API phụ thuộc bắt đầu lỗi
```

Đây là lỗi Client authentication **do lệch phiên bản credential**, không phải tất cả opaque access token hiện có lập tức mất hiệu lực. Tuy nhiên nếu AS có policy thu hồi token của Client khi rotate/disable, token cũ có thể bị ảnh hưởng; phải kiểm trạng thái thực tế.

### 9.2. Hướng xử lý an toàn

1. Xác minh sự cố là `invalid_client` ở **token endpoint** chứ không phải `invalid_token` ở RS.
2. Kiểm hệ thống phân phối secret: pod nào đang dùng version cũ, có reload đúng chưa?
3. Nếu AS hỗ trợ, dùng **cửa sổ overlap có kiểm soát** giữa credential cũ/mới để triển khai tuần tự. Nếu không hỗ trợ overlap, chuẩn bị kế hoạch cutover có rollback an toàn.
4. Thu hồi credential cũ **sau khi** toàn bộ Client hợp lệ đã chuyển và chính sách an ninh cho phép.
5. Kiểm request token mới; kiểm token thực cấp đúng audience/scope và RS chấp nhận qua introspection.
6. Nếu secret có nguy cơ bị lộ, ưu tiên incident response, rotate khẩn và đánh giá revoke token/grant liên quan.

**Không sửa bằng cách kéo dài TTL vô hạn**, tắt Client authentication hoặc đưa secret vào URL. Cần cân bằng tính sẵn sàng với yêu cầu thu hồi và nguyên tắc least privilege.

## 10. Case study 2: private-key JWT sai audience và clock skew

Một confidential Client dùng `private_key_jwt`. AS chuyển issuer URL hoặc yêu cầu audience assertion là một giá trị khác theo hợp đồng; một số service vẫn ký assertion với `aud` cũ.

Ví dụ claims minh họa **chưa ký, không có giá trị xác thực**:

```json
{
  "iss": "report-worker",
  "sub": "report-worker",
  "aud": "https://auth-staging.example.com/oauth2/token",
  "iat": 1893455700,
  "exp": 1893455760,
  "jti": "assertion-demo-42"
}
```

Khi gửi assertion này tới `https://auth.example.com/oauth2/token`, AS production có thể từ chối vì **audience mismatch**. Nếu đồng hồ của Client lệch hoặc assertion bị tái sử dụng sau `exp`, AS cũng có thể từ chối.

### 10.1. Điều cần kiểm

- Audience assertion có khớp **đúng giá trị** AS hiện tại quy định không? Không tự dùng host do request header cung cấp để tạo audience mới.
- `iss`, `sub` đã gắn đúng `client_id` theo profile?
- Key ID, public key đăng ký, chữ ký và thuật toán có khớp?
- `iat`, `nbf` (nếu có), `exp` và thời điểm hệ thống có đồng bộ?
- `jti` có bị lặp trong cửa sổ chống replay?
- Service có ký assertion **mới cho lần gọi token endpoint** hay đang cache một assertion ngắn hạn quá lâu?

**Không mở rộng `exp` của assertion lên nhiều giờ** chỉ để chữa clock skew; dùng đồng bộ thời gian và leeway nhỏ theo policy AS. Assertion của Client không phải access token được gửi tới RS.

### 10.2. Phân biệt hai loại audience

| Audience | Dành cho ai? |
|---|---|
| `aud` trong **JWT client assertion** | Audience mà **AS chấp nhận khi xác thực Client**, theo profile/token endpoint. |
| `aud` trong **access token** | **Resource Server** mà access token được cấp để truy cập. |

Hai giá trị này **không thay thế nhau**. Một Client có assertion `aud=auth.example.com` nhưng request access token `resource=tasks-api` có thể là hoàn toàn đúng: assertion chứng minh Client với AS, còn token được cấp cho Tasks API.

## 11. Case study 3: mTLS bị proxy làm mất client certificate

### 11.1. Triệu chứng

Client có certificate còn hạn và kết nối được tới edge proxy. Tuy nhiên AS token endpoint luôn trả `invalid_client` hoặc từ chối TLS.

Nguyên nhân có thể: proxy chấm dứt TLS ở edge và thiết lập kết nối mới tới AS nhưng **không có cơ chế truyền/kiểm chứng client certificate identity an toàn**, làm AS không có bằng chứng Client hợp lệ.

### 11.2. Các điểm kiểm tra

- AS yêu cầu client certificate tại **kết nối nào**?
- Proxy đang ở chế độ TLS passthrough, terminate + re-establish mTLS, hay dùng chứng thực gateway được AS tin cậy?
- Có cơ chế tránh **Client tự giả header chứa certificate metadata** không?
- Certificate chain, truststore, SAN/subject và registration của Client có khớp?
- Đường dẫn tới mTLS endpoint/alias theo AS có đúng không?
- Nếu dùng sender-constrained access token, RS có xác minh binding của token với chứng chỉ khi Client gọi API không?

Không nên đơn giản cho AS tin `X-Client-Cert` do bất kỳ request Internet nào gửi đến. Chỉ sử dụng metadata xác thực từ proxy trong **trust boundary được bảo vệ**, có chống header spoofing và chính sách end-to-end.

## 12. Case study 4: public Client bị cấu hình nhầm confidential

Ứng dụng SPA `tasks-web` dùng Authorization Code + PKCE. Sau khi thay đổi đăng ký Client, AS bắt đầu yêu cầu client secret tại token endpoint.

### 12.1. Triệu chứng và lỗi nhận thức

- SPA gửi `client_id`, `code`, `redirect_uri` và `code_verifier`.
- AS đòi thêm Client authentication không phù hợp với public Client.
- Token endpoint có thể trả `invalid_client`.
- Người phát triển nghĩ “thiếu client secret, thêm secret vào JavaScript là được”.

Đó là **cách sửa không an toàn**: secret đóng gói trong browser sẽ bị người dùng hoặc kẻ tấn công đọc được, không còn là bí mật có thể xác thực Client.

### 12.2. Sửa cấu hình đúng

1. Khôi phục đăng ký Client đúng loại public và auth method tương ứng, **nếu kiến trúc vẫn là SPA public**.
2. Bật và thực thi PKCE theo profile, ràng buộc redirect URI, state và authorization code.
3. Nếu cần confidential Client authentication, chuyển phần đổi code/giữ credential về backend/BFF được thiết kế để bảo vệ secret, không nhúng vào frontend.
4. Test cả luồng authorize → code → token → gọi API; không chỉ test token endpoint bằng cách bỏ qua PKCE.

**`invalid_grant` sau khi Client auth được sửa** có thể xuất hiện do code đã hết hạn, bị dùng lại, sai redirect hoặc `code_verifier`. Đây là lỗi khác, cần xử lý theo grant chứ không tiếp tục xoay secret.

## 13. Lỗi authentication của RS tại introspection endpoint

Với opaque token, RS thường gọi introspection endpoint để biết access token còn hoạt động và có metadata nào.

### 13.1. Introspection thành công

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_7g2_example&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

RS còn phải kiểm audience, scope, thời hạn và quyền trên tài nguyên. `active=true` không tự động có nghĩa mọi request được phép.

### 13.2. Token không hoạt động

AS trả HTTP thành công cùng:

```json
{
  "active": false
}
```

Đây là **kết luận hợp lệ về trạng thái token**: token có thể hết hạn, bị thu hồi, không tồn tại hoặc AS không cung cấp trạng thái cho bên gọi theo policy. RS thường từ chối request API với `401 invalid_token`.

**Không suy từ `active=false` rằng RS đã xác thực sai với AS**, vì đó là hai vấn đề khác nhau.

### 13.3. RS authentication thất bại

Nếu credential introspection Client đã bị xoay, method sai, certificate không hợp lệ hoặc không đủ quyền gọi endpoint, AS có thể trả HTTP `401`/`403` theo cơ chế bảo vệ endpoint.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
Content-Type: application/json

{
  "error": "invalid_client"
}
```

Body ở đây là ví dụ phụ thuộc AS; **RFC 7662 không yêu cầu mọi lỗi introspection phải có body `invalid_client`**.

Điều RS biết lúc này: **không có introspection response đáng tin để đánh giá token**. RS phải:

1. Không coi HTTP 401 của **AS** là `active=false` đối với token người dùng.
2. Không truyền nguyên thông tin credentials hoặc lỗi cấu hình nội bộ cho Client gọi API.
3. Dùng **cache introspection còn hiệu lực** nếu chính sách cho phép và không vượt thời hạn token/TTL; nếu không, **fail closed** và trả lỗi dịch vụ thích hợp, ví dụ `503`.
4. Ghi telemetry cảnh báo `INTROSPECTION_CLIENT_AUTH_FAILED` và xử lý cấu hình credential/registration của RS.
5. Không tự bỏ authentication khi introspection lỗi, không chấp nhận token chỉ vì chuỗi bắt đầu bằng `opq_`.

### 13.4. Bảng phân biệt đầu cuối

| Nơi phát sinh | HTTP response | Hệ thống phải hiểu |
|---|---|---|
| Token endpoint trả `401 invalid_client` | AS từ chối Client xin token. | Client sửa credential/method/config; không được cấp token mới. |
| Introspection endpoint trả HTTP `401` cho RS | AS từ chối xác thực/ủy quyền bên gọi introspection. | RS **không xác minh được token**; fail closed, xử lý như lỗi phụ thuộc. |
| Introspection trả HTTP `200 {"active":false}` | AS trả kết luận token không hoạt động. | RS từ chối bearer token, thường `401 invalid_token`. |
| Tasks API trả `401 invalid_token` | RS không chấp nhận access token cho API. | Client cần access token phù hợp; không suy Client authentication sai. |
| Tasks API trả `403 insufficient_scope` | Token hợp lệ nhưng thiếu quyền hành động. | Client cần quyền/grant phù hợp; refresh thường không tự mở scope. |

## 14. Lỗi Client authentication và refresh token

Khi Client gửi `grant_type=refresh_token` tại token endpoint, **Client authentication và tính hợp lệ của refresh token là hai phép kiểm độc lập**.

Ví dụ confidential Client:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example
```

Có thể gặp:

- **`invalid_client`:** secret/cert/assertion của Client sai hoặc phương thức auth không được chấp nhận.
- **`invalid_grant`:** refresh token hết hạn, bị thu hồi, không khớp Client hoặc grant không còn hợp lệ.
- **`invalid_scope`:** Client yêu cầu một tập scope không hợp lệ theo contract.
- **`unauthorized_client`:** Client không được phép sử dụng grant type đó.

**Không xoay refresh token để sửa `invalid_client`** nếu vấn đề là secret của confidential Client. Ngược lại, nếu Client auth đã thành công nhưng refresh token bị revoke, thay secret không làm refresh token sống lại.

### 14.1. Refresh token rotation và tái sử dụng

Với refresh token rotation, một refresh token đã sử dụng có thể không còn được AS chấp nhận; reuse detection có thể làm AS thu hồi token family theo chính sách. Lỗi `invalid_grant` ở đây có thể báo nguy cơ replay hoặc lỗi concurrency Client.

Thiết kế cần single-flight refresh, bảo vệ refresh token, xử lý xung đột an toàn và tránh retry vô hạn cùng refresh token đã bị dùng. **Không bỏ kiểm Client authentication khi refresh thất bại**.

## 15. Client authentication có quyết định scope và audience không?

Client authentication chỉ xác nhận **ai đang yêu cầu token** ở mức giao thức. Nó không trả lời “Client được phép gọi API nào và làm gì?”.

Ví dụ `report-worker` có credential đúng, AS nhận diện Client. Client này được đăng ký chỉ cho:

```text
grant_type = client_credentials
scope      = tasks:read
audience   = https://tasks-api.example.com
```

Nếu Client xin `scope=payments:write` cho `https://payments-api.example.com`, AS vẫn phải kiểm policy; **credential hợp lệ không tạo quyền mới**.

Kết quả có thể là một lỗi authorization/scope/resource theo profile hoặc tập scope thực cấp bị giới hạn, tùy hợp đồng AS. **Không mặc định mọi yêu cầu bị từ chối đều là `invalid_client`**; chọn mã theo phép kiểm thực sự thất bại.

### 15.1. Quyền ở Resource Server vẫn phải được kiểm

AS cấp một opaque token thành công với `scope=tasks:read` và audience Tasks API. RS introspect thấy `active=true`. Request `POST /tasks` vẫn phải bị từ chối nếu cần `tasks:create`. Nếu đọc task thuộc tenant khác, RS còn phải kiểm quyền object.

**Client authentication thành công không phải phép kiểm cuối cùng** của token validation hay authorization.

## 16. Chống credential stuffing, brute force và enumeration

Token endpoint là mục tiêu hấp dẫn vì nó nhận thông tin chứng minh danh tính Client. AS nên thiết kế xử lý `invalid_client` sao cho không tạo một **oracle** giúp dò Client ID/secret.

### 16.1. Biện pháp phía AS

- Dùng TLS; không cho gửi Client secret qua HTTP thường.
- Giới hạn tốc độ theo những khóa thích hợp (Client ID, IP/ngữ cảnh tin cậy, tenant), tránh làm nghẽn cả AS chỉ vì một Client lỗi.
- Áp dụng chính sách chống brute force, detection bất thường và kiểm toán; tránh khóa toàn bộ Client một cách dễ bị lợi dụng làm DoS.
- Không trả public error description phân biệt quá chi tiết “Client ID tồn tại” với “secret sai”.
- Giữ credential bằng cơ chế bảo vệ phù hợp; tránh log hay snapshot có thể đọc secret.
- Áp dụng Client authentication method được đăng ký, không downgrade tự động.
- Bảo đảm private-key JWT/mTLS được xác minh mật mã và trust policy thực sự.

### 16.2. Biện pháp phía Client

- Lưu secret/private key trong secret manager hoặc hạ tầng khóa được kiểm soát, không trong source code, build artifact public hoặc biến môi trường bị dump vào log.
- Dùng credential có phạm vi Client và môi trường cụ thể; không chia sẻ một secret cho mọi service nếu có thể tách Client.
- Có quy trình rotation, kiểm sức khỏe sau deploy và quyền read credential tối thiểu.
- Không retry vô hạn `invalid_client`: lỗi này thường cần **sửa cấu hình/credential**, không phải một lỗi tạm thời sẽ tự hết khi gọi liên tục.
- Không ghi HTTP Authorization header, assertion ký, client_secret hay refresh token vào exception message.

## 17. Retry, circuit breaker và cách tránh khuếch đại sự cố

Khi token endpoint trả `invalid_client` liên tục, việc mọi pod retry ngay có thể làm AS quá tải và che nguyên nhân thật.

| Kết quả | Chiến lược Client/RS nên dùng |
|---|---|
| `invalid_client` do cấu hình/credential | Không retry nhanh vô hạn; đánh dấu lỗi cấu hình, alert, kiểm rotation/registration. |
| `unauthorized_client` | Kiểm grant registration/policy; không đổi secret tùy tiện. |
| `invalid_grant` | Xử lý grant hết hạn/revoked, reauthorization hoặc đồng bộ refresh rotation theo policy. |
| AS HTTP `429` hoặc `5xx` | Retry có giới hạn, exponential backoff + jitter, tôn trọng `Retry-After` khi hợp lệ. |
| Timeout kết nối | Retry giới hạn, circuit breaker; không gửi lại vô hạn cùng auth code/refresh token mà chưa tính idempotency/reuse. |
| Introspection HTTP `401` do RS credential sai | RS fail closed; khắc phục cấu hình introspection, không retry tấn công AS. |
| Introspection timeout, có cache hợp lệ | Có thể tiếp tục theo cache TTL và SLO đã phê duyệt; mỗi request vẫn kiểm audience/scope. |
| Introspection timeout, không có cache hợp lệ | Fail closed, lỗi dịch vụ phù hợp; **không** cho phép API vì AS đang lỗi. |

### 17.1. “Không thể xác minh” khác “token không hợp lệ”

RS có thể dùng taxonomy nội bộ:

```text
VERIFIED:
    introspection active=true + required metadata hợp lệ
REJECTED:
    active=false hoặc token sai issuer/audience/expiry/profile
INDETERMINATE:
    network/TLS/HTTP/authentication/schema error khi gọi AS
```

**Không có trường hợp `INDETERMINATE → PERMIT`** trừ khi RS thực sự có kết quả cache đã xác minh **còn hiệu lực** và policy cho phép sử dụng. Không được kéo dài TTL cache cũ bằng stale-on-error một cách ngầm định.

## 18. Quan sát vận hành và bảng điều tra sự cố

Để chẩn đoán `invalid_client`, AS và Client nên có các chỉ số **đủ phân biệt nhưng không lộ bí mật**.

### 18.1. Chỉ số phía AS

- Tỷ lệ token endpoint `invalid_client` theo Client ID đã được phép hiển thị, authentication method, environment/tenant và endpoint.
- Tỷ lệ `unauthorized_client`, `invalid_grant` và `invalid_scope` để tránh nhầm lớp lỗi.
- Số lỗi xác minh client assertion (signature/`aud`/`exp`/`jti`) ở mức reason code nội bộ.
- Số lỗi mTLS certificate, TLS handshake và truststore.
- Token endpoint latency p95/p99, `429`, `5xx`, các sự kiện rotation và deploy.
- Số Client bị disable hoặc không còn được phép dùng grant theo policy.

### 18.2. Chỉ số phía Client

- Tỷ lệ request xin token thành công/thất bại theo `grant_type` và Client configuration version.
- Thời điểm cập nhật secret/key/cert, phiên bản cấu hình pod đang dùng, số worker chưa reload.
- `401/400` từ AS theo `error` và endpoint, phân biệt với HTTP 401/403 từ RS.
- Refresh success rate, lỗi reuse, lỗi thời gian và số retry/circuit-breaker mở.
- Tỷ lệ token sắp hết hạn trong khi Client không xin được token mới.

### 18.3. Chỉ số phía RS

- Introspection HTTP 401/403/5xx và timeout, tách khỏi `active=false`.
- Tỷ lệ `401 invalid_token`, `403 insufficient_scope` tại API.
- Cache hit/miss, TTL thực tế, độ trễ revocation và số request fail closed do introspection không khả dụng.
- Sự kiện metadata sai issuer/audience hoặc AS contract thiếu field cần thiết.

**Không dùng raw token, secret hoặc `jti` của từng request làm metric label có cardinality cực lớn**. Log nên dùng correlation ID và mã lý do đã chuẩn hóa; nếu cần điều tra sâu hơn, tìm audit từ AS theo quyền được cấp.

## 19. Quy trình ứng phó sự cố Client authentication production

Một runbook gợi ý:

1. **Xác nhận phạm vi ảnh hưởng:** Client/tenant nào, chỉ token endpoint hay cả introspection, thay đổi bắt đầu từ deploy/rotation nào?
2. **Phân loại lỗi thực:** `invalid_client` ở token endpoint, `invalid_grant` của refresh, hay HTTP 401 của RS khi introspect?
3. **Giữ nguyên bằng chứng an toàn:** request ID, timestamp, auth method, configuration version, TLS/proxy status; không sao chép secret/token vào ticket.
4. **Ngăn retry storm:** giảm retry đồng loạt, backoff, giữ circuit breaker; không cho Client vượt policy để “cứu” API.
5. **Kiểm bí mật/khóa/chứng chỉ:** đối chiếu secret manager, AS registration, issuer/realm, assertion claims và TLS chain.
6. **Khắc phục có kiểm soát:** sửa bản phân phối credential, triển khai key overlap khi được AS hỗ trợ, quay về cấu hình đã biết an toàn nếu cần.
7. **Xác minh sau khắc phục:** xin token mới đúng grant/scope/audience; kiểm opaque introspection và RS authorization.
8. **Đánh giá bảo mật:** nếu credential có thể bị lộ hoặc Client bị chiếm, thực hiện rotation/revocation/grant invalidation theo kế hoạch ứng phó.
9. **Theo dõi hồi phục:** `invalid_client` giảm, token issuance và API 401/503 trở về mức bình thường, không có tăng quyền ngoài ý muốn.
10. **Post-incident review:** sửa secret rollout, test integration, monitoring, cảnh báo expiry key/cert và tài liệu runbook.

### 19.1. Đừng nhầm rollback cấu hình với tắt security

Rollback đúng là quay về **một cấu hình đã xác minh an toàn**. Rollback sai là tắt Client authentication, bỏ bắt buộc chứng chỉ, thay `private_key_jwt` thành `none` hoặc tắt introspection để mọi request qua API.

Nếu sự cố phát sinh do secret bị lộ, **không bật lại secret đã bị thu hồi** chỉ vì dịch vụ cũ còn dùng nó. Khi đó cần phân phối credential mới và xử lý thời hạn/grant/token liên quan.

## 20. Ma trận kiểm thử lỗi xác thực Client

Đội phát triển nên có test tại **token endpoint**, **introspection endpoint** và **Resource Server**, đặc biệt khi thay phiên bản AS hoặc secret/key.

| Bài kiểm thử | Điều kiện | Kết quả kỳ vọng |
|---|---|---|
| Confidential Client hợp lệ | `client_secret_basic` đúng, grant/scope/audience hợp lệ. | Token endpoint cấp token theo policy. |
| Sai secret | Basic credential sai. | `invalid_client`; nếu dùng HTTP Authorization header thì HTTP 401 + `WWW-Authenticate` phù hợp. |
| Thiếu credential bắt buộc | Confidential Client không gửi auth. | Không cấp token; lỗi client authentication phù hợp. |
| Client ID không biết | Client chưa đăng ký hoặc sai tenant. | Từ chối Client, không tiết lộ quá mức sự tồn tại ID. |
| Sai auth method | Client đăng ký `private_key_jwt` nhưng gửi Basic. | Không xác thực Client; không tự downgrade method. |
| Gửi cả Basic và body secret | Hai cơ chế Client authentication cùng lúc, không được phép. | Từ chối request theo policy/giao thức. |
| Sai URL môi trường | Credential staging gửi tới AS production. | Không xác thực bằng secret của môi trường khác. |
| Client bị disabled | Credential đúng nhưng Client không còn được phép. | AS từ chối cấp token theo policy. |
| Grant không được phép | Client auth đúng, dùng grant type ngoài registration. | `unauthorized_client` hoặc lỗi phù hợp, không gọi nhầm `invalid_client`. |
| Refresh token đã revoke | Client auth đúng, refresh token không còn hợp lệ. | `invalid_grant`. |
| PKCE sai | Public Client đổi authorization code với `code_verifier` sai. | Không cấp token; thường `invalid_grant` theo flow/profile. |
| SPA public không có secret | Client đăng ký public, đúng PKCE và grant. | Không yêu cầu secret giả; xử lý token request theo profile. |
| Private-key JWT key mismatch | Assertion ký bằng key không đăng ký. | Không xác thực Client; audit reason nội bộ. |
| Private-key JWT sai `aud` | Assertion nhắm staging/URL khác. | Không xác thực Client, không bỏ kiểm audience assertion. |
| Private-key JWT hết hạn | Assertion `exp` cũ hoặc `nbf` tương lai. | Từ chối assertion theo policy. |
| Private-key JWT replay | Dùng lại assertion/JTI bị cấm. | Từ chối theo chính sách chống replay. |
| mTLS không có cert | Client bắt buộc mTLS nhưng cert không đến AS. | TLS/authentication thất bại; không fallback không xác thực. |
| mTLS cert sai Client | Cert hợp lệ về chain nhưng không khớp registration. | Từ chối Client. |
| Proxy bỏ `Authorization` | Token endpoint nhận request thiếu Basic header. | Không cấp token; alert lỗi proxy/config. |
| Secret rotation overlap | Một số pod dùng key/secret cũ trong cửa sổ được phê duyệt. | Đúng hành vi theo policy rollout; sau cutover không dùng được credential cũ. |
| Introspection RS credential sai | RS gọi `/introspect` bị HTTP 401. | RS fail closed; không kết luận Bearer token inactive. |
| Introspection trả `active=false` | RS đã auth đúng, token không hoạt động. | RS trả `401 invalid_token` khi gọi API. |
| Introspection timeout, cache miss | Không có metadata đáng tin. | Fail closed, lỗi dịch vụ thích hợp. |
| Token đúng nhưng sai audience | Opaque token active, `aud` của API khác. | RS `401 invalid_token`, dù Client auth trước đó thành công. |
| Token đúng nhưng thiếu scope | Active và aud đúng, thiếu quyền operation. | RS `403 insufficient_scope`. |
| Sender-constrained token không có bằng chứng | Token có binding, Client trình sai cert/DPoP proof. | RS từ chối dù token đang hoạt động. |

**Kiểm thử tích hợp phải dùng credential/token giả hoặc cấp trong môi trường được phép**; không lưu Client secret thật, private key, refresh token production hay access token còn sống vào test fixtures. Với OAuth provider bên ngoài, kiểm theo **hợp đồng đã công bố và đăng ký** thay vì kỳ vọng mọi provider có cùng body `error_description`.

## 21. Ví dụ đầy đủ: từ lỗi Client tới opaque token được xác minh

Giả sử `report-worker` dùng Client Credentials để đọc Tasks API.

### 21.1. Trạng thái lỗi ban đầu

Service gửi credential Basic cũ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <old-client-credential-demo>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=tasks%3Aread
```

AS trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_client"
}
```

**Kết luận:** Client chưa được AS xác thực, không có access token mới. Client phải kiểm secret version, authentication method, Client registration và môi trường.

### 21.2. Sau khi sửa credential

Khi Client sử dụng credential đã được phê duyệt, AS xác thực Client, kiểm grant `client_credentials`, scope `tasks:read` và audience `https://tasks-api.example.com` rồi cấp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_new_8B2_example",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read"
}
```

`expires_in=300` là thời hạn **300 giây**, không phải timestamp. `access_token` là opaque token minh họa; Client không được giải mã chuỗi để suy scope/audience.

### 21.3. Resource Server xác minh token mới

Client gọi:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_new_8B2_example
```

RS dùng **credential introspection của chính RS** gọi AS. AS trả:

```json
{
  "active": true,
  "client_id": "report-worker",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

RS kiểm `active` Boolean, nguồn AS/issuer, audience, scope, thời hạn và quyền của `report-worker` theo service policy. Nếu mọi điều kiện đạt, request được phép. Nếu Client đem token này sang Billing API, Billing phải từ chối **sai audience**, dù Client authentication ở token endpoint vừa thành công.

### 21.4. Một lỗi khác xuất hiện sau đó

Nếu RS đổi credential introspection nhưng chưa cập nhật đúng, AS trả HTTP 401 khi RS introspect. Lúc này **Token issuance đã hoạt động**, nhưng **RS không xác minh được token**. RS phải fail closed (nếu không có cache hợp lệ), điều tra Client authentication của **RS ở introspection endpoint** và không coi bearer token của `report-worker` đã bị revoke.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mọi HTTP 401 OAuth đều là `invalid_client`.” | Phải xét endpoint và OAuth error; RS có `invalid_token`, AS có lỗi authentication của bên gọi. |
| “`invalid_client` luôn trả HTTP 401.” | RFC 6749 cho phép 401; nếu Client đã auth qua `Authorization` header thì bắt buộc 401 + challenge phù hợp. |
| “Có Client ID nghĩa đã xác thực Client.” | Client ID là định danh, không phải bí mật hay bằng chứng possession. |
| “PKCE thay Client authentication cho mọi confidential Client.” | PKCE bảo vệ authorization code; confidential Client vẫn phải xác thực nếu profile yêu cầu. |
| “SPA cần nhúng secret để token endpoint hết báo 401.” | Không; cần đăng ký public Client/PKCE hoặc dùng backend bảo vệ credential. |
| “Secret đúng thì Client được xin mọi grant và scope.” | AS còn phải kiểm `unauthorized_client`, scope, audience, consent và policy. |
| “Refresh `invalid_grant` là secret sai.” | Refresh token/grant có thể không hợp lệ dù Client auth đúng. |
| “mTLS handshake thành công là Client chắc chắn được đăng ký.” | AS còn phải kiểm certificate identity/policy gắn với Client. |
| “Assertion `aud` bằng audience API.” | Assertion JWT client auth hướng tới AS; access token mới hướng tới RS. |
| “AS introspection trả HTTP 401 nghĩa bearer token revoked.” | Có thể **RS authentication với AS** sai; token chưa được đánh giá đáng tin. |
| “Introspection lỗi thì RS cứ cho qua để giữ availability.” | Không có bằng chứng/cache còn hạn thì fail closed. |
| “JWT ký hợp lệ thì không cần audience/scope.” | Token RS phải kiểm audience, profile, thời hạn và quyền truy cập. |
| “Lỗi `invalid_client` có thể fix bằng chuyển sang `client_secret_post` tự động.” | Có thể downgrade/bỏ registration; chỉ dùng method được AS/Client chấp thuận. |
| “Secret rotation xong thì token cũ chắc chắn revoke.” | Tùy AS policy; phải kiểm hiệu lực và quy trình thu hồi riêng. |

## 23. Câu hỏi tự kiểm tra

**1.** Confidential Client gửi HTTP Basic với secret sai và token endpoint trả `invalid_client`. Theo RFC 6749, nếu Client dùng `Authorization` header, AS cần đáp ứng HTTP thế nào?  
**Trả lời:** Phải trả HTTP `401 Unauthorized` cùng `WWW-Authenticate` phù hợp phương thức HTTP authentication đã dùng; body có thể chứa `invalid_client`.

**2.** Client xác thực thành công nhưng chưa được đăng ký dùng `client_credentials`. Lỗi nào gần đúng hơn `invalid_client`?  
**Trả lời:** `unauthorized_client`, vì vấn đề thuộc quyền dùng grant type của một Client đã được nhận diện/xác thực.

**3.** Public SPA dùng PKCE bị AS đòi client secret. Có nên đưa secret vào JavaScript bundle không?  
**Trả lời:** Không. Cần sửa Client registration/flow cho public Client, hoặc chuyển credential sang confidential backend/BFF theo kiến trúc phù hợp.

**4.** RS gọi introspection và AS trả HTTP 401 do RS client secret sai. RS có thể trả `401 invalid_token` vì “token của người dùng không hợp lệ” không?  
**Trả lời:** Không. AS chưa xác minh token cho RS; đó là lỗi phụ thuộc/xác thực RS với AS. Không có cache còn hạn thì RS phải fail closed, trả lỗi dịch vụ thích hợp và báo vận hành.

**5.** Introspection trả HTTP 200 với `{"active":false}`. Có giống HTTP 401 do RS authentication sai không?  
**Trả lời:** Không. `active=false` là kết quả đánh giá token của AS; HTTP 401 từ introspection là thất bại xác thực/ủy quyền bên gọi endpoint.

**6.** Client dùng `private_key_jwt` nhưng assertion `aud` trỏ token endpoint staging còn request gửi production. Có được chấp nhận vì chữ ký đúng không?  
**Trả lời:** Không. AS phải kiểm audience assertion, issuer/subject, thời hạn, khóa và chính sách; chữ ký đúng chưa đủ.

**7.** AS xoay secret của confidential Client. Một số access token cũ vẫn còn hạn; chúng có tự động bị thu hồi không?  
**Trả lời:** Không nhất thiết. Credential rotation và token revocation là các quyết định liên quan nhưng riêng biệt, tùy AS policy và sự kiện bảo mật.

**8.** Client Credentials token được AS cấp thành công cho Tasks API nhưng dùng ở Billing API. Lỗi này thuộc Client authentication không?  
**Trả lời:** Không. Token issuance Client authentication có thể thành công; Billing RS phải từ chối vì sai **audience**.

**9.** AS trả `invalid_client` nhiều lần. Có nên retry liên tục không có backoff hoặc thử secret khác trên production không?  
**Trả lời:** Không. Phải phân loại cấu hình/credential, giảm retry storm, dùng audit/request ID, sửa nguồn bí mật theo quy trình được phê duyệt và tránh dò secret.

**10.** Opaque token còn hạn, nhưng introspection timeout và RS cache miss. Có được tự dựa vào `expires_in` do Client gửi để cho qua không?  
**Trả lời:** Không. RS cần bằng chứng xác minh token từ AS hoặc cache đáng tin còn hạn; không tin metadata Client tự nêu, và phải fail closed.

## 24. Nguồn tiêu chuẩn để tra cứu

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `2.3` về Client authentication, `5.2` về `invalid_client` và lỗi token endpoint, `4.4` Client Credentials, `6` refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope` và phản hồi của Resource Server; phân biệt với Client authentication tại AS.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge` và bảo vệ Authorization Code flow.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT assertion dùng trong Client authentication, xác minh claims/chữ ký.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication bằng mTLS và binding của access token.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591): client metadata và đăng ký phương thức xác thực.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): metadata endpoint và các phương thức authentication được AS công bố.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác thực và bảo vệ introspection endpoint, `active`, scope/audience/time metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation và xác thực Client tại revocation endpoint theo ngữ cảnh.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): xác minh JWT access token ở RS, khác JWT Client assertion.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo vệ grants, Client, refresh/access token và các rủi ro OAuth hiện đại.

**Kết luận:** **Lỗi xác thực Client** xảy ra khi bên gọi AS không chứng minh được danh tính theo phương thức Client đã đăng ký hoặc không đáp ứng chính sách xác thực. **`invalid_client` ở token endpoint**, **`invalid_grant` của grant**, **`invalid_token` tại Resource Server** và **lỗi authentication của RS ở introspection endpoint** phải được chẩn đoán khác nhau. Khắc phục đúng là **kiểm Client type, issuer/tenant, auth method, secret/khóa/chứng chỉ, proxy và thời gian**, không phải tắt xác thực hay thử phương thức yếu hơn. Khi RS không introspect được opaque token, phải **fail closed** nếu không có cache hợp lệ; khi token đã được xác minh, vẫn cần kiểm **scope, audience, thời hạn, revocation và quyền nghiệp vụ**.
